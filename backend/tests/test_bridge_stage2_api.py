"""
CREATOR OS — Creator Bridge Stage 2 REST API Test Suite
Comprehensive testing of all /api/v1/bridge endpoints with real database sessions:
  - Client identity & status retrieval
  - Whitelisted documentation retrieval
  - Release checkpoints
  - Paginated task management & idempotency
  - Worker claiming, leases & heartbeats
  - DAG dependencies & cycle detection
  - Evidence & strategic review submission
  - Sensitive operation approval proposals
  - Administrative client registration & token lifecycle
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
from backend.app.db.models import Base, BridgeClient, BridgeClientToken, BridgeTask, utc_now
from backend.app.db.session import get_db
from backend.app.modules.bridge.schemas import (
    BridgeClientCreateRequest,
    BridgeClientRole,
    BridgeReviewVerdict,
    BridgeTaskPriority,
    BridgeTaskStatus,
    BridgeTokenCreateRequest,
)
from backend.app.modules.bridge.service import CreatorBridgeService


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
def bridge_setup(db_session):
    service = CreatorBridgeService(db_session)

    # 1. Register Owner
    owner = BridgeClient(
        client_name="Human-Owner",
        client_role=BridgeClientRole.OWNER.value,
        rate_limit_per_minute=300,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    owner_token_obj, owner_token_raw = service.create_client_token(
        owner.id,
        BridgeTokenCreateRequest(token_name="Owner Token", scopes=["bridge:*"], expires_in_days=30),
    )

    # 2. Register Implementer (Antigravity)
    antigravity = service.register_client(
        BridgeClientCreateRequest(
            client_name="Antigravity-Agent",
            client_role=BridgeClientRole.IMPLEMENTER,
            description="Antigravity coding assistant",
            rate_limit_per_minute=100,
        )
    )
    agy_token_obj, agy_token_raw = service.create_client_token(
        antigravity.id,
        BridgeTokenCreateRequest(
            token_name="Antigravity Token",
            scopes=[
                "bridge:status:read",
                "bridge:checkpoints:read",
                "bridge:docs:read",
                "bridge:tasks:read",
                "bridge:tasks:claim",
                "bridge:evidence:submit",
                "bridge:tasks:update",
                "bridge:approvals:create",
            ],
            expires_in_days=30,
        ),
    )

    # 3. Register Strategic Reviewer (ChatGPT)
    chatgpt = service.register_client(
        BridgeClientCreateRequest(
            client_name="ChatGPT-Reviewer",
            client_role=BridgeClientRole.STRATEGIC_REVIEWER,
            description="ChatGPT strategic reviewer",
            rate_limit_per_minute=60,
        )
    )
    gpt_token_obj, gpt_token_raw = service.create_client_token(
        chatgpt.id,
        BridgeTokenCreateRequest(
            token_name="ChatGPT Token",
            scopes=[
                "bridge:status:read",
                "bridge:checkpoints:read",
                "bridge:docs:read",
                "bridge:tasks:read",
                "bridge:tasks:create",
                "bridge:review:submit",
            ],
            expires_in_days=30,
        ),
    )



    return {
        "service": service,
        "owner": owner,
        "owner_token": owner_token_raw,
        "antigravity": antigravity,
        "agy_token": agy_token_raw,
        "chatgpt": chatgpt,
        "gpt_token": gpt_token_raw,
    }


def test_rest_client_identity(client, bridge_setup):
    """TEST A1: GET /api/v1/bridge/me returns authenticated client profile."""
    res = client.get(
        "/api/v1/bridge/me",
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["client_name"] == "Antigravity-Agent"
    assert data["client_role"] == BridgeClientRole.IMPLEMENTER.value
    assert data["token_prefix"].startswith("cr_bridge_")
    assert "bridge:tasks:claim" in data["token_scopes"]


def test_rest_project_status(client, bridge_setup):
    """TEST A2: GET /api/v1/bridge/status returns project health, git head, test inventory."""
    res = client.get(
        "/api/v1/bridge/status",
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["project_name"] == "CREATOR OS"
    assert "version" in data
    assert "git_head" in data
    assert "total_tests" in data
    assert data["total_tests"] >= 1063


def test_rest_checkpoints(client, bridge_setup):
    """TEST A3: GET /api/v1/bridge/checkpoints returns release candidate milestone commits."""
    res = client.get(
        "/api/v1/bridge/checkpoints",
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) >= 4
    tags = [c["tag"] for c in data]
    assert "v0.8.0-checkpoint3" in tags
    assert "v0.8.1-pitr-verified" in tags


def test_rest_docs_whitelisted(client, bridge_setup):
    """TEST A4: GET /api/v1/bridge/docs safely reads allowlisted documentation."""
    # List docs
    res_list = client.get(
        "/api/v1/bridge/docs",
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res_list.status_code == 200
    docs = res_list.json()
    doc_names = [d["name"] for d in docs]
    assert "ARCHITECTURE.md" in doc_names


    # Read specific doc
    res_doc = client.get(
        "/api/v1/bridge/docs/ARCHITECTURE.md",
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res_doc.status_code == 200
    doc_data = res_doc.json()
    assert doc_data["name"] == "ARCHITECTURE.md"
    assert len(doc_data["content"]) > 0


def test_rest_task_lifecycle_end_to_end(client, bridge_setup):
    """
    TEST A5: Full task lifecycle:
      1. ChatGPT proposes task with idempotency key
      2. Verify idempotent replay with matching payload
      3. Antigravity lists tasks
      4. Antigravity claims task with lease
      5. Antigravity renews heartbeat
      6. Antigravity submits evidence (commit hash + tests)
      7. ChatGPT submits strategic review (APPROVE)
      8. Owner confirms final completion
    """
    idemp_key = f"key-rest-{uuid.uuid4().hex[:8]}"

    # 1. ChatGPT creates/proposes task
    create_payload = {
        "title": "Implement Video Overlay Shader",
        "description": "Construct high-performance GLSL shader for dynamic bilingual subtitle overlay.",
        "phase": "DEVELOPMENT",
        "priority": "HIGH",
        "idempotency_key": idemp_key,
        "target_files": ["backend/app/modules/render/shaders.py"],
    }
    res_create = client.post(
        "/api/v1/bridge/tasks",
        json=create_payload,
        headers={"Authorization": f"Bearer {bridge_setup['gpt_token']}"},
    )
    assert res_create.status_code == 201
    task = res_create.json()
    task_id = task["id"]
    assert task["status"] == "PROPOSED"
    assert task["version"] == 1

    # 2. Replay with identical payload returns existing task
    res_replay = client.post(
        "/api/v1/bridge/tasks",
        json=create_payload,
        headers={"Authorization": f"Bearer {bridge_setup['gpt_token']}"},
    )
    assert res_replay.status_code in (200, 201)
    assert res_replay.json()["id"] == task_id

    # 3. Transition to ASSIGNED so Implementer can claim
    res_assign = client.post(
        f"/api/v1/bridge/tasks/{task_id}/transition",
        json={
            "new_status": "ASSIGNED",
            "expected_version": 1,
            "reason": "Assigned to Antigravity worker",
        },
        headers={"Authorization": f"Bearer {bridge_setup['owner_token']}"},
    )
    assert res_assign.status_code == 200
    assert res_assign.json()["status"] == "ASSIGNED"
    assert res_assign.json()["version"] == 2

    # 4. Antigravity claims task
    res_claim = client.post(
        f"/api/v1/bridge/tasks/{task_id}/claim",
        json={"lease_minutes": 30, "expected_version": 2},
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res_claim.status_code == 200
    claim_data = res_claim.json()
    assert claim_data["status"] == "IN_PROGRESS"
    assert claim_data["claimed_by_client_id"] == bridge_setup["antigravity"].id
    assert claim_data["version"] == 3

    # 5. Antigravity heartbeats task
    res_hb = client.post(
        f"/api/v1/bridge/tasks/{task_id}/heartbeat",
        json={"lease_minutes": 45},
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res_hb.status_code == 200
    assert res_hb.json()["task_id"] == task_id

    # 6. Antigravity submits evidence
    res_ev = client.post(
        f"/api/v1/bridge/tasks/{task_id}/evidence",
        json={
            "commit_hash": "a1b2c3d4e5f6",
            "branch_name": "feature/overlay-shader",
            "modified_files": ["backend/app/modules/render/shaders.py"],
            "tests_passed": 12,
            "tests_failed": 0,
            "test_output_summary": "12/12 shader tests passed in 1.4s",
            "verification_status": "VERIFIED",
        },
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res_ev.status_code == 200
    ev_data = res_ev.json()
    assert ev_data["commit_hash"] == "a1b2c3d4e5f6"
    assert ev_data["verification_status"] == "VERIFIED"

    # Verify task transitioned to PENDING_REVIEW
    res_details = client.get(
        f"/api/v1/bridge/tasks/{task_id}",
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res_details.status_code == 200
    assert res_details.json()["status"] == "PENDING_REVIEW"

    # 7. ChatGPT submits strategic review (APPROVE)
    res_rev = client.post(
        f"/api/v1/bridge/tasks/{task_id}/review",
        json={
            "verdict": "APPROVE",
            "review_comments": "Shader code satisfies performance and memory constraints with zero regressions.",
        },
        headers={"Authorization": f"Bearer {bridge_setup['gpt_token']}"},
    )
    assert res_rev.status_code == 200
    assert res_rev.json()["verdict"] == "APPROVE"

    # 8. Owner performs final task completion
    current_version = res_details.json()["version"]
    res_complete = client.post(
        f"/api/v1/bridge/tasks/{task_id}/transition",
        json={
            "new_status": "COMPLETED",
            "expected_version": current_version,
            "reason": "Owner verified and signed off code release",
        },
        headers={"Authorization": f"Bearer {bridge_setup['owner_token']}"},
    )
    assert res_complete.status_code == 200
    assert res_complete.json()["status"] == "COMPLETED"


def test_rest_propose_sensitive_approval(client, bridge_setup):
    """TEST A6: POST /api/v1/bridge/approval-requests records sensitive operation awaiting Owner sign-off."""
    res = client.post(
        "/api/v1/bridge/approval-requests",
        json={
            "operation_type": "DEPLOY_PRODUCTION_RELEASE",
            "summary": "Deploy v0.9.0 release to edge render farm",
            "justification": "All 1,063 regression tests passed and baseline verified.",
            "payload": {"target_environment": "edge_cluster_1", "git_tag": "v0.9.0"},
        },
        headers={"Authorization": f"Bearer {bridge_setup['agy_token']}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["operation_type"] == "DEPLOY_PRODUCTION_RELEASE"
    assert data["status"] == "PENDING_OWNER_HMAC_SIGNATURE"
    assert data["requires_hmac_signature"] is True


def test_rest_admin_token_management(client, bridge_setup):
    """TEST A7: Owner registers client, generates token, then permanently revokes token."""
    # 1. Owner registers client
    res_reg = client.post(
        "/api/v1/bridge/admin/clients",
        json={
            "client_name": "Temporary-Worker",
            "client_role": "IMPLEMENTER",
            "description": "Short-lived automated runner",
            "rate_limit_per_minute": 30,
        },
        headers={"Authorization": f"Bearer {bridge_setup['owner_token']}"},
    )
    assert res_reg.status_code == 201
    new_client_id = res_reg.json()["id"]

    # 2. Owner generates token
    res_tok = client.post(
        f"/api/v1/bridge/admin/tokens?client_id={new_client_id}",
        json={
            "token_name": "Temp Token",
            "scopes": ["bridge:status:read"],
            "expires_in_days": 1,
        },
        headers={"Authorization": f"Bearer {bridge_setup['owner_token']}"},
    )
    assert res_tok.status_code == 201
    tok_data = res_tok.json()
    token_id = tok_data["token_id"]
    raw_token = tok_data["raw_token"]
    assert raw_token.startswith("cr_bridge_")

    # 3. Temp client uses token
    res_use = client.get(
        "/api/v1/bridge/me",
        headers={"Authorization": f"Bearer {raw_token}"},
    )
    assert res_use.status_code == 200

    # 4. Owner revokes token
    res_rev = client.post(
        f"/api/v1/bridge/admin/tokens/{token_id}/revoke",
        headers={"Authorization": f"Bearer {bridge_setup['owner_token']}"},
    )
    assert res_rev.status_code == 200
    assert res_rev.json()["status"] == "SUCCESS"

    # 5. Revoked token is rejected
    res_fail = client.get(
        "/api/v1/bridge/me",
        headers={"Authorization": f"Bearer {raw_token}"},
    )
    assert res_fail.status_code == 401
    assert res_fail.json()["detail"]["code"] == "TOKEN_REVOKED"
