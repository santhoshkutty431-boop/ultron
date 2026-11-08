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


@router.post("/transcribe/{media_id}", response_model=TranscriptResponse, status_code=status.HTTP_201_CREATED)
def transcribe_media(
    media_id: str,
    payload: Optional[TranscriptionRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    media = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Source media not found")

    project = db.query(Project).filter(Project.id == media.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this project.")

    storage = get_storage_driver()

    # Look for extracted clean audio asset or fall back to source video
    audio_asset = (
        db.query(MediaAsset)
        .filter(MediaAsset.source_media_id == media.id, MediaAsset.asset_type == "AUDIO_TRACK")
        .first()
    )
    if audio_asset:
        target_path = storage.get_file_path(audio_asset.storage_path)
    else:
        target_path = storage.get_file_path(media.storage_path)

    provider = get_transcription_provider()
    lang = payload.language if payload else None
    prompt = payload.prompt if payload else None

    try:
        result = provider.transcribe(target_path, language=lang, prompt=prompt)
    except TranscriptionNotConfiguredError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Transcription provider not configured: {str(e)}"
        )
    except TranscriptionProviderError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Transcription provider execution error: {str(e)}"
        )

    # Persist in DB
    transcript = Transcript(
        source_media_id=media.id,
        project_id=project.id,
        language=result.language,
        detected_language=result.detected_language,
        duration_seconds=result.duration_seconds,
        full_text=result.full_text,
        status="COMPLETED",
        provider_name=result.provider_name,
        model_id=result.model_id,
    )
    db.add(transcript)
    db.flush()

    # Persist segments & words
    for seg_schema in result.segments:
        seg = TranscriptSegment(
            transcript_id=transcript.id,
            segment_index=seg_schema.segment_index,
            start_time=seg_schema.start_time,
            end_time=seg_schema.end_time,
            text=seg_schema.text,
            language=seg_schema.language,
            confidence=seg_schema.confidence,
            speaker_id=seg_schema.speaker_id,
        )
        db.add(seg)
        db.flush()

        for w_schema in seg_schema.words:
            w = TranscriptWord(
                segment_id=seg.id,
                word=w_schema.word,
                start_time=w_schema.start_time,
                end_time=w_schema.end_time,
                confidence=w_schema.confidence,
            )
            db.add(w)

    db.commit()
    db.refresh(transcript)

    return get_transcript(media_id=media.id, db=db, current_user=current_user)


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
