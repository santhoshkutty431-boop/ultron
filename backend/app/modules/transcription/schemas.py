from typing import List, Optional
from pydantic import BaseModel, Field


class TranscriptWordSchema(BaseModel):
    word: str
    start_time: float
    end_time: float
    confidence: float = 1.0


class TranscriptSegmentSchema(BaseModel):
    segment_index: int
    start_time: float
    end_time: float
    text: str
    language: str = "ta-en"
    confidence: float = 1.0
    speaker_id: Optional[str] = None
    words: List[TranscriptWordSchema] = Field(default_factory=list)


class TranscriptResult(BaseModel):
    language: str = "ta-en"
    detected_language: str = "ta-en"
    duration_seconds: float
    full_text: str
    segments: List[TranscriptSegmentSchema] = Field(default_factory=list)
    provider_name: str
    model_id: Optional[str] = None


class TranscriptionRequest(BaseModel):
    media_id: Optional[str] = None
    language: Optional[str] = None  # None for auto-detect (Tamil / English / Tanglish)
    prompt: Optional[str] = None
