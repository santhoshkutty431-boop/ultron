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

logger = get_logger("creator_os.ai_intelligence.openai_adapter")


class OpenAICompatibleAdapter(BaseModelProviderAdapter):
    """
    Universal adapter for OpenAI-compatible REST endpoints.
    Compatible with OpenAI, Groq, Together AI, DeepSeek, OpenRouter, vLLM, and local llama.cpp.
    """

    def __init__(
        self,
        provider_id: str = "openai",
        base_url: Optional[str] = "https://api.openai.com/v1",
        credentials: Optional[Dict[str, Any]] = None,
        default_timeout: float = 60.0,
    ):
        super().__init__(provider_id=provider_id, base_url=base_url or "https://api.openai.com/v1", credentials=credentials)
        self.default_timeout = default_timeout

    def _get_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        api_key = self.credentials.get("api_key")
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        org_id = self.credentials.get("organization_id")
        if org_id:
            headers["OpenAI-Organization"] = org_id
        return headers

    def _convert_messages(self, messages: list) -> List[Dict[str, Any]]:
        converted = []
        for m in messages:
            msg_dict: Dict[str, Any] = {"role": m.role.value, "content": m.content}
            if m.name:
                msg_dict["name"] = m.name
            if m.tool_call_id:
                msg_dict["tool_call_id"] = m.tool_call_id
            if m.tool_calls:
                msg_dict["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                    }
                    for tc in m.tool_calls
                ]
            converted.append(msg_dict)
        return converted

    def _convert_tools(self, tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        formatted = []
        for t in tools:
            schema = t.get("parameters") or t.get("input_schema") or {"type": "object", "properties": {}}
            formatted.append({
                "type": "function",
                "function": {
                    "name": t.get("name") or t.get("tool_id"),
                    "description": t.get("description", ""),
                    "parameters": schema,
                },
            })
        return formatted

    async def generate(self, request: ModelRequest) -> ModelResponse:
        start_time = time.time()
        url = f"{self.base_url}/chat/completions"
        payload: Dict[str, Any] = {
            "model": request.model_id,
            "messages": self._convert_messages(request.messages),
            "temperature": request.temperature,
            "stream": False,
        }
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens
        if request.tools:
            payload["tools"] = self._convert_tools(request.tools)
            payload["tool_choice"] = "auto"
        if request.stop_sequences:
            payload["stop"] = request.stop_sequences

        try:
            async with httpx.AsyncClient(timeout=self.default_timeout) as client:
                res = await client.post(url, headers=self._get_headers(), json=payload)
                if res.status_code != 200:
                    raise httpx.HTTPStatusError(f"HTTP {res.status_code}: {res.text}", request=res.request, response=res)
                data = res.json()

            latency_ms = int((time.time() - start_time) * 1000)
            choice = data.get("choices", [{}])[0]
            message_data = choice.get("message", {})
            content = message_data.get("content") or ""

            # Parse tool proposals
            tool_calls = []
            if "tool_calls" in message_data and message_data["tool_calls"]:
                for tc in message_data["tool_calls"]:
                    tool_calls.append(self.normalize_tool_call(tc))

            usage_data = data.get("usage", {})
            usage = TokenUsage(
                prompt_tokens=usage_data.get("prompt_tokens", 0),
                completion_tokens=usage_data.get("completion_tokens", 0),
                total_tokens=usage_data.get("total_tokens", 0),
            )

            return ModelResponse(
                content=content,
                model_id=request.model_id,
                provider_id=self.provider_id,
                tool_calls=tool_calls,
                usage=usage,
                finish_reason=choice.get("finish_reason", "stop"),
                latency_ms=latency_ms,
            )
        except Exception as exc:
            raise self.normalize_error(exc, model_id=request.model_id)

    async def generate_stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamChunk]:
        url = f"{self.base_url}/chat/completions"
        payload: Dict[str, Any] = {
            "model": request.model_id,
            "messages": self._convert_messages(request.messages),
            "temperature": request.temperature,
            "stream": True,
        }
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens

        try:
            async with httpx.AsyncClient(timeout=self.default_timeout) as client:
                async with client.stream("POST", url, headers=self._get_headers(), json=payload) as response:
                    async for line in response.aiter_lines():
                        if not line or not line.startswith("data: "):
                            continue
                        raw_data = line[6:].strip()
                        if raw_data == "[DONE]":
                            break
                        try:
                            chunk_json = json.loads(raw_data)
                            delta = chunk_json.get("choices", [{}])[0].get("delta", {})
                            delta_content = delta.get("content") or ""
                            delta_tools = delta.get("tool_calls") or []
                            finish = chunk_json.get("choices", [{}])[0].get("finish_reason")
                            yield ModelStreamChunk(delta_content=delta_content, delta_tool_calls=delta_tools, finish_reason=finish)
                        except json.JSONDecodeError:
                            continue
        except Exception as exc:
            raise self.normalize_error(exc, model_id=request.model_id)

    async def generate_structured(
        self,
        request: ModelRequest,
        schema: Dict[str, Any],
    ) -> ModelResponse:
        cloned = request.model_copy()
        cloned.response_schema = schema
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": cloned.model_id,
            "messages": self._convert_messages(cloned.messages),
            "temperature": cloned.temperature,
            "response_format": {"type": "json_object"},
        }
        try:
            async with httpx.AsyncClient(timeout=self.default_timeout) as client:
                res = await client.post(url, headers=self._get_headers(), json=payload)
                if res.status_code != 200:
                    raise httpx.HTTPStatusError(f"HTTP {res.status_code}: {res.text}", request=res.request, response=res)
                data = res.json()
            choice = data.get("choices", [{}])[0]
            content = choice.get("message", {}).get("content", "{}")
            return ModelResponse(
                content=content,
                model_id=request.model_id,
                provider_id=self.provider_id,
                finish_reason=choice.get("finish_reason", "stop"),
            )
        except Exception as exc:
            raise self.normalize_error(exc, model_id=request.model_id)

    async def check_health(self) -> Dict[str, Any]:
        url = f"{self.base_url}/models"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(url, headers=self._get_headers())
                if res.status_code == 200:
                    return {"status": "HEALTHY", "message": "Endpoint verified and authenticated."}
                return {"status": "DEGRADED", "message": f"Endpoint responded with HTTP {res.status_code}: {res.text}"}
        except Exception as exc:
            return {"status": "OFFLINE", "message": str(exc)}

    async def discover_models(self) -> List[Dict[str, Any]]:
        url = f"{self.base_url}/models"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.get(url, headers=self._get_headers())
                if res.status_code == 200:
                    data = res.json()
                    models_list = data.get("data", [])
                    return [{"id": m.get("id"), "display_name": m.get("id"), "is_local": False} for m in models_list]
                return []
        except Exception as exc:
            logger.warning(f"Failed to discover models from {self.provider_id}: {exc}")
            return []
