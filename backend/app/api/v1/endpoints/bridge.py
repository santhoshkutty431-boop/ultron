"""
CREATOR OS — Creator Bridge REST API Endpoints
Provides authenticated, role-scoped, audited HTTP REST endpoints for:
  - Client Identity and Real-time Project Status
  - Whitelisted Project Documentation & Milestone Checkpoints
  - Task DAG Lifecycle (Listing, Proposing, Claiming, Heartbeats, Transitions)
  - Git Commit & Test Evidence Submission
  - Independent Strategic Review (Decoupled from Owner HMAC Sign-Off)
  - Sensitive Operation Approval Proposals
  - Administrative Client & Token Management (Owner Only)
"""

import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.models import BridgeClient, BridgeClientToken, BridgeTask
from backend.app.db.session import get_db

from backend.app.modules.bridge.exceptions import (
    AccessDeniedError,
    AuthenticationFailedError,
    ClientInactiveError,
    ClientNotFoundError,
    CyclicDependencyError,
    DocumentNotFoundError,
    InvalidStateTransitionError,
    OptimisticLockError,
    OwnerApprovalRequiredError,
    PayloadHashMismatchError,
    PermissionDeniedError,
    RateLimitBackendUnavailableError,
    RateLimitExceededError,
    TaskAlreadyClaimedError,
    TaskLeaseExpiredError,
    TaskNotFoundError,
    TokenExpiredError,
    TokenRevokedError,
)
from backend.app.modules.bridge.schemas import (
    BridgeApprovalRequestCreate,
    BridgeApprovalRequestResponse,
    BridgeBlockerReportRequest,
    BridgeCheckpointResponse,
    BridgeClientCreateRequest,
    BridgeClientResponse,
    BridgeClientRole,

    BridgeDependencyCreateRequest,
    BridgeDocumentResponse,
    BridgeEvidenceResponse,
    BridgeEvidenceSubmissionRequest,
    BridgePaginatedTaskListResponse,
    BridgeProjectStatusResponse,
    BridgeReviewResponse,
    BridgeReviewSubmissionRequest,
    BridgeTaskClaimRequest,
    BridgeTaskClaimResponse,
    BridgeTaskCreateRequest,
    BridgeTaskHeartbeatRequest,
    BridgeTaskResponse,
    BridgeTaskTransitionRequest,
    BridgeTokenCreateRequest,
    BridgeTokenResponse,
)
from backend.app.modules.bridge.service import CreatorBridgeService

logger = get_logger("creator_os.bridge.api")

router = APIRouter(tags=["Creator Bridge"])


# =============================================================================
# DEPENDENCIES & AUTHENTICATION
# =============================================================================

def get_bridge_service(db: Session = Depends(get_db)) -> CreatorBridgeService:
    return CreatorBridgeService(db)


def get_bridge_auth(
    request: Request,
    authorization: Optional[str] = Header(None, alias="Authorization"),
    service: CreatorBridgeService = Depends(get_bridge_service),
) -> Tuple[BridgeClient, BridgeClientToken]:
    """
    Validates Bearer token from Authorization header.
    Enforces format, revocation, expiration, client activity, and rate limits.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "UNAUTHORIZED",
                "message": "Missing or malformed Authorization header. Expected 'Bearer cr_bridge_...'.",
            },
            headers={"WWW-Authenticate": "Bearer"},
        )

    raw_token = authorization.split("Bearer ", 1)[1].strip()

    try:
        client, token = service.authenticate_token(raw_token)
        request.state.bridge_client = client
        request.state.bridge_token = token
        return client, token
    except AuthenticationFailedError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTHENTICATION_FAILED", "message": str(e)},
            headers={"WWW-Authenticate": "Bearer"},
        )
    except TokenRevokedError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_REVOKED", "message": str(e)},
            headers={"WWW-Authenticate": "Bearer"},
        )
    except TokenExpiredError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_EXPIRED", "message": str(e)},
            headers={"WWW-Authenticate": "Bearer"},
        )
    except ClientInactiveError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "CLIENT_INACTIVE", "message": str(e)},
        )
    except RateLimitExceededError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "RATE_LIMIT_EXCEEDED", "message": str(e)},
            headers={"Retry-After": str(e.retry_after)},
        )
    except RateLimitBackendUnavailableError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "SERVICE_UNAVAILABLE", "message": str(e)},
        )


def require_role(*allowed_roles: str):
    """Factory dependency enforcing client-scoped RBAC."""
    def role_checker(
        auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    ) -> Tuple[BridgeClient, BridgeClientToken]:
        client, token = auth
        if client.client_role == BridgeClientRole.OWNER.value:
            return auth  # Owner has full access to all roles
        if client.client_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "INSUFFICIENT_ROLE",
                    "message": f"Client role '{client.client_role}' is not authorized for this resource. Required: {list(allowed_roles)}",
                },
            )
        return auth

    return role_checker


def _task_to_response(task: BridgeTask) -> BridgeTaskResponse:
    """Helper converting BridgeTask model to Pydantic BridgeTaskResponse."""
    return BridgeTaskResponse(
        id=task.id,
        task_number=task.task_number,
        project_id=task.project_id,
        title=task.title,
        description=task.description,
        phase=task.phase,
        status=task.status,
        priority=task.priority,
        created_by_client_id=task.created_by_client_id,
        assigned_to_client_id=task.assigned_to_client_id,
        claimed_by_client_id=task.claimed_by_client_id,
        claimed_at=task.claimed_at,
        lease_expires_at=task.lease_expires_at,
        last_heartbeat_at=task.last_heartbeat_at,
        retry_count=task.retry_count,
        max_retries=task.max_retries,
        requirements=task.requirements,
        target_files=task.target_files,
        idempotency_key=task.idempotency_key,
        payload_hash=task.payload_hash,
        version=task.version,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


# =============================================================================
# 1. CLIENT IDENTITY & REAL-TIME PROJECT STATUS
# =============================================================================

@router.get("/me", response_model=Dict[str, Any], summary="Get Current Bridge Client Identity")
def get_current_client_identity(
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
):
    """Returns the authenticated Bridge Client profile, role, rate limit, and token metadata."""
    client, token = auth
    return {
        "client_id": client.id,
        "client_name": client.client_name,
        "client_role": client.client_role,
        "description": client.description,
        "rate_limit_per_minute": client.rate_limit_per_minute,
        "token_id": token.id,
        "token_prefix": token.token_prefix,
        "token_scopes": token.scopes,
        "token_expires_at": token.expires_at.isoformat() if token.expires_at else None,
    }


@router.get("/status", response_model=BridgeProjectStatusResponse, summary="Get Project Real-Time Status")
def get_project_status(
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Retrieves real-time project health, Git HEAD, test inventory, and provider configuration."""
    client, token = auth
    try:
        status_data = service.get_project_status(client, token)
        return BridgeProjectStatusResponse(**status_data)
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PERMISSION_DENIED", "message": str(e)},
        )


@router.get("/checkpoints", response_model=List[BridgeCheckpointResponse], summary="List Release Checkpoints")
def list_release_checkpoints(
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Retrieves verified release candidate checkpoints, Git commit baselines, and verification tags."""
    client, _ = auth
    checkpoints = service.get_checkpoints(client)
    return [BridgeCheckpointResponse(**c) for c in checkpoints]


# =============================================================================
# 2. WHITELISTED DOCUMENTATION RETRIEVAL
# =============================================================================

@router.get("/docs", response_model=List[Dict[str, Any]], summary="List Whitelisted Project Documentation")

def list_documentation(
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Returns the safe registry of accessible architecture, specification, and ADR documents."""
    client, _ = auth
    return service.list_documentation(client)


@router.get("/docs/{document_name:path}", response_model=BridgeDocumentResponse, summary="Read Whitelisted Document")
def read_documentation(
    document_name: str,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Safely reads the contents of an approved documentation file. Path traversal strictly prohibited."""
    client, _ = auth
    try:
        doc = service.read_documentation(client, document_name)
        return BridgeDocumentResponse(**doc)
    except DocumentNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "DOCUMENT_NOT_FOUND", "message": str(e)},
        )
    except AccessDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ACCESS_DENIED", "message": str(e)},
        )


# =============================================================================
# 3. TASK LIFECYCLE MANAGEMENT (DAG, OCC, LEASES)
# =============================================================================

@router.get("/tasks", response_model=BridgePaginatedTaskListResponse, summary="List Bridge Tasks")
def list_tasks(
    status_filter: Optional[str] = Query(None, alias="status"),
    priority_filter: Optional[str] = Query(None, alias="priority"),
    project_id: Optional[str] = Query(None),
    assigned_to_client_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Retrieves paginated tasks matching optional status, priority, and client criteria."""
    client, _ = auth
    tasks, total = service.list_tasks(
        client=client,
        status=status_filter,
        priority=priority_filter,
        project_id=project_id,
        assigned_to_client_id=assigned_to_client_id,
        limit=limit,
        offset=offset,
    )
    return BridgePaginatedTaskListResponse(
        items=[_task_to_response(t) for t in tasks],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/tasks", response_model=BridgeTaskResponse, status_code=status.HTTP_201_CREATED, summary="Create / Propose Task")
def create_task(
    req: BridgeTaskCreateRequest,
    response: Response,
    idempotency_key_header: Optional[str] = Header(None, alias="Idempotency-Key"),
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """
    Creates an implementation task or strategic proposal.
    Guarantees idempotency via SHA-256 payload hash verification.
    """
    client, token = auth
    if idempotency_key_header and not req.idempotency_key:
        req.idempotency_key = idempotency_key_header

    try:
        task = service.create_task(client, token, req)
        return _task_to_response(task)
    except PayloadHashMismatchError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "IDEMPOTENCY_CONFLICT", "message": str(e)},
        )
    except (TaskNotFoundError, ClientNotFoundError) as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(e)},
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PERMISSION_DENIED", "message": str(e)},
        )


@router.get("/tasks/{task_id}", response_model=Dict[str, Any], summary="Get Task Details")
def get_task_details(
    task_id: str,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Retrieves full task details including dependencies, events, evidence, and reviews."""
    client, _ = auth
    try:
        task = service.get_task(client, task_id)
        task_data = _task_to_response(task).model_dump()
        task_data["dependencies"] = [
            {"task_id": d.task_id, "depends_on_task_id": d.depends_on_task_id, "type": d.dependency_type}
            for d in task.dependencies
        ]
        task_data["events"] = [
            {
                "event_type": e.event_type,
                "from_status": e.from_status,
                "to_status": e.to_status,
                "created_at": e.created_at.isoformat() if e.created_at else None,
                "details": e.details,
            }
            for e in task.events
        ]
        task_data["evidence"] = [
            {
                "id": ev.id,
                "commit_hash": ev.commit_hash,
                "branch_name": ev.branch_name,
                "tests_passed": ev.tests_passed,
                "verification_status": ev.verification_status,
                "submitted_at": ev.submitted_at.isoformat() if ev.submitted_at else None,
            }
            for ev in task.evidence
        ]
        task_data["reviews"] = [
            {
                "id": r.id,
                "verdict": r.verdict,
                "review_comments": r.review_comments,
                "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
            }
            for r in task.reviews
        ]
        return task_data
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )


@router.post("/tasks/{task_id}/claim", response_model=BridgeTaskClaimResponse, summary="Claim Task")
def claim_task(
    task_id: str,
    req: BridgeTaskClaimRequest,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(
        require_role(BridgeClientRole.IMPLEMENTER.value, BridgeClientRole.OWNER.value)
    ),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Allows an authorized implementer (Antigravity) to claim an ASSIGNED task."""
    client, token = auth
    try:
        task = service.claim_task(client, token, task_id, req)
        return BridgeTaskClaimResponse(
            task_id=task.id,
            task_number=task.task_number,
            status=task.status,
            claimed_by_client_id=task.claimed_by_client_id,
            claimed_at=task.claimed_at,
            lease_expires_at=task.lease_expires_at,
            version=task.version,
        )
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )
    except TaskAlreadyClaimedError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "TASK_ALREADY_CLAIMED", "message": str(e)},
        )
    except OptimisticLockError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "VERSION_CONFLICT", "message": str(e)},
        )
    except (InvalidStateTransitionError, PermissionDeniedError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_STATE", "message": str(e)},
        )


@router.post("/tasks/{task_id}/heartbeat", response_model=Dict[str, Any], summary="Renew Task Lease")
def heartbeat_task(
    task_id: str,
    req: BridgeTaskHeartbeatRequest,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Extends the worker lease on an actively claimed task."""
    client, token = auth
    try:
        task = service.heartbeat_task(client, task_id, req.lease_minutes)
        return {

            "task_id": task.id,
            "task_number": task.task_number,
            "lease_expires_at": task.lease_expires_at.isoformat() if task.lease_expires_at else None,
            "last_heartbeat_at": task.last_heartbeat_at.isoformat() if task.last_heartbeat_at else None,
            "version": task.version,
        }
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )
    except TaskLeaseExpiredError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "LEASE_EXPIRED", "message": str(e)},
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PERMISSION_DENIED", "message": str(e)},
        )


@router.post("/tasks/{task_id}/transition", response_model=BridgeTaskResponse, summary="Transition Task Status")
def transition_task(
    task_id: str,
    req: BridgeTaskTransitionRequest,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Executes a deterministic state machine transition with OCC validation."""
    client, token = auth
    try:
        task = service.transition_task_status(
            client=client,
            token=token,
            task_id=task_id,
            new_status=req.new_status,

            expected_version=req.expected_version,
            reason=req.reason,
            details=req.details,
        )
        return _task_to_response(task)
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )
    except OptimisticLockError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "VERSION_CONFLICT", "message": str(e)},
        )
    except InvalidStateTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "ILLEGAL_TRANSITION", "message": str(e)},
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PERMISSION_DENIED", "message": str(e)},
        )


@router.post("/tasks/{task_id}/dependencies", response_model=Dict[str, Any], summary="Add DAG Task Dependency")
def add_task_dependency(
    task_id: str,
    req: BridgeDependencyCreateRequest,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Adds a DAG dependency; strictly rejects cycles via DFS ancestor detection."""
    client, _ = auth
    try:
        dep = service.add_task_dependency(client, task_id, req.depends_on_task_id)
        return {
            "id": dep.id,
            "task_id": dep.task_id,
            "depends_on_task_id": dep.depends_on_task_id,
            "dependency_type": dep.dependency_type,
        }
    except CyclicDependencyError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "CYCLIC_DEPENDENCY", "message": str(e)},
        )
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )


# =============================================================================
# 4. EVIDENCE, REVIEWS & BLOCKER REPORTING
# =============================================================================

@router.post("/tasks/{task_id}/evidence", response_model=BridgeEvidenceResponse, summary="Submit Task Evidence")
def submit_evidence(
    task_id: str,
    req: BridgeEvidenceSubmissionRequest,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(
        require_role(BridgeClientRole.IMPLEMENTER.value, BridgeClientRole.OWNER.value)
    ),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Submits real Git commit, test results, and file diffs upon completing a task."""
    client, token = auth
    try:
        evidence = service.submit_evidence(client, token, task_id, req)
        return BridgeEvidenceResponse(
            id=evidence.id,
            task_id=evidence.task_id,
            submitted_by_client_id=evidence.submitted_by_client_id,
            commit_hash=evidence.commit_hash,
            branch_name=evidence.branch_name,
            modified_files=evidence.modified_files,
            tests_passed=evidence.tests_passed,
            tests_failed=evidence.tests_failed,
            tests_skipped=evidence.tests_skipped,
            execution_duration_sec=evidence.execution_duration_sec,
            test_output_summary=evidence.test_output_summary,
            verification_status=evidence.verification_status,
            submitted_at=evidence.submitted_at,
        )
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PERMISSION_DENIED", "message": str(e)},
        )


@router.post("/tasks/{task_id}/blocker", response_model=BridgeTaskResponse, summary="Report Task Blocker")
def report_blocker(
    task_id: str,
    req: BridgeBlockerReportRequest,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Transitions a task to BLOCKED with structured error traces and diagnostic details."""
    client, token = auth
    try:
        task = service.report_blocker(client, token, task_id, req)
        return _task_to_response(task)
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PERMISSION_DENIED", "message": str(e)},
        )


@router.post("/tasks/{task_id}/review", response_model=BridgeReviewResponse, summary="Submit Strategic AI Review")
def submit_review(
    task_id: str,
    req: BridgeReviewSubmissionRequest,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(
        require_role(BridgeClientRole.STRATEGIC_REVIEWER.value, BridgeClientRole.OWNER.value)
    ),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """
    Submits independent strategic review critique (ChatGPT or Owner).
    CRITICAL: Strategic reviews NEVER substitute for Section 20 Owner HMAC sign-off.
    """
    client, token = auth
    try:
        review = service.submit_review(client, token, task_id, req)
        return BridgeReviewResponse(
            id=review.id,
            task_id=review.task_id,
            reviewer_client_id=review.reviewer_client_id,
            verdict=review.verdict,
            review_comments=review.review_comments,
            suggested_improvements=review.suggested_improvements,
            reviewed_at=review.reviewed_at,
        )
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PERMISSION_DENIED", "message": str(e)},
        )


@router.post("/approval-requests", response_model=BridgeApprovalRequestResponse, summary="Propose Sensitive Operation")
def create_approval_request(
    req: BridgeApprovalRequestCreate,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(get_bridge_auth),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """
    Submits a proposal for a sensitive operation (code release, deployment, config change)
    that requires human Owner cryptographic HMAC-SHA256 signature before execution.
    """
    client, token = auth
    try:
        result = service.create_approval_request(client, token, req)
        return BridgeApprovalRequestResponse(**result)
    except TaskNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TASK_NOT_FOUND", "message": str(e)},
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "PERMISSION_DENIED", "message": str(e)},
        )


# =============================================================================
# 5. ADMINISTRATIVE MANAGEMENT (OWNER ONLY)
# =============================================================================

@router.post(
    "/admin/clients",
    response_model=BridgeClientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register Bridge Client (Owner Only)",
)
def admin_register_client(
    req: BridgeClientCreateRequest,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(require_role(BridgeClientRole.OWNER.value)),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Registers a new Bridge Client (Owner authorization strictly required)."""
    client, _ = auth
    new_client = service.register_client(req)

    return BridgeClientResponse(
        id=new_client.id,
        client_name=new_client.client_name,
        client_role=new_client.client_role,
        description=new_client.description,
        is_active=new_client.is_active,
        rate_limit_per_minute=new_client.rate_limit_per_minute,
        created_at=new_client.created_at,
        updated_at=new_client.updated_at,
    )


@router.post(
    "/admin/tokens",
    response_model=BridgeTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate Client Token (Owner Only)",
)
def admin_create_client_token(
    client_id: str = Query(..., description="Target Bridge Client UUID"),
    token_req: BridgeTokenCreateRequest = ...,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(require_role(BridgeClientRole.OWNER.value)),
    service: CreatorBridgeService = Depends(get_bridge_service),
    db: Session = Depends(get_db),
):
    """Issues a cryptographically secure token for an active Bridge Client."""
    actor_client, _ = auth
    target_client = db.query(BridgeClient).filter(BridgeClient.id == client_id).first()
    if not target_client:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "CLIENT_NOT_FOUND", "message": f"Client '{client_id}' does not exist."},
        )

    token_obj, raw_token = service.create_client_token(client_id, token_req)

    return BridgeTokenResponse(
        token_id=token_obj.id,
        client_id=token_obj.client_id,
        token_name=token_obj.token_name,
        token_prefix=token_obj.token_prefix,
        raw_token=raw_token,  # ONLY returned upon generation!
        scopes=token_obj.scopes,
        expires_at=token_obj.expires_at,
        is_revoked=token_obj.is_revoked,
        created_at=token_obj.created_at,
    )


@router.post(
    "/admin/tokens/{token_id}/revoke",
    response_model=Dict[str, Any],
    summary="Revoke Client Token (Owner Only)",
)
def admin_revoke_token(
    token_id: str,
    auth: Tuple[BridgeClient, BridgeClientToken] = Depends(require_role(BridgeClientRole.OWNER.value)),
    service: CreatorBridgeService = Depends(get_bridge_service),
):
    """Immediately revokes an active Bridge Client token."""
    actor_client, _ = auth
    try:
        service.revoke_token(token_id, actor_client)
        return {"status": "SUCCESS", "message": f"Token '{token_id}' has been permanently revoked."}
    except AuthenticationFailedError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TOKEN_NOT_FOUND", "message": str(e)},
        )
