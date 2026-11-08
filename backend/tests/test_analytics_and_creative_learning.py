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
    VideoPerformanceReport,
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
    assert recent[0].source_service in ("PUBLIC_TRENDS", "YOUTUBE_DATA_API", "AUTHORIZED_RSS_FEED", "VERIFIED_OFFLINE_SEEDS")
    assert recent[0].category == "ENTERTAINMENT"


def test_live_rss_trend_parsing_and_provenance(db_session, monkeypatch):
    """Tests live syndicated RSS feed trend parsing and strict provenance storage."""
    sample_rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>Daily Creator Trends</title>
        <item>
          <title>Global Cinema VFX Revolution</title>
          <description>Behind-the-scenes techniques transforming independent production.</description>
          <pubDate>Sun, 08 Nov 2026 06:00:00 GMT</pubDate>
          <link>https://example.com/trends/vfx</link>
        </item>
      </channel>
    </rss>"""

    class MockResponse:
        def read(self):
            return sample_rss_xml
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=3.0: MockResponse())

    trend_svc = TrendIntelligenceService(db_session)
    topics = trend_svc.fetch_live_trends_from_rss("https://example.com/feed.xml", category="ENTERTAINMENT")
    assert len(topics) == 1
    assert topics[0].topic_title == "Global Cinema VFX Revolution"
    assert topics[0].source_type.value == "AUTHORIZED_RSS_FEED"
    assert topics[0].raw_evidence["live_fetched"] is True

    # Test YouTube unconfigured response
    yt_topics, status = trend_svc.fetch_youtube_popular_trends()
    assert len(yt_topics) == 0
    assert "NOT_CONFIGURED" in status


def test_creative_improvement_proposals_and_version_comparison(db_session):
    """Tests empirical proposal generation and rigorous multi-version comparison."""
    learning_engine = ContinuousCreativeLearningEngine(db_session)
    user_id = "creator_empirical_test"

    # 1. Test empty reports handling
    empty_proposals = learning_engine.generate_improvement_proposals(user_id, [])
    assert len(empty_proposals) == 1
    assert empty_proposals[0]["category"] == "DATA_COLLECTION"

    # 2. Test generation from underperforming video reports
    low_perf_reports = [
        VideoPerformanceReport(
            project_id="proj_low_1",
            publishing_job_id="job_low_1",
            platform="YOUTUBE_SHORTS",
            views=1000,
            completion_rate_percent=42.0,  # below 60
            average_view_duration_seconds=12.0,
            engagement_rate=0.03,  # below 0.08
            hook_strength_score=52.0,  # below 65
            creative_tags={"pacing": "SLOW", "genre": "MYSTERY"},
        ),
        VideoPerformanceReport(
            project_id="proj_low_2",
            publishing_job_id="job_low_2",
            platform="YOUTUBE_SHORTS",
            views=1200,
            completion_rate_percent=48.0,
            average_view_duration_seconds=14.0,
            engagement_rate=0.04,
            hook_strength_score=58.0,
            creative_tags={"pacing": "SLOW", "genre": "MYSTERY"},
        ),
    ]

    proposals = learning_engine.generate_improvement_proposals(user_id, low_perf_reports)
    assert len(proposals) == 3
    categories = [p["category"] for p in proposals]
    assert "HOOK_ACCELERATION" in categories
    assert "PACING_ENHANCEMENT" in categories
    assert "ENGAGEMENT_HOOK" in categories
    for p in proposals:
        assert p["evidence_type"] == "OBSERVATIONAL_CORRELATION"

    # 3. Test comparing version A vs improved version B
    high_perf_reports = [
        VideoPerformanceReport(
            project_id="proj_high_1",
            publishing_job_id="job_high_1",
            platform="YOUTUBE_SHORTS",
            views=5000,
            completion_rate_percent=78.0,
            average_view_duration_seconds=24.0,
            engagement_rate=0.12,
            hook_strength_score=85.0,
            creative_tags={"pacing": "FAST", "genre": "MYSTERY"},
        ),
        VideoPerformanceReport(
            project_id="proj_high_2",
            publishing_job_id="job_high_2",
            platform="YOUTUBE_SHORTS",
            views=6200,
            completion_rate_percent=82.0,
            average_view_duration_seconds=26.0,
            engagement_rate=0.14,
            hook_strength_score=90.0,
            creative_tags={"pacing": "FAST", "genre": "MYSTERY"},
        ),
    ]

    comparison = learning_engine.compare_version_performance(
        user_id=user_id,
        version_a="v1.0.0",
        version_b="v1.1.0",
        reports_v_a=low_perf_reports,
        reports_v_b=high_perf_reports,
    )

    assert comparison["recommendation"] == "MAINTAIN_VERSION_v1.1.0"
    assert comparison["version_b"]["metrics"]["avg_completion"] == 80.0
    assert comparison["version_a"]["metrics"]["avg_completion"] == 45.0
    assert "OBSERVATIONAL_CORRELATION" in comparison["disclaimer"]


