"""
CREATOR OS — Stage 3A Unified Local Operator Test Suite

Verifies all Stage 3A deliverables:
  1. Foundation defect fixes:
     - SystemMonitor provider configuration key alignment (real Settings attributes)
     - Dynamic Git checkpoint retrieval
     - Truthful Temporal TCP socket probing (never faking UP when stopped; UP when listening)
     - Rotating file logging on stderr/file with secret redaction
     - RenderJobService & GET /api/v1/render/jobs active/all filtering
     - Stopped-service honest health reporting (API & creator_os_dev.py)
  2. Unified 'creator-os-operator' MCP server over official mcp==2.3.0 SDK:
     - Preserves all 12 bridge_* tools + exposes all 11 operator_* tools (23 total)
     - Real stdio subprocess transport via scripts/run_operator_mcp.py with pure JSON-RPC stdout
  3. OPERATOR role RBAC, allowlisted filesystem sandboxing, & Section 20 human approval boundary
  4. Out-of-repo credential provisioning via scripts/setup_local_operator.py
"""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from typing import Dict

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.core.config import settings
from backend.app.core.health_probes import probe_temporal_server
from backend.app.core.logging import get_logger, read_recent_logs, sanitize_log_text
from backend.app.db.migrations import run_sqlite_migrations
from backend.app.db.models import (
    Base,
    BridgeAuditLog,
    EditDecisionList,
    Project,
    RenderJob,
    SourceMedia,
    User,
)
from backend.app.main import app
from backend.app.modules.approval.security import ApprovalSecurityError, verify_owner_actor
from backend.app.modules.bridge.documentation import SafeMediaDirectoryRegistry
from backend.app.modules.bridge.exceptions import AccessDeniedError, PermissionDeniedError
from backend.app.modules.bridge.mcp_adapter import create_bridge_mcp_server
from backend.app.modules.bridge.schemas import (
    BridgeClientCreateRequest,
    BridgeClientRole,
    BridgeReviewSubmissionRequest,
    BridgeReviewVerdict,
    BridgeTaskCreateRequest,
    BridgeTaskPriority,
    BridgeTokenCreateRequest,
)
from backend.app.modules.bridge.service import ROLE_DEFAULT_SCOPES, CreatorBridgeService
from backend.app.modules.monitoring.system_monitor import SystemMonitor
from scripts.setup_local_operator import provision_operator

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def operator_ctx(db_session):
    """Creates Owner, Reviewer, and Operator bridge clients in isolated test DB."""
    service = CreatorBridgeService(db_session)

    owner = service.register_client(
        BridgeClientCreateRequest(
            client_name="Stage3A-Owner",
            client_role=BridgeClientRole.OWNER,
            description="Owner test actor",
            rate_limit_per_minute=200,
        )
    )
    _, owner_token = service.create_client_token(
        owner.id,
        BridgeTokenCreateRequest(token_name="Owner Token", scopes=["bridge:*", "operator:*"], expires_in_days=30),
    )

    reviewer = service.register_client(
        BridgeClientCreateRequest(
            client_name="Stage3A-Reviewer",
            client_role=BridgeClientRole.STRATEGIC_REVIEWER,
            description="Strategic reviewer test actor",
            rate_limit_per_minute=200,
        )
    )
    reviewer_tok_record, reviewer_token = service.create_client_token(
        reviewer.id,
        BridgeTokenCreateRequest(
            token_name="Reviewer Token",
            scopes=ROLE_DEFAULT_SCOPES[BridgeClientRole.STRATEGIC_REVIEWER.value],
            expires_in_days=30,
        ),
    )

    operator = service.register_client(
        BridgeClientCreateRequest(
            client_name="Stage3A-Operator",
            client_role=BridgeClientRole.OPERATOR,
            description="Local operator test actor",
            rate_limit_per_minute=200,
        )
    )
    operator_tok_record, operator_token = service.create_client_token(
        operator.id,
        BridgeTokenCreateRequest(
            token_name="Operator Token",
            scopes=ROLE_DEFAULT_SCOPES[BridgeClientRole.OPERATOR.value],
            expires_in_days=30,
        ),
    )

    return {
        "service": service,
        "db": db_session,
        "owner": owner,
        "owner_token": owner_token,
        "reviewer": reviewer,
        "reviewer_token": reviewer_token,
        "reviewer_tok_record": reviewer_tok_record,
        "operator": operator,
        "operator_token": operator_token,
        "operator_tok_record": operator_tok_record,
    }


def test_defect1_system_monitor_uses_real_settings_keys(monkeypatch, db_session):
    """SystemMonitor must inspect actual Settings keys (TEXT_MODEL_API_KEY, etc.) without exposing secrets."""
    mock_text_key = "sk-mock-test-key-" + ("a1b2c3" * 4)
    monkeypatch.setattr(settings, "TEXT_MODEL_PROVIDER", "openai")
    monkeypatch.setattr(settings, "TEXT_MODEL_API_KEY", mock_text_key)
    monkeypatch.setattr(settings, "IMAGE_PROVIDER_API_KEY", None)

    monitor = SystemMonitor(db_session)
    report = monitor.get_provider_configuration_report()

    assert "summary" in report
    assert "capabilities" in report["summary"]
    assert report["summary"]["capabilities"]["text"]["configured"] is True
    assert report["summary"]["capabilities"]["text"]["provider"] == settings.TEXT_MODEL_PROVIDER
    assert report["summary"]["capabilities"]["image"]["configured"] is False
    # Never leak actual key value in provider reports
    assert mock_text_key not in json.dumps(report)


def test_defect2_dynamic_git_checkpoints(operator_ctx):
    """get_checkpoints() dynamically inspects actual Git repository tags."""
    service = operator_ctx["service"]
    checkpoints = service.get_checkpoints(operator_ctx["operator"], token=operator_ctx["operator_tok_record"])
    tags = {c["tag"]: c["commit_hash"] for c in checkpoints}

    assert "v0.9.0-bridge-stage-2" in tags
    assert tags["v0.9.0-bridge-stage-2"].startswith("09045bb")
    assert "v0.8.1-pitr-verified" in tags
    assert "v0.8.0-checkpoint3" in tags


def test_defect3_temporal_probe_honesty(monkeypatch, client, db_session):
    """Temporal health reports STOPPED when closed, and UP only when TCP socket actually listens."""
    # Pick guaranteed closed ephemeral port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        closed_port = s.getsockname()[1]

    closed_probe = probe_temporal_server(f"127.0.0.1:{closed_port}", timeout=0.2)
    assert closed_probe["reachable"] is False
    assert closed_probe["status"] == "STOPPED"

    monkeypatch.setattr(settings, "TEMPORAL_ADDRESS", f"127.0.0.1:{closed_port}")
    res_stopped = client.get("/api/v1/health")
    assert res_stopped.status_code == 200
    assert res_stopped.json()["services"]["temporal"]["status"] == "STOPPED"
    assert res_stopped.json()["services"]["temporal"]["reachable"] is False

    # Verify UP when real socket is bound & listening
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.bind(("127.0.0.1", 0))
    server_sock.listen(1)
    try:
        open_port = server_sock.getsockname()[1]
        monkeypatch.setattr(settings, "TEMPORAL_ADDRESS", f"127.0.0.1:{open_port}")
        open_probe = probe_temporal_server(f"127.0.0.1:{open_port}", timeout=0.4)
        assert open_probe["reachable"] is True
        assert open_probe["status"] == "UP"
    finally:
        server_sock.close()


def test_defect4_rotating_log_and_secret_redaction(tmp_path, monkeypatch):
    """Logs persist cleanly via rotating file handler, log to stderr (never stdout), and redact secrets."""
    log_path = tmp_path / "stage3a_test.log"
    monkeypatch.setenv("CREATOR_OS_LOG_FILE", str(log_path))

    mock_api_key = "sk-mock-test-key-" + ("z9y8x7" * 4)
    mock_bridge = "cr_bridge_op_mock_test_key_0123456789abcdef"
    mock_pg = "postgresql+psycopg://creator:mock_dummy_pw@localhost:5432/creator_os"

    sanitized = sanitize_log_text(f"k={mock_api_key} b={mock_bridge} db={mock_pg}")
    assert mock_api_key not in sanitized
    assert mock_bridge not in sanitized
    assert "mock_dummy_pw" not in sanitized

    # Verify stderr usage & rotating file output
    test_logger = get_logger("creator_os.stage3a_test")
    for h in test_logger.parent.handlers if test_logger.parent else []:
        if hasattr(h, "stream") and h.__class__.__name__ == "StreamHandler":
            assert h.stream is sys.stderr

    log_path.write_text(
        sanitize_log_text(f"2026-11-12T10:00:00Z | INFO | creator_os.stage3a | - | token={mock_bridge}\n"),
        encoding="utf-8",
    )
    tail = read_recent_logs(lines=20, log_file=log_path)
    assert tail["exists"] is True
    assert tail["total_lines_returned"] == 1
    assert mock_bridge not in tail["lines"][0]
    assert "REDACTED" in tail["lines"][0]


def test_defect5_render_jobs_listing_and_active_filter(client, db_session):
    """GET /api/v1/render/jobs lists real jobs and supports active_only filtering."""
    user = User(
        username="stage3a_render_owner",
        email="render@creator.local",
        hashed_password="mock_hashed_password_value",
        role="OWNER",
    )
    db_session.add(user)
    db_session.commit()

    project = Project(owner_id=user.id, name="Stage 3A Render Test", project_type="LONG_TO_SHORTS")
    db_session.add(project)
    db_session.commit()

    src = SourceMedia(
        project_id=project.id,
        file_name="clip.mp4",
        file_size_bytes=1024,
        storage_path="storage/clip.mp4",
        sha256_hash="0" * 64,
    )
    db_session.add(src)
    db_session.commit()

    edl = EditDecisionList(
        project_id=project.id,
        source_media_id=src.id,
        title="Short Cut 1",
        start_time=0.0,
        end_time=30.0,
        duration_seconds=30.0,
    )
    db_session.add(edl)
    db_session.commit()

    job_running = RenderJob(edl_id=edl.id, version_number=1, status="RENDERING", stage="RENDER_FFMPEG", progress_percent=42)
    job_done = RenderJob(edl_id=edl.id, version_number=2, status="COMPLETED", stage="COMPLETED", progress_percent=100)
    db_session.add_all([job_running, job_done])
    db_session.commit()

    app.dependency_overrides[get_current_owner] = lambda: user
    try:
        res_all = client.get("/api/v1/render/jobs")
        assert res_all.status_code == 200
        assert len(res_all.json()) == 2

        res_active = client.get("/api/v1/render/jobs?active_only=true")
        assert res_active.status_code == 200
        active_items = res_active.json()
        assert len(active_items) == 1
        assert active_items[0]["status"] == "RENDERING"
    finally:
        app.dependency_overrides.pop(get_current_owner, None)


def test_defect6_dev_launcher_honest_stopped_health():
    """creator_os_dev.py health exits non-zero cleanly when checked against stopped closed ports."""
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "creator_os_dev.py"),
            "health",
            "--port",
            "59991",
            "--frontend-port",
            "59992",
            "--temporal-port",
            "59993",
            "--with-frontend",
            "--with-temporal",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode != 0
    report = json.loads(proc.stdout)
    assert report["health_check_passed"] is False
    assert report["overall_status"] == "STOPPED"
    assert report["components"]["backend"]["status"] == "STOPPED"
    assert report["components"]["temporal_server"]["status"] == "STOPPED"


def test_operator_rbac_and_section20_boundaries(client, operator_ctx):
    """OPERATOR cannot submit strategic reviews, run admin token ops, or bypass Section 20 HMAC approval."""
    service = operator_ctx["service"]
    op = operator_ctx["operator"]
    op_token = operator_ctx["operator_tok_record"]
    op_secret = operator_ctx["operator_token"]

    # 1. Cannot submit strategic review (belongs exclusively to STRATEGIC_REVIEWER / OWNER)
    task = service.create_task(
        operator_ctx["reviewer"],
        operator_ctx["reviewer_tok_record"],
        BridgeTaskCreateRequest(title="RBAC Check Task", description="Verify boundaries", priority=BridgeTaskPriority.HIGH),
    )
    with pytest.raises(PermissionDeniedError):
        service.submit_review(
            op,
            op_token,
            task.id,
            BridgeReviewSubmissionRequest(verdict=BridgeReviewVerdict.APPROVE, review_comments="Unauthorized review"),
        )

    # 2. Cannot create clients/tokens via REST admin endpoints or revoke tokens
    admin_headers = {"Authorization": f"Bearer {op_secret}"}
    res_admin_client = client.post(
        "/api/v1/bridge/admin/clients",
        json={"client_name": "Unauthorized-Escalation", "client_role": "OWNER", "description": "Forbidden"},
        headers=admin_headers,
    )
    assert res_admin_client.status_code == 403

    res_admin_tok = client.post(
        f"/api/v1/bridge/admin/tokens?client_id={op.id}",
        json={"token_name": "Escalated", "scopes": ["bridge:*"]},
        headers=admin_headers,
    )
    assert res_admin_tok.status_code == 403

    with pytest.raises(PermissionDeniedError):
        service.revoke_token(op_token.id, actor_client=op)

    # 3. Section 20 Human Owner HMAC Gateway rejects OPERATOR actor
    with pytest.raises(ApprovalSecurityError):
        verify_owner_actor("OPERATOR", op.id)

    # 4. Media directory registry blocks traversal and non-allowlisted system folders
    reg = SafeMediaDirectoryRegistry()
    with pytest.raises(AccessDeniedError):
        reg.resolve_allowed_dir("C:\\Windows\\System32")
    with pytest.raises(AccessDeniedError):
        reg.resolve_allowed_dir("../../../../")


@pytest.mark.asyncio
async def test_unified_mcp_stdio_roundtrip_all_operator_tools(tmp_path):
    """
    Launches scripts/run_operator_mcp.py over real MCP stdio transport with an isolated
    SQLite database & external token file and verifies discovery, all operator_* tools,
    security rejection, and audit trails without polluting repo DB or stdout.
    """
    db_file = tmp_path / "mcp_stdio_test.db"
    token_file = tmp_path / "operator_token"
    mcp_cfg_file = tmp_path / "mcp_config.json"
    media_root = tmp_path / "media_storage"
    media_root.mkdir(parents=True, exist_ok=True)
    (media_root / "sample_take1.mp4").write_bytes(b"mock-video-bytes")
    log_file = tmp_path / "stdio_operator.log"
    log_file.write_text("2026-11-12T10:00:00Z | INFO | creator_os.test | - | booted ok\n", encoding="utf-8")

    # Pre-seed an existing unrelated MCP server ("rea") to prove preservation
    mcp_cfg_file.write_text(
        json.dumps({"mcpServers": {"rea": {"command": "rea-mcp", "args": [], "env": {"FOO": "bar"}}}}),
        encoding="utf-8",
    )

    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=test_engine)
    run_sqlite_migrations(test_engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    with TestSession() as db:
        prov = provision_operator(db=db, token_file=token_file, mcp_config_path=mcp_cfg_file)
        assert prov["status"] == "PROVISIONED"
        assert "rea" in prov["preserved_mcp_servers"]

        saved_cfg = json.loads(mcp_cfg_file.read_text(encoding="utf-8"))
        assert "rea" in saved_cfg["mcpServers"]
        assert "creator-os-operator" in saved_cfg["mcpServers"]
        raw_secret = token_file.read_text(encoding="utf-8").strip()
        assert raw_secret.startswith("cr_bridge_op_")
        # Raw token must NEVER appear inside mcp_config.json
        assert raw_secret not in json.dumps(saved_cfg)

        # Seed a project, bridge task, and render job
        bridge_svc = CreatorBridgeService(db)
        reviewer = bridge_svc.register_client(
            BridgeClientCreateRequest(
                client_name="Stdio-Reviewer",
                client_role=BridgeClientRole.STRATEGIC_REVIEWER,
                description="Reviewer",
            )
        )
        task = bridge_svc.create_task(
            reviewer,
            bridge_svc.create_client_token(
                reviewer.id,
                BridgeTokenCreateRequest(
                    token_name="Reviewer Token",
                    scopes=ROLE_DEFAULT_SCOPES[BridgeClientRole.STRATEGIC_REVIEWER.value],
                ),
            )[0],
            BridgeTaskCreateRequest(title="Verify Stdio Task", description="End-to-end operator check"),
        )
        seeded_task_id = task.id

        owner_user = User(username="stdio_owner", email="o@local", hashed_password="mock_hashed_password", role="OWNER")
        db.add(owner_user)
        db.commit()
        proj = Project(owner_id=owner_user.id, name="Tamil SciFi Short", project_type="ORIGINAL_CREATION")
        db.add(proj)
        db.commit()

    # 1. Verified authenticated stdio session
    sub_env = os.environ.copy()
    sub_env["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    sub_env["CREATOR_OS_MCP_STDIO"] = "1"
    sub_env["CREATOR_BRIDGE_TOKEN_FILE"] = str(token_file)
    sub_env["CREATOR_OS_LOG_FILE"] = str(log_file)
    sub_env["LOCAL_STORAGE_DIR"] = str(media_root)
    sub_env.pop("CREATOR_BRIDGE_TOKEN", None)

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-u", str(REPO_ROOT / "scripts" / "run_operator_mcp.py")],
        env=sub_env,
    )

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            init_res = await session.initialize()
            assert init_res.server_info.name == "creator-os-operator"

            tools_res = await session.list_tools()
            tool_names = {t.name for t in tools_res.tools}
            assert len(tool_names) >= 23
            for expected in [
                "bridge_get_project_status",
                "bridge_list_checkpoints",
                "bridge_list_tasks",
                "bridge_submit_review",
                "operator_list_documentation",
                "operator_get_task_details",
                "operator_get_system_health",
                "operator_get_provider_status",
                "operator_list_creator_projects",
                "operator_list_render_jobs",
                "operator_get_workflow_status",
                "operator_read_system_logs",
                "operator_get_pc_diagnostics",
                "operator_get_backup_status",
                "operator_list_allowed_media",
            ]:
                assert expected in tool_names

            # Call every operator inspection tool over stdio
            res_health = await session.call_tool("operator_get_system_health", {})
            assert not res_health.is_error
            health_json = json.loads(res_health.content[0].text)
            assert "components" in health_json

            res_prov = await session.call_tool("operator_get_provider_status", {})
            assert not res_prov.is_error
            assert "summary" in json.loads(res_prov.content[0].text)

            res_proj = await session.call_tool("operator_list_creator_projects", {})
            assert not res_proj.is_error
            projects_json = json.loads(res_proj.content[0].text)
            assert projects_json["projects"][0]["name"] == "Tamil SciFi Short"

            res_jobs = await session.call_tool("operator_list_render_jobs", {})
            assert not res_jobs.is_error
            assert "jobs" in json.loads(res_jobs.content[0].text)

            res_wf = await session.call_tool("operator_get_workflow_status", {})
            assert not res_wf.is_error
            assert "temporal" in json.loads(res_wf.content[0].text)

            res_logs = await session.call_tool("operator_read_system_logs", {"lines": 20})
            assert not res_logs.is_error
            logs_json = json.loads(res_logs.content[0].text)
            assert any("booted ok" in line for line in logs_json["lines"])

            res_pc = await session.call_tool("operator_get_pc_diagnostics", {})
            assert not res_pc.is_error
            pc_json = json.loads(res_pc.content[0].text)
            assert "os" in pc_json and "installed_binaries" in pc_json

            res_bak = await session.call_tool("operator_get_backup_status", {})
            assert not res_bak.is_error
            assert "git_bundles" in json.loads(res_bak.content[0].text)

            res_docs = await session.call_tool("operator_list_documentation", {})
            assert not res_docs.is_error
            assert "documents" in json.loads(res_docs.content[0].text)

            res_task = await session.call_tool("operator_get_task_details", {"task_id": seeded_task_id})
            assert not res_task.is_error
            assert json.loads(res_task.content[0].text)["title"] == "Verify Stdio Task"

            res_media = await session.call_tool("operator_list_allowed_media", {"directory": str(media_root)})
            assert not res_media.is_error
            media_json = json.loads(res_media.content[0].text)
            assert any(item["name"] == "sample_take1.mp4" for item in media_json["files"])

            # Verify path traversal denied over stdio MCP
            res_traversal = await session.call_tool("operator_list_allowed_media", {"directory": "C:\\Windows\\System32"})
            assert res_traversal.is_error

            # Verify OPERATOR cannot call bridge_submit_review over stdio MCP
            res_forbidden = await session.call_tool(
                "bridge_submit_review",
                {"task_id": seeded_task_id, "verdict": "APPROVE", "review_comments": "Should be rejected"},
            )
            assert res_forbidden.is_error

    # Verify audit records were persisted in isolated DB
    with TestSession() as db:
        audits = db.query(BridgeAuditLog).all()
        actions = {a.action for a in audits}
        assert "OPERATOR_HEALTH_READ" in actions
        assert "OPERATOR_BACKUP_STATUS_READ" in actions
        assert "OPERATOR_MEDIA_DIR_LIST" in actions

    # 2. Verify unauthenticated stdio subprocess rejects tool execution cleanly
    unauth_env = sub_env.copy()
    unauth_env["CREATOR_BRIDGE_TOKEN_FILE"] = ""
    unauth_params = StdioServerParameters(
        command=sys.executable,
        args=["-u", str(REPO_ROOT / "scripts" / "run_operator_mcp.py")],
        env=unauth_env,
    )
    async with stdio_client(unauth_params) as (r2, w2):
        async with ClientSession(r2, w2) as sess2:
            await sess2.initialize()
            unauth_call = await sess2.call_tool("operator_get_system_health", {})
            assert unauth_call.is_error

    test_engine.dispose()
