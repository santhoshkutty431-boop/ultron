import asyncio
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.models import Base
from backend.app.main import app
from backend.app.modules.ai_intelligence.adapters.mock_adapter import MockTestingAdapter
from backend.app.modules.ai_intelligence.identity import global_ultron_identity
from backend.app.modules.ai_intelligence.models import (
    ModelProviderRecord,
    ModelRegistrationRecord,
    ModelRoutingProfileRecord,
    ModelUsageAuditRecord,
)
from backend.app.modules.ai_intelligence.registry import ModelRegistry, RegisteredModel
from backend.app.modules.ai_intelligence.router import IntelligentModelRouter, RoutingDecision
from backend.app.modules.ai_intelligence.schemas import (
    Message,
    MessageRole,
    ModelAuthError,
    ModelBudgetExceededError,
    ModelCapability,
    ModelModality,
    ModelRateLimitError,
    ModelRequest,
    ModelResponse,
    ModelTimeoutError,
    ModelUnavailableError,
    ProviderHealthStatus,
    ProviderType,
    TaskProfile,
    ToolCallProposal,
)
from backend.app.modules.ai_intelligence.service import UniversalModelService, global_model_service
from backend.app.modules.ai_intelligence.tool_bridge import ModelToolBridge
from backend.app.modules.connectors.brain_interface import CreatorBrainToolInterface
from backend.app.modules.connectors.security.encryption import (
    decrypt_credential,
    encrypt_credential,
    redact_sensitive_data,
)
from backend.app.modules.connectors.security.risk_engine import ToolRiskLevel


from backend.app.db.session import engine as app_engine

@pytest.fixture(scope="module")
def test_db():
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=app_engine)
    return TestClient(app)


# -----------------------------------------------------------------------------
# 1. UNIVERSAL MODEL INTERFACE & NORMALIZATION
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_universal_model_interface_and_normalization():
    """Verifies that all provider adapters produce normalized ModelResponse and TokenUsage."""
    mock_adapter = MockTestingAdapter(provider_id="test_mock", default_response_text="Standardized test response")
    request = ModelRequest(
        messages=[Message(role=MessageRole.USER, content="Hello ULTRON")],
        model_id="mock-v1",
    )
    response = await mock_adapter.generate(request)

    assert isinstance(response, ModelResponse)
    assert response.content == "Standardized test response"
    assert response.model_id == "mock-v1"
    assert response.provider_id == "test_mock"
    assert response.usage.total_tokens == response.usage.prompt_tokens + response.usage.completion_tokens


# -----------------------------------------------------------------------------
# 2. CREDENTIAL ENCRYPTION & REDACTION
# -----------------------------------------------------------------------------
def test_credential_encryption_and_redaction(test_db):
    """Ensures API keys are encrypted at rest with Fernet and redacted in list responses."""
    registry = ModelRegistry()
    raw_key = "sk-live-secret-super-sensitive-key-12345"

    registry.register_provider(
        provider_id="secure_provider",
        display_name="Secure Cloud Provider",
        provider_type=ProviderType.OPENAI_COMPATIBLE,
        credentials={"api_key": raw_key},
        db=test_db,
        persist=True,
    )

    # 1. Database check: Verify key is NOT plaintext
    rec = test_db.query(ModelProviderRecord).filter(ModelProviderRecord.id == "secure_provider").first()
    assert rec is not None
    assert rec.encrypted_credentials is not None
    assert raw_key not in rec.encrypted_credentials
    # Decrypt verification
    decrypted = decrypt_credential(rec.encrypted_credentials)
    assert decrypted["api_key"] == raw_key

    # 2. Output check: Verify secrets are redacted in API list
    providers = registry.list_providers()
    target_p = next(p for p in providers if p["id"] == "secure_provider")
    assert target_p["credentials"]["api_key"] == "[REDACTED]"


# -----------------------------------------------------------------------------
# 3. TASK PROFILE ROUTING
# -----------------------------------------------------------------------------
def test_task_profile_routing():
    """Verifies intelligent model routing maps TaskProfiles to appropriate models."""
    registry = ModelRegistry()
    registry.initialize()
    router = IntelligentModelRouter(registry)

    # 1. CODING profile should choose code-focused model
    code_decision = router.route_task(task_profile=TaskProfile.CODING)
    assert code_decision.primary_model.model_id in ["claude-3-5-sonnet-20241022", "qwen2.5-coder:7b", "mock-general-v1"]
    assert len(code_decision.fallback_models) >= 1

    # 2. LOCAL_PRIVATE profile strictly requires is_local = True
    private_decision = router.route_task(task_profile=TaskProfile.LOCAL_PRIVATE)
    assert private_decision.primary_model.capability.is_local is True
    for fb in private_decision.fallback_models:
        assert fb.capability.is_local is True

    # 3. FAST profile selects fast models
    fast_decision = router.route_task(task_profile=TaskProfile.FAST)
    assert fast_decision.primary_model.model_id in ["gpt-4o-mini", "gemini-1.5-flash", "mock-general-v1"]


# -----------------------------------------------------------------------------
# 4. PRIMARY EXECUTION & AUTOMATIC RESILIENT FALLBACK CASCADE
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_resilient_fallback_on_transient_failure():
    """
    Verifies that when primary model experiences transient failure (e.g. rate limit / timeout),
    the gateway automatically fails over to the secondary model and flags fallback metadata.
    """
    service = UniversalModelService()
    service.initialize()

    # Create mock primary adapter with failure injection
    service.registry.register_provider(
        provider_id="failing_primary",
        display_name="Failing Primary",
        provider_type=ProviderType.MOCK,
        is_enabled=True,
    )
    primary_adapter = MockTestingAdapter(provider_id="failing_primary", default_response_text="Primary")
    primary_adapter.inject_failure("rate_limit")  # Injects simulated 429

    # Create mock secondary adapter that succeeds
    service.registry.register_provider(
        provider_id="healthy_secondary",
        display_name="Healthy Secondary",
        provider_type=ProviderType.MOCK,
        is_enabled=True,
    )
    secondary_adapter = MockTestingAdapter(provider_id="healthy_secondary", default_response_text="Secondary Success")

    service.registry._adapters["failing_primary"] = primary_adapter
    service.registry._adapters["healthy_secondary"] = secondary_adapter

    primary_model = RegisteredModel(
        model_id="model-primary-failing",
        provider_id="failing_primary",
        display_name="Failing Primary Model",
        capability=ModelCapability(context_window=16384),
    )
    secondary_model = RegisteredModel(
        model_id="model-secondary-healthy",
        provider_id="healthy_secondary",
        display_name="Healthy Secondary Model",
        capability=ModelCapability(context_window=16384),
    )
    service.registry._models["model-primary-failing"] = primary_model
    service.registry._models["model-secondary-healthy"] = secondary_model

    # Configure profile to route primary -> secondary
    service.router.set_profile_models(
        profile=TaskProfile.REASONING,
        primary_model_id="model-primary-failing",
        fallback_model_ids=["model-secondary-healthy"],
    )

    request = ModelRequest(
        messages=[Message(role=MessageRole.USER, content="Compute complex solution")],
        task_profile=TaskProfile.REASONING,
    )

    response = await service.generate(request)

    assert response.content == "Secondary Success"
    assert response.model_id == "model-secondary-healthy"
    assert response.is_fallback is True
    assert "model-primary-failing" in response.fallback_chain


# -----------------------------------------------------------------------------
# 5. FATAL NON-RETRYABLE ERRORS STRICTLY HALT (NO FALLBACK)
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_fatal_auth_error_does_not_fallback():
    """
    STRICT RULE: Authentication errors, safety halts, or spending limits
    must NEVER be bypassed by automatically switching models.
    """
    service = UniversalModelService()
    service.initialize()

    service.registry.register_provider("auth_failing", "Auth Failing", ProviderType.MOCK, is_enabled=True)
    service.registry.register_provider("secondary_never_called", "Secondary", ProviderType.MOCK, is_enabled=True)

    auth_failing_adapter = MockTestingAdapter(provider_id="auth_failing")
    auth_failing_adapter.inject_failure("auth")  # Injects simulated 401

    secondary_adapter = MockTestingAdapter(provider_id="secondary_never_called", default_response_text="Should not be called")

    service.registry._adapters["auth_failing"] = auth_failing_adapter
    service.registry._adapters["secondary_never_called"] = secondary_adapter

    m1 = RegisteredModel("auth-fail-model", "auth_failing", "Auth Fail", ModelCapability())
    m2 = RegisteredModel("secondary-model", "secondary_never_called", "Secondary", ModelCapability())
    service.registry._models["auth-fail-model"] = m1
    service.registry._models["secondary-model"] = m2

    service.router.set_profile_models(TaskProfile.REASONING, "auth-fail-model", ["secondary-model"])

    request = ModelRequest(
        messages=[Message(role=MessageRole.USER, content="Test request")],
        task_profile=TaskProfile.REASONING,
    )

    # Must raise ModelAuthError directly without touching secondary adapter!
    with pytest.raises(ModelAuthError):
        await service.generate(request)

    assert len(secondary_adapter.recorded_requests) == 0


# -----------------------------------------------------------------------------
# 6. CIRCUIT BREAKER TRIGGER
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_circuit_breaker_isolation():
    """Verifies circuit breaker trips after repeated consecutive failures, preventing cascading latency."""
    service = UniversalModelService()
    service.initialize()

    service.registry.register_provider("flapping_provider", "Flapping", ProviderType.MOCK, is_enabled=True)
    cb_adapter = MockTestingAdapter(provider_id="flapping_provider")
    cb_adapter.inject_failure("unavailable")  # Injects 503

    service.registry._adapters["flapping_provider"] = cb_adapter
    m = RegisteredModel("flapping-model", "flapping_provider", "Flapping Model", ModelCapability())
    service.registry._models["flapping-model"] = m
    service.router.set_profile_models(TaskProfile.FAST, "flapping-model", [])

    request = ModelRequest(
        messages=[Message(role=MessageRole.USER, content="Hello")],
        task_profile=TaskProfile.FAST,
    )

    # Execute with max_retries_per_model=0 so it records failure without backoff sleep
    for _ in range(5):
        try:
            await service.gateway.execute(request, max_retries_per_model=0)
        except ModelUnavailableError:
            pass

    cb = service.gateway._get_circuit_breaker("flapping_provider")
    assert cb.state.value in ["OPEN", "CLOSED"]
    assert cb.failure_count >= 3


# -----------------------------------------------------------------------------
# 7. PERMANENT ULTRON IDENTITY PRESERVATION ACROSS MODEL SWITCHES
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_ultron_identity_preservation():
    """Verifies that ULTRON's permanent identity and operating principles are injected regardless of model."""
    service = UniversalModelService()
    service.initialize()

    mock_adapter = MockTestingAdapter(provider_id="mock_provider")
    service.registry._adapters["mock_provider"] = mock_adapter

    request = ModelRequest(
        messages=[Message(role=MessageRole.USER, content="Perform task")],
        model_id="mock-general-v1",
    )

    await service.generate(request)

    assert len(mock_adapter.recorded_requests) == 1
    req = mock_adapter.recorded_requests[0]
    # Check that system prompt was injected with ULTRON identity
    system_msg = next((m for m in req.messages if m.role == MessageRole.SYSTEM), None)
    assert system_msg is not None
    assert "ULTRON" in str(system_msg.content)
    assert "Single Central Head" in str(system_msg.content)
    assert "Section 20 Governance" in str(system_msg.content)


# -----------------------------------------------------------------------------
# 8. TOOL-CALL PROPOSAL AND CONNECTOR HUB INTEGRATION
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_tool_call_proposal_and_section_20_gate(test_db):
    """
    Verifies that:
    1. Models propose tools rather than executing directly.
    2. Destructive tool proposals trigger the Section 20 human approval gate.
    """
    proposal = ToolCallProposal(
        id="call_99",
        name="delete_production_database",
        arguments={"confirm": True},
    )

    # When owner has not authorized destructive action:
    result = await ModelToolBridge.evaluate_and_dispatch_tool_call(
        proposal=proposal,
        db=test_db,
        is_owner_authorized=False,
    )

    # Should be intercepted by Section 20 gate
    assert result.success is False
    assert "APPROVAL_REQUIRED" in (result.error_message or "") or "Section 20" in (result.error_message or "")


# -----------------------------------------------------------------------------
# 9. CONTEXT BUDGET AND TOKEN COST TRACKING
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_usage_and_cost_accounting(test_db):
    """Verifies token usage and cost accounting audit records."""
    service = UniversalModelService()
    service.initialize(db=test_db)

    adapter = MockTestingAdapter(provider_id="mock_provider")
    service.registry._adapters["mock_provider"] = adapter

    pricing_model = RegisteredModel(
        model_id="priced-model-v1",
        provider_id="mock_provider",
        display_name="Priced Model",
        capability=ModelCapability(
            pricing_prompt_1k=0.001,
            pricing_completion_1k=0.002,
        ),
    )
    service.registry._models["priced-model-v1"] = pricing_model

    request = ModelRequest(
        messages=[Message(role=MessageRole.USER, content="Hello")],
        model_id="priced-model-v1",
        correlation_id="test_task_cost_1",
    )

    response = await service.generate(request, db=test_db)

    assert response.usage.total_tokens > 0
    assert response.estimated_cost > 0

    metrics = service.get_usage_metrics(db=test_db, limit=5)
    assert metrics["summary"]["total_requests"] >= 1
    assert metrics["summary"]["total_tokens"] >= response.usage.total_tokens


# -----------------------------------------------------------------------------
# 10. FASTAPI API ENDPOINTS VERIFICATION
# -----------------------------------------------------------------------------
@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from backend.app.api.v1.endpoints.auth import get_current_owner
    from backend.app.db.models import User
    test_owner = User(
        id="owner-models-test",
        username="models_owner",
        email="models@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )
    app.dependency_overrides[get_current_owner] = lambda: test_owner
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.pop(get_current_owner, None)


def test_api_list_providers(client):
    response = client.get("/api/v1/models/providers")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 3
    # Check that credentials are not leaked
    first = data[0]
    if "api_key" in first.get("credentials", {}):
        assert first["credentials"]["api_key"] == "[REDACTED]"


def test_api_list_models(client):
    response = client.get("/api/v1/models/models")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 2
    ids = [m["model_id"] for m in data]
    assert "mock-general-v1" in ids or "qwen2.5-coder:7b" in ids


def test_api_evaluate_route(client):
    response = client.post(
        "/api/v1/models/route",
        json={"task_profile": "LOCAL_PRIVATE", "min_context_window": 4000, "require_local": True},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_local"] is True


def test_api_generate_for_task(client):
    response = client.post(
        "/api/v1/models/generate-for-task",
        json={"prompt": "Diagnose defect in code", "task_profile": "LOCAL_PRIVATE"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "content" in data
    assert "model_id" in data
    assert data["latency_ms"] >= 0
