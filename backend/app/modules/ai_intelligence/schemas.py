from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


# -----------------------------------------------------------------------------
# Role & Profile Enums
# -----------------------------------------------------------------------------

class MessageRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class TaskProfile(str, Enum):
    """
    Configurable routing policies indicating the primary requirement of a task.
    These are dynamic selection profiles, NOT hardcoded model names.
    """
    FAST = "FAST"                      # Lightweight classification, direct Q&A, low latency
    REASONING = "REASONING"            # Multi-step planning, deep analysis, complex logic
    CODING = "CODING"                  # Software development, syntax, architecture, debugging
    VISION = "VISION"                  # Image & visual document understanding
    MULTIMODAL = "MULTIMODAL"          # Audio, video, and cross-modal processing
    LOCAL_PRIVATE = "LOCAL_PRIVATE"    # Strictly local execution (Ollama, LM Studio), no egress
    DEFENSIVE_SECURITY = "DEFENSIVE_SECURITY"  # Security auditing, log analysis, threat modeling
    FALLBACK = "FALLBACK"              # Emergency disaster recovery routing


class ModelModality(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"


class ProviderType(str, Enum):
    OPENAI_COMPATIBLE = "openai_compatible"
    GEMINI = "gemini"
    ANTHROPIC = "anthropic"
    OLLAMA = "ollama"
    LM_STUDIO = "lm_studio"
    LOCAL_GENERIC = "local_generic"
    MOCK = "mock"
    INSTABOX_CLUSTER = "instabox_cluster"


class ProviderHealthStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"
    UNCONFIGURED = "UNCONFIGURED"


# -----------------------------------------------------------------------------
# Normalized Payload Models
# -----------------------------------------------------------------------------

class ToolCallProposal(BaseModel):
    """
    Normalized representation of a tool call proposed by an LLM.
    THE LLM DOES NOT EXECUTE TOOLS DIRECTLY.
    """
    id: str = Field(..., description="Unique tool call proposal ID")
    name: str = Field(..., description="Target tool identifier from Universal Connectors Hub")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Parsed JSON arguments")


class TokenUsage(BaseModel):
    """Normalized token accounting for cost tracking and context management."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class Message(BaseModel):
    role: MessageRole
    content: Union[str, List[Dict[str, Any]]]
    name: Optional[str] = None
    tool_call_id: Optional[str] = None
    tool_calls: List[ToolCallProposal] = Field(default_factory=list)


class ModelCapability(BaseModel):
    """Verified capabilities and constraints of a registered model."""
    context_window: int = 8192
    modalities: List[ModelModality] = Field(default_factory=lambda: [ModelModality.TEXT])
    supports_tools: bool = True
    supports_structured: bool = True
    supports_streaming: bool = True
    supports_reasoning: bool = False
    is_local: bool = False
    pricing_prompt_1k: float = 0.0
    pricing_completion_1k: float = 0.0
    verification_source: str = "DECLARED"  # DECLARED, DISCOVERED, VERIFIED_TESTED


class ModelRequest(BaseModel):
    """Standardized model-independent request payload."""
    messages: List[Message]
    model_id: str = ""
    temperature: float = 0.7
    max_tokens: Optional[int] = None
    tools: List[Dict[str, Any]] = Field(default_factory=list)
    response_schema: Optional[Dict[str, Any]] = None
    stream: bool = False
    stop_sequences: List[str] = Field(default_factory=list)
    task_profile: TaskProfile = TaskProfile.REASONING
    context_budget_tokens: int = 8000
    correlation_id: Optional[str] = None


class ModelResponse(BaseModel):
    """Standardized model-independent response payload."""
    content: str = ""
    model_id: str
    provider_id: str
    tool_calls: List[ToolCallProposal] = Field(default_factory=list)
    usage: TokenUsage = Field(default_factory=TokenUsage)
    finish_reason: str = "stop"
    latency_ms: int = 0
    estimated_cost: float = 0.0
    is_fallback: bool = False
    fallback_chain: List[str] = Field(default_factory=list)
    routing_rationale: Optional[str] = None


class ModelStreamChunk(BaseModel):
    """Normalized streaming token or tool call chunk."""
    delta_content: str = ""
    delta_tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    finish_reason: Optional[str] = None


# -----------------------------------------------------------------------------
# Standard Error Hierarchy
# -----------------------------------------------------------------------------

class ModelProviderError(Exception):
    """Base exception for all Model Provider Layer errors."""
    def __init__(self, message: str, provider_id: str = "unknown", model_id: str = "unknown", status_code: Optional[int] = None):
        super().__init__(message)
        self.message = message
        self.provider_id = provider_id
        self.model_id = model_id
        self.status_code = status_code


class ModelAuthError(ModelProviderError):
    """Authentication or authorization failure (invalid API key, expired token). NOT RETRYABLE."""
    pass


class ModelRateLimitError(ModelProviderError):
    """Provider rate limit or quota exceeded."""
    pass


class ModelContextOverflowError(ModelProviderError):
    """Prompt exceeds the model's verified context window."""
    pass


class ModelUnavailableError(ModelProviderError):
    """Provider endpoint offline, connection refused, or circuit breaker open."""
    pass


class ModelTimeoutError(ModelProviderError):
    """Request exceeded configured timeout."""
    pass


class ModelUnsupportedCapabilityError(ModelProviderError):
    """Requested feature (e.g. vision, tool-calling) is not supported by the model."""
    pass


class ModelBudgetExceededError(ModelProviderError):
    """Hard financial spending limit or token allocation cap reached. NOT RETRYABLE."""
    pass
