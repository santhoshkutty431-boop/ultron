"""
CREATOR OS — Creator Bridge Pydantic v2 Schemas & Data Contracts
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class BridgeClientRole(str, Enum):
    STRATEGIC_REVIEWER = "STRATEGIC_REVIEWER"  # ChatGPT
    IMPLEMENTER = "IMPLEMENTER"                # Antigravity coding agent
    OPERATOR = "OPERATOR"                      # Local Creator OS operator
    OWNER = "OWNER"                            # Human Owner Admin


class BridgeTaskStatus(str, Enum):
    PROPOSED = "PROPOSED"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_REVIEW = "PENDING_REVIEW"
    CHANGES_REQUESTED = "CHANGES_REQUESTED"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class BridgeTaskPriority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class BridgeReviewVerdict(str, Enum):
    APPROVE = "APPROVE"
    REQUEST_CHANGES = "REQUEST_CHANGES"
    COMMENT = "COMMENT"
    REJECT = "REJECT"


# --- Client & Token Schemas ---

class BridgeClientCreateRequest(BaseModel):
    client_name: str = Field(..., min_length=3, max_length=100)
    client_role: BridgeClientRole
    description: Optional[str] = None
    rate_limit_per_minute: int = Field(default=60, ge=1, le=1000)


class BridgeClientResponse(BaseModel):
    id: str
    client_name: str
    client_role: str
    description: Optional[str] = None
    is_active: bool
    rate_limit_per_minute: int
    created_at: datetime
    updated_at: datetime


class BridgeTokenCreateRequest(BaseModel):
    token_name: str = Field(..., min_length=3, max_length=100)
    scopes: List[str] = Field(default_factory=list)
    expires_in_days: int = Field(default=30, ge=1, le=365)


class BridgeTokenResponse(BaseModel):
    token_id: str
    client_id: str
    token_name: str
    token_prefix: str
    raw_token: Optional[str] = None  # Returned ONLY upon generation!
    scopes: List[str]
    expires_at: datetime
    is_revoked: bool
    created_at: datetime


# --- Task Schemas ---

class BridgeTaskCreateRequest(BaseModel):
    project_id: Optional[str] = None
    title: str = Field(..., min_length=5, max_length=255)
    description: str = Field(..., min_length=10)
    phase: str = Field(default="DEVELOPMENT", max_length=50)
    priority: BridgeTaskPriority = BridgeTaskPriority.MEDIUM
    assigned_to_client_id: Optional[str] = None
    requirements: Optional[Dict[str, Any]] = None
    target_files: Optional[List[str]] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class BridgeTaskClaimRequest(BaseModel):
    lease_minutes: int = Field(default=30, ge=5, le=240)
    expected_version: Optional[int] = None


class BridgeTaskClaimResponse(BaseModel):
    task_id: str
    task_number: str
    status: str
    claimed_by_client_id: str
    claimed_at: datetime
    lease_expires_at: datetime
    version: int


class BridgeTaskHeartbeatRequest(BaseModel):
    lease_minutes: int = Field(default=30, ge=5, le=240)


class BridgeTaskTransitionRequest(BaseModel):
    new_status: BridgeTaskStatus
    expected_version: Optional[int] = None
    reason: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class BridgeTaskResponse(BaseModel):
    id: str
    task_number: str
    project_id: Optional[str] = None
    title: str
    description: str
    phase: str
    status: str
    priority: str
    created_by_client_id: str
    assigned_to_client_id: Optional[str] = None
    claimed_by_client_id: Optional[str] = None
    claimed_at: Optional[datetime] = None
    lease_expires_at: Optional[datetime] = None
    last_heartbeat_at: Optional[datetime] = None
    retry_count: int
    max_retries: int
    requirements: Optional[Dict[str, Any]] = None
    target_files: Optional[List[str]] = None
    idempotency_key: Optional[str] = None
    payload_hash: str
    version: int
    created_at: datetime
    updated_at: datetime


class BridgeTaskListResponse(BaseModel):
    tasks: List[BridgeTaskResponse]
    total_count: int


# --- Evidence Schemas ---

class BridgeEvidenceSubmissionRequest(BaseModel):
    commit_hash: str = Field(..., min_length=7, max_length=64)
    branch_name: str = Field(default="main", max_length=100)
    modified_files: List[str] = Field(..., min_length=1)
    tests_passed: int = Field(..., ge=0)
    tests_failed: int = Field(default=0, ge=0)
    tests_skipped: int = Field(default=0, ge=0)
    execution_duration_sec: float = Field(default=0.0, ge=0.0)
    test_output_summary: Optional[str] = None
    verification_status: str = Field(default="VERIFIED", max_length=50)


class BridgeEvidenceResponse(BaseModel):
    id: str
    task_id: str
    submitted_by_client_id: str
    commit_hash: str
    branch_name: str
    modified_files: List[str]
    tests_passed: int
    tests_failed: int
    tests_skipped: int
    execution_duration_sec: float
    test_output_summary: Optional[str] = None
    verification_status: str
    submitted_at: datetime


# --- Review Schemas ---

class BridgeReviewSubmissionRequest(BaseModel):
    verdict: BridgeReviewVerdict
    review_comments: str = Field(..., min_length=10)
    suggested_improvements: Optional[List[str]] = None


class BridgeReviewResponse(BaseModel):
    id: str
    task_id: str
    reviewer_client_id: str
    verdict: str
    review_comments: str
    suggested_improvements: Optional[List[str]] = None
    reviewed_at: datetime


# --- Blocker Report ---

class BridgeBlockerReportRequest(BaseModel):
    blocker_reason: str = Field(..., min_length=10)
    error_trace: Optional[str] = None
    environment_diagnostics: Optional[Dict[str, Any]] = None


# --- Project Status & Checkpoint Schemas ---

class BridgeProjectStatusResponse(BaseModel):
    project_name: str
    version: str
    git_head: str
    active_branch: str
    working_tree_clean: bool
    total_tests: int
    active_tasks_count: int
    pending_approvals_count: int
    providers_status: Dict[str, Any]
    database_engine: str
    timestamp: datetime


class BridgeCheckpointResponse(BaseModel):
    tag: str
    commit_hash: str
    description: str
    verified: bool


class BridgeDocumentResponse(BaseModel):
    name: str
    relative_path: str
    size_bytes: int
    content: str


# --- Approval & Dependency Schemas ---

class BridgeApprovalRequestCreate(BaseModel):
    task_id: Optional[str] = None
    operation_type: str = Field(..., min_length=3, max_length=100)
    summary: str = Field(..., min_length=5, max_length=255)
    justification: str = Field(..., min_length=10)
    payload: Optional[Dict[str, Any]] = None


class BridgeApprovalRequestResponse(BaseModel):
    request_id: str
    task_id: Optional[str] = None
    operation_type: str
    summary: str
    status: str
    created_by_client_id: str
    requires_hmac_signature: bool = True
    created_at: datetime


class BridgeDependencyCreateRequest(BaseModel):
    depends_on_task_id: str


class BridgePaginatedTaskListResponse(BaseModel):
    items: List[BridgeTaskResponse]
    total: int
    limit: int
    offset: int


class BridgeErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None


class BridgeErrorResponse(BaseModel):
    error: BridgeErrorDetail

