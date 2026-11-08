"""
CREATOR OS — Social Publishing Activities
Temporal activities for durable, idempotent multi-platform video publishing.
"""

import logging
from typing import Any, Dict, Optional
from temporalio import activity

from backend.app.db.models import (
    ApprovalRequest,
    PublishingJob,
    RenderVersion,
    SocialAccount,
    utc_now,
)
from backend.app.db.session import SessionLocal
from backend.app.modules.approval.security import (
    ApprovalSecurityError,
    MediaIntegrityError,
    verify_approval_signature,
)
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.social.account_manager import SocialAccountManager
from backend.app.modules.social.instagram_adapter import InstagramReelsAdapter
from backend.app.modules.social.media_validator import PlatformMediaValidator
from backend.app.modules.social.youtube_adapter import YouTubeShortsAdapter

logger = logging.getLogger("creator_os.workers.publishing")


def _safe_heartbeat(message: str):
    try:
        activity.heartbeat(message)
    except Exception:
        pass


@activity.defn
def validate_publishing_prerequisites_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """
    Validates approval status, cryptographic token signature, bitstream SHA-256,
    and platform media specifications before starting upload.
    """
    _safe_heartbeat("Validating publishing approval signature and media...")
    approval_id = payload["approval_id"]
    platform = payload["platform"]

    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True

    try:
        approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not approval:
            raise ValueError(f"Approval request '{approval_id}' not found.")

        if approval.is_invalidated:
            raise ApprovalSecurityError(f"Approval invalidated: {approval.invalidation_reason}")

        if approval.status not in ("APPROVED", "SCHEDULED", "EXPORT_READY"):
            raise ApprovalSecurityError(f"Approval status is '{approval.status}', must be APPROVED.")

        version = db.query(RenderVersion).filter(RenderVersion.id == approval.render_version_id).first()
        if not version:
            raise ValueError(f"RenderVersion '{approval.render_version_id}' not found.")

        if version.sha256_hash != approval.media_sha256:
            raise MediaIntegrityError("RenderVersion bitstream SHA-256 mismatch with approved signature.")

        # Cryptographic Signature Verification
        is_sig_valid = verify_approval_signature(
            token=approval.approval_token or "",
            approval_id=approval.id,
            render_version_id=version.id,
            media_sha256=approval.media_sha256,
            metadata_version=approval.metadata_version,
            platforms=approval.destination_platforms,
            owner_id=approval.approved_by_user_id or payload.get("actor_id", ""),
            timestamp_iso=approval.approved_at,
            social_account_id=approval.social_account_id,
            visibility=approval.visibility,
            scheduled_at=approval.scheduled_at,
            nonce=approval.approval_nonce,
            expires_at=approval.approval_expires_at,
        )
        if not is_sig_valid:
            raise ApprovalSecurityError("Approval token cryptographic signature check failed or expired.")

        # Platform Media Specs Check
        val_res = PlatformMediaValidator.validate_for_platform(
            platform=platform,
            duration_seconds=version.duration_seconds,
            width=version.width,
            height=version.height,
            aspect_ratio=version.aspect_ratio,
            file_size_bytes=version.file_size_bytes,
            frame_rate=version.frame_rate,
            video_codec=version.video_codec,
            audio_codec=version.audio_codec,
        )
        if not val_res.is_valid:
            raise ValueError(f"Platform validation failed: {'; '.join(val_res.errors)}")

        return {
            "status": "VALID",
            "render_version_id": version.id,
            "storage_path": version.storage_path,
            "sha256_hash": version.sha256_hash,
            "title": approval.title,
            "description": approval.description or "",
            "hashtags": approval.hashtags or [],
            "visibility": approval.visibility or "PUBLIC",
        }
    finally:
        if should_close:
            db.close()


@activity.defn
def reconcile_remote_publishing_state_activity(payload: Dict[str, Any], db=None) -> Dict[str, Any]:
    """
    Anti-duplicate reconciliation check before upload dispatch:
    Queries remote platform to verify if the video is already published.
    """
    _safe_heartbeat("Checking remote platform reconciliation to prevent duplicate posts...")
    approval_id = payload["approval_id"]
    platform = payload["platform"]
    title = payload["title"]

    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True

    try:
        plat_key = "YOUTUBE" if "YOUTUBE" in platform else "INSTAGRAM"
        account = (
            db.query(SocialAccount)
            .filter(SocialAccount.platform == plat_key, SocialAccount.status == "CONNECTED")
            .first()
        )
        if not account:
            return {"reconciled": False}

        acc_mgr = SocialAccountManager()
        try:
            token = acc_mgr.get_valid_access_token(db, account)
        except Exception:
            return {"reconciled": False}

        if "YOUTUBE" in platform:
            yt = YouTubeShortsAdapter()
            reconciled = yt.reconcile_remote_video(access_token=token, title=title, media_sha256=payload.get("sha256_hash", ""))
            if reconciled:
                return {
                    "reconciled": True,
                    "video_id": reconciled["video_id"],
                    "published_url": reconciled["published_url"],
                }
        elif "INSTAGRAM" in platform:
            ig = InstagramReelsAdapter()
            reconciled = ig.reconcile_remote_media(access_token=token, ig_user_id=account.account_id, caption_substring=title)
            if reconciled:
                return {
                    "reconciled": True,
                    "remote_media_id": reconciled["remote_media_id"],
                    "published_url": reconciled["published_url"],
                }

        return {"reconciled": False}
    finally:
        if should_close:
            db.close()


@activity.defn
def execute_platform_upload_activity(payload: Dict[str, Any], db=None, storage_driver=None) -> Dict[str, Any]:
    """
    Dispatches upload to platform with progress tracking.
    """
    _safe_heartbeat("Executing platform upload...")
    platform = payload["platform"]
    job_id = payload.get("job_id")

    should_close = False
    if db is None:
        db = SessionLocal()
        should_close = True

    try:
        storage = storage_driver or get_storage_driver()
        video_path = storage.get_file_path(payload["storage_path"])

        plat_key = "YOUTUBE" if "YOUTUBE" in platform else "INSTAGRAM"
        account = (
            db.query(SocialAccount)
            .filter(SocialAccount.platform == plat_key, SocialAccount.status == "CONNECTED")
            .first()
        )

        acc_mgr = SocialAccountManager()
        token = acc_mgr.get_valid_access_token(db, account) if account else "mock_token"

        if "YOUTUBE" in platform:
            yt = YouTubeShortsAdapter()
            res = yt.upload_short(
                access_token=token,
                video_path=video_path,
                title=payload["title"],
                description=payload.get("description", ""),
                hashtags=payload.get("hashtags", []),
                visibility=payload.get("visibility", "PUBLIC"),
                synthetic_content=True,
                media_sha256=payload.get("sha256_hash"),
            )
            return {
                "status": "PUBLISHED",
                "remote_media_id": res["video_id"],
                "published_url": res["published_url"],
            }
        elif "INSTAGRAM" in platform:
            ig = InstagramReelsAdapter()
            ig_user_id = account.account_id if account else "17841405822345678"
            caption_str = f"{payload['title']}\n\n{' '.join(payload.get('hashtags', []))}"
            signed_url = ig.generate_signed_video_url(
                base_api_url=payload.get("base_api_url", "http://localhost:8000"),
                render_version_id=payload["render_version_id"],
            )
            res = ig.publish_reel(
                access_token=token,
                ig_user_id=ig_user_id,
                video_url=signed_url,
                caption=caption_str,
            )
            return {
                "status": "PUBLISHED",
                "remote_media_id": res["remote_media_id"],
                "published_url": res["published_url"],
            }
        else:
            raise ValueError(f"Unknown platform: {platform}")
    finally:
        if should_close:
            db.close()
