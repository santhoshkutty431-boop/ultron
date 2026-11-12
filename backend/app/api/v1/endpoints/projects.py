from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import Project, ProjectSettings, User
from backend.app.db.session import get_db

router = APIRouter(prefix="/projects", tags=["Projects"])


class CreateProjectRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    project_type: str = Field(..., pattern="^(ORIGINAL_CREATION|LONG_TO_SHORTS)$")
    language: str = Field("ta-en", max_length=20)
    target_duration_seconds: int = Field(45, ge=5, le=180)
    target_aspect_ratio: str = Field("9:16", pattern="^(9:16|16:9|1:1)$")
    burned_captions: bool = True


class ProjectSettingsResponse(BaseModel):
    target_duration_seconds: int
    target_aspect_ratio: str
    caption_style: str
    burned_captions: bool
    auto_render_candidates: bool
    custom_instructions: Optional[str] = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    project_type: str
    status: str
    language: str
    created_at: str
    updated_at: str
    settings: Optional[ProjectSettingsResponse] = None


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    req: CreateProjectRequest,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Creates a new project and associated settings via shared ProjectService."""
    from backend.app.modules.projects.service import ProjectService

    try:
        created = ProjectService(db).create_project(
            name=req.name,
            project_type=req.project_type,
            owner_id=owner.id,
            description=req.description,
            language=req.language,
            target_duration_seconds=req.target_duration_seconds,
            target_aspect_ratio=req.target_aspect_ratio,
            burned_captions=req.burned_captions,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    s = created.get("settings")
    return ProjectResponse(
        id=created["id"],
        name=created["name"],
        description=created["description"],
        project_type=created["project_type"],
        status=created["status"],
        language=created["language"],
        created_at=created["created_at"],
        updated_at=created["updated_at"],
        settings=ProjectSettingsResponse(**s) if s else None,
    )


@router.get("", response_model=List[ProjectResponse])
def list_projects(
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """List all projects for the owner via shared ProjectService."""
    from backend.app.modules.projects.service import ProjectService

    rows = ProjectService(db).list_projects_summary(owner_id=owner.id, limit=200)
    result = []
    for p in rows:
        s = p.get("settings")
        result.append(
            ProjectResponse(
                id=p["id"],
                name=p["name"],
                description=p["description"],
                project_type=p["project_type"],
                status=p["status"],
                language=p["language"],
                created_at=p["created_at"],
                updated_at=p["updated_at"],
                settings=ProjectSettingsResponse(
                    target_duration_seconds=s["target_duration_seconds"],
                    target_aspect_ratio=s["target_aspect_ratio"],
                    caption_style=s["caption_style"],
                    burned_captions=s["burned_captions"],
                    auto_render_candidates=s["auto_render_candidates"],
                    custom_instructions=s.get("custom_instructions"),
                )
                if s
                else None,
            )
        )
    return result


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Retrieve project by ID."""
    p = db.query(Project).filter(Project.id == project_id, Project.owner_id == owner.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found.")

    s = p.settings
    s_resp = None
    if s:
        s_resp = ProjectSettingsResponse(
            target_duration_seconds=s.target_duration_seconds,
            target_aspect_ratio=s.target_aspect_ratio,
            caption_style=s.caption_style,
            burned_captions=s.burned_captions,
            auto_render_candidates=s.auto_render_candidates,
            custom_instructions=s.custom_instructions
        )

    return ProjectResponse(
        id=p.id,
        name=p.name,
        description=p.description,
        project_type=p.project_type,
        status=p.status,
        language=p.language,
        created_at=p.created_at.isoformat(),
        updated_at=p.updated_at.isoformat(),
        settings=s_resp
    )
