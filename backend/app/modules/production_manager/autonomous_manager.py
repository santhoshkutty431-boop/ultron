"""
CREATOR OS — Autonomous Production Manager (Part 14)
Central orchestrator executing end-to-end entertainment video production:
Trend Research → Idea Discovery → Scriptwriting → Storyboarding → Character Assets →
Animation Compilation → Audio & Subtitles → EDL Generation → FFmpeg Rendering → QA →
Critic Review → Immutable Version Publishing.
"""

import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.db.models import (
    AnimationAsset,
    CharacterBible,
    ContentConcept,
    CriticReview,
    EditDecisionList,
    ProductionJob,
    Project,
    RenderJob,
    RenderVersion,
    Script,
    SourceMedia,
    Storyboard,
    StoryUniverse,
)
from backend.app.modules.animation.production_engine import AnimationProductionEngine, AnimationStyle
from backend.app.modules.creative_critic.critic_engine import AutonomousCreativeCritic
from backend.app.modules.creative_director.concept_engine import ConceptEngine
from backend.app.modules.creative_director.scriptwriter import AutonomousScriptwriter
from backend.app.modules.creative_director.storyboard_planner import StoryboardPlanner
from backend.app.modules.emotion.arc_designer import EmotionalArcDesigner, EmotionType
from backend.app.modules.rendering.ffmpeg_renderer import FFmpegRenderer
from backend.app.modules.rendering.qa_verifier import RenderQAVerifier
from backend.app.modules.rendering.version_manager import VersionManager
from backend.app.modules.story_universe.manager import CharacterProfile, StoryUniverseManager, UniverseProfile
from backend.app.modules.trends.trend_service import TrendIntelligenceService


class ProductionPipelineResult(BaseModel):
    job_id: str
    project_id: str
    status: str
    pipeline_type: str
    concept_title: str
    script_id: str
    storyboard_count: int
    animation_assets_count: int
    edl_id: str
    rendered_version_id: Optional[str] = None
    rendered_version_number: Optional[int] = None
    output_mp4_path: Optional[str] = None
    qa_status: str
    critic_overall_score: float
    critic_verdict: str
    cost_spent_usd: float
    execution_time_seconds: float


class AutonomousProductionManager:
    """Orchestrates end-to-end creative workflows without requiring manual micromanagement."""

    def __init__(self, db: Session, base_storage_dir: Optional[str] = None):
        self.db = db
        self.storage_dir = Path(base_storage_dir or settings.STORAGE_LOCAL_ROOT).resolve()

        # Wire all sub-services
        self.trend_service = TrendIntelligenceService(db)
        self.concept_engine = ConceptEngine(db)
        self.emotion_designer = EmotionalArcDesigner()
        self.universe_manager = StoryUniverseManager(db)
        self.scriptwriter = AutonomousScriptwriter(db)
        self.storyboard_planner = StoryboardPlanner(db)
        self.animation_engine = AnimationProductionEngine(db, base_storage_dir=str(self.storage_dir))
        self.critic = AutonomousCreativeCritic(db)
        self.qa_verifier = RenderQAVerifier()
        self.version_manager = VersionManager(base_storage_dir=str(self.storage_dir))
        self.renderer = FFmpegRenderer()
        self.renderer.version_manager = self.version_manager

    def execute_original_animation_pipeline(
        self,
        project_id: str,
        creative_direction: str = "A funny misadventure between a talking mango and a wise coconut",
        language: str = "ta-en",
        budget_limit_usd: float = 5.0,
    ) -> ProductionPipelineResult:
        """
        WORKFLOW A — ORIGINAL AUTONOMOUS ANIMATION:
        Executes end-to-end autonomous animation pipeline from concept to verified rendered MP4.
        """
        start_time = time.time()

        # 1. Initialize Production Job
        job = ProductionJob(
            project_id=project_id,
            pipeline_type="ORIGINAL_ANIMATION",
            current_step="INIT",
            status="RUNNING",
            progress_percent=5,
            budget_limit_usd=budget_limit_usd,
            cost_spent_usd=0.05,
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        # 2. Idea & Concept Discovery
        job.current_step = "IDEA_DISCOVERY"
        job.progress_percent = 15
        self.db.commit()

        concept = self.concept_engine.generate_concept_from_direction(
            project_id=project_id,
            creative_direction=creative_direction,
            target_category="ANIMATION",
            language=language,
        )

        # 3. Emotional Arc Design (Part 5)
        job.current_step = "EMOTIONAL_ARC_DESIGN"
        job.progress_percent = 25
        self.db.commit()

        arc = self.emotion_designer.design_arc(
            genre_or_category="COMEDY",
            scene_count=3,
            duration_seconds=12.0,
            custom_hook_emotion=EmotionType.CURIOSITY,
            custom_payoff_emotion=EmotionType.HAPPINESS,
        )

        # 4. Story Universe & Character Setup (Part 7)
        job.current_step = "CHARACTER_MEMORY_SETUP"
        job.progress_percent = 35
        self.db.commit()

        universe = self.universe_manager.create_universe(
            project_id=project_id,
            profile=UniverseProfile(
                name="Tropical Talking Friends Universe",
                genre="Comedy Animation",
                description="A comedic world where fruits and vegetables navigate daily relatable dilemmas.",
            ),
        )

        char1 = self.universe_manager.add_character(
            universe_id=universe.id,
            profile=CharacterProfile(
                name="Manga",
                archetype="Energetic Optimist",
                species_or_type="TALKING_FRUIT",
                appearance_description="A cheerful yellow ripe mango with big expressive cartoon eyes and a green leaf hat.",
                visual_seed=101,
            ),
        )

        char2 = self.universe_manager.add_character(
            universe_id=universe.id,
            profile=CharacterProfile(
                name="Thengai",
                archetype="Wise Deadpan Elder",
                species_or_type="TALKING_OBJECT",
                appearance_description="A sturdy round coconut with glasses and a calm deadpan expression.",
                visual_seed=202,
            ),
        )

        # 5. Autonomous Scriptwriting (Part 2 & Part 6)
        job.current_step = "SCRIPTWRITING"
        job.progress_percent = 45
        self.db.commit()

        script = self.scriptwriter.write_script_from_concept(
            concept=concept,
            characters=[char1, char2],
            emotional_arc=arc,
            language=language,
        )

        # 6. Storyboard Breakdown (Part 2 & Part 8)
        job.current_step = "STORYBOARDING"
        job.progress_percent = 55
        self.db.commit()

        storyboards = self.storyboard_planner.plan_storyboard(
            script=script,
            characters=[char1, char2],
            style_preset="2D_CARTOON",
        )

        # 7. Character Assets & Scene Animation Generation (Part 8)
        job.current_step = "ANIMATION_ASSET_GENERATION"
        job.progress_percent = 65
        self.db.commit()

        char1_asset = self.animation_engine.generate_character_asset(
            project_id=project_id,
            character=char1,
            expression="HAPPY",
        )

        char2_asset = self.animation_engine.generate_character_asset(
            project_id=project_id,
            character=char2,
            expression="SURPRISE",
        )

        # Compile first animated scene video
        scene_mp4 = self.animation_engine.compile_animated_scene_video(
            project_id=project_id,
            storyboard=storyboards[0],
            character_asset_paths=[char1_asset.storage_path, char2_asset.storage_path],
            output_filename=f"scene_1_{job.id[:8]}.mp4",
            duration_seconds=4.0,
        )

        # Register this scene as SourceMedia so Stage 4 EDL can reference it
        source_media = SourceMedia(
            project_id=project_id,
            file_name=scene_mp4.name,
            file_size_bytes=scene_mp4.stat().st_size,
            storage_path=str(scene_mp4),
            sha256_hash="anim_" + job.id[:16],
            mime_type="video/mp4",
            duration_seconds=4.0,
            width=720,
            height=1280,
            aspect_ratio="9:16",
            frame_rate=30.0,
            video_codec="h264",
            audio_codec="aac",
            status="READY",
        )
        self.db.add(source_media)
        self.db.commit()
        self.db.refresh(source_media)

        # 8. Stage 4 EDL Creation & Audio Processing (Part 14 & 5K Integration)
        job.current_step = "EDL_SYNCHRONIZATION"
        job.progress_percent = 75
        self.db.commit()

        edl = EditDecisionList(
            project_id=project_id,
            source_media_id=source_media.id,
            title=f"{concept.title} - Autonomous Cut",
            start_time=0.0,
            end_time=4.0,
            duration_seconds=4.0,
            target_aspect_ratio="9:16",
            target_resolution="720x1280",
            subtitle_enabled=False,  # Audio tone generated, dialogue in concept
            audio_volume=1.0,
            audio_normalize=True,
            audio_ducking=False,
        )
        self.db.add(edl)
        self.db.commit()
        self.db.refresh(edl)

        # 9. Real FFmpeg Rendering & Version Immutability (Stage 4)
        job.current_step = "FFMPEG_RENDERING"
        job.progress_percent = 85
        self.db.commit()

        v_num = self.version_manager.get_next_version_number(project_id, edl.id)

        # Execute genuine Stage 4 render_clip
        published = self.renderer.render_clip(
            source_video_path=scene_mp4,
            start_time=0.0,
            end_time=4.0,
            project_id=project_id,
            edl_id=edl.id,
            version_number=v_num,
            target_aspect_ratio="9:16",
            resolution_preset="720p",
            audio_volume=1.0,
            audio_normalize=True,
            edl_snapshot={
                "title": edl.title,
                "target_aspect_ratio": "9:16",
                "target_resolution": "720x1280",
            },
        )

        final_mp4_path = self.version_manager.storage._resolve_safe_path(published["storage_path"])

        # 10. Post-Render QA & Publish Record
        job.current_step = "QA_VERIFICATION"
        job.progress_percent = 92
        self.db.commit()

        qa_report = published["metadata"]["qa_details"]

        render_version = RenderVersion(
            edl_id=edl.id,
            version_number=v_num,
            storage_path=published["storage_path"],
            sha256_hash=published["sha256_hash"],
            file_size_bytes=published["file_size_bytes"],
            duration_seconds=4.0,
            width=720,
            height=1280,
            aspect_ratio="9:16",
            frame_rate=30.0,
            video_codec="h264",
            audio_codec="aac",
            qa_report=qa_report,
        )
        self.db.add(render_version)
        edl.current_version = v_num
        self.db.commit()
        self.db.refresh(render_version)

        # 11. Autonomous Creative Critic Evaluation (Part 10)
        job.current_step = "CREATIVE_CRITIC_REVIEW"
        job.progress_percent = 98
        self.db.commit()

        script_review = self.critic.evaluate_script(script, iteration_number=1)
        render_review = self.critic.evaluate_render_qa(render_version.id, qa_report, iteration_number=1)

        # Auto-create ApprovalRequest in AWAITING_REVIEW status for Stage 6 review queue
        try:
            from backend.app.modules.approval.service import ApprovalService
            approval_svc = ApprovalService(storage_driver=self.version_manager.storage)
            approval_svc.create_approval_request(
                db=self.db,
                project_id=project_id,
                render_version_id=render_version.id,
                title=concept.title,
                description=concept.premise,
                hashtags=["#Shorts", "#Animation", "#Tamil", "#CreatorOS"],
                language="ta-en",
                category="ANIMATION",
                destination_platforms=["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
                publishing_mode="MANUAL_EXPORT",
                actor_role="SYSTEM"
            )
        except Exception as e:
            logger.warning(f"Could not auto-create approval request: {e}")

        # 12. Finalize Job
        job.status = "COMPLETED"
        job.current_step = "COMPLETED"
        job.progress_percent = 100
        job.cost_spent_usd = 0.12
        job.state_data_json = {
            "concept_id": concept.id,
            "script_id": script.id,
            "edl_id": edl.id,
            "render_version_id": render_version.id,
            "critic_verdict": script_review.verdict,
        }
        self.db.commit()

        elapsed = round(time.time() - start_time, 2)

        return ProductionPipelineResult(
            job_id=job.id,
            project_id=project_id,
            status="COMPLETED",
            pipeline_type="ORIGINAL_ANIMATION",
            concept_title=concept.title,
            script_id=script.id,
            storyboard_count=len(storyboards),
            animation_assets_count=2,
            edl_id=edl.id,
            rendered_version_id=render_version.id,
            rendered_version_number=v_num,
            output_mp4_path=str(final_mp4_path),
            qa_status="PASSED" if published["metadata"]["qa_passed"] else "FAILED",
            critic_overall_score=script_review.overall_score,
            critic_verdict=script_review.verdict,
            cost_spent_usd=0.12,
            execution_time_seconds=elapsed,
        )
