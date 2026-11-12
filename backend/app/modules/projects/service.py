"""
CREATOR OS — Shared Project Query Service
Used by both FastAPI REST endpoints (/api/v1/projects) and the unified local operator MCP.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.app.db.models import EditDecisionList, Project, SourceMedia


class ProjectService:
    """Shared read/summary operations for Creator OS production projects."""

    def __init__(self, db: Session):
        self.db = db

    def list_projects_summary(
        self,
        owner_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        clamped_limit = max(1, min(int(limit), 200))
        q = self.db.query(Project)
        if owner_id:
            q = q.filter(Project.owner_id == owner_id)
        if status:
            q = q.filter(Project.status == status.upper())
        projects = q.order_by(desc(Project.created_at)).limit(clamped_limit).all()

        results: List[Dict[str, Any]] = []
        for p in projects:
            media_count = (
                self.db.query(SourceMedia).filter(SourceMedia.project_id == p.id).count()
            )
            edl_count = (
                self.db.query(EditDecisionList).filter(EditDecisionList.project_id == p.id).count()
            )
            s = p.settings
            settings_dict = None
            if s:
                settings_dict = {
                    "target_duration_seconds": s.target_duration_seconds,
                    "target_aspect_ratio": s.target_aspect_ratio,
                    "caption_style": s.caption_style,
                    "burned_captions": s.burned_captions,
                    "auto_render_candidates": s.auto_render_candidates,
                }
            results.append({
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "project_type": p.project_type,
                "status": p.status,
                "language": p.language,
                "source_media_count": media_count,
                "edl_count": edl_count,
                "settings": settings_dict,
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "updated_at": p.updated_at.isoformat() if p.updated_at else None,
            })
        return results
