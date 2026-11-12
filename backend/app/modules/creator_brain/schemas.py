import datetime
import enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LanguageMode(str, enum.Enum):
    TAMIL = "ta"
    ENGLISH = "en"
    TANGLISH = "ta-en"
    UNKNOWN = "unknown"


class ProjectType(str, enum.Enum):
    ORIGINAL_CREATION = "ORIGINAL_CREATION"
    LONG_TO_SHORTS = "LONG_TO_SHORTS"


class IntentCategory(str, enum.Enum):
    CREATE_ORIGINAL_VIDEO = "CREATE_ORIGINAL_VIDEO"
    REPURPOSE_LONG_VIDEO = "REPURPOSE_LONG_VIDEO"
    EDIT_CLIP = "EDIT_CLIP"
    REQUEST_APPROVAL = "REQUEST_APPROVAL"
    QUERY_STATUS = "QUERY_STATUS"
    MANAGE_MEMORY = "MANAGE_MEMORY"
    CONTINUE_EPISODE = "CONTINUE_EPISODE"
    PREPARE_DAILY_CONTENT = "PREPARE_DAILY_CONTENT"
    CREATE_SERIES = "CREATE_SERIES"
    SHOW_PENDING_REELS = "SHOW_PENDING_REELS"
    AUDIENCE_COMMENTS = "AUDIENCE_COMMENTS"
    ANALYZE_REELS = "ANALYZE_REELS"
    CREATE_ENTERTAINMENT_CONCEPT = "CREATE_ENTERTAINMENT_CONCEPT"
    UNKNOWN = "UNKNOWN"


class StepStatus(str, enum.Enum):
    PENDING = "PENDING"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED_UNCONFIGURED = "BLOCKED_UNCONFIGURED"
    REJECTED_BY_POLICY = "REJECTED_BY_POLICY"


class IntentRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="Natural language prompt in Tamil, English, or Tanglish")
    project_id: Optional[str] = Field(None, description="Associated project ID if applicable")
    preferred_language: Optional[LanguageMode] = Field(None, description="Explicit language preference if specified")


class ValidatedIntent(BaseModel):
    category: IntentCategory
    raw_prompt: str
    detected_language: LanguageMode
    target_duration_seconds: int = 45
    project_type: Optional[ProjectType] = None
    extracted_topic: Optional[str] = None
    clarification_needed: Optional[str] = None
    confidence: float = 1.0


class PlanStep(BaseModel):
    id: str
    name: str
    tool_name: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    dependencies: List[str] = Field(default_factory=list)
    status: StepStatus = StepStatus.PENDING
    assigned_provider: Optional[str] = None
    estimated_cost: float = 0.0
    error_message: Optional[str] = None
    output_artifact_ref: Optional[str] = None


class TaskPlan(BaseModel):
    plan_id: str
    intent: ValidatedIntent
    steps: List[PlanStep]
    status: StepStatus = StepStatus.PENDING
    created_at: datetime.datetime = Field(default_factory=lambda: datetime.datetime.now(datetime.timezone.utc))
    total_estimated_cost: float = 0.0


class MemoryItem(BaseModel):
    id: Optional[str] = None
    category: str
    key: str
    content: str
    confidence: float = 1.0
    is_owner_approved: bool = True


class CreatorCommandResponse(BaseModel):
    trace_id: str
    intent: ValidatedIntent
    plan: Optional[TaskPlan] = None
    status: str
    message: str
    is_configured: bool
    missing_configurations: List[str] = Field(default_factory=list)
    data: Optional[Dict[str, Any]] = None
