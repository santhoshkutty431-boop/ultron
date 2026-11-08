import logging
import os
from pathlib import Path
from typing import Optional
import httpx
from backend.app.core.config import settings
from backend.app.modules.transcription.base import (
    BaseTranscriptionProvider,
    TranscriptionNotConfiguredError,
    TranscriptionProviderError,
)
from backend.app.modules.transcription.schemas import (
    TranscriptResult,
    TranscriptSegmentSchema,
    TranscriptWordSchema,
)

logger = logging.getLogger("creator_os.transcription.openai")


class OpenAITranscriptionAdapter(BaseTranscriptionProvider):
    """
    Production adapter for OpenAI Whisper API (v1/audio/transcriptions).
    Requires OPENAI_API_KEY environment variable.
    """

    def __init__(self, api_key: Optional[str] = None, model: str = "whisper-1"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY") or settings.TRANSCRIPTION_API_KEY
        self.model = model
        self.endpoint = "https://api.openai.com/v1/audio/transcriptions"

    @property
    def name(self) -> str:
        return "OpenAITranscriptionAdapter"

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.startswith("sk-") and len(self.api_key) > 20)

    def transcribe(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        prompt: Optional[str] = None
    ) -> TranscriptResult:
        if not self.is_configured():
            raise TranscriptionNotConfiguredError(
                "OpenAI Whisper API is not configured. Set OPENAI_API_KEY in your environment."
            )

        target = Path(audio_path).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Audio file not found: {target}")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
        }
        data = {
            "model": self.model,
            "response_format": "verbose_json",
            "timestamp_granularities[]": ["word", "segment"]
        }
        if language and language != "auto":
            data["language"] = language
        if prompt:
            data["prompt"] = prompt

        try:
            with open(target, "rb") as f:
                files = {"file": (target.name, f, "audio/mpeg")}
                with httpx.Client(timeout=180.0) as client:
                    resp = client.post(self.endpoint, headers=headers, data=data, files=files)

            if resp.status_code != 200:
                raise TranscriptionProviderError(
                    f"OpenAI Whisper API returned HTTP {resp.status_code}: {resp.text[:300]}"
                )

            res_json = resp.json()
            return self._parse_response(res_json)
        except httpx.RequestError as e:
            raise TranscriptionProviderError(f"Network dispatch error contacting OpenAI Whisper: {str(e)}")
        except Exception as e:
            if isinstance(e, (TranscriptionProviderError, FileNotFoundError)):
                raise
            raise TranscriptionProviderError(f"Unexpected OpenAI Whisper error: {str(e)}")

    def _parse_response(self, data: dict) -> TranscriptResult:
        full_text = data.get("text", "").strip()
        segments_data = data.get("segments", [])
        words_data = data.get("words", [])

        segments = []
        for idx, seg in enumerate(segments_data):
            seg_start = round(float(seg.get("start", 0.0)), 3)
            seg_end = round(float(seg.get("end", 0.0)), 3)

            # Map words belonging to this segment
            seg_words = [
                TranscriptWordSchema(
                    word=w.get("word", "").strip(),
                    start_time=round(float(w.get("start", 0.0)), 3),
                    end_time=round(float(w.get("end", 0.0)), 3),
                    confidence=1.0
                )
                for w in words_data
                if seg_start <= float(w.get("start", 0.0)) <= seg_end
            ]

            segments.append(
                TranscriptSegmentSchema(
                    segment_index=idx,
                    start_time=seg_start,
                    end_time=seg_end,
                    text=seg.get("text", "").strip(),
                    language=data.get("language", "ta-en"),
                    confidence=round(float(seg.get("avg_logprob", 1.0)), 2),
                    words=seg_words
                )
            )

        duration = segments[-1].end_time if segments else float(data.get("duration", 0.0))
        return TranscriptResult(
            language=data.get("language", "ta-en"),
            detected_language=data.get("language", "ta-en"),
            duration_seconds=duration,
            full_text=full_text,
            segments=segments,
            provider_name=self.name,
            model_id=self.model
        )
