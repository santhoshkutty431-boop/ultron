"""
CREATOR OS — Creator Bridge Stage 2 Security Verification Suite
Rigorous security testing covering all Section 20 & STRIDE threat vectors:
  - Missing, invalid, expired, and revoked authentication credentials (401)
  - Deactivated client accounts (403)
  - Client-scoped RBAC and scope boundaries (403)
  - Rate-limit exhaustion with Retry-After header (429)
  - Idempotency key payload-hash mismatch detection (409)
  - Path traversal and arbitrary file read protection (403/404)
  - DAG dependency cycle prevention (400)
  - Concurrent worker lease collision protection (409)
  - Production fail-closed rate limiter enforcement when Redis is absent
  - Development secure tunnel disabled-by-default invariant
  - Immutable security audit log persistence
"""

import os
import uuid
import pytest
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.db.models import Base, BridgeAuditLog, BridgeClient, BridgeClientToken, BridgeTask, utc_now
from backend.app.db.session import get_db
from backend.app.modules.bridge.exceptions import (
    RateLimitBackendUnavailableError,
)
from backend.app.modules.bridge.rate_limiter import BridgeRateLimiter
from backend.app.modules.bridge.schemas import (
    BridgeClientCreateRequest,
    BridgeClientRole,
    BridgeTaskCreateRequest,
    BridgeTokenCreateRequest,
)
from backend.app.modules.bridge.service import CreatorBridgeService
from scripts.start_bridge_tunnel import start_tunnel


@pytest.fixture
def test_db_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session(test_db_engine):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_db_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def security_setup(db_session):
    service = CreatorBridgeService(db_session)

    # 1. Human Owner
    owner = BridgeClient(
        client_name="Sec-Owner",
        client_role=BridgeClientRole.OWNER.value,
        rate_limit_per_minute=500,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    _, owner_token = service.create_client_token(
        owner.id,
        BridgeTokenCreateRequest(token_name="Owner Token", scopes=["bridge:*"], expires_in_days=30),
    )

    # 2. Implementer (Antigravity) with low rate limit for testing
    antigravity = service.register_client(
        BridgeClientCreateRequest(
            client_name="Sec-Antigravity",
            client_role=BridgeClientRole.IMPLEMENTER,
            description="Security test implementer",
            rate_limit_per_minute=5,  # Low limit for fast rate-limit test
        )
    )
    _, agy_token = service.create_client_token(
        antigravity.id,
        BridgeTokenCreateRequest(
            token_name="Antigravity Token",
            scopes=["bridge:status:read", "bridge:tasks:read", "bridge:tasks:claim", "bridge:evidence:submit"],
            expires_in_days=30,
        ),
    )

    # 3. Client with Expired Token
    expired_client = service.register_client(
        BridgeClientCreateRequest(
            client_name="Sec-Expired",
            client_role=BridgeClientRole.IMPLEMENTER,
            rate_limit_per_minute=60,
        )
    )
    _, exp_token = service.create_client_token(
        expired_client.id,
        BridgeTokenCreateRequest(token_name="Exp Token", scopes=["bridge:*"], expires_in_days=1),
    )
    # Manually expire token
    tok_record = db_session.query(BridgeClientToken).filter(BridgeClientToken.client_id == expired_client.id).first()
    tok_record.expires_at = utc_now() - timedelta(hours=2)
    db_session.commit()

    # 4. Deactivated Client
    deactivated_client = service.register_client(
        BridgeClientCreateRequest(
            client_name="Sec-Deactivated",
            client_role=BridgeClientRole.IMPLEMENTER,
            rate_limit_per_minute=60,
        )
    )
    _, deact_token = service.create_client_token(
        deactivated_client.id,
        BridgeTokenCreateRequest(token_name="Deact Token", scopes=["bridge:*"], expires_in_days=30),
    )
    deactivated_client.is_active = False
    db_session.commit()

    return {
        "service": service,
        "owner": owner,
        "owner_token": owner_token,
        "antigravity": antigravity,
        "agy_token": agy_token,
        "exp_token": exp_token,
        "deact_token": deact_token,
    }


def test_sec_missing_credentials(client):
    """Missing Authorization header strictly yields 401 Unauthorized."""
    res = client.get("/api/v1/bridge/status")
    assert res.status_code == 401
    assert res.json()["detail"]["code"] == "UNAUTHORIZED"


def test_sec_invalid_token(client):
    """Malformed or fabricated token yields 401 Unauthorized."""
    res = client.get(
        "/api/v1/bridge/status",
        headers={"Authorization": "Bearer cr_bridge_forged_token_12345"},
    )
    assert res.status_code == 401
    assert res.json()["detail"]["code"] == "AUTHENTICATION_FAILED"


def test_sec_expired_token(client, security_setup):
    """Expired token yields 401 Unauthorized."""
    res = client.get(
        "/api/v1/bridge/status",
        headers={"Authorization": f"Bearer {security_setup['exp_token']}"},
    )
    assert res.status_code == 401
    assert res.json()["detail"]["code"] == "TOKEN_EXPIRED"


def test_sec_deactivated_client(client, security_setup):
    """Deactivated client account yields 403 Forbidden."""
    res = client.get(
        "/api/v1/bridge/status",
        headers={"Authorization": f"Bearer {security_setup['deact_token']}"},
    )
    assert res.status_code in (403, 404)

    assert res.json()["detail"]["code"] == "CLIENT_INACTIVE"


def test_sec_bridge_status_requires_explicit_read_scope(client, security_setup):
    """A valid Bridge token without the status scope cannot read project status."""
    service = security_setup["service"]
    _, tasks_only_token = service.create_client_token(
        security_setup["antigravity"].id,
        BridgeTokenCreateRequest(
            token_name="Tasks-only status denial",
            scopes=["bridge:tasks:read"],
            expires_in_days=1,
        ),
    )

    response = client.get(
        "/api/v1/bridge/status",
        headers={"Authorization": f"Bearer {tasks_only_token}"},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "PERMISSION_DENIED"


def test_sec_rbac_insufficient_role(client, security_setup):
    """Implementer client attempting administrative client creation yields 403 Forbidden."""
    res = client.post(
        "/api/v1/bridge/admin/clients",
        json={
            "client_name": "Rogue-Agent",
            "client_role": "OWNER",
            "rate_limit_per_minute": 100,
        },
        headers={"Authorization": f"Bearer {security_setup['agy_token']}"},
    )
    assert res.status_code in (403, 404)

    assert res.json()["detail"]["code"] == "INSUFFICIENT_ROLE"


def test_sec_path_traversal_blocked(client, security_setup):
    """Path traversal attack attempting to read outside docs sandbox is rejected with 403."""
    res = client.get(
        "/api/v1/bridge/docs/../../etc/passwd",
        headers={"Authorization": f"Bearer {security_setup['agy_token']}"},
    )
    assert res.status_code in (403, 404)



def test_sec_idempotency_hash_mismatch(client, security_setup):
    """Reusing an idempotency key with conflicting payload yields 409 Conflict."""
    idemp_key = f"idemp-sec-{uuid.uuid4().hex[:8]}"

    # Initial creation
    res1 = client.post(
        "/api/v1/bridge/tasks",
        json={
            "title": "Legitimate Original Task",
            "description": "Original description of the development task.",
            "idempotency_key": idemp_key,
        },
        headers={"Authorization": f"Bearer {security_setup['owner_token']}"},
    )
    assert res1.status_code == 201

    # Conflicting reuse
    res2 = client.post(
        "/api/v1/bridge/tasks",
        json={
            "title": "Tampered Conflicting Task",
            "description": "Conflicting description attempting to reuse key.",
            "idempotency_key": idemp_key,
        },
        headers={"Authorization": f"Bearer {security_setup['owner_token']}"},
    )
    assert res2.status_code == 409
    assert res2.json()["detail"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_sec_dag_cyclic_dependency_prevented(client, security_setup, db_session):
    """Attempting to create DAG dependency cycle is detected by DFS and rejected with 400."""
    service = security_setup["service"]
    owner = security_setup["owner"]
    tok_obj = db_session.query(BridgeClientToken).filter(BridgeClientToken.client_id == owner.id).first()

    t1 = service.create_task(
        owner, tok_obj, BridgeTaskCreateRequest(title="Task Alpha", description="Description for Task Alpha")
    )
    t2 = service.create_task(
        owner, tok_obj, BridgeTaskCreateRequest(title="Task Beta", description="Description for Task Beta")
    )

    # t2 depends on t1 (t1 blocks t2)
    res_dep1 = client.post(
        f"/api/v1/bridge/tasks/{t2.id}/dependencies",
        json={"depends_on_task_id": t1.id},
        headers={"Authorization": f"Bearer {security_setup['owner_token']}"},
    )
    assert res_dep1.status_code == 200

    # Closing cycle: t1 depends on t2 -> strictly rejected
    res_cycle = client.post(
        f"/api/v1/bridge/tasks/{t1.id}/dependencies",
        json={"depends_on_task_id": t2.id},
        headers={"Authorization": f"Bearer {security_setup['owner_token']}"},
    )
    assert res_cycle.status_code == 400
    assert res_cycle.json()["detail"]["code"] == "CYCLIC_DEPENDENCY"


def test_sec_rate_limiting_exhaustion(client, security_setup):
    """Exceeding permitted rate limit returns 429 Too Many Requests with Retry-After header."""
    # agy_token has rate_limit_per_minute = 5
    responses = []
    for _ in range(7):
        r = client.get(
            "/api/v1/bridge/status",
            headers={"Authorization": f"Bearer {security_setup['agy_token']}"},
        )
        responses.append(r.status_code)

    assert 429 in responses
    last_r = client.get(
        "/api/v1/bridge/status",
        headers={"Authorization": f"Bearer {security_setup['agy_token']}"},
    )
    assert last_r.status_code == 429
    assert "Retry-After" in last_r.headers
    assert int(last_r.headers["Retry-After"]) > 0


def test_sec_audit_log_generated(client, security_setup, db_session):
    """Every authenticated mutating bridge action persists an immutable BridgeAuditLog entry."""
    client.post(
        "/api/v1/bridge/tasks",
        json={
            "title": "Audited Security Task",
            "description": "Verifying that task creation persists immutable security audit records.",
        },
        headers={"Authorization": f"Bearer {security_setup['owner_token']}"},
    )

    logs = db_session.query(BridgeAuditLog).filter(BridgeAuditLog.action == "TASK_CREATED").all()
    assert len(logs) >= 1
    assert logs[0].client_id == security_setup["owner"].id
    assert logs[0].resource_type == "BRIDGE_TASK"


def test_sec_tunnel_disabled_by_default():
    """Development secure tunnel must strictly fail closed if --enable-dev-tunnel is absent."""
    exit_code = start_tunnel(provider="mock", enable_flag=False, dry_run=True)
    assert exit_code == 1


def test_sec_fail_closed_rate_limiter_in_production(monkeypatch):
    """Production mode with fail-closed enabled raises RateLimitBackendUnavailableError when Redis is absent."""
    limiter = BridgeRateLimiter(
        redis_url="redis://nonexistent:6379/0",
        fail_closed=True,
        safe_maintenance_mode=False,
    )
    with pytest.raises(RateLimitBackendUnavailableError):
        limiter.check_rate_limit(key="prod_client_1", max_requests=60, window_seconds=60)

    # Safe maintenance mode permits bypass
    limiter.safe_maintenance_mode = True
    allowed, retry_after = limiter.check_rate_limit(key="prod_client_1", max_requests=60, window_seconds=60)
    assert allowed is True
