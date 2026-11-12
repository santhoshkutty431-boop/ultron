"""
CREATOR OS — Render Job & Quality Assurance Domain Service
Shared service used by FastAPI (/api/v1/render/*), Temporal workflows,
and the unified 'creator-os-operator' MCP server.
"""

import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from backend.app.db.models import (
    EditDecisionList,
    Project,
    RenderJob,
    RenderVersion,
    utc_now,
)
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.rendering.qa_verifier import RenderQAVerifier
from backend.app.modules.workflows.temporal_client import (
    TemporalWorkflowService,
    get_default_task_queue,
)


class RenderJobService:
    """Shared application service for querying, queuing, and QA-verifying render jobs."""

    def __init__(
        self,
        db: Session,
        storage_driver=None,
        temporal_service: Optional[TemporalWorkflowService] = None,
    ):
        self.db = db
        self.storage = storage_driver or get_storage_driver()
        self.temporal = temporal_service or TemporalWorkflowService()

    @staticmethod
    def _serialize_job(job: RenderJob, edl: EditDecisionList, proj: Project) -> Dict[str, Any]:
        return {
            "id": job.id,
            "edl_id": job.edl_id,
            "edl_title": edl.title,
            "project_id": proj.id,
            "project_name": proj.name,
            "version_number": job.version_number,
            "status": job.status,
            "stage": job.stage,
            "progress_percent": job.progress_percent,
            "output_path": job.output_path,
            "output_sha256": job.output_sha256,
            "output_file_size": job.output_file_size,
            "error_message": job.error_message,
            "error_code": getattr(job, "error_code", None),
            "qa_metadata_json": job.qa_metadata_json,
            "temporal_workflow_id": getattr(job, "temporal_workflow_id", None),
            "temporal_run_id": getattr(job, "temporal_run_id", None),
            "task_queue": getattr(job, "task_queue", None),
            "heartbeat_at": job.heartbeat_at.isoformat() if getattr(job, "heartbeat_at", None) else None,
            "heartbeat_detail": getattr(job, "heartbeat_detail", None),
            "attempt_count": getattr(job, "attempt_count", 0),
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        }

    def list_jobs(
        self,
        owner_id: Optional[str] = None,
        status: Optional[str] = None,
        project_id: Optional[str] = None,
        edl_id: Optional[str] = None,
        active_only: bool = False,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        clamped_limit = max(1, min(int(limit), 200))
        q = (
            self.db.query(RenderJob, EditDecisionList, Project)
            .join(EditDecisionList, RenderJob.edl_id == EditDecisionList.id)
            .join(Project, EditDecisionList.project_id == Project.id)
        )

        if owner_id:
            q = q.filter(Project.owner_id == owner_id)
        if status:
            q = q.filter(RenderJob.status == status.upper())
        elif active_only:
            q = q.filter(RenderJob.status.in_(["QUEUED", "PENDING", "PREPARING", "RUNNING", "RENDERING"]))
        if project_id:
            q = q.filter(Project.id == project_id)
        if edl_id:
            q = q.filter(RenderJob.edl_id == edl_id)

        rows = q.order_by(desc(RenderJob.created_at)).limit(clamped_limit).all()
        return [self._serialize_job(job, edl, proj) for job, edl, proj in rows]

    def get_render_overview(
        self,
        owner_id: Optional[str] = None,
        status: Optional[str] = None,
        project_id: Optional[str] = None,
        active_only: bool = False,
        limit: int = 50,
    ) -> Dict[str, Any]:
        jobs = self.list_jobs(
            owner_id=owner_id,
            status=status,
            project_id=project_id,
            active_only=active_only,
            limit=limit,
        )
        all_jobs_q = (
            self.db.query(RenderJob.status)
            .join(EditDecisionList, RenderJob.edl_id == EditDecisionList.id)
            .join(Project, EditDecisionList.project_id == Project.id)
        )
        if owner_id:
            all_jobs_q = all_jobs_q.filter(Project.owner_id == owner_id)
        status_counts: Dict[str, int] = {}
        for (st,) in all_jobs_q.all():
            status_counts[st] = status_counts.get(st, 0) + 1

        active_count = sum(
            status_counts.get(k, 0) for k in ("QUEUED", "PENDING", "PREPARING", "RUNNING", "RENDERING")
        )
        return {
            "active_count": active_count,
            "total_jobs": sum(status_counts.values()),
            "counts_by_status": status_counts,
            "jobs": jobs,
        }

    def enqueue_render(
        self,
        edl_id: str,
        owner_id: Optional[str] = None,
        require_temporal: bool = True,
        require_worker: bool = False,
    ) -> Dict[str, Any]:
        """
        Creates a durable RenderJob and dispatches ClipRenderingWorkflow to Temporal.
        Prevents duplicate active renders for the same EDL.
        Raises TemporalUnavailableError honestly if Temporal is unreachable.
        """
        edl = self.db.query(EditDecisionList).filter(EditDecisionList.id == edl_id).first()
        if not edl:
            raise ValueError(f"EDL '{edl_id}' not found.")
        proj = self.db.query(Project).filter(Project.id == edl.project_id).first()
        if not proj:
            raise ValueError("Parent project not found.")
        if owner_id and proj.owner_id != owner_id:
            raise PermissionError("Forbidden: You do not own this EDL.")

        # Anti-duplicate active render guard
        active_job = (
            self.db.query(RenderJob)
            .filter(
                RenderJob.edl_id == edl.id,
                RenderJob.status.in_(["QUEUED", "PENDING", "PREPARING", "RENDERING", "RUNNING"]),
            )
            .order_by(desc(RenderJob.created_at))
            .first()
        )
        if active_job:
            data = self._serialize_job(active_job, edl, proj)
            data["deduplicated"] = True
            data["message"] = f"Active render job '{active_job.id}' already in progress for EDL '{edl.id}'."
            return data

        if require_temporal:
            probe_res = self.temporal.probe_connectivity(check_worker=require_worker)
            if not probe_res.get("reachable"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"Temporal server is unavailable at {self.temporal.address}. Cannot start durable render.",
                    error_code="TEMPORAL_UNAVAILABLE",
                )
            if require_worker and not probe_res.get("worker_online"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"No active Temporal worker polling '{probe_res.get('task_queue')}'.",
                    error_code="TEMPORAL_WORKER_UNAVAILABLE",
                )

        max_ver_v = (
            self.db.query(func.max(RenderVersion.version_number))
            .filter(RenderVersion.edl_id == edl.id)
            .scalar()
        ) or 0
        next_version = int(max_ver_v) + 1
        workflow_id = f"render-{edl.id}-v{next_version}"

        job = RenderJob(
            edl_id=edl.id,
            version_number=next_version,
            status="QUEUED",
            stage="QUEUED",
            progress_percent=5,
            temporal_workflow_id=workflow_id,
            task_queue=get_default_task_queue(),
            heartbeat_at=utc_now(),
            heartbeat_detail="Queued ClipRenderingWorkflow",
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        dispatch_info = self.temporal.start_workflow(
            "ClipRenderingWorkflow",
            {"job_id": job.id, "edl_id": edl.id, "version_number": next_version},
            workflow_id=workflow_id,
            require_worker=require_worker,
        )
        job.temporal_run_id = dispatch_info.get("run_id")
        job.task_queue = dispatch_info.get("task_queue")
        self.db.commit()
        self.db.refresh(job)

        result = self._serialize_job(job, edl, proj)
        result["deduplicated"] = bool(dispatch_info.get("deduplicated"))
        result["temporal"] = dispatch_info
        return result

    def verify_version_qa(
        self,
        version_id: Optional[str] = None,
        job_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Inspects a rendered RenderVersion (or RenderJob's latest output), runs FFprobe QA verification,
        and verifies SHA-256 bitstream integrity on disk.
        """
        version: Optional[RenderVersion] = None
        if version_id:
            version = self.db.query(RenderVersion).filter(RenderVersion.id == version_id).first()
            if not version:
                raise ValueError(f"RenderVersion '{version_id}' not found.")
        elif job_id:
            job = self.db.query(RenderJob).filter(RenderJob.id == job_id).first()
            if not job:
                raise ValueError(f"RenderJob '{job_id}' not found.")
            version = (
                self.db.query(RenderVersion)
                .filter(
                    RenderVersion.edl_id == job.edl_id,
                    RenderVersion.version_number == job.version_number,
                )
                .first()
            )
            if not version:
                return {
                    "job_id": job.id,
                    "status": job.status,
                    "stage": job.stage,
                    "qa_passed": False,
                    "reason": f"RenderVersion v{job.version_number} not yet created (job status={job.status}).",
                }
        else:
            raise ValueError("Provide either version_id or job_id.")

        edl = self.db.query(EditDecisionList).filter(EditDecisionList.id == version.edl_id).first()
        abs_path = self.storage.get_file_path(version.storage_path)
        if not abs_path.exists():
            raise FileNotFoundError(f"Rendered file missing on disk: {version.storage_path}")

        hasher = hashlib.sha256()
        with open(abs_path, "rb") as fh:
            while chunk := fh.read(65536):
                hasher.update(chunk)
        actual_sha256 = hasher.hexdigest()
        sha_matches = actual_sha256 == version.sha256_hash

        qa_res = RenderQAVerifier().verify_render(
            video_path=abs_path,
            expected_duration=edl.duration_seconds if edl else version.duration_seconds,
            expected_width=version.width,
            expected_height=version.height,
            expected_aspect_ratio=edl.target_aspect_ratio if edl else version.aspect_ratio,
            require_audio=bool(version.audio_codec),
        )

        return {
            "render_version_id": version.id,
            "edl_id": version.edl_id,
            "version_number": version.version_number,
            "storage_path": version.storage_path,
            "qa_passed": bool(qa_res.passed and sha_matches),
            "sha256_verified": sha_matches,
            "expected_sha256": version.sha256_hash,
            "actual_sha256": actual_sha256,
            "qa_details": {
                "passed": qa_res.passed,
                "width": qa_res.width,
                "height": qa_res.height,
                "duration_seconds": qa_res.duration_seconds,
                "video_codec": qa_res.video_codec,
                "audio_codec": qa_res.audio_codec,
                "frame_rate": qa_res.frame_rate,
                "file_size_bytes": qa_res.file_size_bytes,
                "issues": qa_res.issues,
                "details": qa_res.details,
            },
        }

