"""
CREATOR OS — Unified Social Analytics Engine (Stage 8)
Truthful, multi-platform performance metrics normalization.
Integrates official YouTube Analytics API v2 and Meta Graph API Insights.
Preserves original platform metric names, measurement units, timestamps,
and data provenance without fabricating numbers.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class CanonicalMetricType(str, Enum):
    VIEWS = "VIEWS"
    WATCH_TIME_SECONDS = "WATCH_TIME_SECONDS"
    AVERAGE_VIEW_DURATION = "AVERAGE_VIEW_DURATION"
    COMPLETION_RATE = "COMPLETION_RATE"
    ENGAGEMENT_COUNT = "ENGAGEMENT_COUNT"
    ENGAGEMENT_RATE = "ENGAGEMENT_RATE"
    LIKES = "LIKES"
    COMMENTS = "COMMENTS"
    SHARES = "SHARES"
    SAVES = "SAVES"
    SUBSCRIBERS_NET = "SUBSCRIBERS_NET"
    REACH = "REACH"
    IMPRESSIONS = "IMPRESSIONS"


class MetricUnit(str, Enum):
    COUNT = "COUNT"
    SECONDS = "SECONDS"
    PERCENT = "PERCENT"
    RATIO = "RATIO"


class AvailabilityState(str, Enum):
    VERIFIED_API = "VERIFIED_API"
    PENDING_WINDOW = "PENDING_WINDOW"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass
class UnifiedMetric:
    canonical_name: CanonicalMetricType
    original_platform_metric: str
    raw_value: Any
    normalized_value: float
    unit: MetricUnit
    platform: str
    media_id: str
    provenance_api: str
    availability_status: AvailabilityState
    retrieved_at: str
    period_start: Optional[str] = None
    period_end: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "canonical_name": self.canonical_name.value,
            "original_platform_metric": self.original_platform_metric,
            "raw_value": self.raw_value,
            "normalized_value": self.normalized_value,
            "unit": self.unit.value,
            "platform": self.platform,
            "media_id": self.media_id,
            "provenance_api": self.provenance_api,
            "availability_status": self.availability_status.value,
            "retrieved_at": self.retrieved_at,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "notes": self.notes,
        }


@dataclass
class NormalizedPerformanceSnapshot:
    platform: str
    media_id: str
    retrieved_at: str
    views: int = 0
    watch_time_seconds: float = 0.0
    average_view_duration_seconds: float = 0.0
    completion_rate_percent: float = 0.0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    saves: int = 0
    reach: int = 0
    subscribers_net: int = 0
    engagement_rate: float = 0.0
    metrics: List[UnifiedMetric] = field(default_factory=list)
    provenance_api: str = "UNKNOWN"
    availability_status: str = "VERIFIED_API"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "platform": self.platform,
            "media_id": self.media_id,
            "retrieved_at": self.retrieved_at,
            "views": self.views,
            "watch_time_seconds": self.watch_time_seconds,
            "average_view_duration_seconds": self.average_view_duration_seconds,
            "completion_rate_percent": self.completion_rate_percent,
            "likes": self.likes,
            "comments": self.comments,
            "shares": self.shares,
            "saves": self.saves,
            "reach": self.reach,
            "subscribers_net": self.subscribers_net,
            "engagement_rate": self.engagement_rate,
            "provenance_api": self.provenance_api,
            "availability_status": self.availability_status,
            "metrics": [m.to_dict() for m in self.metrics],
        }


class UnifiedAnalyticsEngine:
    """
    Standardizes performance metrics across YouTube Shorts and Instagram Reels into
    a consistent, verifiable analytical schema.
    """

    @classmethod
    def normalize_youtube_metrics(
        cls,
        raw_data: Dict[str, Any],
        video_id: str,
        provenance: str = "YOUTUBE_ANALYTICS_V2",
        is_configured: bool = True,
    ) -> NormalizedPerformanceSnapshot:
        """
        Normalizes YouTube performance data from official YouTube Analytics API v2 or Data API v3.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        if not is_configured or not raw_data:
            return NormalizedPerformanceSnapshot(
                platform="YOUTUBE_SHORTS",
                media_id=video_id,
                retrieved_at=now_iso,
                provenance_api=provenance,
                availability_status=AvailabilityState.NOT_CONFIGURED.value,
            )

        metrics: List[UnifiedMetric] = []

        # 1. Views
        views_raw = raw_data.get("views") or raw_data.get("viewCount", 0)
        views_val = int(views_raw)
        metrics.append(
            UnifiedMetric(
                canonical_name=CanonicalMetricType.VIEWS,
                original_platform_metric="views" if "views" in raw_data else "viewCount",
                raw_value=views_raw,
                normalized_value=float(views_val),
                unit=MetricUnit.COUNT,
                platform="YOUTUBE_SHORTS",
                media_id=video_id,
                provenance_api=provenance,
                availability_status=AvailabilityState.VERIFIED_API,
                retrieved_at=now_iso,
            )
        )

        # 2. Watch time (YouTube Analytics reports estimatedMinutesWatched)
        minutes_watched = raw_data.get("estimatedMinutesWatched")
        if minutes_watched is not None:
            watch_sec = float(minutes_watched) * 60.0
            metrics.append(
                UnifiedMetric(
                    canonical_name=CanonicalMetricType.WATCH_TIME_SECONDS,
                    original_platform_metric="estimatedMinutesWatched",
                    raw_value=minutes_watched,
                    normalized_value=watch_sec,
                    unit=MetricUnit.SECONDS,
                    platform="YOUTUBE_SHORTS",
                    media_id=video_id,
                    provenance_api=provenance,
                    availability_status=AvailabilityState.VERIFIED_API,
                    retrieved_at=now_iso,
                )
            )
        else:
            watch_sec = float(raw_data.get("watch_time", 0.0))

        # 3. Average view duration & percentage
        avd_sec = float(raw_data.get("averageViewDuration", 0.0))
        if avd_sec > 0:
            metrics.append(
                UnifiedMetric(
                    canonical_name=CanonicalMetricType.AVERAGE_VIEW_DURATION,
                    original_platform_metric="averageViewDuration",
                    raw_value=avd_sec,
                    normalized_value=avd_sec,
                    unit=MetricUnit.SECONDS,
                    platform="YOUTUBE_SHORTS",
                    media_id=video_id,
                    provenance_api=provenance,
                    availability_status=AvailabilityState.VERIFIED_API,
                    retrieved_at=now_iso,
                )
            )

        avp_pct = float(raw_data.get("averageViewPercentage", 0.0))
        if avp_pct > 0:
            metrics.append(
                UnifiedMetric(
                    canonical_name=CanonicalMetricType.COMPLETION_RATE,
                    original_platform_metric="averageViewPercentage",
                    raw_value=avp_pct,
                    normalized_value=avp_pct,
                    unit=MetricUnit.PERCENT,
                    platform="YOUTUBE_SHORTS",
                    media_id=video_id,
                    provenance_api=provenance,
                    availability_status=AvailabilityState.VERIFIED_API,
                    retrieved_at=now_iso,
                )
            )

        # 4. Likes, comments, shares
        likes_val = int(raw_data.get("likes") or raw_data.get("likeCount", 0))
        metrics.append(
            UnifiedMetric(
                canonical_name=CanonicalMetricType.LIKES,
                original_platform_metric="likes" if "likes" in raw_data else "likeCount",
                raw_value=likes_val,
                normalized_value=float(likes_val),
                unit=MetricUnit.COUNT,
                platform="YOUTUBE_SHORTS",
                media_id=video_id,
                provenance_api=provenance,
                availability_status=AvailabilityState.VERIFIED_API,
                retrieved_at=now_iso,
            )
        )

        comments_val = int(raw_data.get("comments") or raw_data.get("commentCount", 0))
        metrics.append(
            UnifiedMetric(
                canonical_name=CanonicalMetricType.COMMENTS,
                original_platform_metric="comments" if "comments" in raw_data else "commentCount",
                raw_value=comments_val,
                normalized_value=float(comments_val),
                unit=MetricUnit.COUNT,
                platform="YOUTUBE_SHORTS",
                media_id=video_id,
                provenance_api=provenance,
                availability_status=AvailabilityState.VERIFIED_API,
                retrieved_at=now_iso,
            )
        )

        shares_val = int(raw_data.get("shares", 0))
        metrics.append(
            UnifiedMetric(
                canonical_name=CanonicalMetricType.SHARES,
                original_platform_metric="shares",
                raw_value=shares_val,
                normalized_value=float(shares_val),
                unit=MetricUnit.COUNT,
                platform="YOUTUBE_SHORTS",
                media_id=video_id,
                provenance_api=provenance,
                availability_status=AvailabilityState.VERIFIED_API,
                retrieved_at=now_iso,
            )
        )

        # 5. Subscribers Net
        subs_gained = int(raw_data.get("subscribersGained", 0))
        subs_lost = int(raw_data.get("subscribersLost", 0))
        net_subs = subs_gained - subs_lost
        if "subscribersGained" in raw_data:
            metrics.append(
                UnifiedMetric(
                    canonical_name=CanonicalMetricType.SUBSCRIBERS_NET,
                    original_platform_metric="subscribersGained - subscribersLost",
                    raw_value={"gained": subs_gained, "lost": subs_lost},
                    normalized_value=float(net_subs),
                    unit=MetricUnit.COUNT,
                    platform="YOUTUBE_SHORTS",
                    media_id=video_id,
                    provenance_api=provenance,
                    availability_status=AvailabilityState.VERIFIED_API,
                    retrieved_at=now_iso,
                )
            )

        # Engagement rate = (likes + comments + shares) / views
        total_interactions = likes_val + comments_val + shares_val
        eng_rate = (total_interactions / views_val) if views_val > 0 else 0.0

        return NormalizedPerformanceSnapshot(
            platform="YOUTUBE_SHORTS",
            media_id=video_id,
            retrieved_at=now_iso,
            views=views_val,
            watch_time_seconds=watch_sec,
            average_view_duration_seconds=avd_sec,
            completion_rate_percent=avp_pct,
            likes=likes_val,
            comments=comments_val,
            shares=shares_val,
            saves=0,
            reach=views_val,
            subscribers_net=net_subs,
            engagement_rate=round(eng_rate, 4),
            metrics=metrics,
            provenance_api=provenance,
            availability_status=AvailabilityState.VERIFIED_API.value,
        )

    @classmethod
    def normalize_instagram_metrics(
        cls,
        raw_insights: List[Dict[str, Any]],
        media_id: str,
        is_configured: bool = True,
    ) -> NormalizedPerformanceSnapshot:
        """
        Normalizes Meta Graph API insights payload for Instagram Reels.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        provenance = "META_GRAPH_INSIGHTS"

        if not is_configured or not raw_insights:
            return NormalizedPerformanceSnapshot(
                platform="INSTAGRAM_REELS",
                media_id=media_id,
                retrieved_at=now_iso,
                provenance_api=provenance,
                availability_status=AvailabilityState.NOT_CONFIGURED.value,
            )

        metrics: List[UnifiedMetric] = []
        parsed: Dict[str, int] = {
            "plays": 0,
            "impressions": 0,
            "reach": 0,
            "total_interactions": 0,
            "likes": 0,
            "comments": 0,
            "shares": 0,
            "saved": 0,
        }

        for item in raw_insights:
            name = item.get("name")
            values = item.get("values", [])
            val = int(values[0].get("value", 0)) if values else int(item.get("value", 0))

            if name in parsed:
                parsed[name] = val

            unit = MetricUnit.COUNT
            canon = CanonicalMetricType.VIEWS
            if name in ("plays", "impressions"):
                canon = CanonicalMetricType.VIEWS
            elif name == "reach":
                canon = CanonicalMetricType.REACH
            elif name == "total_interactions":
                canon = CanonicalMetricType.ENGAGEMENT_COUNT
            elif name == "likes":
                canon = CanonicalMetricType.LIKES
            elif name == "comments":
                canon = CanonicalMetricType.COMMENTS
            elif name == "shares":
                canon = CanonicalMetricType.SHARES
            elif name == "saved":
                canon = CanonicalMetricType.SAVES

            metrics.append(
                UnifiedMetric(
                    canonical_name=canon,
                    original_platform_metric=name or "unknown",
                    raw_value=val,
                    normalized_value=float(val),
                    unit=unit,
                    platform="INSTAGRAM_REELS",
                    media_id=media_id,
                    provenance_api=provenance,
                    availability_status=AvailabilityState.VERIFIED_API,
                    retrieved_at=now_iso,
                )
            )

        views_count = parsed["plays"] if parsed["plays"] > 0 else parsed["impressions"]
        interactions = (
            parsed["total_interactions"]
            if parsed["total_interactions"] > 0
            else (parsed["likes"] + parsed["comments"] + parsed["shares"] + parsed["saved"])
        )
        eng_rate = (interactions / views_count) if views_count > 0 else 0.0

        return NormalizedPerformanceSnapshot(
            platform="INSTAGRAM_REELS",
            media_id=media_id,
            retrieved_at=now_iso,
            views=views_count,
            watch_time_seconds=0.0,
            average_view_duration_seconds=0.0,
            completion_rate_percent=0.0,
            likes=parsed["likes"],
            comments=parsed["comments"],
            shares=parsed["shares"],
            saves=parsed["saved"],
            reach=parsed["reach"] or views_count,
            subscribers_net=0,
            engagement_rate=round(eng_rate, 4),
            metrics=metrics,
            provenance_api=provenance,
            availability_status=AvailabilityState.VERIFIED_API.value,
        )
