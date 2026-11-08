import hashlib
import json
import logging
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional
from temporalio import activity
from backend.app.core.config import settings
from backend.app.modules.media.ffprobe import FFprobeExtractor
from backend.app.modules.media.storage import get_storage_driver

logger = logging.getLogger("creator_os.workers.media")


def _resolve_ffmpeg_binary() -> str:
    resolved = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if not resolved:
        candidates = [
            r"C:\Users\Admin\AppData\Roaming\npm\ffmpeg.exe",
            r"C:\Users\Admin\tools\ffmpeg\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe",
        ]
        for c in candidates:
            if Path(c).is_file():
                return c
    return resolved or "ffmpeg"


@activity.defn
async def validate_media_checksum_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    storage_path = payload["storage_path"]
    expected_sha256 = payload["expected_sha256"].lower()

    storage = get_storage_driver()
    local_path = storage.get_file_path(storage_path)

    hasher = hashlib.sha256()
    with open(local_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            hasher.update(chunk)

    computed = hasher.hexdigest().lower()
    if computed != expected_sha256:
        raise ValueError(f"Checksum mismatch: expected {expected_sha256}, got {computed}")

    return {
        "status": "VALID",
        "sha256": computed,
        "size_bytes": local_path.stat().st_size
    }


@activity.defn
async def extract_ffprobe_metadata_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    storage_path = payload["storage_path"]
    storage = get_storage_driver()
    local_path = storage.get_file_path(storage_path)

    extractor = FFprobeExtractor()
    metadata = extractor.extract(local_path)
    return metadata.model_dump()


@activity.defn
async def extract_audio_stream_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    storage_path = payload["storage_path"]
    project_id = payload["project_id"]
    media_id = payload["media_id"]

    storage = get_storage_driver()
    input_video = storage.get_file_path(storage_path)

    output_dir = Path(settings.LOCAL_STORAGE_DIR) / "projects" / project_id / "audio"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_audio_path = output_dir / f"{media_id}_audio.aac"

    cmd = [
        _resolve_ffmpeg_binary(), "-y",
        "-i", str(input_video),
        "-vn",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_audio_path)
    ]

    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg audio extraction failed: {res.stderr[:200]}")

    hasher = hashlib.sha256()
    with open(output_audio_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            hasher.update(chunk)

    rel_key = f"projects/{project_id}/audio/{media_id}_audio.aac"
    return {
        "asset_type": "AUDIO_TRACK",
        "storage_path": rel_key,
        "file_size_bytes": output_audio_path.stat().st_size,
        "sha256_hash": hasher.hexdigest().lower(),
        "mime_type": "audio/aac",
    }


@activity.defn
async def generate_proxy_video_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    storage_path = payload["storage_path"]
    project_id = payload["project_id"]
    media_id = payload["media_id"]

    storage = get_storage_driver()
    input_video = storage.get_file_path(storage_path)

    output_dir = Path(settings.LOCAL_STORAGE_DIR) / "projects" / project_id / "proxies"
    output_dir.mkdir(parents=True, exist_ok=True)
    proxy_path = output_dir / f"{media_id}_proxy_720p.mp4"

    cmd = [
        _resolve_ffmpeg_binary(), "-y",
        "-i", str(input_video),
        "-vf", "scale=-2:720",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "24",
        "-c:a", "aac",
        "-b:a", "128k",
        str(proxy_path)
    ]

    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg proxy generation failed: {res.stderr[:200]}")

    hasher = hashlib.sha256()
    with open(proxy_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            hasher.update(chunk)

    rel_key = f"projects/{project_id}/proxies/{media_id}_proxy_720p.mp4"
    return {
        "asset_type": "PROXY_720P",
        "storage_path": rel_key,
        "file_size_bytes": proxy_path.stat().st_size,
        "sha256_hash": hasher.hexdigest().lower(),
        "mime_type": "video/mp4",
    }


@activity.defn
async def generate_waveform_data_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Generates normalized audio amplitude peaks for timeline display."""
    storage_path = payload["storage_path"]
    storage = get_storage_driver()
    input_file = storage.get_file_path(storage_path)

    # Use ffmpeg astats to get overall rms or sample raw pcm
    cmd = [
        _resolve_ffmpeg_binary(), "-i", str(input_file),
        "-ac", "1",
        "-ar", "8000",
        "-f", "s16le",
        "-"
    ]
    res = subprocess.run(cmd, capture_output=True, check=False)

    points_count = 100
    peaks: List[float] = [0.0] * points_count

    if res.returncode == 0 and res.stdout:
        raw_bytes = res.stdout
        total_samples = len(raw_bytes) // 2
        if total_samples > 0:
            samples_per_point = max(1, total_samples // points_count)
            import struct
            for i in range(points_count):
                start = i * samples_per_point * 2
                end = min(len(raw_bytes), (i + 1) * samples_per_point * 2)
                chunk = raw_bytes[start:end]
                if chunk:
                    fmt = f"<{len(chunk) // 2}h"
                    vals = struct.unpack(fmt, chunk)
                    max_val = max(abs(v) for v in vals) if vals else 0
                    peaks[i] = round(max_val / 32768.0, 3)

    return {
        "asset_type": "WAVEFORM_JSON",
        "peaks": peaks,
        "points_count": len(peaks)
    }
