import datetime
import hashlib
import json
import uuid
import zipfile
from pathlib import Path
import pytest

from backend.app.db.models import (
    ApprovalAuditLog,
    ApprovalRequest,
    CriticReview,
    EditDecisionList,
    Project,
    PublishingPackage,
    RenderVersion,
    Session as UserSession,
    SourceMedia,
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
from backend.app.modules.approval.service import ApprovalService
from backend.app.modules.approval.url_validator import URLValidationError
from backend.app.modules.media.storage import LocalStorageDriver


@pytest.fixture
def test_setup(db_session, tmp_path):
    storage = LocalStorageDriver(base_dir=tmp_path / "storage")

    # 1. Owner user
    owner = User(
        username=f"owner_{uuid.uuid4().hex[:6]}",
        hashed_password="hash",
        role="OWNER"
    )
    db_session.add(owner)

    # 2. Editor user (non-owner)
    editor = User(
        username=f"editor_{uuid.uuid4().hex[:6]}",
        hashed_password="hash",
        role="EDITOR"
    )
    db_session.add(editor)
    db_session.commit()

    # Sessions
    owner_token = f"tok_owner_{uuid.uuid4().hex}"
    owner_sess = UserSession(
        user_id=owner.id,
        session_token=owner_token,
        expires_at=utc_now() + datetime.timedelta(hours=2)
    )
    db_session.add(owner_sess)

    editor_token = f"tok_editor_{uuid.uuid4().hex}"
    editor_sess = UserSession(
        user_id=editor.id,
        session_token=editor_token,
        expires_at=utc_now() + datetime.timedelta(hours=2)
    )
    db_session.add(editor_sess)

    # Project
    project = Project(
        owner_id=owner.id,
        name="Approval Stage 6 Project",
        project_type="ORIGINAL_CREATION"
    )
    db_session.add(project)
    db_session.commit()

    # Source Media & EDL
    src = SourceMedia(
        project_id=project.id,
        file_name="test.mp4",
        storage_path="raw/test.mp4",
        file_size_bytes=1024,
        sha256_hash="dummy",
        mime_type="video/mp4",
        duration_seconds=10.0,
        width=1080,
        height=1920,
    )
    db_session.add(src)
    db_session.commit()

    edl = EditDecisionList(
        project_id=project.id,
        source_media_id=src.id,
        title="Epic Tamil Short",
        start_time=0.0,
        end_time=5.0,
        duration_seconds=5.0,
    )
    db_session.add(edl)
    db_session.commit()

    # Create dummy video file on disk in both test storage and default storage driver
    rel_video_path = f"projects/{project.id}/clips/{edl.id}/versions/v1/final.mp4"
    abs_video_path = storage._resolve_safe_path(rel_video_path)
    abs_video_path.parent.mkdir(parents=True, exist_ok=True)
    video_bytes = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + (b"video_content_payload" * 50)
    with open(abs_video_path, "wb") as f:
        f.write(video_bytes)

    # Also sync to default storage driver for API endpoints
    from backend.app.modules.media.storage import get_storage_driver
    default_storage_path = get_storage_driver()._resolve_safe_path(rel_video_path)
    default_storage_path.parent.mkdir(parents=True, exist_ok=True)
    with open(default_storage_path, "wb") as f:
        f.write(video_bytes)

    real_sha256 = hashlib.sha256(video_bytes).hexdigest()

    # RenderVersion
    version = RenderVersion(
        edl_id=edl.id,
        version_number=1,
        storage_path=rel_video_path,
        sha256_hash=real_sha256,
        file_size_bytes=len(video_bytes),
        duration_seconds=5.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        frame_rate=30.0,
        video_codec="h264",
        audio_codec="aac",
        qa_report={"passed": True, "details": "Clean render"},
    )
    db_session.add(version)
    db_session.commit()

    # Critic Review
    critic = CriticReview(
        target_type="RENDER",
        target_id=version.id,
        overall_score=8.7,
        originality_score=9.0,
        hook_strength_score=8.5,
        pacing_score=8.6,
        emotional_progression_score=8.8,
        character_consistency_score=8.9,
        visual_quality_score=9.1,
        audio_balance_score=8.4,
        subtitle_accuracy_score=9.0,
        strengths=["Punchy hook", "Clear audio"],
        weaknesses=["Ending cut slightly quick"],
        revision_instructions=["Hold on last frame 0.5s"],
        verdict="APPROVED_FOR_REVIEW",
    )
    db_session.add(critic)
    db_session.commit()

    return {
        "storage": storage,
        "owner": owner,
        "editor": editor,
        "owner_token": owner_token,
        "editor_token": editor_token,
        "project": project,
        "edl": edl,
        "version": version,
        "critic": critic,
        "abs_video_path": abs_video_path,
        "real_sha256": real_sha256,
    }


def test_approval_request_creation_and_binding(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])

    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Custom Short Title",
        description="Tamil comedy short",
        hashtags=["#Shorts", "#TamilComedy"],
        language="ta",
        category="COMEDY",
        destination_platforms=["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
    )

    assert approval.id is not None
    assert approval.status == "AWAITING_REVIEW"
    assert approval.media_sha256 == test_setup["real_sha256"]
    assert approval.metadata_version == 1
    assert approval.title == "Custom Short Title"
    assert approval.critic_review_id == test_setup["critic"].id
    assert approval.is_invalidated is False
    assert approval.approval_token is None

    # Check audit log
    logs = db_session.query(ApprovalAuditLog).filter(ApprovalAuditLog.approval_id == approval.id).all()
    assert len(logs) == 1
    assert logs[0].action == "CREATED"


def test_strict_owner_authorization_guard(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
    )

    # 1. AI agent attempt rejected
    with pytest.raises(ApprovalSecurityError) as exc_ai:
        service.approve(
            db=db_session,
            approval_id=approval.id,
            actor_id="agent_123",
            actor_role="AI_AGENT",
        )
    assert "strictly prohibited" in str(exc_ai.value)

    # 2. Critic automated attempt rejected
    with pytest.raises(ApprovalSecurityError) as exc_critic:
        service.approve(
            db=db_session,
            approval_id=approval.id,
            actor_id="critic_001",
            actor_role="CRITIC",
        )
    assert "strictly prohibited" in str(exc_critic.value)

    # 3. Non-owner (EDITOR) attempt rejected
    with pytest.raises(ApprovalSecurityError) as exc_editor:
        service.approve(
            db=db_session,
            approval_id=approval.id,
            actor_id=test_setup["editor"].id,
            actor_role="EDITOR",
        )
    assert "does not have OWNER sign-off authority" in str(exc_editor.value)

    # 4. Human OWNER successfully approves
    approved = service.approve(
        db=db_session,
        approval_id=approval.id,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )
    assert approved.status == "APPROVED"
    assert approved.approved_by_user_id == test_setup["owner"].id
    assert approved.approval_token is not None
    assert len(approved.approval_token) == 64  # SHA-256 hex string


def test_cryptographic_token_integrity_and_verification(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Crypto Bound Title",
    )

    approved = service.approve(
        db=db_session,
        approval_id=approval.id,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )

    token = approved.approval_token
    # Valid token verification with full parameter bindings
    is_valid = verify_approval_signature(
        token=token,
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
    assert is_valid is True

    # Tampered metadata version fails verification
    assert verify_approval_signature(
        token=token,
        approval_id=approved.id,
        render_version_id=approved.render_version_id,
        media_sha256=approved.media_sha256,
        metadata_version=99,
        platforms=approved.destination_platforms,
        owner_id=approved.approved_by_user_id,
        timestamp_iso=approved.approved_at,
        social_account_id=approved.social_account_id,
        visibility=approved.visibility,
        scheduled_at=approved.scheduled_at,
        nonce=approved.approval_nonce,
        expires_at=approved.approval_expires_at,
    ) is False

    # Tampered nonce fails verification (anti-replay check)
    assert verify_approval_signature(
        token=token,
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
        nonce="tampered_nonce_999",
        expires_at=approved.approval_expires_at,
    ) is False

    # Tampered visibility fails verification
    assert verify_approval_signature(
        token=token,
        approval_id=approved.id,
        render_version_id=approved.render_version_id,
        media_sha256=approved.media_sha256,
        metadata_version=approved.metadata_version,
        platforms=approved.destination_platforms,
        owner_id=approved.approved_by_user_id,
        timestamp_iso=approved.approved_at,
        social_account_id=approved.social_account_id,
        visibility="PRIVATE",  # was PUBLIC
        scheduled_at=approved.scheduled_at,
        nonce=approved.approval_nonce,
        expires_at=approved.approval_expires_at,
    ) is False

    # Expired token fails verification
    future_time = utc_now() + datetime.timedelta(days=10)
    assert verify_approval_signature(
        token=token,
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
        current_time=future_time,
    ) is False


def test_approval_invalidation_on_metadata_edit(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Initial Title",
    )

    # Owner approves initially
    service.approve(
        db=db_session,
        approval_id=approval.id,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )
    assert approval.status == "APPROVED"
    assert approval.is_invalidated is False

    # Metadata edited: title changed
    updated = service.update_metadata(
        db=db_session,
        approval_id=approval.id,
        title="New Edited Title",
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )

    assert updated.metadata_version == 2
    assert updated.status == "NEEDS_REVISION"
    assert updated.is_invalidated is True
    assert updated.approval_token is None
    assert "Prior owner approval and cryptographic signature revoked" in updated.invalidation_reason

    # Audit log records INVALIDATED
    logs = db_session.query(ApprovalAuditLog).filter(ApprovalAuditLog.approval_id == approval.id).all()
    actions = [l.action for l in logs]
    assert "APPROVED" in actions
    assert "INVALIDATED" in actions
    assert "METADATA_UPDATED" in actions


def test_approval_invalidation_on_platform_edit(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        destination_platforms=["YOUTUBE_SHORTS"],
    )

    service.approve(
        db=db_session,
        approval_id=approval.id,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )
    assert approval.status == "APPROVED"

    # Destination platforms changed to include INSTAGRAM_REELS
    updated = service.update_metadata(
        db=db_session,
        approval_id=approval.id,
        destination_platforms=["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )

    assert updated.status == "NEEDS_REVISION"
    assert updated.is_invalidated is True
    assert updated.approval_token is None


def test_media_tampering_detection(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
    )

    # Tamper with video on disk
    with open(test_setup["abs_video_path"], "wb") as f:
        f.write(b"corrupted_tampered_payload_12345")

    with pytest.raises(MediaIntegrityError) as exc:
        service.approve(
            db=db_session,
            approval_id=approval.id,
            actor_id=test_setup["owner"].id,
            actor_role="OWNER",
        )
    assert "Tampering detected" in str(exc.value)


def test_rejection_workflow(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
    )

    rejected = service.reject(
        db=db_session,
        approval_id=approval.id,
        feedback="Subtitles color contrast is too low on light background.",
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )

    assert rejected.status == "REJECTED"
    assert rejected.rejection_feedback == "Subtitles color contrast is too low on light background."
    assert rejected.is_invalidated is True


def test_scheduling_workflow_with_timezone(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
    )

    # Schedule for tomorrow
    future_time = utc_now() + datetime.timedelta(days=1)
    service.schedule_publishing(
        db=db_session,
        approval_id=approval.id,
        scheduled_at=future_time,
        timezone_str="Asia/Kolkata",
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )

    # Now approve
    approved = service.approve(
        db=db_session,
        approval_id=approval.id,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )
    # Because scheduled_at is in the future, status is SCHEDULED
    assert approved.status == "SCHEDULED"
    assert approved.scheduled_timezone == "Asia/Kolkata"


def test_manual_export_package_generation_and_integrity(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Viral Tamil Short",
        description="Hilarious situational comedy short.",
        hashtags=["#Shorts", "#TamilComedy", "#CreatorOS"],
    )

    # Approve
    service.approve(
        db=db_session,
        approval_id=approval.id,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )

    # Export manual package
    pkg = service.export_manual_package(
        db=db_session,
        approval_id=approval.id,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )

    assert pkg.id is not None
    assert pkg.package_file_size > 0
    assert len(pkg.package_sha256) == 64
    assert approval.status == "EXPORT_READY"

    # Inspect physical ZIP file
    abs_zip = test_setup["storage"].get_file_path(pkg.package_zip_path)
    assert abs_zip.exists()

    with zipfile.ZipFile(abs_zip, "r") as z:
        names = z.namelist()
        assert "final.mp4" in names
        assert "thumbnail.jpg" in names
        assert "captions.srt" in names
        assert "metadata.json" in names
        assert "PUBLISHING_CHECKLIST.md" in names

        # Read metadata.json inside zip
        manifest_raw = z.read("metadata.json").decode("utf-8")
        manifest = json.loads(manifest_raw)
        assert manifest["title"] == "Viral Tamil Short"
        assert manifest["media_sha256"] == test_setup["real_sha256"]
        assert manifest["approval_details"]["approval_token"] == redact_token(approval.approval_token)
        assert "#TamilComedy" in manifest["hashtags"]

        # Read checklist markdown
        checklist = z.read("PUBLISHING_CHECKLIST.md").decode("utf-8")
        assert "YouTube Shorts Upload Steps" in checklist
        assert "Instagram Reels Upload Steps" in checklist


def test_manual_publish_confirmation_with_live_url(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        destination_platforms=["YOUTUBE_SHORTS"],
    )
    service.approve(db=db_session, approval_id=approval.id, actor_id=test_setup["owner"].id, actor_role="OWNER")
    pkg = service.export_manual_package(db=db_session, approval_id=approval.id)

    # 1. Confirm with valid test fixture URL
    fixture_url = "https://youtube.com/shorts/TEST_FIXTURE_VALID001"
    published = service.confirm_manual_publish(
        db=db_session,
        approval_id=approval.id,
        published_url=fixture_url,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
        allow_test_fixture=True,
    )

    assert published.status == "PUBLISHED_MANUALLY"
    assert published.publication_verification_status == "TEST_FIXTURE"
    db_session.refresh(pkg)
    assert pkg.manual_published_url == fixture_url
    assert pkg.publication_verification_source == "TEST_FIXTURE"
    assert pkg.platform_media_id == "TEST_FIXTURE_VALID001"
    assert pkg.manual_published_at is not None

    # 2. Confirm second project with valid real-format YouTube URL
    approval2 = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        destination_platforms=["YOUTUBE_SHORTS"],
    )
    service.approve(db=db_session, approval_id=approval2.id, actor_id=test_setup["owner"].id, actor_role="OWNER")
    pkg2 = service.export_manual_package(db=db_session, approval_id=approval2.id)

    real_url = "https://youtube.com/shorts/abc123XYZ09"
    published2 = service.confirm_manual_publish(
        db=db_session,
        approval_id=approval2.id,
        published_url=real_url,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
        allow_test_fixture=False,
    )
    assert published2.status == "PUBLISHED_MANUALLY"
    assert published2.publication_verification_status == "OWNER_CONFIRMED_MANUAL"
    db_session.refresh(pkg2)
    assert pkg2.manual_published_url == real_url
    assert pkg2.publication_verification_source == "OWNER_CONFIRMED_MANUAL"
    assert pkg2.platform_media_id == "abc123XYZ09"

    # 3. Invalid URLs strictly rejected
    # Non-HTTPS
    with pytest.raises(URLValidationError):
        service.confirm_manual_publish(
            db=db_session,
            approval_id=approval.id,
            published_url="http://youtube.com/shorts/TEST_FIXTURE_VALID001",
            actor_id=test_setup["owner"].id,
            actor_role="OWNER",
            allow_test_fixture=True,
        )

    # Local IP / Intranet
    with pytest.raises(URLValidationError):
        service.confirm_manual_publish(
            db=db_session,
            approval_id=approval.id,
            published_url="https://127.0.0.1/shorts/TEST_FIXTURE_VALID001",
            actor_id=test_setup["owner"].id,
            actor_role="OWNER",
            allow_test_fixture=True,
        )

    # Unrelated platform
    with pytest.raises(URLValidationError):
        service.confirm_manual_publish(
            db=db_session,
            approval_id=approval.id,
            published_url="https://tiktok.com/@creator/video/123456789012",
            actor_id=test_setup["owner"].id,
            actor_role="OWNER",
            allow_test_fixture=True,
        )

    # Platform mismatch (Instagram submitted for YouTube-only approval)
    with pytest.raises(URLValidationError):
        service.confirm_manual_publish(
            db=db_session,
            approval_id=approval.id,
            published_url="https://instagram.com/reel/TEST_FIXTURE_REEL123/",
            actor_id=test_setup["owner"].id,
            actor_role="OWNER",
            allow_test_fixture=True,
        )


def test_reapproval_after_invalidation(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Original Title",
    )

    # 1. First approval
    service.approve(db=db_session, approval_id=approval.id, actor_id=test_setup["owner"].id, actor_role="OWNER")
    token_v1 = approval.approval_token

    # 2. Invalidate via metadata update
    service.update_metadata(db=db_session, approval_id=approval.id, title="Updated Title v2")
    assert approval.status == "NEEDS_REVISION"
    assert approval.is_invalidated is True

    # 3. Re-approve
    reapproved = service.approve(
        db=db_session,
        approval_id=approval.id,
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
    )
    assert reapproved.status == "APPROVED"
    assert reapproved.is_invalidated is False
    assert reapproved.approval_token is not None
    # Token for v2 is different from token for v1 because metadata_version incremented
    assert reapproved.approval_token != token_v1


def test_api_approval_endpoints_lifecycle(client, test_setup):
    headers = {"X-Session-Token": test_setup["owner_token"]}
    editor_headers = {"X-Session-Token": test_setup["editor_token"]}

    # 1. Create approval request via API
    res_create = client.post(
        "/api/v1/approval/request",
        headers=headers,
        json={
            "project_id": test_setup["project"].id,
            "render_version_id": test_setup["version"].id,
            "title": "API Driven Short",
            "description": "Created via REST API",
            "hashtags": ["#Shorts", "#API"],
            "category": "TECH",
            "language": "en",
        },
    )
    assert res_create.status_code == 201
    appr_id = res_create.json()["approval_id"]

    # 2. Get counts
    res_counts = client.get("/api/v1/approval/counts", headers=headers)
    assert res_counts.status_code == 200
    counts = res_counts.json()
    assert counts["awaiting_review"] >= 1
    assert counts["total"] >= 1

    # 3. Queue query with filters
    res_queue = client.get(f"/api/v1/approval/queue?category=TECH&language=en", headers=headers)
    assert res_queue.status_code == 200
    q_items = res_queue.json()
    assert any(i["id"] == appr_id for i in q_items)

    # 4. Get approval details
    res_details = client.get(f"/api/v1/approval/{appr_id}", headers=headers)
    assert res_details.status_code == 200
    details = res_details.json()
    assert details["title"] == "API Driven Short"
    assert details["video"]["id"] == test_setup["version"].id
    assert details["critic_review"]["overall_score"] == 8.7

    # 5. Non-owner cannot approve (HTTP 403)
    res_editor_appr = client.post(f"/api/v1/approval/{appr_id}/approve", headers=editor_headers)
    assert res_editor_appr.status_code == 403

    # 6. Owner approves (HTTP 200)
    res_owner_appr = client.post(f"/api/v1/approval/{appr_id}/approve", headers=headers)
    assert res_owner_appr.status_code == 200
    assert res_owner_appr.json()["approval_status"] == "APPROVED"
    assert res_owner_appr.json()["approval_token"] is not None

    # 7. Edit metadata -> invalidates approval
    res_patch = client.patch(
        f"/api/v1/approval/{appr_id}/metadata",
        headers=headers,
        json={"title": "Patched Title After Approval"},
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["is_invalidated"] is True
    assert res_patch.json()["approval_status"] == "NEEDS_REVISION"

    # 8. Re-approve
    res_reappr = client.post(f"/api/v1/approval/{appr_id}/approve", headers=headers)
    assert res_reappr.status_code == 200
    assert res_reappr.json()["approval_status"] == "APPROVED"

    # 9. Export package
    res_pkg = client.post(f"/api/v1/approval/{appr_id}/export-package", headers=headers)
    assert res_pkg.status_code == 200
    assert res_pkg.json()["package_file_size"] > 0

    # 10. Download package
    res_dl = client.get(f"/api/v1/approval/{appr_id}/download-package", headers=headers)
    assert res_dl.status_code == 200
    assert res_dl.headers["content-type"] == "application/zip"
    assert len(res_dl.content) > 0

    # 11. Confirm manual publish
    res_pub = client.post(
        f"/api/v1/approval/{appr_id}/confirm-manual",
        headers=headers,
        json={"published_url": "https://instagram.com/reel/C_xyz123"},
    )
    assert res_pub.status_code == 200
    assert res_pub.json()["approval_status"] == "PUBLISHED_MANUALLY"


def test_queue_sorting_and_multi_filtering(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])

    # Create 3 items with different categories and languages
    a1 = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Gaming Short 1",
        category="GAMING",
        language="ta",
    )
    a2 = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Tech Short 2",
        category="TECH",
        language="en",
    )
    a3 = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Entertainment Short 3",
        category="ENTERTAINMENT",
        language="ta-en",
    )

    # Approve a2
    service.approve(db=db_session, approval_id=a2.id, actor_id=test_setup["owner"].id, actor_role="OWNER")

    from backend.app.api.v1.endpoints.approval import get_approval_queue
    gaming_items = get_approval_queue(
        category="GAMING",
        db=db_session,
        current_user=test_setup["owner"]
    )
    assert len(gaming_items) == 1
    assert gaming_items[0].title == "Gaming Short 1"

    # Filter by status APPROVED
    approved_items = get_approval_queue(
        status_filter="APPROVED",
        db=db_session,
        current_user=test_setup["owner"]
    )
    assert len(approved_items) == 1
    assert approved_items[0].id == a2.id


def test_audit_log_complete_lifecycle_trail(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
        title="Audit Trail Short",
    )
    service.approve(db=db_session, approval_id=approval.id, actor_id=test_setup["owner"].id, actor_role="OWNER")
    service.update_metadata(db=db_session, approval_id=approval.id, title="Audit Trail Short v2", actor_id=test_setup["owner"].id, actor_role="OWNER")
    service.approve(db=db_session, approval_id=approval.id, actor_id=test_setup["owner"].id, actor_role="OWNER")
    service.export_manual_package(db=db_session, approval_id=approval.id, actor_id=test_setup["owner"].id, actor_role="OWNER")
    service.confirm_manual_publish(
        db=db_session,
        approval_id=approval.id,
        published_url="https://youtube.com/shorts/TEST_FIXTURE_AUDIT99",
        actor_id=test_setup["owner"].id,
        actor_role="OWNER",
        allow_test_fixture=True,
    )

    logs = (
        db_session.query(ApprovalAuditLog)
        .filter(ApprovalAuditLog.approval_id == approval.id)
        .order_by(ApprovalAuditLog.created_at.asc())
        .all()
    )
    action_seq = [l.action for l in logs]
    assert action_seq == [
        "CREATED",
        "APPROVED",
        "INVALIDATED",
        "METADATA_UPDATED",
        "APPROVED",
        "PACKAGE_EXPORTED",
        "MANUALLY_PUBLISHED"
    ]


def test_tampered_approval_token_rejected_in_verification(test_setup):
    token = "abcdef1234567890" * 4
    is_valid = verify_approval_signature(
        token=token,
        approval_id="test_id",
        render_version_id="ver_id",
        media_sha256="abc",
        metadata_version=1,
        platforms=["YOUTUBE_SHORTS"],
        owner_id="owner_1",
        timestamp_iso="2026-11-08T09:00:00Z"
    )
    assert is_valid is False
    assert verify_approval_signature("", "a", "b", "c", 1, [], "d", "e") is False


def test_export_package_missing_video_raises_error(db_session, test_setup):
    service = ApprovalService(storage_driver=test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=test_setup["project"].id,
        render_version_id=test_setup["version"].id,
    )
    # Delete physical video
    if test_setup["abs_video_path"].exists():
        test_setup["abs_video_path"].unlink()

    with pytest.raises(FileNotFoundError):
        service.export_manual_package(
            db=db_session,
            approval_id=approval.id,
            actor_id=test_setup["owner"].id,
            actor_role="OWNER"
        )
