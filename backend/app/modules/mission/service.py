import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from sqlalchemy.orm import Session

from backend.app.db.models import (
    ApprovalRequest,
    CharacterBible,
    EditDecisionList,
    MissionAuditEvent,
    MissionScene,
    ProductionMission,
    Project,
    RenderVersion,
    Script,
    SourceMedia,
    Storyboard,
)
from backend.app.modules.approval.service import ApprovalService
from backend.app.modules.creative_critic.critic_engine import AutonomousCreativeCritic
from backend.app.modules.creative_director.concept_engine import ConceptEngine
from backend.app.modules.creative_director.scriptwriter import AutonomousScriptwriter
from backend.app.modules.creative_director.storyboard_planner import StoryboardPlanner
from backend.app.modules.creator_brain.service import CreatorBrainHandler
from backend.app.modules.emotion.arc_designer import EmotionalArcDesigner
from backend.app.modules.media.ingestion_service import MediaIngestionService
from backend.app.modules.rendering.multi_scene_assembler import MultiSceneAssembler, SceneClipSpec
from backend.app.modules.rendering.qa_verifier import RenderQAVerifier
from backend.app.modules.story_universe.manager import CharacterProfile, StoryUniverseManager, UniverseProfile
from backend.app.modules.universal_video.category_detector import UniversalVideoCategoryDetector

logger = logging.getLogger("creator_os.mission.service")

MISSION_STATES: tuple[str, ...] = (
    "QUEUED",
    "PLANNING_CONCEPT",
    "DESIGNING_CHARACTERS",
    "WRITING_SCRIPT",
    "PLANNING_STORYBOARD",
    "PREPARING_FLOW_SESSION",
    "GENERATING_SCENES",
    "DOWNLOADING_ASSETS",
    "IMPORTING_MEDIA",
    "GENERATING_AUDIO",
    "ASSEMBLING_TIMELINE",
    "RENDERING_FINAL",
    "VERIFYING_QA",
    "REVISION_REQUIRED",
    "PAUSED_FOR_USER",
    "AWAITING_APPROVAL",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
)

STATE_PROGRESS_DEFAULTS: Dict[str, int] = {
    "QUEUED": 0,
    "PLANNING_CONCEPT": 10,
    "DESIGNING_CHARACTERS": 18,
    "WRITING_SCRIPT": 26,
    "PLANNING_STORYBOARD": 34,
    "PREPARING_FLOW_SESSION": 42,
    "GENERATING_SCENES": 55,
    "DOWNLOADING_ASSETS": 65,
    "IMPORTING_MEDIA": 72,
    "GENERATING_AUDIO": 78,
    "ASSEMBLING_TIMELINE": 84,
    "RENDERING_FINAL": 89,
    "VERIFYING_QA": 93,
    "REVISION_REQUIRED": 86,
    "PAUSED_FOR_USER": 50,
    "AWAITING_APPROVAL": 96,
    "COMPLETED": 100,
    "FAILED": 0,
    "CANCELLED": 0,
}

SCENE_COMPLETED_STATUSES = {"IMPORTED", "QA_PASSED"}
TERMINAL_MISSION_STATUSES = {"COMPLETED", "CANCELLED"}


class MissionStateError(ValueError):
    """Raised when a requested mission transition or action violates lifecycle rules."""


class MissionCreditLimitError(RuntimeError):
    """Raised when recording/authorizing a scene exceeds max_credits_authorized or allowance."""


class MissionGateError(RuntimeError):
    """Raised when attempting completion without genuine verified outputs & approval gate."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ProductionMissionService:
    """
    Coordinates end-to-end autonomous creative missions on top of CREATOR OS:
    Creator Brain -> Concept -> StoryUniverse -> Script -> Storyboard ->
    Google Flow scene checkpoints -> MediaIngestionService + genuine-motion QA ->
    MultiSceneAssembler FFmpeg + Tamil subtitles -> Critic -> Section 20 Approval Gate.
    """

    DEFAULT_CREDITS_PER_SCENE = 20.0

    def __init__(self, db: Session):
        self.db = db
        self.brain = CreatorBrainHandler(db)
        self.category_detector = UniversalVideoCategoryDetector()
        self.concept_engine = ConceptEngine(db)
        self.arc_designer = EmotionalArcDesigner()
        self.universe_manager = StoryUniverseManager(db)
        self.scriptwriter = AutonomousScriptwriter(db)
        self.storyboard_planner = StoryboardPlanner(db)
        self.ingestion = MediaIngestionService(db)
        self.qa_verifier = RenderQAVerifier()
        self.assembler = MultiSceneAssembler()
        self.critic = AutonomousCreativeCritic(db)
        self.approval_service = ApprovalService()

    # ------------------------------------------------------------------
    # Project scoping & audit helpers
    # ------------------------------------------------------------------

    def get_mission(self, mission_id: str, project_id: Optional[str] = None) -> ProductionMission:
        mission = self.db.query(ProductionMission).filter(ProductionMission.id == mission_id).first()
        if not mission:
            raise ValueError(f"ProductionMission '{mission_id}' not found.")
        if project_id and mission.project_id != project_id:
            raise PermissionError(
                f"Mission '{mission_id}' does not belong to project '{project_id}'."
            )
        return mission

    def list_missions(
        self,
        project_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
    ) -> List[ProductionMission]:
        q = self.db.query(ProductionMission)
        if project_id:
            q = q.filter(ProductionMission.project_id == project_id)
        if status:
            q = q.filter(ProductionMission.status == status)
        return q.order_by(ProductionMission.created_at.desc()).limit(max(1, min(limit, 200))).all()

    def _record_event(
        self,
        mission: ProductionMission,
        event_type: str,
        *,
        scene_id: Optional[str] = None,
        from_status: Optional[str] = None,
        to_status: Optional[str] = None,
        actor: str = "SYSTEM",
        details: Optional[Dict[str, Any]] = None,
    ) -> MissionAuditEvent:
        evt = MissionAuditEvent(
            mission_id=mission.id,
            scene_id=scene_id,
            event_type=event_type,
            from_status=from_status,
            to_status=to_status,
            actor=actor,
            details_json=details or {},
        )
        self.db.add(evt)
        return evt

    def _transition(
        self,
        mission: ProductionMission,
        to_status: str,
        *,
        step_label: Optional[str] = None,
        progress_percent: Optional[int] = None,
        actor: str = "SYSTEM",
        pause_reason: Optional[str] = None,
        error_message: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> ProductionMission:
        if to_status not in MISSION_STATES:
            raise MissionStateError(f"Invalid mission state: '{to_status}'")
        prev = mission.status
        if prev == "CANCELLED" and to_status != "CANCELLED":
            raise MissionStateError("Cannot transition a CANCELLED mission without creating a new mission.")

        mission.status = to_status
        mission.current_step = step_label or to_status
        if progress_percent is not None:
            mission.progress_percent = max(0, min(100, int(progress_percent)))
        elif to_status != "PAUSED_FOR_USER":
            mission.progress_percent = max(
                mission.progress_percent if to_status not in ("FAILED", "CANCELLED") else 0,
                STATE_PROGRESS_DEFAULTS.get(to_status, mission.progress_percent),
            )
        if pause_reason is not None:
            mission.pause_reason = pause_reason
        elif to_status != "PAUSED_FOR_USER":
            mission.pause_reason = None
        if error_message is not None:
            mission.error_message = error_message

        self._record_event(
            mission,
            event_type="STATE_TRANSITION",
            from_status=prev,
            to_status=to_status,
            actor=actor,
            details=details or {"step": mission.current_step},
        )
        self.db.commit()
        self.db.refresh(mission)
        return mission

    # ------------------------------------------------------------------
    # Instruction parsing & creative blueprint construction
    # ------------------------------------------------------------------

    @staticmethod
    def _infer_duration_seconds(instruction: str, override: Optional[float]) -> float:
        if override and override > 0:
            return float(override)
        low = instruction.lower()
        if "two-minute" in low or "two minute" in low or "2 minute" in low or "2-minute" in low:
            return 120.0
        if "three-minute" in low or "3 minute" in low or "3-minute" in low:
            return 180.0
        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:sec|second|seconds)\b", low)
        if m:
            return max(10.0, min(600.0, float(m.group(1))))
        m_min = re.search(r"(\d+(?:\.\d+)?)\s*(?:min|minute|minutes)\b", low)
        if m_min:
            return max(15.0, min(600.0, float(m_min.group(1)) * 60.0))
        return 60.0

    @staticmethod
    def _infer_character_count(instruction: str, override: Optional[int]) -> int:
        if override and override >= 1:
            return min(6, override)
        low = instruction.lower()
        words_map = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
        for w, num in words_map.items():
            if f"{w} consistent character" in low or f"{w} character" in low:
                return num
        m = re.search(r"(\d+)\s+(?:consistent\s+)?characters?\b", low)
        if m:
            return max(1, min(6, int(m.group(1))))
        return 2

    @staticmethod
    def _infer_language(instruction: str, detected: str, override: Optional[str]) -> str:
        if override:
            return override
        low = instruction.lower()
        if "tamil" in low and "english" in low:
            return "ta-en"
        if "tamil" in low or any("\u0b80" <= ch <= "\u0bff" for ch in instruction):
            return "ta"
        return detected or "en"

    @staticmethod
    def _default_character_archetypes(count: int, category: str, language: str) -> List[CharacterProfile]:
        pool = [
            CharacterProfile(
                name="Kavi",
                archetype="Investigative Lead",
                species_or_type="HUMAN",
                appearance_description=(
                    "Young South Indian detective in mid-20s, expressive dark eyes, wavy shoulder-length hair, "
                    "sharp observant expression"
                ),
                clothing_and_accessories="Mustard-yellow canvas jacket over charcoal kurta, brass pocket watch",
                personality_traits=["curious", "calm under pressure", "witty"],
                voice_profile={"language": language, "pitch": 1.0, "speed": 1.0, "accent": "Chennai Tamil"},
                visual_seed=101,
            ),
            CharacterProfile(
                name="Mani",
                archetype="Resourceful Sidekick",
                species_or_type="HUMAN",
                appearance_description=(
                    "Cheerful agile tech-savvy friend in early 20s, curly hair, round glasses, warm smile"
                ),
                clothing_and_accessories="Teal utility vest, crossbody satchel with sketchbook and flashlight",
                personality_traits=["energetic", "loyal", "observant"],
                voice_profile={"language": language, "pitch": 1.08, "speed": 1.05, "accent": "Coimbatore Tamil"},
                visual_seed=202,
            ),
            CharacterProfile(
                name="Meera",
                archetype="Archivist & Historian",
                species_or_type="HUMAN",
                appearance_description=(
                    "Composed elder historian in late 40s, silver-streaked braided hair, steel-rimmed spectacles"
                ),
                clothing_and_accessories="Deep indigo handloom saree/coat, vintage leather notebook",
                personality_traits=["wise", "cryptic", "precise"],
                voice_profile={"language": language, "pitch": 0.94, "speed": 0.96, "accent": "Madurai Classical"},
                visual_seed=303,
            ),
            CharacterProfile(
                name="Vikram",
                archetype="Enigmatic Witness",
                species_or_type="HUMAN",
                appearance_description="Tall dramatic silhouette, neatly trimmed beard, lantern-lit expression",
                clothing_and_accessories="Long slate trenchcoat, rain-dampened scarf",
                personality_traits=["mysterious", "guarded", "sharp"],
                voice_profile={"language": language, "pitch": 0.9, "speed": 0.98, "accent": "Neutral"},
                visual_seed=404,
            ),
        ]
        while len(pool) < count:
            idx = len(pool) + 1
            pool.append(
                CharacterProfile(
                    name=f"Character_{idx}",
                    archetype="Supporting Character",
                    species_or_type="HUMAN",
                    appearance_description=f"Distinct supporting character #{idx} in matching cinematic palette",
                    clothing_and_accessories="Consistent signature wardrobe matching scene world",
                    personality_traits=["expressive"],
                    voice_profile={"language": language, "pitch": 1.0, "speed": 1.0},
                    visual_seed=400 + idx * 17,
                )
            )
        return pool[:count]

    def create_and_plan_mission(
        self,
        project_id: str,
        user_instruction: str,
        *,
        aspect_ratio: str = "9:16",
        target_duration_seconds: Optional[float] = None,
        scene_count: Optional[int] = None,
        character_count: Optional[int] = None,
        language: Optional[str] = None,
        style_preset: str = "CINEMATIC_ANIMATED",
        preferred_model: str = "Veo 3.1",
        max_credits_authorized: float = 100.0,
        max_revisions: int = 3,
        actor_role: str = "OWNER",
    ) -> ProductionMission:
        """
        Create a durable ProductionMission and run autonomous creative planning
        (Creator Brain -> Category Detection -> Concept -> Character Bible ->
        Emotional Arc -> Script -> Storyboard -> MissionScene Checkpoints).
        """
        project = self.db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project '{project_id}' not found.")

        brain_analysis = self.brain.analyze_mission_instruction(
            project_id=project_id,
            instruction=user_instruction,
            actor_role=actor_role,
        )
        if not brain_analysis["policy_allowed"]:
            raise MissionStateError(brain_analysis["policy_reason"] or "Creator Brain policy denied mission creation.")

        resolved_duration = self._infer_duration_seconds(user_instruction, target_duration_seconds)
        resolved_lang = self._infer_language(user_instruction, brain_analysis["detected_language"], language)
        resolved_chars = self._infer_character_count(user_instruction, character_count)
        resolved_scenes = scene_count or max(3, min(8, round(resolved_duration / 15.0) if resolved_duration >= 45 else 3))

        cat_result = self.category_detector.detect_category(
            transcript_text=user_instruction,
            scene_cut_count=resolved_scenes,
            duration_seconds=resolved_duration,
        )
        resolved_category = cat_result.primary_category.value

        mission = ProductionMission(
            project_id=project_id,
            user_instruction=user_instruction.strip(),
            content_category=resolved_category,
            target_duration_seconds=resolved_duration,
            aspect_ratio=aspect_ratio,
            language=resolved_lang,
            status="QUEUED",
            current_step="QUEUED",
            progress_percent=0,
            max_credits_authorized=max(0.0, float(max_credits_authorized)),
            max_revisions=max(1, int(max_revisions)),
        )
        self.db.add(mission)
        self.db.commit()
        self.db.refresh(mission)
        self._record_event(
            mission,
            event_type="MISSION_CREATED",
            to_status="QUEUED",
            actor=actor_role,
            details={
                "category": resolved_category,
                "language": resolved_lang,
                "target_duration_seconds": resolved_duration,
                "planned_scenes": resolved_scenes,
            },
        )
        self.db.commit()

        # Phase A: Planning Concept
        self._transition(mission, "PLANNING_CONCEPT", actor=actor_role)
        concept = self.concept_engine.generate_concept_from_direction(
            project_id=project_id,
            creative_direction=user_instruction,
            target_category=resolved_category,
            language=resolved_lang,
        )
        mission.concept_id = concept.id

        # Phase B: Designing Persistent Character Bibles in StoryUniverse
        self._transition(mission, "DESIGNING_CHARACTERS", actor=actor_role)
        universe = self.universe_manager.create_universe(
            project_id=project_id,
            profile=UniverseProfile(
                name=f"{concept.title[:60]} Universe",
                genre=resolved_category,
                description=user_instruction[:400],
            ),
        )
        mission.universe_id = universe.id

        char_profiles = self._default_character_archetypes(resolved_chars, resolved_category, resolved_lang)
        persisted_chars: List[CharacterBible] = []
        char_refs_snapshot: List[Dict[str, Any]] = []
        for cp in char_profiles:
            cb = self.universe_manager.add_character(universe.id, cp)
            persisted_chars.append(cb)
            char_refs_snapshot.append(
                {
                    "character_id": cb.id,
                    "name": cb.name,
                    "archetype": cb.archetype,
                    "appearance": cb.appearance_description,
                    "clothing": cb.clothing_and_accessories,
                    "visual_seed": cb.visual_seed,
                    "reference_image_path": None,
                }
            )
        mission.character_refs_json = char_refs_snapshot

        # Phase C: Writing Script with Emotional Arc
        self._transition(mission, "WRITING_SCRIPT", actor=actor_role)
        arc_plan = self.arc_designer.design_arc(
            genre_or_category=resolved_category,
            scene_count=resolved_scenes,
            duration_seconds=resolved_duration,
        )
        script = self.scriptwriter.write_script_from_concept(
            concept=concept,
            characters=persisted_chars,
            emotional_arc=arc_plan,
            language=resolved_lang,
        )
        mission.script_id = script.id

        # Phase D: Planning Storyboard & Scene Checkpoints
        self._transition(mission, "PLANNING_STORYBOARD", actor=actor_role)
        storyboards = self.storyboard_planner.plan_storyboard(
            script=script,
            characters=persisted_chars,
            style_preset=style_preset,
        )

        # Ensure exact planned scene count matches requested/planned count
        while len(storyboards) < resolved_scenes:
            next_num = len(storyboards) + 1
            extra_sb = Storyboard(
                script_id=script.id,
                scene_number=next_num,
                scene_heading=f"SCENE {next_num}: CONTINUATION",
                visual_description=f"Continuation beat #{next_num} advancing the story climax for: {user_instruction[:120]}",
                camera_direction="MEDIUM_TRACKING_SHOT",
                emotion_target="SUSPENSE" if "mystery" in resolved_category.lower() else "EXCITEMENT",
                character_ids=[c.id for c in persisted_chars],
                dialogue_line=script.synopsis[:140] if script.synopsis else user_instruction[:120],
                duration_seconds=round(resolved_duration / resolved_scenes, 2),
                visual_prompt=(
                    f"{style_preset.lower().replace('_', ' ')} cinematic continuation scene #{next_num}, "
                    f"consistent characters {', '.join(c.name for c in persisted_chars)}"
                ),
                audio_cue="ATMOSPHERIC_SCORE_PULSE",
            )
            self.db.add(extra_sb)
            self.db.commit()
            self.db.refresh(extra_sb)
            storyboards.append(extra_sb)

        char_consistency_block = " | ".join(
            f"{c['name']} ({c['appearance']}; wardrobe: {c['clothing']})"
            for c in char_refs_snapshot
        )
        per_scene_est_credits = self.DEFAULT_CREDITS_PER_SCENE
        total_est_credits = round(per_scene_est_credits * len(storyboards), 2)

        for idx, sb in enumerate(storyboards[:resolved_scenes], start=1):
            rich_prompt = (
                f"[{style_preset}] Scene {idx}/{len(storyboards[:resolved_scenes])}: "
                f"{sb.scene_heading}. Action: {sb.visual_description}. "
                f"Camera: {sb.camera_direction}, Emotion: {sb.emotion_target}. "
                f"Aspect Ratio: {aspect_ratio}. "
                f"Consistent Character Bible: {char_consistency_block}. "
                f"Core Story Context: {user_instruction[:160]}"
            )
            ms = MissionScene(
                mission_id=mission.id,
                storyboard_id=sb.id,
                scene_number=sb.scene_number,
                title=sb.scene_heading,
                visual_description=sb.visual_description,
                generation_prompt=rich_prompt,
                generation_method="TEXT_TO_VIDEO",
                selected_model=preferred_model,
                character_ref_ids_json=[c.id for c in persisted_chars],
                dependencies_json=[sb.scene_number - 1] if sb.scene_number > 1 else [],
                status="PENDING",
                duration_seconds=float(sb.duration_seconds or round(resolved_duration / resolved_scenes, 2)),
                credit_cost=per_scene_est_credits,
            )
            self.db.add(ms)

        mission.creative_brief_json = {
            "title": concept.title,
            "premise": concept.premise,
            "category": resolved_category,
            "style_preset": style_preset,
            "emotional_arc": arc_plan.arc_name,
            "brain_analysis": brain_analysis,
        }
        mission.audio_plan_json = {
            "language": resolved_lang,
            "subtitles_enabled": True,
            "subtitle_font": "Noto Sans Tamil",
            "music_mood": arc_plan.scene_states[0].recommended_audio_mood if arc_plan.scene_states else "AMBIENT",
            "loudness_target_lufs": -16.0,
            "dialogue_tracks": [
                {"scene_number": sb.scene_number, "dialogue": sb.dialogue_line or ""}
                for sb in storyboards[:resolved_scenes]
            ],
        }
        mission.editing_plan_json = {
            "aspect_ratio": aspect_ratio,
            "resolution_preset": "720p",
            "default_transition": "crossfade",
            "transition_duration_seconds": 0.35,
            "scene_count": len(storyboards[:resolved_scenes]),
        }
        mission.export_requirements_json = {
            "publishing_mode": "MANUAL_EXPORT",
            "approval_required": True,
            "package_format": "zip",
            "require_motion_verification": True,
        }
        mission.credits_estimated = total_est_credits

        self.db.commit()
        return self._transition(
            mission,
            "PREPARING_FLOW_SESSION",
            step_label="READY_FOR_FLOW_EXECUTION",
            actor=actor_role,
            details={"planned_scenes": len(storyboards[:resolved_scenes]), "estimated_credits": total_est_credits},
        )

    # ------------------------------------------------------------------
    # Flow session, credits & pause/resume/cancel lifecycle
    # ------------------------------------------------------------------

    def update_flow_session(
        self,
        mission_id: str,
        *,
        browser_conversation_id: Optional[str] = None,
        browser_status: Optional[str] = None,
        flow_project_url: Optional[str] = None,
        flow_account_status: Optional[str] = None,
        credit_allowance: Optional[float] = None,
        actor: str = "OPERATOR",
    ) -> ProductionMission:
        mission = self.get_mission(mission_id)
        if browser_conversation_id is not None:
            mission.browser_conversation_id = browser_conversation_id
        if browser_status is not None:
            mission.browser_status = browser_status
        if flow_project_url is not None:
            mission.flow_project_url = flow_project_url
        if flow_account_status is not None:
            mission.flow_account_status = flow_account_status
        if credit_allowance is not None:
            mission.credit_allowance = max(0.0, float(credit_allowance))

        self._record_event(
            mission,
            event_type="FLOW_SESSION_UPDATED",
            actor=actor,
            details={
                "browser_status": mission.browser_status,
                "flow_account_status": mission.flow_account_status,
                "credit_allowance": mission.credit_allowance,
            },
        )
        self.db.commit()
        self.db.refresh(mission)
        return mission

    def authorize_scene_credit_spend(
        self,
        mission_id: str,
        scene_number: int,
        estimated_cost: float = DEFAULT_CREDITS_PER_SCENE,
        actor: str = "OPERATOR",
    ) -> MissionScene:
        mission = self.get_mission(mission_id)
        scene = self._get_scene(mission.id, scene_number)

        if scene.status in SCENE_COMPLETED_STATUSES:
            # Already completed scene must never consume additional generation credits
            return scene

        projected = round(mission.credits_used + max(0.0, float(estimated_cost)), 2)
        if projected > mission.max_credits_authorized:
            reason = (
                f"CREDIT_CAP_REACHED: scene {scene_number} projected spend {projected:.1f} "
                f"exceeds max_credits_authorized={mission.max_credits_authorized:.1f}."
            )
            self._transition(
                mission,
                "PAUSED_FOR_USER",
                step_label="AWAITING_CREDIT_CONFIRMATION",
                actor=actor,
                pause_reason=reason,
                details={"projected_credits": projected, "max_credits_authorized": mission.max_credits_authorized},
            )
            raise MissionCreditLimitError(reason)

        if mission.credit_allowance is not None and projected > mission.credit_allowance:
            reason = (
                f"FLOW_ALLOWANCE_INSUFFICIENT: scene {scene_number} requires {estimated_cost:.1f} credits, "
                f"remaining observed allowance={mission.credit_allowance:.1f}."
            )
            self._transition(
                mission,
                "PAUSED_FOR_USER",
                step_label="AWAITING_CREDIT_ALLOWANCE",
                actor=actor,
                pause_reason=reason,
            )
            raise MissionCreditLimitError(reason)

        if mission.status not in ("GENERATING_SCENES", "DOWNLOADING_ASSETS", "IMPORTING_MEDIA"):
            self._transition(mission, "GENERATING_SCENES", actor=actor)

        scene.status = "GENERATING"
        scene.attempt_count += 1
        scene.credit_cost = max(0.0, float(estimated_cost))
        self.db.commit()
        self.db.refresh(scene)
        return scene

    def pause_mission(
        self,
        mission_id: str,
        reason: str,
        *,
        flow_account_status: Optional[str] = None,
        browser_status: Optional[str] = None,
        actor: str = "OWNER",
    ) -> ProductionMission:
        mission = self.get_mission(mission_id)
        if mission.status in TERMINAL_MISSION_STATUSES:
            raise MissionStateError(f"Cannot pause mission in terminal status '{mission.status}'.")
        if flow_account_status is not None:
            mission.flow_account_status = flow_account_status
        if browser_status is not None:
            mission.browser_status = browser_status
        return self._transition(
            mission,
            "PAUSED_FOR_USER",
            step_label=mission.current_step,
            actor=actor,
            pause_reason=reason,
            details={"reason": reason},
        )

    def resume_mission(self, mission_id: str, actor: str = "OWNER") -> ProductionMission:
        mission = self.get_mission(mission_id)
        if mission.status in TERMINAL_MISSION_STATUSES:
            raise MissionStateError(f"Cannot resume mission in terminal status '{mission.status}'.")

        scenes = sorted(mission.scenes, key=lambda s: s.scene_number)
        all_imported = bool(scenes) and all(s.status in SCENE_COMPLETED_STATUSES for s in scenes)
        next_status = "ASSEMBLING_TIMELINE" if all_imported else "GENERATING_SCENES"
        if mission.flow_account_status in ("LOGIN_REQUIRED", "UNVERIFIED") and not all_imported:
            next_status = "PREPARING_FLOW_SESSION"

        return self._transition(
            mission,
            next_status,
            step_label=next_status,
            actor=actor,
            details={
                "completed_scenes": [s.scene_number for s in scenes if s.status in SCENE_COMPLETED_STATUSES],
                "pending_scenes": [s.scene_number for s in scenes if s.status not in SCENE_COMPLETED_STATUSES],
            },
        )

    def cancel_mission(self, mission_id: str, reason: str = "Cancelled by owner", actor: str = "OWNER") -> ProductionMission:
        mission = self.get_mission(mission_id)
        if mission.status == "COMPLETED":
            raise MissionStateError("Cannot cancel an already COMPLETED mission.")
        return self._transition(
            mission,
            "CANCELLED",
            step_label="CANCELLED",
            actor=actor,
            error_message=reason,
            details={"reason": reason},
        )

    # ------------------------------------------------------------------
    # Scene checkpoint & genuine-motion verified import
    # ------------------------------------------------------------------

    def _get_scene(self, mission_id: str, scene_number: int) -> MissionScene:
        scene = (
            self.db.query(MissionScene)
            .filter(
                MissionScene.mission_id == mission_id,
                MissionScene.scene_number == scene_number,
            )
            .first()
        )
        if not scene:
            raise ValueError(f"Scene #{scene_number} not found in mission '{mission_id}'.")
        return scene

    def retry_scene(self, mission_id: str, scene_number: int, actor: str = "OWNER") -> MissionScene:
        mission = self.get_mission(mission_id)
        if mission.status in TERMINAL_MISSION_STATUSES:
            raise MissionStateError(f"Cannot retry scene on terminal mission '{mission.status}'.")
        scene = self._get_scene(mission.id, scene_number)
        if scene.attempt_count >= scene.max_attempts:
            raise MissionStateError(
                f"Scene #{scene_number} reached max_attempts={scene.max_attempts}; bounded retry cap enforced."
            )
        prev = scene.status
        scene.status = "PENDING"
        scene.error_code = None
        scene.error_message = None
        self._record_event(
            mission,
            event_type="SCENE_RETRY_QUEUED",
            scene_id=scene.id,
            from_status=prev,
            to_status="PENDING",
            actor=actor,
            details={"scene_number": scene_number, "attempt_count": scene.attempt_count},
        )
        self.db.commit()
        self.db.refresh(scene)
        return scene

    def ingest_scene_clip(
        self,
        mission_id: str,
        scene_number: int,
        file_path: str,
        *,
        credits_charged: float = 0.0,
        flow_generation_label: Optional[str] = None,
        selected_model: Optional[str] = None,
        verify_genuine_motion: bool = True,
        actor: str = "OPERATOR",
    ) -> MissionScene:
        """
        Verify a downloaded scene clip is real moving video (never a static still),
        ingest it safely into the mission's project via MediaIngestionService,
        and checkpoint MissionScene without double-charging credits on retries.
        """
        mission = self.get_mission(mission_id)
        if mission.status == "CANCELLED":
            raise MissionStateError("Cannot ingest scene clips into a CANCELLED mission.")

        scene = self._get_scene(mission.id, scene_number)
        src = Path(file_path).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Downloaded scene clip not found: {src}")

        # Idempotent skip if exact scene clip already imported cleanly
        if scene.status in SCENE_COMPLETED_STATUSES and scene.downloaded_path == str(src) and scene.imported_source_media_id:
            return scene

        # Credit limit enforcement before charging newly downloaded scene
        if credits_charged > 0:
            projected = round(mission.credits_used + credits_charged, 2)
            if projected > mission.max_credits_authorized:
                raise MissionCreditLimitError(
                    f"Credits charged ({projected:.1f}) exceed max_credits_authorized={mission.max_credits_authorized:.1f}."
                )

        if verify_genuine_motion:
            qa_report = self.qa_verifier.verify_genuine_scene_video(src)
            scene.qa_report_json = qa_report.model_dump(mode="json")
            if not qa_report.passed:
                scene.status = "FAILED"
                scene.error_code = "GENUINE_MOTION_QA_FAILED"
                scene.error_message = "; ".join(qa_report.issues)
                self._record_event(
                    mission,
                    event_type="SCENE_QA_REJECTED",
                    scene_id=scene.id,
                    to_status="FAILED",
                    actor=actor,
                    details={"issues": qa_report.issues, "file_path": str(src)},
                )
                self.db.commit()
                raise ValueError(f"Scene #{scene_number} rejected by genuine-video QA: {scene.error_message}")
        else:
            meta_report = self.qa_verifier.verify_render(
                video_path=src,
                expected_duration=0.0,
                expected_width=self.qa_verifier.ffprobe.extract(src).video_stream.width,
                expected_height=self.qa_verifier.ffprobe.extract(src).video_stream.height,
                require_audio=False,
                require_motion_frames=False,
                duration_tolerance_seconds=9999.0,
            )
            scene.qa_report_json = meta_report.model_dump(mode="json")

        self._transition(mission, "IMPORTING_MEDIA", actor=actor, details={"scene_number": scene_number})

        ingest_result = self.ingestion.import_local_media(
            project_id=mission.project_id,
            file_path=str(src),
            trigger_workflow=False,
            require_temporal=False,
        )
        source_media_id = ingest_result.get("media_id") or ingest_result.get("source_media_id")
        sha_val = ingest_result.get("sha256_hash") or ingest_result.get("sha256")
        sm = self.db.query(SourceMedia).filter(SourceMedia.id == source_media_id).first()
        if not sm or sm.project_id != mission.project_id:
            raise PermissionError("Ingested SourceMedia failed project isolation check.")

        history = list(scene.version_history_json or [])
        history.append(
            {
                "imported_at": _utc_now().isoformat(),
                "source_media_id": source_media_id,
                "sha256": sha_val,
                "file_path": str(src),
                "model": selected_model or scene.selected_model,
            }
        )

        scene.downloaded_path = str(src)
        scene.imported_source_media_id = source_media_id
        scene.imported_sha256 = sha_val
        scene.duration_seconds = float(ingest_result.get("duration_seconds") or scene.duration_seconds)
        if flow_generation_label:
            scene.flow_generation_label = flow_generation_label
        if selected_model:
            scene.selected_model = selected_model
        if credits_charged > 0 and not ingest_result.get("deduplicated"):
            scene.credit_cost = credits_charged
            mission.credits_used = round(mission.credits_used + credits_charged, 2)
        scene.version_history_json = history
        scene.error_code = None
        scene.error_message = None
        scene.status = "IMPORTED"

        self._record_event(
            mission,
            event_type="SCENE_IMPORTED",
            scene_id=scene.id,
            to_status="IMPORTED",
            actor=actor,
            details={
                "scene_number": scene_number,
                "source_media_id": source_media_id,
                "sha256": sha_val,
            },
        )
        self.db.commit()
        self.db.refresh(scene)
        return scene

    # ------------------------------------------------------------------
    # Multi-scene final assembly, QA, Critic & Approval Gate
    # ------------------------------------------------------------------

    def assemble_and_verify_render(
        self,
        mission_id: str,
        *,
        bgm_path: Optional[str] = None,
        burn_subtitles: bool = True,
        auto_tts_dialogue: bool = False,
        verify_genuine_motion: bool = True,
        actor: str = "SYSTEM",
    ) -> Dict[str, Any]:
        mission = self.get_mission(mission_id)
        if mission.status == "CANCELLED":
            raise MissionStateError("Cannot render a CANCELLED mission.")

        scenes = sorted(mission.scenes, key=lambda s: s.scene_number)
        if not scenes:
            raise MissionGateError("Mission has no planned scenes.")

        missing = [s.scene_number for s in scenes if s.status not in SCENE_COMPLETED_STATUSES or not s.imported_source_media_id]
        if missing:
            raise MissionGateError(
                f"All scenes must be verified & imported before final assembly. Missing scenes: {missing}"
            )

        # Resolve per-scene dialogue & clip paths strictly via DB SourceMedia inside mission.project_id
        audio_plan_dialogues = {
            item["scene_number"]: item.get("dialogue", "")
            for item in (mission.audio_plan_json or {}).get("dialogue_tracks", [])
        }
        # Enrich from project approved Script if detailed character dialogue exists
        from backend.app.db.models import Script, ContentConcept
        approved_script = (
            self.db.query(Script)
            .join(ContentConcept, Script.concept_id == ContentConcept.id)
            .filter(ContentConcept.project_id == mission.project_id)
            .order_by(Script.created_at.desc())
            .first()
        )
        if approved_script and approved_script.dialogue_json:
            for sc_dict in approved_script.dialogue_json:
                sc_num = sc_dict.get("scene_number")
                dialogues = sc_dict.get("dialogue", [])
                if dialogues:
                    full_scene_text = " ".join(f"{d.get('text', '')}" for d in dialogues)
                    if full_scene_text.strip():
                        audio_plan_dialogues[sc_num] = full_scene_text.strip()
        clip_specs: List[SceneClipSpec] = []
        primary_source_media_id: Optional[str] = None
        per_scene_dur = round(mission.target_duration_seconds / len(scenes), 2) if (mission.target_duration_seconds and len(scenes) > 0) else None
        for idx, sc in enumerate(scenes):
            sm = (
                self.db.query(SourceMedia)
                .filter(
                    SourceMedia.id == sc.imported_source_media_id,
                    SourceMedia.project_id == mission.project_id,
                )
                .first()
            )
            if not sm:
                raise PermissionError(f"Scene #{sc.scene_number} SourceMedia missing or outside mission project.")
            if primary_source_media_id is None:
                primary_source_media_id = sm.id
            clip_file = self.ingestion.storage.get_file_path(sm.storage_path)
            if not clip_file.is_file():
                clip_file = Path(sm.storage_path)
            if not clip_file.is_file() and sc.downloaded_path:
                clip_file = Path(sc.downloaded_path)
            clip_specs.append(
                SceneClipSpec(
                    scene_number=sc.scene_number,
                    clip_path=str(clip_file),
                    title=sc.title,
                    duration=per_scene_dur,
                    dialogue_text=audio_plan_dialogues.get(sc.scene_number, ""),
                    transition="crossfade" if idx > 0 else "cut",
                    transition_duration=0.3,
                    language=mission.language,
                )
            )

        self._transition(mission, "GENERATING_AUDIO", actor=actor)
        self._transition(mission, "ASSEMBLING_TIMELINE", actor=actor)

        edl = None
        if mission.edl_id:
            edl = self.db.query(EditDecisionList).filter(EditDecisionList.id == mission.edl_id).first()
        if not edl:
            total_planned_dur = sum(s.duration_seconds for s in scenes)
            res_map = {"9:16": "720x1280", "16:9": "1280x720", "1:1": "720x720", "4:5": "720x900"}
            edl = EditDecisionList(
                project_id=mission.project_id,
                source_media_id=primary_source_media_id,
                title=(mission.creative_brief_json or {}).get("title", "Autopilot Production")[:250],
                start_time=0.0,
                end_time=round(total_planned_dur, 2),
                duration_seconds=round(total_planned_dur, 2),
                target_aspect_ratio=mission.aspect_ratio,
                target_resolution=res_map.get(mission.aspect_ratio, "720x1280"),
                subtitle_enabled=burn_subtitles,
                transition_type="CROSSFADE",
            )
            self.db.add(edl)
            self.db.commit()
            self.db.refresh(edl)
            mission.edl_id = edl.id

        self._transition(mission, "RENDERING_FINAL", actor=actor)

        next_version = edl.current_version + 1
        try:
            rendered = self.assembler.assemble_story(
                scenes=clip_specs,
                project_id=mission.project_id,
                edl_id=edl.id,
                version_number=next_version,
                target_aspect_ratio=mission.aspect_ratio,
                resolution_preset="720p",
                bgm_path=Path(bgm_path) if bgm_path else None,
                burn_subtitles=burn_subtitles,
                subtitle_font=edl.subtitle_font_name or "Noto Sans Tamil",
                auto_tts_dialogue=auto_tts_dialogue,
                verify_genuine_motion=verify_genuine_motion,
                edl_snapshot={"mission_id": mission.id, "user_instruction": mission.user_instruction},
            )
        except Exception as exc:
            mission.revision_count += 1
            if mission.revision_count < mission.max_revisions:
                self._transition(
                    mission,
                    "REVISION_REQUIRED",
                    actor=actor,
                    error_message=str(exc),
                    details={"revision_count": mission.revision_count, "max_revisions": mission.max_revisions},
                )
            else:
                self._transition(
                    mission,
                    "FAILED",
                    actor=actor,
                    error_message=f"Render/QA failed after max_revisions={mission.max_revisions}: {exc}",
                )
            raise

        self._transition(mission, "VERIFYING_QA", actor=actor)

        qa_dict = rendered["qa_report"]
        render_version = RenderVersion(
            edl_id=edl.id,
            version_number=rendered["version_number"],
            storage_path=rendered["storage_path"],
            sha256_hash=qa_dict["sha256_hash"],
            file_size_bytes=qa_dict["file_size_bytes"],
            duration_seconds=qa_dict["duration_seconds"],
            width=qa_dict["width"],
            height=qa_dict["height"],
            aspect_ratio=mission.aspect_ratio,
            frame_rate=qa_dict["frame_rate"],
            video_codec=qa_dict["video_codec"],
            audio_codec=qa_dict["audio_codec"],
            qa_report=qa_dict,
        )
        edl.current_version = rendered["version_number"]
        self.db.add(render_version)
        self.db.commit()
        self.db.refresh(render_version)

        critic_review = self.critic.evaluate_render_qa(
            render_version_id=render_version.id,
            qa_report={
                "status": "PASSED" if qa_dict.get("passed") else "FAILED",
                "decode_check": qa_dict.get("details", {}).get("decode_pass") == "OK",
                "black_frames": 0,
            },
            iteration_number=mission.revision_count + 1,
        )

        mission.final_render_version_id = render_version.id
        mission.qa_report_json = qa_dict
        mission.creative_review_json = {
            "critic_review_id": critic_review.id,
            "overall_score": critic_review.overall_score,
            "verdict": critic_review.verdict,
            "strengths": critic_review.strengths,
            "weaknesses": critic_review.weaknesses,
        }

        if critic_review.verdict != "APPROVED_FOR_REVIEW" and mission.revision_count < mission.max_revisions:
            mission.revision_count += 1
            self.db.commit()
            return self._transition(
                mission,
                "REVISION_REQUIRED",
                actor=actor,
                details={"critic_verdict": critic_review.verdict, "revision_count": mission.revision_count},
            ).__dict__

        # Mark scenes QA_PASSED
        for sc in scenes:
            sc.status = "QA_PASSED"

        # Section 20 Safe Approval Center & Manual Export Package
        title = (mission.creative_brief_json or {}).get("title", "Autopilot Short")[:240]
        approval_req = self.approval_service.create_approval_request(
            db=self.db,
            project_id=mission.project_id,
            render_version_id=render_version.id,
            title=title,
            description=mission.user_instruction[:500],
            language=mission.language,
            category=mission.content_category,
            publishing_mode="MANUAL_EXPORT",
            actor_role="SYSTEM",
        )
        approval_id = approval_req.id
        export_pkg = self.approval_service.export_manual_package(
            db=self.db,
            approval_id=approval_id,
            preserve_review_state=True,
        )
        export_zip_full = str(self.approval_service.storage.get_file_path(export_pkg.package_zip_path))

        mission.approval_request_id = approval_id
        mission.final_export_path = export_zip_full
        self.db.commit()

        self._transition(
            mission,
            "AWAITING_APPROVAL",
            actor=actor,
            details={
                "render_version_id": render_version.id,
                "approval_request_id": approval_id,
                "export_zip_path": export_zip_full,
            },
        )

        return {
            "mission_id": mission.id,
            "status": mission.status,
            "render_version_id": render_version.id,
            "mp4_path": rendered["mp4_path"],
            "thumbnail_path": rendered.get("thumbnail_path"),
            "approval_request_id": approval_id,
            "approval_status": "AWAITING_REVIEW",
            "export_zip_path": export_zip_full,
            "qa_report": qa_dict,
            "critic_score": critic_review.overall_score,
        }

    def complete_mission(self, mission_id: str, actor: str = "OWNER") -> ProductionMission:
        """
        Strict completion gate: never allows COMPLETED unless all scenes are imported & verified,
        final RenderVersion passed QA, ApprovalRequest exists, and export ZIP package is on disk.
        """
        mission = self.get_mission(mission_id)
        scenes = sorted(mission.scenes, key=lambda s: s.scene_number)
        if not scenes or any(s.status not in SCENE_COMPLETED_STATUSES for s in scenes):
            raise MissionGateError("Cannot complete mission: one or more scenes are not verified & imported.")
        if not mission.final_render_version_id:
            raise MissionGateError("Cannot complete mission: final_render_version_id is missing.")
        if not (mission.qa_report_json or {}).get("passed"):
            raise MissionGateError("Cannot complete mission: final RenderQA has not passed.")
        if not mission.approval_request_id:
            raise MissionGateError("Cannot complete mission: Section 20 ApprovalRequest has not been created.")
        if not mission.final_export_path or not Path(mission.final_export_path).is_file():
            raise MissionGateError("Cannot complete mission: verified manual export ZIP package missing on disk.")

        approval = self.db.query(ApprovalRequest).filter(ApprovalRequest.id == mission.approval_request_id).first()
        rv = self.db.query(RenderVersion).filter(RenderVersion.id == mission.final_render_version_id).first()

        mission.completed_at = _utc_now()
        mission.completion_report_json = {
            "mission_id": mission.id,
            "project_id": mission.project_id,
            "status": "COMPLETED",
            "scene_count": len(scenes),
            "credits_used": mission.credits_used,
            "render_version_id": mission.final_render_version_id,
            "final_mp4_path": rv.storage_path if rv else None,
            "final_export_zip": mission.final_export_path,
            "approval_request_id": mission.approval_request_id,
            "approval_status": approval.status if approval else None,
            "completed_at": mission.completed_at.isoformat(),
        }
        self.db.commit()
        return self._transition(
            mission,
            "COMPLETED",
            step_label="COMPLETED",
            progress_percent=100,
            actor=actor,
            details=mission.completion_report_json,
        )

    def build_dashboard_snapshot(self, mission_id: str, project_id: Optional[str] = None) -> Dict[str, Any]:
        """Return serialized mission dashboard state from persisted DB records (no fake numbers)."""
        mission = self.get_mission(mission_id, project_id=project_id)
        scenes = sorted(mission.scenes, key=lambda s: s.scene_number)
        rv = (
            self.db.query(RenderVersion).filter(RenderVersion.id == mission.final_render_version_id).first()
            if mission.final_render_version_id
            else None
        )
        approval = (
            self.db.query(ApprovalRequest).filter(ApprovalRequest.id == mission.approval_request_id).first()
            if mission.approval_request_id
            else None
        )
        events = (
            self.db.query(MissionAuditEvent)
            .filter(MissionAuditEvent.mission_id == mission.id)
            .order_by(MissionAuditEvent.created_at.desc())
            .limit(40)
            .all()
        )
        return {
            "mission_id": mission.id,
            "project_id": mission.project_id,
            "user_instruction": mission.user_instruction,
            "status": mission.status,
            "current_step": mission.current_step,
            "progress_percent": mission.progress_percent,
            "pause_reason": mission.pause_reason,
            "error_message": mission.error_message,
            "content_category": mission.content_category,
            "target_duration_seconds": mission.target_duration_seconds,
            "aspect_ratio": mission.aspect_ratio,
            "language": mission.language,
            "creative_brief": mission.creative_brief_json or {},
            "characters": mission.character_refs_json or [],
            "audio_plan": mission.audio_plan_json or {},
            "editing_plan": mission.editing_plan_json or {},
            "export_requirements": mission.export_requirements_json or {},
            "browser_session": {
                "browser_conversation_id": mission.browser_conversation_id,
                "browser_status": mission.browser_status,
                "flow_project_url": mission.flow_project_url,
                "flow_account_status": mission.flow_account_status,
            },
            "credits": {
                "credit_allowance": mission.credit_allowance,
                "credits_estimated": mission.credits_estimated,
                "credits_used": mission.credits_used,
                "max_credits_authorized": mission.max_credits_authorized,
            },
            "revision_count": mission.revision_count,
            "max_revisions": mission.max_revisions,
            "temporal_workflow_id": mission.temporal_workflow_id,
            "temporal_run_id": mission.temporal_run_id,
            "scenes": [
                {
                    "id": s.id,
                    "scene_number": s.scene_number,
                    "title": s.title,
                    "visual_description": s.visual_description,
                    "generation_prompt": s.generation_prompt,
                    "generation_method": s.generation_method,
                    "selected_model": s.selected_model,
                    "status": s.status,
                    "duration_seconds": s.duration_seconds,
                    "credit_cost": s.credit_cost,
                    "attempt_count": s.attempt_count,
                    "max_attempts": s.max_attempts,
                    "downloaded_path": s.downloaded_path,
                    "imported_source_media_id": s.imported_source_media_id,
                    "imported_sha256": s.imported_sha256,
                    "qa_report": s.qa_report_json,
                    "error_code": s.error_code,
                    "error_message": s.error_message,
                    "version_history": s.version_history_json or [],
                }
                for s in scenes
            ],
            "final_output": {
                "render_version_id": mission.final_render_version_id,
                "mp4_path": rv.storage_path if rv else None,
                "sha256_hash": rv.sha256_hash if rv else None,
                "duration_seconds": rv.duration_seconds if rv else None,
                "qa_report": mission.qa_report_json,
                "creative_review": mission.creative_review_json,
                "approval_request_id": mission.approval_request_id,
                "approval_status": approval.status if approval else None,
                "final_export_path": mission.final_export_path,
            },
            "audit_events": [
                {
                    "id": e.id,
                    "event_type": e.event_type,
                    "from_status": e.from_status,
                    "to_status": e.to_status,
                    "actor": e.actor,
                    "details": e.details_json or {},
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in events
            ],
            "created_at": mission.created_at.isoformat() if mission.created_at else None,
            "updated_at": mission.updated_at.isoformat() if mission.updated_at else None,
            "completed_at": mission.completed_at.isoformat() if mission.completed_at else None,
        }
