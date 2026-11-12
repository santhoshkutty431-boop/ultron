from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import Project, User
from backend.app.db.session import get_db
from backend.app.modules.mission.service import (
    MissionCreditLimitError,
    MissionGateError,
    MissionStateError,
    ProductionMissionService,
)
from backend.app.modules.workflows.temporal_client import (
    TemporalUnavailableError,
    TemporalWorkflowService,
)

router = APIRouter()


class MissionCreateRequest(BaseModel):
    project_id: str
    user_instruction: str = Field(..., min_length=5)
    aspect_ratio: str = "9:16"
    target_duration_seconds: Optional[float] = None
    scene_count: Optional[int] = Field(default=None, ge=1, le=12)
    character_count: Optional[int] = Field(default=None, ge=1, le=6)
    language: Optional[str] = None
    style_preset: str = "CINEMATIC_ANIMATED"
    preferred_model: str = "Veo 3.1"
    max_credits_authorized: float = Field(default=100.0, ge=0.0)
    max_revisions: int = Field(default=3, ge=1, le=5)
    start_temporal_workflow: bool = False


class FlowSessionUpdateRequest(BaseModel):
    browser_conversation_id: Optional[str] = None
    browser_status: Optional[str] = None
    flow_project_url: Optional[str] = None
    flow_account_status: Optional[str] = None
    credit_allowance: Optional[float] = Field(default=None, ge=0.0)


class AuthorizeSceneRequest(BaseModel):
    estimated_cost: float = Field(default=20.0, ge=0.0)


class IngestSceneRequest(BaseModel):
    file_path: str
    credits_charged: float = Field(default=0.0, ge=0.0)
    flow_generation_label: Optional[str] = None
    selected_model: Optional[str] = None
    verify_genuine_motion: bool = True


class PauseCancelRequest(BaseModel):
    reason: str = Field(default="Paused by owner", min_length=1)
    flow_account_status: Optional[str] = None
    browser_status: Optional[str] = None


class AssembleMissionRequest(BaseModel):
    bgm_path: Optional[str] = None
    burn_subtitles: bool = True
    auto_tts_dialogue: bool = False
    verify_genuine_motion: bool = True
    dispatch_temporal: bool = False


def _assert_project_owner(db: Session, project_id: str, owner_id: str) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found.")
    if project.owner_id != owner_id:
        raise HTTPException(status_code=403, detail="Forbidden: project belongs to another owner.")
    return project


@router.post("/plan", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
def create_and_plan_mission(
    req: MissionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    _assert_project_owner(db, req.project_id, current_user.id)
    svc = ProductionMissionService(db)
    try:
        mission = svc.create_and_plan_mission(
            project_id=req.project_id,
            user_instruction=req.user_instruction,
            aspect_ratio=req.aspect_ratio,
            target_duration_seconds=req.target_duration_seconds,
            scene_count=req.scene_count,
            character_count=req.character_count,
            language=req.language,
            style_preset=req.style_preset,
            preferred_model=req.preferred_model,
            max_credits_authorized=req.max_credits_authorized,
            max_revisions=req.max_revisions,
            actor_role="OWNER",
        )
        if req.start_temporal_workflow:
            temporal = TemporalWorkflowService()
            wf_info = temporal.start_workflow(
                workflow_name="AutonomousMissionWorkflow",
                payload={"mission_id": mission.id, "project_id": mission.project_id, "wait_for_scenes": True},
                workflow_id=f"mission-{mission.id}",
                require_worker=False,
            )
            mission.temporal_workflow_id = wf_info.get("workflow_id")
            mission.temporal_run_id = wf_info.get("run_id")
            db.commit()
        return svc.build_dashboard_snapshot(mission.id, project_id=req.project_id)
    except TemporalUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except MissionStateError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("", response_model=List[Dict[str, Any]])
def list_missions(
    project_id: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    if project_id:
        _assert_project_owner(db, project_id, current_user.id)
    owned_project_ids = {
        p.id for p in db.query(Project).filter(Project.owner_id == current_user.id).all()
    }
    svc = ProductionMissionService(db)
    missions = svc.list_missions(project_id=project_id, status=status_filter, limit=limit)
    return [
        svc.build_dashboard_snapshot(m.id, project_id=m.project_id)
        for m in missions
        if m.project_id in owned_project_ids
    ]


@router.get("/{mission_id}", response_model=Dict[str, Any])
def get_mission_dashboard(
    mission_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    _assert_project_owner(db, mission.project_id, current_user.id)
    return svc.build_dashboard_snapshot(mission.id, project_id=mission.project_id)


@router.post("/{mission_id}/flow-session", response_model=Dict[str, Any])
def update_flow_session(
    mission_id: str,
    req: FlowSessionUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        updated = svc.update_flow_session(
            mission_id=mission.id,
            browser_conversation_id=req.browser_conversation_id,
            browser_status=req.browser_status,
            flow_project_url=req.flow_project_url,
            flow_account_status=req.flow_account_status,
            credit_allowance=req.credit_allowance,
            actor="OWNER",
        )
        return svc.build_dashboard_snapshot(updated.id, project_id=updated.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/{mission_id}/scenes/{scene_number}/authorize", response_model=Dict[str, Any])
def authorize_scene_spend(
    mission_id: str,
    scene_number: int,
    req: AuthorizeSceneRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        scene = svc.authorize_scene_credit_spend(
            mission_id=mission.id,
            scene_number=scene_number,
            estimated_cost=req.estimated_cost,
            actor="OWNER",
        )
        return {"mission_id": mission.id, "scene_number": scene.scene_number, "status": scene.status}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except MissionCreditLimitError as exc:
        raise HTTPException(status_code=402, detail=str(exc))


@router.post("/{mission_id}/scenes/{scene_number}/ingest", response_model=Dict[str, Any])
def ingest_scene_clip(
    mission_id: str,
    scene_number: int,
    req: IngestSceneRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        scene = svc.ingest_scene_clip(
            mission_id=mission.id,
            scene_number=scene_number,
            file_path=req.file_path,
            credits_charged=req.credits_charged,
            flow_generation_label=req.flow_generation_label,
            selected_model=req.selected_model,
            verify_genuine_motion=req.verify_genuine_motion,
            actor="OWNER",
        )
        return {
            "mission_id": mission.id,
            "scene_number": scene.scene_number,
            "status": scene.status,
            "imported_source_media_id": scene.imported_source_media_id,
            "imported_sha256": scene.imported_sha256,
            "qa_report": scene.qa_report_json,
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except MissionCreditLimitError as exc:
        raise HTTPException(status_code=402, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/{mission_id}/scenes/{scene_number}/retry", response_model=Dict[str, Any])
def retry_scene(
    mission_id: str,
    scene_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        scene = svc.retry_scene(mission.id, scene_number, actor="OWNER")
        return {"mission_id": mission.id, "scene_number": scene.scene_number, "status": scene.status}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except MissionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/{mission_id}/pause", response_model=Dict[str, Any])
def pause_mission(
    mission_id: str,
    req: PauseCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        updated = svc.pause_mission(
            mission.id,
            reason=req.reason,
            flow_account_status=req.flow_account_status,
            browser_status=req.browser_status,
            actor="OWNER",
        )
        return svc.build_dashboard_snapshot(updated.id, project_id=updated.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except MissionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/{mission_id}/resume", response_model=Dict[str, Any])
def resume_mission(
    mission_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        updated = svc.resume_mission(mission.id, actor="OWNER")
        return svc.build_dashboard_snapshot(updated.id, project_id=updated.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except MissionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/{mission_id}/cancel", response_model=Dict[str, Any])
def cancel_mission(
    mission_id: str,
    req: PauseCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        updated = svc.cancel_mission(mission.id, reason=req.reason, actor="OWNER")
        return svc.build_dashboard_snapshot(updated.id, project_id=updated.project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except MissionStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/{mission_id}/assemble", response_model=Dict[str, Any])
def assemble_mission_video(
    mission_id: str,
    req: AssembleMissionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        if req.dispatch_temporal:
            temporal = TemporalWorkflowService()
            wf_info = temporal.start_workflow(
                workflow_name="AutonomousMissionWorkflow",
                payload={
                    "mission_id": mission.id,
                    "project_id": mission.project_id,
                    "auto_assemble": True,
                    "bgm_path": req.bgm_path,
                    "burn_subtitles": req.burn_subtitles,
                    "auto_tts_dialogue": req.auto_tts_dialogue,
                    "verify_genuine_motion": req.verify_genuine_motion,
                },
                workflow_id=f"mission-assemble-{mission.id}-{mission.revision_count}",
                require_worker=True,
            )
            mission.temporal_workflow_id = wf_info.get("workflow_id")
            mission.temporal_run_id = wf_info.get("run_id")
            db.commit()
            return {"status": "DISPATCHED", "temporal": wf_info, "mission_id": mission.id}

        return svc.assemble_and_verify_render(
            mission_id=mission.id,
            bgm_path=req.bgm_path,
            burn_subtitles=req.burn_subtitles,
            auto_tts_dialogue=req.auto_tts_dialogue,
            verify_genuine_motion=req.verify_genuine_motion,
            actor="OWNER",
        )
    except TemporalUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except MissionGateError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/{mission_id}/export-zip")
def download_mission_export_zip(
    mission_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    _assert_project_owner(db, mission.project_id, current_user.id)
    if not mission.final_export_path or not Path(mission.final_export_path).is_file():
        raise HTTPException(status_code=404, detail="Manual export ZIP package not yet generated for this mission.")
    zip_path = Path(mission.final_export_path)
    return FileResponse(
        path=str(zip_path),
        filename=zip_path.name,
        media_type="application/zip",
    )


@router.post("/{mission_id}/complete", response_model=Dict[str, Any])
def complete_mission(
    mission_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
        _assert_project_owner(db, mission.project_id, current_user.id)
        completed = svc.complete_mission(mission.id, actor="OWNER")
        return svc.build_dashboard_snapshot(completed.id, project_id=completed.project_id)
    except MissionGateError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/{mission_id}/export-zip")
def download_mission_export_zip(
    mission_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    svc = ProductionMissionService(db)
    try:
        mission = svc.get_mission(mission_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    _assert_project_owner(db, mission.project_id, current_user.id)
    if not mission.final_export_path or not Path(mission.final_export_path).is_file():
        raise HTTPException(status_code=404, detail="Manual export ZIP package not yet generated for this mission.")
    zip_path = Path(mission.final_export_path)
    return FileResponse(
        path=str(zip_path),
        filename=zip_path.name,
        media_type="application/zip",
    )
