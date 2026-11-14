from abc import ABC, abstractmethod
import time
from typing import Any, AsyncIterator, Dict, List, Optional
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.schemas import (
    ModelCapability,
    ModelProviderError,
    ModelRequest,
    ModelResponse,
    ModelStreamChunk,
    ToolCallProposal,
)

logger = get_logger("creator_os.ai_intelligence.adapter")


class BaseModelProviderAdapter(ABC):
    """
    Abstract universal adapter for AI model providers.
    Every provider adapter normalizes provider-specific payloads and error formats
    into ULTRON's standardized ModelRequest, ModelResponse, and ToolCallProposal representations.
    """

    def __init__(
        self,
        provider_id: str,
        base_url: Optional[str] = None,
        credentials: Optional[Dict[str, Any]] = None,
    ):
        self.provider_id = provider_id
        self.base_url = base_url.rstrip("/") if base_url else None
        self.credentials = credentials or {}

    @abstractmethod
    async def generate(self, request: ModelRequest) -> ModelResponse:
        """Executes a standard non-streaming generation request."""
        pass

    @abstractmethod
    async def generate_stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamChunk]:
        """Executes a streaming generation request yielding token / tool chunks."""
        pass

    @abstractmethod
    async def generate_structured(
        self,
        request: ModelRequest,
        schema: Dict[str, Any],
    ) -> ModelResponse:
        """Executes generation with JSON schema enforcement."""
        pass

    @abstractmethod
    async def check_health(self) -> Dict[str, Any]:
        """Checks connectivity, authentication, and endpoint health."""
        pass

    @abstractmethod
    async def discover_models(self) -> List[Dict[str, Any]]:
        """Queries the provider endpoint for available and verified models."""
        pass

    def normalize_tool_call(self, raw_call: Dict[str, Any]) -> ToolCallProposal:
        """Converts raw provider tool call representation to normalized ToolCallProposal."""
        call_id = str(raw_call.get("id") or f"call_{int(time.time()*1000)}")
        name = str(raw_call.get("name") or raw_call.get("function", {}).get("name", "unknown_tool"))
        args = raw_call.get("arguments") or raw_call.get("function", {}).get("arguments", {})
        if isinstance(args, str):
            import json
            try:
                args = json.loads(args)
            except Exception:
                args = {"raw_arguments": args}
        return ToolCallProposal(id=call_id, name=name, arguments=args if isinstance(args, dict) else {})

    def normalize_error(self, exc: Exception, model_id: str = "unknown") -> ModelProviderError:
        """Normalizes external HTTP and SDK exceptions into ULTRON standard error hierarchy."""
        from backend.app.modules.ai_intelligence.schemas import (
            ModelAuthError,
            ModelContextOverflowError,
            ModelRateLimitError,
            ModelTimeoutError,
            ModelUnavailableError,
        )

        msg = str(exc)
        lowered = msg.lower()

        if "401" in lowered or "unauthorized" in lowered or "invalid api key" in lowered or "forbidden" in lowered:
            return ModelAuthError(f"Authentication failed: {msg}", provider_id=self.provider_id, model_id=model_id, status_code=401)
        if "429" in lowered or "rate limit" in lowered or "quota exceeded" in lowered:
            return ModelRateLimitError(f"Rate limit exceeded: {msg}", provider_id=self.provider_id, model_id=model_id, status_code=429)
        if "context length" in lowered or "maximum context" in lowered or "tokens exceed" in lowered:
            return ModelContextOverflowError(f"Context overflow: {msg}", provider_id=self.provider_id, model_id=model_id, status_code=400)
        if "timeout" in lowered or "timed out" in lowered:
            return ModelTimeoutError(f"Request timed out: {msg}", provider_id=self.provider_id, model_id=model_id, status_code=504)
        if "connection refused" in lowered or "502" in lowered or "503" in lowered or "service unavailable" in lowered:
            return ModelUnavailableError(f"Provider unavailable: {msg}", provider_id=self.provider_id, model_id=model_id, status_code=503)

        return ModelProviderError(f"Provider error: {msg}", provider_id=self.provider_id, model_id=model_id)
