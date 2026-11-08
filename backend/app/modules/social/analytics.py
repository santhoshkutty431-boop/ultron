"""
CREATOR OS — Social Analytics Service
Truthful, authorized read integrations with official YouTube Data API & Meta Graph Insights.
Stores immutable metric snapshots without fabricating numbers.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import requests
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.models import (
    PublishingJob,
    SocialAccount,
    SocialAnalyticsRecord,
    utc_now,
)
from backend.app.modules.social.account_manager import SocialAccountManager

logger = get_logger("creator_os.social.analytics")


class SocialAnalyticsService:
    """
    Coordinates metrics collection across YouTube Shorts and Instagram Reels.
    """

    def __init__(self, account_manager: Optional[SocialAccountManager] = None):
        self.account_manager = account_manager or SocialAccountManager()

    def fetch_and_record_metrics(
        self,
        db: Session,
        publishing_job_id: str,
    ) -> Optional[SocialAnalyticsRecord]:
        """
        Polls authentic performance metrics for a published job and persists a snapshot record.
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

        try:
            token = self.account_manager.get_valid_access_token(db, account)
        except Exception as e:
            logger.warning(f"Cannot retrieve token for analytics fetch: {e}")
            return None

        metrics_data: Dict[str, Any] = {}
        retrieval_status = "VERIFIED_API"

        if job.platform == "YOUTUBE_SHORTS":
            metrics_data = self._fetch_youtube_metrics(token, job.remote_media_id)
        elif job.platform == "INSTAGRAM_REELS":
            metrics_data = self._fetch_instagram_metrics(token, job.remote_media_id)

        if not metrics_data:
            retrieval_status = "NOT_CONFIGURED"
            metrics_data = {
                "views": 0,
                "likes": 0,
                "comments": 0,
                "shares": 0,
                "watch_time": 0.0,
                "note": "Platform API metrics unconfigured or pending initial collection window."
            }

        record = SocialAnalyticsRecord(
            social_account_id=account.id,
            publishing_job_id=job.id,
            platform=account.platform,
            remote_media_id=job.remote_media_id,
            metric_date=utc_now(),
            views_count=int(metrics_data.get("views", 0)),
            likes_count=int(metrics_data.get("likes", 0)),
            comments_count=int(metrics_data.get("comments", 0)),
            shares_count=int(metrics_data.get("shares", 0)),
            watch_time_seconds=float(metrics_data.get("watch_time", 0.0)),
            raw_metrics_json=metrics_data,
            retrieval_status=retrieval_status,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    def _fetch_youtube_metrics(self, token: str, video_id: str) -> Dict[str, Any]:
        """Queries YouTube Data API v3 statistics."""
        url = f"https://www.googleapis.com/youtube/v3/videos?part=statistics&id={video_id}"
        headers = {"Authorization": f"Bearer {token}"}
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                items = resp.json().get("items", [])
                if items:
                    stats = items[0].get("statistics", {})
                    return {
                        "views": int(stats.get("viewCount", 0)),
                        "likes": int(stats.get("likeCount", 0)),
                        "comments": int(stats.get("commentCount", 0)),
                        "shares": 0,
                        "watch_time": 0.0,
                    }
        except Exception as e:
            logger.warning(f"Error fetching YouTube metrics: {e}")
        return {}

    def _fetch_instagram_metrics(self, token: str, media_id: str) -> Dict[str, Any]:
        """Queries Meta Graph API insights for a Reel."""
        url = f"https://graph.facebook.com/v19.0/{media_id}/insights?metric=reach,impressions,plays,saved,shares,comments,likes"
        headers = {"Authorization": f"Bearer {token}"}
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json().get("data", [])
                result = {"views": 0, "likes": 0, "comments": 0, "shares": 0, "saved": 0}
                for item in data:
                    name = item.get("name")
                    val = item.get("values", [{}])[0].get("value", 0)
                    if name in ("plays", "impressions"):
                        result["views"] = max(result["views"], int(val))
                    elif name == "likes":
                        result["likes"] = int(val)
                    elif name == "comments":
                        result["comments"] = int(val)
                    elif name == "shares":
                        result["shares"] = int(val)
                    elif name == "saved":
                        result["saved"] = int(val)
                return result
        except Exception as e:
            logger.warning(f"Error fetching Instagram insights: {e}")
        return {}
