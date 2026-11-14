"""
ULTRON Stage 7: LangGraph Super Agent Runtime Schemas
Defines TypedGraphState, Guardian Decisions, Watchdog Health, Quality Verifications,
Specialist Manifests, Delegation Contracts, and Evolution Engine Contracts.
"""

from enum import Enum
from typing import Any, Dict, List, Optional, TypedDict
from pydantic import BaseModel, Field
from datetime import datetime


class GuardianDecision(str, Enum):
    ALLOW = "ALLOW"
    ALLOWED = "ALLOW"
    DENY = "DENY"
    BLOCKED = "DENY"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    REQUIRES_APPROVAL = "REQUIRE_APPROVAL"
    DEFER = "DEFER"
    MODIFY_AND_RECHECK = "MODIFY_AND_RECHECK"


class WatchdogHealthStatus(str, Enum):
    HEALTHY = "HEALTHY"
    SLOW = "SLOW"
    STALLED = "STALLED"
    UNRESPONSIVE = "UNRESPONSIVE"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
    DEGRADED = "STALLED"


class QualityVerdict(str, Enum):
    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    FAILED = "FAILED"
    REJECTED = "FAILED"
    NEEDS_HUMAN_REVIEW = "NEEDS_HUMAN_REVIEW"


class SpecialistDomain(str, Enum):
    SOFTWARE_ENGINEERING = "software_engineering"
    RESEARCH_ANALYSIS = "research_analysis"
    DATA_SCIENCE = "data_science"
    CREATIVE_MEDIA = "creative_media"
    SYSTEM_ADMIN = "system_admin"
    SECURITY_ANALYSIS = "security_analysis"
    DOCUMENTATION = "documentation_communication"
    DOCUMENTATION_COMMUNICATION = "documentation_communication"
    GENERAL_PRODUCTIVITY = "general_productivity"


class MissionStatusEnum(str, Enum):
    INITIATED = "INITIATED"
    UNDERSTANDING = "UNDERSTANDING"
    PLANNING = "PLANNING"
    DELEGATING = "DELEGATING"
    EXECUTING = "EXECUTING"
    ACTIVE = "ACTIVE"
    OBSERVING = "OBSERVING"
    EVALUATING = "EVALUATING"
    RETRYING = "RETRYING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    PAUSED = "PAUSED"       # Deliberately suspended by user
    BLOCKED = "BLOCKED"     # Halted due to dependency/permission/resource
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


# ---------------------------------------------------------
# LangGraph Typed Mission State
# ---------------------------------------------------------

class UltronMissionState(TypedDict, total=False):
    """
    Typed graph execution state for LangGraph Super Agent Runtime.
    Passed between graph nodes during mission execution.
    """
    mission_id: str
    task_id: str
    user_objective: str
    interpreted_objective: str
    mission_status: str
    is_simple_query: bool
    fast_response: Optional[str]
    complexity: int
    constraints: List[str]
    selected_skills: List[str]
    authorized_tools: List[Dict[str, Any]]
    mission_plan: List[Dict[str, Any]]
    assigned_specialists: List[str]
    delegated_tasks: List[Dict[str, Any]]
    execution_results: List[Dict[str, Any]]
    guardian_verdict: str
    guardian_reasons: List[str]
    watchdog_status: str
    quality_verdict: str
    quality_evidence: List[Dict[str, Any]]
    final_report: Optional[str]
    errors: List[Dict[str, Any]]
    retry_count: int
    max_retries: int
    mission_checkpoint_id: Optional[str]
    correlation_id: str
    graph_step_count: int


# ---------------------------------------------------------
# Specialist Manifest & Delegation Schemas
# ---------------------------------------------------------

class SpecialistAgentManifest(BaseModel):
    agent_id: str
    agent_name: str
    description: str
    domain: SpecialistDomain
    version: str = "1.0.0"
    system_instructions: str
    allowed_skills: List[str] = Field(default_factory=list)
    allowed_tools: List[str] = Field(default_factory=list)
    supported_task_types: List[str] = Field(default_factory=list)
    permissions: List[str] = Field(default_factory=lambda: ["READ", "WRITE"])
    risk_ceiling: str = "WRITE"  # DESTRUCTIVE or EXTERNAL_ACTION requires Section 20 approval
    maximum_execution_time_sec: int = 120
    maximum_token_budget: int = 16000
    maximum_retries: int = 3
    maximum_delegation_depth: int = 2
    is_active: bool = True
    health_status: str = "HEALTHY"

    @property
    def id(self) -> str:
        return self.agent_id

    @property
    def name(self) -> str:
        return self.agent_name

    @property
    def skills(self) -> List[str]:
        return self.allowed_skills

    @property
    def max_concurrency(self) -> int:
        return self.maximum_delegation_depth


class DelegationContract(BaseModel):
    mission_id: str = ""
    task_id: str = ""
    assigned_agent_id: str = ""
    objective: str = ""
    contract_id: Optional[str] = None
    step_id: Optional[str] = None
    specialist_id: Optional[str] = None
    domain: Optional[SpecialistDomain] = None
    assigned_task: Optional[str] = None
    permitted_tools: List[str] = Field(default_factory=list)
    max_duration_seconds: int = 120
    constraints: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    input_data: Dict[str, Any] = Field(default_factory=dict)
    allowed_skills: List[str] = Field(default_factory=list)
    allowed_tools: List[str] = Field(default_factory=list)
    permission_scope: List[str] = Field(default_factory=list)
    token_budget: int = 8000
    verification_requirements: List[str] = Field(default_factory=list)

    def model_post_init(self, __context: Any) -> None:
        if not self.assigned_agent_id and self.specialist_id:
            self.assigned_agent_id = self.specialist_id
        if not self.objective and self.assigned_task:
            self.objective = self.assigned_task
        if not self.allowed_tools and self.permitted_tools:
            self.allowed_tools = list(self.permitted_tools)


class SpecialistTaskResult(BaseModel):
    task_id: str
    assigned_agent_id: str
    status: str = "SUCCESS"  # SUCCESS, FAILED, PARTIAL, BLOCKED
    findings: str = ""
    contract_id: Optional[str] = None
    tools_used: List[str] = Field(default_factory=list)
    completed_actions: List[Dict[str, Any]] = Field(default_factory=list)
    evidence_references: List[str] = Field(default_factory=list)
    unresolved_issues: List[str] = Field(default_factory=list)
    failures: List[Dict[str, Any]] = Field(default_factory=list)
    tokens_used: int = 0
    execution_time_ms: float = 0.0

    @property
    def success(self) -> bool:
        return self.status == "SUCCESS"

    @property
    def specialist_id(self) -> str:
        return self.assigned_agent_id

    @property
    def deliverables(self) -> List[Dict[str, Any]]:
        return self.completed_actions

    @property
    def evidence(self) -> List[str]:
        return self.evidence_references


# ---------------------------------------------------------
# Future Evolution Engine Contracts (Stage 12 Forward Compatibility)
# ---------------------------------------------------------

class UpgradeProposal(BaseModel):
    proposal_id: str
    detected_problem: str = ""
    affected_component: str = ""
    current_version: str = "1.0.0"
    proposed_change: str = ""
    expected_improvement: str = ""
    proposed_by: Optional[str] = None
    domain: Optional[SpecialistDomain] = None
    changes: List[Any] = Field(default_factory=list)
    rationale: Optional[str] = None
    risks: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    rollback_plan: str = "Revert git commit"
    approval_requirement: str = "OWNER_ONLY"
    status: str = "PROPOSED"


class CandidateChange(BaseModel):
    candidate_id: str = Field(default_factory=lambda: f"cand_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}")
    proposal_id: str = "prop_default"
    isolated_workspace: str = "/tmp/evolution_sandbox"
    source_revision: str = "HEAD"
    component: Optional[str] = None
    change_type: Optional[str] = None
    diff: Optional[str] = None
    risk_score: float = 0.0
    modified_files: List[str] = Field(default_factory=list)
    change_summary: str = ""
    build_evidence: Optional[str] = None
    test_evidence: Optional[str] = None
    security_evidence: Optional[str] = None


class UpgradeVerification(BaseModel):
    verification_id: str = Field(default_factory=lambda: f"ver_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}")
    candidate_id: str = "cand_default"
    proposal_id: Optional[str] = None
    verifier: Optional[str] = None
    benchmark_score: float = 1.0
    regression_detected: bool = False
    approved: bool = True
    test_results: Dict[str, Any] = Field(default_factory=dict)
    regression_results: Dict[str, Any] = Field(default_factory=dict)
    security_results: Dict[str, Any] = Field(default_factory=dict)
    reviewer: str = "GUARDIAN_INDEPENDENT"
    decision: str = "PENDING_OWNER_RELEASE"
    evidence_references: List[str] = Field(default_factory=list)
