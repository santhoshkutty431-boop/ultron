from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.modules.skills.agent_bridge import UltronAgentBridge
from backend.app.modules.skills.models import SkillContextBudgetError, SkillParseError
from backend.app.modules.skills.service import global_skill_service

router = APIRouter(dependencies=[Depends(get_current_owner)])


class SkillSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500, description="Task query or intent to match against skills")
    limit: int = Field(8, ge=1, le=50, description="Maximum number of candidates to return")
    include_disabled: bool = Field(False, description="Whether to include disabled skills in search results")


class SkillToggleRequest(BaseModel):
    is_enabled: bool = Field(..., description="Desired enabled state")


class BuildContextRequest(BaseModel):
    skill_names: List[str] = Field(..., min_items=1, description="List of skill names to load into bounded context")
    max_tokens: int = Field(8000, ge=100, le=32000, description="Maximum token budget for loaded skills")
    max_skills: int = Field(5, ge=1, le=20, description="Maximum number of skills allowed in context")


class EvaluatePlanRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="User instruction or prompt")
    max_skills: int = Field(3, ge=1, le=10, description="Maximum skills to include")


@router.get("", response_model=List[Dict[str, Any]])
def list_skills(
    category: Optional[str] = Query(None, description="Filter by category"),
    include_disabled: bool = Query(True, description="Whether to include disabled skills"),
    db: Session = Depends(get_db),
):
    """Lists all discovered skills with compact metadata only (no full instructions)."""
    skills = global_skill_service.discover_skills(db=db)
    results = []
    for s in skills:
        if not include_disabled and not s.is_enabled:
            continue
        if category and s.category.lower() != category.lower():
            continue
        results.append(s.to_dict())
    return results


@router.get("/status", response_model=Dict[str, Any])
def get_skills_status(db: Session = Depends(get_db)):
    """Returns diagnostic health, statistics, and validation status."""
    return global_skill_service.get_status(db=db)


@router.post("/search", response_model=List[Dict[str, Any]])
def search_skills(request: SkillSearchRequest, db: Session = Depends(get_db)):
    """Ranks skill candidates based on metadata relevance to the provided query."""
    candidates = global_skill_service.search_skills(
        query=request.query,
        limit=request.limit,
        include_disabled=request.include_disabled,
        db=db,
    )
    return [c.to_dict() for c in candidates]


@router.get("/{name}", response_model=Dict[str, Any])
def get_skill_detail(
    name: str,
    include_instructions: bool = Query(True, description="Whether to load full instruction body"),
    db: Session = Depends(get_db),
):
    """Retrieves metadata and optionally loads full instructions for a specific skill."""
    try:
        return global_skill_service.get_skill(name, load_instructions=include_instructions, db=db)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except (SkillParseError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


@router.post("/{name}/toggle", response_model=Dict[str, Any])
def toggle_skill_state(
    name: str,
    request: SkillToggleRequest,
    db: Session = Depends(get_db),
):
    """Enables or disables a skill in the active registry and database."""
    try:
        return global_skill_service.toggle_skill(name, is_enabled=request.is_enabled, db=db)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("/refresh", response_model=Dict[str, Any])
def refresh_skills(db: Session = Depends(get_db)):
    """Hot-reloads skills from disk, invalidates memory cache, and returns refreshed status."""
    return global_skill_service.refresh(db=db)


@router.post("/build-context", response_model=Dict[str, Any])
def build_skill_context(request: BuildContextRequest, db: Session = Depends(get_db)):
    """Loads selected skills into a bounded context. Strictly enforces budgets without silent truncation."""
    try:
        ctx = global_skill_service.build_context(
            skill_names=request.skill_names,
            max_tokens=request.max_tokens,
            max_skills=request.max_skills,
            db=db,
        )
        return ctx.to_dict()
    except SkillContextBudgetError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except SkillParseError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


@router.post("/evaluate-plan", response_model=Dict[str, Any])
def evaluate_and_plan(request: EvaluatePlanRequest, db: Session = Depends(get_db)):
    """
    Demonstrates ULTRON's two-stage reasoning pipeline:
    Lightweight intent check -> Skill candidate retrieval -> Tool discovery via Connectors Hub -> Section 20 gate.
    """
    bridge = UltronAgentBridge(db=db)
    proposal = bridge.evaluate_and_plan(user_prompt=request.prompt, max_skills=request.max_skills)
    return {
        "task_intent": proposal.task_intent,
        "is_trivial": proposal.is_trivial,
        "direct_response": proposal.direct_response,
        "selected_skills": proposal.selected_skills,
        "skill_context": proposal.skill_context,
        "discovered_tools": proposal.discovered_tools,
        "requires_human_approval": proposal.requires_human_approval,
        "approval_reasons": proposal.approval_reasons,
    }
