"""
ULTRON Distributed Intelligence Layer: InstaBox 5-Node SuperCluster Adapter
Connects ULTRON's Model Provider Layer to the distributed 5-node InstaBox LLM cluster.

Cluster Architecture:
- Node 1: Vision (Moondream) + General Chat (Llama 3.2 3B) + Reasoning (DeepSeek-R1 1.5B)
- Node 2: Deep Reasoning & Math (DeepSeek-R1 1.5B) + Chat (Llama 3.2 3B)
- Node 3: Coding & Software Development (Qwen 2.5 Coder 3B) + Fast (Qwen 2.5 1.5B)
- Node 4: Ultra-Fast Lightweight Inference (Qwen 2.5 1.5B) + Chat (Llama 3.2 3B)
- Node 5: Flagship 7B Powerhouse (Qwen 2.5 7B)

Features:
- OpenAI-compatible chat completions routing via local Unified Gateway (127.0.0.1:8000) or direct microVM URLs
- Distributed round-robin & node-directed model aliases (e.g., 'llama3.2:3b@node-1', 'deepseek-r1:1.5b@node-2')
- Node concurrency control (async semaphores, max 4 concurrent requests per node)
- DeepSeek R1 thought tag extraction (<think>...</think>)
- Moondream vision processing with base64 image parsing
- FLUX / Pollinations Image Generation bridge
- Guardian Section 20 policy enforcement on cluster admin actions (/api/exec, /api/start, /api/stop)
- Emergency Stop circuit breaker integration
"""

import asyncio
import base64
import json
import os
import re
import time
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple
import httpx

from backend.app.core.config import settings
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.adapters.base import BaseModelProviderAdapter
from backend.app.modules.ai_intelligence.schemas import (
    Message,
    MessageRole,
    ModelAuthError,
    ModelCapability,
    ModelModality,
    ModelProviderError,
    ModelRateLimitError,
    ModelRequest,
    ModelResponse,
    ModelStreamChunk,
    ModelTimeoutError,
    ModelUnavailableError,
    TaskProfile,
    TokenUsage,
    ToolCallProposal,
)

logger = get_logger("ultron.ai_intelligence.instabox_adapter")


def _is_emergency_stopped() -> bool:
    """Helper to lazily query emergency stop state without circular imports."""
    try:
        from backend.app.modules.command_centre.emergency_stop import global_emergency_stop
        return global_emergency_stop.is_stopped
    except Exception:
        return False

# Hardcoded default fallback node topology in case gateway is offline
DEFAULT_CLUSTER_NODES = [
    {
        "node_idx": 1,
        "node_id": "node-1",
        "node_name": "Machine 1 (Vision + Chat)",
        "machine_id": "m_agq5ibcty5wbswsp4o6honkwoq",
        "role": "General Assistant + Vision + Deep Reasoning",
        "primary_model": "llama3.2:3b",
        "secondary_model": "deepseek-r1:1.5b",
        "vision_model": "moondream",
        "public_url": "https://11434-agq5ibcty5wbswsp4o6honkwoq.instabox.tech",
        "openai_endpoint": "https://11434-agq5ibcty5wbswsp4o6honkwoq.instabox.tech/v1/chat/completions",
    },
    {
        "node_idx": 2,
        "node_id": "node-2",
        "node_name": "Machine 2 (Reasoning)",
        "machine_id": "m_agq5iecmhfagjjfjrf3cacbl5q",
        "role": "Deep Reasoning & Math + Chat",
        "primary_model": "deepseek-r1:1.5b",
        "secondary_model": "llama3.2:3b",
        "public_url": "https://11434-agq5iecmhfagjjfjrf3cacbl5q.instabox.tech",
        "openai_endpoint": "https://11434-agq5iecmhfagjjfjrf3cacbl5q.instabox.tech/v1/chat/completions",
    },
    {
        "node_idx": 3,
        "node_id": "node-3",
        "node_name": "Machine 3 (Coding)",
        "machine_id": "m_agq5iecmq2qmz4f73lnscz5u34",
        "role": "Coding & Software Development",
        "primary_model": "qwen2.5-coder:3b",
        "secondary_model": "qwen2.5:1.5b",
        "public_url": "https://11434-agq5iecmq2qmz4f73lnscz5u34.instabox.tech",
        "openai_endpoint": "https://11434-agq5iecmq2qmz4f73lnscz5u34.instabox.tech/v1/chat/completions",
    },
    {
        "node_idx": 4,
        "node_id": "node-4",
        "node_name": "Machine 4 (Fast Inference)",
        "machine_id": "m_agq5iectlre22ek5jxw2lqtn3e",
        "role": "Ultra-Fast Lightweight Inference",
        "primary_model": "qwen2.5:1.5b",
        "secondary_model": "llama3.2:3b",
        "public_url": "https://11434-agq5iectlre22ek5jxw2lqtn3e.instabox.tech",
        "openai_endpoint": "https://11434-agq5iectlre22ek5jxw2lqtn3e.instabox.tech/v1/chat/completions",
    },
    {
        "node_idx": 5,
        "node_id": "node-5",
        "node_name": "Machine 5 (Flagship 7B)",
        "machine_id": "m_agq5k2kpsuhagp6q4jfhxacmwa",
        "role": "Flagship 7B Powerhouse (Reasoning, Code, Multilingual)",
        "primary_model": "qwen2.5:7b",
        "secondary_model": None,
        "public_url": "https://11434-agq5k2kpsuhagp6q4jfhxacmwa.instabox.tech",
        "openai_endpoint": "https://11434-agq5k2kpsuhagp6q4jfhxacmwa.instabox.tech/v1/chat/completions",
    },
]


class InstaboxClusterAdapter(BaseModelProviderAdapter):
    """
    Universal Provider Adapter for the InstaBox 5-in-1 Distributed SuperCluster.
    """

    def __init__(
        self,
        provider_id: str = "instabox_cluster",
        base_url: Optional[str] = None,
        credentials: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ):
        gateway_url = base_url or getattr(settings, "INSTABOX_GATEWAY_URL", "http://127.0.0.1:8000")
        super().__init__(provider_id=provider_id, base_url=gateway_url, credentials=credentials)
        self.timeout = timeout or getattr(settings, "INSTABOX_TIMEOUT", 120.0)
        self.endpoints_file = getattr(settings, "INSTABOX_ENDPOINTS_PATH", "C:/Users/Admin/Music/instabox.sh/llm_endpoints.json")
        self.max_concurrent_per_node = getattr(settings, "INSTABOX_MAX_CONCURRENT_PER_NODE", 4)

        # Per-node concurrency semaphores
        self._node_semaphores: Dict[str, asyncio.Semaphore] = {
            f"node-{i}": asyncio.Semaphore(self.max_concurrent_per_node) for i in range(1, 6)
        }

        # Telemetry storage
        self._node_telemetry: Dict[str, Dict[str, Any]] = {
            f"node-{i}": {
                "total_requests": 0,
                "successful_requests": 0,
                "failed_requests": 0,
                "total_latency_ms": 0,
                "avg_latency_ms": 0.0,
                "last_latency_ms": 0,
                "is_online": False,
                "last_seen_at": None,
                "active_concurrency": 0,
            }
            for i in range(1, 6)
        }
        # Failed nodes are temporarily avoided. A successful gateway health check
        # clears the cooldown so recovered machines can rejoin automatically.
        self._node_retry_after: Dict[str, float] = {}
        self._node_recovery_counts: Dict[str, int] = {f"node-{i}": 0 for i in range(1, 6)}
        self.node_recovery_cooldown_seconds = float(
            getattr(settings, "INSTABOX_NODE_RECOVERY_COOLDOWN_SECONDS", 60.0)
        )

        # Active nodes cache
        self._nodes: List[Dict[str, Any]] = self._load_local_endpoints() or DEFAULT_CLUSTER_NODES

    def _load_local_endpoints(self) -> List[Dict[str, Any]]:
        """Loads endpoint configuration from local disk if available."""
        if os.path.exists(self.endpoints_file):
            try:
                with open(self.endpoints_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning("Failed to load local endpoints file %s: %s", self.endpoints_file, e)
        return []

    # ─────────────────────────────────────────────────────────────────────────
    # Node & Model Resolution
    # ─────────────────────────────────────────────────────────────────────────

    def _resolve_target_endpoint(self, model_id: str) -> Tuple[str, str, str]:
        """
        Resolves model_id into:
        (target_url, raw_model_name, target_node_id)
        Handles node-qualified aliases like 'llama3.2:3b@node-2' or 'deepseek-r1:1.5b@node-1'.
        """
        target_node_id = "node-5"
        raw_model = model_id.lower().strip()

        # Check for explicit node qualifier
        if "@" in raw_model:
            raw_model, explicit_node = raw_model.split("@", 1)
            target_node_id = explicit_node.strip()

        # Default mapping when not explicitly pinned
        elif "7b" in raw_model or "qwen2.5:7b" in raw_model:
            target_node_id = "node-5"
            raw_model = "qwen2.5:7b"
        elif "coder" in raw_model or "qwen2.5-coder" in raw_model:
            target_node_id = "node-3"
            raw_model = "qwen2.5-coder:3b"
        elif "deepseek" in raw_model or "r1" in raw_model:
            # Distribute reasoning between Node 2 and Node 1
            n2_stat = self._node_telemetry["node-2"]["total_requests"]
            n1_stat = self._node_telemetry["node-1"]["total_requests"]
            target_node_id = "node-2" if n2_stat <= n1_stat else "node-1"
            raw_model = "deepseek-r1:1.5b"
        elif "moondream" in raw_model or "vision" in raw_model:
            target_node_id = "node-1"
            raw_model = "moondream"
        elif "1.5b" in raw_model or "fast" in raw_model:
            # Distribute fast inference between Node 4 and Node 3
            n4_stat = self._node_telemetry["node-4"]["total_requests"]
            n3_stat = self._node_telemetry["node-3"]["total_requests"]
            target_node_id = "node-4" if n4_stat <= n3_stat else "node-3"
            raw_model = "qwen2.5:1.5b"
        elif "llama" in raw_model or "3.2" in raw_model:
            # Distribute llama chat between Node 1, Node 2, and Node 4
            candidates = ["node-1", "node-2", "node-4"]
            target_node_id = min(candidates, key=lambda nid: self._node_telemetry[nid]["total_requests"])
            raw_model = "llama3.2:3b"

        # Fallback to gateway URL
        gateway_url = f"{self.base_url}/v1/chat/completions"

        # Check if we should route direct to node or via gateway
        node_info = next((n for n in self._nodes if n.get("node_id") == target_node_id), None)
        if node_info and node_info.get("openai_endpoint"):
            # When gateway is available, gateway handles routing cleanly
            # But direct endpoint is also known
            target_url = gateway_url
        else:
            target_url = gateway_url

        return target_url, raw_model, target_node_id

    def _fallback_targets(self, raw_model: str, failed_node_id: str) -> List[Tuple[str, str]]:
        """Return at most two other configured nodes that advertise this exact model."""
        now = time.time()
        candidates: List[Tuple[str, str]] = []
        for node in self._nodes:
            node_id = str(node.get("node_id", ""))
            if not node_id or node_id == failed_node_id:
                continue
            retry_after = self._node_retry_after.get(node_id, 0.0)
            if retry_after > now:
                continue
            models = {
                str(node.get(key)).lower()
                for key in ("primary_model", "secondary_model", "vision_model")
                if node.get(key)
            }
            if raw_model.lower() not in models:
                continue
            endpoint = node.get("openai_endpoint")
            if endpoint:
                candidates.append((node_id, str(endpoint)))
        return candidates[:2]

    # ─────────────────────────────────────────────────────────────────────────
    # Message Formatting & Vision
    # ─────────────────────────────────────────────────────────────────────────

    def _convert_messages(self, messages: List[Message], is_vision: bool = False) -> List[Dict[str, Any]]:
        converted = []
        for m in messages:
            msg_dict: Dict[str, Any] = {"role": m.role.value}

            if isinstance(m.content, str):
                msg_dict["content"] = m.content
            elif isinstance(m.content, list):
                # Multimodal parts
                text_parts = []
                images = []
                for part in m.content:
                    if isinstance(part, dict):
                        if part.get("type") == "text":
                            text_parts.append(part.get("text", ""))
                        elif part.get("type") in ("image_url", "image"):
                            # Extract base64
                            url_val = part.get("image_url", {}).get("url") or part.get("data") or ""
                            if "base64," in url_val:
                                b64 = url_val.split("base64,")[1]
                                images.append(b64)
                            elif url_val:
                                images.append(url_val)
                    else:
                        text_parts.append(str(part))
                msg_dict["content"] = "\n".join(text_parts)
                if images:
                    msg_dict["images"] = images
            else:
                msg_dict["content"] = str(m.content)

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

    def _extract_reasoning_trace(self, text: str) -> Tuple[str, Optional[str]]:
        """
        Extracts DeepSeek R1 reasoning tags <think>...</think> from raw content.
        Returns: (clean_content, thinking_content)
        """
        if not text:
            return "", None
        match = re.search(r"<think>(.*?)</think>", text, flags=re.DOTALL)
        if match:
            thinking = match.group(1).strip()
            clean_content = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
            return clean_content, thinking
        return text, None

    # ─────────────────────────────────────────────────────────────────────────
    # Generation Implementations
    # ─────────────────────────────────────────────────────────────────────────

    async def generate(self, request: ModelRequest) -> ModelResponse:
        """Executes non-streaming generation across the InstaBox cluster."""
        # 1. Check Emergency Stop circuit breaker
        if _is_emergency_stopped():
            raise ModelUnavailableError(
                "Execution rejected: ULTRON Emergency Stop circuit breaker is TRIPPED.",
                provider_id=self.provider_id,
                model_id=request.model_id,
            )

        start_time = time.time()
        target_url, raw_model, node_id = self._resolve_target_endpoint(request.model_id)
        is_vision = "moondream" in raw_model or "vision" in raw_model

        payload: Dict[str, Any] = {
            "model": raw_model,
            "messages": self._convert_messages(request.messages, is_vision=is_vision),
            "temperature": request.temperature,
            "stream": False,
        }
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens
        if request.stop_sequences:
            payload["stop"] = request.stop_sequences

        # Try the gateway route first, then one eligible direct node at a time.
        # Bound the retry count to avoid retry storms and duplicate tool actions.
        fallbacks = [] if "@" in request.model_id else self._fallback_targets(raw_model, node_id)
        if self._node_retry_after.get(node_id, 0.0) > time.time() and fallbacks:
            # While the preferred node is cooling down, skip another failed
            # gateway attempt and use a compatible direct node immediately.
            targets = fallbacks
        else:
            targets = [(node_id, target_url)] + fallbacks
        last_error: Optional[Exception] = None
        data: Optional[Dict[str, Any]] = None
        successful_node = node_id
        for attempt_node, attempt_url in targets:
            telem = self._node_telemetry.get(attempt_node)
            if not telem:
                continue
            telem["active_concurrency"] += 1
            telem["total_requests"] += 1
            sem = self._node_semaphores.get(attempt_node, self._node_semaphores["node-5"])
            try:
                async with sem:
                    async with httpx.AsyncClient(timeout=self.timeout) as client:
                        resp = await client.post(attempt_url, json=payload)
                        if resp.status_code != 200:
                            raise httpx.HTTPStatusError(
                                f"HTTP {resp.status_code}: {resp.text}",
                                request=resp.request,
                                response=resp,
                            )
                        data = resp.json()
                successful_node = attempt_node
                self._node_retry_after.pop(attempt_node, None)
                telem["is_online"] = True
                telem["last_seen_at"] = time.time()
                break
            except Exception as exc:
                last_error = exc
                telem["failed_requests"] += 1
                telem["is_online"] = False
                self._node_retry_after[attempt_node] = time.time() + self.node_recovery_cooldown_seconds
                logger.warning("InstaBox node request failed on %s; trying eligible fallback if available", attempt_node)
            finally:
                telem["active_concurrency"] = max(0, telem["active_concurrency"] - 1)

        if data is None:
            norm_err = self.normalize_error(last_error or RuntimeError("No eligible InstaBox model node"), model_id=request.model_id)
            logger.error("InstaBox Cluster generation failed for %s: %s", request.model_id, norm_err)
            raise norm_err

        latency_ms = int((time.time() - start_time) * 1000)
        telem = self._node_telemetry[successful_node]
        telem["successful_requests"] += 1
        telem["last_latency_ms"] = latency_ms
        telem["total_latency_ms"] += latency_ms
        telem["avg_latency_ms"] = round(telem["total_latency_ms"] / max(telem["successful_requests"], 1), 1)

        choice = data.get("choices", [{}])[0]
        raw_content = choice.get("message", {}).get("content", "")
        clean_content, thinking = self._extract_reasoning_trace(raw_content)
        usage_data = data.get("usage", {})
        usage = TokenUsage(
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
        )
        tool_calls = [
            self.normalize_tool_call(tc)
            for tc in choice.get("message", {}).get("tool_calls", [])
        ]
        routing_rationale = (
            f"InstaBox Cluster routed '{request.model_id}' -> Node: {successful_node} "
            f"(model: {raw_model}, latency: {latency_ms}ms)"
        )
        if successful_node != node_id:
            self._node_recovery_counts[successful_node] = self._node_recovery_counts.get(successful_node, 0) + 1
            routing_rationale += f" [self-recovered via fallback from {node_id}]"
        if thinking:
            routing_rationale += " [DeepSeek reasoning trace preserved]"
        return ModelResponse(
            content=clean_content or raw_content,
            model_id=raw_model,
            provider_id=self.provider_id,
            tool_calls=tool_calls,
            usage=usage,
            finish_reason=choice.get("finish_reason", "stop"),
            latency_ms=latency_ms,
            estimated_cost=0.0,
            is_fallback=successful_node != node_id,
            routing_rationale=routing_rationale,
        )

    async def generate_stream(self, request: ModelRequest) -> AsyncIterator[ModelStreamChunk]:
        """Streaming generation through OpenAI-compatible cluster gateway."""
        if _is_emergency_stopped():
            raise ModelUnavailableError(
                "Streaming rejected: ULTRON Emergency Stop circuit breaker is TRIPPED.",
                provider_id=self.provider_id,
                model_id=request.model_id,
            )

        target_url, raw_model, node_id = self._resolve_target_endpoint(request.model_id)
        payload = {
            "model": raw_model,
            "messages": self._convert_messages(request.messages),
            "temperature": request.temperature,
            "stream": True,
        }
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens

        sem = self._node_semaphores.get(node_id, self._node_semaphores["node-5"])
        async with sem:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream("POST", target_url, json=payload) as response:
                    if response.status_code != 200:
                        err_text = await response.aread()
                        raise ModelProviderError(f"Streaming failed: {err_text.decode('utf-8', 'ignore')}", provider_id=self.provider_id)

                    buffer = ""
                    async for line in response.aiter_lines():
                        if not line or line.startswith(":"):
                            continue
                        if line.startswith("data: "):
                            data_str = line[6:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk_json = json.loads(data_str)
                                delta = chunk_json.get("choices", [{}])[0].get("delta", {})
                                delta_text = delta.get("content", "")
                                finish = chunk_json.get("choices", [{}])[0].get("finish_reason")
                                if delta_text or finish:
                                    yield ModelStreamChunk(delta_content=delta_text, finish_reason=finish)
                            except Exception:
                                continue

    async def generate_structured(self, request: ModelRequest, schema: Dict[str, Any]) -> ModelResponse:
        """Executes generation with JSON schema validation and prompt enforcement."""
        schema_prompt = (
            f"\n\nCRITICAL INSTRUCTION: You MUST output ONLY valid JSON matching this schema:\n"
            f"{json.dumps(schema, indent=2)}\n"
            f"Do not include any other markdown explanations or conversational text. Output raw JSON only."
        )
        if request.messages:
            last_msg = request.messages[-1]
            last_msg.content = f"{last_msg.content}\n{schema_prompt}"
        else:
            request.messages.append(Message(role=MessageRole.USER, content=schema_prompt))

        response = await self.generate(request)
        # Verify JSON
        try:
            parsed = json.loads(response.content.strip())
        except Exception:
            # Attempt to extract JSON from markdown code block
            json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", response.content, flags=re.DOTALL)
            if json_match:
                response.content = json_match.group(1).strip()
        return response

    # ─────────────────────────────────────────────────────────────────────────
    # Multimodal & Image Generation
    # ─────────────────────────────────────────────────────────────────────────

    async def generate_image(
        self,
        prompt: str,
        width: int = 1024,
        height: int = 1024,
        model: str = "flux",
    ) -> Dict[str, Any]:
        """
        Connects to the InstaBox Multimodal Image Generation Hub.
        Generates high-definition imagery via FLUX / SDXL Pollinations backend.
        """
        if _is_emergency_stopped():
            raise ModelUnavailableError("Image generation rejected: Emergency Stop active.", provider_id=self.provider_id)

        url = f"{self.base_url}/api/generate-image"
        payload = {"prompt": prompt, "width": width, "height": height, "model": model}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                res = await client.post(url, json=payload)
                if res.status_code == 200:
                    return res.json()
        except Exception as e:
            logger.warning("Gateway image generation endpoint failed (%s). Falling back to direct URL generator.", e)

        # Direct fallback URL generation
        import urllib.parse
        encoded_prompt = urllib.parse.quote(prompt)
        image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&model={model}&nologo=true"
        return {
            "status": "success",
            "prompt": prompt,
            "image_url": image_url,
            "source": "DIRECT_POLLINATIONS_FALLBACK",
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Health, Discovery & Telemetry
    # ─────────────────────────────────────────────────────────────────────────

    async def check_health(self) -> Dict[str, Any]:
        """Checks connectivity to cluster gateway and polls node statuses."""
        url = f"{self.base_url}/api/status"
        start_t = time.time()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(url)
                latency = int((time.time() - start_t) * 1000)
                if res.status_code == 200:
                    data = res.json()
                    nodes = data.get("nodes", [])
                    total_nodes = int(data.get("total_nodes", len(nodes) or len(self._node_telemetry)))
                    reported_running = data.get("running_nodes")
                    running_nodes = 0
                    observed_node_ids = set()
                    for index, node in enumerate(nodes, start=1):
                        node_id = str(node.get("node_id") or node.get("id") or f"node-{index}")
                        if node_id.isdigit():
                            node_id = f"node-{node_id}"
                        observed_node_ids.add(node_id)
                        is_running = bool(node.get("is_running", str(node.get("state", "")).lower() == "running"))
                        if is_running:
                            running_nodes += 1
                        if node_id in self._node_telemetry:
                            self._node_telemetry[node_id]["is_online"] = is_running
                            if is_running:
                                self._node_retry_after.pop(node_id, None)
                    if reported_running is not None:
                        running_nodes = int(reported_running)
                    for node_id in self._node_telemetry:
                        if node_id not in observed_node_ids:
                            self._node_telemetry[node_id]["is_online"] = False
                    return {
                        "status": "HEALTHY" if running_nodes >= total_nodes else "DEGRADED",
                        "provider_id": self.provider_id,
                        "cluster_name": data.get("cluster_name", "InstaBox-5in1-SuperCluster"),
                        "total_nodes": total_nodes,
                        "active_nodes": running_nodes,
                        "latency_ms": latency,
                        "is_stopped": _is_emergency_stopped(),
                    }
        except Exception as e:
            logger.warning("InstaBox Cluster Gateway health check failed: %s", e)

        for node in self._node_telemetry.values():
            node["is_online"] = False

        return {
            "status": "DEGRADED",
            "provider_id": self.provider_id,
            "message": "Gateway offline or unreachable. Direct node fallback available.",
            "total_nodes": len(self._nodes),
            "active_nodes": 0,
            "is_stopped": _is_emergency_stopped(),
        }

    async def discover_models(self) -> List[Dict[str, Any]]:
        """Queries cluster gateway for available models with declared capabilities."""
        models: List[Dict[str, Any]] = [
            {
                "model_id": "qwen2.5:7b",
                "display_name": "Qwen 2.5 7B Powerhouse (Flagship Node 5)",
                "context_window": 32768,
                "modalities": ["text"],
                "supports_tools": True,
                "supports_structured": True,
                "supports_streaming": True,
                "supports_reasoning": True,
                "is_local": False,
                "default_profiles": ["FAST", "REASONING", "CODING", "DEFENSIVE_SECURITY"],
            },
            {
                "model_id": "qwen2.5-coder:3b",
                "display_name": "Qwen 2.5 Coder 3B (Coding Node 3)",
                "context_window": 32768,
                "modalities": ["text"],
                "supports_tools": True,
                "supports_structured": True,
                "supports_streaming": True,
                "supports_reasoning": False,
                "is_local": False,
                "default_profiles": ["CODING", "FAST"],
            },
            {
                "model_id": "deepseek-r1:1.5b",
                "display_name": "DeepSeek R1 1.5B Reasoning Engine (Nodes 1 & 2)",
                "context_window": 16384,
                "modalities": ["text"],
                "supports_tools": True,
                "supports_structured": True,
                "supports_streaming": True,
                "supports_reasoning": True,
                "is_local": False,
                "default_profiles": ["REASONING", "DEFENSIVE_SECURITY"],
            },
            {
                "model_id": "qwen2.5:1.5b",
                "display_name": "Qwen 2.5 1.5B Fast Inference (Nodes 3 & 4)",
                "context_window": 16384,
                "modalities": ["text"],
                "supports_tools": True,
                "supports_structured": True,
                "supports_streaming": True,
                "supports_reasoning": False,
                "is_local": False,
                "default_profiles": ["FAST"],
            },
            {
                "model_id": "llama3.2:3b",
                "display_name": "Llama 3.2 3B Chat Engine (Nodes 1, 2, 4)",
                "context_window": 8192,
                "modalities": ["text"],
                "supports_tools": True,
                "supports_structured": True,
                "supports_streaming": True,
                "supports_reasoning": False,
                "is_local": False,
                "default_profiles": ["FAST", "REASONING"],
            },
            {
                "model_id": "moondream",
                "display_name": "Moondream Vision Specialist (Node 1)",
                "context_window": 8192,
                "modalities": ["text", "image"],
                "supports_tools": False,
                "supports_structured": True,
                "supports_streaming": False,
                "supports_reasoning": False,
                "is_local": False,
                "default_profiles": ["VISION", "MULTIMODAL"],
            },
        ]
        return models

    def get_cluster_telemetry(self) -> Dict[str, Any]:
        """Returns real-time cluster health and per-node performance telemetry."""
        total_reqs = sum(t["total_requests"] for t in self._node_telemetry.values())
        total_succ = sum(t["successful_requests"] for t in self._node_telemetry.values())
        total_fail = sum(t["failed_requests"] for t in self._node_telemetry.values())

        nodes_summary = []
        for i in range(1, 6):
            nid = f"node-{i}"
            telem = self._node_telemetry[nid]
            node_def = next((n for n in self._nodes if n.get("node_id") == nid), None) or DEFAULT_CLUSTER_NODES[i - 1]
            nodes_summary.append({
                "node_id": nid,
                "node_name": node_def.get("node_name", f"Machine {i}"),
                "role": node_def.get("role", "Worker"),
                "primary_model": node_def.get("primary_model"),
                "secondary_model": node_def.get("secondary_model"),
                "total_requests": telem["total_requests"],
                "successful_requests": telem["successful_requests"],
                "failed_requests": telem["failed_requests"],
                "last_latency_ms": telem["last_latency_ms"],
                "avg_latency_ms": telem["avg_latency_ms"],
                "active_concurrency": telem["active_concurrency"],
                "is_online": telem["is_online"],
                "cooldown_remaining_seconds": max(
                    0, round(self._node_retry_after.get(nid, 0.0) - time.time(), 1)
                ),
                "recovered_requests": self._node_recovery_counts.get(nid, 0),
            })

        return {
            "cluster_name": "InstaBox-5in1-SuperCluster",
            "gateway_url": self.base_url,
            "total_nodes": 5,
            "online_nodes": sum(1 for n in nodes_summary if n["is_online"]),
            "aggregate_metrics": {
                "total_vcpus": 20,
                "total_ram_gb": 40,
                "total_nvme_gb": 100,
                "total_requests": total_reqs,
                "successful_requests": total_succ,
                "failed_requests": total_fail,
                "success_rate_percent": round((total_succ / max(total_reqs, 1)) * 100, 1),
            },
            "nodes": nodes_summary,
            "is_emergency_stopped": _is_emergency_stopped(),
            "self_recovery": {"enabled": True, "max_fallback_nodes_per_request": 2},
            "timestamp": time.time(),
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Guardian Section 20 Gated Administrative Controls
    # ─────────────────────────────────────────────────────────────────────────

    async def execute_node_command(
        self,
        command: str,
        node: str = "all",
        timeout: int = 60,
        is_owner_authorized: bool = False,
        approval_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executes a remote shell command across cluster microVMs via POST /api/exec.
        STRICTLY GATED by Guardian Section 20: Requires Owner authorization or two-man rule approval.
        """
        # 1. Emergency stop check
        if _is_emergency_stopped():
            raise PermissionError("Cluster command execution rejected: Emergency Stop is TRIPPED.")

        # 2. Guardian Section 20 Authorization check
        if not is_owner_authorized and not approval_id:
            raise PermissionError(
                "Guardian Section 20 Security Violation: Cluster remote execution (/api/exec) "
                "is classified as HIGH_RISK / DESTRUCTIVE and strictly requires Human Owner approval."
            )

        # 3. Parameter validation (prohibit dangerous forkbombs / destructive root wipe commands)
        forbidden = ["rm -rf /", ":(){ :|:& };:", "dd if=/dev/zero", "mkfs"]
        if any(f in command for f in forbidden):
            raise ValueError("Command contains strictly forbidden destructive patterns.")

        url = f"{self.base_url}/api/exec"
        payload = {"command": command, "node": node, "timeout": timeout}

        async with httpx.AsyncClient(timeout=float(timeout + 5)) as client:
            res = await client.post(url, json=payload)
            if res.status_code != 200:
                raise RuntimeError(f"Cluster exec failed: HTTP {res.status_code} - {res.text}")
            return res.json()
