"""
ULTRON Stage 9: Kingdom Management REST API Endpoints
Provides complete HTTP interfaces for:
- Kingdom Overview & Department Registry
- Dynamic Agent Lifecycle Management (13 states)
- Multi-turn Conversational Interface (English/Tamil/Tanglish)
- Parallel Worker Status & Checkpoint Recovery
- Observational Operational Findings & Event Timeline
- Agent Evaluation Benchmarks (18 categories)
- Incident Management (9-state lifecycle)
- Hardware Resources & Capacity Metrics
- Traceable Operational Reports
- End-to-End Android Shopping Marketplace Scenario Runner
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.modules.kingdom.orchestrator import kingdom_orchestrator
from backend.app.modules.kingdom.registry import kingdom_registry
from backend.app.modules.kingdom.central_agents.conversation import conversation_agent
from backend.app.modules.kingdom.workers.engine import global_worker_engine
from backend.app.modules.kingdom.observation.observer import observational_agent
from backend.app.modules.kingdom.evaluation.engine import global_evaluation_engine
from backend.app.modules.kingdom.incidents.manager import global_incident_manager
from backend.app.modules.kingdom.resources.manager import global_resource_manager
from backend.app.modules.kingdom.reporting import global_reporting_service
from backend.app.modules.kingdom.db_models import (
    UltronWorkerRecord,
    UltronKingdomAgentRecord,
    UltronIncidentRecord,
    UltronEvaluationRecord,
    UltronObservationRecord,
)

router = APIRouter(dependencies=[Depends(get_current_owner)])


# -----------------------------------------------------------------------------
# Request & Response Schemas
# -----------------------------------------------------------------------------

class ConversationRequest(BaseModel):
    message: str = Field(..., description="User message or utterance")
    session_id: str = Field("default_session", description="Conversation session ID")
    user_id: str = Field("owner", description="Owner ID")


class InstantiateAgentRequest(BaseModel):
    template_id: str
    department_id: Optional[str] = None
    mission_id: Optional[str] = None
    task_id: Optional[str] = None
    overrides: Optional[Dict[str, Any]] = None


class TransitionAgentRequest(BaseModel):
    new_state: str
    reason: Optional[str] = None


class TransitionIncidentRequest(BaseModel):
    new_state: str
    action_note: Optional[str] = None


class RunBenchmarkRequest(BaseModel):
    agent_id: str
    benchmark_name: str
    agent_version: str = "1.0.0"
    custom_scores: Optional[Dict[str, float]] = None


class RunScenarioRequest(BaseModel):
    simulate_worker_crash: bool = True


# -----------------------------------------------------------------------------
# Kingdom Overview & Departments
# -----------------------------------------------------------------------------

@router.get("/overview")
def get_kingdom_overview(db: Session = Depends(get_db)):
    """Executive overview of the ULTRON Kingdom."""
    return kingdom_orchestrator.get_kingdom_overview(db=db)


@router.get("/departments")
def list_departments():
    """Lists all 18 organizational departments."""
    return kingdom_registry.list_departments()


@router.get("/departments/{department_id}")
def get_department(department_id: str):
    """Retrieves metadata and templates for a specific department."""
    dept = kingdom_registry.get_department(department_id)
    if not dept:
        raise HTTPException(status_code=404, detail=f"Department '{department_id}' not found.")
    templates = kingdom_registry.list_templates(department_id=department_id)
    return {**dept, "specialists_count": len(templates), "templates": templates}


# -----------------------------------------------------------------------------
# Dynamic Agent Registry & Lifecycle
# -----------------------------------------------------------------------------

@router.get("/agents")
def list_agents(department_id: Optional[str] = None):
    """Lists specialist templates and active instances."""
    templates = kingdom_registry.list_templates(department_id=department_id)
    return {
        "templates": templates,
        "total_templates": len(templates),
    }


@router.post("/agents/instantiate")
def instantiate_agent(req: InstantiateAgentRequest):
    """Dynamically instantiates a bounded specialist agent instance."""
    try:
        instance = kingdom_registry.instantiate_specialist(
            template_id=req.template_id,
            department_id=req.department_id,
            mission_id=req.mission_id,
            task_id=req.task_id,
            overrides=req.overrides,
        )
        return instance
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/agents/{agent_id}/transition")
def transition_agent_state(agent_id: str, req: TransitionAgentRequest, db: Session = Depends(get_db)):
    """Transitions an agent across the 13 canonical lifecycle states."""
    success = kingdom_registry.transition_state(agent_id, req.new_state, reason=req.reason, db=db)
    return {"agent_id": agent_id, "new_state": req.new_state, "success": success}


# -----------------------------------------------------------------------------
# Conversation Agent
# -----------------------------------------------------------------------------

@router.post("/conversation")
def handle_conversation(req: ConversationRequest, db: Session = Depends(get_db)):
    """
    Engages with the dedicated Conversation Agent in English, Tamil, or Tanglish.
    Maintains one-question-at-a-time clarification and detects mission readiness.
    """
    result = conversation_agent.process_message(
        message=req.message,
        session_id=req.session_id,
        user_id=req.user_id,
        db=db,
    )
    return result


# -----------------------------------------------------------------------------
# Parallel Workers & Checkpoint Recovery
# -----------------------------------------------------------------------------

@router.get("/workers")
def list_workers(mission_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Lists parallel worker processes, statuses, and checkpoint metadata."""
    query = db.query(UltronWorkerRecord)
    if mission_id:
        query = query.filter_by(mission_id=mission_id)
    records = query.order_by(UltronWorkerRecord.created_at.desc()).limit(50).all()
    return [
        {
            "worker_id": r.worker_id,
            "mission_id": r.mission_id,
            "task_id": r.task_id,
            "agent_id": r.agent_id,
            "department_id": r.department_id,
            "status": r.status,
            "last_checkpoint_id": r.last_checkpoint_id,
            "checkpoint_data": r.checkpoint_data,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in records
    ]


@router.post("/workers/{worker_id}/recover")
def recover_worker(worker_id: str, db: Session = Depends(get_db)):
    """Recovers a failed or interrupted worker from its latest valid checkpoint."""
    try:
        res = global_worker_engine.recover_worker(worker_id, db=db)
        return {
            "worker_id": res.worker_id,
            "task_id": res.task_id,
            "status": res.status,
            "recovered": res.recovered,
            "checkpoint_id": res.checkpoint_id,
            "output_data": res.output_data,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# -----------------------------------------------------------------------------
# Observational Telemetry & Event Timeline
# -----------------------------------------------------------------------------

@router.get("/observations")
def get_observations(mission_id: Optional[str] = None, correlation_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Retrieves operational telemetry, anomalies, and correlated event timelines."""
    return observational_agent.get_timeline(mission_id=mission_id, correlation_id=correlation_id, db=db)


# -----------------------------------------------------------------------------
# Agent Evaluation Engine
# -----------------------------------------------------------------------------

@router.get("/evaluations")
def list_evaluations(agent_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Lists benchmark evaluation records across 18 canonical categories."""
    query = db.query(UltronEvaluationRecord)
    if agent_id:
        query = query.filter_by(agent_id=agent_id)
    records = query.order_by(UltronEvaluationRecord.created_at.desc()).limit(50).all()
    return [
        {
            "evaluation_id": r.evaluation_id,
            "agent_id": r.agent_id,
            "agent_version": r.agent_version,
            "benchmark_name": r.benchmark_name,
            "overall_score": r.overall_score,
            "passed_gate": r.passed_gate,
            "regression_detected": r.regression_detected,
            "category_scores": r.category_scores,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in records
    ]


@router.post("/evaluations/benchmark")
def run_benchmark(req: RunBenchmarkRequest, db: Session = Depends(get_db)):
    """Executes an evaluation benchmark across all 18 categories."""
    report = global_evaluation_engine.run_benchmark(
        agent_id=req.agent_id,
        benchmark_name=req.benchmark_name,
        agent_version=req.agent_version,
        custom_scores=req.custom_scores,
        db=db,
    )
    return {
        "evaluation_id": report.evaluation_id,
        "agent_id": report.agent_id,
        "overall_score": report.overall_score,
        "passed_gate": report.passed_gate,
        "regression_detected": report.regression_detected,
        "category_scores": report.category_scores,
    }


# -----------------------------------------------------------------------------
# Incident Management & Self-Recovery
# -----------------------------------------------------------------------------

@router.get("/incidents")
def list_incidents(active_only: bool = False, db: Session = Depends(get_db)):
    """Lists incidents and their 9-state progression."""
    query = db.query(UltronIncidentRecord)
    if active_only:
        query = query.filter(~UltronIncidentRecord.current_state.in_(["RESOLVED", "CLOSED"]))
    records = query.order_by(UltronIncidentRecord.created_at.desc()).limit(50).all()
    return [
        {
            "incident_id": r.incident_id,
            "title": r.title,
            "category": r.category,
            "severity": r.severity,
            "current_state": r.current_state,
            "mission_id": r.mission_id,
            "affected_agent_id": r.affected_agent_id,
            "affected_worker_id": r.affected_worker_id,
            "root_cause": r.root_cause,
            "recovery_checkpoint_id": r.recovery_checkpoint_id,
            "timeline": r.timeline,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in records
    ]


@router.post("/incidents/{incident_id}/transition")
def transition_incident(incident_id: str, req: TransitionIncidentRequest, db: Session = Depends(get_db)):
    """Transitions an incident through its 9-state lifecycle."""
    try:
        report = global_incident_manager.transition_state(
            incident_id=incident_id,
            new_state=req.new_state,
            action_note=req.action_note,
            db=db,
        )
        return {
            "incident_id": report.incident_id,
            "current_state": report.current_state,
            "timeline": report.timeline,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# -----------------------------------------------------------------------------
# Hardware Resources & Capacity
# -----------------------------------------------------------------------------

@router.get("/resources")
def get_resources(db: Session = Depends(get_db)):
    """Returns real-time host hardware metrics, token consumption, and backpressure capacity."""
    snapshot = global_resource_manager.get_metrics_snapshot(db=db)
    capacity = global_resource_manager.check_capacity()
    return {
        "metrics": {
            "cpu_percent": snapshot.cpu_percent,
            "ram_used_mb": snapshot.ram_used_mb,
            "ram_total_mb": snapshot.ram_total_mb,
            "ram_percent": snapshot.ram_percent,
            "storage_used_gb": snapshot.storage_used_gb,
            "storage_total_gb": snapshot.storage_total_gb,
            "active_workers": snapshot.active_workers,
            "running_missions": snapshot.running_missions,
            "total_tokens_consumed": snapshot.total_tokens_consumed,
            "cumulative_cost_dollars": snapshot.cumulative_cost_dollars,
            "is_throttled": snapshot.is_throttled,
        },
        "capacity": capacity,
    }


# -----------------------------------------------------------------------------
# Traceable Operational Reports
# -----------------------------------------------------------------------------

@router.get("/reports")
def list_reports(report_type: Optional[str] = None, mission_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Lists traceable operational reports distinguishing facts, estimates, recommendations."""
    return global_reporting_service.list_reports(report_type=report_type, mission_id=mission_id, db=db)


# -----------------------------------------------------------------------------
# End-to-End Scenario Runner
# -----------------------------------------------------------------------------

@router.post("/scenarios/android-marketplace")
def run_android_marketplace_scenario(req: RunScenarioRequest, db: Session = Depends(get_db)):
    """
    Executes the mandatory End-to-End Android Shopping Marketplace Mission:
    Multi-turn conversation -> DAG decomposition -> Parallel execution ->
    Simulated worker crash & checkpoint recovery -> Evaluation across 18 categories ->
    Operational report generation.
    """
    result = kingdom_orchestrator.execute_android_marketplace_scenario(
        simulate_worker_crash=req.simulate_worker_crash,
        db=db,
    )
    return result
