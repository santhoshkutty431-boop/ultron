"""
CREATOR OS — Controlled Local Whisper CPU Benchmark Harness (Stage 3B)

Benchmarks `tiny`, `base`, and `small` faster-whisper / local Whisper models sequentially
on Windows CPU (`int8`), measuring wall-clock speed, real-time factor (RTF), baseline/peak
RAM via psutil, CPU utilization, Tamil/English/Tanglish output, word timestamps, and
long-audio stability.

CRITICAL SAFETY: Never auto-installs packages. If `faster-whisper` / `ctranslate2` are not
installed yet (awaiting Owner approval), emits a structured `BLOCKED` report and exits 2.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import psutil

from backend.app.modules.media.ffprobe import FFprobeExtractor
from backend.app.modules.transcription.adapters.local_whisper import (
    LocalWhisperTranscriptionAdapter,
    is_faster_whisper_available,
)


class ResourceSampler:
    """Samples process RSS MB and CPU% on a short interval during a benchmark run."""

    def __init__(self, interval_seconds: float = 0.1):
        self.interval_seconds = interval_seconds
        self._proc = psutil.Process(os.getpid())
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.baseline_rss_mb = self._proc.memory_info().rss / (1024 * 1024)
        self.peak_rss_mb = self.baseline_rss_mb
        self.cpu_samples: List[float] = []

    def start(self) -> None:
        self._proc.cpu_percent(interval=None)
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                rss_mb = self._proc.memory_info().rss / (1024 * 1024)
                if rss_mb > self.peak_rss_mb:
                    self.peak_rss_mb = rss_mb
                cpu = self._proc.cpu_percent(interval=None)
                if cpu > 0:
                    self.cpu_samples.append(cpu)
            except Exception:
                pass
            self._stop.wait(self.interval_seconds)

    def stop(self) -> Dict[str, Any]:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2.0)
        return {
            "baseline_rss_mb": round(self.baseline_rss_mb, 2),
            "peak_rss_mb": round(self.peak_rss_mb, 2),
            "delta_rss_mb": round(self.peak_rss_mb - self.baseline_rss_mb, 2),
            "avg_cpu_percent": round(sum(self.cpu_samples) / len(self.cpu_samples), 2) if self.cpu_samples else 0.0,
            "peak_cpu_percent": round(max(self.cpu_samples), 2) if self.cpu_samples else 0.0,
        }


def _resolve_ffmpeg() -> Optional[str]:
    resolved = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if resolved:
        return resolved
    for candidate in (
        r"C:\Users\Admin\AppData\Roaming\npm\ffmpeg.exe",
        r"C:\Users\Admin\tools\ffmpeg\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


def _build_long_audio_copy(src: Path, target_minutes: float, tmp_dir: Path) -> Path:
    ffmpeg_bin = _resolve_ffmpeg()
    if not ffmpeg_bin:
        raise RuntimeError("FFmpeg not found; cannot construct long-audio test clip.")
    out_wav = tmp_dir / f"long_sample_{int(target_minutes)}m.wav"
    target_seconds = int(round(target_minutes * 60.0))
    cmd = [
        ffmpeg_bin,
        "-y",
        "-stream_loop",
        "-1",
        "-i",
        str(src),
        "-t",
        str(target_seconds),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(out_wav),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not out_wav.is_file():
        raise RuntimeError(f"Failed creating {target_minutes}m long-audio clip: {res.stderr[:250]}")
    return out_wav


def run_benchmark(args: argparse.Namespace) -> Dict[str, Any]:
    available = is_faster_whisper_available()
    cli_available = shutil.which("whisper") is not None

    system_info = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu_logical_cores": psutil.cpu_count(logical=True),
        "cpu_physical_cores": psutil.cpu_count(logical=False),
        "total_ram_gb": round(psutil.virtual_memory().total / (1024 ** 3), 2),
        "available_ram_gb": round(psutil.virtual_memory().available / (1024 ** 3), 2),
        "faster_whisper_installed": available,
        "whisper_cli_installed": cli_available,
        "cpu_threads_requested": args.cpu_threads,
        "models_requested": args.models,
    }

    if not available and not cli_available:
        return {
            "status": "BLOCKED",
            "reason": "faster-whisper not installed (awaiting owner approval)",
            "required_packages": ["faster-whisper", "ctranslate2"],
            "system": system_info,
            "results": [],
        }

    if not args.audio:
        return {
            "status": "BLOCKED",
            "reason": "No genuine Tamil/English/Tanglish spoken audio sample path was provided via --audio.",
            "required_packages": ["faster-whisper", "ctranslate2"],
            "system": system_info,
            "results": [],
        }

    audio_path = Path(args.audio).expanduser().resolve()
    if not audio_path.is_file():
        return {
            "status": "BLOCKED",
            "reason": f"Audio sample not found at '{audio_path}'.",
            "system": system_info,
            "results": [],
        }

    try:
        probe_meta = FFprobeExtractor().extract(audio_path)
        audio_duration = float(probe_meta.duration_seconds or 0.0)
    except Exception:
        audio_duration = 0.0

    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="creator_os_whisper_bench_") as tmp_str:
        tmp_dir = Path(tmp_str)
        target_audio = audio_path
        if args.long_audio_minutes and args.long_audio_minutes > 0:
            target_audio = _build_long_audio_copy(audio_path, args.long_audio_minutes, tmp_dir)
            probe_long = FFprobeExtractor().extract(target_audio)
            audio_duration = float(probe_long.duration_seconds or (args.long_audio_minutes * 60.0))

        for model_name in args.models:
            LocalWhisperTranscriptionAdapter.release_cached_models()
            sampler = ResourceSampler(interval_seconds=0.1)
            sampler.start()
            t0 = time.perf_counter()
            error_msg: Optional[str] = None
            transcript_payload: Dict[str, Any] = {}
            try:
                adapter = LocalWhisperTranscriptionAdapter(
                    model_size=model_name,
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=args.cpu_threads,
                    cache_model=False,
                )
                tr = adapter.transcribe(target_audio, language=args.language)
                word_count = sum(len(seg.words) for seg in tr.segments)
                transcript_payload = {
                    "provider_name": tr.provider_name,
                    "model_id": tr.model_id,
                    "detected_language": tr.detected_language,
                    "duration_seconds": round(float(tr.duration_seconds or audio_duration), 3),
                    "segment_count": len(tr.segments),
                    "word_timestamp_count": word_count,
                    "text_preview": tr.full_text[:400],
                }
            except Exception as exc:
                error_msg = str(exc)
            finally:
                elapsed = round(time.perf_counter() - t0, 3)
                mem_cpu = sampler.stop()
                LocalWhisperTranscriptionAdapter.release_cached_models()

            eff_dur = transcript_payload.get("duration_seconds") or audio_duration or 0.0
            rtf = round(elapsed / eff_dur, 4) if eff_dur > 0 else None
            results.append({
                "model_size": model_name,
                "status": "FAILED" if error_msg else "COMPLETED",
                "error": error_msg,
                "elapsed_seconds": elapsed,
                "real_time_factor": rtf,
                "resources": mem_cpu,
                "transcript": transcript_payload,
            })

    overall = "COMPLETED" if results and all(r["status"] == "COMPLETED" for r in results) else "PARTIAL_OR_FAILED"
    return {
        "status": overall,
        "audio_file": str(audio_path),
        "long_audio_minutes": args.long_audio_minutes,
        "language": args.language,
        "system": system_info,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="CREATOR OS Local Whisper CPU Benchmark Harness")
    parser.add_argument("--audio", type=str, default=None, help="Path to real Tamil/English/Tanglish audio or video file")
    parser.add_argument("--models", nargs="+", default=["tiny", "base", "small"], help="Whisper model sizes to test sequentially")
    parser.add_argument("--cpu-threads", type=int, default=4, help="CPU thread limit for CTranslate2 INT8")
    parser.add_argument("--language", type=str, default="ta-en", help="Language hint (ta, en, ta-en, tanglish, auto)")
    parser.add_argument("--long-audio-minutes", type=float, default=0.0, help="Optional minutes target to test long-audio stability")
    parser.add_argument("--json-out", type=str, default=None, help="Optional file path to save structured JSON output")
    args = parser.parse_args()

    report = run_benchmark(args)
    output = json.dumps(report, indent=2, ensure_ascii=False)
    print(output)

    if args.json_out:
        out_path = Path(args.json_out).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output + "\n", encoding="utf-8")

    return 2 if report.get("status") == "BLOCKED" else (0 if report.get("status") == "COMPLETED" else 1)


if __name__ == "__main__":
    raise SystemExit(main())
