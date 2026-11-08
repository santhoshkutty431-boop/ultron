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


@router.post("/generate/{media_id}", response_model=List[HighlightCandidateResponse])
def generate_highlights(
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

    transcript_record = (
        db.query(Transcript)
        .filter(Transcript.source_media_id == media.id)
        .order_by(Transcript.created_at.desc())
        .first()
    )
    if not transcript_record:
        raise HTTPException(
            status_code=400,
            detail="Cannot generate highlights: media has not been transcribed yet. Run /api/v1/transcripts/transcribe first."
        )

    # Convert DB transcript to schema
    segments_schema = []
    for s in transcript_record.segments:
        words_schema = [
            TranscriptWordSchema(
                word=w.word,
                start_time=w.start_time,
                end_time=w.end_time,
                confidence=w.confidence,
            )
            for w in s.words
        ]
        segments_schema.append(
            TranscriptSegmentSchema(
                segment_index=s.segment_index,
                start_time=s.start_time,
                end_time=s.end_time,
                text=s.text,
                language=s.language,
                confidence=s.confidence,
                speaker_id=s.speaker_id,
                words=words_schema,
            )
        )

    t_result = TranscriptResult(
        language=transcript_record.language,
        detected_language=transcript_record.detected_language,
        duration_seconds=transcript_record.duration_seconds,
        full_text=transcript_record.full_text,
        segments=segments_schema,
        provider_name=transcript_record.provider_name,
        model_id=transcript_record.model_id,
    )

    # Scene boundary detection
    storage = get_storage_driver()
    video_path = storage.get_file_path(media.storage_path)
    detector = SceneDetector()
    try:
        scene_cuts = detector.detect_scenes(video_path)
    except Exception:
        scene_cuts = []

    # Highlight Candidate Scoring
    engine = HighlightScoringEngine(min_duration=15.0, max_duration=60.0)
    candidates = engine.generate_candidates(t_result, scene_cuts)

    # Clean up previous candidate highlights for this media
    db.query(HighlightCandidate).filter(HighlightCandidate.source_media_id == media.id).delete()

    created_records = []
    for cand in candidates:
        rec = HighlightCandidate(
            source_media_id=media.id,
            project_id=project.id,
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
            status="CANDIDATE",
            metadata_json=cand.metadata_json,
        )
        db.add(rec)
        created_records.append(rec)

    db.commit()
    for r in created_records:
        db.refresh(r)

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
