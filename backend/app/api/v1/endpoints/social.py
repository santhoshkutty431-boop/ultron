"""
CREATOR OS — Social & Publishing Endpoints
Exposes authentic multi-platform social accounts, OAuth flows,
publishing jobs, calendar schedule, and read-only analytics.
"""

import datetime
import os
import uuid
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.core.config import settings
from backend.app.core.logging import get_logger
from backend.app.db.models import (
    ApprovalRequest,
    OAuthState,
    PublishingJob,
    SocialAccount,
    SocialAnalyticsRecord,
    User,
    utc_now,
)
from backend.app.db.session import get_db
from backend.app.modules.approval.security import ApprovalSecurityError, MediaIntegrityError
from backend.app.modules.social.account_manager import SocialAccountManager
from backend.app.modules.social.analytics import SocialAnalyticsService
from backend.app.modules.social.instagram_adapter import (
    IneligibleAccountError,
    InstagramReelsAdapter,
)
from backend.app.modules.social.media_validator import MediaValidationError
from backend.app.modules.social.router import PublishingRouter
from backend.app.modules.social.youtube_adapter import YouTubeShortsAdapter
from backend.app.modules.social.audience_manager import AudienceManager
from backend.app.modules.story_universe.episode_continuity_service import EpisodeContinuityService

logger = get_logger("creator_os.api.social")
router = APIRouter()


# Schemas
class AudienceReplyPayload(BaseModel):
    reply_text: str


class AudienceIngestPayload(BaseModel):
    content_text: str
    author_username: str
    platform: Optional[str] = "INSTAGRAM"
    interaction_type: Optional[str] = "COMMENT"
    remote_item_id: Optional[str] = None
    publishing_job_id: Optional[str] = None
    social_account_id: Optional[str] = None


class PublishDispatchPayload(BaseModel):
    approval_id: str
    base_api_url: Optional[str] = "http://localhost:8000"


class SocialAccountResponse(BaseModel):
    id: str
    platform: str
    account_type: str
    account_id: str
    account_handle: str
    account_name: str
    profile_image_url: Optional[str]
    status: str
    connection_health: str
    connection_error: Optional[str]
    token_expires_at: Optional[str]
    is_expired: bool
    last_verified_at: Optional[str]
    created_at: str


class PublishingJobResponse(BaseModel):
    id: str
    project_id: str
    approval_id: str
    render_version_id: str
    platform: str
    publishing_mode: str
    status: str
    progress_percent: int
    upload_progress_bytes: int
    total_bytes: int
    remote_container_id: Optional[str]
    remote_media_id: Optional[str]
    published_url: Optional[str]
    visibility: str
    scheduled_at: Optional[str]
    scheduled_timezone: str
    error_message: Optional[str]
    retry_count: int
    created_at: str


# Endpoints

@router.get("/status")
def get_social_system_status():
    """Returns truthful configuration status of third-party platform credentials."""
    yt = YouTubeShortsAdapter()
    ig = InstagramReelsAdapter()
    return {
        "youtube": {
            "configured": yt.is_configured(),
            "client_id_configured": bool(yt.client_id),
            "client_secret_configured": bool(yt.client_secret),
        },
        "instagram": {
            "configured": ig.is_configured(),
            "app_id_configured": bool(ig.app_id),
            "app_secret_configured": bool(ig.app_secret),
        },
    }


@router.get("/accounts", response_model=List[SocialAccountResponse])
def list_social_accounts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Returns connected social accounts with truthful health state and masked tokens."""
    mgr = SocialAccountManager()
    accounts = mgr.list_accounts(db=db, user_id=current_user.id)
    return accounts


@router.get("/oauth/youtube/authorize")
def get_youtube_oauth_url(
    redirect_uri: str = Query(..., description="Callback URL for OAuth redirection"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Generates Google OAuth URL and records anti-CSRF state token."""
    state_token = uuid.uuid4().hex
    expires_at = utc_now() + datetime.timedelta(minutes=15)

    oauth_state = OAuthState(
        state_token=state_token,
        user_id=current_user.id,
        platform="YOUTUBE",
        redirect_uri=redirect_uri,
        expires_at=expires_at,
    )
    db.add(oauth_state)
    db.commit()

    try:
        adapter = YouTubeShortsAdapter()
        auth_url = adapter.get_authorization_url(redirect_uri=redirect_uri, state=state_token)
        return {"authorization_url": auth_url, "state": state_token}
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/oauth/youtube/callback")
def handle_youtube_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    redirect_uri: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Validates CSRF state, exchanges auth code, and connects YouTube channel."""
    oauth_state = (
        db.query(OAuthState)
        .filter(OAuthState.state_token == state, OAuthState.user_id == current_user.id, OAuthState.is_used.is_(False))
        .first()
    )
    if not oauth_state:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state token.")

    oauth_state.is_used = True
    db.commit()

    mgr = SocialAccountManager()
    try:
        acc = mgr.connect_youtube_account(
            db=db,
            user_id=current_user.id,
            code=code,
            redirect_uri=redirect_uri,
        )
        return {
            "status": "SUCCESS",
            "account_id": acc.id,
            "channel_title": acc.account_name,
            "handle": acc.account_handle,
        }
    except Exception as e:
        logger.error(f"YouTube OAuth callback failed: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/oauth/instagram/authorize")
def get_instagram_oauth_url(
    redirect_uri: str = Query(..., description="Callback URL for Meta OAuth"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Generates Meta OAuth dialog URL and records anti-CSRF state."""
    state_token = uuid.uuid4().hex
    expires_at = utc_now() + datetime.timedelta(minutes=15)

    oauth_state = OAuthState(
        state_token=state_token,
        user_id=current_user.id,
        platform="INSTAGRAM",
        redirect_uri=redirect_uri,
        expires_at=expires_at,
    )
    db.add(oauth_state)
    db.commit()

    try:
        adapter = InstagramReelsAdapter()
        auth_url = adapter.get_authorization_url(redirect_uri=redirect_uri, state=state_token)
        return {"authorization_url": auth_url, "state": state_token}
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/oauth/instagram/callback")
def handle_instagram_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    redirect_uri: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Validates CSRF state, upgrades to 60-day token, verifies Creator/Business account."""
    oauth_state = (
        db.query(OAuthState)
        .filter(OAuthState.state_token == state, OAuthState.user_id == current_user.id, OAuthState.is_used.is_(False))
        .first()
    )
    if not oauth_state:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state token.")

    oauth_state.is_used = True
    db.commit()

    mgr = SocialAccountManager()
    try:
        acc = mgr.connect_instagram_account(
            db=db,
            user_id=current_user.id,
            code=code,
            redirect_uri=redirect_uri,
        )
        return {
            "status": "SUCCESS",
            "account_id": acc.id,
            "account_name": acc.account_name,
            "handle": acc.account_handle,
            "account_type": acc.account_type,
        }
    except IneligibleAccountError as ie:
        raise HTTPException(status_code=403, detail=str(ie))
    except Exception as e:
        logger.error(f"Instagram OAuth callback failed: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/accounts/{account_id}/health")
def check_account_health(
    account_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Performs live health inspection on connected account."""
    mgr = SocialAccountManager()
    try:
        res = mgr.check_health(db=db, account_id=account_id, user_id=current_user.id)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/accounts/{account_id}/disconnect")
def disconnect_account(
    account_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Disconnects account and clears encrypted tokens."""
    mgr = SocialAccountManager()
    try:
        mgr.disconnect_account(db=db, account_id=account_id, user_id=current_user.id)
        return {"status": "SUCCESS", "message": "Account disconnected."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/publish")
def publish_content(
    payload: PublishDispatchPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """
    Dispatches publishing through the Central Publishing Router.
    Requires valid cryptographic approval signature.
    """
    router_service = PublishingRouter()
    try:
        results = router_service.dispatch_publishing(
            db=db,
            approval_id=payload.approval_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
            base_api_url=payload.base_api_url or "http://localhost:8000",
        )
        return {"status": "SUCCESS", "dispatches": results}
    except ApprovalSecurityError as se:
        raise HTTPException(status_code=403, detail=str(se))
    except MediaIntegrityError as me:
        raise HTTPException(status_code=409, detail=str(me))
    except MediaValidationError as mve:
        raise HTTPException(status_code=422, detail={
            "error": "MEDIA_VALIDATION_FAILED",
            "platform": mve.platform,
            "errors": mve.errors,
            "recommendation": mve.recommendation,
        })
    except Exception as e:
        logger.error(f"Publishing dispatch error: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/jobs/{job_id}", response_model=PublishingJobResponse)
def get_publishing_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Retrieves status and live progress for a publishing job."""
    job = db.query(PublishingJob).filter(PublishingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Publishing job not found.")

    return PublishingJobResponse(
        id=job.id,
        project_id=job.project_id,
        approval_id=job.approval_id,
        render_version_id=job.render_version_id,
        platform=job.platform,
        publishing_mode=job.publishing_mode,
        status=job.status,
        progress_percent=job.progress_percent,
        upload_progress_bytes=job.upload_progress_bytes,
        total_bytes=job.total_bytes,
        remote_container_id=job.remote_container_id,
        remote_media_id=job.remote_media_id,
        published_url=job.published_url,
        visibility=job.visibility,
        scheduled_at=job.scheduled_at.isoformat() if job.scheduled_at else None,
        scheduled_timezone=job.scheduled_timezone,
        error_message=job.error_message,
        retry_count=job.retry_count,
        created_at=job.created_at.isoformat(),
    )


@router.get("/calendar")
def get_publishing_calendar(
    month: Optional[int] = None,
    year: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """
    Returns scheduled items across platforms with Asia/Kolkata timezone support.
    """
    now = utc_now()
    target_year = year or now.year
    target_month = month or now.month

    # Query approved scheduled requests
    scheduled_items = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.scheduled_at.isnot(None))
        .all()
    )

    calendar_entries = []
    for item in scheduled_items:
        calendar_entries.append({
            "approval_id": item.id,
            "project_id": item.project_id,
            "title": item.title,
            "platforms": item.destination_platforms,
            "status": item.status,
            "visibility": item.visibility,
            "scheduled_at": item.scheduled_at.isoformat() if item.scheduled_at else None,
            "timezone": item.scheduled_timezone,
        })

    return {
        "year": target_year,
        "month": target_month,
        "timezone": "Asia/Kolkata",
        "entries": calendar_entries,
    }


@router.get("/analytics")
def get_channel_analytics(
    job_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Returns analytics snapshot for a published job."""
    if not job_id:
        return {"records": []}

    analytics_svc = SocialAnalyticsService()
    record = analytics_svc.fetch_and_record_metrics(db=db, publishing_job_id=job_id)
    if not record:
        return {
            "status": "NO_METRICS",
            "message": "Metrics unavailable or job is not in PUBLISHED state."
        }

    return {
        "status": "SUCCESS",
        "platform": record.platform,
        "retrieval_status": record.retrieval_status,
        "metrics": {
            "views": record.views_count,
            "likes": record.likes_count,
            "comments": record.comments_count,
            "shares": record.shares_count,
            "watch_time_seconds": record.watch_time_seconds,
        },
        "retrieved_at": record.metric_date.isoformat(),
    }


@router.get("/readiness/instagram")
def get_instagram_readiness(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Returns exact Meta Graph API readiness state for Instagram Professional integration."""
    adapter = InstagramReelsAdapter()
    return adapter.get_account_readiness(db=db, user_id=current_user.id)


@router.get("/pending-reels")
def get_pending_reels(
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Returns all staged Reel drafts in Approval Center (AWAITING_REVIEW)."""
    svc = EpisodeContinuityService(db)
    return {"pending_reels": svc.get_pending_reels(project_id)}


@router.get("/audience/interactions")
def list_audience_interactions(
    status: Optional[str] = None,
    category: Optional[str] = None,
    requires_escalation: Optional[bool] = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Lists audience comments and interactions across platforms with classification & escalation metadata."""
    mgr = AudienceManager(db)
    items = mgr.list_interactions(
        user_id=current_user.id,
        status=status,
        category=category,
        requires_escalation=requires_escalation,
        limit=limit,
    )
    return {
        "count": len(items),
        "interactions": [
            {
                "id": i.id,
                "platform": i.platform,
                "interaction_type": i.interaction_type,
                "remote_item_id": i.remote_item_id,
                "author_username": i.author_username,
                "content_text": i.content_text,
                "language": i.language,
                "category": i.category,
                "sentiment": i.sentiment,
                "requires_escalation": i.requires_escalation,
                "escalation_reason": i.escalation_reason,
                "suggested_reply": i.suggested_reply,
                "sent_reply": i.sent_reply,
                "sent_reply_at": i.sent_reply_at.isoformat() if i.sent_reply_at else None,
                "status": i.status,
                "created_at": i.created_at.isoformat(),
            }
            for i in items
        ],
    }


@router.post("/audience/interactions/ingest")
def ingest_audience_interaction(
    payload: AudienceIngestPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Ingests an audience comment or message, applies automated classification and generates suggested reply."""
    mgr = AudienceManager(db)
    interaction = mgr.ingest_interaction(
        user_id=current_user.id,
        content_text=payload.content_text,
        author_username=payload.author_username,
        platform=payload.platform or "INSTAGRAM",
        interaction_type=payload.interaction_type or "COMMENT",
        remote_item_id=payload.remote_item_id,
        publishing_job_id=payload.publishing_job_id,
        social_account_id=payload.social_account_id,
    )
    return {
        "id": interaction.id,
        "category": interaction.category,
        "sentiment": interaction.sentiment,
        "language": interaction.language,
        "requires_escalation": interaction.requires_escalation,
        "escalation_reason": interaction.escalation_reason,
        "suggested_reply": interaction.suggested_reply,
        "status": interaction.status,
    }


@router.post("/audience/interactions/{interaction_id}/reply")
def reply_audience_interaction(
    interaction_id: str,
    payload: AudienceReplyPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Dispatches an owner-approved reply to an audience interaction."""
    mgr = AudienceManager(db)
    try:
        interaction = mgr.reply_to_interaction(
            interaction_id=interaction_id,
            reply_text=payload.reply_text,
            actor_role=current_user.role,
        )
        return {
            "status": "SUCCESS",
            "interaction_id": interaction.id,
            "sent_reply": interaction.sent_reply,
            "sent_reply_at": interaction.sent_reply_at.isoformat() if interaction.sent_reply_at else None,
            "status_code": interaction.status,
        }
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
