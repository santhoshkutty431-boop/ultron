"""
CREATOR OS — Durable Temporal Production Activities (Stage 3B)
Executes transcription, highlight generation, animation preparation, and manual export
packaging safely inside Temporal workers with idempotency, DB heartbeats, and retries.
"""

from typing import Any, Dict, Optional
from temporalio import activity

from backend.app.db.models import (
    ApprovalRequest,
    EditDecisionList,
    ProductionJob,
    PublishingPackage,
    RenderVersion,
    utc_now,
)
from backend.app.db.session import SessionLocal
from backend.app.modules.approval.service import ApprovalService
from backend.app.modules.highlights.service import HighlightService
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.production_manager.autonomous_manager import AutonomousProductionManager
from backend.app.modules.transcription.pipeline_service import TranscriptionPipelineService


def _safe_heartbeat(detail: str) -> None:
    try:
        activity.heartbeat(detail)
    except Exception:
        pass


def _current_attempt(default: int = 1) -> int:
    try:
        return int(activity.info().attempt)
    except Exception:
        return default


def _update_production_job(
    db,
    job_id: Optional[str],
    *,
    status: Optional[str] = None,
    current_step: Optional[str] = None,
    progress_percent: Optional[int] = None,
    heartbeat_detail: Optional[str] = None,
    attempt_count: Optional[int] = None,
    error_code: Optional[str] = None,
    error_message: Optional[str] = None,
    state_updates: Optional[Dict[str, Any]] = None,
) -> None:
    if not job_id:
        return
    job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
    if not job:
        return
    if status is not None:
        job.status = status
    if current_step is not None:
        job.current_step = current_step
    if progress_percent is not None:
        job.progress_percent = int(progress_percent)
    if heartbeat_detail is not None:
        job.heartbeat_detail = heartbeat_detail[:500]
    if attempt_count is not None:
        job.attempt_count = max(int(job.attempt_count or 0), int(attempt_count))
    if error_code is not None:
        job.error_code = error_code
    if error_message is not None:
        job.error_message = error_message
    if state_updates:
        merged = dict(job.state_data_json or {})
        merged.update(state_updates)
        job.state_data_json = merged
    job.heartbeat_at = utc_now()
    job.updated_at = utc_now()
    db.commit()


@activity.defn
def execute_media_transcription_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """Runs idempotent speech-to-text transcription with live Temporal & DB heartbeats."""
    media_id = payload["media_id"]
    job_id = payload.get("production_job_id")
    language = payload.get("language")
    prompt = payload.get("prompt")
    model_size = payload.get("model_size")
    attempt = _current_attempt()

    _safe_heartbeat(f"Starting transcription attempt {attempt} for media {media_id}")
    should_close = db is None
    if db is None:
        db = SessionLocal()

    last_pct = {"val": 5}

    def on_progress(pct: int, detail: str) -> None:
        _safe_heartbeat(detail)
        if pct - last_pct["val"] >= 5 or pct >= 95:
            last_pct["val"] = pct
            _update_production_job(
                db,
                job_id,
                status="RUNNING",
                current_step="TRANSCRIBING",
                progress_percent=pct,
                heartbeat_detail=detail,
            )

    try:
        _update_production_job(
            db,
            job_id,
            status="RUNNING",
            current_step="TRANSCRIBING",
            progress_percent=10,
            heartbeat_detail=f"Attempt {attempt}: Initializing transcription provider",
            attempt_count=attempt,
            error_code=None,
            error_message=None,
        )

        svc = TranscriptionPipelineService(db)
        transcript = svc.execute_transcription_sync(
            media_id=media_id,
            language=language,
            prompt=prompt,
            model_size=model_size,
            progress_callback=on_progress,
        )

        _update_production_job(
            db,
            job_id,
            status="COMPLETED",
            current_step="COMPLETED",
            progress_percent=100,
            heartbeat_detail=f"Transcript '{transcript.id}' persisted ({transcript.provider_name})",
            state_updates={
                "transcript_id": transcript.id,
                "provider_name": transcript.provider_name,
                "model_id": transcript.model_id,
                "language": transcript.language,
                "detected_language": transcript.detected_language,
            },
        )
        return {
            "status": "COMPLETED",
            "transcript_id": transcript.id,
            "media_id": media_id,
            "provider_name": transcript.provider_name,
            "model_id": transcript.model_id,
            "language": transcript.language,
            "segments_count": len(transcript.segments),
        }
    except Exception as exc:
        _update_production_job(
            db,
            job_id,
            status="FAILED",
            current_step="FAILED",
            heartbeat_detail=f"Attempt {attempt} failed: {str(exc)[:300]}",
            error_code=exc.__class__.__name__,
            error_message=str(exc),
        )
        raise
    finally:
        if should_close:
            db.close()


@activity.defn
def execute_highlight_generation_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """Runs idempotent highlight candidate scoring from transcript + visual scene boundaries."""
    media_id = payload["media_id"]
    job_id = payload.get("production_job_id")
    min_duration = float(payload.get("min_duration", 15.0))
    max_duration = float(payload.get("max_duration", 60.0))
    top_n = int(payload.get("top_n", 5))
    attempt = _current_attempt()

    _safe_heartbeat(f"Generating highlights attempt {attempt} for media {media_id}")
    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        _update_production_job(
            db,
            job_id,
            status="RUNNING",
            current_step="ANALYZING_HIGHLIGHTS",
            progress_percent=25,
            heartbeat_detail=f"Attempt {attempt}: Scoring transcript & scene cuts",
            attempt_count=attempt,
            error_code=None,
            error_message=None,
        )

        candidates = HighlightService(db).execute_highlight_generation_sync(
            media_id=media_id,
            min_duration=min_duration,
            max_duration=max_duration,
            top_n=top_n,
        )
        _safe_heartbeat(f"Generated {len(candidates)} highlight candidates")

        _update_production_job(
            db,
            job_id,
            status="COMPLETED",
            current_step="COMPLETED",
            progress_percent=100,
            heartbeat_detail=f"Generated {len(candidates)} highlight candidates",
            state_updates={
                "candidate_ids": [c.id for c in candidates],
                "count": len(candidates),
            },
        )
        return {
            "status": "COMPLETED",
            "media_id": media_id,
            "count": len(candidates),
            "candidate_ids": [c.id for c in candidates],
        }
    except Exception as exc:
        _update_production_job(
            db,
            job_id,
            status="FAILED",
            current_step="FAILED",
            heartbeat_detail=f"Attempt {attempt} failed: {str(exc)[:300]}",
            error_code=exc.__class__.__name__,
            error_message=str(exc),
        )
        raise
    finally:
        if should_close:
            db.close()


@activity.defn
def execute_animation_prep_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """Runs idempotent autonomous animation preparation inside a Temporal worker."""
    project_id = payload["project_id"]
    job_id = payload.get("production_job_id")
    creative_direction = payload["creative_direction"]
    language = payload.get("language", "ta-en")
    budget_limit_usd = float(payload.get("budget_limit_usd", 2.0))
    attempt = _current_attempt()

    _safe_heartbeat(f"Preparing animation project {project_id} (attempt {attempt})")
    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        if job_id:
            existing_job = db.query(ProductionJob).filter(ProductionJob.id == job_id).first()
            if existing_job and existing_job.status == "COMPLETED":
                saved = existing_job.state_data_json or {}
                if saved.get("pipeline_result"):
                    _safe_heartbeat("Reusing completed animation prep output")
                    return saved["pipeline_result"]

        _update_production_job(
            db,
            job_id,
            status="RUNNING",
            current_step="PREPARING_ANIMATION",
            progress_percent=25,
            heartbeat_detail=f"Attempt {attempt}: Running autonomous animation pipeline",
            attempt_count=attempt,
            error_code=None,
            error_message=None,
        )

        mgr = AutonomousProductionManager(db)
        result = mgr.execute_original_animation_pipeline(
            project_id=project_id,
            creative_direction=creative_direction,
            language=language,
            budget_limit_usd=budget_limit_usd,
        )
        res_dict = result.model_dump() if hasattr(result, "model_dump") else dict(result)
        _safe_heartbeat("Animation preparation complete")

        _update_production_job(
            db,
            job_id,
            status="COMPLETED",
            current_step="COMPLETED",
            progress_percent=100,
            heartbeat_detail="Animation preparation pipeline completed",
            state_updates={"pipeline_result": res_dict},
        )
        return res_dict
    except Exception as exc:
        _update_production_job(
            db,
            job_id,
            status="FAILED",
            current_step="FAILED",
            heartbeat_detail=f"Attempt {attempt} failed: {str(exc)[:300]}",
            error_code=exc.__class__.__name__,
            error_message=str(exc),
        )
        raise
    finally:
        if should_close:
            db.close()


@activity.defn
def execute_export_package_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """
    Idempotently creates/reuses an ApprovalRequest (AWAITING_REVIEW, MANUAL_EXPORT)
    and prepares a manual export ZIP without bypassing Section 20 OWNER approval.
    """
    render_version_id = payload["render_version_id"]
    prepare_zip = bool(payload.get("prepare_zip", True))
    _safe_heartbeat(f"Preparing manual export package for RenderVersion {render_version_id}")

    should_close = db is None
    if db is None:
        db = SessionLocal()

    try:
        version = db.query(RenderVersion).filter(RenderVersion.id == render_version_id).first()
        if not version:
            raise ValueError(f"RenderVersion '{render_version_id}' not found.")

        edl = db.query(EditDecisionList).filter(EditDecisionList.id == version.edl_id).first()
        project_id = edl.project_id if edl else payload["project_id"]

        approval = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.render_version_id == version.id)
            .order_by(ApprovalRequest.created_at.desc())
            .first()
        )

        storage = get_storage_driver()
        svc = ApprovalService(storage_driver=storage)
        if not approval:
            approval = svc.create_approval_request(
                db=db,
                project_id=project_id,
                render_version_id=version.id,
                title=payload.get("title") or (edl.title if edl else "Creator OS Short"),
                description=payload.get("description") or "Manual review & export package",
                hashtags=payload.get("hashtags") or ["#Shorts", "#CreatorOS"],
                language=payload.get("language") or "ta-en",
                category=payload.get("category") or "ENTERTAINMENT",
                destination_platforms=payload.get("destination_platforms")
                or ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
                publishing_mode="MANUAL_EXPORT",
                actor_id=payload.get("actor_id"),
                actor_role="SYSTEM",
            )

        package: Optional[PublishingPackage] = None
        if prepare_zip:
            existing_pkg = (
                db.query(PublishingPackage)
                .filter(PublishingPackage.approval_id == approval.id)
                .order_by(PublishingPackage.created_at.desc())
                .first()
            )
            if existing_pkg and storage.get_file_path(existing_pkg.package_zip_path).exists():
                package = existing_pkg
            else:
                package = svc.export_manual_package(
                    db=db,
                    approval_id=approval.id,
                    actor_id=payload.get("actor_id"),
                    actor_role="SYSTEM",
                    preserve_review_state=True,
                )

        db.refresh(approval)
        return {
            "status": "COMPLETED",
            "approval_id": approval.id,
            "approval_status": approval.status,
            "publishing_mode": approval.publishing_mode,
            "media_sha256": approval.media_sha256,
            "render_version_id": version.id,
            "package_id": package.id if package else None,
            "package_zip_path": package.package_zip_path if package else None,
            "package_sha256": package.package_sha256 if package else None,
            "package_file_size": package.package_file_size if package else None,
        }
    finally:
        if should_close:
            db.close()
