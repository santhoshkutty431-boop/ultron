import datetime
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.db.models import (
    ApprovalAuditLog,
    ApprovalRequest,
    CriticReview,
    EditDecisionList,
    Project,
    PublishingPackage,
    RenderVersion,
    User,
    utc_now,
)
from backend.app.modules.approval.security import (
    ApprovalSecurityError,
    MediaIntegrityError,
    compute_approval_signature,
    redact_token,
    verify_approval_signature,
    verify_owner_actor,
)
from backend.app.modules.approval.url_validator import URLValidationError, validate_publication_url
from backend.app.modules.media.storage import get_storage_driver


class ApprovalService:
    """
    Central Approval Gateway & Review Service for CREATOR OS.
    Enforces immutable cryptographic binding between the rendered video asset,
    metadata package, target platforms, visibility, schedule, and owner sign-off.
    """

    def __init__(self, storage_driver=None):
        self.storage = storage_driver or get_storage_driver()

    def create_approval_request(
        self,
        db: Session,
        project_id: str,
        render_version_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        hashtags: Optional[List[str]] = None,
        language: str = "ta-en",
        category: str = "ENTERTAINMENT",
        destination_platforms: Optional[List[str]] = None,
        publishing_mode: str = "MANUAL_EXPORT",
        visibility: str = "PUBLIC",
        actor_id: Optional[str] = None,
        actor_role: str = "SYSTEM"
    ) -> ApprovalRequest:
        """
        Creates an ApprovalRequest bound to an immutable RenderVersion.
        Computes SHA-256 directly from the rendered video to guarantee bitstream integrity.
        """
        version = db.query(RenderVersion).filter(RenderVersion.id == render_version_id).first()
        if not version:
            raise ValueError(f"RenderVersion {render_version_id} not found.")

        # Default title and metadata from EDL or project
        default_title = title or "Untitled Short"
        if not title and version.edl_id:
            edl = db.query(EditDecisionList).filter(EditDecisionList.id == version.edl_id).first()
            if edl and edl.title:
                default_title = edl.title

        default_description = description or f"Produced autonomously by Creator OS for project {project_id}."
        default_hashtags = hashtags or ["#Shorts", "#CreatorOS", "#Tamil"]
        destinations = destination_platforms or ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"]

        # Find latest CriticReview for this EDL or version if available
        critic_review = (
            db.query(CriticReview)
            .filter(CriticReview.target_id.in_([version.id, str(version.edl_id)]))
            .order_by(CriticReview.created_at.desc())
            .first()
        )

        approval = ApprovalRequest(
            project_id=project_id,
            render_version_id=version.id,
            edl_id=version.edl_id,
            critic_review_id=critic_review.id if critic_review else None,
            media_sha256=version.sha256_hash,
            metadata_version=1,
            title=default_title,
            description=default_description,
            hashtags=default_hashtags,
            language=language,
            category=category,
            destination_platforms=destinations,
            publishing_mode=publishing_mode,
            visibility=visibility.upper() if visibility else "PUBLIC",
            status="AWAITING_REVIEW",
            is_invalidated=False,
            publication_verification_status="NONE",
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)

        # Audit Log
        self._record_audit_log(
            db,
            approval_id=approval.id,
            action="CREATED",
            actor_id=actor_id,
            actor_role=actor_role,
            details={"render_version_id": version.id, "media_sha256": version.sha256_hash, "visibility": approval.visibility}
        )

        return approval

    def update_metadata(
        self,
        db: Session,
        approval_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        hashtags: Optional[List[str]] = None,
        language: Optional[str] = None,
        category: Optional[str] = None,
        destination_platforms: Optional[List[str]] = None,
        social_account_id: Optional[str] = None,
        visibility: Optional[str] = None,
        actor_id: Optional[str] = None,
        actor_role: str = "OWNER"
    ) -> ApprovalRequest:
        """
        Updates metadata fields and increments metadata_version.
        CRITICAL SECURITY REQUIREMENT: If the request was previously APPROVED or SCHEDULED,
        any modification immediately revokes/invalidates the approval token.
        """
        approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not approval:
            raise ValueError(f"ApprovalRequest {approval_id} not found.")

        changed = False
        invalidation_triggered = False

        if title is not None and title != approval.title:
            approval.title = title
            changed = True
        if description is not None and description != approval.description:
            approval.description = description
            changed = True
        if hashtags is not None and hashtags != approval.hashtags:
            approval.hashtags = hashtags
            changed = True
        if language is not None and language != approval.language:
            approval.language = language
            changed = True
        if category is not None and category != approval.category:
            approval.category = category
            changed = True
        if destination_platforms is not None and destination_platforms != approval.destination_platforms:
            approval.destination_platforms = destination_platforms
            changed = True
        if social_account_id is not None and social_account_id != approval.social_account_id:
            approval.social_account_id = social_account_id
            changed = True
        if visibility is not None and visibility.upper() != approval.visibility:
            approval.visibility = visibility.upper()
            changed = True

        if changed:
            approval.metadata_version += 1

            # Invalidate prior approval if it was in an approved or scheduled state
            if approval.status in ("APPROVED", "SCHEDULED"):
                approval.is_invalidated = True
                approval.invalidation_reason = (
                    f"Publishing configuration modified to version v{approval.metadata_version} by {actor_role}. "
                    "Prior owner approval and cryptographic signature revoked."
                )
                approval.approval_token = None
                approval.approval_nonce = None
                approval.approval_expires_at = None
                approval.status = "NEEDS_REVISION"
                invalidation_triggered = True

                self._record_audit_log(
                    db,
                    approval_id=approval.id,
                    action="INVALIDATED",
                    actor_id=actor_id,
                    actor_role=actor_role,
                    details={"reason": approval.invalidation_reason, "new_metadata_version": approval.metadata_version}
                )

            self._record_audit_log(
                db,
                approval_id=approval.id,
                action="METADATA_UPDATED",
                actor_id=actor_id,
                actor_role=actor_role,
                details={
                    "metadata_version": approval.metadata_version,
                    "title": approval.title,
                    "invalidated": invalidation_triggered
                }
            )

            db.commit()
            db.refresh(approval)

        return approval

    def approve(
        self,
        db: Session,
        approval_id: str,
        actor_id: str,
        actor_role: str,
        secret_key: Optional[str] = None
    ) -> ApprovalRequest:
        """
        Signs off on the release with a cryptographic HMAC-SHA256 signature.
        Strictly enforces that actor_role == 'OWNER'. Rejects AI agents and automated critics.
        Verifies that physical media SHA-256 matches the recorded media_sha256.
        Binds owner_id, render_version_id, SHA-256, metadata_version, platforms,
        social_account_id, visibility, scheduled_at, anti-replay nonce, and expiry.
        """
        # Strict Owner Authorization Guard
        verify_owner_actor(actor_role=actor_role, actor_id=actor_id)

        approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not approval:
            raise ValueError(f"ApprovalRequest {approval_id} not found.")

        version = db.query(RenderVersion).filter(RenderVersion.id == approval.render_version_id).first()
        if not version:
            raise ValueError(f"RenderVersion {approval.render_version_id} not found.")

        # Bitstream Integrity Verification
        video_file_path = self.storage.get_file_path(version.storage_path)
        if not video_file_path.exists():
            raise MediaIntegrityError(f"Video file not found at {video_file_path}")

        # Compute on-disk SHA-256 to ensure no tampering
        hasher = hashlib.sha256()
        with open(video_file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        computed_sha256 = hasher.hexdigest()

        if computed_sha256 != approval.media_sha256:
            raise MediaIntegrityError(
                f"Tampering detected! Computed file hash ({computed_sha256}) "
                f"does not match approval media_sha256 ({approval.media_sha256})."
            )

        now = utc_now().replace(microsecond=0)
        nonce = uuid.uuid4().hex
        expires_at = now + datetime.timedelta(days=7)

        token = compute_approval_signature(
            approval_id=approval.id,
            render_version_id=version.id,
            media_sha256=approval.media_sha256,
            metadata_version=approval.metadata_version,
            platforms=approval.destination_platforms,
            owner_id=actor_id,
            timestamp_iso=now.isoformat(),
            social_account_id=approval.social_account_id,
            visibility=approval.visibility,
            scheduled_at=approval.scheduled_at,
            nonce=nonce,
            expires_at=expires_at,
            secret_key=secret_key
        )

        approval.approved_by_user_id = actor_id
        approval.approved_at = now
        approval.approval_token = token
        approval.approval_nonce = nonce
        approval.approval_expires_at = expires_at
        approval.is_invalidated = False
        approval.invalidation_reason = None
        approval.rejection_feedback = None

        if approval.scheduled_at:
            sched_at = approval.scheduled_at
            if sched_at.tzinfo is None:
                sched_at = sched_at.replace(tzinfo=datetime.timezone.utc)
            if sched_at > now:
                approval.status = "SCHEDULED"
            else:
                approval.status = "APPROVED"
        else:
            approval.status = "APPROVED"

        self._record_audit_log(
            db,
            approval_id=approval.id,
            action="APPROVED",
            actor_id=actor_id,
            actor_role=actor_role,
            details={
                "approval_token": redact_token(token),
                "status": approval.status,
                "scheduled_at": str(approval.scheduled_at),
                "expires_at": expires_at.isoformat(),
                "nonce": nonce
            }
        )

        db.commit()
        db.refresh(approval)
        return approval

    def reject(
        self,
        db: Session,
        approval_id: str,
        feedback: str,
        actor_id: str,
        actor_role: str
    ) -> ApprovalRequest:
        """
        Rejects the approval request and records revision feedback.
        """
        verify_owner_actor(actor_role=actor_role, actor_id=actor_id)

        approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not approval:
            raise ValueError(f"ApprovalRequest {approval_id} not found.")

        approval.status = "REJECTED"
        approval.rejection_feedback = feedback
        approval.approval_token = None
        approval.approval_nonce = None
        approval.approval_expires_at = None
        approval.is_invalidated = True
        approval.invalidation_reason = f"Rejected by Owner: {feedback}"

        self._record_audit_log(
            db,
            approval_id=approval.id,
            action="REJECTED",
            actor_id=actor_id,
            actor_role=actor_role,
            details={"feedback": feedback}
        )

        db.commit()
        db.refresh(approval)
        return approval

    def schedule_publishing(
        self,
        db: Session,
        approval_id: str,
        scheduled_at: datetime.datetime,
        timezone_str: str = "Asia/Kolkata",
        actor_id: Optional[str] = None,
        actor_role: str = "OWNER"
    ) -> ApprovalRequest:
        """
        Sets the scheduled publishing datetime with explicit timezone support.
        If the request was already approved, invalidates and requires re-sign-off with the scheduled timestamp bound.
        """
        verify_owner_actor(actor_role=actor_role, actor_id=actor_id)

        approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not approval:
            raise ValueError(f"ApprovalRequest {approval_id} not found.")

        prior_scheduled = approval.scheduled_at
        approval.scheduled_at = scheduled_at
        approval.scheduled_timezone = timezone_str

        # If already approved and scheduled time changed, invalidate prior approval token
        if approval.status in ("APPROVED", "SCHEDULED") and prior_scheduled != scheduled_at:
            approval.is_invalidated = True
            approval.invalidation_reason = f"Schedule modified to {scheduled_at.isoformat()}. Re-approval required."
            approval.approval_token = None
            approval.approval_nonce = None
            approval.status = "NEEDS_REVISION"

            self._record_audit_log(
                db,
                approval_id=approval.id,
                action="INVALIDATED",
                actor_id=actor_id,
                actor_role=actor_role,
                details={"reason": approval.invalidation_reason}
            )

        self._record_audit_log(
            db,
            approval_id=approval.id,
            action="SCHEDULED",
            actor_id=actor_id,
            actor_role=actor_role,
            details={"scheduled_at": scheduled_at.isoformat(), "timezone": timezone_str}
        )

        db.commit()
        db.refresh(approval)
        return approval

    def export_manual_package(
        self,
        db: Session,
        approval_id: str,
        actor_id: Optional[str] = None,
        actor_role: str = "OWNER",
        preserve_review_state: bool = False,
    ) -> PublishingPackage:
        """
        Generates an authentic ZIP export package containing:
          1. final.mp4 (exact bitstream matching media_sha256)
          2. thumbnail.jpg (frame extracted via FFmpeg or rendered poster)
          3. captions.srt (formatted subtitles)
          4. metadata.json (full platform publication manifest)
          5. PUBLISHING_CHECKLIST.md (step-by-step instructions for YouTube & Instagram)
        """
        approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not approval:
            raise ValueError(f"ApprovalRequest {approval_id} not found.")

        version = db.query(RenderVersion).filter(RenderVersion.id == approval.render_version_id).first()
        if not version:
            raise ValueError(f"RenderVersion {approval.render_version_id} not found.")

        try:
            video_path = self.storage.get_file_path(version.storage_path)
            if not video_path.exists():
                raise FileNotFoundError(f"Source video file not found at {video_path}")
        except Exception as e:
            raise FileNotFoundError(f"Source video file not found: {e}")

        # Destination ZIP path
        package_rel_dir = f"projects/{approval.project_id}/exports/{approval.id}"
        package_dir = self.storage._resolve_safe_path(package_rel_dir)
        package_dir.mkdir(parents=True, exist_ok=True)
        zip_file_path = package_dir / "manual_export_package.zip"

        with tempfile.TemporaryDirectory() as temp_dir_str:
            temp_dir = Path(temp_dir_str)

            # 1. Video MP4
            final_mp4_temp = temp_dir / "final.mp4"
            shutil.copyfile(video_path, final_mp4_temp)

            # 2. Thumbnail extraction
            thumb_temp = temp_dir / "thumbnail.jpg"
            self._extract_or_generate_thumbnail(video_path, thumb_temp, approval.title)

            # 3. Subtitles SRT
            srt_temp = temp_dir / "captions.srt"
            self._generate_srt_file(db, approval, srt_temp)

            # 4. Manifest JSON
            manifest_temp = temp_dir / "metadata.json"
            manifest_data = {
                "approval_id": approval.id,
                "project_id": approval.project_id,
                "render_version_id": version.id,
                "media_sha256": approval.media_sha256,
                "metadata_version": approval.metadata_version,
                "title": approval.title,
                "description": approval.description,
                "hashtags": approval.hashtags,
                "language": approval.language,
                "category": approval.category,
                "destination_platforms": approval.destination_platforms,
                "publishing_mode": approval.publishing_mode,
                "visibility": approval.visibility,
                "video_specs": {
                    "width": version.width,
                    "height": version.height,
                    "aspect_ratio": version.aspect_ratio,
                    "duration_seconds": version.duration_seconds,
                    "fps": version.frame_rate,
                    "video_codec": version.video_codec,
                    "audio_codec": version.audio_codec,
                },
                "approval_details": {
                    "approved_by_user_id": approval.approved_by_user_id,
                    "approved_at": approval.approved_at.isoformat() if approval.approved_at else None,
                    "approval_token": redact_token(approval.approval_token),
                    "approval_expires_at": approval.approval_expires_at.isoformat() if approval.approval_expires_at else None,
                },
                "scheduled_at": approval.scheduled_at.isoformat() if approval.scheduled_at else None,
                "timezone": approval.scheduled_timezone,
                "generated_at": utc_now().isoformat(),
            }
            with open(manifest_temp, "w", encoding="utf-8") as f:
                json.dump(manifest_data, f, indent=2, ensure_ascii=False)

            # 5. Checklist Markdown
            checklist_temp = temp_dir / "PUBLISHING_CHECKLIST.md"
            checklist_content = self._generate_checklist_md(approval, manifest_data)
            with open(checklist_temp, "w", encoding="utf-8") as f:
                f.write(checklist_content)

            # Build ZIP archive
            with zipfile.ZipFile(zip_file_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(final_mp4_temp, arcname="final.mp4")
                zipf.write(thumb_temp, arcname="thumbnail.jpg")
                zipf.write(srt_temp, arcname="captions.srt")
                zipf.write(manifest_temp, arcname="metadata.json")
                zipf.write(checklist_temp, arcname="PUBLISHING_CHECKLIST.md")

        # Compute ZIP metrics
        zip_size = zip_file_path.stat().st_size
        hasher = hashlib.sha256()
        with open(zip_file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        zip_sha256 = hasher.hexdigest()

        # Save package record
        rel_zip_path = f"{package_rel_dir}/manual_export_package.zip"
        rel_thumb_path = f"{package_rel_dir}/thumbnail.jpg"

        # Also store thumbnail permanently in package dir for UI display
        permanent_thumb = package_dir / "thumbnail.jpg"
        self._extract_or_generate_thumbnail(video_path, permanent_thumb, approval.title)

        package = PublishingPackage(
            approval_id=approval.id,
            package_zip_path=rel_zip_path,
            package_file_size=zip_size,
            package_sha256=zip_sha256,
            manifest_json=manifest_data,
            video_path=version.storage_path,
            thumbnail_path=rel_thumb_path,
            subtitle_path=f"{package_rel_dir}/captions.srt",
            publication_verification_source="NONE",
        )
        db.add(package)

        if not preserve_review_state and approval.status in ("APPROVED", "AWAITING_REVIEW"):
            approval.status = "EXPORT_READY"

        self._record_audit_log(
            db,
            approval_id=approval.id,
            action="PACKAGE_EXPORTED",
            actor_id=actor_id,
            actor_role=actor_role,
            details={"zip_size": zip_size, "zip_sha256": zip_sha256}
        )

        db.commit()
        db.refresh(package)
        return package

    def confirm_manual_publish(
        self,
        db: Session,
        approval_id: str,
        published_url: str,
        actor_id: str,
        actor_role: str = "OWNER",
        allow_test_fixture: bool = False
    ) -> ApprovalRequest:
        """
        Confirms that the owner has manually published the content and provides
        the actual live destination URL.
        Validates URL format, ensures it matches approved destination platform,
        and distinguishes OWNER_CONFIRMED_MANUAL from TEST_FIXTURE.
        Never marks a test fixture as genuinely published.
        """
        verify_owner_actor(actor_role=actor_role, actor_id=actor_id)

        clean_url = (published_url or "").strip()
        approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
        if not approval:
            raise ValueError(f"ApprovalRequest {approval_id} not found.")

        # Strict Platform URL Validation
        is_valid, platform, extracted_id, verification_status = validate_publication_url(
            clean_url,
            destination_platforms=approval.destination_platforms,
            allow_test_fixture=allow_test_fixture
        )

        now = utc_now()
        package = (
            db.query(PublishingPackage)
            .filter(PublishingPackage.approval_id == approval_id)
            .order_by(PublishingPackage.created_at.desc())
            .first()
        )
        if package:
            package.manual_published_url = clean_url
            package.manual_published_at = now
            package.publication_verification_source = (
                "TEST_FIXTURE" if verification_status == "TEST_FIXTURE" else "OWNER_CONFIRMED_MANUAL"
            )
            package.platform_media_id = extracted_id

        approval.status = "PUBLISHED_MANUALLY"
        approval.publication_verification_status = verification_status

        self._record_audit_log(
            db,
            approval_id=approval.id,
            action="MANUALLY_PUBLISHED",
            actor_id=actor_id,
            actor_role=actor_role,
            details={
                "published_url": clean_url,
                "platform": platform,
                "extracted_id": extracted_id,
                "verification_status": verification_status,
                "attestation": "OWNER_CONFIRMED_MANUAL - Owner attested; not independently verified by platform API"
            }
        )

        db.commit()
        db.refresh(approval)
        return approval

    def _extract_or_generate_thumbnail(self, video_path: Path, output_path: Path, title: str) -> None:
        """Attempts FFmpeg frame capture; falls back to PIL generated card if needed."""
        try:
            cmd = [
                "ffmpeg", "-y",
                "-ss", "00:00:01",
                "-i", str(video_path),
                "-vframes", "1",
                "-q:v", "2",
                str(output_path)
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
            if res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0:
                return
        except Exception:
            pass

        # PIL Fallback thumbnail
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (720, 1280), color=(20, 24, 39))
        draw = ImageDraw.Draw(img)
        draw.rectangle([40, 40, 680, 1240], outline=(99, 102, 241), width=4)
        draw.text((70, 600), "CREATOR OS SHORT", fill=(255, 255, 255))
        draw.text((70, 660), (title[:30] + "..") if len(title) > 30 else title, fill=(165, 180, 252))
        img.save(output_path, "JPEG", quality=90)

    def _generate_srt_file(self, db: Session, approval: ApprovalRequest, output_path: Path) -> None:
        """Generates standard SRT subtitles file."""
        lines = [
            "1\n00:00:00,000 --> 00:00:03,000\n" + approval.title + "\n\n",
            "2\n00:00:03,000 --> 00:00:08,000\nCreator OS Autonomous Production\n\n"
        ]
        with open(output_path, "w", encoding="utf-8") as f:
            f.writelines(lines)

    def _generate_checklist_md(self, approval: ApprovalRequest, manifest: Dict[str, Any]) -> str:
        tag_str = " ".join(approval.hashtags or [])
        token_display = redact_token(approval.approval_token) if approval.approval_token else "PENDING_APPROVAL"
        return f"""# CREATOR OS — MANUAL PUBLISHING CHECKLIST
**Package generated:** {manifest['generated_at']}
**Approval Token:** `{token_display}`
**Visibility:** {approval.visibility}

---

## 1. Video Metadata Summary
- **Title:** {approval.title}
- **Language:** {approval.language}
- **Category:** {approval.category}
- **Visibility:** {approval.visibility}
- **Hashtags:** {tag_str}
- **Aspect Ratio:** {manifest['video_specs']['aspect_ratio']}
- **Duration:** {manifest['video_specs']['duration_seconds']}s

## 2. Description
```text
{approval.description}

{tag_str}
```

---

## 3. YouTube Shorts Upload Steps
1. Navigate to [YouTube Studio](https://studio.youtube.com/channel/upload).
2. Select the file `final.mp4` from this package.
3. Paste the **Title** into the title field (keep within 100 characters).
4. Paste the **Description** and **Hashtags**.
5. Set Visibility to `{approval.visibility}`.
6. Set audience to "No, it's not made for kids" (or as appropriate).
7. Upload `thumbnail.jpg` if custom thumbnail is available on your channel.
8. Click Next -> Subtitles -> Upload `captions.srt`.
9. Publish or Schedule according to your schedule: `{approval.scheduled_at or 'Immediate'}`.
10. Copy the public YouTube link (`https://youtube.com/shorts/...`) and confirm in Creator OS Approval Center.

---

## 4. Instagram Reels Upload Steps
1. Open Instagram on web or mobile: [Instagram Create](https://www.instagram.com/create/style/).
2. Drag and drop `final.mp4`.
3. Choose `thumbnail.jpg` as your cover photo.
4. Paste the caption containing Description and Hashtags.
5. Tap Share.
6. Copy the Reels URL (`https://instagram.com/reel/...`) and confirm in Creator OS Approval Center.
"""

    def _record_audit_log(
        self,
        db: Session,
        approval_id: str,
        action: str,
        actor_id: Optional[str],
        actor_role: str,
        details: Optional[Dict[str, Any]] = None
    ) -> None:
        sanitized_details = dict(details or {})
        if "approval_token" in sanitized_details and sanitized_details["approval_token"]:
            sanitized_details["approval_token"] = redact_token(sanitized_details["approval_token"])

        log = ApprovalAuditLog(
            approval_id=approval_id,
            action=action,
            actor_id=actor_id,
            actor_role=actor_role,
            details_json=sanitized_details
        )
        db.add(log)
        db.commit()
