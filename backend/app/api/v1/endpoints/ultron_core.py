"""
ULTRON Stage 6: Central Core REST API Endpoints
Prefix: /api/v1/core
Provides operational endpoints for Core status, request processing, task lifecycle control,
and the permanent Build Progression Simulator.
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.modules.ultron_core.core_service import global_ultron_core
from backend.app.modules.ultron_core.schemas import CoreStatus, TaskStatus, TaskPriority

router = APIRouter(dependencies=[Depends(get_current_owner)])


class CoreProcessRequest(BaseModel):
    user_input: str = Field(..., description="User query or command")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Optional task context")


class RecordBuildEventRequest(BaseModel):
    stage_id: str = Field(..., description="Stage identifier (e.g. stage_06)")
    component_id: Optional[str] = Field(None, description="Subcomponent identifier")
    event_type: str = Field("IMPLEMENTATION", description="INSPECTION, IMPLEMENTATION, TESTING, INTEGRATION, ERROR, RECOVERY, VERIFICATION")
    state: str = Field("ACTIVE", description="IDLE, ACTIVE, DONE, ERROR, FALLBACK")
    message: str = Field(..., description="Descriptive event message")
    source: str = Field("SYSTEM", description="TELEMETRY, TEST, GIT, MANUAL, DEMO")
    file_ref: Optional[str] = Field(None, description="Affected file path")
    error_ref: Optional[str] = Field(None, description="Error identifier if applicable")
    is_simulated: bool = Field(False, description="Whether event is simulated demo or real telemetry")


class UpdateComponentStatusRequest(BaseModel):
    status: str = Field(..., description="New status: IDLE, ACTIVE, DONE, ERROR, FALLBACK")


# ---------------------------------------------------------
# Core Intelligence & Request Flow
# ---------------------------------------------------------

@router.get("/status", response_model=CoreStatus)
def get_core_status(db: Session = Depends(get_db)):
    """Returns the live status of ULTRON Core, active reasoning model, and subsystem health."""
    return global_ultron_core.get_status(db)


@router.post("/request", response_model=Dict[str, Any])
def process_user_request(request: CoreProcessRequest, db: Session = Depends(get_db)):
    """
    Submits a user request to ULTRON Core.
    Triggers intent analysis, fast-path direct response, or complex objective assessment with Section 20 policy gating.
    """
    return global_ultron_core.process_request(
        user_input=request.user_input,
        db=db,
        context=request.context,
    )


# ---------------------------------------------------------
# Task Lifecycle Management
# ---------------------------------------------------------

@router.get("/tasks", response_model=List[Dict[str, Any]])
def list_tasks(
    status_filter: Optional[str] = Query(None, description="Filter by status (e.g. EXECUTING, COMPLETED, WAITING_APPROVAL)"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Lists persistent ULTRON tasks with status, priority, and progress."""
    tasks = global_ultron_core.task_lifecycle.list_tasks(status_filter=status_filter, limit=limit, db=db)
    return [
        {
            "id": t.id,
            "parent_task_id": t.parent_task_id,
            "user_objective": t.user_objective,
            "status": t.status,
            "priority": t.priority,
            "current_step": t.current_step,
            "selected_model": t.selected_model,
            "selected_skills": t.selected_skills,
            "selected_connectors": t.selected_connectors,
            "recovery_attempts": t.recovery_attempts,
            "errors": t.errors,
            "created_at": t.created_at.isoformat() if t.created_at else None,
            "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        }
        for t in tasks
    ]


@router.get("/tasks/{task_id}", response_model=Dict[str, Any])
def get_task_detail(task_id: str, db: Session = Depends(get_db)):
    """Retrieves full detail of a task including errors, checkpoints, and execution results."""
    task = global_ultron_core.task_lifecycle.get_task(task_id=task_id, db=db)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    objectives = global_ultron_core.objective_manager.get_objectives(task_id=task_id, db=db)

    return {
        "id": task.id,
        "parent_task_id": task.parent_task_id,
        "user_objective": task.user_objective,
        "normalized_definition": task.normalized_definition,
        "status": task.status,
        "priority": task.priority,
        "current_step": task.current_step,
        "selected_model": task.selected_model,
        "selected_skills": task.selected_skills,
        "selected_connectors": task.selected_connectors,
        "approval_references": task.approval_references,
        "execution_results": task.execution_results,
        "errors": task.errors,
        "recovery_attempts": task.recovery_attempts,
        "verification_evidence": task.verification_evidence,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        "objectives": [
            {
                "id": o.id,
                "text": o.objective_text,
                "expected_result": o.expected_result,
                "status": o.status,
                "constraints": o.constraints,
            }
            for o in objectives
        ],
    }


@router.post("/tasks/{task_id}/pause", response_model=Dict[str, Any])
def pause_task(task_id: str, db: Session = Depends(get_db)):
    """Pauses an active task, transitioning it safely to BLOCKED."""
    ok = global_ultron_core.task_lifecycle.pause(task_id=task_id, db=db)
    if not ok:
        raise HTTPException(status_code=400, detail="Cannot pause task (invalid state or not found)")
    return {"status": "SUCCESS", "message": f"Task {task_id} paused.", "task_id": task_id}


@router.post("/tasks/{task_id}/resume", response_model=Dict[str, Any])
def resume_task(task_id: str, db: Session = Depends(get_db)):
    """Resumes a BLOCKED task back to PLANNING."""
    ok = global_ultron_core.task_lifecycle.resume(task_id=task_id, db=db)
    if not ok:
        raise HTTPException(status_code=400, detail="Cannot resume task (not blocked or not found)")
    return {"status": "SUCCESS", "message": f"Task {task_id} resumed.", "task_id": task_id}


@router.post("/tasks/{task_id}/cancel", response_model=Dict[str, Any])
def cancel_task(task_id: str, db: Session = Depends(get_db)):
    """Cancels a task permanently."""
    ok = global_ultron_core.task_lifecycle.cancel(task_id=task_id, db=db)
    if not ok:
        raise HTTPException(status_code=400, detail="Cannot cancel task (already completed or not found)")
    return {"status": "SUCCESS", "message": f"Task {task_id} cancelled.", "task_id": task_id}


@router.post("/tasks/{task_id}/stop", response_model=Dict[str, Any])
def emergency_stop_task(task_id: str, db: Session = Depends(get_db)):
    """Emergency stop of a specific task."""
    result = global_ultron_core.emergency_stop(task_id=task_id, db=db)
    return result


@router.get("/tasks/{task_id}/checkpoints", response_model=Dict[str, Any])
def get_task_checkpoint(task_id: str, db: Session = Depends(get_db)):
    """Retrieves the latest checkpoint snapshot for task recovery."""
    cp = global_ultron_core.task_lifecycle.restore_checkpoint(task_id=task_id, db=db)
    if not cp:
        return {"has_checkpoint": False, "task_id": task_id, "data": None}
    return {
        "has_checkpoint": True,
        "task_id": task_id,
        "step_name": cp.step_name,
        "checkpoint_data": cp.checkpoint_data,
        "created_at": cp.created_at.isoformat() if cp.created_at else None,
    }


# ---------------------------------------------------------
# Build Progression Simulator Endpoints
# ---------------------------------------------------------

@router.get("/build/roadmap", response_model=List[Dict[str, Any]])
def get_build_roadmap(db: Session = Depends(get_db)):
    """Returns the full 14-stage roadmap with subcomponents, dependencies, and verification status."""
    return global_ultron_core.build_tracker.get_roadmap(db=db)


@router.get("/build/stages/{stage_id}/events", response_model=List[Dict[str, Any]])
def get_stage_build_events(
    stage_id: str,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Retrieves telemetry and build progression events for a specific stage."""
    return global_ultron_core.build_tracker.get_events(stage_id=stage_id, limit=limit, db=db)


@router.post("/build/events", response_model=Dict[str, Any])
def record_build_event(request: RecordBuildEventRequest, db: Session = Depends(get_db)):
    """Records a new build event (telemetry, test result, git change, or error diagnostics)."""
    ev = global_ultron_core.build_tracker.record_event(
        stage_id=request.stage_id,
        component_id=request.component_id,
        event_type=request.event_type,
        state=request.state,
        message=request.message,
        source=request.source,
        file_ref=request.file_ref,
        error_ref=request.error_ref,
        is_simulated=request.is_simulated,
        db=db,
    )
    return {
        "status": "SUCCESS",
        "event_id": ev.id,
        "stage_id": ev.stage_id,
        "state": ev.state,
        "message": ev.message,
    }


@router.put("/build/components/{component_id}/status", response_model=Dict[str, Any])
def update_component_status(
    component_id: str,
    request: UpdateComponentStatusRequest,
    db: Session = Depends(get_db),
):
    """Updates the status of a specific subcomponent in the build simulator."""
    ok = global_ultron_core.build_tracker.update_component_status(
        component_id=component_id,
        status=request.status,
        db=db,
    )
    if not ok:
        raise HTTPException(status_code=404, detail=f"Component {component_id} not found")
    return {"status": "SUCCESS", "component_id": component_id, "new_status": request.status}
