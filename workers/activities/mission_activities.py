"""
CREATOR OS — Durable Temporal Mission Activities
Idempotent, heartbeat-reporting activities backing AutonomousMissionWorkflow.
"""

from typing import Any, Dict, Optional
from temporalio import activity

from backend.app.db.models import ProductionMission
from backend.app.db.session import SessionLocal
from backend.app.modules.mission.service import ProductionMissionService


def _safe_heartbeat(detail: str) -> None:
    try:
        activity.heartbeat(detail)
    except Exception:
        pass


@activity.defn
def plan_mission_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """
    Idempotent mission planning activity.
    If mission_id already exists with planned scenes, returns existing snapshot without duplicating work.
    """
    owns_db = db is None
    if owns_db:
        db = SessionLocal()
    assert db is not None
    try:
        _safe_heartbeat("Planning creative concept, characters & storyboard")
        svc = ProductionMissionService(db)
        mission_id = payload.get("mission_id")
        if mission_id:
            existing = db.query(ProductionMission).filter(ProductionMission.id == mission_id).first()
            if existing and existing.scenes:
                return svc.build_dashboard_snapshot(existing.id, project_id=existing.project_id)

        mission = svc.create_and_plan_mission(
            project_id=payload["project_id"],
            user_instruction=payload["user_instruction"],
            aspect_ratio=payload.get("aspect_ratio", "9:16"),
            target_duration_seconds=payload.get("target_duration_seconds"),
            scene_count=payload.get("scene_count"),
            character_count=payload.get("character_count"),
            language=payload.get("language"),
            style_preset=payload.get("style_preset", "CINEMATIC_ANIMATED"),
            preferred_model=payload.get("preferred_model", "Veo 3.1"),
            max_credits_authorized=float(payload.get("max_credits_authorized", 100.0)),
            max_revisions=int(payload.get("max_revisions", 3)),
            actor_role=payload.get("actor_role", "OPERATOR"),
        )
        _safe_heartbeat(f"Mission {mission.id} planned ({len(mission.scenes)} scenes)")
        return svc.build_dashboard_snapshot(mission.id, project_id=mission.project_id)
    finally:
        if owns_db:
            db.close()


@activity.defn
def prepare_flow_session_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """Updates mission browser & Flow account metadata idempotently."""
    owns_db = db is None
    if owns_db:
        db = SessionLocal()
    assert db is not None
    try:
        _safe_heartbeat("Updating Google Flow browser session metadata")
        svc = ProductionMissionService(db)
        mission = svc.update_flow_session(
            mission_id=payload["mission_id"],
            browser_conversation_id=payload.get("browser_conversation_id"),
            browser_status=payload.get("browser_status"),
            flow_project_url=payload.get("flow_project_url"),
            flow_account_status=payload.get("flow_account_status"),
            credit_allowance=payload.get("credit_allowance"),
            actor=payload.get("actor", "OPERATOR"),
        )
        return svc.build_dashboard_snapshot(mission.id, project_id=mission.project_id)
    finally:
        if owns_db:
            db.close()


@activity.defn
def checkpoint_scene_clip_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """Verifies downloaded Flow scene clip (genuine video motion) & imports idempotently."""
    owns_db = db is None
    if owns_db:
        db = SessionLocal()
    assert db is not None
    try:
        scene_num = int(payload["scene_number"])
        _safe_heartbeat(f"Verifying genuine motion & importing Scene #{scene_num}")
        svc = ProductionMissionService(db)
        scene = svc.ingest_scene_clip(
            mission_id=payload["mission_id"],
            scene_number=scene_num,
            file_path=payload["file_path"],
            credits_charged=float(payload.get("credits_charged", 0.0)),
            flow_generation_label=payload.get("flow_generation_label"),
            selected_model=payload.get("selected_model"),
            verify_genuine_motion=bool(payload.get("verify_genuine_motion", True)),
            actor=payload.get("actor", "OPERATOR"),
        )
        return {
            "mission_id": scene.mission_id,
            "scene_id": scene.id,
            "scene_number": scene.scene_number,
            "status": scene.status,
            "imported_source_media_id": scene.imported_source_media_id,
            "imported_sha256": scene.imported_sha256,
        }
    finally:
        if owns_db:
            db.close()


@activity.defn
def assemble_and_verify_mission_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """
    Executes multi-scene FFmpeg assembly, bilingual subtitles, audio mix, RenderQA,
    Critic review, and Section 20 MANUAL_EXPORT + AWAITING_REVIEW package creation.
    """
    owns_db = db is None
    if owns_db:
        db = SessionLocal()
    assert db is not None
    try:
        mission_id = payload["mission_id"]
        _safe_heartbeat(f"Assembling multi-scene timeline & running QA for mission {mission_id}")
        svc = ProductionMissionService(db)
        result = svc.assemble_and_verify_render(
            mission_id=mission_id,
            bgm_path=payload.get("bgm_path"),
            burn_subtitles=bool(payload.get("burn_subtitles", True)),
            auto_tts_dialogue=bool(payload.get("auto_tts_dialogue", False)),
            verify_genuine_motion=bool(payload.get("verify_genuine_motion", True)),
            actor=payload.get("actor", "TEMPORAL_WORKER"),
        )
        _safe_heartbeat(f"Mission {mission_id} ready in Approval Center ({result['approval_request_id']})")
        return result
    finally:
        if owns_db:
            db.close()
