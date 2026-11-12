"""
CREATOR OS — Local Whisper / Faster-Whisper Adapter
CPU-safe, sequential-admission local transcription adapter supporting:
  1. Primary: faster-whisper (CTranslate2 INT8 quantization on CPU) with word timestamps
     and VAD segmentation for Tamil, English, and Tanglish code-switching.
  2. Secondary fallback: OpenAI `whisper` CLI with `--word_timestamps True`.
  3. Honest TranscriptionNotConfiguredError when neither runtime is installed.
"""

import gc
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
from typing import Callable, Optional, Tuple

from backend.app.core.config import settings
from backend.app.core.logging import get_logger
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

logger = get_logger("creator_os.transcription.local_whisper")

# Global sequential admission lock so concurrent calls never double-load Whisper weights into RAM.
_WHISPER_EXECUTION_LOCK = threading.Lock()
_MODEL_CACHE: dict[Tuple[str, str, str, int], object] = {}


def is_faster_whisper_available() -> bool:
    """Returns True only when both faster_whisper and ctranslate2 packages are importable."""
    return (
        importlib.util.find_spec("faster_whisper") is not None
        and importlib.util.find_spec("ctranslate2") is not None
    )


def resolve_whisper_language(language: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """
    Normalizes Creator OS language tags (`ta`, `en`, `ta-en`, `tanglish`, `auto`)
    into Whisper ISO language parameter + optional Tanglish code-switching prompt hint.
    """
    norm = (language or "").strip().lower()
    if norm in ("", "auto", "ta-en", "tanglish"):
        return (
            None,
            "Mixed Tamil and English conversation (Tanglish) with clear punctuation.",
        )
    return norm, None


class LocalWhisperTranscriptionAdapter(BaseTranscriptionProvider):
    """
    Executes speech-to-text locally using faster-whisper (preferred) or whisper CLI fallback.
    """

    def __init__(
        self,
        model_size: Optional[str] = None,
        device: Optional[str] = None,
        compute_type: Optional[str] = None,
        cpu_threads: Optional[int] = None,
        whisper_binary: str = "whisper",
        cache_model: bool = True,
    ):
        self.model_size = model_size or getattr(settings, "LOCAL_WHISPER_MODEL", "base")
        self.device = device or getattr(settings, "LOCAL_WHISPER_DEVICE", "cpu")
        self.compute_type = compute_type or getattr(settings, "LOCAL_WHISPER_COMPUTE_TYPE", "int8")
        self.cpu_threads = int(cpu_threads or getattr(settings, "LOCAL_WHISPER_CPU_THREADS", 4))
        self.whisper_binary = whisper_binary
        self.cache_model = cache_model

    @property
    def name(self) -> str:
        return "local_whisper"

    @property
    def backend_runtime(self) -> str:
        if is_faster_whisper_available():
            return "faster_whisper"
        if shutil.which(self.whisper_binary):
            return "whisper_cli"
        return "unconfigured"

    def is_configured(self) -> bool:
        return is_faster_whisper_available() or (shutil.which(self.whisper_binary) is not None)

    @classmethod
    def release_cached_models(cls) -> None:
        """Releases cached faster-whisper models to reclaim RAM cleanly."""
        with _WHISPER_EXECUTION_LOCK:
            _MODEL_CACHE.clear()
            gc.collect()

    @staticmethod
    def _normalize_to_wav_16k(input_path: Path, work_dir: Path) -> Path:
        """
        Extracts/converts arbitrary video or compressed audio to 16kHz mono PCM WAV
        via FFmpeg for consistent local Whisper throughput and accurate timestamps.
        """
        if input_path.suffix.lower() == ".wav":
            # Re-encode through ffmpeg if available to guarantee 16kHz mono PCM, otherwise pass through
            ffmpeg_bin = shutil.which("ffmpeg")
            if not ffmpeg_bin:
                return input_path
        else:
            ffmpeg_bin = shutil.which("ffmpeg")
            if not ffmpeg_bin:
                return input_path

        wav_out = work_dir / f"{input_path.stem}_16k.wav"
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(input_path),
            "-vn",
            "-acodec",
            "pcm_s16le",
            "-ar",
            "16000",
            "-ac",
            "1",
            str(wav_out),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if res.returncode != 0 or not wav_out.exists() or wav_out.stat().st_size == 0:
            logger.warning(
                f"FFmpeg WAV normalization fallback to raw input for {input_path.name}: "
                f"{(res.stderr or '')[:200]}"
            )
            return input_path
        return wav_out

    def _get_or_load_faster_whisper(self):
        from faster_whisper import WhisperModel

        cache_key = (self.model_size, self.device, self.compute_type, self.cpu_threads)
        if self.cache_model and cache_key in _MODEL_CACHE:
            return _MODEL_CACHE[cache_key]

        model = WhisperModel(
            self.model_size,
            device=self.device,
            compute_type=self.compute_type,
            cpu_threads=self.cpu_threads,
        )
        if self.cache_model:
            # Keep at most 1 model loaded in RAM on local CPU hosts
            _MODEL_CACHE.clear()
            _MODEL_CACHE[cache_key] = model
        return model

    def _transcribe_faster_whisper(
        self,
        media_path: Path,
        language: Optional[str],
        prompt: Optional[str],
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> TranscriptResult:
        whisper_lang, default_prompt = resolve_whisper_language(language)
        eff_prompt = prompt if prompt is not None else default_prompt

        with tempfile.TemporaryDirectory() as tmp_dir:
            norm_path = self._normalize_to_wav_16k(media_path, Path(tmp_dir))
            if progress_callback:
                progress_callback(15, f"Loading faster-whisper '{self.model_size}' ({self.compute_type})")

            model = self._get_or_load_faster_whisper()
            if progress_callback:
                progress_callback(25, f"Transcribing with faster-whisper ({self.model_size})")

            segments_gen, info = model.transcribe(
                str(norm_path),
                language=whisper_lang,
                initial_prompt=eff_prompt,
                word_timestamps=True,
                vad_filter=True,
            )

            total_duration = float(getattr(info, "duration", 0.0) or 0.0)
            detected_lang = str(getattr(info, "language", None) or (language or "ta-en"))

            segments = []
            full_text_parts = []
            for idx, seg in enumerate(segments_gen):
                seg_text = (seg.text or "").strip()
                if seg_text:
                    full_text_parts.append(seg_text)
                words = []
                for w in getattr(seg, "words", None) or []:
                    w_txt = (w.word or "").strip()
                    if not w_txt:
                        continue
                    words.append(
                        TranscriptWordSchema(
                            word=w_txt,
                            start_time=float(w.start),
                            end_time=float(w.end),
                            confidence=float(getattr(w, "probability", 1.0) or 1.0),
                        )
                    )
                segments.append(
                    TranscriptSegmentSchema(
                        segment_index=idx,
                        start_time=float(seg.start),
                        end_time=float(seg.end),
                        text=seg_text,
                        language=detected_lang,
                        confidence=float(getattr(seg, "avg_logprob", 1.0) or 1.0),
                        words=words,
                    )
                )
                if progress_callback and total_duration > 0:
                    pct = min(92, max(25, 25 + int((float(seg.end) / total_duration) * 65)))
                    progress_callback(pct, f"Transcribed {seg.end:.1f}s / {total_duration:.1f}s")

            if not self.cache_model:
                del model
                gc.collect()

            final_duration = total_duration if total_duration > 0 else (segments[-1].end_time if segments else 0.0)
            return TranscriptResult(
                language=language or detected_lang or "ta-en",
                detected_language=detected_lang,
                duration_seconds=final_duration,
                full_text=" ".join(full_text_parts).strip(),
                segments=segments,
                provider_name=self.name,
                model_id=f"faster-whisper-{self.model_size}-{self.compute_type}",
            )

    def _transcribe_whisper_cli(
        self,
        media_path: Path,
        language: Optional[str],
        prompt: Optional[str],
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> TranscriptResult:
        whisper_lang, default_prompt = resolve_whisper_language(language)
        eff_prompt = prompt if prompt is not None else default_prompt

        with tempfile.TemporaryDirectory() as tmp_dir:
            norm_path = self._normalize_to_wav_16k(media_path, Path(tmp_dir))
            if progress_callback:
                progress_callback(25, f"Running whisper CLI ({self.model_size})")

            cmd = [
                self.whisper_binary,
                str(norm_path),
                "--model",
                self.model_size,
                "--output_format",
                "json",
                "--word_timestamps",
                "True",
                "--output_dir",
                tmp_dir,
            ]
            if whisper_lang:
                cmd.extend(["--language", whisper_lang])
            if eff_prompt:
                cmd.extend(["--initial_prompt", eff_prompt])

            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
                if res.returncode != 0:
                    raise TranscriptionProviderError(f"Local whisper failed: {res.stderr[:400]}")

                json_out = Path(tmp_dir) / f"{norm_path.stem}.json"
                if not json_out.exists():
                    raise TranscriptionProviderError("Local whisper completed but JSON output missing.")

                data = json.loads(json_out.read_text(encoding="utf-8"))
                segments = []
                for idx, seg in enumerate(data.get("segments", [])):
                    words = [
                        TranscriptWordSchema(
                            word=w.get("word", "").strip(),
                            start_time=float(w.get("start", 0.0)),
                            end_time=float(w.get("end", 0.0)),
                            confidence=float(w.get("probability", 1.0)),
                        )
                        for w in seg.get("words", [])
                    ]
                    segments.append(
                        TranscriptSegmentSchema(
                            segment_index=idx,
                            start_time=float(seg.get("start", 0.0)),
                            end_time=float(seg.get("end", 0.0)),
                            text=seg.get("text", "").strip(),
                            language=data.get("language", language or "ta-en"),
                            confidence=1.0,
                            words=words,
                        )
                    )

                duration = segments[-1].end_time if segments else 0.0
                return TranscriptResult(
                    language=data.get("language", language or "ta-en"),
                    detected_language=data.get("language", "ta-en"),
                    duration_seconds=duration,
                    full_text=data.get("text", "").strip(),
                    segments=segments,
                    provider_name=self.name,
                    model_id=f"whisper-cli-{self.model_size}",
                )
            except subprocess.TimeoutExpired as exc:
                raise TranscriptionProviderError("Local whisper process timed out.") from exc

    def transcribe(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> TranscriptResult:
        if not self.is_configured():
            raise TranscriptionNotConfiguredError(
                "Local transcription requires 'faster-whisper' (recommended for CPU INT8) or the "
                "'whisper' CLI executable. Neither runtime is currently installed."
            )

        target = Path(audio_path)
        if not target.exists():
            raise FileNotFoundError(f"Audio/video file not found for transcription: {target}")

        # Sequential admission ensures bounded local RAM and stable CPU throughput
        with _WHISPER_EXECUTION_LOCK:
            if is_faster_whisper_available():
                return self._transcribe_faster_whisper(
                    target,
                    language=language,
                    prompt=prompt,
                    progress_callback=progress_callback,
                )
            return self._transcribe_whisper_cli(
                target,
                language=language,
                prompt=prompt,
                progress_callback=progress_callback,
            )
