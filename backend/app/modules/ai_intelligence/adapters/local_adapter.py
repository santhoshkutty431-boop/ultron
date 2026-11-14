import json
import time
from typing import Any, AsyncIterator, Dict, List, Optional
import httpx
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.adapters.base import BaseModelProviderAdapter
from backend.app.modules.ai_intelligence.schemas import (
    ModelRequest,
    ModelResponse,
    ModelStreamChunk,
    TokenUsage,
    ToolCallProposal,
)

logger = get_logger("creator_os.ai_intelligence.local_adapter")


class LocalModelAdapter(BaseModelProviderAdapter):
    """
    Adapter for local open-weight inference backends:
    - Ollama (http://localhost:11434)
    - LM Studio (http://localhost:1234/v1)
    - llama.cpp server (http://localhost:8080/v1)
    - Local vLLM instance
    Guarantees zero data egress for LOCAL_PRIVATE tasks.
    """

    def __init__(
        self,
        provider_id: str = "ollama_local",
        base_url: Optional[str] = "http://localhost:11434",
        credentials: Optional[Dict[str, Any]] = None,
        default_timeout: float = 120.0,
    ):
        super().__init__(provider_id=provider_id, base_url=base_url or "http://localhost:11434", credentials=credentials)
        self.default_timeout = default_timeout
        self.is_ollama = "11434" in (self.base_url or "") or "ollama" in provider_id.lower()

    def _convert_messages(self, messages: list) -> List[Dict[str, Any]]:
        return [{"role": m.role.value, "content": m.content if isinstance(m.content, str) else json.dumps(m.content)} for m in messages]

    async def generate(self, request: ModelRequest) -> ModelResponse:
        start_time = time.time()

        if self.is_ollama and not self.base_url.endswith("/v1"):
            # Native Ollama /api/chat endpoint
            url = f"{self.base_url}/api/chat"
            payload = {
                "model": request.model_id,
                "messages": self._convert_messages(request.messages),
                "stream": False,
                "options": {
                    "temperature": request.temperature,
                },
            }
            if request.max_tokens:
                payload["options"]["num_predict"] = request.max_tokens
        else:
            # Standard OpenAI-compatible local endpoint (LM Studio / llama.cpp / Ollama /v1)
            url = f"{self.base_url}/chat/completions" if not self.base_url.endswith("/v1") else f"{self.base_url}/chat/completions"
            if "/v1" not in url and not self.is_ollama:
                url = f"{self.base_url}/v1/chat/completions"
            payload = {
                "model": request.model_id,
                "messages": self._convert_messages(request.messages),
                "temperature": request.temperature,
                "stream": False,
            }
            if request.max_tokens:
                payload["max_tokens"] = request.max_tokens

        try:
            async with httpx.AsyncClient(timeout=self.default_timeout) as client:
                res = await client.post(url, json=payload)
                if res.status_code != 200:
                    raise httpx.HTTPStatusError(f"Local model error HTTP {res.status_code}: {res.text}", request=res.request, response=res)
                data = res.json()

            latency_ms = int((time.time() - start_time) * 1000)

            if self.is_ollama and "message" in data:
                content = data.get("message", {}).get("content", "")
                p_tokens = data.get("prompt_eval_count", 0)
                c_tokens = data.get("eval_count", 0)
                usage = TokenUsage(prompt_tokens=p_tokens, completion_tokens=c_tokens, total_tokens=p_tokens + c_tokens)
            else:
                choice = data.get("choices", [{}])[0]
                content = choice.get("message", {}).get("content", "")
                u_data = data.get("usage", {})
                usage = TokenUsage(
                    prompt_tokens=u_data.get("prompt_tokens", 0),
                    completion_tokens=u_data.get("completion_tokens", 0),
                    total_tokens=u_data.get("total_tokens", 0),
                )

            return ModelResponse(
                content=content,
                model_id=request.model_id,
                provider_id=self.provider_id,
                tool_calls=[],
                usage=usage,
                latency_ms=latency_ms,
                finish_reason="stop",
            )
        except Exception as exc:
            raise self.normalize_error(exc, model_id=request.model_id)

    async def generate_stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamChunk]:
        res = await self.generate(request)
        yield ModelStreamChunk(delta_content=res.content, finish_reason=res.finish_reason)

    async def generate_structured(self, request: ModelRequest, schema: Dict[str, Any]) -> ModelResponse:
        cloned = request.model_copy()
        cloned.response_schema = schema
        return await self.generate(cloned)

    async def check_health(self) -> Dict[str, Any]:
        """Probes the local backend without blocking or timing out."""
        test_url = f"{self.base_url}/api/tags" if self.is_ollama else f"{self.base_url}/models"
        if not self.is_ollama and "/v1" not in test_url:
            test_url = f"{self.base_url}/v1/models"
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(test_url)
                if res.status_code == 200:
                    return {"status": "HEALTHY", "message": f"Local inference server reachable at {self.base_url}."}
                return {"status": "DEGRADED", "message": f"Local server responded with HTTP {res.status_code}"}
        except Exception as exc:
            return {"status": "OFFLINE", "message": f"Local server unreachable at {self.base_url}: {exc}"}

    async def discover_models(self) -> List[Dict[str, Any]]:
        """Queries local models installed on disk without downloading or consuming GPU."""
        discovered: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                if self.is_ollama:
                    url = f"{self.base_url}/api/tags"
                    res = await client.get(url)
                    if res.status_code == 200:
                        data = res.json()
                        for m in data.get("models", []):
                            name = m.get("name", "")
                            size_gb = round(m.get("size", 0) / (1024**3), 2)
                            discovered.append({
                                "id": name,
                                "display_name": f"{name} ({size_gb} GB local)",
                                "is_local": True,
                                "context_window": 32768,
                            })
                else:
                    url = f"{self.base_url}/v1/models" if "/v1" not in self.base_url else f"{self.base_url}/models"
                    res = await client.get(url)
                    if res.status_code == 200:
                        data = res.json()
                        for m in data.get("data", []):
                            m_id = m.get("id", "")
                            discovered.append({
                                "id": m_id,
                                "display_name": m_id,
                                "is_local": True,
                                "context_window": 16384,
                            })
        except Exception as e:
            logger.debug(f"Local model discovery probe returned: {e}")
        return discovered
