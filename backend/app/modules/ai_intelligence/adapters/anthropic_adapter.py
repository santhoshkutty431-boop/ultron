import json
import time
from typing import Any, AsyncIterator, Dict, List, Optional
import httpx
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.adapters.base import BaseModelProviderAdapter
from backend.app.modules.ai_intelligence.schemas import (
    MessageRole,
    ModelRequest,
    ModelResponse,
    ModelStreamChunk,
    TokenUsage,
    ToolCallProposal,
)

logger = get_logger("creator_os.ai_intelligence.anthropic_adapter")


class AnthropicAdapter(BaseModelProviderAdapter):
    """
    Adapter for Anthropic Claude Messages API (/v1/messages).
    """

    def __init__(
        self,
        provider_id: str = "anthropic",
        base_url: Optional[str] = "https://api.anthropic.com/v1",
        credentials: Optional[Dict[str, Any]] = None,
        default_timeout: float = 60.0,
    ):
        super().__init__(provider_id=provider_id, base_url=base_url or "https://api.anthropic.com/v1", credentials=credentials)
        self.default_timeout = default_timeout

    def _get_headers(self) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        api_key = self.credentials.get("api_key")
        if api_key:
            headers["x-api-key"] = api_key
        return headers

    def _format_payload(self, request: ModelRequest) -> Dict[str, Any]:
        system_prompts = []
        messages = []

        for m in request.messages:
            if m.role == MessageRole.SYSTEM:
                system_prompts.append(m.content if isinstance(m.content, str) else json.dumps(m.content))
            elif m.role == MessageRole.USER:
                messages.append({"role": "user", "content": m.content})
            elif m.role == MessageRole.ASSISTANT:
                content_blocks = []
                if m.content:
                    content_blocks.append({"type": "text", "text": str(m.content)})
                if m.tool_calls:
                    for tc in m.tool_calls:
                        content_blocks.append({"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.arguments})
                messages.append({"role": "assistant", "content": content_blocks})
            elif m.role == MessageRole.TOOL:
                messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": m.tool_call_id or "tool_call_id",
                        "content": str(m.content),
                    }],
                })

        payload: Dict[str, Any] = {
            "model": request.model_id,
            "messages": messages,
            "max_tokens": request.max_tokens or 4096,
            "temperature": request.temperature,
        }

        if system_prompts:
            payload["system"] = "\n\n".join(system_prompts)

        if request.tools:
            tools_list = []
            for t in request.tools:
                schema = t.get("parameters") or t.get("input_schema") or {"type": "object", "properties": {}}
                tools_list.append({
                    "name": t.get("name") or t.get("tool_id"),
                    "description": t.get("description", ""),
                    "input_schema": schema,
                })
            payload["tools"] = tools_list

        return payload

    async def generate(self, request: ModelRequest) -> ModelResponse:
        start_time = time.time()
        url = f"{self.base_url}/messages"
        payload = self._format_payload(request)

        try:
            async with httpx.AsyncClient(timeout=self.default_timeout) as client:
                res = await client.post(url, headers=self._get_headers(), json=payload)
                if res.status_code != 200:
                    raise httpx.HTTPStatusError(f"HTTP {res.status_code}: {res.text}", request=res.request, response=res)
                data = res.json()

            latency_ms = int((time.time() - start_time) * 1000)
            content_blocks = data.get("content", [])

            text_content = ""
            tool_calls: List[ToolCallProposal] = []

            for block in content_blocks:
                b_type = block.get("type")
                if b_type == "text":
                    text_content += block.get("text", "")
                elif b_type == "tool_use":
                    tool_calls.append(ToolCallProposal(
                        id=block.get("id", f"call_{int(time.time()*1000)}"),
                        name=block.get("name", "tool"),
                        arguments=block.get("input", {}),
                    ))

            usage_data = data.get("usage", {})
            usage = TokenUsage(
                prompt_tokens=usage_data.get("input_tokens", 0),
                completion_tokens=usage_data.get("output_tokens", 0),
                total_tokens=usage_data.get("input_tokens", 0) + usage_data.get("output_tokens", 0),
            )

            return ModelResponse(
                content=text_content,
                model_id=request.model_id,
                provider_id=self.provider_id,
                tool_calls=tool_calls,
                usage=usage,
                finish_reason=data.get("stop_reason", "end_turn"),
                latency_ms=latency_ms,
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
        api_key = self.credentials.get("api_key")
        if not api_key:
            return {"status": "UNCONFIGURED", "message": "Anthropic API key is not configured."}
        return {"status": "HEALTHY", "message": "Anthropic provider configured."}

    async def discover_models(self) -> List[Dict[str, Any]]:
        return [
            {"id": "claude-3-5-sonnet-20241022", "display_name": "Claude 3.5 Sonnet", "is_local": False, "context_window": 200000},
            {"id": "claude-3-5-haiku-20241022", "display_name": "Claude 3.5 Haiku", "is_local": False, "context_window": 200000},
            {"id": "claude-3-opus-20240229", "display_name": "Claude 3 Opus", "is_local": False, "context_window": 200000},
        ]
