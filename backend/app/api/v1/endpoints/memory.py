"""
ULTRON Stage 8: Advanced Memory & Knowledge System API Endpoints
Provides secure, RESTful management of:
- 6 Memory Categories (User, Project, Task, Episodic, Knowledge, Skill)
- Hybrid semantic & lexical search
- Episodic mission recall
- Document ingestion & Grounded RAG retrieval
- Consolidation, audit logging, and lifecycle control
"""

import os
import shutil
import tempfile
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status, Header
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.modules.memory.db_models import UltronMemoryRecord, MemoryType
from backend.app.modules.memory.orchestrator import MemoryOrchestrator, global_memory_orchestrator
from backend.app.api.v1.endpoints.agent_runtime import get_runtime_actor

router = APIRouter(dependencies=[Depends(get_current_owner)])


class MemoryCreateRequest(BaseModel):
    content: str = Field(..., description="Memory text content")
    title: Optional[str] = Field(None, description="Memory title or brief summary")
    memory_type: Optional[str] = Field(None, description="USER, PROJECT, TASK, EPISODIC, KNOWLEDGE, or SKILL")
    category: Optional[str] = Field(None, description="Detailed subcategory")
    project_id: Optional[str] = Field(None, description="Associated project ID")
    mission_id: Optional[str] = Field(None, description="Associated mission ID")
    task_id: Optional[str] = Field(None, description="Associated task ID")
    source_type: str = Field("OWNER", description="OWNER, AGENT, DOCUMENT, TOOL_RESULT, SYSTEM")
    source_reference: Optional[str] = Field(None, description="Source URL or document reference")
    confidence: float = Field(1.0, ge=0.0, le=1.0)
    sensitivity: Optional[str] = Field(None, description="PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED")
    importance: float = Field(0.5, ge=0.0, le=1.0)
    is_owner_approved: bool = Field(False, description="Whether owner explicitly consented")
    user_consent: bool = Field(False, description="Alias for owner consent")
    structured_metadata: Dict[str, Any] = Field(default_factory=dict)


class MemoryUpdateRequest(BaseModel):
    content: Optional[str] = None
    title: Optional[str] = None
    importance: Optional[float] = None


class MemorySearchRequest(BaseModel):
    query: str = Field(..., description="Natural language search query")
    memory_types: Optional[List[str]] = None
    project_id: Optional[str] = None
    limit: int = Field(10, ge=1, le=50)


class TextIngestRequest(BaseModel):
    document_name: str
    text_content: str
    file_type: str = "MARKDOWN"
    project_id: Optional[str] = None


class RAGQueryRequest(BaseModel):
    query: str = Field(..., description="Natural language search query")
    project_id: Optional[str] = None
    limit: Optional[int] = Field(None, description="Number of chunks to retrieve")
    top_k: int = Field(4, ge=1, le=20)
    confidence_threshold: float = Field(0.20, ge=0.0, le=1.0)


@router.post("", status_code=status.HTTP_200_OK)
@router.post("/write", status_code=status.HTTP_200_OK)
def create_memory(
    body: MemoryCreateRequest,
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Creates a new memory record with intelligent write gating, duplicate check, and secret redaction."""
    consent = body.is_owner_approved or body.user_consent or actor.get("is_owner", False)
    meta = dict(body.structured_metadata or {})
    if body.category:
        meta["category"] = body.category

    res = global_memory_orchestrator.remember(
        content=body.content,
        title=body.title,
        memory_type=body.memory_type,
        owner_id=actor.get("user_id", "owner"),
        project_id=body.project_id,
        mission_id=body.mission_id,
        task_id=body.task_id,
        source_type=body.source_type,
        source_reference=body.source_reference,
        confidence=body.confidence,
        importance=body.importance,
        is_owner_approved=consent,
        structured_metadata=meta,
        actor_id=actor.get("user_id", "owner"),
        actor_role=actor.get("role", "OWNER"),
        db=db,
    )
    if not res.success or not res.memory_record:
        raise HTTPException(status_code=400, detail=res.message)

    rec = res.memory_record
    if body.sensitivity and rec.sensitivity != body.sensitivity:
        rec.sensitivity = body.sensitivity
        db.commit()
        db.refresh(rec)

    return {
        "id": rec.memory_id,
        "memory_id": rec.memory_id,
        "memory_type": rec.memory_type,
        "category": rec.category,
        "title": rec.title,
        "content": rec.content,
        "sensitivity": rec.sensitivity,
        "verification_status": rec.verification_status,
        "is_duplicate": res.is_duplicate,
        "is_conflict": res.is_conflict,
        "message": res.message,
    }


@router.get("")
@router.get("/list")
def list_memories(
    memory_type: Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Lists memories with optional filtering and query search."""
    if q:
        items = global_memory_orchestrator.recall(
            query=q,
            db=db,
            memory_type=memory_type,
            project_id=project_id,
            actor_role=actor.get("role", "OWNER"),
            top_k=limit,
        )
        return [
            {
                "id": i.memory_id,
                "memory_id": i.memory_id,
                "memory_type": i.memory_type,
                "category": getattr(i, "category", i.memory_type.lower()),
                "title": i.title,
                "content": i.content,
                "score": i.score,
                "confidence": i.confidence,
                "source": i.source,
                "sensitivity": getattr(i, "sensitivity", "INTERNAL"),
                "created_at": i.created_at,
                "verification_status": i.verification_status,
            }
            for i in items
        ]

    query = db.query(UltronMemoryRecord).filter(UltronMemoryRecord.is_archived == False)
    if memory_type:
        query = query.filter(UltronMemoryRecord.memory_type == memory_type.upper())
    if project_id:
        query = query.filter(UltronMemoryRecord.project_id == project_id)

    # Scoping: Ordinary agents cannot see RESTRICTED or private USER memories
    if actor.get("role") in ["AGENT", "SPECIALIST"]:
        query = query.filter(
            UltronMemoryRecord.sensitivity.in_(["PUBLIC", "INTERNAL"]),
            UltronMemoryRecord.memory_type != MemoryType.USER.value,
        )

    records = query.order_by(UltronMemoryRecord.created_at.desc()).offset(offset).limit(limit).all()
    return [
        {
            "id": r.memory_id,
            "memory_id": r.memory_id,
            "memory_type": r.memory_type,
            "category": r.category,
            "title": r.title,
            "content": r.content,
            "confidence": r.confidence,
            "sensitivity": r.sensitivity,
            "importance": r.importance,
            "verification_status": r.verification_status,
            "owner_isolated": r.owner_isolated,
            "access_count": r.access_count,
            "project_id": r.project_id,
            "mission_id": r.mission_id,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in records
    ]


@router.post("/search")
def search_memories(
    body: MemorySearchRequest,
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Executes hybrid vector/lexical search across memories."""
    mem_type = body.memory_types[0] if (body.memory_types and len(body.memory_types) == 1) else None
    items = global_memory_orchestrator.recall(
        query=body.query,
        db=db,
        memory_type=mem_type,
        project_id=body.project_id,
        actor_role=actor.get("role", "OWNER"),
        top_k=body.limit,
    )
    return [
        {
            "id": i.memory_id,
            "memory_id": i.memory_id,
            "memory_type": i.memory_type,
            "category": getattr(i, "category", i.memory_type.lower()),
            "title": i.title,
            "content": i.content,
            "score": i.score,
            "confidence": i.confidence,
            "source": i.source,
            "sensitivity": getattr(i, "sensitivity", "INTERNAL"),
            "verification_status": i.verification_status,
            "project_id": i.project_id,
        }
        for i in items
    ]


@router.get("/stats")
def get_memory_stats(
    project_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Returns aggregated memory counts by category and vector index health."""
    return global_memory_orchestrator.get_stats(db=db, project_id=project_id)


@router.get("/episodic/recall")
def recall_similar_episodes(
    objective: str = Query(..., description="Proposed user objective or task prompt"),
    project_id: Optional[str] = Query(None),
    top_k: int = Query(3, ge=1, le=10),
    db: Session = Depends(get_db),
):
    """Recalls matching previous mission experiences and verified lessons."""
    episodes = global_memory_orchestrator.recall_similar_episodes(
        objective=objective,
        db=db,
        project_id=project_id,
        top_k=top_k,
    )
    return [
        {
            "id": ep.memory_id,
            "memory_id": ep.memory_id,
            "title": ep.title,
            "content": ep.content,
            "score": ep.score,
            "confidence": ep.confidence,
            "verification_status": ep.verification_status,
        }
        for ep in episodes
    ]


@router.post("/ingest/text")
def ingest_text_document(
    body: TextIngestRequest,
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Ingests, chunks, and vector-indexes raw text or markdown documents."""
    chunks = global_memory_orchestrator.ingestion_pipeline.ingest_text(
        db=db,
        document_name=body.document_name,
        text_content=body.text_content,
        file_type=body.file_type,
        project_id=body.project_id,
    )
    return {
        "status": "SUCCESS",
        "document_name": body.document_name,
        "chunk_count": len(chunks),
        "sanitized": any(c.sanitization_applied for c in chunks),
    }


@router.post("/rag/query")
def query_knowledge_rag(
    body: RAGQueryRequest,
    db: Session = Depends(get_db),
):
    """Executes grounded RAG search with explicit source citations and confidence metrics."""
    k = body.limit if body.limit is not None else body.top_k
    res = global_memory_orchestrator.retrieve_knowledge_rag(
        query=body.query,
        db=db,
        project_id=body.project_id,
        top_k=k,
        confidence_threshold=body.confidence_threshold,
    )
    citations_list = [
        c["citation"] if isinstance(c, dict) and "citation" in c else str(c)
        for c in res.citations
    ]
    return {
        "context": res.assembled_context,
        "assembled_context": res.assembled_context,
        "citations": citations_list,
        "confidence": res.confidence,
        "insufficient_evidence": res.insufficient_evidence,
        "chunks_retrieved": res.chunks_retrieved,
    }


@router.post("/consolidate")
def run_memory_consolidation(
    project_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Triggers memory consolidation: archives expired memories, merges duplicates, extracts skill lessons."""
    rep = global_memory_orchestrator.consolidate(db=db, project_id=project_id)
    return {
        "status": "SUCCESS",
        "archived_count": rep.stale_archived,
        "stale_archived": rep.stale_archived,
        "merged_count": rep.duplicates_merged,
        "duplicates_merged": rep.duplicates_merged,
        "lessons_synthesized": rep.lessons_synthesized,
        "details": rep.details,
    }


@router.post("/reindex")
@router.post("/rebuild-index")
def rebuild_vector_index(
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Rebuilds the vector index from canonical SQLite records."""
    total = global_memory_orchestrator.rebuild_indexes(db=db)
    return {"status": "REBUILT", "reindexed_entries": total, "memories_indexed": total, "chunks_indexed": 0}


@router.get("/{memory_id}")
def get_memory_by_id(
    memory_id: str,
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Retrieves a single memory record by ID."""
    rec = db.query(UltronMemoryRecord).filter(UltronMemoryRecord.memory_id == memory_id).first()
    if not rec or rec.is_archived:
        raise HTTPException(status_code=404, detail="Memory not found or archived.")
    return {
        "id": rec.memory_id,
        "memory_id": rec.memory_id,
        "memory_type": rec.memory_type,
        "category": rec.category,
        "title": rec.title,
        "content": rec.content,
        "owner_id": rec.owner_id,
        "project_id": rec.project_id,
        "mission_id": rec.mission_id,
        "source_type": rec.source_type,
        "confidence": rec.confidence,
        "sensitivity": rec.sensitivity,
        "importance": rec.importance,
        "version": rec.version,
        "verification_status": rec.verification_status,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
    }


@router.put("/{memory_id}")
def update_memory(
    memory_id: str,
    body: MemoryUpdateRequest,
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Updates memory content or importance, incrementing version."""
    rec = global_memory_orchestrator.lifecycle_manager.update_memory(
        memory_id=memory_id,
        content=body.content,
        title=body.title,
        importance=body.importance,
        actor_id=actor.get("user_id", "owner"),
        actor_role=actor.get("role", "OWNER"),
        db=db,
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return {"id": rec.memory_id, "memory_id": rec.memory_id, "version": rec.version, "status": "UPDATED"}


@router.delete("/{memory_id}")
def delete_memory(
    memory_id: str,
    hard_delete: bool = Query(False, description="Whether to permanently cascade delete"),
    hard: bool = Query(False, description="Alias for hard_delete"),
    db: Session = Depends(get_db),
    actor: Dict[str, Any] = Depends(get_runtime_actor),
):
    """Soft archives or hard-deletes a memory record."""
    is_hard = hard_delete or hard
    if is_hard:
        ok = global_memory_orchestrator.lifecycle_manager.delete(
            db=db,
            memory_id=memory_id,
            hard=True,
            actor_id=actor.get("user_id", "owner"),
            actor_role=actor.get("role", "OWNER"),
        )
    else:
        ok = global_memory_orchestrator.lifecycle_manager.archive_memory(
            memory_id=memory_id,
            actor_id=actor.get("user_id", "owner"),
            actor_role=actor.get("role", "OWNER"),
            db=db,
        )
    if not ok:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return {"id": memory_id, "memory_id": memory_id, "deleted": True, "hard_delete": is_hard, "status": "DELETED"}


@router.get("/{memory_id}/related")
def get_related_memories(
    memory_id: str,
    db: Session = Depends(get_db),
):
    """Traverses semantic relationships linked to this memory."""
    return global_memory_orchestrator.get_related(memory_id, db=db)


@router.get("/audit")
def get_memory_audit_trail(
    memory_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Returns memory audit trail."""
    return global_memory_orchestrator.lifecycle_manager.get_audit_trail(db=db, memory_id=memory_id, limit=limit)
