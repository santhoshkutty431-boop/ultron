#!/usr/bin/env python3
"""
CREATOR OS — STAGE 6 ACCEPTANCE WORKFLOW VERIFICATION
Demonstrates the full end-to-end cryptographic approval gateway, review studio,
invalidation on edit, manual publishing ZIP export, and owner confirmation.
"""

import datetime
import hashlib
import json
import os
import sys
import uuid
import zipfile
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.db.session import SessionLocal, engine
from backend.app.db.migrations import run_sqlite_migrations
from backend.app.db.models import (
    ApprovalAuditLog,
    ApprovalRequest,
    Base,
    CriticReview,
    EditDecisionList,
    Project,
    PublishingPackage,
    RenderVersion,
    SourceMedia,
    User,
    utc_now,
)
from backend.app.modules.approval.security import (
    ApprovalSecurityError,
    compute_approval_signature,
    redact_token,
    verify_approval_signature,
    verify_owner_actor,
)
from backend.app.modules.approval.service import ApprovalService
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.rendering.ffmpeg_renderer import FFmpegRenderer


def main():
    print("=" * 80)
    print("CREATOR OS — STAGE 6 PROFESSIONAL APPROVAL CENTER VERIFICATION")
    print("=" * 80)

    Base.metadata.create_all(bind=engine)
    run_sqlite_migrations(engine)
    db = SessionLocal()
    storage = get_storage_driver()

    try:
        # Step 1: Owner Setup & Project Initialization
        print("\n[Step 1] Initializing Owner and Project...")
        owner_id = str(uuid.uuid4())
        owner = User(
            id=owner_id,
            username=f"creator_owner_{uuid.uuid4().hex[:6]}",
            hashed_password="hashed_secure_pass",
            role="OWNER"
        )
        db.add(owner)

        project_id = str(uuid.uuid4())
        project = Project(
            id=project_id,
            owner_id=owner.id,
            name="Stage 6 Acceptance Demonstration",
            project_type="ORIGINAL_CREATION",
            status="ACTIVE",
            language="ta-en"
        )
        db.add(project)
        db.commit()
        print(f"  Owner created: {owner.username} (ID: {owner.id})")
        print(f"  Project created: {project.name} (ID: {project.id})")

        # Step 2: Render a Real Video Clip via Stage 4 FFmpegRenderer
        print("\n[Step 2] Rendering real test video via Stage 4 FFmpegRenderer...")
        temp_input = Path(f"storage/temp_src_{uuid.uuid4().hex[:6]}.mp4")
        temp_input.parent.mkdir(parents=True, exist_ok=True)

        # Generate a 3-second test clip using FFmpeg
        import subprocess
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=duration=3:size=1080x1920:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            str(temp_input)
        ]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)

        edl_id = str(uuid.uuid4())
        edl = EditDecisionList(
            id=edl_id,
            project_id=project.id,
            source_media_id=str(uuid.uuid4()),
            title="Stage 6 Verification Short",
            start_time=0.0,
            end_time=3.0,
            duration_seconds=3.0,
            target_aspect_ratio="9:16",
            target_resolution="1080x1920",
        )
        db.add(edl)
        db.commit()

        renderer = FFmpegRenderer()
        published = renderer.render_clip(
            source_video_path=temp_input,
            start_time=0.0,
            end_time=3.0,
            project_id=project.id,
            edl_id=edl.id,
            version_number=1,
            target_aspect_ratio="9:16",
            resolution_preset="1080p",
            audio_volume=1.0,
            audio_normalize=True,
            edl_snapshot={"title": edl.title, "aspect_ratio": "9:16"}
        )

        render_version = RenderVersion(
            id=str(uuid.uuid4()),
            edl_id=edl.id,
            version_number=1,
            storage_path=published["storage_path"],
            sha256_hash=published["sha256_hash"],
            file_size_bytes=published["file_size_bytes"],
            duration_seconds=3.0,
            width=1080,
            height=1920,
            aspect_ratio="9:16",
            frame_rate=30.0,
            video_codec="h264",
            audio_codec="aac",
            qa_report=published["metadata"]
        )
        db.add(render_version)
        db.commit()
        print(f"  RenderVersion published: v1 (ID: {render_version.id})")
        print(f"  Bitstream SHA-256: {render_version.sha256_hash}")

        # Clean up temp raw input
        if temp_input.exists():
            temp_input.unlink()

        # Step 3: Enter Review Queue (AWAITING_REVIEW)
        print("\n[Step 3] Creating ApprovalRequest bound to RenderVersion...")
        service = ApprovalService(storage_driver=storage)
        approval = service.create_approval_request(
            db=db,
            project_id=project.id,
            render_version_id=render_version.id,
            title="Original Tamil AI Short",
            description="Autonomous entertainment short created by Creator OS.",
            hashtags=["#Shorts", "#TamilAI", "#CreatorOS"],
            language="ta-en",
            category="ANIMATION",
            destination_platforms=["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
            publishing_mode="MANUAL_EXPORT",
            actor_role="SYSTEM"
        )
        print(f"  Approval Request ID: {approval.id}")
        print(f"  Status: {approval.status}")
        print(f"  Metadata Version: v{approval.metadata_version}")
        print(f"  Bound Media SHA-256: {approval.media_sha256}")
        assert approval.status == "AWAITING_REVIEW"
        assert approval.is_invalidated is False

        # Step 4: Strict Security Boundary Test — AI Self-Approval Rejection
        print("\n[Step 4] Testing Section 20 Strict Security Boundary (AI self-approval rejection)...")
        ai_rejected = False
        try:
            service.approve(
                db=db,
                approval_id=approval.id,
                actor_id="ai_agent_brain",
                actor_role="AI_AGENT"
            )
        except ApprovalSecurityError as e:
            ai_rejected = True
            print(f"  [PASSED] Autonomous agent self-approval blocked: {e}")
        assert ai_rejected, "SECURITY BREACH: AI agent was allowed to self-approve!"

        # Step 5: Human OWNER Cryptographic Approval
        print("\n[Step 5] Human OWNER Cryptographic Approval...")
        approved = service.approve(
            db=db,
            approval_id=approval.id,
            actor_id=owner.id,
            actor_role="OWNER"
        )
        print(f"  [PASSED] Approval granted by Owner: {approved.approved_by_user_id}")
        print(f"  Status: {approved.status}")
        print(f"  Cryptographic HMAC Token: {approved.approval_token}")
        assert approved.status == "APPROVED"
        assert approved.approval_token is not None

        # Verify HMAC signature validity
        is_token_valid = verify_approval_signature(
            token=approved.approval_token,
            approval_id=approved.id,
            render_version_id=approved.render_version_id,
            media_sha256=approved.media_sha256,
            metadata_version=approved.metadata_version,
            platforms=approved.destination_platforms,
            owner_id=approved.approved_by_user_id,
            timestamp_iso=approved.approved_at,
            social_account_id=approved.social_account_id,
            visibility=approved.visibility,
            scheduled_at=approved.scheduled_at,
            nonce=approved.approval_nonce,
            expires_at=approved.approval_expires_at,
        )
        print(f"  [PASSED] Token cryptographic verification: {is_token_valid}")
        assert is_token_valid is True

        # Step 6: Metadata Modification -> Automatic Invalidation Guard
        print("\n[Step 6] Testing Invalidation Guard upon Metadata Modification...")
        updated = service.update_metadata(
            db=db,
            approval_id=approval.id,
            title="Revised Viral Tamil Comedy Short",
            actor_id=owner.id,
            actor_role="OWNER"
        )
        print(f"  Metadata updated to: '{updated.title}'")
        print(f"  New Metadata Version: v{updated.metadata_version}")
        print(f"  Status: {updated.status}")
        print(f"  Is Invalidated: {updated.is_invalidated}")
        print(f"  Approval Token Cleared: {updated.approval_token is None}")
        print(f"  Invalidation Reason: {updated.invalidation_reason}")
        assert updated.status == "NEEDS_REVISION"
        assert updated.is_invalidated is True
        assert updated.approval_token is None

        # Step 7: Human OWNER Re-Approval of Revised Metadata
        print("\n[Step 7] Human OWNER Re-Approval of v2 Metadata...")
        reapproved = service.approve(
            db=db,
            approval_id=approval.id,
            actor_id=owner.id,
            actor_role="OWNER"
        )
        print(f"  [PASSED] Re-approval granted.")
        print(f"  New Approval Token: {redact_token(reapproved.approval_token)}")
        assert reapproved.status == "APPROVED"
        assert reapproved.is_invalidated is False

        # Step 8: Generate Authentic Manual Export Package (ZIP)
        print("\n[Step 8] Generating Authentic Manual Publishing Export Package (.ZIP)...")
        pkg = service.export_manual_package(
            db=db,
            approval_id=approval.id,
            actor_id=owner.id,
            actor_role="OWNER"
        )
        abs_zip_path = storage.get_file_path(pkg.package_zip_path)
        print(f"  [PASSED] Package generated: {abs_zip_path}")
        print(f"  Package File Size: {pkg.package_file_size} bytes")
        print(f"  Package SHA-256: {pkg.package_sha256}")
        print(f"  Approval Status: {approval.status}")
        assert abs_zip_path.exists()
        assert approval.status == "EXPORT_READY"

        # Step 9: Inspect Physical Files inside ZIP Package
        print("\n[Step 9] Inspecting ZIP Archive Contents...")
        with zipfile.ZipFile(abs_zip_path, "r") as zf:
            files_inside = zf.namelist()
            print(f"  Files inside ZIP: {files_inside}")
            assert "final.mp4" in files_inside
            assert "thumbnail.jpg" in files_inside
            assert "captions.srt" in files_inside
            assert "metadata.json" in files_inside
            assert "PUBLISHING_CHECKLIST.md" in files_inside

            manifest = json.loads(zf.read("metadata.json").decode("utf-8"))
            print(f"  Manifest Title: {manifest['title']}")
            print(f"  Manifest Media SHA-256: {manifest['media_sha256']}")
            assert manifest["media_sha256"] == render_version.sha256_hash
            assert manifest["approval_details"]["approval_token"] == redact_token(reapproved.approval_token)

            checklist = zf.read("PUBLISHING_CHECKLIST.md").decode("utf-8")
            assert "YouTube Shorts Upload Steps" in checklist
            assert "Instagram Reels Upload Steps" in checklist
            print("  [PASSED] Manifest and Checklist verified with token redaction.")

        # Step 10: Manual Publication Confirmation with Verified Test Fixture URL
        print("\n[Step 10] Confirming Manual Publication with Test Fixture URL...")
        test_fixture_url = "https://youtube.com/shorts/TEST_FIXTURE_STAGE6_VERIFY"
        published_result = service.confirm_manual_publish(
            db=db,
            approval_id=approval.id,
            published_url=test_fixture_url,
            actor_id=owner.id,
            actor_role="OWNER",
            allow_test_fixture=True,
        )
        print(f"  Approval Status: {published_result.status}")
        print(f"  Publication Verification Status: {published_result.publication_verification_status}")
        assert published_result.status == "PUBLISHED_MANUALLY"
        assert published_result.publication_verification_status == "TEST_FIXTURE"

        db.refresh(pkg)
        print(f"  Package Manual Published URL: {pkg.manual_published_url}")
        print(f"  Package Verification Source: {pkg.publication_verification_source}")
        print(f"  Platform Media ID: {pkg.platform_media_id}")
        assert pkg.manual_published_url == test_fixture_url
        assert pkg.publication_verification_source == "TEST_FIXTURE"
        assert pkg.platform_media_id == "TEST_FIXTURE_STAGE6_VERIFY"
        print("  [PASSED] Test fixture acknowledged — correctly separated from live platform verified.")

        # Step 11: Audit Trail Verification
        print("\n[Step 11] Verifying Immutable Audit Trail...")
        logs = (
            db.query(ApprovalAuditLog)
            .filter(ApprovalAuditLog.approval_id == approval.id)
            .order_by(ApprovalAuditLog.created_at.asc())
            .all()
        )
        print(f"  Recorded Audit Events: {len(logs)}")
        for l in logs:
            print(f"    - {l.created_at.isoformat()}: [{l.actor_role}] {l.action}")

        actions = [l.action for l in logs]
        assert "CREATED" in actions
        assert "APPROVED" in actions
        assert "INVALIDATED" in actions
        assert "METADATA_UPDATED" in actions
        assert "PACKAGE_EXPORTED" in actions
        assert "MANUALLY_PUBLISHED" in actions

        print("\n" + "=" * 80)
        print("STAGE 6 ACCEPTANCE WORKFLOW SUCCESSFULLY VERIFIED (100% PASS)")
        print("=" * 80)

    finally:
        db.close()


if __name__ == "__main__":
    main()
