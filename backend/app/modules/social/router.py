"""
CREATOR OS — Unified Publishing Router
Orchestrates publication across YouTube Shorts and Instagram Reels.
Enforces:
  1. Cryptographic Approval Gateway signature verification (No AI self-publishing)
  2. Platform media specification validation (No silent modification)
  3. Remote status reconciliation before retries (Anti-duplicate guarantee)
  4. Mode routing: AUTO_API, MANUAL_EXPORT, HYBRID
"""

import datetime
import hashlib
import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.models import (
    ApprovalAuditLog,
    ApprovalRequest,
    Project,
    PublishingJob,
    PublishingPackage,
    RenderVersion,
    SocialAccount,
    User,
    utc_now,
)
from backend.app.modules.approval.security import (
    ApprovalSecurityError,
    MediaIntegrityError,
    verify_approval_signature,
)
from backend.app.modules.approval.service import ApprovalService
from backend.app.modules.media.storage import BaseStorageDriver, get_storage_driver
from backend.app.modules.social.account_manager import SocialAccountManager
from backend.app.modules.social.instagram_adapter import InstagramReelsAdapter
from backend.app.modules.social.media_validator import (
    MediaValidationError,
    PlatformMediaValidator,
)
from backend.app.modules.social.youtube_adapter import YouTubeShortsAdapter

logger = get_logger("creator_os.social.router")


class PublishingRouter:
    """
    Central dispatcher for all CREATOR OS publishing operations.
    """

    def __init__(
        self,
        storage_driver: Optional[BaseStorageDriver] = None,
        account_manager: Optional[SocialAccountManager] = None,
        youtube_adapter: Optional[YouTubeShortsAdapter] = None,
        instagram_adapter: Optional[InstagramReelsAdapter] = None,
        approval_service: Optional[ApprovalService] = None,
    ):
        self.storage = storage_driver or get_storage_driver()
        self.youtube = youtube_adapter or YouTubeShortsAdapter()
        self.instagram = instagram_adapter or InstagramReelsAdapter()
        self.accounts = account_manager or SocialAccountManager(
            youtube_adapter=self.youtube,
            instagram_adapter=self.instagram,
        )
        self.approval_service = approval_service or ApprovalService(storage_driver=self.storage)

    def dispatch_publishing(
        self,
        db: Session,
        approval_id: str,
        actor_id: str,
        actor_role: str,
        base_api_url: str = "http://localhost:8000",
    ) -> List[Dict[str, Any]]:
        """
        Validates approval credentials, checks media constraints, and routes publishing.
        Returns a list of publishing job or package summaries.
        """
        # Section 20 Enforcement: AI Agents strictly blocked from publishing
        if actor_role in ("AI_AGENT", "SYSTEM", "CRITIC"):
            raise ApprovalSecurityError(
                f"Security Policy Violation: Autonomous role '{actor_role}' is strictly prohibited from triggering publication."
            )

        approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not approval:
            raise ValueError(f"Approval request '{approval_id}' not found.")

        if approval.is_invalidated:
            raise ApprovalSecurityError(
                f"Cannot publish: Approval request is invalidated ({approval.invalidation_reason}). Re-approval required."
            )

        if approval.status not in ("APPROVED", "SCHEDULED", "EXPORT_READY"):
            raise ApprovalSecurityError(
                f"Cannot publish: Current status is '{approval.status}'. Must be APPROVED or SCHEDULED."
            )

        # 1. Cryptographic Gateway Verification
        version = db.query(RenderVersion).filter(RenderVersion.id == approval.render_version_id).first()
        if not version:
            raise ValueError(f"RenderVersion '{approval.render_version_id}' not found.")

        # Media bitstream integrity check
        if version.sha256_hash != approval.media_sha256:
            raise MediaIntegrityError(
                f"Media SHA-256 mismatch! Version hash: {version.sha256_hash}, Approval hash: {approval.media_sha256}."
            )

        # HMAC signature verification
        is_sig_valid = verify_approval_signature(
            token=approval.approval_token or "",
            approval_id=approval.id,
            render_version_id=version.id,
            media_sha256=approval.media_sha256,
            metadata_version=approval.metadata_version,
            platforms=approval.destination_platforms,
            owner_id=approval.approved_by_user_id or actor_id,
            timestamp_iso=approval.approved_at,
            social_account_id=approval.social_account_id,
            visibility=approval.visibility,
            scheduled_at=approval.scheduled_at,
            nonce=approval.approval_nonce,
            expires_at=approval.approval_expires_at,
        )
        if not is_sig_valid:
            raise ApprovalSecurityError(
                "Cryptographic signature check failed or approval token has expired. Manual re-approval required."
            )

        # Check physical video file exists
        abs_video_path = self.storage.get_file_path(version.storage_path)
        if not abs_video_path.exists():
            raise FileNotFoundError(f"Physical video file not found at: {abs_video_path}")

        # 2. Platform Media Validation for all destinations
        destinations = approval.destination_platforms or ["YOUTUBE_SHORTS"]
        for dest in destinations:
            val_result = PlatformMediaValidator.validate_for_platform(
                platform=dest,
                duration_seconds=version.duration_seconds,
                width=version.width,
                height=version.height,
                aspect_ratio=version.aspect_ratio,
                file_size_bytes=version.file_size_bytes,
                frame_rate=version.frame_rate,
                video_codec=version.video_codec,
                audio_codec=version.audio_codec,
            )
            if not val_result.is_valid:
                raise MediaValidationError(
                    platform=dest,
                    errors=val_result.errors,
                    recommendation=val_result.recommendation,
                )

        results: List[Dict[str, Any]] = []
        mode = approval.publishing_mode or "MANUAL_EXPORT"

        # 3. Route according to mode
        # Mode A: MANUAL_EXPORT or HYBRID -> Generate authentic ZIP package
        if mode in ("MANUAL_EXPORT", "HYBRID"):
            pkg = self.approval_service.export_manual_package(
                db=db,
                approval_id=approval.id,
                actor_id=actor_id,
                actor_role=actor_role,
            )
            results.append({
                "mode": "MANUAL_EXPORT",
                "package_id": pkg.id,
                "package_size": pkg.package_file_size,
                "package_sha256": pkg.package_sha256,
                "download_url": f"/api/v1/approval/{approval.id}/download-package",
            })

        # Mode B: AUTO_API or HYBRID -> Dispatch API Publishing Jobs
        if mode in ("AUTO_API", "HYBRID"):
            for platform in destinations:
                job_res = self._dispatch_platform_api_job(
                    db=db,
                    approval=approval,
                    version=version,
                    video_path=abs_video_path,
                    platform=platform,
                    actor_id=actor_id,
                    base_api_url=base_api_url,
                )
                results.append(job_res)

        return results

    def _dispatch_platform_api_job(
        self,
        db: Session,
        approval: ApprovalRequest,
        version: RenderVersion,
        video_path: Any,
        platform: str,
        actor_id: str,
        base_api_url: str,
    ) -> Dict[str, Any]:
        """
        Executes platform-specific API publishing with remote duplicate reconciliation.
        """
        # Find social account for platform
        plat_key = "YOUTUBE" if "YOUTUBE" in platform else "INSTAGRAM"
        social_acc = (
            db.query(SocialAccount)
            .filter(SocialAccount.user_id == actor_id, SocialAccount.platform == plat_key, SocialAccount.status == "CONNECTED")
            .first()
        )

        idempotency_key = f"{approval.id}:{platform}:{version.id}"
        existing_job = db.query(PublishingJob).filter(PublishingJob.idempotency_key == idempotency_key).first()

        job = existing_job
        if not job:
            job = PublishingJob(
                project_id=approval.project_id,
                approval_id=approval.id,
                render_version_id=version.id,
                social_account_id=social_acc.id if social_acc else None,
                platform=platform,
                publishing_mode=approval.publishing_mode,
                idempotency_key=idempotency_key,
                status="UPLOAD_PENDING",
                total_bytes=version.file_size_bytes,
                visibility=approval.visibility or "PUBLIC",
                scheduled_at=approval.scheduled_at,
                scheduled_timezone=approval.scheduled_timezone,
            )
            db.add(job)
            db.commit()
            db.refresh(job)

        # Execute Publishing
        job.status = "UPLOADING"
        job.started_at = utc_now()
        db.commit()

        try:
            # 1. YouTube Shorts Dispatch
            if "YOUTUBE" in platform:
                token = self.accounts.get_valid_access_token(db, social_acc) if social_acc else "mock_token"

                # Anti-duplicate reconciliation check before upload
                reconciled = self.youtube.reconcile_remote_video(
                    access_token=token,
                    title=approval.title,
                    media_sha256=version.sha256_hash,
                )
                if reconciled:
                    job.remote_media_id = reconciled["video_id"]
                    job.published_url = reconciled["published_url"]
                    job.status = "PUBLISHED"
                    job.progress_percent = 100
                    job.completed_at = utc_now()
                    job.execution_log = {"reconciled": True, "details": "Found existing matching video."}
                    db.commit()
                    return {
                        "job_id": job.id,
                        "platform": platform,
                        "status": "PUBLISHED",
                        "published_url": job.published_url,
                        "reconciled": True,
                    }

                # Resumable upload
                def progress_cb(pct, uploaded, total):
                    job.progress_percent = pct
                    job.upload_progress_bytes = uploaded
                    db.commit()

                res = self.youtube.upload_short(
                    access_token=token,
                    video_path=video_path,
                    title=approval.title,
                    description=approval.description or "",
                    hashtags=approval.hashtags or [],
                    visibility=approval.visibility or "PUBLIC",
                    synthetic_content=True,
                    media_sha256=version.sha256_hash,
                    progress_callback=progress_cb,
                )
                job.remote_media_id = res["video_id"]
                job.published_url = res["published_url"]
                job.status = "PUBLISHED"
                job.progress_percent = 100
                job.completed_at = utc_now()
                db.commit()

                return {
                    "job_id": job.id,
                    "platform": platform,
                    "status": "PUBLISHED",
                    "published_url": job.published_url,
                    "remote_media_id": job.remote_media_id,
                }

            # 2. Instagram Reels Dispatch
            elif "INSTAGRAM" in platform:
                token = self.accounts.get_valid_access_token(db, social_acc) if social_acc else "mock_token"
                ig_user_id = social_acc.account_id if social_acc else "17841405822345678"

                # Anti-duplicate check
                caption_str = f"{approval.title}\n\n{' '.join(approval.hashtags or [])}"
                reconciled = self.instagram.reconcile_remote_media(
                    access_token=token,
                    ig_user_id=ig_user_id,
                    caption_substring=approval.title,
                )
                if reconciled:
                    job.remote_media_id = reconciled["remote_media_id"]
                    job.published_url = reconciled["published_url"]
                    job.status = "PUBLISHED"
                    job.progress_percent = 100
                    job.completed_at = utc_now()
                    job.execution_log = {"reconciled": True, "details": "Found existing matching reel."}
                    db.commit()
                    return {
                        "job_id": job.id,
                        "platform": platform,
                        "status": "PUBLISHED",
                        "published_url": job.published_url,
                        "reconciled": True,
                    }

                # Generate signed stream URL for Meta video ingestion
                signed_url = self.instagram.generate_signed_video_url(
                    base_api_url=base_api_url,
                    render_version_id=version.id,
                )

                def ig_progress(pct, stage):
                    job.progress_percent = pct
                    job.status = "PROCESSING" if stage == "PROCESSING_CONTAINER" else "UPLOADING"
                    db.commit()

                ig_res = self.instagram.publish_reel(
                    access_token=token,
                    ig_user_id=ig_user_id,
                    video_url=signed_url,
                    caption=caption_str,
                    progress_callback=ig_progress,
                )
                job.remote_container_id = ig_res.get("container_id")
                job.remote_media_id = ig_res["remote_media_id"]
                job.published_url = ig_res["published_url"]
                job.status = "PUBLISHED"
                job.progress_percent = 100
                job.completed_at = utc_now()
                db.commit()

                return {
                    "job_id": job.id,
                    "platform": platform,
                    "status": "PUBLISHED",
                    "published_url": job.published_url,
                    "remote_media_id": job.remote_media_id,
                }
            else:
                raise ValueError(f"Unknown destination platform: {platform}")

        except Exception as e:
            logger.error(f"Publishing dispatch failed for {platform}: {e}")
            job.status = "FAILED"
            job.error_message = str(e)
            job.retry_count += 1
            db.commit()
            raise
