import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import (
    ApprovalAuditLog,
    ApprovalRequest,
    CriticReview,
    Project,
    PublishingPackage,
    RenderVersion,
    User,
)
from backend.app.db.session import get_db
from backend.app.modules.approval.security import (
    ApprovalSecurityError,
    MediaIntegrityError,
    redact_token,
)
from backend.app.modules.approval.service import ApprovalService
from backend.app.modules.media.storage import get_storage_driver

router = APIRouter()


# Schemas
class CreateApprovalPayload(BaseModel):
    project_id: str
    render_version_id: str
    title: Optional[str] = None
    description: Optional[str] = None
    hashtags: Optional[List[str]] = None
    language: Optional[str] = "ta-en"
    category: Optional[str] = "ENTERTAINMENT"
    destination_platforms: Optional[List[str]] = ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"]
    publishing_mode: Optional[str] = "MANUAL_EXPORT"
    visibility: Optional[str] = "PUBLIC"


class UpdateMetadataPayload(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    hashtags: Optional[List[str]] = None
    language: Optional[str] = None
    category: Optional[str] = None
    destination_platforms: Optional[List[str]] = None
    social_account_id: Optional[str] = None
    visibility: Optional[str] = None


class RejectPayload(BaseModel):
    feedback: str = Field(..., min_length=3, description="Specific feedback notes explaining rejection reason.")


class SchedulePayload(BaseModel):
    scheduled_at: str = Field(..., description="ISO 8601 string for scheduled release timestamp.")
    timezone: str = "Asia/Kolkata"


class ConfirmManualPayload(BaseModel):
    published_url: str = Field(..., min_length=8, description="Actual live URL where content was published.")
    allow_test_fixture: Optional[bool] = False


class ApprovalQueueItemResponse(BaseModel):
    id: str
    project_id: str
    project_name: Optional[str]
    render_version_id: str
    title: str
    description: Optional[str]
    hashtags: Optional[List[str]]
    language: str
    category: str
    destination_platforms: List[str]
    status: str
    publishing_mode: str
    visibility: str = "PUBLIC"
    publication_verification_status: str = "NONE"
    is_invalidated: bool
    invalidation_reason: Optional[str]
    rejection_feedback: Optional[str]
    media_sha256: str
    metadata_version: int
    duration_seconds: float
    aspect_ratio: str
    critic_score: Optional[float]
    has_export_package: bool
    scheduled_at: Optional[str]
    scheduled_timezone: str
    approved_at: Optional[str]
    approval_token: Optional[str]
    created_at: str


class ApprovalCountsResponse(BaseModel):
    awaiting_review: int
    needs_revision: int
    approved: int
    scheduled: int
    export_ready: int
    published_manually: int
    rejected: int
    total: int


@router.get("/queue", response_model=List[ApprovalQueueItemResponse])
def get_approval_queue(
    project_id: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    destination: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    sort_by: Optional[str] = Query("created_desc"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """
    Returns items in the unified review queue.
    Supports filtering by project, category, language, platform destination, and status.
    """
    query = db.query(ApprovalRequest)

    if project_id and isinstance(project_id, str):
        query = query.filter(ApprovalRequest.project_id == project_id)
    if category and isinstance(category, str):
        query = query.filter(ApprovalRequest.category == category)
    if language and isinstance(language, str):
        query = query.filter(ApprovalRequest.language == language)
    if status_filter and isinstance(status_filter, str):
        query = query.filter(ApprovalRequest.status == status_filter.upper())

    if sort_by == "created_asc":
        query = query.order_by(ApprovalRequest.created_at.asc())
    elif sort_by == "critic_desc":
        # Sort will be handled in-memory if critic review joined
        query = query.order_by(ApprovalRequest.created_at.desc())
    else:
        query = query.order_by(ApprovalRequest.created_at.desc())

    items = query.all()

    # Filter destination in Python if specified (since JSON column format)
    if destination and isinstance(destination, str):
        dest_upper = destination.upper()
        items = [item for item in items if dest_upper in (item.destination_platforms or [])]

    results: List[ApprovalQueueItemResponse] = []
    for item in items:
        # Check project ownership
        proj = db.query(Project).filter(Project.id == item.project_id).first()
        if proj and proj.owner_id != current_user.id:
            continue

        ver = db.query(RenderVersion).filter(RenderVersion.id == item.render_version_id).first()
        duration = ver.duration_seconds if ver else 0.0
        aspect = ver.aspect_ratio if ver else "9:16"

        critic_score = None
        if item.critic_review_id:
            crit = db.query(CriticReview).filter(CriticReview.id == item.critic_review_id).first()
            if crit:
                critic_score = crit.overall_score

        has_package = (
            db.query(PublishingPackage)
            .filter(PublishingPackage.approval_id == item.id)
            .first()
            is not None
        )

        results.append(
            ApprovalQueueItemResponse(
                id=item.id,
                project_id=item.project_id,
                project_name=proj.name if proj else None,
                render_version_id=item.render_version_id,
                title=item.title,
                description=item.description,
                hashtags=item.hashtags,
                language=item.language,
                category=item.category,
                destination_platforms=item.destination_platforms or [],
                status=item.status,
                publishing_mode=item.publishing_mode,
                visibility=getattr(item, "visibility", "PUBLIC") or "PUBLIC",
                publication_verification_status=getattr(item, "publication_verification_status", "NONE") or "NONE",
                is_invalidated=item.is_invalidated,
                invalidation_reason=item.invalidation_reason,
                rejection_feedback=item.rejection_feedback,
                media_sha256=item.media_sha256,
                metadata_version=item.metadata_version,
                duration_seconds=duration,
                aspect_ratio=aspect,
                critic_score=critic_score,
                has_export_package=has_package,
                scheduled_at=item.scheduled_at.isoformat() if item.scheduled_at else None,
                scheduled_timezone=item.scheduled_timezone,
                approved_at=item.approved_at.isoformat() if item.approved_at else None,
                approval_token=redact_token(item.approval_token),
                created_at=item.created_at.isoformat(),
            )
        )

    return results


@router.get("/counts", response_model=ApprovalCountsResponse)
def get_approval_counts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Returns queue status counts for navigation badges."""
    query = db.query(ApprovalRequest).join(Project).filter(Project.owner_id == current_user.id)
    all_items = query.all()

    counts = {
        "awaiting_review": sum(1 for i in all_items if i.status == "AWAITING_REVIEW"),
        "needs_revision": sum(1 for i in all_items if i.status == "NEEDS_REVISION"),
        "approved": sum(1 for i in all_items if i.status == "APPROVED"),
        "scheduled": sum(1 for i in all_items if i.status == "SCHEDULED"),
        "export_ready": sum(1 for i in all_items if i.status == "EXPORT_READY"),
        "published_manually": sum(1 for i in all_items if i.status == "PUBLISHED_MANUALLY"),
        "rejected": sum(1 for i in all_items if i.status == "REJECTED"),
        "total": len(all_items),
    }
    return ApprovalCountsResponse(**counts)


@router.post("/request", status_code=status.HTTP_201_CREATED)
def create_approval_request(
    payload: CreateApprovalPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Creates a new approval request for a rendered video."""
    service = ApprovalService()
    try:
        approval = service.create_approval_request(
            db=db,
            project_id=payload.project_id,
            render_version_id=payload.render_version_id,
            title=payload.title,
            description=payload.description,
            hashtags=payload.hashtags,
            language=payload.language or "ta-en",
            category=payload.category or "ENTERTAINMENT",
            destination_platforms=payload.destination_platforms,
            publishing_mode=payload.publishing_mode or "MANUAL_EXPORT",
            visibility=payload.visibility or "PUBLIC",
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
        return {"status": "SUCCESS", "approval_id": approval.id, "approval_status": approval.status}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{approval_id}")
def get_approval_details(
    approval_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Returns full approval details including RenderVersion, CriticReview, and AuditLogs."""
    approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found.")

    proj = db.query(Project).filter(Project.id == approval.project_id).first()
    if not proj or proj.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden.")

    ver = db.query(RenderVersion).filter(RenderVersion.id == approval.render_version_id).first()
    critic = db.query(CriticReview).filter(CriticReview.id == approval.critic_review_id).first() if approval.critic_review_id else None
    package = db.query(PublishingPackage).filter(PublishingPackage.approval_id == approval.id).order_by(PublishingPackage.created_at.desc()).first()
    audit_logs = db.query(ApprovalAuditLog).filter(ApprovalAuditLog.approval_id == approval.id).order_by(ApprovalAuditLog.created_at.desc()).all()

    return {
        "id": approval.id,
        "project_id": approval.project_id,
        "project_name": proj.name,
        "render_version_id": approval.render_version_id,
        "edl_id": approval.edl_id,
        "media_sha256": approval.media_sha256,
        "metadata_version": approval.metadata_version,
        "title": approval.title,
        "description": approval.description,
        "hashtags": approval.hashtags,
        "language": approval.language,
        "category": approval.category,
        "destination_platforms": approval.destination_platforms,
        "social_account_id": approval.social_account_id,
        "publishing_mode": approval.publishing_mode,
        "visibility": getattr(approval, "visibility", "PUBLIC") or "PUBLIC",
        "publication_verification_status": getattr(approval, "publication_verification_status", "NONE") or "NONE",
        "status": approval.status,
        "is_invalidated": approval.is_invalidated,
        "invalidation_reason": approval.invalidation_reason,
        "rejection_feedback": approval.rejection_feedback,
        "scheduled_at": approval.scheduled_at.isoformat() if approval.scheduled_at else None,
        "scheduled_timezone": approval.scheduled_timezone,
        "approved_at": approval.approved_at.isoformat() if approval.approved_at else None,
        "approval_token": redact_token(approval.approval_token),
        "created_at": approval.created_at.isoformat(),
        "video": {
            "id": ver.id if ver else None,
            "version_number": ver.version_number if ver else 1,
            "duration_seconds": ver.duration_seconds if ver else 0,
            "width": ver.width if ver else 1080,
            "height": ver.height if ver else 1920,
            "aspect_ratio": ver.aspect_ratio if ver else "9:16",
            "frame_rate": ver.frame_rate if ver else 30.0,
            "qa_report": ver.qa_report if ver else {},
            "stream_url": f"/api/v1/render/versions/{ver.id}/stream" if ver else None,
        },
        "critic_review": {
            "id": critic.id if critic else None,
            "overall_score": critic.overall_score if critic else None,
            "originality_score": critic.originality_score if critic else None,
            "hook_strength_score": critic.hook_strength_score if critic else None,
            "pacing_score": critic.pacing_score if critic else None,
            "visual_quality_score": critic.visual_quality_score if critic else None,
            "audio_balance_score": critic.audio_balance_score if critic else None,
            "strengths": critic.strengths if critic else [],
            "weaknesses": critic.weaknesses if critic else [],
            "revision_instructions": critic.revision_instructions if critic else [],
            "verdict": critic.verdict if critic else None,
        } if critic else None,
        "publishing_package": {
            "id": package.id,
            "package_file_size": package.package_file_size,
            "package_sha256": package.package_sha256,
            "manual_published_url": package.manual_published_url,
            "publication_verification_source": getattr(package, "publication_verification_source", "NONE") or "NONE",
            "platform_media_id": getattr(package, "platform_media_id", None),
            "manual_published_at": package.manual_published_at.isoformat() if package.manual_published_at else None,
            "download_url": f"/api/v1/approval/{approval.id}/download-package",
        } if package else None,
        "audit_logs": [
            {
                "action": log.action,
                "actor_role": log.actor_role,
                "actor_id": log.actor_id,
                "details": log.details_json,
                "created_at": log.created_at.isoformat(),
            }
            for log in audit_logs
        ],
    }


@router.patch("/{approval_id}/metadata")
def update_approval_metadata(
    approval_id: str,
    payload: UpdateMetadataPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """
    Updates editable metadata. If already approved, automatically revokes approval token
    and moves status to NEEDS_REVISION.
    """
    service = ApprovalService()
    try:
        approval = service.update_metadata(
            db=db,
            approval_id=approval_id,
            title=payload.title,
            description=payload.description,
            hashtags=payload.hashtags,
            language=payload.language,
            category=payload.category,
            destination_platforms=payload.destination_platforms,
            social_account_id=payload.social_account_id,
            visibility=payload.visibility,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
        return {
            "status": "SUCCESS",
            "metadata_version": approval.metadata_version,
            "approval_status": approval.status,
            "is_invalidated": approval.is_invalidated,
            "invalidation_reason": approval.invalidation_reason,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{approval_id}/approve")
def approve_request(
    approval_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """
    Owner signs off on the release with cryptographic HMAC-SHA256 signature.
    Strictly restricted to OWNER role.
    """
    service = ApprovalService()
    try:
        approval = service.approve(
            db=db,
            approval_id=approval_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
        return {
            "status": "SUCCESS",
            "approval_status": approval.status,
            "approval_token": approval.approval_token,
            "approved_at": approval.approved_at.isoformat() if approval.approved_at else None,
        }
    except ApprovalSecurityError as se:
        raise HTTPException(status_code=403, detail=str(se))
    except MediaIntegrityError as me:
        raise HTTPException(status_code=409, detail=str(me))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{approval_id}/reject")
def reject_request(
    approval_id: str,
    payload: RejectPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Rejects request with feedback notes."""
    service = ApprovalService()
    try:
        approval = service.reject(
            db=db,
            approval_id=approval_id,
            feedback=payload.feedback,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
        return {"status": "SUCCESS", "approval_status": approval.status, "feedback": approval.rejection_feedback}
    except ApprovalSecurityError as se:
        raise HTTPException(status_code=403, detail=str(se))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{approval_id}/schedule")
def schedule_request(
    approval_id: str,
    payload: SchedulePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Sets scheduled publishing timestamp with timezone."""
    service = ApprovalService()
    try:
        scheduled_dt = datetime.datetime.fromisoformat(payload.scheduled_at)
        approval = service.schedule_publishing(
            db=db,
            approval_id=approval_id,
            scheduled_at=scheduled_dt,
            timezone_str=payload.timezone,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
        return {
            "status": "SUCCESS",
            "approval_status": approval.status,
            "scheduled_at": approval.scheduled_at.isoformat(),
            "scheduled_timezone": approval.scheduled_timezone,
        }
    except ApprovalSecurityError as se:
        raise HTTPException(status_code=403, detail=str(se))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{approval_id}/export-package")
def create_export_package(
    approval_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Generates authentic manual export ZIP package containing MP4, thumbnail, manifest, and checklist."""
    service = ApprovalService()
    try:
        pkg = service.export_manual_package(
            db=db,
            approval_id=approval_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
        return {
            "status": "SUCCESS",
            "package_id": pkg.id,
            "package_file_size": pkg.package_file_size,
            "package_sha256": pkg.package_sha256,
            "download_url": f"/api/v1/approval/{approval_id}/download-package",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{approval_id}/download-package")
def download_export_package(
    approval_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Downloads the generated manual export ZIP bundle."""
    approval = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found.")

    pkg = (
        db.query(PublishingPackage)
        .filter(PublishingPackage.approval_id == approval.id)
        .order_by(PublishingPackage.created_at.desc())
        .first()
    )
    if not pkg:
        raise HTTPException(status_code=404, detail="Export package has not been generated yet. Please generate it first.")

    storage = get_storage_driver()
    zip_path = storage.get_file_path(pkg.package_zip_path)
    if not zip_path.exists():
        raise HTTPException(status_code=404, detail="Package ZIP file not found on disk.")

    safe_title = "".join(c for c in approval.title if c.isalnum() or c in (" ", "_", "-")).rstrip()
    download_filename = f"{safe_title.replace(' ', '_')}_export_package.zip"

    return FileResponse(
        path=str(zip_path),
        filename=download_filename,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{download_filename}"'},
    )


@router.post("/{approval_id}/confirm-manual")
def confirm_manual_publish(
    approval_id: str,
    payload: ConfirmManualPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Confirms that the owner manually uploaded the video and records the verified live URL."""
    service = ApprovalService()
    try:
        approval = service.confirm_manual_publish(
            db=db,
            approval_id=approval_id,
            published_url=payload.published_url,
            actor_id=current_user.id,
            actor_role=current_user.role,
            allow_test_fixture=payload.allow_test_fixture or False,
        )
        return {
            "status": "SUCCESS",
            "approval_status": approval.status,
            "published_url": payload.published_url,
            "publication_verification_status": approval.publication_verification_status,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
