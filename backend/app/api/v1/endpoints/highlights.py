from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import (
    HighlightCandidate,
    Project,
    SourceMedia,
    Transcript,
    User,
    utc_now,
)
from backend.app.db.session import get_db
from backend.app.modules.analysis.scene_detector import SceneDetector
from backend.app.modules.highlights.engine import HighlightScoringEngine
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.transcription.schemas import (
    TranscriptResult,
    TranscriptSegmentSchema,
    TranscriptWordSchema,
)

router = APIRouter()


class HighlightCandidateResponse(BaseModel):
    id: str
    source_media_id: str
    project_id: str
    title: str
    start_time: float
    end_time: float
    duration_seconds: float
    category: str
    overall_score: float
    hook_score: float
    retention_score: float
    flow_score: float
    explanation: str
    transcript_excerpt: str
    status: str
    metadata_json: Optional[Dict[str, Any]]
    created_at: str


class UpdateCandidateRequest(BaseModel):
    status: Optional[str] = None  # ACCEPTED, REJECTED, EDITED
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    title: Optional[str] = None


@router.post("/generate/{media_id}", response_model=Any)
def generate_highlights(
    media_id: str,
    async_workflow: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    from fastapi.responses import JSONResponse
    from backend.app.core.config import settings
    from backend.app.modules.highlights.service import HighlightService
    from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

    media = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Source media not found")

    project = db.query(Project).filter(Project.id == media.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this media.")

    db_url = str(getattr(getattr(db, "bind", None), "url", "") or "")
    is_in_memory_test = ":memory:" in db_url or settings.APP_ENV == "testing"
    use_temporal = bool(async_workflow) if async_workflow is not None else (not is_in_memory_test)

    svc = HighlightService(db)
    try:
        if use_temporal:
            res = svc.start_highlight_generation(
                media_id=media.id,
                min_duration=15.0,
                max_duration=60.0,
                trigger_workflow=True,
                require_temporal=True,
            )
            return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=res)

        created_records = svc.execute_highlight_generation_sync(
            media_id=media.id,
            min_duration=15.0,
            max_duration=60.0,
        )
    except TemporalUnavailableError as te:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{te.error_code}: {str(te)}",
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    return [
        HighlightCandidateResponse(
            id=c.id,
            source_media_id=c.source_media_id,
            project_id=c.project_id,
            title=c.title,
            start_time=c.start_time,
            end_time=c.end_time,
            duration_seconds=c.duration_seconds,
            category=c.category,
            overall_score=c.overall_score,
            hook_score=c.hook_score,
            retention_score=c.retention_score,
            flow_score=c.flow_score,
            explanation=c.explanation,
            transcript_excerpt=c.transcript_excerpt,
            status=c.status,
            metadata_json=c.metadata_json,
            created_at=c.created_at.isoformat(),
        )
        for c in created_records
    ]


@router.get("/{media_id}", response_model=List[HighlightCandidateResponse])
def list_highlights(
    media_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    media = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Source media not found")

    project = db.query(Project).filter(Project.id == media.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this media.")

    candidates = (
        db.query(HighlightCandidate)
        .filter(HighlightCandidate.source_media_id == media.id)
        .order_by(HighlightCandidate.overall_score.desc())
        .all()
    )

    return [
        HighlightCandidateResponse(
            id=c.id,
            source_media_id=c.source_media_id,
            project_id=c.project_id,
            title=c.title,
            start_time=c.start_time,
            end_time=c.end_time,
            duration_seconds=c.duration_seconds,
            category=c.category,
            overall_score=c.overall_score,
            hook_score=c.hook_score,
            retention_score=c.retention_score,
            flow_score=c.flow_score,
            explanation=c.explanation,
            transcript_excerpt=c.transcript_excerpt,
            status=c.status,
            metadata_json=c.metadata_json,
            created_at=c.created_at.isoformat(),
        )
        for c in candidates
    ]


@router.patch("/{candidate_id}", response_model=HighlightCandidateResponse)
def update_highlight_candidate(
    candidate_id: str,
    payload: UpdateCandidateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    cand = db.query(HighlightCandidate).filter(HighlightCandidate.id == candidate_id).first()
    if not cand:
        raise HTTPException(status_code=404, detail="Highlight candidate not found")

    project = db.query(Project).filter(Project.id == cand.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this candidate.")

    if payload.status is not None:
        if payload.status not in ("CANDIDATE", "ACCEPTED", "REJECTED", "EDITED"):
            raise HTTPException(status_code=400, detail="Invalid status value.")
        cand.status = payload.status

    if payload.title is not None:
        cand.title = payload.title

    if payload.start_time is not None:
        cand.start_time = payload.start_time
    if payload.end_time is not None:
        cand.end_time = payload.end_time

    if payload.start_time is not None or payload.end_time is not None:
        if cand.start_time >= cand.end_time:
            raise HTTPException(status_code=400, detail="start_time must be strictly less than end_time")
        cand.duration_seconds = round(cand.end_time - cand.start_time, 2)
        if cand.status != "REJECTED":
            cand.status = "EDITED"

    cand.updated_at = utc_now()
    db.commit()
    db.refresh(cand)

    return HighlightCandidateResponse(
        id=cand.id,
        source_media_id=cand.source_media_id,
        project_id=cand.project_id,
        title=cand.title,
        start_time=cand.start_time,
        end_time=cand.end_time,
        duration_seconds=cand.duration_seconds,
        category=cand.category,
        overall_score=cand.overall_score,
        hook_score=cand.hook_score,
        retention_score=cand.retention_score,
        flow_score=cand.flow_score,
        explanation=cand.explanation,
        transcript_excerpt=cand.transcript_excerpt,
        status=cand.status,
        metadata_json=cand.metadata_json,
        created_at=cand.created_at.isoformat(),
    )
