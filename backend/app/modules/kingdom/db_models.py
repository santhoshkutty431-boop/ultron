"""
ULTRON Stage 9: Kingdom Management, Agent Kingdom & Parallel Execution Database Models
Canonical database schema supporting:
- 18 Departments and Department Managers
- Central Management Agents & Dynamic Agent Registry (13 lifecycle states)
- Parallel Worker Instances and Isolated Execution Records
- Observational Operational Findings & Event Correlation
- Agent Evaluation Benchmarks & Version Regressions (18 Categories)
- Incident Management & Self-Recovery (9 Lifecycle States)
- Hardware & Resource Metrics
- Operational Reports with Evidence Tracking
"""

import datetime
import uuid
from enum import Enum
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


# =============================================================================
# ENUMS
# =============================================================================

class AgentLifecycleState(str, Enum):
    REGISTERED = "REGISTERED"
    AVAILABLE = "AVAILABLE"
    INITIALIZING = "INITIALIZING"
    ACTIVE = "ACTIVE"
    BUSY = "BUSY"
    IDLE = "IDLE"
    PAUSED = "PAUSED"
    DEGRADED = "DEGRADED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    RECOVERING = "RECOVERING"
    SUSPENDED = "SUSPENDED"
    RETIRED = "RETIRED"


class WorkerExecutionState(str, Enum):
    PENDING = "PENDING"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    CHECKPOINTING = "CHECKPOINTING"
    PAUSED = "PAUSED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    RECOVERING = "RECOVERING"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class IncidentSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFORMATIONAL = "INFORMATIONAL"


class IncidentLifecycleState(str, Enum):
    DETECTED = "DETECTED"
    CLASSIFYING = "CLASSIFYING"
    INVESTIGATING = "INVESTIGATING"
    CONTAINED = "CONTAINED"
    RECOVERY_PENDING = "RECOVERY_PENDING"
    RECOVERING = "RECOVERING"
    VERIFYING = "VERIFYING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


# =============================================================================
# 1. DEPARTMENT REGISTRY
# =============================================================================

class UltronDepartmentRecord(Base):
    """
    Represents one of the 18 organizational departments in ULTRON's Kingdom.
    """
    __tablename__ = "ultron_departments"

    department_id = Column(String(50), primary_key=True)  # e.g., "software_engineering", "cybersecurity"
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    manager_agent_id = Column(String(100), nullable=False)
    manager_name = Column(String(100), nullable=False)
    specialist_templates = Column(JSON, default=list)  # List of specialist template IDs
    capabilities = Column(JSON, default=list)  # Domain capabilities
    workload_count = Column(Integer, default=0)
    active_workers_count = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    @property
    def id(self) -> str:
        return self.department_id


# =============================================================================
# 2. DYNAMIC AGENT REGISTRY & LIFECYCLE
# =============================================================================

class UltronKingdomAgentRecord(Base):
    """
    Central registry of dynamically managed department managers and specialist agents.
    Tracks 13 lifecycle states, context and execution budgets, risk ceilings, and evaluation history.
    """
    __tablename__ = "ultron_kingdom_agents"

    agent_id = Column(String(100), primary_key=True)  # e.g., "specialist_android_developer"
    agent_name = Column(String(100), nullable=False)
    department_id = Column(String(50), ForeignKey("ultron_departments.department_id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(50), nullable=False)  # "MANAGER", "SPECIALIST", "CENTRAL_COORDINATOR", "CONVERSATION", "OBSERVER"
    version = Column(String(20), default="1.0.0")
    description = Column(Text, nullable=False)
    system_instructions = Column(Text, nullable=False)
    capabilities = Column(JSON, default=list)
    required_skills = Column(JSON, default=list)
    tool_permissions = Column(JSON, default=list)
    supported_models = Column(JSON, default=list)
    risk_ceiling = Column(String(50), default="WRITE")  # READ, WRITE, DESTRUCTIVE, EXTERNAL_ACTION
    context_budget = Column(Integer, default=16000)
    execution_budget_sec = Column(Integer, default=180)
    concurrency_limit = Column(Integer, default=5)
    current_state = Column(String(30), default=AgentLifecycleState.AVAILABLE.value, index=True)
    health_status = Column(String(30), default="HEALTHY")
    success_rate = Column(Float, default=1.0)
    total_tasks_completed = Column(Integer, default=0)
    total_tasks_failed = Column(Integer, default=0)
    last_evaluation_score = Column(Float, default=1.0)
    structured_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    @property
    def id(self) -> str:
        return self.agent_id


# =============================================================================
# 3. PARALLEL WORKER EXECUTION INSTANCES
# =============================================================================

class UltronWorkerRecord(Base):
    """
    Represents an isolated worker execution process running bounded tasks concurrently.
    Preserves checkpoints, scoped workspace, and resource allocations.
    """
    __tablename__ = "ultron_workers"

    worker_id = Column(String(64), primary_key=True, default=generate_uuid)
    mission_id = Column(String(100), nullable=False, index=True)
    task_id = Column(String(100), nullable=False, index=True)
    parent_task_id = Column(String(100), nullable=True)
    agent_id = Column(String(100), ForeignKey("ultron_kingdom_agents.agent_id"), nullable=False, index=True)
    department_id = Column(String(50), nullable=False, index=True)
    status = Column(String(30), default=WorkerExecutionState.PENDING.value, index=True)
    workspace_path = Column(String(500), nullable=True)
    allowed_tools = Column(JSON, default=list)
    allowed_skills = Column(JSON, default=list)
    resource_allocation = Column(JSON, default=dict)  # CPU, RAM, tokens
    checkpoint_data = Column(JSON, default=dict)
    last_checkpoint_id = Column(String(100), nullable=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    deadline = Column(DateTime(timezone=True), nullable=True)
    result_data = Column(JSON, default=dict)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    @property
    def id(self) -> str:
        return self.worker_id


# =============================================================================
# 4. OBSERVATIONAL TELEMETRY & EVENT CORRELATION
# =============================================================================

class UltronObservationRecord(Base):
    """
    Structured operational findings produced by the dedicated Observational Agent.
    Tracks agent collaboration, stalled work, anomalies, and recommendations.
    """
    __tablename__ = "ultron_observations"

    observation_id = Column(String(64), primary_key=True, default=generate_uuid)
    category = Column(String(50), nullable=False, index=True)  # AGENT, MISSION, WORKER, SYSTEM, INTELLIGENCE
    severity = Column(String(30), default="INFO")  # INFO, WARNING, ANOMALY, CRITICAL
    summary = Column(String(255), nullable=False)
    details = Column(Text, nullable=False)
    mission_id = Column(String(100), nullable=True, index=True)
    task_id = Column(String(100), nullable=True, index=True)
    agent_id = Column(String(100), nullable=True, index=True)
    worker_id = Column(String(64), nullable=True, index=True)
    correlation_id = Column(String(100), nullable=True, index=True)
    recommendations = Column(JSON, default=list)
    is_resolved = Column(Boolean, default=False)
    is_simulated = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    @property
    def id(self) -> str:
        return self.observation_id


# =============================================================================
# 5. AGENT EVALUATION ENGINE RECORDS
# =============================================================================

class UltronEvaluationRecord(Base):
    """
    Stores benchmark runs and evaluation scores across all 18 evaluation categories.
    Preserves version comparison, regression tracking, and release gate verdicts.
    """
    __tablename__ = "ultron_evaluations"

    evaluation_id = Column(String(64), primary_key=True, default=generate_uuid)
    agent_id = Column(String(100), ForeignKey("ultron_kingdom_agents.agent_id"), nullable=False, index=True)
    agent_version = Column(String(20), nullable=False)
    benchmark_name = Column(String(100), nullable=False, index=True)
    benchmark_version = Column(String(20), default="1.0.0")
    category_scores = Column(JSON, default=dict)  # Scores across 18 evaluation categories
    overall_score = Column(Float, nullable=False)
    passed_gate = Column(Boolean, default=True)
    regression_detected = Column(Boolean, default=False)
    evidence_data = Column(JSON, default=dict)
    evaluator_role = Column(String(50), default="SYSTEM_EVALUATOR")
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    @property
    def id(self) -> str:
        return self.evaluation_id


# =============================================================================
# 6. INCIDENT MANAGEMENT & SELF-RECOVERY RECORDS
# =============================================================================

class UltronIncidentRecord(Base):
    """
    Central incident tracking for failures, worker crashes, deadlocks, and recovery workflows.
    Enforces the 9-state lifecycle: DETECTED -> CLOSED.
    """
    __tablename__ = "ultron_incidents"

    incident_id = Column(String(64), primary_key=True, default=generate_uuid)
    title = Column(String(255), nullable=False)
    category = Column(String(50), nullable=False, index=True)  # WORKER_CRASH, AGENT_FAILURE, MISSION_STALL, RESOURCE, SECURITY
    severity = Column(String(30), default=IncidentSeverity.MEDIUM.value, index=True)
    current_state = Column(String(30), default=IncidentLifecycleState.DETECTED.value, index=True)
    mission_id = Column(String(100), nullable=True, index=True)
    affected_agent_id = Column(String(100), nullable=True, index=True)
    affected_worker_id = Column(String(64), nullable=True, index=True)
    root_cause = Column(Text, nullable=True)
    containment_action = Column(Text, nullable=True)
    recovery_action = Column(Text, nullable=True)
    recovery_checkpoint_id = Column(String(100), nullable=True)
    verification_evidence = Column(JSON, default=dict)
    timeline = Column(JSON, default=list)  # List of state transitions with timestamps
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    @property
    def id(self) -> str:
        return self.incident_id


# =============================================================================
# 7. RESOURCE METRICS & HARDWARE MONITORING
# =============================================================================

class UltronResourceRecord(Base):
    """
    Stores snapshots of hardware and resource metrics (CPU, RAM, GPU, storage, tokens, costs).
    """
    __tablename__ = "ultron_resource_metrics"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    cpu_percent = Column(Float, default=0.0)
    ram_used_mb = Column(Float, default=0.0)
    ram_total_mb = Column(Float, default=0.0)
    ram_percent = Column(Float, default=0.0)
    gpu_percent = Column(Float, nullable=True)
    gpu_memory_used_mb = Column(Float, nullable=True)
    storage_used_gb = Column(Float, default=0.0)
    storage_total_gb = Column(Float, default=0.0)
    active_workers = Column(Integer, default=0)
    running_missions = Column(Integer, default=0)
    total_tokens_consumed = Column(BigInteger, default=0)
    cumulative_cost_dollars = Column(Float, default=0.0)
    is_throttled = Column(Boolean, default=False)
    recorded_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


# =============================================================================
# 8. OPERATIONAL REPORTS
# =============================================================================

class UltronOperationalReportRecord(Base):
    """
    Stores traceable operational intelligence reports distinguishing verified facts vs. recommendations.
    """
    __tablename__ = "ultron_operational_reports"

    report_id = Column(String(64), primary_key=True, default=generate_uuid)
    report_type = Column(String(50), nullable=False, index=True)  # MISSION, AGENT_PERFORMANCE, DEPARTMENT, INCIDENT, RESOURCE
    title = Column(String(255), nullable=False)
    mission_id = Column(String(100), nullable=True, index=True)
    department_id = Column(String(50), nullable=True, index=True)
    verified_facts = Column(JSON, default=list)
    estimated_values = Column(JSON, default=dict)
    recommendations = Column(JSON, default=list)
    unresolved_issues = Column(JSON, default=list)
    evidence_data = Column(JSON, default=dict)
    generated_by = Column(String(100), default="ULTRON_CORE")
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    @property
    def id(self) -> str:
        return self.report_id
