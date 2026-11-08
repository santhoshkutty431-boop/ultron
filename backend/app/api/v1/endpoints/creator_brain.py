from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import CreatorPlan, User
from backend.app.db.session import get_db
from backend.app.modules.creator_brain.provider_registry import ProviderRegistry, ProviderStatus
from backend.app.modules.creator_brain.schemas import (
    CreatorCommandResponse,
    IntentRequest,
    MemoryItem,
)
from backend.app.modules.creator_brain.service import CreatorBrainHandler

router = APIRouter(prefix="/brain", tags=["Creator Brain"])


@router.post("/command", response_model=CreatorCommandResponse)
def execute_command(
    req: IntentRequest,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Processes natural-language creator request and returns validated intent and plan."""
    handler = CreatorBrainHandler(db)
    return handler.handle_command(req, actor_role=owner.role)


@router.get("/providers", response_model=List[ProviderStatus])
def get_providers(owner: User = Depends(get_current_owner)):
    """Inspects provider configuration states truthfully."""
    registry = ProviderRegistry()
    return registry.list_all_statuses()


@router.get("/plans")
def list_plans(
    project_id: Optional[str] = None,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Lists persisted task plans and execution statuses."""
    q = db.query(CreatorPlan)
    if project_id:
        q = q.filter(CreatorPlan.project_id == project_id)
    plans = q.order_by(CreatorPlan.created_at.desc()).limit(50).all()
    return [
        {
            "plan_id": p.id,
            "project_id": p.project_id,
            "intent_type": p.intent_type,
            "original_prompt": p.original_prompt,
            "language": p.language,
            "status": p.status,
            "steps": p.steps,
            "estimated_cost": p.estimated_cost,
            "created_at": p.created_at.isoformat()
        }
        for p in plans
    ]


@router.get("/memories")
def list_memories(
    category: Optional[str] = None,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Lists persisted creator brand and style memories."""
    handler = CreatorBrainHandler(db)
    memories = handler.memory.list_all(category)
    return [
        {
            "id": m.id,
            "category": m.category,
            "key": m.key,
            "content": m.content,
            "confidence": m.confidence,
            "is_owner_approved": m.is_owner_approved,
            "created_at": m.created_at.isoformat(),
            "updated_at": m.updated_at.isoformat()
        }
        for m in memories
    ]


@router.post("/memories")
def create_or_update_memory(
    item: MemoryItem,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Stores brand guidelines or character definitions in creator memory."""
    handler = CreatorBrainHandler(db)
    try:
        mem = handler.memory.add_or_update(item)
        return {
            "id": mem.id,
            "category": mem.category,
            "key": mem.key,
            "content": mem.content,
            "status": "SAVED"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/memories/{memory_id}")
def delete_memory(
    memory_id: str,
    owner: User = Depends(get_current_owner),
    db: Session = Depends(get_db)
):
    """Deletes a creator memory."""
    handler = CreatorBrainHandler(db)
    success = handler.memory.delete(memory_id)
    if not success:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return {"message": "Memory deleted."}
