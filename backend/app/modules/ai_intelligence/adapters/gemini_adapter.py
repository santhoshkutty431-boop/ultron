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

logger = get_logger("creator_os.ai_intelligence.gemini_adapter")


class GeminiAPIAdapter(BaseModelProviderAdapter):
    """
    Adapter for Google Gemini REST API (generateContent / streamGenerateContent).
    """

    def __init__(
        self,
        provider_id: str = "gemini",
        base_url: Optional[str] = "https://generativelanguage.googleapis.com/v1beta",
        credentials: Optional[Dict[str, Any]] = None,
        default_timeout: float = 60.0,
    ):
        super().__init__(provider_id=provider_id, base_url=base_url or "https://generativelanguage.googleapis.com/v1beta", credentials=credentials)
        self.default_timeout = default_timeout

    def _get_api_key(self) -> str:
        return self.credentials.get("api_key") or ""

    def _format_gemini_payload(self, request: ModelRequest) -> Dict[str, Any]:
        system_instructions = []
        contents = []

        for m in request.messages:
            if m.role == MessageRole.SYSTEM:
                system_instructions.append({"text": m.content if isinstance(m.content, str) else json.dumps(m.content)})
            elif m.role == MessageRole.USER:
                contents.append({"role": "user", "parts": [{"text": m.content if isinstance(m.content, str) else json.dumps(m.content)}]})
            elif m.role == MessageRole.ASSISTANT:
                parts = []
                if m.content:
                    parts.append({"text": str(m.content)})
                if m.tool_calls:
                    for tc in m.tool_calls:
                        parts.append({"functionCall": {"name": tc.name, "args": tc.arguments}})
                contents.append({"role": "model", "parts": parts})
            elif m.role == MessageRole.TOOL:
                contents.append({
                    "role": "function",
                    "parts": [{"functionResponse": {"name": m.name or "tool_result", "response": {"result": m.content}}}],
                })

        payload: Dict[str, Any] = {"contents": contents}

        if system_instructions:
            payload["system_instruction"] = {"parts": system_instructions}

        generation_config: Dict[str, Any] = {"temperature": request.temperature}
        if request.max_tokens:
            generation_config["maxOutputTokens"] = request.max_tokens
        if request.stop_sequences:
            generation_config["stopSequences"] = request.stop_sequences
        payload["generationConfig"] = generation_config

        if request.tools:
            function_declarations = []
            for t in request.tools:
                schema = t.get("parameters") or t.get("input_schema") or {"type": "object", "properties": {}}
                function_declarations.append({
                    "name": t.get("name") or t.get("tool_id"),
                    "description": t.get("description", ""),
                    "parameters": schema,
                })
            payload["tools"] = [{"function_declarations": function_declarations}]

        return payload

    async def generate(self, request: ModelRequest) -> ModelResponse:
        start_time = time.time()
        api_key = self._get_api_key()
        model_name = request.model_id
        if not model_name.startswith("models/"):
            model_name = f"models/{model_name}"

        url = f"{self.base_url}/{model_name}:generateContent?key={api_key}"
        payload = self._format_gemini_payload(request)

        try:
            async with httpx.AsyncClient(timeout=self.default_timeout) as client:
                res = await client.post(url, json=payload)
                if res.status_code != 200:
                    raise httpx.HTTPStatusError(f"HTTP {res.status_code}: {res.text}", request=res.request, response=res)
                data = res.json()

            latency_ms = int((time.time() - start_time) * 1000)
            candidate = data.get("candidates", [{}])[0]
            content_parts = candidate.get("content", {}).get("parts", [])

            text_content = ""
            tool_calls: List[ToolCallProposal] = []

            for part in content_parts:
                if "text" in part:
                    text_content += part["text"]
                elif "functionCall" in part:
                    fc = part["functionCall"]
                    tool_calls.append(ToolCallProposal(
                        id=f"call_{uuid_prefix()}",
                        name=fc.get("name", "tool"),
                        arguments=fc.get("args", {}),
                    ))

            usage_data = data.get("usageMetadata", {})
            usage = TokenUsage(
                prompt_tokens=usage_data.get("promptTokenCount", 0),
                completion_tokens=usage_data.get("candidatesTokenCount", 0),
                total_tokens=usage_data.get("totalTokenCount", 0),
            )

            return ModelResponse(
                content=text_content,
                model_id=request.model_id,
                provider_id=self.provider_id,
                tool_calls=tool_calls,
                usage=usage,
                finish_reason=candidate.get("finishReason", "STOP"),
                latency_ms=latency_ms,
            )
        except Exception as exc:
            raise self.normalize_error(exc, model_id=request.model_id)

    async def generate_stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamChunk]:
        # Fallback to non-streaming or streamGenerateContent
        res = await self.generate(request)
        yield ModelStreamChunk(delta_content=res.content, finish_reason=res.finish_reason)

    async def generate_structured(self, request: ModelRequest, schema: Dict[str, Any]) -> ModelResponse:
        cloned = request.model_copy()
        cloned.response_schema = schema
        return await self.generate(cloned)

    async def check_health(self) -> Dict[str, Any]:
        api_key = self._get_api_key()
        if not api_key:
            return {"status": "UNCONFIGURED", "message": "Gemini API key is not configured."}
        url = f"{self.base_url}/models?key={api_key}"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    return {"status": "HEALTHY", "message": "Gemini API authenticated and healthy."}
                return {"status": "DEGRADED", "message": f"Gemini API returned HTTP {res.status_code}"}
        except Exception as exc:
            return {"status": "OFFLINE", "message": str(exc)}

    async def discover_models(self) -> List[Dict[str, Any]]:
        api_key = self._get_api_key()
        if not api_key:
            return []
        url = f"{self.base_url}/models?key={api_key}"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.get(url)
                if res.status_code == 200:
                    data = res.json()
                    models = []
                    for m in data.get("models", []):
                        name = m.get("name", "").replace("models/", "")
                        models.append({
                            "id": name,
                            "display_name": m.get("displayName", name),
                            "is_local": False,
                            "context_window": m.get("inputTokenLimit", 1000000),
                        })
                    return models
                return []
        except Exception:
            return []


def uuid_prefix() -> str:
    import uuid
    return uuid.uuid4().hex[:8]
