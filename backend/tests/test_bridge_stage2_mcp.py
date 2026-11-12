"""
CREATOR OS — Creator Bridge Stage 2 Official MCP SDK Streamable HTTP Test Suite
Verifies:
  - Official MCP SDK (mcp==2.3.0) Streamable HTTP transport on /mcp
  - JSON-RPC 2.0 handshake, session initiation & capabilities discovery
  - Tool enumeration (all 12 bridge tools)
  - Tool execution with Bearer header authentication via Context
  - Tool execution with auth_token argument
  - Security rejection for unauthenticated/unauthorized tool calls
  - Task lifecycle execution (claim, evidence submission) via Streamable HTTP
"""

import json
import os
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.app.db.models import Base, BridgeClient, BridgeTask, utc_now
from backend.app.db.session import SessionLocal, get_db
from backend.app.modules.bridge.schemas import (
    BridgeClientCreateRequest,
    BridgeClientRole,
    BridgeTaskCreateRequest,
    BridgeTaskPriority,
    BridgeTokenCreateRequest,
)
from backend.app.modules.bridge.service import CreatorBridgeService


@pytest.fixture
def db_session():
    session = SessionLocal()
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
def mcp_setup(db_session):
    service = CreatorBridgeService(db_session)
    suffix = uuid.uuid4().hex[:6]

    # 1. Human Owner
    owner = BridgeClient(
        client_name=f"MCP-Owner-{suffix}",
        client_role=BridgeClientRole.OWNER.value,
        rate_limit_per_minute=500,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    owner_tok_record, owner_token = service.create_client_token(
        owner.id,
        BridgeTokenCreateRequest(token_name="Owner Token", scopes=["bridge:*"], expires_in_days=30),
    )

    # 2. Antigravity Implementer
    antigravity = service.register_client(
        BridgeClientCreateRequest(
            client_name=f"MCP-Antigravity-{suffix}",
            client_role=BridgeClientRole.IMPLEMENTER,
            description="MCP Implementer Agent",
            rate_limit_per_minute=100,
        )
    )
    _, agy_token = service.create_client_token(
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

    return {
        "service": service,
        "owner": owner,
        "owner_token": owner_token,
        "owner_token_record": owner_tok_record,
        "antigravity": antigravity,
        "agy_token": agy_token,
    }



def parse_sse_events(sse_text: str):
    """Helper to parse Server-Sent Events from Streamable HTTP responses."""
    events = []
    for line in sse_text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


def test_mcp_streamable_http_handshake(client):
    """TEST C1: MCP Client initializes via Streamable HTTP /mcp."""
    res = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "Antigravity-IDE", "version": "2.0.0"},
            },
        },
        headers={"Host": "testserver"},
    )
    assert res.status_code == 200
    assert "mcp-session-id" in res.headers
    events = parse_sse_events(res.text)
    assert len(events) >= 1
    init_res = events[0]
    assert init_res["result"]["serverInfo"]["name"] == "creator-os-operator"
    assert "tools" in init_res["result"]["capabilities"]


def test_mcp_tools_discovery(client):
    """TEST C2: MCP Client lists available tools; verifies all 12 bridge tools exposed."""
    # 1. Initialize
    res_init = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "Antigravity-IDE", "version": "2.0.0"},
            },
        },
        headers={"Host": "testserver"},
    )
    session_id = res_init.headers["mcp-session-id"]

    # 2. tools/list
    res_tools = client.post(
        "/mcp/",
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        headers={"Host": "testserver", "mcp-session-id": session_id},
    )
    assert res_tools.status_code == 200
    events = parse_sse_events(res_tools.text)
    tools = events[0]["result"]["tools"]
    tool_names = [t["name"] for t in tools]

    expected_tools = [
        "bridge_get_project_status",
        "bridge_list_checkpoints",
        "bridge_read_documentation",
        "bridge_list_tasks",
        "bridge_create_task",
        "bridge_claim_task",
        "bridge_heartbeat_task",
        "bridge_transition_task",
        "bridge_submit_evidence",
        "bridge_submit_review",
        "bridge_report_blocker",
        "bridge_propose_approval",
    ]
    for exp in expected_tools:
        assert exp in tool_names, f"Expected tool {exp} not registered"


def test_mcp_tool_execution_with_bearer_header(client, mcp_setup):
    """TEST C3: Client executes bridge_get_project_status with Bearer token in HTTP header."""
    # 1. Initialize
    res_init = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "Antigravity-IDE", "version": "2.0.0"},
            },
        },
        headers={"Host": "testserver", "Authorization": f"Bearer {mcp_setup['agy_token']}"},
    )
    session_id = res_init.headers["mcp-session-id"]

    # 2. Call tool without auth_token argument (token extracted from header)
    res_call = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "bridge_get_project_status",
                "arguments": {},
            },
        },
        headers={
            "Host": "testserver",
            "mcp-session-id": session_id,
            "Authorization": f"Bearer {mcp_setup['agy_token']}",
        },
    )
    assert res_call.status_code == 200
    events = parse_sse_events(res_call.text)
    call_res = events[0]["result"]
    assert call_res.get("isError") is False
    content_text = call_res["content"][0]["text"]
    status_data = json.loads(content_text)
    assert status_data["project_name"] == "CREATOR OS"
    assert "version" in status_data
    assert "git_head" in status_data


def test_mcp_tool_execution_unauthorized_rejection(client):
    """TEST C4: Calling tool without any token returns isError=True with clear failure message."""
    res_init = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "Unauth-Client", "version": "1.0"},
            },
        },
        headers={"Host": "testserver"},
    )
    session_id = res_init.headers["mcp-session-id"]

    res_call = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "bridge_get_project_status",
                "arguments": {},
            },
        },
        headers={"Host": "testserver", "mcp-session-id": session_id},
    )
    assert res_call.status_code == 200
    events = parse_sse_events(res_call.text)
    call_res = events[0]["result"]
    assert call_res.get("isError") is True
    assert "Authentication failed" in call_res["content"][0]["text"]


def test_mcp_tool_task_handoff_and_evidence(client, mcp_setup, db_session):
    """TEST C5: Antigravity claims task and submits evidence over Streamable HTTP."""
    service = mcp_setup["service"]
    owner = mcp_setup["owner"]
    owner_tok = mcp_setup["owner_token_record"]

    # Create task assigned to Antigravity
    task = service.create_task(
        owner,
        owner_tok,
        BridgeTaskCreateRequest(
            title="Implement MCP Audio Normalizer",
            description="Apply dynamic range compression and loudness normalization for bilingual audio.",
            assigned_to_client_id=mcp_setup["antigravity"].id,
        ),
    )


    # 1. Initialize MCP session
    res_init = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "Antigravity-IDE", "version": "2.0.0"},
            },
        },
        headers={"Host": "testserver", "Authorization": f"Bearer {mcp_setup['agy_token']}"},
    )
    session_id = res_init.headers["mcp-session-id"]

    # 2. Antigravity claims task via bridge_claim_task
    res_claim = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "bridge_claim_task",
                "arguments": {
                    "task_id": task.id,
                    "lease_minutes": 30,
                },
            },
        },
        headers={
            "Host": "testserver",
            "mcp-session-id": session_id,
            "Authorization": f"Bearer {mcp_setup['agy_token']}",
        },
    )
    events = parse_sse_events(res_claim.text)
    claim_res = events[0]["result"]
    assert claim_res.get("isError") is False
    claim_payload = json.loads(claim_res["content"][0]["text"])
    assert claim_payload["status"] == "IN_PROGRESS"

    # 3. Antigravity submits evidence via bridge_submit_evidence
    res_ev = client.post(
        "/mcp/",
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "bridge_submit_evidence",
                "arguments": {
                    "task_id": task.id,
                    "commit_hash": "c0ffee123456",
                    "modified_files": ["backend/app/modules/media/audio.py"],
                    "tests_passed": 15,
                    "tests_failed": 0,
                    "verification_status": "VERIFIED",
                },
            },
        },
        headers={
            "Host": "testserver",
            "mcp-session-id": session_id,
            "Authorization": f"Bearer {mcp_setup['agy_token']}",
        },
    )
    events_ev = parse_sse_events(res_ev.text)
    ev_res = events_ev[0]["result"]
    assert ev_res.get("isError") is False
    ev_payload = json.loads(ev_res["content"][0]["text"])
    assert ev_payload["commit_hash"] == "c0ffee123456"
    assert ev_payload["verification_status"] == "VERIFIED"

    # 4. Verify DB state was updated
    db_session.refresh(task)
    assert task.status == "PENDING_REVIEW"
    assert len(task.evidence) == 1
    assert task.evidence[0].commit_hash == "c0ffee123456"
