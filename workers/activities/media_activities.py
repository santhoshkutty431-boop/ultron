import asyncio
from datetime import datetime, timezone
import hashlib
import json
import logging
import math
import shutil
import struct
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional
from temporalio import activity
from backend.app.core.config import settings
from backend.app.db.models import MediaAsset, ProductionJob, SourceMedia
from backend.app.db.session import SessionLocal
from backend.app.modules.media.ffprobe import FFprobeExtractor
from backend.app.modules.media.storage import get_storage_driver

logger = logging.getLogger("creator_os.workers.media")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _safe_heartbeat(detail: str):
    """Safely emits Temporal activity heartbeat if within an active activity context."""
    try:
        activity.heartbeat(detail)
    except (RuntimeError, Exception):
        pass


def _current_attempt() -> int:
    try:
        return int(activity.info().attempt)
    except (RuntimeError, Exception):
        return 1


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


def _compute_file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest().lower()


def _update_media_job_progress(
    payload: Dict[str, Any],
    *,
    current_step: str,
    progress_percent: float,
    status: str = "RUNNING",
    detail: str = "",
    mark_source_ready: bool = False,
) -> None:
    """Safely persists media ingestion progress & heartbeat to DB when rows exist."""
    job_id = payload.get("production_job_id")
    media_id = payload.get("media_id")
    if not job_id and not media_id:
        return
    try:
        db = SessionLocal()
    except Exception:
        return
    try:
        if job_id:
            job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
            if job:
                job.status = status
                job.current_step = current_step
                job.progress_percent = progress_percent
                job.heartbeat_at = _utc_now()
                job.heartbeat_detail = detail or current_step
                job.attempt_count = max(int(job.attempt_count or 0), _current_attempt())
                if status == "COMPLETED":
                    job.completed_at = _utc_now()
                    job.error_message = None
        if mark_source_ready and media_id:
            source = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
            if source:
                source.status = "READY"
        db.commit()
    except Exception as exc:
        logger.debug("Skipped DB progress update in media activity: %s", exc)
        db.rollback()
    finally:
        db.close()


def _upsert_media_asset(
    payload: Dict[str, Any],
    *,
    asset_type: str,
    storage_path: str,
    file_size_bytes: int,
    sha256_hash: str,
    mime_type: str,
    metadata_json: Optional[Dict[str, Any]] = None,
) -> None:
    """Idempotently records a derived MediaAsset only if parent Project and SourceMedia exist."""
    project_id = payload.get("project_id")
    media_id = payload.get("media_id")
    if not project_id or not media_id:
        return
    try:
        db = SessionLocal()
    except Exception:
        return
    try:
        source = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
        if not source:
            return
        existing = (
            db.query(MediaAsset)
            .filter(
                MediaAsset.source_media_id == media_id,
                MediaAsset.asset_type == asset_type,
            )
            .first()
        )
        if existing:
            existing.storage_path = storage_path
            existing.file_size_bytes = file_size_bytes
            existing.sha256_hash = sha256_hash
            existing.mime_type = mime_type
            if metadata_json is not None:
                existing.metadata_json = metadata_json
        else:
            db.add(
                MediaAsset(
                    project_id=project_id,
                    source_media_id=media_id,
                    asset_type=asset_type,
                    storage_path=storage_path,
                    file_size_bytes=file_size_bytes,
                    sha256_hash=sha256_hash,
                    mime_type=mime_type,
                    metadata_json=metadata_json,
                )
            )
        db.commit()
    except Exception as exc:
        logger.debug("Skipped MediaAsset upsert in media activity: %s", exc)
        db.rollback()
    finally:
        db.close()


@activity.defn
async def validate_media_checksum_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    _safe_heartbeat("Starting checksum validation")
    _update_media_job_progress(
        payload,
        current_step="VALIDATE_CHECKSUM",
        progress_percent=10.0,
        detail="Validating source media SHA-256 checksum",
    )
    storage_path = payload["storage_path"]
    expected_sha256 = payload["expected_sha256"].lower()

    storage = get_storage_driver()
    local_path = storage.get_file_path(storage_path)

    computed = await asyncio.to_thread(_compute_file_sha256, local_path)
    _safe_heartbeat("Checksum computed")
    if expected_sha256 != "authoritative_server" and computed != expected_sha256:
        raise ValueError(f"Checksum mismatch: expected {expected_sha256}, got {computed}")

    size_bytes = await asyncio.to_thread(lambda: local_path.stat().st_size)
    return {
        "status": "VALID",
        "sha256": computed,
        "size_bytes": size_bytes,
    }


@activity.defn
async def extract_ffprobe_metadata_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    _safe_heartbeat("Extracting FFprobe metadata")
    _update_media_job_progress(
        payload,
        current_step="EXTRACT_METADATA",
        progress_percent=25.0,
        detail="Running FFprobe metadata inspection",
    )
    storage_path = payload["storage_path"]
    storage = get_storage_driver()
    local_path = storage.get_file_path(storage_path)

    extractor = FFprobeExtractor()
    metadata = await asyncio.to_thread(extractor.extract, local_path)
    dumped = metadata.model_dump()

    media_id = payload.get("media_id")
    if media_id:
        try:
            db = SessionLocal()
            try:
                source = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
                if source:
                    source.duration_seconds = dumped.get("duration_seconds")
                    vs = dumped.get("video_stream") or {}
                    au = dumped.get("audio_stream") or {}
                    source.width = vs.get("width")
                    source.height = vs.get("height")
                    source.fps = vs.get("fps")
                    source.aspect_ratio = vs.get("aspect_ratio")
                    source.audio_channels = au.get("channels")
                    db.commit()
            finally:
                db.close()
        except Exception as exc:
            logger.debug("Skipped SourceMedia metadata enrichment: %s", exc)

    return dumped


@activity.defn
async def extract_audio_stream_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    storage_path = payload["storage_path"]
    project_id = payload["project_id"]
    media_id = payload["media_id"]

    _update_media_job_progress(
        payload,
        current_step="EXTRACT_AUDIO",
        progress_percent=45.0,
        detail="Extracting AAC audio stream",
    )

    storage = get_storage_driver()
    input_video = storage.get_file_path(storage_path)

    output_dir = Path(settings.LOCAL_STORAGE_DIR) / "projects" / project_id / "audio"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_audio_path = output_dir / f"{media_id}_audio.aac"
    rel_key = f"projects/{project_id}/audio/{media_id}_audio.aac"

    # Idempotent re-use of already existing output
    if output_audio_path.is_file() and output_audio_path.stat().st_size > 0:
        digest = await asyncio.to_thread(_compute_file_sha256, output_audio_path)
        size_bytes = output_audio_path.stat().st_size
        _safe_heartbeat("Reusing existing audio asset")
        _upsert_media_asset(
            payload,
            asset_type="AUDIO_TRACK",
            storage_path=rel_key,
            file_size_bytes=size_bytes,
            sha256_hash=digest,
            mime_type="audio/aac",
        )
        return {
            "asset_type": "AUDIO_TRACK",
            "storage_path": rel_key,
            "file_size_bytes": size_bytes,
            "sha256_hash": digest,
            "mime_type": "audio/aac",
            "is_cached": True,
        }

    _safe_heartbeat("Extracting clean AAC audio stream")
    cmd = [
        _resolve_ffmpeg_binary(), "-y",
        "-i", str(input_video),
        "-vn",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_audio_path),
    ]

    res = await asyncio.to_thread(subprocess.run, cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        if output_audio_path.exists():
            output_audio_path.unlink()
        raise RuntimeError(f"FFmpeg audio extraction failed: {res.stderr[:200]}")

    digest = await asyncio.to_thread(_compute_file_sha256, output_audio_path)
    size_bytes = output_audio_path.stat().st_size
    _upsert_media_asset(
        payload,
        asset_type="AUDIO_TRACK",
        storage_path=rel_key,
        file_size_bytes=size_bytes,
        sha256_hash=digest,
        mime_type="audio/aac",
    )
    _safe_heartbeat("Audio extraction complete")
    return {
        "asset_type": "AUDIO_TRACK",
        "storage_path": rel_key,
        "file_size_bytes": size_bytes,
        "sha256_hash": digest,
        "mime_type": "audio/aac",
        "is_cached": False,
    }


@activity.defn
async def generate_proxy_video_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    storage_path = payload["storage_path"]
    project_id = payload["project_id"]
    media_id = payload["media_id"]

    _update_media_job_progress(
        payload,
        current_step="GENERATE_PROXY",
        progress_percent=70.0,
        detail="Generating 720p web scrub proxy",
    )

    storage = get_storage_driver()
    input_video = storage.get_file_path(storage_path)

    output_dir = Path(settings.LOCAL_STORAGE_DIR) / "projects" / project_id / "proxies"
    output_dir.mkdir(parents=True, exist_ok=True)
    proxy_path = output_dir / f"{media_id}_proxy_720p.mp4"
    rel_key = f"projects/{project_id}/proxies/{media_id}_proxy_720p.mp4"

    # Idempotent re-use of already existing proxy
    if proxy_path.is_file() and proxy_path.stat().st_size > 0:
        digest = await asyncio.to_thread(_compute_file_sha256, proxy_path)
        size_bytes = proxy_path.stat().st_size
        _safe_heartbeat("Reusing existing proxy asset")
        _upsert_media_asset(
            payload,
            asset_type="PROXY_720P",
            storage_path=rel_key,
            file_size_bytes=size_bytes,
            sha256_hash=digest,
            mime_type="video/mp4",
        )
        return {
            "asset_type": "PROXY_720P",
            "storage_path": rel_key,
            "file_size_bytes": size_bytes,
            "sha256_hash": digest,
            "mime_type": "video/mp4",
            "is_cached": True,
        }

    _safe_heartbeat("Encoding 720p 30fps web scrub proxy")
    cmd = [
        _resolve_ffmpeg_binary(), "-y",
        "-i", str(input_video),
        "-vf", "scale=-2:720",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "24",
        "-c:a", "aac",
        "-b:a", "128k",
        str(proxy_path),
    ]

    res = await asyncio.to_thread(subprocess.run, cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        if proxy_path.exists():
            proxy_path.unlink()
        raise RuntimeError(f"FFmpeg proxy generation failed: {res.stderr[:200]}")

    digest = await asyncio.to_thread(_compute_file_sha256, proxy_path)
    size_bytes = proxy_path.stat().st_size
    _upsert_media_asset(
        payload,
        asset_type="PROXY_720P",
        storage_path=rel_key,
        file_size_bytes=size_bytes,
        sha256_hash=digest,
        mime_type="video/mp4",
    )
    _safe_heartbeat("Proxy encoding complete")
    return {
        "asset_type": "PROXY_720P",
        "storage_path": rel_key,
        "file_size_bytes": size_bytes,
        "sha256_hash": digest,
        "mime_type": "video/mp4",
        "is_cached": False,
    }


@activity.defn
async def generate_waveform_data_activity(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Generates normalized audio amplitude peaks for timeline display."""
    _safe_heartbeat("Extracting audio waveform data")
    _update_media_job_progress(
        payload,
        current_step="GENERATE_WAVEFORM",
        progress_percent=90.0,
        detail="Computing audio waveform peaks",
    )
    storage_path = payload["storage_path"]
    project_id = payload.get("project_id")
    media_id = payload.get("media_id")
    storage = get_storage_driver()
    input_file = storage.get_file_path(storage_path)

    cmd = [
        _resolve_ffmpeg_binary(), "-i", str(input_file),
        "-ac", "1",
        "-ar", "8000",
        "-f", "s16le",
        "-",
    ]
    res = await asyncio.to_thread(subprocess.run, cmd, capture_output=True, check=False)

    points_count = 100
    peaks: List[float] = [0.0] * points_count

    if res.returncode == 0 and res.stdout:
        raw_bytes = res.stdout
        total_samples = len(raw_bytes) // 2
        if total_samples > 0:
            samples_per_point = max(1, total_samples // points_count)
            for i in range(points_count):
                start = i * samples_per_point * 2
                end = min(len(raw_bytes), (i + 1) * samples_per_point * 2)
                chunk = raw_bytes[start:end]
                if chunk:
                    fmt = f"<{len(chunk) // 2}h"
                    vals = struct.unpack(fmt, chunk)
                    max_val = max(abs(v) for v in vals) if vals else 0
                    peaks[i] = round(max_val / 32768.0, 3)

    if project_id and media_id:
        waveform_dir = Path(settings.LOCAL_STORAGE_DIR) / "projects" / project_id / "waveforms"
        waveform_dir.mkdir(parents=True, exist_ok=True)
        waveform_path = waveform_dir / f"{media_id}_waveform.json"
        waveform_payload = json.dumps({"peaks": peaks, "points_count": len(peaks)})
        await asyncio.to_thread(waveform_path.write_text, waveform_payload, "utf-8")
        waveform_digest = await asyncio.to_thread(_compute_file_sha256, waveform_path)
        _upsert_media_asset(
            payload,
            asset_type="WAVEFORM_JSON",
            storage_path=f"projects/{project_id}/waveforms/{media_id}_waveform.json",
            file_size_bytes=waveform_path.stat().st_size,
            sha256_hash=waveform_digest,
            mime_type="application/json",
            metadata_json={"points_count": len(peaks)},
        )

    _update_media_job_progress(
        payload,
        current_step="COMPLETED",
        progress_percent=100.0,
        status="COMPLETED",
        detail="Media ingestion pipeline completed",
        mark_source_ready=True,
    )

    return {
        "asset_type": "WAVEFORM_JSON",
        "peaks": peaks,
        "points_count": len(peaks),
    }
