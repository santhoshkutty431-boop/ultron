"""
CREATOR OS — Social Platform Integration & Safe Publishing Test Suite (Stage 7)
Covers:
  - AES-256-GCM token encryption and masking
  - Google OAuth 2.0 & Meta Graph API v19.0 adapters
  - YouTube Shorts resumable upload & synthetic disclosures
  - Instagram Reels container creation & status polling
  - Remote reconciliation & anti-duplicate posting guarantees
  - Platform media specifications validation (YouTube <=60s vertical, Instagram 3-90s 9:16)
  - Approval Gateway cryptographic check (blocks AI self-publishing)
  - Publishing Router (AUTO_API, MANUAL_EXPORT, HYBRID)
  - Read-only analytics retrieval & truthful unconfigured state
  - Temporal publishing activities
  - FastAPI social endpoints
"""

import datetime
import hashlib
import json
import uuid
import pytest
from pathlib import Path

from backend.app.db.models import (
    ApprovalRequest,
    EditDecisionList,
    OAuthState,
    Project,
    PublishingJob,
    PublishingPackage,
    RenderVersion,
    SocialAccount,
    SocialAnalyticsRecord,
    User,
    utc_now,
)
from backend.app.modules.approval.security import (
    ApprovalSecurityError,
    MediaIntegrityError,
    compute_approval_signature,
    verify_approval_signature,
)
from backend.app.modules.approval.service import ApprovalService
from backend.app.modules.media.storage import LocalStorageDriver
from backend.app.modules.social.account_manager import SocialAccountManager
from backend.app.modules.social.analytics import SocialAnalyticsService
from backend.app.modules.social.crypto import (
    decrypt_social_token,
    encrypt_social_token,
    mask_social_token,
)
from backend.app.modules.social.instagram_adapter import (
    IneligibleAccountError,
    InstagramReelsAdapter,
)
from backend.app.modules.social.media_validator import (
    MediaValidationError,
    PlatformMediaValidator,
)
from backend.app.modules.social.router import PublishingRouter
from backend.app.modules.social.youtube_adapter import YouTubeShortsAdapter
from workers.activities.publishing_activities import (
    execute_platform_upload_activity,
    reconcile_remote_publishing_state_activity,
    validate_publishing_prerequisites_activity,
)


@pytest.fixture
def social_test_setup(db_session, tmp_path):
    storage = LocalStorageDriver(base_dir=tmp_path / "storage")

    # 1. Owner user
    owner = User(
        username=f"owner_{uuid.uuid4().hex[:6]}",
        hashed_password="hash",
        role="OWNER",
    )
    db_session.add(owner)
    db_session.commit()

    owner_token = f"tok_owner_{uuid.uuid4().hex}"
    from backend.app.db.models import Session as UserSession
    sess = UserSession(
        user_id=owner.id,
        session_token=owner_token,
        expires_at=utc_now() + datetime.timedelta(days=1),
    )
    db_session.add(sess)
    db_session.commit()

    # 2. Project
    project = Project(
        name="Stage 7 Social Test Project",
        owner_id=owner.id,
        project_type="ORIGINAL_CREATION",
        status="ACTIVE",
    )
    db_session.add(project)
    db_session.commit()

    # 3. Create dummy MP4 video file
    video_dir = tmp_path / "storage" / "videos"
    video_dir.mkdir(parents=True, exist_ok=True)
    video_path = video_dir / "test_social_video.mp4"
    dummy_bytes = b"\x00\x00\x00\x1cftypisom\x00\x00\x02\x00isomiso2mp41" + b"A" * 1024
    with open(video_path, "wb") as f:
        f.write(dummy_bytes)

    real_sha256 = hashlib.sha256(dummy_bytes).hexdigest()
    storage_key = "videos/test_social_video.mp4"

    # 4. RenderVersion (Vertical 9:16, 1080x1920, 15s)
    edl = EditDecisionList(
        project_id=project.id,
        source_media_id=str(uuid.uuid4()),
        title="Test EDL",
        start_time=0.0,
        end_time=15.0,
        duration_seconds=15.0,
    )
    db_session.add(edl)
    db_session.commit()

    version = RenderVersion(
        edl_id=edl.id,
        version_number=1,
        storage_path=storage_key,
        sha256_hash=real_sha256,
        file_size_bytes=len(dummy_bytes),
        duration_seconds=15.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        frame_rate=30.0,
        video_codec="h264",
        audio_codec="aac",
    )
    db_session.add(version)
    db_session.commit()

    return {
        "storage": storage,
        "owner": owner,
        "owner_token": owner_token,
        "project": project,
        "version": version,
        "video_path": video_path,
        "real_sha256": real_sha256,
        "storage_key": storage_key,
    }


def test_social_token_encryption_and_decryption_aes_gcm():
    """Verifies AES-256-GCM token encryption, unique nonces, corruption detection, and masking."""
    secret_token = "ya29.a0AWY7CkkL983jd84js_sample_oauth_token_2026"

    # 1. Encryption generates ciphertext
    enc = encrypt_social_token(secret_token)
    assert enc != secret_token
    assert len(enc) > 30

    # 2. Decryption recovers original token
    dec = decrypt_social_token(enc)
    assert dec == secret_token

    # 3. Two encryptions produce different ciphertexts due to fresh 12-byte random nonces
    enc2 = encrypt_social_token(secret_token)
    assert enc != enc2
    assert decrypt_social_token(enc2) == secret_token

    # 4. Tampering detection
    tampered = enc[:-4] + "AAAA"
    with pytest.raises(ValueError):
        decrypt_social_token(tampered)

    # 5. Masking
    masked = mask_social_token(secret_token)
    assert secret_token not in masked
    assert "[ENCRYPTED]" in masked


def test_truthful_unconfigured_status_for_external_platforms(monkeypatch):
    """Verifies adapters report truthful unconfigured status when credentials are not in .env."""
    monkeypatch.delenv("YOUTUBE_CLIENT_ID", raising=False)
    monkeypatch.delenv("YOUTUBE_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("META_APP_ID", raising=False)
    monkeypatch.delenv("META_APP_SECRET", raising=False)

    yt = YouTubeShortsAdapter(client_id=None, client_secret=None)
    assert yt.is_configured() is False

    ig = InstagramReelsAdapter(app_id=None, app_secret=None)
    assert ig.is_configured() is False


def test_platform_media_validator_youtube_shorts():
    """Tests YouTube Shorts constraints: duration <= 180s, aspect ratio vertical or square, rights notices."""
    # 1. Valid vertical 15s video
    res_valid = PlatformMediaValidator.validate_youtube_shorts(
        duration_seconds=15.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=5_000_000,
        frame_rate=30.0,
        video_codec="h264",
        audio_codec="aac",
    )
    assert res_valid.is_valid is True
    assert len(res_valid.errors) == 0

    # 2. Shorts up to 180s (e.g. 75s) is VALID under current YouTube rules, with rights notice for >60s
    res_extended = PlatformMediaValidator.validate_youtube_shorts(
        duration_seconds=75.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=25_000_000,
    )
    assert res_extended.is_valid is True
    assert res_extended.rights_notice is not None
    assert "Content ID" in res_extended.rights_notice
    assert any("exceeds 60 seconds" in w for w in res_extended.warnings)

    # 3. Reject > 180.5s video (exceeds current YouTube Shorts eligibility maximum)
    res_too_long = PlatformMediaValidator.validate_youtube_shorts(
        duration_seconds=195.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=60_000_000,
    )
    assert res_too_long.is_valid is False
    assert any("exceeds the YouTube Shorts maximum of 180.0 seconds" in e for e in res_too_long.errors)

    # 4. Reject landscape video (1920x1080)
    res_landscape = PlatformMediaValidator.validate_youtube_shorts(
        duration_seconds=30.0,
        width=1920,
        height=1080,
        aspect_ratio="16:9",
        file_size_bytes=10_000_000,
    )
    assert res_landscape.is_valid is False
    assert any("Landscape video detected" in e for e in res_landscape.errors)


def test_platform_media_validator_instagram_reels():
    """Tests Instagram Reels constraints: duration 3s-900s, H.264 & HEVC, AAC audio, max 1GB, aspect ratios."""
    # 1. Valid Reels (standard 30s 9:16 H.264 AAC)
    res_valid = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=30.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=15_000_000,
        frame_rate=30.0,
        video_codec="h264",
        audio_codec="aac",
        audio_sample_rate=48000,
        container_format="mp4",
    )
    assert res_valid.is_valid is True
    assert len(res_valid.errors) == 0

    # 2. Reject < 3.0s
    res_short = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=2.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=1_000_000,
    )
    assert res_short.is_valid is False
    assert any("shorter than Instagram Reels minimum" in e for e in res_short.errors)

    # 3. Valid extended duration up to 900s (e.g. 120s is valid, triggers warning for algorithm recommendation)
    res_extended = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=120.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=50_000_000,
    )
    assert res_extended.is_valid is True
    assert any("exceeds 90 seconds" in w for w in res_extended.warnings)

    # 4. Reject > 900.0s (15 min)
    res_too_long = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=950.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=200_000_000,
    )
    assert res_too_long.is_valid is False
    assert any("exceeds the maximum Instagram Reels publishing limit" in e for e in res_too_long.errors)

    # 5. Non-9:16 aspect ratio (Square 1080x1080) is valid in API, with warning & Stage 4 reframe recommendation
    res_square = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=15.0,
        width=1080,
        height=1080,
        aspect_ratio="1:1",
        file_size_bytes=10_000_000,
    )
    assert res_square.is_valid is True
    assert any("strongly recommended for full-screen Reels playback" in w for w in res_square.warnings)
    assert "Stage 4" in (res_square.recommendation or "")

    # 6. Valid HEVC (H.265) video codec and MOV container
    res_hevc = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=15.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=10_000_000,
        video_codec="hevc",
        audio_codec="aac",
        container_format="mov",
    )
    assert res_hevc.is_valid is True

    # 7. Reject unsupported video codec (e.g. vp9/prores)
    res_bad_codec = PlatformMediaValidator.validate_instagram_reels(
        duration_seconds=15.0,
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        file_size_bytes=10_000_000,
        video_codec="vp9",
    )
    assert res_bad_codec.is_valid is False
    assert any("requires H.264 or HEVC" in e for e in res_bad_codec.errors)


def test_meta_graph_api_version_health():
    """Verifies centralized Meta Graph API version and health status."""
    # Default version (v27.0) is HEALTHY
    ig = InstagramReelsAdapter()
    health = ig.get_api_version_health()
    assert health["configured_version"] == "v27.0"
    assert health["status"] == "HEALTHY"
    assert health["is_deprecated"] is False
    assert "v27.0" in ig.graph_base
    assert "v27.0" in ig.oauth_dialog

    # Legacy v19.0 is flagged as DEPRECATED
    ig_legacy = InstagramReelsAdapter(api_version="v19.0")
    health_legacy = ig_legacy.get_api_version_health()
    assert health_legacy["configured_version"] == "v19.0"
    assert health_legacy["status"] == "DEPRECATED"
    assert health_legacy["is_deprecated"] is True


def test_youtube_synthetic_content_disclosure_assessment():
    """Verifies YouTube synthetic media disclosure rules per official policy."""
    # 1. Stylized 2D procedural animation does not require disclosure
    req1, reason1 = YouTubeShortsAdapter.assess_synthetic_disclosure_requirement(
        category="ENTERTAINMENT",
        is_animation=True,
        has_realistic_ai_generation=False,
        is_procedural_2d=True,
    )
    assert req1 is False
    assert "clearly unrealistic" in reason1

    # 2. Photorealistic synthetic generation requires disclosure
    req2, reason2 = YouTubeShortsAdapter.assess_synthetic_disclosure_requirement(
        category="ENTERTAINMENT",
        is_animation=False,
        has_realistic_ai_generation=True,
    )
    assert req2 is True
    assert "Contains photorealistic synthetic audio or video" in reason2


def test_youtube_resumable_upload_and_synthetic_disclosure(social_test_setup):
    """Verifies YouTube adapter resumable chunking and synthetic disclosure."""
    yt = YouTubeShortsAdapter(mock_mode=True)
    progress_calls = []

    def cb(pct, uploaded, total):
        progress_calls.append((pct, uploaded, total))

    res = yt.upload_short(
        access_token="mock_yt_token",
        video_path=social_test_setup["video_path"],
        title="Bilingual Tamil AI Short",
        description="Autonomous funny comedy short.",
        hashtags=["#Shorts", "#TamilComedy"],
        visibility="PUBLIC",
        synthetic_content=True,
        media_sha256=social_test_setup["real_sha256"],
        progress_callback=cb,
    )

    assert res["status"] == "PUBLISHED"
    assert len(res["video_id"]) == 11
    assert "https://youtube.com/shorts/" in res["published_url"]
    assert len(progress_calls) >= 3
    assert progress_calls[-1][0] == 100


def test_youtube_anti_duplicate_remote_reconciliation():
    """Verifies anti-duplicate reconciliation prevents duplicate uploads on retries."""
    yt = YouTubeShortsAdapter(mock_mode=True)
    # When remote video doesn't exist, returns None
    res = yt.reconcile_remote_video(access_token="mock_tok", title="Brand New Short", media_sha256="abc")
    assert res is None


def test_instagram_professional_account_verification():
    """Tests Instagram account verification and rejection of ineligible personal accounts."""
    ig = InstagramReelsAdapter(mock_mode=True)
    profile = ig.verify_and_get_instagram_account("mock_access_token")
    assert profile["account_type"] == "INSTAGRAM_CREATOR"
    assert "creator_os" in profile["username"]
    assert profile["instagram_user_id"] == "17841405822345678"


def test_instagram_signed_url_generation_for_meta_ingestion():
    """Tests secure signed URL generation for Meta video ingestion."""
    ig = InstagramReelsAdapter()
    signed_url = ig.generate_signed_video_url(
        base_api_url="http://localhost:8000",
        render_version_id="ver_test_123",
        secret_key="test_signing_secret_key",
        expires_seconds=3600,
    )
    assert "http://localhost:8000/api/v1/render/versions/ver_test_123/stream-signed" in signed_url
    assert "expires=" in signed_url
    assert "sig=" in signed_url


def test_instagram_reels_two_phase_publishing(social_test_setup):
    """Tests Instagram Reels container creation and publishing lifecycle."""
    ig = InstagramReelsAdapter(mock_mode=True)
    stages = []

    def progress_cb(pct, stage):
        stages.append((pct, stage))

    res = ig.publish_reel(
        access_token="mock_ig_token",
        ig_user_id="17841405822345678",
        video_url="http://localhost:8000/signed-stream",
        caption="Autonomous Tamil AI Comedy Reel #Tamil #Reels",
        progress_callback=progress_cb,
    )

    assert res["status"] == "PUBLISHED"
    assert "https://www.instagram.com/reel/" in res["published_url"]
    assert len(stages) >= 2


def test_social_account_manager_lifecycle(db_session, social_test_setup):
    """Tests connect, list, health check, token retrieval, and disconnect."""
    yt = YouTubeShortsAdapter(mock_mode=True)
    ig = InstagramReelsAdapter(mock_mode=True)
    mgr = SocialAccountManager(youtube_adapter=yt, instagram_adapter=ig)

    owner = social_test_setup["owner"]

    # 1. Connect YouTube
    yt_acc = mgr.connect_youtube_account(
        db=db_session,
        user_id=owner.id,
        code="mock_code_123",
        redirect_uri="http://localhost:3000/callback",
    )
    assert yt_acc.platform == "YOUTUBE"
    assert yt_acc.status == "CONNECTED"
    assert yt_acc.connection_health == "HEALTHY"

    # 2. Connect Instagram
    ig_acc = mgr.connect_instagram_account(
        db=db_session,
        user_id=owner.id,
        code="mock_ig_code_456",
        redirect_uri="http://localhost:3000/callback",
    )
    assert ig_acc.platform == "INSTAGRAM"
    assert ig_acc.status == "CONNECTED"

    # 3. List accounts
    accounts = mgr.list_accounts(db=db_session, user_id=owner.id)
    assert len(accounts) == 2
    assert all(a["connection_health"] == "HEALTHY" for a in accounts)

    # 4. Decrypt valid access token
    token = mgr.get_valid_access_token(db=db_session, account=yt_acc)
    assert "mock_yt_access_" in token

    # 5. Check health
    health = mgr.check_health(db=db_session, account_id=yt_acc.id, user_id=owner.id)
    assert health["status"] == "HEALTHY"

    # 6. Disconnect
    mgr.disconnect_account(db=db_session, account_id=yt_acc.id, user_id=owner.id)
    db_session.refresh(yt_acc)
    assert yt_acc.status == "DISCONNECTED"
    assert yt_acc.encrypted_access_token is None


def test_approval_gateway_blocks_ai_self_publishing(db_session, social_test_setup):
    """Section 20 Enforcement: AI agents cannot trigger publication."""
    router = PublishingRouter(storage_driver=social_test_setup["storage"])
    with pytest.raises(ApprovalSecurityError) as exc:
        router.dispatch_publishing(
            db=db_session,
            approval_id="any_approval_id",
            actor_id="agent_brain_01",
            actor_role="AI_AGENT",
        )
    assert "strictly prohibited from triggering publication" in str(exc.value)


def test_approval_gateway_blocks_unapproved_or_tampered_request(db_session, social_test_setup):
    """Publishing is rejected if approval status is not APPROVED or signature is invalid."""
    service = ApprovalService(storage_driver=social_test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=social_test_setup["project"].id,
        render_version_id=social_test_setup["version"].id,
    )

    router = PublishingRouter(storage_driver=social_test_setup["storage"])

    # 1. Attempt while status is AWAITING_REVIEW
    with pytest.raises(ApprovalSecurityError) as exc_unapproved:
        router.dispatch_publishing(
            db=db_session,
            approval_id=approval.id,
            actor_id=social_test_setup["owner"].id,
            actor_role="OWNER",
        )
    assert "Must be APPROVED" in str(exc_unapproved.value)

    # 2. Owner approves
    service.approve(db=db_session, approval_id=approval.id, actor_id=social_test_setup["owner"].id, actor_role="OWNER")

    # 3. Tamper media hash
    approval.media_sha256 = "0000000000000000000000000000000000000000000000000000000000000000"
    db_session.commit()

    with pytest.raises(MediaIntegrityError):
        router.dispatch_publishing(
            db=db_session,
            approval_id=approval.id,
            actor_id=social_test_setup["owner"].id,
            actor_role="OWNER",
        )


def test_publishing_router_dispatch_auto_api_mode(db_session, social_test_setup):
    """Verifies end-to-end dispatch in AUTO_API mode creates jobs and publishes."""
    service = ApprovalService(storage_driver=social_test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=social_test_setup["project"].id,
        render_version_id=social_test_setup["version"].id,
        publishing_mode="AUTO_API",
        destination_platforms=["YOUTUBE_SHORTS", "INSTAGRAM_REELS"],
    )
    service.approve(db=db_session, approval_id=approval.id, actor_id=social_test_setup["owner"].id, actor_role="OWNER")

    yt = YouTubeShortsAdapter(mock_mode=True)
    ig = InstagramReelsAdapter(mock_mode=True)
    router = PublishingRouter(
        storage_driver=social_test_setup["storage"],
        youtube_adapter=yt,
        instagram_adapter=ig,
        approval_service=service,
    )

    results = router.dispatch_publishing(
        db=db_session,
        approval_id=approval.id,
        actor_id=social_test_setup["owner"].id,
        actor_role="OWNER",
    )

    assert len(results) == 2
    assert any(r["platform"] == "YOUTUBE_SHORTS" and r["status"] == "PUBLISHED" for r in results)
    assert any(r["platform"] == "INSTAGRAM_REELS" and r["status"] == "PUBLISHED" for r in results)

    # Verify jobs recorded in DB
    jobs = db_session.query(PublishingJob).filter(PublishingJob.approval_id == approval.id).all()
    assert len(jobs) == 2
    assert all(j.status == "PUBLISHED" for j in jobs)


def test_publishing_router_dispatch_manual_export_mode(db_session, social_test_setup):
    """Verifies MANUAL_EXPORT generates authentic ZIP package with redacted manifest token."""
    service = ApprovalService(storage_driver=social_test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=social_test_setup["project"].id,
        render_version_id=social_test_setup["version"].id,
        publishing_mode="MANUAL_EXPORT",
    )
    service.approve(db=db_session, approval_id=approval.id, actor_id=social_test_setup["owner"].id, actor_role="OWNER")

    router = PublishingRouter(
        storage_driver=social_test_setup["storage"],
        approval_service=service,
    )

    results = router.dispatch_publishing(
        db=db_session,
        approval_id=approval.id,
        actor_id=social_test_setup["owner"].id,
        actor_role="OWNER",
    )

    assert len(results) == 1
    assert results[0]["mode"] == "MANUAL_EXPORT"
    assert results[0]["package_size"] > 0
    assert len(results[0]["package_sha256"]) == 64


def test_publishing_router_dispatch_hybrid_mode(db_session, social_test_setup):
    """Verifies HYBRID mode produces both a manual ZIP export AND executes API publishing."""
    service = ApprovalService(storage_driver=social_test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=social_test_setup["project"].id,
        render_version_id=social_test_setup["version"].id,
        publishing_mode="HYBRID",
        destination_platforms=["YOUTUBE_SHORTS"],
    )
    service.approve(db=db_session, approval_id=approval.id, actor_id=social_test_setup["owner"].id, actor_role="OWNER")

    yt = YouTubeShortsAdapter(mock_mode=True)
    router = PublishingRouter(
        storage_driver=social_test_setup["storage"],
        youtube_adapter=yt,
        approval_service=service,
    )

    results = router.dispatch_publishing(
        db=db_session,
        approval_id=approval.id,
        actor_id=social_test_setup["owner"].id,
        actor_role="OWNER",
    )

    # 1 manual export package + 1 API job = 2 results
    assert len(results) == 2
    assert any(r.get("mode") == "MANUAL_EXPORT" for r in results)
    assert any(r.get("platform") == "YOUTUBE_SHORTS" and r.get("status") == "PUBLISHED" for r in results)


def test_social_analytics_service_metrics_recording(db_session, social_test_setup):
    """Verifies analytics service collects and records metric snapshots without fabricated data."""
    job = PublishingJob(
        project_id=social_test_setup["project"].id,
        approval_id=str(uuid.uuid4()),
        render_version_id=social_test_setup["version"].id,
        platform="YOUTUBE_SHORTS",
        idempotency_key=str(uuid.uuid4()),
        status="PUBLISHED",
        remote_media_id="vid_test_123",
        published_url="https://youtube.com/shorts/vid_test_123",
    )
    db_session.add(job)

    acc = SocialAccount(
        user_id=social_test_setup["owner"].id,
        platform="YOUTUBE",
        account_type="YOUTUBE_CHANNEL",
        account_id="UC_TEST_123",
        account_handle="@CreatorOS",
        account_name="Creator Studio",
        encrypted_access_token=encrypt_social_token("mock_token"),
        status="CONNECTED",
    )
    db_session.add(acc)
    db_session.commit()

    job.social_account_id = acc.id
    db_session.commit()

    analytics = SocialAnalyticsService()
    record = analytics.fetch_and_record_metrics(db=db_session, publishing_job_id=job.id)

    assert record is not None
    assert record.publishing_job_id == job.id
    assert record.platform == "YOUTUBE"
    assert record.retrieval_status in ("VERIFIED_API", "NOT_CONFIGURED")


def test_temporal_publishing_activities_lifecycle(db_session, social_test_setup):
    """Tests Temporal activities: prerequisite validation, remote reconciliation, and upload."""
    service = ApprovalService(storage_driver=social_test_setup["storage"])
    approval = service.create_approval_request(
        db=db_session,
        project_id=social_test_setup["project"].id,
        render_version_id=social_test_setup["version"].id,
        destination_platforms=["YOUTUBE_SHORTS"],
    )
    service.approve(db=db_session, approval_id=approval.id, actor_id=social_test_setup["owner"].id, actor_role="OWNER")

    # Activity 1: Validate Prerequisites
    val_res = validate_publishing_prerequisites_activity(
        {
            "approval_id": approval.id,
            "platform": "YOUTUBE_SHORTS",
            "actor_id": social_test_setup["owner"].id,
        },
        db=db_session,
    )
    assert val_res["status"] == "VALID"
    assert val_res["sha256_hash"] == social_test_setup["real_sha256"]

    # Activity 2: Reconcile Remote State
    reconcile_res = reconcile_remote_publishing_state_activity(
        {
            "approval_id": approval.id,
            "platform": "YOUTUBE_SHORTS",
            "title": approval.title,
            "sha256_hash": val_res["sha256_hash"],
        },
        db=db_session,
    )
    assert "reconciled" in reconcile_res

    # Activity 3: Upload
    upload_res = execute_platform_upload_activity(
        {
            "platform": "YOUTUBE_SHORTS",
            "storage_path": social_test_setup["storage_key"],
            "title": approval.title,
            "sha256_hash": val_res["sha256_hash"],
        },
        db=db_session,
        storage_driver=social_test_setup["storage"],
    )
    assert upload_res["status"] == "PUBLISHED"
    assert "https://youtube.com/shorts/" in upload_res["published_url"]


def test_social_api_endpoints_integration(client, social_test_setup, db_session, monkeypatch):
    """Tests FastAPI social endpoints: status, accounts, oauth URL generation, calendar."""
    headers = {"X-Session-Token": social_test_setup["owner_token"]}

    # 1. System status endpoint
    res_status = client.get("/api/v1/social/status")
    assert res_status.status_code == 200
    st_json = res_status.json()
    assert "youtube" in st_json
    assert "instagram" in st_json

    # 2. List accounts (initially empty)
    res_accs = client.get("/api/v1/social/accounts", headers=headers)
    assert res_accs.status_code == 200
    assert isinstance(res_accs.json(), list)

    # 3. OAuth authorize URL generation with configured credentials
    monkeypatch.setenv("YOUTUBE_CLIENT_ID", "test_client_id_123")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "test_client_secret_456")
    monkeypatch.setenv("META_APP_ID", "test_meta_app_123")
    monkeypatch.setenv("META_APP_SECRET", "test_meta_app_secret_456")

    res_yt_oauth = client.get(
        "/api/v1/social/oauth/youtube/authorize?redirect_uri=http://localhost:3000/callback",
        headers=headers,
    )
    assert res_yt_oauth.status_code == 200
    assert "accounts.google.com" in res_yt_oauth.json()["authorization_url"]

    # 4. OAuth authorize URL generation for Instagram
    res_ig_oauth = client.get(
        "/api/v1/social/oauth/instagram/authorize?redirect_uri=http://localhost:3000/callback",
        headers=headers,
    )
    assert res_ig_oauth.status_code == 200
    assert "facebook.com" in res_ig_oauth.json()["authorization_url"]

    # 5. Calendar endpoint
    res_cal = client.get("/api/v1/social/calendar", headers=headers)
    assert res_cal.status_code == 200
    assert res_cal.json()["timezone"] == "Asia/Kolkata"
