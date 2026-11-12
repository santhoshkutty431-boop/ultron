"""
CREATOR OS — Shared Animation Production Preparation Service
Provides unified animation production preparation and Temporal workflow dispatch
for both FastAPI (/api/v1/creative/production/start-animation) and MCP tools.
"""

from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db.models import ProductionJob, Project, utc_now
from backend.app.modules.production_manager.autonomous_manager import AutonomousProductionManager
from backend.app.modules.workflows.temporal_client import (
    TemporalWorkflowService,
    get_default_task_queue,
)


class AnimationPrepService:
    """Shared service orchestrating durable animation storyboard/frame preparation."""

    def __init__(
        self,
        db: Session,
        temporal_service: Optional[TemporalWorkflowService] = None,
    ):
        self.db = db
        self.temporal = temporal_service or TemporalWorkflowService()

    def start_animation_prep(
        self,
        project_id: str,
        creative_direction: str,
        language: str = "ta-en",
        budget_limit_usd: float = 2.0,
        trigger_workflow: bool = True,
        require_temporal: bool = True,
        require_worker: bool = False,
    ) -> Dict[str, Any]:
        proj = self.db.query(Project).filter(Project.id == project_id).first()
        if not proj:
            raise ValueError(f"Project '{project_id}' not found.")

        direction = (creative_direction or "").strip()
        if not direction:
            raise ValueError("creative_direction cannot be empty.")

        if not trigger_workflow:
            mgr = AutonomousProductionManager(self.db)
            res = mgr.execute_original_animation_pipeline(
                project_id=proj.id,
                creative_direction=direction,
                language=language,
                budget_limit_usd=budget_limit_usd,
            )
            return res.model_dump() if hasattr(res, "model_dump") else dict(res)

        # Deduplicate already running animation workflow for this project + direction
        active = (
            self.db.query(ProductionJob)
            .filter(
                ProductionJob.project_id == proj.id,
                ProductionJob.pipeline_type == "ANIMATION",
                ProductionJob.status.in_(["QUEUED", "RUNNING", "PROCESSING"]),
            )
            .first()
        )
        if active:
            return {
                "status": active.status,
                "deduplicated": True,
                "production_job_id": active.id,
                "project_id": proj.id,
                "temporal_workflow_id": active.temporal_workflow_id,
                "temporal_run_id": active.temporal_run_id,
            }

        if require_temporal:
            probe_res = self.temporal.probe_connectivity(check_worker=require_worker)
            if not probe_res.get("reachable"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"Temporal server is unavailable at {self.temporal.address}. Cannot start durable animation workflow.",
                    error_code="TEMPORAL_UNAVAILABLE",
                )
            if require_worker and not probe_res.get("worker_online"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"No active Temporal worker polling '{probe_res.get('task_queue')}'.",
                    error_code="TEMPORAL_WORKER_UNAVAILABLE",
                )

        workflow_id = f"animation-{proj.id}-{int(utc_now().timestamp())}"
        job = ProductionJob(
            project_id=proj.id,
            pipeline_type="ANIMATION",
            current_step="QUEUED",
            status="QUEUED",
            progress_percent=5,
            budget_limit_usd=float(budget_limit_usd),
            temporal_workflow_id=workflow_id,
            task_queue=get_default_task_queue(),
            heartbeat_at=utc_now(),
            heartbeat_detail="Queued animation preparation workflow",
            state_data_json={
                "creative_direction": direction,
                "language": language,
                "budget_limit_usd": float(budget_limit_usd),
            },
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        dispatch_info = self.temporal.start_workflow(
            "AnimationProductionWorkflow",
            {
                "project_id": proj.id,
                "production_job_id": job.id,
                "creative_direction": direction,
                "language": language,
                "budget_limit_usd": float(budget_limit_usd),
            },
            workflow_id=workflow_id,
            require_worker=require_worker,
        )
        job.temporal_run_id = dispatch_info.get("run_id")
        job.task_queue = dispatch_info.get("task_queue")
        job.updated_at = utc_now()
        self.db.commit()

        return {
            "status": "QUEUED",
            "deduplicated": bool(dispatch_info.get("deduplicated")),
            "production_job_id": job.id,
            "project_id": proj.id,
            "temporal": dispatch_info,
        }
