"""
CREATOR OS — Shared Project Domain Service
Used by FastAPI REST endpoints (/api/v1/projects), Temporal workflows,
and the unified 'creator-os-operator' MCP server.
"""

import secrets
from typing import Any, Dict, List, Optional
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.app.core.security import hash_password
from backend.app.db.models import (
    ApprovalRequest,
    EditDecisionList,
    HighlightCandidate,
    ProductionJob,
    Project,
    ProjectSettings,
    RenderJob,
    SourceMedia,
    Transcript,
    User,
)


class ProjectService:
    """Shared read and write operations for Creator OS production projects."""

    def __init__(self, db: Session):
        self.db = db

    def resolve_owner(
        self,
        owner_id: Optional[str] = None,
        bootstrap_local: bool = False,
    ) -> User:
        """Resolves an active OWNER user, optionally bootstrapping a local workspace owner."""
        if owner_id:
            user = self.db.query(User).filter(User.id == owner_id).first()
            if not user:
                raise ValueError(f"Owner user '{owner_id}' not found.")
            return user

        owner = (
            self.db.query(User)
            .filter(User.role == "OWNER", User.is_active == True)
            .order_by(User.created_at.asc())
            .first()
        )
        if owner:
            return owner

        if not bootstrap_local:
            raise ValueError("No active OWNER user initialized in Creator OS database.")

        owner = User(
            username="creator_owner",
            email="owner@creator.local",
            hashed_password=hash_password(secrets.token_urlsafe(24)),
            role="OWNER",
            is_active=True,
        )
        self.db.add(owner)
        self.db.commit()
        self.db.refresh(owner)
        return owner

    @staticmethod
    def _serialize_project(p: Project, include_counts: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
        s = p.settings
        settings_dict = None
        if s:
            settings_dict = {
                "target_duration_seconds": s.target_duration_seconds,
                "target_aspect_ratio": s.target_aspect_ratio,
                "caption_style": s.caption_style,
                "burned_captions": s.burned_captions,
                "auto_render_candidates": s.auto_render_candidates,
                "custom_instructions": s.custom_instructions,
            }
        payload: Dict[str, Any] = {
            "id": p.id,
            "owner_id": p.owner_id,
            "name": p.name,
            "description": p.description,
            "project_type": p.project_type,
            "status": p.status,
            "language": p.language,
            "settings": settings_dict,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        }
        if include_counts is not None:
            payload.update(include_counts)
        return payload

    def create_project(
        self,
        name: str,
        project_type: str = "LONG_TO_SHORTS",
        owner_id: Optional[str] = None,
        description: Optional[str] = None,
        language: str = "ta-en",
        target_duration_seconds: int = 45,
        target_aspect_ratio: str = "9:16",
        burned_captions: bool = True,
        bootstrap_local_owner: bool = False,
    ) -> Dict[str, Any]:
        """Creates a Creator OS Project + ProjectSettings using unified validation."""
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Project name cannot be empty.")

        norm_type = (project_type or "LONG_TO_SHORTS").strip().upper()
        if norm_type not in {"ORIGINAL_CREATION", "LONG_TO_SHORTS"}:
            raise ValueError("project_type must be 'ORIGINAL_CREATION' or 'LONG_TO_SHORTS'.")

        norm_ratio = (target_aspect_ratio or "9:16").strip()
        if norm_ratio not in {"9:16", "16:9", "1:1"}:
            raise ValueError("target_aspect_ratio must be one of: 9:16, 16:9, 1:1.")

        dur = int(target_duration_seconds)
        if dur < 5 or dur > 180:
            raise ValueError("target_duration_seconds must be between 5 and 180.")

        owner = self.resolve_owner(owner_id=owner_id, bootstrap_local=bootstrap_local_owner)
        proj = Project(
            owner_id=owner.id,
            name=clean_name,
            description=description.strip() if description else None,
            project_type=norm_type,
            language=(language or "ta-en").strip()[:20],
            status="DRAFT",
        )
        self.db.add(proj)
        self.db.flush()

        settings_obj = ProjectSettings(
            project_id=proj.id,
            target_duration_seconds=dur,
            target_aspect_ratio=norm_ratio,
            burned_captions=bool(burned_captions),
        )
        self.db.add(settings_obj)
        self.db.commit()
        self.db.refresh(proj)

        return self._serialize_project(
            proj,
            include_counts={"source_media_count": 0, "edl_count": 0},
        )

    def list_projects_summary(
        self,
        owner_id: Optional[str] = None,
        status: Optional[str] = None,
        project_type: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        clamped_limit = max(1, min(int(limit), 200))
        q = self.db.query(Project)
        if owner_id:
            q = q.filter(Project.owner_id == owner_id)
        if status:
            q = q.filter(Project.status == status.upper())
        if project_type:
            q = q.filter(Project.project_type == project_type.upper())
        projects = q.order_by(desc(Project.created_at)).limit(clamped_limit).all()

        results: List[Dict[str, Any]] = []
        for p in projects:
            media_count = (
                self.db.query(SourceMedia).filter(SourceMedia.project_id == p.id).count()
            )
            edl_count = (
                self.db.query(EditDecisionList).filter(EditDecisionList.project_id == p.id).count()
            )
            results.append(
                self._serialize_project(
                    p,
                    include_counts={"source_media_count": media_count, "edl_count": edl_count},
                )
            )
        return results

    def get_project_details(self, project_id: str, owner_id: Optional[str] = None) -> Dict[str, Any]:
        q = self.db.query(Project).filter(Project.id == project_id)
        if owner_id:
            q = q.filter(Project.owner_id == owner_id)
        proj = q.first()
        if not proj:
            raise ValueError(f"Project '{project_id}' not found.")

        media_items = (
            self.db.query(SourceMedia)
            .filter(SourceMedia.project_id == proj.id)
            .order_by(desc(SourceMedia.created_at))
            .all()
        )
        edls = (
            self.db.query(EditDecisionList)
            .filter(EditDecisionList.project_id == proj.id)
            .order_by(desc(EditDecisionList.created_at))
            .all()
        )
        highlights_count = (
            self.db.query(HighlightCandidate).filter(HighlightCandidate.project_id == proj.id).count()
        )
        transcripts_count = (
            self.db.query(Transcript)
            .join(SourceMedia, Transcript.source_media_id == SourceMedia.id)
            .filter(SourceMedia.project_id == proj.id)
            .count()
        )
        edl_ids = [e.id for e in edls]
        render_jobs_count = (
            self.db.query(RenderJob).filter(RenderJob.edl_id.in_(edl_ids)).count()
            if edl_ids
            else 0
        )
        approvals_count = (
            self.db.query(ApprovalRequest).filter(ApprovalRequest.project_id == proj.id).count()
        )
        production_jobs_count = (
            self.db.query(ProductionJob).filter(ProductionJob.project_id == proj.id).count()
        )

        data = self._serialize_project(
            proj,
            include_counts={
                "source_media_count": len(media_items),
                "transcripts_count": transcripts_count,
                "highlights_count": highlights_count,
                "edl_count": len(edls),
                "render_jobs_count": render_jobs_count,
                "approvals_count": approvals_count,
                "production_jobs_count": production_jobs_count,
            },
        )
        data["recent_media"] = [
            {
                "id": m.id,
                "file_name": m.file_name,
                "duration_seconds": m.duration_seconds,
                "status": m.status,
                "sha256_hash": m.sha256_hash,
            }
            for m in media_items[:10]
        ]
        return data
