"""
ULTRON Distributed Intelligence & InstaBox 5-Node SuperCluster Integration Tests
Validates:
1. Model Registry & Discovery of InstaBox Cluster models
2. Node-qualified aliases and round-robin resolution
3. DeepSeek R1 thought extraction (<think>...</think>)
4. Moondream vision multimodal message formatting
5. Multimodal FLUX image generation
6. Concurrency limiting (semaphores) per node
7. Guardian Section 20 policy enforcement on /api/exec
8. Emergency Stop circuit breaker locking
9. Command Centre REST API cluster endpoints
"""

import asyncio
import json
import time
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.modules.ai_intelligence.adapters.instabox_adapter import (
    InstaboxClusterAdapter,
    DEFAULT_CLUSTER_NODES,
)
from backend.app.modules.ai_intelligence.registry import ModelRegistry
from backend.app.modules.ai_intelligence.router import IntelligentModelRouter
from backend.app.modules.ai_intelligence.schemas import (
    Message,
    MessageRole,
    ModelModality,
    ModelRequest,
    ModelResponse,
    ModelUnavailableError,
    ProviderType,
    TaskProfile,
)
from backend.app.modules.command_centre.emergency_stop import global_emergency_stop


@pytest.fixture
def adapter():
    return InstaboxClusterAdapter(
        provider_id="instabox_cluster",
        base_url="http://127.0.0.1:8000",
        timeout=10.0,
    )


@pytest.fixture
def client():
    return TestClient(app)


# ─── 1. Registry & Model Discovery ──────────────────────────────────────────

def test_instabox_registry_discovery():
    registry = ModelRegistry()
    registry.initialize()

    # Provider should be registered and enabled
    assert "instabox_cluster" in registry._providers
    prov = registry._providers["instabox_cluster"]
    assert prov["is_enabled"] is True
    assert prov["provider_type"] == ProviderType.INSTABOX_CLUSTER.value

    # All 6 cluster models should be registered
    expected_models = [
        "qwen2.5:7b",
        "qwen2.5-coder:3b",
        "deepseek-r1:1.5b",
        "qwen2.5:1.5b",
        "llama3.2:3b",
        "moondream",
    ]
    for mid in expected_models:
        assert mid in registry._models
        m = registry._models[mid]
        assert m.provider_id == "instabox_cluster"
        assert m.capability.verification_source == "DISCOVERED"

    # Moondream should support IMAGE modality
    assert ModelModality.IMAGE in registry._models["moondream"].capability.modalities


# ─── 2. Node & Alias Resolution ──────────────────────────────────────────────

def test_endpoint_resolution_and_aliases(adapter):
    # Flagship 7B -> Node 5
    url, model, node_id = adapter._resolve_target_endpoint("qwen2.5:7b")
    assert node_id == "node-5"
    assert model == "qwen2.5:7b"

    # Coding Coder 3B -> Node 3
    url, model, node_id = adapter._resolve_target_endpoint("qwen2.5-coder:3b")
    assert node_id == "node-3"
    assert model == "qwen2.5-coder:3b"

    # Vision Moondream -> Node 1
    url, model, node_id = adapter._resolve_target_endpoint("moondream")
    assert node_id == "node-1"
    assert model == "moondream"

    # Explicit node-qualified alias
    url, model, node_id = adapter._resolve_target_endpoint("llama3.2:3b@node-2")
    assert node_id == "node-2"
    assert model == "llama3.2:3b"

    url, model, node_id = adapter._resolve_target_endpoint("deepseek-r1:1.5b@node-1")
    assert node_id == "node-1"
    assert model == "deepseek-r1:1.5b"


# ─── 3. DeepSeek R1 Thought Extraction ──────────────────────────────────────

def test_deepseek_r1_thought_extraction(adapter):
    raw_output = "<think>\nStep 1: Analyze user request.\nStep 2: Derive optimal mathematical solution.\n</think>\nThe answer is 42."
    clean, thinking = adapter._extract_reasoning_trace(raw_output)

    assert clean == "The answer is 42."
    assert thinking == "Step 1: Analyze user request.\nStep 2: Derive optimal mathematical solution."

    # Normal text without think tags should pass unchanged
    normal_text = "Standard response text."
    c2, t2 = adapter._extract_reasoning_trace(normal_text)
    assert c2 == normal_text
    assert t2 is None


# ─── 4. Multimodal Vision Message Conversion ────────────────────────────────

def test_multimodal_vision_message_conversion(adapter):
    messages = [
        Message(
            role=MessageRole.USER,
            content=[
                {"type": "text", "text": "Describe this visual:"},
                {"type": "image", "data": "base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="},
            ],
        )
    ]
    converted = adapter._convert_messages(messages, is_vision=True)
    assert len(converted) == 1
    assert converted[0]["role"] == "user"
    assert converted[0]["content"] == "Describe this visual:"
    assert "images" in converted[0]
    assert len(converted[0]["images"]) == 1
    assert converted[0]["images"][0].startswith("iVBORw0KG")


# ─── 5. Generation Execution with Mocked HTTP Gateway ───────────────────────

@pytest.mark.asyncio
async def test_cluster_generate_success(adapter):
    mock_response_data = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "<think>Let me formulate the architecture.</think>The distributed supercluster operates 5 microVMs.",
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 15, "completion_tokens": 20, "total_tokens": 35},
    }

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = mock_response_data

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp

        req = ModelRequest(
            messages=[Message(role=MessageRole.USER, content="Explain cluster architecture")],
            model_id="qwen2.5:7b",
        )
        res = await adapter.generate(req)

        assert isinstance(res, ModelResponse)
        assert res.content == "The distributed supercluster operates 5 microVMs."
        assert res.model_id == "qwen2.5:7b"
        assert res.usage.total_tokens == 35
        assert "DeepSeek reasoning trace preserved" in res.routing_rationale
        assert adapter._node_telemetry["node-5"]["successful_requests"] == 1


@pytest.mark.asyncio
async def test_cluster_generation_recovers_on_compatible_node(adapter):
    import httpx

    failed = MagicMock()
    failed.status_code = 502
    failed.text = "node unavailable"
    failed.request = httpx.Request("POST", "https://gateway.invalid/v1/chat/completions")

    recovered = MagicMock()
    recovered.status_code = 200
    recovered.json.return_value = {
        "choices": [{"message": {"content": "Recovered response"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5},
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, side_effect=[failed, recovered]) as mock_post:
        req = ModelRequest(
            messages=[Message(role=MessageRole.USER, content="Reason this out")],
            model_id="deepseek-r1:1.5b",
        )
        result = await adapter.generate(req)

    assert result.content == "Recovered response"
    assert result.is_fallback is True
    assert "self-recovered via fallback" in result.routing_rationale
    assert mock_post.await_count == 2
    assert adapter._node_telemetry["node-2"]["is_online"] is False
    assert adapter._node_telemetry["node-1"]["successful_requests"] == 1
    assert adapter._node_retry_after["node-2"] > time.time()
    telemetry = adapter.get_cluster_telemetry()
    assert telemetry["self_recovery"]["enabled"] is True
    recovered_node = next(node for node in telemetry["nodes"] if node["node_id"] == "node-1")
    assert recovered_node["recovered_requests"] == 1


@pytest.mark.asyncio
async def test_cluster_health_check_rejoins_recovered_node(adapter):
    adapter._node_retry_after["node-2"] = time.time() + 60
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {
        "total_nodes": 2,
        "running_nodes": 2,
        "nodes": [
            {"id": "1", "state": "running"},
            {"id": "2", "state": "running"},
        ],
    }
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=response):
        await adapter.check_health()

    assert "node-2" not in adapter._node_retry_after
    assert adapter._node_telemetry["node-1"]["is_online"] is True
    assert adapter._node_telemetry["node-2"]["is_online"] is True


@pytest.mark.asyncio
async def test_cluster_pinned_model_does_not_fail_over(adapter):
    import httpx

    failed = MagicMock()
    failed.status_code = 502
    failed.text = "node unavailable"
    failed.request = httpx.Request("POST", "https://gateway.invalid/v1/chat/completions")

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=failed) as mock_post:
        req = ModelRequest(
            messages=[Message(role=MessageRole.USER, content="Reason this out")],
            model_id="deepseek-r1:1.5b@node-2",
        )
        with pytest.raises(Exception):
            await adapter.generate(req)

    assert mock_post.await_count == 1


# ─── 6. Multimodal Image Generation Hub ─────────────────────────────────────

@pytest.mark.asyncio
async def test_cluster_image_generation(adapter):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "status": "success",
        "prompt": "Futuristic cyberpunk laboratory",
        "image_url": "https://image.pollinations.ai/prompt/Futuristic%20cyberpunk%20laboratory?width=1024&height=1024&model=flux&nologo=true",
    }

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp

        res = await adapter.generate_image("Futuristic cyberpunk laboratory")
        assert res["status"] == "success"
        assert "image_url" in res
        assert "pollinations.ai" in res["image_url"]


# ─── 7. Guardian Section 20 Gated Remote Shell Execution ───────────────────

@pytest.mark.asyncio
async def test_guardian_gated_cluster_exec(adapter):
    # 1. Reject without Owner authorization or approval ID
    with pytest.raises(PermissionError) as exc_info:
        await adapter.execute_node_command(
            command="uptime",
            node="all",
            is_owner_authorized=False,
            approval_id=None,
        )
    assert "Guardian Section 20 Security Violation" in str(exc_info.value)

    # 2. Reject destructive commands even if owner authorized
    with pytest.raises(ValueError) as val_info:
        await adapter.execute_node_command(
            command="rm -rf /",
            node="node-1",
            is_owner_authorized=True,
        )
    assert "strictly forbidden" in str(val_info.value)

    # 3. Allow authorized safe command
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"mode": "broadcast", "results": {"node-1": "up 12 days"}}

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_resp
        out = await adapter.execute_node_command(
            command="uptime",
            node="all",
            is_owner_authorized=True,
        )
        assert out["mode"] == "broadcast"


# ─── 8. Emergency Stop Circuit Breaker Locking ──────────────────────────────

@pytest.mark.asyncio
async def test_emergency_stop_circuit_breaker(adapter):
    # Trip emergency stop
    global_emergency_stop.trigger_emergency_stop(reason="Test safety halt")
    try:
            assert global_emergency_stop.is_stopped is True
    
            # Generate must be blocked
            req = ModelRequest(
                messages=[Message(role=MessageRole.USER, content="Hello")],
                model_id="qwen2.5:7b",
            )
            with pytest.raises(ModelUnavailableError) as err_info:
                await adapter.generate(req)
            assert "Emergency Stop circuit breaker is TRIPPED" in str(err_info.value)
    
            # Image generation must be blocked
            with pytest.raises(ModelUnavailableError):
                await adapter.generate_image("A sunset")
    
            # Cluster exec must be blocked
            with pytest.raises(PermissionError) as perm_info:
                await adapter.execute_node_command("uptime", is_owner_authorized=True)
            assert "Emergency Stop is TRIPPED" in str(perm_info.value)
    
    finally:
        # Resume system
        global_emergency_stop.resume_system(approver="HUMAN_OWNER")
        assert global_emergency_stop.is_stopped is False


# ─── 9. Command Centre REST API Cluster Endpoints ────────────────────────────

def test_command_centre_cluster_endpoints(client):
    from backend.app.api.v1.endpoints.auth import get_current_owner
    from backend.app.db.models import User
    from backend.app.main import app

    test_owner = User(
        id="owner-cluster-test",
        username="cluster_owner",
        email="cluster@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )
    app.dependency_overrides[get_current_owner] = lambda: test_owner

    try:
            # 1. Test cluster telemetry endpoint
        res = client.get("/api/v1/command-centre/cluster/telemetry")
        assert res.status_code == 200
        data = res.json()
        assert data["cluster_name"] == "InstaBox-5in1-SuperCluster"
        assert data["total_nodes"] == 5
        assert len(data["nodes"]) == 5
    
        # 2. Test Guardian gated cluster exec unauthorized rejection
        exec_res = client.post(
            "/api/v1/command-centre/cluster/exec",
            json={"command": "uptime", "node": "all", "is_owner_authorized": False},
        )
        assert exec_res.status_code == 403
    
        # 3. Test cluster image generation endpoint
        with patch(
            "backend.app.modules.ai_intelligence.adapters.instabox_adapter.InstaboxClusterAdapter.generate_image",
            new_callable=AsyncMock,
        ) as mock_img:
            mock_img.return_value = {
                "status": "success",
                "prompt": "Test cybernetic eye",
                "image_url": "https://image.pollinations.ai/prompt/test",
            }
            img_res = client.post(
                "/api/v1/command-centre/cluster/generate-image",
                json={"prompt": "Test cybernetic eye"},
            )
            assert img_res.status_code == 200
            assert img_res.json()["status"] == "success"
    finally:
        app.dependency_overrides.pop(get_current_owner, None)
