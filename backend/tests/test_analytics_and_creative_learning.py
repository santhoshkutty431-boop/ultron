"""
CREATOR OS — Analytics, Unified Metrics, and Creative Learning Test Suite (Stage 8)
Covers:
  - Unified Analytics Engine normalization for YouTube Analytics v2 & Meta Graph API
  - Canonical metric mapping, units, and availability states
  - Creative Performance Intelligence & Hook Strength scoring
  - Strict correlation vs causation evidence labeling
  - Continuous Creative Learning: concept feedback, versioning, rollback
"""

import uuid
import pytest

from backend.app.db.models import (
    CreativeExperiment,
    CreativeGenome,
    Project,
    PublishingJob,
    SocialAccount,
    SocialAnalyticsRecord,
    User,
    utc_now,
)
from backend.app.modules.creative_genome.genome_manager import CreativeGenomeManager, GenomeProfile
from backend.app.modules.creative_learning.continuous_learning import ContinuousCreativeLearningEngine
from backend.app.modules.creative_learning.performance_intelligence import (
    CreativePerformanceIntelligence,
    EvidenceType,
)
from backend.app.modules.social.analytics import SocialAnalyticsService
from backend.app.modules.social.unified_analytics import (
    AvailabilityState,
    CanonicalMetricType,
    MetricUnit,
    UnifiedAnalyticsEngine,
)
from backend.app.modules.trends.trend_service import TrendIntelligenceService, TrendTopic


@pytest.fixture
def analytics_test_setup(db_session):
    owner = User(
        username=f"creator_{uuid.uuid4().hex[:6]}",
        hashed_password="hash",
        role="OWNER",
    )
    db_session.add(owner)
    db_session.commit()

    proj = Project(
        name="Stage 8 Analytics Project",
        owner_id=owner.id,
        project_type="ORIGINAL_CREATION",
        status="ACTIVE",
    )
    db_session.add(proj)
    db_session.commit()

    account = SocialAccount(
        user_id=owner.id,
        platform="YOUTUBE_SHORTS",
        account_type="YOUTUBE_CHANNEL",
        account_handle="@CreatorOSTest",
        account_name="Creator OS Studio",
        account_id="UC_TEST_CHAN",
        encrypted_access_token="enc_tok",
        status="CONNECTED",
    )
    db_session.add(account)
    db_session.commit()

    job = PublishingJob(
        project_id=proj.id,
        approval_id=str(uuid.uuid4()),
        render_version_id=str(uuid.uuid4()),
        idempotency_key=str(uuid.uuid4()),
        social_account_id=account.id,
        platform="YOUTUBE_SHORTS",
        status="PUBLISHED",
        remote_media_id="yt_vid_12345",
        published_url="https://youtube.com/shorts/yt_vid_12345",
        publishing_mode="AUTO_API",
    )
    db_session.add(job)
    db_session.commit()

    return {"owner": owner, "project": proj, "account": account, "job": job}


def test_unified_analytics_youtube_normalization():
    """Verifies YouTube Analytics v2 data normalizes to canonical schema accurately."""
    raw = {
        "views": 45000,
        "estimatedMinutesWatched": 1875.0,  # 1875 min = 112,500 sec
        "averageViewDuration": 25.0,
        "averageViewPercentage": 83.33,
        "likes": 3200,
        "comments": 410,
        "shares": 850,
        "subscribersGained": 120,
        "subscribersLost": 10,
    }

    snapshot = UnifiedAnalyticsEngine.normalize_youtube_metrics(
        raw_data=raw,
        video_id="yt_vid_abc",
        provenance="YOUTUBE_ANALYTICS_V2",
        is_configured=True,
    )

    assert snapshot.platform == "YOUTUBE_SHORTS"
    assert snapshot.views == 45000
    assert snapshot.watch_time_seconds == 112500.0
    assert snapshot.average_view_duration_seconds == 25.0
    assert snapshot.completion_rate_percent == 83.33
    assert snapshot.likes == 3200
    assert snapshot.comments == 410
    assert snapshot.shares == 850
    assert snapshot.subscribers_net == 110
    assert snapshot.engagement_rate > 0.09
    assert snapshot.availability_status == AvailabilityState.VERIFIED_API.value

    # Verify canonical metrics collection
    metric_names = [m.canonical_name for m in snapshot.metrics]
    assert CanonicalMetricType.VIEWS in metric_names
    assert CanonicalMetricType.WATCH_TIME_SECONDS in metric_names
    assert CanonicalMetricType.AVERAGE_VIEW_DURATION in metric_names
    assert CanonicalMetricType.COMPLETION_RATE in metric_names
    assert CanonicalMetricType.SUBSCRIBERS_NET in metric_names


def test_unified_analytics_instagram_normalization():
    """Verifies Meta Graph API Insights normalizes to canonical schema accurately."""
    raw_insights = [
        {"name": "plays", "values": [{"value": 65000}]},
        {"name": "impressions", "values": [{"value": 72000}]},
        {"name": "reach", "values": [{"value": 58000}]},
        {"name": "likes", "values": [{"value": 4800}]},
        {"name": "comments", "values": [{"value": 620}]},
        {"name": "shares", "values": [{"value": 1100}]},
        {"name": "saved", "values": [{"value": 950}]},
        {"name": "total_interactions", "values": [{"value": 7470}]},
    ]

    snapshot = UnifiedAnalyticsEngine.normalize_instagram_metrics(
        raw_insights=raw_insights,
        media_id="ig_reel_xyz",
        is_configured=True,
    )

    assert snapshot.platform == "INSTAGRAM_REELS"
    assert snapshot.views == 65000
    assert snapshot.reach == 58000
    assert snapshot.likes == 4800
    assert snapshot.comments == 620
    assert snapshot.shares == 1100
    assert snapshot.saves == 950
    assert snapshot.engagement_rate > 0.10
    assert snapshot.availability_status == AvailabilityState.VERIFIED_API.value


def test_social_analytics_service_mock_recording(db_session, analytics_test_setup):
    """Tests SocialAnalyticsService recording snapshot with mock adapter."""
    job = analytics_test_setup["job"]
    svc = SocialAnalyticsService(mock_mode=True)

    record = svc.fetch_and_record_metrics(db_session, job.id)
    assert record is not None
    assert record.views_count == 15420
    assert record.likes_count == 1280
    assert record.comments_count == 142
    assert record.retrieval_status == "VERIFIED_API"
    assert record.retention_rate_percent == 83.3

    # Retrieve unified media metrics
    snapshot = svc.get_unified_media_metrics(db_session, job.id)
    assert snapshot is not None
    assert snapshot.views == 15420
    assert snapshot.platform == "YOUTUBE_SHORTS"


def test_creative_performance_intelligence_evaluation(db_session, analytics_test_setup):
    """Tests CreativePerformanceIntelligence evaluating published video performance."""
    job = analytics_test_setup["job"]
    svc = SocialAnalyticsService(mock_mode=True)
    svc.fetch_and_record_metrics(db_session, job.id)

    intel = CreativePerformanceIntelligence(db_session)
    report = intel.evaluate_video_performance(
        publishing_job_id=job.id,
        creative_tags={"genre": "COMEDY", "pacing": "DYNAMIC", "hook_type": "SHOCK_QUESTION"},
    )

    assert report is not None
    assert report.views == 15420
    assert report.completion_rate_percent == 83.3
    assert report.hook_strength_score > 60.0
    assert len(report.insights) == 3

    # Verify observational correlation caveat
    for ins in report.insights:
        assert ins.evidence_type == EvidenceType.OBSERVATIONAL_CORRELATION
        assert "CORRELATION DISCLAIMER" in ins.causation_caveat
        assert ins.retention_impact == "HIGH_RETENTION"


def test_controlled_experiment_analysis(db_session, analytics_test_setup):
    """Tests controlled A/B experiment evaluation with EXPERIMENTAL_EVIDENCE labeling."""
    proj = analytics_test_setup["project"]
    genome_mgr = CreativeGenomeManager(db_session)

    exp = genome_mgr.record_experiment(
        project_id=proj.id,
        hypothesis="Dynamic opening cut increases 3-second hook retention",
        treatments={"variant_A": "Standard establishing shot", "variant_B": "Fast dynamic zoom"},
        winning_treatment="variant_B",
        owner_feedback="Variant B achieved 15% higher retention in first 5s",
    )

    intel = CreativePerformanceIntelligence(db_session)
    insight = intel.analyze_controlled_experiment(exp.id)

    assert insight is not None
    assert insight.evidence_type == EvidenceType.EXPERIMENTAL_EVIDENCE
    assert "EXPERIMENTAL RESULT" in insight.causation_caveat
    assert insight.sample_size == 2


def test_continuous_creative_learning_and_rollback(db_session, analytics_test_setup):
    """Verifies continuous learning from concept reviews, versioning, and rollback."""
    owner = analytics_test_setup["owner"]
    learning = ContinuousCreativeLearningEngine(db_session)

    # 1. Learn from concept review
    approved_concept = {"genre": "SciFi", "tropes": ["Talking robot sidekick", "Temporal paradox"]}
    rejected_concepts = [{"tropes": ["Bathroom humor", "Cheap jumpscares"]}]

    genome_v1 = learning.learn_from_concept_review(
        user_id=owner.id,
        approved_concept=approved_concept,
        rejected_concepts=rejected_concepts,
        owner_critique="Prefer smart sci-fi over low-effort comedy.",
    )

    assert "SciFi" in genome_v1.favorite_genres
    assert "Talking robot sidekick" in genome_v1.approved_tropes
    assert "Bathroom humor" in genome_v1.prohibited_tropes

    history = learning.get_version_history(owner.id)
    assert len(history) >= 1
    count_before = len(history)
    v1_number = history[-1].version_number

    # 2. Modify genome further (simulating a second update)
    approved_concept_2 = {"genre": "Cyberpunk", "tropes": ["Neon rain aesthetic"]}
    learning.learn_from_concept_review(
        user_id=owner.id,
        approved_concept=approved_concept_2,
        owner_critique="Added cyberpunk aesthetics",
    )
    history_after = learning.get_version_history(owner.id)
    assert len(history_after) == count_before + 1

    # 3. Rollback to v1
    rolled_back = learning.rollback_to_version(owner.id, v1_number)
    assert rolled_back is not None
    assert "Neon rain aesthetic" not in rolled_back.approved_tropes
    assert "Talking robot sidekick" in rolled_back.approved_tropes


def test_trend_intelligence_seeds_and_provenance(db_session):
    """Tests authorized trend intelligence discovery and metadata provenance."""
    trend_svc = TrendIntelligenceService(db_session)
    opportunities = trend_svc.discover_opportunities("ENTERTAINMENT")

    assert len(opportunities) >= 3
    recent = trend_svc.get_recent_trends("ENTERTAINMENT", limit=5)
    assert len(recent) >= 1
    assert recent[0].source_service in ("PUBLIC_TRENDS", "YOUTUBE_DATA_API")
    assert recent[0].category == "ENTERTAINMENT"
