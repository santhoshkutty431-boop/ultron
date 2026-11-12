from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import (
    MediaAsset,
    Project,
    SourceMedia,
    Transcript,
    TranscriptSegment,
    TranscriptWord,
    User,
    utc_now,
)
from backend.app.db.session import get_db
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.transcription.base import (
    TranscriptionNotConfiguredError,
    TranscriptionProviderError,
)
from backend.app.modules.transcription.schemas import TranscriptionRequest
from backend.app.modules.transcription.service import get_transcription_provider

router = APIRouter()


class WordResponse(BaseModel):
    id: str
    word: str
    start_time: float
    end_time: float
    confidence: float


class SegmentResponse(BaseModel):
    id: str
    segment_index: int
    start_time: float
    end_time: float
    text: str
    language: str
    confidence: float
    speaker_id: Optional[str]
    words: List[WordResponse] = []


class TranscriptResponse(BaseModel):
    id: str
    source_media_id: str
    project_id: str
    language: str
    detected_language: str
    duration_seconds: float
    full_text: str
    status: str
    provider_name: str
    segments: List[SegmentResponse] = []
    created_at: str


class UpdateSegmentRequest(BaseModel):
    text: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None


@router.post("/transcribe/{media_id}", response_model=Any, status_code=status.HTTP_201_CREATED)
def transcribe_media(
    media_id: str,
    payload: Optional[TranscriptionRequest] = None,
    async_workflow: Optional[bool] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    from fastapi.responses import JSONResponse
    from backend.app.core.config import settings
    from backend.app.modules.transcription.pipeline_service import TranscriptionPipelineService
    from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

    media = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Source media not found")

    project = db.query(Project).filter(Project.id == media.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this project.")

    lang = payload.language if payload else None
    prompt = payload.prompt if payload else None

    db_url = str(getattr(getattr(db, "bind", None), "url", "") or "")
    is_in_memory_test = ":memory:" in db_url or settings.APP_ENV == "testing"
    use_temporal = bool(async_workflow) if async_workflow is not None else (not is_in_memory_test)

    svc = TranscriptionPipelineService(db)
    try:
        if use_temporal:
            res = svc.start_transcription(
                media_id=media.id,
                language=lang,
                prompt=prompt,
                trigger_workflow=True,
                require_temporal=True,
            )
            return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=res)

        svc.execute_transcription_sync(
            media_id=media.id,
            language=lang,
            prompt=prompt,
        )
        return get_transcript(media_id=media.id, db=db, current_user=current_user)
    except TranscriptionNotConfiguredError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Transcription provider not configured: {str(e)}",
        )
    except TemporalUnavailableError as te:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{te.error_code}: {str(te)}",
        )
    except TranscriptionProviderError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Transcription provider execution error: {str(e)}",
        )
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=404, detail=str(fnf))


@router.get("/{media_id}", response_model=TranscriptResponse)
def get_transcript(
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

    transcript = (
        db.query(Transcript)
        .filter(Transcript.source_media_id == media.id)
        .order_by(Transcript.created_at.desc())
        .first()
    )
    if not transcript:
        raise HTTPException(status_code=404, detail="No transcript found for this media. Run transcription first.")

    segments_out = []
    for s in transcript.segments:
        words_out = [
            WordResponse(
                id=w.id,
                word=w.word,
                start_time=w.start_time,
                end_time=w.end_time,
                confidence=w.confidence,
            )
            for w in s.words
        ]
        segments_out.append(
            SegmentResponse(
                id=s.id,
                segment_index=s.segment_index,
                start_time=s.start_time,
                end_time=s.end_time,
                text=s.text,
                language=s.language,
                confidence=s.confidence,
                speaker_id=s.speaker_id,
                words=words_out,
            )
        )

    return TranscriptResponse(
        id=transcript.id,
        source_media_id=transcript.source_media_id,
        project_id=transcript.project_id,
        language=transcript.language,
        detected_language=transcript.detected_language,
        duration_seconds=transcript.duration_seconds,
        full_text=transcript.full_text,
        status=transcript.status,
        provider_name=transcript.provider_name,
        segments=segments_out,
        created_at=transcript.created_at.isoformat(),
    )


@router.patch("/segments/{segment_id}", response_model=SegmentResponse)
def update_transcript_segment(
    segment_id: str,
    payload: UpdateSegmentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    seg = db.query(TranscriptSegment).filter(TranscriptSegment.id == segment_id).first()
    if not seg:
        raise HTTPException(status_code=404, detail="Transcript segment not found")

    transcript = db.query(Transcript).filter(Transcript.id == seg.transcript_id).first()
    project = db.query(Project).filter(Project.id == transcript.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this transcript.")

    if payload.text is not None:
        seg.text = payload.text
    if payload.start_time is not None:
        seg.start_time = payload.start_time
    if payload.end_time is not None:
        seg.end_time = payload.end_time

    db.commit()
    db.refresh(seg)

    words_out = [
        WordResponse(
            id=w.id,
            word=w.word,
            start_time=w.start_time,
            end_time=w.end_time,
            confidence=w.confidence,
        )
        for w in seg.words
    ]
    return SegmentResponse(
        id=seg.id,
        segment_index=seg.segment_index,
        start_time=seg.start_time,
        end_time=seg.end_time,
        text=seg.text,
        language=seg.language,
        confidence=seg.confidence,
        speaker_id=seg.speaker_id,
        words=words_out,
    )
