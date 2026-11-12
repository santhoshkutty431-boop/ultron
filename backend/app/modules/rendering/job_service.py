"""
CREATOR OS — Render Job Read & Listing Service
Shared query service used by FastAPI (/api/v1/render/jobs) and the unified local operator MCP.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.app.db.models import EditDecisionList, Project, RenderJob


class RenderJobService:
    """Shared application service for querying active and historical render jobs."""

    def __init__(self, db: Session):
        self.db = db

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
            q = q.filter(RenderJob.status.in_(["QUEUED", "PENDING", "RUNNING", "RENDERING"]))
        if project_id:
            q = q.filter(Project.id == project_id)
        if edl_id:
            q = q.filter(RenderJob.edl_id == edl_id)

        rows = q.order_by(desc(RenderJob.created_at)).limit(clamped_limit).all()

        results: List[Dict[str, Any]] = []
        for job, edl, proj in rows:
            results.append({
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
                "qa_metadata_json": job.qa_metadata_json,
                "created_at": job.created_at.isoformat() if job.created_at else None,
                "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            })
        return results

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
            status_counts.get(k, 0) for k in ("QUEUED", "PENDING", "RUNNING", "RENDERING")
        )
        return {
            "active_count": active_count,
            "total_jobs": sum(status_counts.values()),
            "counts_by_status": status_counts,
            "jobs": jobs,
        }
