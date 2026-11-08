"""
CREATOR OS — Production Cost Intelligence and Hybrid Device Sync Tests (Stage 8)
Covers:
  - Financial expenditure tracking across AI models, rendering, and storage
  - Pre-execution budget caps and hard stops
  - Cost aggregation summaries
  - PC + Cloud hybrid device synchronization and offline reconciliation
"""

import uuid
import pytest
from datetime import datetime, timezone, timedelta

from backend.app.db.models import ApprovalRequest, Device, Project, PublishingJob, User, utc_now
from backend.app.modules.cost_router.cost_dashboard import ProductionCostIntelligence
from backend.app.modules.creative_genome.genome_manager import CreativeGenomeManager, GenomeProfile
from backend.app.modules.sync.device_sync import HybridDeviceSyncManager


@pytest.fixture
def cost_sync_setup(db_session):
    owner = User(
        username=f"cost_owner_{uuid.uuid4().hex[:6]}",
        hashed_password="hash",
        role="OWNER",
    )
    db_session.add(owner)
    db_session.commit()

    proj = Project(
        name="Cost & Sync Test Project",
        owner_id=owner.id,
        project_type="ORIGINAL_CREATION",
        status="ACTIVE",
    )
    db_session.add(proj)
    db_session.commit()

    # Configure genome with strict $2.50 per-video budget
    genome_mgr = CreativeGenomeManager(db_session)
    prof = GenomeProfile(
        spending_limits={"max_cost_per_video_usd": 2.50, "max_monthly_budget_usd": 50.0}
    )
    genome_mgr.get_or_create_genome(owner.id, default_profile=prof)

    return {"owner": owner, "project": proj}


def test_production_cost_recording_and_budget_hard_stop(db_session, cost_sync_setup):
    """Verifies expenditure tracking and pre-execution budget hard stops."""
    proj = cost_sync_setup["project"]
    cost_intel = ProductionCostIntelligence(db_session)

    # 1. Record an initial LLM generation cost ($0.50)
    cost_intel.record_expenditure(
        project_id=proj.id,
        task_type="TEXT_LLM",
        provider="openai",
        model_name="gpt-4o-mini",
        units_used=2500,
        cost_usd=0.50,
    )

    # 2. Check budget headroom for an inexpensive task ($0.80) -> total $1.30 <= $2.50 limit -> ALLOWED
    allowed, reason = cost_intel.check_pre_execution_budget(proj.id, estimated_cost_usd=0.80)
    assert allowed is True
    assert "within limit" in reason

    # 3. Check budget headroom for an expensive task ($2.20) -> total $2.70 > $2.50 limit -> BLOCKED
    blocked, reason_blocked = cost_intel.check_pre_execution_budget(proj.id, estimated_cost_usd=2.20)
    assert blocked is False
    assert "Budget cap exceeded" in reason_blocked
    assert "$2.7000 USD" in reason_blocked


def test_cost_summary_aggregation(db_session, cost_sync_setup):
    """Verifies expenditure summary grouped by task type and provider."""
    proj = cost_sync_setup["project"]
    cost_intel = ProductionCostIntelligence(db_session)

    cost_intel.record_expenditure(proj.id, "TEXT_LLM", "openai", "gpt-4o-mini", 5000, 0.75)
    cost_intel.record_expenditure(proj.id, "TTS_VOICE", "elevenlabs", "multilingual-v2", 1000, 0.40)
    cost_intel.record_expenditure(proj.id, "RENDERING", "local_ffmpeg", "h264_nvenc", 60, 0.10)

    summary = cost_intel.get_cost_summary(proj.id)
    assert summary.total_cost_usd == pytest.approx(1.25, abs=0.01)
    assert summary.by_task_type["TEXT_LLM"] == pytest.approx(0.75, abs=0.01)
    assert summary.by_task_type["TTS_VOICE"] == pytest.approx(0.40, abs=0.01)
    assert summary.by_provider["openai"] == pytest.approx(0.75, abs=0.01)
    assert summary.record_count >= 3


def test_hybrid_device_sync_heartbeat_and_reconciliation(db_session, cost_sync_setup):
    """Tests PC workstation heartbeat registration and offline event reconciliation."""
    owner = cost_sync_setup["owner"]
    proj = cost_sync_setup["project"]
    sync_mgr = HybridDeviceSyncManager(db_session)

    dev_id = f"pc_rig_{uuid.uuid4().hex[:8]}"

    # 1. Heartbeat
    device = sync_mgr.record_heartbeat(
        device_id=dev_id,
        user_id=owner.id,
        system_info={"device_name": "Studio RTX 4090 Workstation"},
    )
    assert device.id == dev_id
    assert device.is_revoked is False
    assert device.last_heartbeat is not None
    assert device.device_type == "PC_WORKSTATION"

    # 2. Simulate cloud publishing while PC is disconnected
    job = PublishingJob(
        project_id=proj.id,
        approval_id=str(uuid.uuid4()),
        render_version_id=str(uuid.uuid4()),
        idempotency_key=str(uuid.uuid4()),
        platform="YOUTUBE_SHORTS",
        status="PUBLISHED",
        remote_media_id="yt_cloud_published_99",
        published_url="https://youtube.com/shorts/yt_cloud_published_99",
        updated_at=utc_now(),
    )
    db_session.add(job)

    # 3. Simulate pending approval created in cloud
    app_req = ApprovalRequest(
        project_id=proj.id,
        render_version_id=str(uuid.uuid4()),
        media_sha256="abc123sha256",
        title="Offline Pending Short",
        destination_platforms=["YOUTUBE_SHORTS"],
        status="PENDING_APPROVAL",
        created_at=utc_now(),
    )
    db_session.add(app_req)
    db_session.commit()

    # 4. PC Reconnection reconciliation
    one_hour_ago = utc_now() - timedelta(hours=1)
    report = sync_mgr.reconcile_on_reconnect(device_id=dev_id, since_timestamp=one_hour_ago)

    assert report.sync_status == "SYNCHRONIZED"
    assert len(report.offline_published_jobs) >= 1
    assert any(j["job_id"] == job.id for j in report.offline_published_jobs)
    assert len(report.pending_local_actions) >= 1
    assert any(a["request_id"] == app_req.id for a in report.pending_local_actions)
