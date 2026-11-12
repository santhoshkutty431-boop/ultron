"""
CREATOR OS — Durable Clip Rendering Activities (Stage 3B Hardened)
Coordinates ASS subtitle prep, idempotent FFmpeg rendering, background Temporal + DB
heartbeats, Quality Assurance verification, immutable RenderVersion publishing, and
safe ApprovalRequest creation (AWAITING_REVIEW + MANUAL_EXPORT).
"""

import contextvars
import hashlib
import logging
from pathlib import Path
import threading
from typing import Any, Dict, Optional

from temporalio import activity

from backend.app.db.models import (
    ApprovalRequest,
    EditDecisionList,
    RenderJob,
    RenderVersion,
    Transcript,
    utc_now,
)
from backend.app.db.session import SessionLocal
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.rendering.ffmpeg_renderer import FFmpegRenderer
from backend.app.modules.rendering.subtitles import SubtitleGenerator

logger = logging.getLogger("creator_os.workers.render")


def _safe_heartbeat(message: str) -> None:
    try:
        activity.heartbeat(message)
    except Exception:
        pass


def _current_attempt(default: int = 1) -> int:
    try:
        return int(activity.info().attempt)
    except Exception:
        return default


def _file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _ensure_approval_request(db, edl: EditDecisionList, ver_record: RenderVersion, storage_driver) -> None:
    existing = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.render_version_id == ver_record.id)
        .first()
    )
    if existing:
        return

    from backend.app.modules.approval.service import ApprovalService

    approval_svc = ApprovalService(storage_driver=storage_driver)
    approval_svc.create_approval_request(
        db=db,
        project_id=edl.project_id,
        render_version_id=ver_record.id,
        title=edl.title,
        description=f"Generated highlight short from {edl.title}",
        hashtags=["#Shorts", "#Viral", "#CreatorOS"],
        language="ta-en",
        category="ENTERTAINMENT",
        destination_platforms=["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
        publishing_mode="MANUAL_EXPORT",
        actor_role="SYSTEM",
    )


def _update_render_job_heartbeat(
    db,
    job_id: Optional[str],
    *,
    status: Optional[str] = None,
    stage: Optional[str] = None,
    progress_percent: Optional[int] = None,
    heartbeat_detail: Optional[str] = None,
    attempt_count: Optional[int] = None,
) -> None:
    if not job_id:
        return
    job = db.query(RenderJob).filter(RenderJob.id == job_id).first()
    if not job:
        return
    if status is not None:
        job.status = status
    if stage is not None:
        job.stage = stage
    if progress_percent is not None:
        job.progress_percent = int(progress_percent)
    if heartbeat_detail is not None:
        job.heartbeat_detail = heartbeat_detail[:500]
    if attempt_count is not None:
        job.attempt_count = max(int(job.attempt_count or 0), int(attempt_count))
    job.heartbeat_at = utc_now()
    db.commit()


@activity.defn
def prepare_render_subtitles_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """Generates ASS subtitles with HarfBuzz styling for the clip."""
    import tempfile

    _safe_heartbeat("Generating ASS subtitles...")
    edl_id = payload["edl_id"]
    job_id = payload.get("job_id")
    attempt = _current_attempt()

    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        edl = db.query(EditDecisionList).filter(EditDecisionList.id == edl_id).first()
        if not edl:
            raise ValueError(f"EDL {edl_id} not found")

        _update_render_job_heartbeat(
            db,
            job_id,
            status="RENDERING",
            stage="PREPARE_SUBTITLES",
            progress_percent=15,
            heartbeat_detail=f"Attempt {attempt}: Preparing subtitles",
            attempt_count=attempt,
        )

        if not edl.subtitle_enabled:
            return {"subtitle_ass_path": None, "has_subtitles": False}

        transcript = (
            db.query(Transcript)
            .filter(Transcript.source_media_id == edl.source_media_id)
            .order_by(Transcript.created_at.desc())
            .first()
        )
        if not transcript or not transcript.segments:
            return {"subtitle_ass_path": None, "has_subtitles": False}

        clip_segments = [
            s
            for s in transcript.segments
            if s.end_time >= edl.start_time and s.start_time <= edl.end_time
        ]
        if not clip_segments:
            return {"subtitle_ass_path": None, "has_subtitles": False}

        w, h = (720, 1280)
        if "x" in edl.target_resolution:
            parts = edl.target_resolution.split("x")
            w, h = int(parts[0]), int(parts[1])

        temp_dir = Path(tempfile.gettempdir()) / "creator_os_renders" / edl_id
        temp_dir.mkdir(parents=True, exist_ok=True)
        ass_path = temp_dir / "subtitles.ass"

        SubtitleGenerator.generate_ass(
            segments=clip_segments,
            output_path=ass_path,
            video_width=w,
            video_height=h,
            font_name=edl.subtitle_font_name,
            font_size=edl.subtitle_font_size,
            primary_color=edl.subtitle_primary_color,
            outline_color=edl.subtitle_outline_color,
            margin_v=edl.subtitle_margin_v,
            word_highlight=edl.subtitle_word_highlight,
            clip_start_offset=edl.start_time,
        )
        _safe_heartbeat("ASS subtitles generated.")
        return {
            "subtitle_ass_path": str(ass_path),
            "has_subtitles": True,
            "segment_count": len(clip_segments),
        }
    finally:
        if should_close:
            db.close()


@activity.defn
def execute_ffmpeg_render_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """
    Renders the video with FFmpeg idempotently, streams heartbeats during encoding,
    evaluates QA, publishes an immutable RenderVersion, and creates a MANUAL_EXPORT ApprovalRequest.
    """
    _safe_heartbeat("Starting FFmpeg render...")
    edl_id = payload["edl_id"]
    job_id = payload["job_id"]
    version_num = payload["version_number"]
    subtitle_ass_path = payload.get("subtitle_ass_path")
    attempt = _current_attempt()

    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        edl = db.query(EditDecisionList).filter(EditDecisionList.id == edl_id).first()
        if not edl:
            raise ValueError(f"EDL {edl_id} not found")

        storage = get_storage_driver()

        # Idempotent retry recovery: skip FFmpeg if version already published intact
        existing_ver = (
            db.query(RenderVersion)
            .filter(
                RenderVersion.edl_id == edl.id,
                RenderVersion.version_number == version_num,
            )
            .first()
        )
        if existing_ver:
            try:
                existing_file = storage.get_file_path(existing_ver.storage_path)
            except Exception:
                existing_file = Path(existing_ver.storage_path)
            if existing_file.is_file() and _file_sha256(existing_file) == existing_ver.sha256_hash:
                _safe_heartbeat("Reusing idempotent RenderVersion output.")
                if edl.current_version < version_num:
                    edl.current_version = version_num
                    edl.updated_at = utc_now()
                job = db.query(RenderJob).filter(RenderJob.id == job_id).first()
                if job:
                    job.status = "COMPLETED"
                    job.stage = "COMPLETED"
                    job.progress_percent = 100
                    job.output_path = existing_ver.storage_path
                    job.output_sha256 = existing_ver.sha256_hash
                    job.output_file_size = existing_ver.file_size_bytes
                    job.qa_metadata_json = existing_ver.qa_report
                    job.attempt_count = max(int(job.attempt_count or 0), attempt)
                    job.heartbeat_at = utc_now()
                    job.heartbeat_detail = "Reused existing idempotent render output"
                    job.completed_at = job.completed_at or utc_now()
                db.commit()
                try:
                    _ensure_approval_request(db, edl, existing_ver, storage)
                except Exception as app_exc:
                    logger.warning(f"Could not ensure approval request on retry: {app_exc}")
                return {
                    "storage_path": existing_ver.storage_path,
                    "sha256_hash": existing_ver.sha256_hash,
                    "file_size_bytes": existing_ver.file_size_bytes,
                    "metadata": existing_ver.qa_report or {},
                    "deduplicated": True,
                }

        _update_render_job_heartbeat(
            db,
            job_id,
            status="RENDERING",
            stage="FFMPEG_RENDER",
            progress_percent=35,
            heartbeat_detail=f"Attempt {attempt}: Starting FFmpeg render",
            attempt_count=attempt,
        )

        source_media = edl.source_media
        source_path = storage.get_file_path(source_media.storage_path)

        bgm_path = None
        if edl.background_music_asset_id:
            from backend.app.db.models import MediaAsset

            bgm_asset = db.query(MediaAsset).filter(MediaAsset.id == edl.background_music_asset_id).first()
            if bgm_asset:
                bgm_path = storage.get_file_path(bgm_asset.storage_path)

        renderer = FFmpegRenderer()

        # Keep Temporal activity heartbeats alive while blocking FFmpeg runs
        stop_hb = threading.Event()
        ctx = contextvars.copy_context()

        def _hb_loop() -> None:
            pct = 40
            while not stop_hb.wait(2.5):
                pct = min(88, pct + 8)
                ctx.run(_safe_heartbeat, f"FFmpeg rendering clip (approx {pct}%)")
                if should_close:
                    hb_db = SessionLocal()
                    try:
                        _update_render_job_heartbeat(
                            hb_db,
                            job_id,
                            progress_percent=pct,
                            heartbeat_detail=f"Attempt {attempt}: FFmpeg encoding (~{pct}%)",
                        )
                    except Exception:
                        pass
                    finally:
                        hb_db.close()

        hb_thread = threading.Thread(target=_hb_loop, daemon=True)
        hb_thread.start()
        try:
            _safe_heartbeat("FFmpeg executing video encoding...")
            published = renderer.render_clip(
                source_video_path=source_path,
                start_time=edl.start_time,
                end_time=edl.end_time,
                project_id=edl.project_id,
                edl_id=edl.id,
                version_number=version_num,
                target_aspect_ratio=edl.target_aspect_ratio,
                resolution_preset="720p" if "720" in edl.target_resolution else "1080p",
                manual_crop_x=edl.crop_x,
                manual_crop_y=edl.crop_y,
                manual_crop_w=edl.crop_width,
                manual_crop_h=edl.crop_height,
                subtitle_ass_path=Path(subtitle_ass_path) if subtitle_ass_path else None,
                audio_volume=edl.audio_volume,
                audio_normalize=edl.audio_normalize,
                audio_ducking=edl.audio_ducking,
                audio_fade_in=edl.audio_fade_in,
                audio_fade_out=edl.audio_fade_out,
                bgm_path=bgm_path,
                bgm_volume=edl.background_music_volume,
                edl_snapshot={
                    "title": edl.title,
                    "start_time": edl.start_time,
                    "end_time": edl.end_time,
                    "aspect_ratio": edl.target_aspect_ratio,
                    "resolution": edl.target_resolution,
                },
            )
        finally:
            stop_hb.set()
            hb_thread.join(timeout=2.0)

        _safe_heartbeat("Render QA complete, publishing records...")

        ver_record = RenderVersion(
            edl_id=edl.id,
            version_number=version_num,
            storage_path=published["storage_path"],
            sha256_hash=published["sha256_hash"],
            file_size_bytes=published["file_size_bytes"],
            duration_seconds=published["metadata"]["duration_seconds"],
            width=published["metadata"]["width"],
            height=published["metadata"]["height"],
            aspect_ratio=edl.target_aspect_ratio,
            frame_rate=published["metadata"]["frame_rate"],
            video_codec=published["metadata"]["video_codec"],
            audio_codec=published["metadata"]["audio_codec"],
            qa_report=published["metadata"],
        )
        db.add(ver_record)

        edl.current_version = version_num
        edl.updated_at = utc_now()

        job = db.query(RenderJob).filter(RenderJob.id == job_id).first()
        if job:
            job.status = "COMPLETED"
            job.stage = "COMPLETED"
            job.progress_percent = 100
            job.output_path = published["storage_path"]
            job.output_sha256 = published["sha256_hash"]
            job.output_file_size = published["file_size_bytes"]
            job.qa_metadata_json = published["metadata"]
            job.attempt_count = max(int(job.attempt_count or 0), attempt)
            job.heartbeat_at = utc_now()
            job.heartbeat_detail = "Render & QA completed"
            job.error_code = None
            job.error_message = None
            job.completed_at = utc_now()

        db.commit()
        db.refresh(ver_record)

        try:
            _ensure_approval_request(db, edl, ver_record, renderer.version_manager.storage)
        except Exception as e:
            logger.warning(f"Could not auto-create approval request: {e}")

        return published

    except Exception as e:
        logger.error(f"Render failed: {str(e)}")
        job = db.query(RenderJob).filter(RenderJob.id == job_id).first()
        if job:
            job.status = "FAILED"
            job.error_code = e.__class__.__name__
            job.error_message = str(e)
            job.heartbeat_at = utc_now()
            job.heartbeat_detail = f"Failed: {str(e)[:250]}"
            job.completed_at = utc_now()
            db.commit()
        raise
    finally:
        if should_close:
            db.close()
