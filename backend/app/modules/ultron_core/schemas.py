"""
ULTRON Stage 6: Central Intelligence Schemas & Enums
Defines standard schemas for task states, objectives, intent analysis, core status, and build progression.
"""

from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime


class TaskStatus(str, Enum):
    """Explicit validated task lifecycle states."""
    CREATED = "CREATED"
    UNDERSTANDING = "UNDERSTANDING"
    ASSESSING = "ASSESSING"
    SEARCHING_SKILLS = "SEARCHING_SKILLS"
    LOADING_CONTEXT = "LOADING_CONTEXT"
    DISCOVERING_TOOLS = "DISCOVERING_TOOLS"
    PLANNING = "PLANNING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    OBSERVING = "OBSERVING"
    EVALUATING = "EVALUATING"
    RETRYING = "RETRYING"
    BLOCKED = "BLOCKED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskPriority(str, Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ErrorCategory(str, Enum):
    MODEL_FAILURE = "MODEL_FAILURE"
    SKILL_FAILURE = "SKILL_FAILURE"
    CONNECTOR_FAILURE = "CONNECTOR_FAILURE"
    PERMISSION_REJECTED = "PERMISSION_REJECTED"
    EXECUTION_FAILURE = "EXECUTION_FAILURE"
    DB_FAILURE = "DB_FAILURE"
    CONTEXT_OVERFLOW = "CONTEXT_OVERFLOW"
    TIMEOUT = "TIMEOUT"
    INVALID_STATE = "INVALID_STATE"
    UNEXPECTED_OUTPUT = "UNEXPECTED_OUTPUT"
    VERIFICATION_FAILURE = "VERIFICATION_FAILURE"


class IntentAnalysis(BaseModel):
    task_category: str = Field(..., description="E.g. general_query, coding, security, creative, system_admin")
    required_capabilities: List[str] = Field(default_factory=list)
    skill_domains: List[str] = Field(default_factory=list)
    complexity: int = Field(1, ge=1, le=5, description="Estimated complexity score 1-5")
    needs_clarification: bool = False
    is_simple_query: bool = False
    estimated_steps: int = 1
    security_implications: bool = False
    notes: Optional[str] = None


class ObjectiveSpec(BaseModel):
    objective_id: str
    user_request: str
    normalized_objective: str
    expected_result: Optional[str] = None
    constraints: List[str] = Field(default_factory=list)
    priority: TaskPriority = TaskPriority.NORMAL
    status: str = "ACTIVE"
    skill_candidates: List[str] = Field(default_factory=list)
    connector_candidates: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    verification_requirements: List[str] = Field(default_factory=list)


class TaskRecord(BaseModel):
    task_id: str
    parent_task_id: Optional[str] = None
    user_objective: str
    normalized_definition: Optional[str] = None
    status: TaskStatus = TaskStatus.CREATED
    priority: TaskPriority = TaskPriority.NORMAL
    current_step: Optional[str] = None
    selected_model: Optional[str] = None
    selected_skills: List[str] = Field(default_factory=list)
    selected_connectors: List[str] = Field(default_factory=list)
    approval_references: List[str] = Field(default_factory=list)
    execution_results: List[Dict[str, Any]] = Field(default_factory=list)
    errors: List[Dict[str, Any]] = Field(default_factory=list)
    recovery_attempts: int = 0
    verification_evidence: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class CoreStatus(BaseModel):
    identity_active: bool = True
    core_available: bool = True
    active_model: str = "configured"
    active_tasks_count: int = 0
    subsystem_health: Dict[str, str] = Field(default_factory=dict)
    owner_authorized: bool = True
    emergency_stop_engaged: bool = False


# Build Progression Simulator Schemas

class BuildStageStatus(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"


class BuildComponentStatus(str, Enum):
    IDLE = "IDLE"
    ACTIVE = "ACTIVE"
    DONE = "DONE"
    ERROR = "ERROR"
    FALLBACK = "FALLBACK"


class BuildEventType(str, Enum):
    INSPECTION = "INSPECTION"
    IMPLEMENTATION = "IMPLEMENTATION"
    TESTING = "TESTING"
    INTEGRATION = "INTEGRATION"
    ERROR = "ERROR"
    RECOVERY = "RECOVERY"
    VERIFICATION = "VERIFICATION"
    MANUAL_STATUS = "MANUAL_STATUS"


class BuildEventSource(str, Enum):
    TELEMETRY = "TELEMETRY"
    TEST = "TEST"
    GIT = "GIT"
    MANUAL = "MANUAL"
    DEMO = "DEMO"
