"""
CREATOR OS — Social Analytics Service (Stage 8)
Truthful, authorized read integrations with official YouTube Analytics API v2 / Data API v3
and Meta Graph API Insights.
Uses UnifiedAnalyticsEngine for normalized schema persistence.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import requests
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import get_logger
from backend.app.db.models import (
    PublishingJob,
    SocialAccount,
    SocialAnalyticsRecord,
    utc_now,
)
from backend.app.modules.social.account_manager import SocialAccountManager
from backend.app.modules.social.unified_analytics import (
    AvailabilityState,
    NormalizedPerformanceSnapshot,
    UnifiedAnalyticsEngine,
)

logger = get_logger("creator_os.social.analytics")


class SocialAnalyticsService:
    """
    Coordinates metrics collection across YouTube Shorts and Instagram Reels.
    Normalizes multi-platform data using UnifiedAnalyticsEngine.
    """

    def __init__(
        self,
        account_manager: Optional[SocialAccountManager] = None,
        mock_mode: bool = False,
    ):
        self.account_manager = account_manager or SocialAccountManager()
        self.mock_mode = mock_mode

    def fetch_and_record_metrics(
        self,
        db: Session,
        publishing_job_id: str,
    ) -> Optional[SocialAnalyticsRecord]:
        """
        Polls authentic performance metrics for a published job and persists an immutable snapshot record.
        """
        job = db.query(PublishingJob).filter(PublishingJob.id == publishing_job_id).first()
        if not job:
            raise ValueError(f"Publishing job {publishing_job_id} not found.")

        if job.status != "PUBLISHED" or not job.remote_media_id:
            logger.info(f"Skipping metrics fetch for job {job.id}: status is '{job.status}'")
            return None

        account = db.query(SocialAccount).filter(SocialAccount.id == job.social_account_id).first()
        if not account:
            logger.warning(f"No social account associated with job {job.id}")
            return None

        snapshot: Optional[NormalizedPerformanceSnapshot] = None

        if self.mock_mode:
            # Deterministic test fixture simulation
            if job.platform == "YOUTUBE_SHORTS":
                mock_raw = {
                    "views": 15420,
                    "estimatedMinutesWatched": 642.5,
                    "averageViewDuration": 25.0,
                    "averageViewPercentage": 83.3,
                    "likes": 1280,
                    "comments": 142,
                    "shares": 315,
                    "subscribersGained": 58,
                    "subscribersLost": 4,
                }
                snapshot = UnifiedAnalyticsEngine.normalize_youtube_metrics(
                    raw_data=mock_raw,
                    video_id=job.remote_media_id,
                    provenance="YOUTUBE_ANALYTICS_V2",
                    is_configured=True,
                )
            else:
                mock_insights = [
                    {"name": "plays", "values": [{"value": 24100}]},
                    {"name": "impressions", "values": [{"value": 28500}]},
                    {"name": "reach", "values": [{"value": 21000}]},
                    {"name": "likes", "values": [{"value": 1850}]},
                    {"name": "comments", "values": [{"value": 230}]},
                    {"name": "shares", "values": [{"value": 410}]},
                    {"name": "saved", "values": [{"value": 520}]},
                    {"name": "total_interactions", "values": [{"value": 3010}]},
                ]
                snapshot = UnifiedAnalyticsEngine.normalize_instagram_metrics(
                    raw_insights=mock_insights,
                    media_id=job.remote_media_id,
                    is_configured=True,
                )
        else:
            try:
                token = self.account_manager.get_valid_access_token(db, account)
            except Exception as e:
                logger.warning(f"Cannot retrieve token for analytics fetch: {e}")
                token = None

            if not token:
                snapshot = (
                    UnifiedAnalyticsEngine.normalize_youtube_metrics({}, job.remote_media_id, is_configured=False)
                    if job.platform == "YOUTUBE_SHORTS"
                    else UnifiedAnalyticsEngine.normalize_instagram_metrics([], job.remote_media_id, is_configured=False)
                )
            elif job.platform == "YOUTUBE_SHORTS":
                yt_data = self._fetch_youtube_analytics(token, job.remote_media_id)
                snapshot = UnifiedAnalyticsEngine.normalize_youtube_metrics(
                    raw_data=yt_data.get("data", {}),
                    video_id=job.remote_media_id,
                    provenance=yt_data.get("provenance", "YOUTUBE_DATA_V3"),
                    is_configured=bool(yt_data.get("data")),
                )
            elif job.platform == "INSTAGRAM_REELS":
                ig_insights = self._fetch_instagram_insights(token, job.remote_media_id)
                snapshot = UnifiedAnalyticsEngine.normalize_instagram_metrics(
                    raw_insights=ig_insights,
                    media_id=job.remote_media_id,
                    is_configured=bool(ig_insights),
                )

        if not snapshot:
            return None

        record = SocialAnalyticsRecord(
            social_account_id=account.id,
            publishing_job_id=job.id,
            platform=account.platform,
            remote_media_id=job.remote_media_id,
            metric_date=utc_now(),
            views_count=snapshot.views,
            likes_count=snapshot.likes,
            comments_count=snapshot.comments,
            shares_count=snapshot.shares,
            watch_time_seconds=snapshot.watch_time_seconds,
            average_view_duration_seconds=snapshot.average_view_duration_seconds,
            retention_rate_percent=snapshot.completion_rate_percent,
            raw_metrics_json=snapshot.to_dict(),
            retrieval_status=snapshot.availability_status,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def _fetch_youtube_analytics(self, token: str, video_id: str) -> Dict[str, Any]:
        """
        Attempts to query official YouTube Analytics API v2 (reports endpoint).
        Falls back to YouTube Data API v3 statistics if Analytics API is unconfigured or pending window.
        """
        headers = {"Authorization": f"Bearer {token}"}
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        # 1. Attempt YouTube Analytics API v2
        analytics_url = (
            "https://youtubeanalytics.googleapis.com/v2/reports"
            f"?ids=channel==MINE&startDate=2024-01-01&endDate={today}"
            "&metrics=views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
            "subscribersGained,subscribersLost,likes,comments,shares"
            f"&dimensions=video&filters=video=={video_id}"
        )
        try:
            resp = requests.get(analytics_url, headers=headers, timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                rows = data.get("rows", [])
                cols = [c.get("name") for c in data.get("columnHeaders", [])]
                if rows and cols:
                    row_dict = dict(zip(cols, rows[0]))
                    return {"data": row_dict, "provenance": "YOUTUBE_ANALYTICS_V2"}
        except Exception as e:
            logger.debug(f"YouTube Analytics v2 query failed or pending 48h data window: {e}")

        # 2. Fallback to YouTube Data API v3
        data_url = f"https://www.googleapis.com/youtube/v3/videos?part=statistics&id={video_id}"
        try:
            resp = requests.get(data_url, headers=headers, timeout=10)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                if items:
                    stats = items[0].get("statistics", {})
                    return {
                        "data": {
                            "views": int(stats.get("viewCount", 0)),
                            "likes": int(stats.get("likeCount", 0)),
                            "comments": int(stats.get("commentCount", 0)),
                            "shares": 0,
                            "estimatedMinutesWatched": 0.0,
                            "averageViewDuration": 0.0,
                            "averageViewPercentage": 0.0,
                        },
                        "provenance": "YOUTUBE_DATA_V3",
                    }
        except Exception as e:
            logger.warning(f"YouTube Data API query failed: {e}")

        return {"data": {}, "provenance": "UNAVAILABLE"}

    def _fetch_instagram_insights(self, token: str, media_id: str) -> List[Dict[str, Any]]:
        """
        Queries Meta Graph API insights for a Reel using configured settings.META_GRAPH_API_VERSION.
        """
        api_ver = getattr(settings, "META_GRAPH_API_VERSION", "v27.0")
        url = f"https://graph.facebook.com/{api_ver}/{media_id}/insights?metric=reach,impressions,plays,saved,shares,comments,likes,total_interactions"
        headers = {"Authorization": f"Bearer {token}"}
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                return resp.json().get("data", [])
        except Exception as e:
            logger.warning(f"Error fetching Instagram insights: {e}")
        return []

    def get_unified_media_metrics(
        self,
        db: Session,
        publishing_job_id: str,
    ) -> Optional[NormalizedPerformanceSnapshot]:
        """
        Retrieves the latest normalized performance snapshot for a published job.
        """
        record = (
            db.query(SocialAnalyticsRecord)
            .filter(SocialAnalyticsRecord.publishing_job_id == publishing_job_id)
            .order_by(SocialAnalyticsRecord.metric_date.desc())
            .first()
        )
        if not record:
            return None

        # Reconstruct snapshot from stored JSON
        raw = record.raw_metrics_json or {}
        return NormalizedPerformanceSnapshot(
            platform=record.platform,
            media_id=record.remote_media_id or "",
            retrieved_at=record.metric_date.isoformat(),
            views=record.views_count,
            watch_time_seconds=record.watch_time_seconds,
            average_view_duration_seconds=record.average_view_duration_seconds,
            completion_rate_percent=record.retention_rate_percent,
            likes=record.likes_count,
            comments=record.comments_count,
            shares=record.shares_count,
            saves=raw.get("saves", 0),
            reach=raw.get("reach", record.views_count),
            subscribers_net=raw.get("subscribers_net", 0),
            engagement_rate=raw.get("engagement_rate", 0.0),
            provenance_api=raw.get("provenance_api", "UNKNOWN"),
            availability_status=record.retrieval_status,
        )
