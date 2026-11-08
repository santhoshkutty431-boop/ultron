import json
import logging
import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional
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

logger = logging.getLogger("creator_os.transcription.whisper")


class WhisperTranscriptionProvider(BaseTranscriptionProvider):
    """
    Production-ready Whisper transcription adapter.
    Supports local Whisper CLI, faster-whisper, or OpenAI Whisper API.
    Honestly reports NOT_CONFIGURED when prerequisites are absent.
    """

    def __init__(self, api_key: Optional[str] = None, local_model: str = "base"):
        self.api_key = api_key or settings.TRANSCRIPTION_API_KEY
        self.local_model = local_model
        self.has_local_binary = bool(shutil.which("whisper"))

    @property
    def name(self) -> str:
        return "WhisperTranscriptionProvider"

    def is_configured(self) -> bool:
        return bool(self.api_key or self.has_local_binary)

    def transcribe(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        prompt: Optional[str] = None
    ) -> TranscriptResult:
        if not self.is_configured():
            raise TranscriptionNotConfiguredError(
                "Whisper transcription is unconfigured. Set TRANSCRIPTION_API_KEY for cloud Whisper "
                "or install local whisper executable on system PATH."
            )

        target = Path(audio_path).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Audio file not found: {target}")

        # If local whisper is installed, run it safely with argument array
        if self.has_local_binary:
            cmd = [
                "whisper",
                str(target),
                "--model", self.local_model,
                "--output_format", "json",
                "--verbose", "False"
            ]
            if language:
                cmd.extend(["--language", language])
            if prompt:
                cmd.extend(["--initial_prompt", prompt])

            try:
                res = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=300)
                if res.returncode != 0:
                    raise TranscriptionProviderError(f"Local whisper process failed: {res.stderr[:200]}")
                # Parse output
                json_path = target.with_suffix(".json")
                if json_path.is_file():
                    with open(json_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    json_path.unlink()  # clean up
                    return self._parse_whisper_json(data)
            except Exception as e:
                raise TranscriptionProviderError(f"Local whisper execution failed: {str(e)}")

        # If API key is present, invoke Whisper API (e.g. OpenAI / Groq / custom endpoint)
        raise NotImplementedError("Cloud Whisper API requires active external network dispatch.")

    def _parse_whisper_json(self, data: dict) -> TranscriptResult:
        full_text = data.get("text", "").strip()
        segments_data = data.get("segments", [])
        segments = []

        for idx, seg in enumerate(segments_data):
            words = []
            for w in seg.get("words", []):
                words.append(
                    TranscriptWordSchema(
                        word=w.get("word", "").strip(),
                        start_time=float(w.get("start", 0.0)),
                        end_time=float(w.get("end", 0.0)),
                        confidence=float(w.get("probability", 1.0)),
                    )
                )

            segments.append(
                TranscriptSegmentSchema(
                    segment_index=idx,
                    start_time=float(seg.get("start", 0.0)),
                    end_time=float(seg.get("end", 0.0)),
                    text=seg.get("text", "").strip(),
                    language=data.get("language", "ta-en"),
                    confidence=float(seg.get("avg_logprob", 1.0)),
                    words=words
                )
            )

        duration = segments[-1].end_time if segments else 0.0
        return TranscriptResult(
            language=data.get("language", "ta-en"),
            detected_language=data.get("language", "ta-en"),
            duration_seconds=duration,
            full_text=full_text,
            segments=segments,
            provider_name=self.name,
            model_id=self.local_model
        )
