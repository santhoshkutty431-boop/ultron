import logging
import tempfile
from pathlib import Path
from typing import Any, Dict
from temporalio import activity
from backend.app.db.models import EditDecisionList, RenderJob, RenderVersion, Transcript, utc_now
from backend.app.db.session import SessionLocal
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.rendering.ffmpeg_renderer import FFmpegRenderer
from backend.app.modules.rendering.subtitles import SubtitleGenerator

logger = logging.getLogger("creator_os.workers.render")


def _safe_heartbeat(message: str):
    try:
        activity.heartbeat(message)
    except Exception:
        pass


@activity.defn
def prepare_render_subtitles_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """Generates ASS subtitles with HarfBuzz styling for the clip."""
    _safe_heartbeat("Generating ASS subtitles...")
    edl_id = payload["edl_id"]

    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True
    try:
        edl = db.query(EditDecisionList).filter(EditDecisionList.id == edl_id).first()
        if not edl:
            raise ValueError(f"EDL {edl_id} not found")

        if not edl.subtitle_enabled:
            return {"subtitle_ass_path": None, "has_subtitles": False}

        # Look for source media transcript
        transcript = (
            db.query(Transcript)
            .filter(Transcript.source_media_id == edl.source_media_id)
            .order_by(Transcript.created_at.desc())
            .first()
        )

        if not transcript or not transcript.segments:
            return {"subtitle_ass_path": None, "has_subtitles": False}

        # Filter segments within clip [start_time, end_time]
        clip_segments = [
            s for s in transcript.segments
            if s.end_time >= edl.start_time and s.start_time <= edl.end_time
        ]

        if not clip_segments:
            return {"subtitle_ass_path": None, "has_subtitles": False}

        # Parse resolution for ASS header
        w, h = (720, 1280)
        if "x" in edl.target_resolution:
            parts = edl.target_resolution.split("x")
            w, h = int(parts[0]), int(parts[1])

        temp_dir = Path(tempfile.gettempdir()) / "creator_os_renders" / edl_id
        temp_dir.mkdir(parents=True, exist_ok=True)
        ass_path = temp_dir / "subtitles.ass"

        SubtitleGenerator.generate_ass(
            segments=clip_segments,
            output_ass_path=ass_path,
            clip_start_offset=edl.start_time,
            play_res_x=w,
            play_res_y=h,
            font_name=edl.subtitle_font_name,
            font_size=edl.subtitle_font_size,
            primary_color=edl.subtitle_primary_color,
            outline_color=edl.subtitle_outline_color,
            margin_v=edl.subtitle_margin_v,
            word_highlight=edl.subtitle_word_highlight
        )

        return {"subtitle_ass_path": str(ass_path), "has_subtitles": True}
    finally:
        if should_close:
            db.close()


@activity.defn
def execute_ffmpeg_render_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """Renders the video with FFmpeg, evaluates QA, and publishes immutable version."""
    _safe_heartbeat("Starting FFmpeg render...")
    edl_id = payload["edl_id"]
    job_id = payload["job_id"]
    version_num = payload["version_number"]
    subtitle_ass_path = payload.get("subtitle_ass_path")

    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True
    try:
        edl = db.query(EditDecisionList).filter(EditDecisionList.id == edl_id).first()
        if not edl:
            raise ValueError(f"EDL {edl_id} not found")

        storage = get_storage_driver()
        source_media = edl.source_media
        source_path = storage.get_file_path(source_media.storage_path)

        # Background music check
        bgm_path = None
        if edl.background_music_asset_id:
            from backend.app.db.models import MediaAsset
            bgm_asset = db.query(MediaAsset).filter(MediaAsset.id == edl.background_music_asset_id).first()
            if bgm_asset:
                bgm_path = storage.get_file_path(bgm_asset.storage_path)

        renderer = FFmpegRenderer()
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
            }
        )

        _safe_heartbeat("Render QA complete, publishing records...")

        # Record RenderVersion in DB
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
            qa_report=published["metadata"]
        )
        db.add(ver_record)

        # Update EDL version
        edl.current_version = version_num
        edl.updated_at = utc_now()

        # Update Job
        job = db.query(RenderJob).filter(RenderJob.id == job_id).first()
        if job:
            job.status = "COMPLETED"
            job.stage = "COMPLETED"
            job.progress_percent = 100
            job.output_path = published["storage_path"]
            job.output_sha256 = published["sha256_hash"]
            job.output_file_size = published["file_size_bytes"]
            job.qa_metadata_json = published["metadata"]
            job.completed_at = utc_now()

        db.commit()

        # Auto-create ApprovalRequest for Stage 6 review queue
        try:
            from backend.app.modules.approval.service import ApprovalService
            approval_svc = ApprovalService(storage_driver=renderer.version_manager.storage)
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
                actor_role="SYSTEM"
            )
        except Exception as e:
            logger.warning(f"Could not auto-create approval request: {e}")

        return published

    except Exception as e:
        logger.error(f"Render failed: {str(e)}")
        job = db.query(RenderJob).filter(RenderJob.id == job_id).first()
        if job:
            job.status = "FAILED"
            job.error_message = str(e)
            job.completed_at = utc_now()
            db.commit()
        raise
    finally:
        if should_close:
            db.close()
