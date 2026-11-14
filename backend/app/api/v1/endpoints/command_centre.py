"""
ULTRON Stage 13: Command Centre REST API Endpoints

Provides HTTP interfaces for:
- Executive System Status & Health Telemetry
- Real Emergency Stop & Circuit Breaker Control
- Owner Resumption Authorization
- JARVIS Multilingual Chat (English, Tamil, Tanglish)
- Active Reasoning Model Switcher
- Live Operational Timeline & Audit Trails
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import User
from backend.app.modules.command_centre.db_models import UltronCommandAuditRecord
from backend.app.modules.command_centre.emergency_stop import global_emergency_stop
from backend.app.modules.command_centre.service import global_command_centre_service

router = APIRouter(dependencies=[Depends(get_current_owner)])


# ─── Pydantic Request Models ───────────────────────────────────────────────────

class EmergencyStopRequest(BaseModel):
    reason: str = Field(default="Manual emergency stop triggered via Command Centre.")


class ResumeRequest(BaseModel):
    reason: str = Field(default="Safety verified. Normal operations resumed.")


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, description="User utterance to JARVIS")
    session_id: str = Field(default="default_command_session")
    user_id: str = Field(default="master_creator")
    image_base64: Optional[str] = Field(None, description="Optional attached image base64 data for vision analysis")
    file_name: Optional[str] = Field(None, description="Optional attached file name")
    file_content_base64: Optional[str] = Field(None, description="Optional attached file content base64")
    execution_mode: str = Field(
        default="execute",
        pattern="^(execute|plan)$",
        description="Execute eligible local capability calls through the agent runtime, or only create a plan.",
    )


class StopMissionRequest(BaseModel):
    mission_id: Optional[str] = Field(None, description="Mission ID to stop, or all active if omitted")


class SwitchModelRequest(BaseModel):
    model_id: str = Field(..., description="Target model ID e.g. gemini-2.5-pro, claude-3-7-sonnet, ollama-llama-3.3-local, qwen2.5:7b")


class ClusterExecRequest(BaseModel):
    command: str = Field(..., min_length=1, description="Command to execute across cluster nodes")
    node: Optional[str] = Field("all", description="Target node ID (node-1..node-5 or 'all')")
    timeout: Optional[int] = Field(60, ge=1, le=300)
    approval_id: Optional[str] = Field(None, description="Human approval ID if two-man rule required")


class ClusterImageRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Image generation prompt")
    width: Optional[int] = Field(1024, ge=256, le=2048)
    height: Optional[int] = Field(1024, ge=256, le=2048)
    model: Optional[str] = Field("flux", description="Generation model (flux, turbo)")


# ─── Endpoints ─────────────────────────────────────────────────────────────────

async def _refresh_cluster_status(db: Session) -> None:
    """Refresh cached per-node status from the gateway before reporting live telemetry."""
    try:
        from backend.app.modules.ai_intelligence.service import global_model_service
        global_model_service.initialize(db=db)
        adapter = global_model_service.registry.get_adapter("instabox_cluster")
        if adapter and hasattr(adapter, "check_health"):
            await adapter.check_health()
    except Exception:
        # The status aggregator will report cached/offline cluster telemetry.
        return

@router.get("/status", summary="Executive System Status & Telemetry")
async def get_system_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns aggregated real-time status across all ULTRON subsystems and hardware."""
    try:
        await _refresh_cluster_status(db)
        return global_command_centre_service.get_system_status(db=db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/telemetry", summary="Hardware & Resource Telemetry")
async def get_telemetry(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns CPU, RAM, Disk, and hardware backpressure telemetry."""
    try:
        await _refresh_cluster_status(db)
        status_data = global_command_centre_service.get_system_status(db=db)
        return {
            "hardware": status_data["hardware"],
            "operational_mode": status_data["operational_mode"],
            "alert_level": status_data["alert_level"],
            "is_emergency_stopped": status_data["is_emergency_stopped"],
            "timestamp": status_data["timestamp"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/emergency-stop", summary="Trigger System-Wide Emergency Stop")
async def trigger_emergency_stop(request: EmergencyStopRequest, db: Session = Depends(get_db), owner: User = Depends(get_current_owner)) -> Dict[str, Any]:
    """
    Hard execution halt: Trips capability router circuit breaker, terminates active workers,
    and locks system state to EMERGENCY_STOPPED.
    """
    try:
        return global_emergency_stop.trigger_emergency_stop(
            reason=request.reason,
            initiated_by=owner.id,
            db=db,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/resume", summary="Authorize System Resumption (Owner Gated)")
async def resume_system(request: ResumeRequest, db: Session = Depends(get_db), owner: User = Depends(get_current_owner)) -> Dict[str, Any]:
    """
    Resumes system operations from emergency stop.
    Strictly requires Human Owner authorization.
    """
    try:
        return global_emergency_stop.resume_system(
            approver=owner.id,
            reason=request.reason,
            db=db,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat", summary="JARVIS Multilingual Conversation Dialogue")
async def chat_with_jarvis(request: ChatMessageRequest, db: Session = Depends(get_db), owner: User = Depends(get_current_owner)) -> Dict[str, Any]:
    """
    Direct interactive dialogue with JARVIS conversational persona.
    Supports English, Tamil, and Tanglish with single-point clarification.
    """
    try:
        return global_command_centre_service.process_chat_message(
            message=request.message,
            session_id=request.session_id,
            user_id=owner.id,
            image_base64=request.image_base64,
            file_name=request.file_name,
            file_content_base64=request.file_content_base64,
            execution_mode=request.execution_mode,
            db=db,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stop-mission", summary="Stop Active Mission (Cooperative Cancel)")
async def stop_mission(request: StopMissionRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Gracefully halts a running mission without tripping emergency stop."""
    try:
        return global_command_centre_service.stop_mission(mission_id=request.mission_id, db=db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/model-switch", summary="Switch Active Reasoning Engine")
async def switch_model(request: SwitchModelRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Switches active LLM reasoning model across local (Ollama) and cloud (Gemini, Claude, GPT)."""
    try:
        return global_command_centre_service.switch_reasoning_model(model_id=request.model_id, db=db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/timeline", summary="Live Operational Event Timeline")
async def get_timeline(limit: int = Query(50, ge=1, le=200)) -> Dict[str, Any]:
    """Returns chronologically ordered live operational events across all subsystems."""
    try:
        events = global_command_centre_service.get_event_timeline(limit=limit)
        return {"total_events": len(events), "events": events}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/audits", summary="Command Centre Audit History")
async def get_audit_history(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns persistent audit log of emergency stops, resumptions, model switches, and approvals."""
    try:
        records = db.query(UltronCommandAuditRecord).order_by(UltronCommandAuditRecord.created_at.desc()).limit(limit).all()
        return {"audits": [r.to_dict() for r in records], "total": len(records)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cluster/telemetry", summary="InstaBox 5-Node SuperCluster Telemetry")
async def get_cluster_telemetry(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns real-time health, latency, active models, and per-node telemetry for the 5-node cluster."""
    try:
        from backend.app.modules.ai_intelligence.service import global_model_service
        global_model_service.initialize(db=db)
        adapter = global_model_service.registry.get_adapter("instabox_cluster")
        if not adapter or not hasattr(adapter, "get_cluster_telemetry"):
            raise HTTPException(status_code=503, detail="InstaBox Cluster adapter is not active.")
        if hasattr(adapter, "check_health"):
            await adapter.check_health()
        return adapter.get_cluster_telemetry()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cluster/exec", summary="Execute Remote Cluster Command (Guardian Section 20 Gated)")
async def execute_cluster_command(request: ClusterExecRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Executes a shell command across the InstaBox Linux microVM cluster.
    STRICTLY GATED by Guardian Section 20: Requires Owner authorization or approved Two-Man Rule ID.
    """
    try:
        from backend.app.modules.ai_intelligence.service import global_model_service
        global_model_service.initialize(db=db)
        adapter = global_model_service.registry.get_adapter("instabox_cluster")
        if not adapter or not hasattr(adapter, "execute_node_command"):
            raise HTTPException(status_code=503, detail="InstaBox Cluster adapter is not active.")
        return await adapter.execute_node_command(
            command=request.command,
            node=request.node or "all",
            timeout=request.timeout or 60,
            # Never trust an approval claim supplied in the request body.
            is_owner_authorized=False,
            approval_id=request.approval_id,
        )
    except HTTPException:
        raise
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cluster/generate-image", summary="Generate Image via Cluster Multimodal Hub")
async def generate_cluster_image(request: ClusterImageRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Generates an image using the cluster's FLUX / SDXL Pollinations multimodal engine."""
    try:
        from backend.app.modules.ai_intelligence.service import global_model_service
        global_model_service.initialize(db=db)
        adapter = global_model_service.registry.get_adapter("instabox_cluster")
        if not adapter or not hasattr(adapter, "generate_image"):
            raise HTTPException(status_code=503, detail="InstaBox Cluster adapter is not active.")
        return await adapter.generate_image(
            prompt=request.prompt,
            width=request.width or 1024,
            height=request.height or 1024,
            model=request.model or "flux",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
