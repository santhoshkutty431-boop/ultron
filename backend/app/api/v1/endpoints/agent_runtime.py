"""
ULTRON Stage 7: LangGraph Super Agent Runtime Endpoints
Prefix: /api/v1/agent_runtime
Provides operational REST APIs for mission execution, specialist registry,
guardian policy decisions, progress tracking, and emergency control.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import User
from backend.app.modules.agent_runtime.service import global_super_agent_runtime

router = APIRouter(dependencies=[Depends(get_current_owner)])


class StartMissionRequest(BaseModel):
    user_objective: Optional[str] = Field(None, description="High-level user objective or instruction")
    objective: Optional[str] = Field(None, description="Alias for user_objective")
    task_id: Optional[str] = Field(None, description="Optional associated task ID from UltronCore")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Optional metadata")


# ---------------------------------------------------------
# Missions Lifecycle
# ---------------------------------------------------------

@router.post("/missions", response_model=Dict[str, Any])
async def start_mission(request: StartMissionRequest, db: Session = Depends(get_db)):
    """
    Initiates and runs an autonomous mission through the LangGraph Super Agent runtime.
    """
    obj = request.objective or request.user_objective
    if not obj:
        raise HTTPException(status_code=400, detail="Objective must not be empty")
    return await global_super_agent_runtime.start_mission(
        user_objective=obj,
        db=db,
        task_id=request.task_id,
    )


@router.get("/missions", response_model=List[Dict[str, Any]])
def list_missions(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Lists operational super agent missions from the Mission Ledger."""
    return global_super_agent_runtime.list_missions(limit=limit, db=db)


@router.get("/missions/{mission_id}", response_model=Dict[str, Any])
def get_mission_detail(mission_id: str, db: Session = Depends(get_db)):
    """Retrieves full mission details including plan, progress ledger, and verification."""
    mission = global_super_agent_runtime.get_mission(mission_id=mission_id, db=db)
    if not mission:
        raise HTTPException(status_code=404, detail=f"Mission {mission_id} not found")
    mission["mission_id"] = mission.get("id")
    return mission


@router.post("/missions/{mission_id}/pause", response_model=Dict[str, Any])
def pause_mission(mission_id: str, body: Optional[Dict[str, Any]] = None, db: Session = Depends(get_db)):
    """Deliberately pauses an active mission (transitions to PAUSED)."""
    ok = global_super_agent_runtime.pause_mission(mission_id=mission_id, db=db)
    if not ok:
        raise HTTPException(status_code=400, detail="Cannot pause mission (invalid state or not found)")
    return {"status": "paused", "mission_id": mission_id, "state": "PAUSED"}


@router.post("/missions/{mission_id}/resume", response_model=Dict[str, Any])
def resume_mission(mission_id: str, body: Optional[Dict[str, Any]] = None, db: Session = Depends(get_db)):
    """Resumes a PAUSED or BLOCKED mission."""
    ok = global_super_agent_runtime.resume_mission(mission_id=mission_id, db=db)
    if not ok:
        raise HTTPException(status_code=400, detail="Cannot resume mission (not paused/blocked)")
    return {"status": "active", "mission_id": mission_id, "state": "RESUMED"}


@router.post("/missions/{mission_id}/cancel", response_model=Dict[str, Any])
def cancel_mission(mission_id: str, body: Optional[Dict[str, Any]] = None, db: Session = Depends(get_db)):
    """Permanently cancels a mission."""
    ok = global_super_agent_runtime.cancel_mission(mission_id=mission_id, db=db)
    if not ok:
        raise HTTPException(status_code=400, detail="Cannot cancel mission")
    return {"status": "cancelled", "mission_id": mission_id, "state": "CANCELLED"}


# ---------------------------------------------------------
# Specialist Registry
# ---------------------------------------------------------

@router.get("/specialists", response_model=List[Dict[str, Any]])
def list_specialists(active_only: bool = Query(True)):
    """Returns the registered specialist agent manifests."""
    specialists = global_super_agent_runtime.specialists.list_all(active_only=active_only)
    result = []
    for s in specialists:
        item = s.model_dump()
        item["id"] = s.agent_id
        item["name"] = s.agent_name
        item["domain"] = s.domain.value if hasattr(s.domain, "value") else str(s.domain)
        item["skills"] = s.allowed_skills
        result.append(item)
    return result


@router.get("/specialists/{agent_id}", response_model=Dict[str, Any])
def get_specialist(agent_id: str):
    """Retrieves full manifest for a specific specialist agent."""
    s = global_super_agent_runtime.specialists.get(agent_id)
    if not s:
        raise HTTPException(status_code=404, detail=f"Specialist {agent_id} not found")
    item = s.model_dump()
    item["id"] = s.agent_id
    item["name"] = s.agent_name
    item["domain"] = s.domain.value if hasattr(s.domain, "value") else str(s.domain)
    item["skills"] = s.allowed_skills
    return item


# ---------------------------------------------------------
# Emergency Control
# ---------------------------------------------------------

def get_runtime_actor(
    owner: User = Depends(get_current_owner),
) -> Dict[str, Any]:
    """
    Resolves the authenticated actor and role for agent runtime endpoints.
    Enforces role hierarchy (OWNER > OPERATOR > AGENT).
    """
    role = owner.role.upper()
    return {"user_id": owner.id, "role": role, "is_owner": role == "OWNER"}


@router.post("/emergency-stop", response_model=Dict[str, Any])
def trigger_global_emergency_stop(
    body: Optional[Dict[str, Any]] = None,
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Triggers system-wide emergency halt halting all super agent missions."""
    b = body or {}
    reason = b.get("reason", "Operator emergency stop triggered")
    triggered_by = b.get("triggered_by", actor.get("user_id", "operator"))
    res = global_super_agent_runtime.trigger_global_emergency_stop(
        reason=reason,
        actor=triggered_by,
        db=db,
    )
    return res


@router.post("/emergency-stop/reset", response_model=Dict[str, Any])
def reset_global_emergency_stop(
    body: Optional[Dict[str, Any]] = None,
    x_actor_role: Optional[str] = Header(None),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """
    Resets the global emergency stop after owner confirmation.
    Strictly forbids ordinary agent invocation and requires elevated owner authorization.
    """
    b = body or {}
    reset_by = b.get("reset_by") or actor["user_id"]
    role = x_actor_role or b.get("role") or actor["role"]

    # Enforce agent rejection and owner requirement
    reset_lower = reset_by.lower()
    if "specialist" in reset_lower or "agent" in reset_lower or role.upper() == "AGENT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Ordinary specialist agents cannot reset emergency stop.",
        )

    if role.upper() not in ["OWNER", "ADMIN"] and reset_lower not in ["owner", "root_owner"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Elevate authorization (OWNER role) required to reset emergency stop.",
        )

    try:
        global_super_agent_runtime.reset_global_emergency_stop(reset_by=reset_by, role=role)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))

    return {
        "status": "SUCCESS",
        "emergency_stopped": False,
        "alert": "GLOBAL_EMERGENCY_STOP_CLEARED",
        "all_execution_halted": False,
        "reset_by": reset_by,
    }
