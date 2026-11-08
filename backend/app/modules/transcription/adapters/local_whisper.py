import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Optional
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

logger = logging.getLogger("creator_os.transcription.local_whisper")


class LocalWhisperTranscriptionAdapter(BaseTranscriptionProvider):
    """
    Self-hosted local Whisper CLI / faster-whisper execution adapter.
    Executes without external cloud network requests.
    """

    def __init__(self, model_name: str = "base"):
        self.model_name = model_name
        self.binary_path = self._resolve_whisper_binary()

    @staticmethod
    def _resolve_whisper_binary() -> Optional[str]:
        resolved = shutil.which("whisper") or shutil.which("whisper.exe")
        return resolved

    @property
    def name(self) -> str:
        return "LocalWhisperTranscriptionAdapter"

    def is_configured(self) -> bool:
        return bool(self.binary_path and Path(self.binary_path).exists())

    def transcribe(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        prompt: Optional[str] = None
    ) -> TranscriptResult:
        if not self.is_configured():
            raise TranscriptionNotConfiguredError(
                "Local Whisper binary is not installed on system PATH. Install via 'pip install openai-whisper' or install faster-whisper."
            )

        target = Path(audio_path).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Audio file not found: {target}")

        cmd = [
            self.binary_path,
            str(target),
            "--model", self.model_name,
            "--output_format", "json",
            "--verbose", "False"
        ]
        if language and language != "auto":
            cmd.extend(["--language", language])
        if prompt:
            cmd.extend(["--initial_prompt", prompt])

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=600)
            if res.returncode != 0:
                raise TranscriptionProviderError(f"Local whisper process failed (exit {res.returncode}): {res.stderr[:300]}")

            json_path = target.with_suffix(".json")
            if not json_path.is_file():
                raise TranscriptionProviderError("Whisper did not generate expected JSON transcript output.")

            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            json_path.unlink()  # Clean up temporary output

            return self._parse_json(data)
        except subprocess.TimeoutExpired:
            raise TranscriptionProviderError("Local whisper transcription timed out after 600 seconds.")
        except Exception as e:
            if isinstance(e, (TranscriptionProviderError, FileNotFoundError)):
                raise
            raise TranscriptionProviderError(f"Unexpected local whisper error: {str(e)}")

    def _parse_json(self, data: dict) -> TranscriptResult:
        full_text = data.get("text", "").strip()
        segments_data = data.get("segments", [])
        segments = []

        for idx, seg in enumerate(segments_data):
            words = []
            for w in seg.get("words", []):
                words.append(
                    TranscriptWordSchema(
                        word=w.get("word", "").strip(),
                        start_time=round(float(w.get("start", 0.0)), 3),
                        end_time=round(float(w.get("end", 0.0)), 3),
                        confidence=round(float(w.get("probability", 1.0)), 2)
                    )
                )

            segments.append(
                TranscriptSegmentSchema(
                    segment_index=idx,
                    start_time=round(float(seg.get("start", 0.0)), 3),
                    end_time=round(float(seg.get("end", 0.0)), 3),
                    text=seg.get("text", "").strip(),
                    language=data.get("language", "ta-en"),
                    confidence=round(float(seg.get("avg_logprob", 1.0)), 2),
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
            model_id=self.model_name
        )
