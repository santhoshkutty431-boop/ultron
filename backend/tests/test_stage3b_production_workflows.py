"""
CREATOR OS — Stage 3B Production Workflow, Defect Fix, MCP & Temporal Recovery Tests

Verifies:
  - Stage 3B defect fixes (STORAGE_LOCAL_ROOT alias, dynamic test count, pending approvals query).
  - SQLite WAL + busy_timeout + foreign_keys configuration and dual-engine schema migrations.
  - Honest 503 TEMPORAL_UNAVAILABLE reporting when Temporal is down and anti-duplicate guards.
  - Real Temporal worker crash/kill & restart recovery on ClipRenderingWorkflow.
  - Unified `creator-os-operator` MCP stdio server (33 tools), scope sync, RBAC, and Section 20 enforcement.
  - Local Whisper language resolution and honest unconfigured reporting.
"""

import asyncio
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import zipfile

from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.db.migrations import upgrade_core_schema
from backend.app.db.models import (
    ApprovalRequest,
    Base,
    BridgeAuditLog,
    EditDecisionList,
    ProductionJob,
    Project,
    ProjectSettings,
    PublishingJob,
    RenderJob,
    RenderVersion,
    SourceMedia,
    User,
)
from backend.app.db.session import configure_sqlite_wal
from backend.app.main import app
from backend.app.modules.animation.prep_service import AnimationPrepService
from backend.app.modules.approval.security import ApprovalSecurityError
from backend.app.modules.approval.service import ApprovalService
from backend.app.db.bridge_migrations import upgrade_bridge_schema
from backend.app.modules.bridge.exceptions import AccessDeniedError
from backend.app.modules.bridge.schemas import (
    BridgeClientCreateRequest,
    BridgeClientRole,
    BridgeTokenCreateRequest,
)
from backend.app.modules.bridge.service import CreatorBridgeService, ROLE_DEFAULT_SCOPES
from backend.app.modules.edl.service import EDLService
from backend.app.modules.media.ingestion_service import MediaIngestionService
from backend.app.modules.media.storage import LocalStorageDriver
from backend.app.modules.rendering.job_service import RenderJobService
from backend.app.modules.transcription.adapters.local_whisper import (
    LocalWhisperTranscriptionAdapter,
    is_faster_whisper_available,
    resolve_whisper_language,
)
from backend.app.modules.transcription.base import TranscriptionNotConfiguredError
from backend.app.modules.transcription.pipeline_service import TranscriptionPipelineService
from backend.app.modules.workflows.temporal_client import (
    TemporalUnavailableError,
    TemporalWorkflowService,
)
from scripts.setup_local_operator import provision_operator

REPO_ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_SAMPLE = REPO_ROOT / "tests" / "fixtures" / "media" / "synthetic_test_short.mp4"


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _resolve_temporal_binary():
    found = shutil.which("temporal") or shutil.which("temporal.exe")
    if found:
        return found
    candidate = Path(r"C:\Users\Admin\tools\temporal\temporal.exe")
    return str(candidate) if candidate.is_file() else None


def _wait_tcp(host: str, port: int, timeout_s: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def _stop_proc(proc) -> None:
    if not proc or proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False)
    else:
        proc.terminate()
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()


def test_stage3b_defect_fixes_config_inventory_and_approvals(db_session):
    # 1. STORAGE_LOCAL_ROOT alias matches LOCAL_STORAGE_DIR
    assert settings.STORAGE_LOCAL_ROOT == settings.LOCAL_STORAGE_DIR

    # 2. Seed an AWAITING_REVIEW approval and check get_project_status counts both accurately
    owner = User(
        id="owner-stage3b-1",
        username="owner3b",
        email="owner3b@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )
    db_session.add(owner)
    db_session.flush()

    proj = Project(
        id="proj-stage3b-1",
        owner_id=owner.id,
        name="Defect Fix Check",
        project_type="LONG_TO_SHORTS",
        language="ta-en",
        status="DRAFT",
    )
    db_session.add(proj)
    db_session.flush()

    edl = EditDecisionList(
        id="edl-stage3b-1",
        project_id=proj.id,
        source_media_id="src-dummy",
        title="Clip",
        start_time=0.0,
        end_time=2.0,
        duration_seconds=2.0,
    )
    # Create dummy SourceMedia first to satisfy FK integrity
    sm = SourceMedia(
        id="src-dummy",
        project_id=proj.id,
        file_name="clip.mp4",
        storage_path="projects/proj-stage3b-1/source/clip.mp4",
        file_size_bytes=1024,
        sha256_hash="0" * 64,
        mime_type="video/mp4",
        status="READY",
    )
    db_session.add(sm)
    db_session.add(edl)
    db_session.flush()

    rv = RenderVersion(
        id="rv-stage3b-1",
        edl_id=edl.id,
        version_number=1,
        storage_path="projects/proj-stage3b-1/renders/v1.mp4",
        file_size_bytes=2048,
        sha256_hash="a" * 64,
        duration_seconds=2.0,
        width=720,
        height=1280,
        aspect_ratio="9:16",
        frame_rate=30.0,
        video_codec="h264",
        audio_codec="aac",
    )
    db_session.add(rv)
    db_session.flush()

    appr = ApprovalRequest(
        id="appr-stage3b-1",
        project_id=proj.id,
        render_version_id=rv.id,
        media_sha256="a" * 64,
        title="Needs Review",
        destination_platforms=["YOUTUBE_SHORTS"],
        publishing_mode="MANUAL_EXPORT",
        status="AWAITING_REVIEW",
    )
    db_session.add(appr)
    db_session.commit()

    svc = CreatorBridgeService(db_session)
    client = svc.register_client(
        BridgeClientCreateRequest(
            client_name="Defect-Check-Operator",
            client_role=BridgeClientRole.OPERATOR,
            description="Operator",
        )
    )
    status_res = svc.get_project_status(client)
    assert status_res["total_tests"] >= 1095
    assert status_res["pending_approvals_count"] >= 1


def test_sqlite_wal_configuration_and_dual_engine_schema_migrations(tmp_path):
    db_file = tmp_path / "wal_check.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    try:
        configure_sqlite_wal(eng)
        Base.metadata.create_all(bind=eng)
        upgrade_core_schema(eng)
        # Idempotent second run must not raise
        upgrade_core_schema(eng)

        with eng.connect() as conn:
            mode = conn.execute(text("PRAGMA journal_mode")).scalar()
            timeout = conn.execute(text("PRAGMA busy_timeout")).scalar()
            fk = conn.execute(text("PRAGMA foreign_keys")).scalar()
            assert str(mode).lower() == "wal"
            assert int(timeout) == 5000
            assert int(fk) == 1

            cols_rj = {r[1] for r in conn.execute(text("PRAGMA table_info(render_jobs)")).fetchall()}
            cols_pj = {r[1] for r in conn.execute(text("PRAGMA table_info(production_jobs)")).fetchall()}
            cols_sm = {r[1] for r in conn.execute(text("PRAGMA table_info(source_media)")).fetchall()}
            assert {"temporal_workflow_id", "temporal_run_id", "heartbeat_at", "attempt_count"}.issubset(cols_rj)
            assert {"temporal_workflow_id", "temporal_run_id", "heartbeat_at", "error_code"}.issubset(cols_pj)
            assert {"source_origin_path", "ingest_mode"}.issubset(cols_sm)
    finally:
        eng.dispose()

    # Verify PostgreSQL dialect DDL compilation compatibility for core schema
    pg_dialect = postgresql.dialect()
    for table_name in ("source_media", "render_jobs", "production_jobs"):
        tbl = Base.metadata.tables[table_name]
        sql = str(tbl.create_if_not_exists if hasattr(tbl, "create_if_not_exists") else "")
        from sqlalchemy.schema import CreateTable

        ddl = str(CreateTable(tbl).compile(dialect=pg_dialect))
        assert "temporal_workflow_id" in ddl or table_name == "source_media"


def test_temporal_unavailable_honest_failure_and_no_orphans(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_DIR", str(tmp_path / "storage"))
    dead_port = _find_free_port()
    dead_temporal = TemporalWorkflowService(address=f"127.0.0.1:{dead_port}")

    owner = User(
        id="owner-3b-dead",
        username="dead_temporal_owner",
        email="dead@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )
    db_session.add(owner)
    proj = Project(
        id="proj-3b-dead",
        owner_id=owner.id,
        name="Dead Temporal",
        project_type="LONG_TO_SHORTS",
        language="ta-en",
        status="DRAFT",
    )
    db_session.add(proj)
    db_session.add(ProjectSettings(project_id=proj.id))
    db_session.commit()

    allowed_dir = tmp_path / "allowed_in"
    allowed_dir.mkdir()
    sample_copy = allowed_dir / SYNTHETIC_SAMPLE.name
    shutil.copy2(SYNTHETIC_SAMPLE, sample_copy)
    monkeypatch.setenv("CREATOR_OS_ALLOWED_MEDIA_DIRS", str(allowed_dir))

    # Importing local media with Temporal offline must fail fast BEFORE saving files or inserting SourceMedia
    ingestion_svc = MediaIngestionService(db_session, temporal_service=dead_temporal)
    with pytest.raises(TemporalUnavailableError) as exc_info:
        ingestion_svc.import_local_media(
            project_id=proj.id,
            file_path=str(sample_copy),
            trigger_workflow=True,
            require_temporal=True,
        )
    assert exc_info.value.error_code == "TEMPORAL_UNAVAILABLE"
    assert db_session.query(SourceMedia).filter(SourceMedia.project_id == proj.id).count() == 0

    # Animation prep with Temporal offline must raise TemporalUnavailableError
    anim_svc = AnimationPrepService(db_session, temporal_service=dead_temporal)
    with pytest.raises(TemporalUnavailableError):
        anim_svc.start_animation_prep(
            project_id=proj.id,
            creative_direction="Space Pongal",
            require_temporal=True,
        )

    # Disallowed path outside registry must be rejected cleanly
    outside_file = tmp_path / "outside.mp4"
    shutil.copy2(SYNTHETIC_SAMPLE, outside_file)
    with pytest.raises(AccessDeniedError):
        ingestion_svc.import_local_media(
            project_id=proj.id,
            file_path=str(outside_file),
            trigger_workflow=False,
        )


def test_rest_api_returns_503_when_async_workflow_temporal_unavailable(db_session, tmp_path, monkeypatch):
    from backend.app.api.v1.endpoints.auth import get_current_owner
    from backend.app.db.session import get_db

    monkeypatch.setattr(settings, "LOCAL_STORAGE_DIR", str(tmp_path / "api_storage"))
    dead_port = _find_free_port()
    monkeypatch.setattr(settings, "TEMPORAL_ADDRESS", f"127.0.0.1:{dead_port}")

    owner = User(
        id="owner-api-3b",
        username="api3b_owner",
        email="api3b@example.com",
        hashed_password="x",
        role="OWNER",
        is_active=True,
    )
    db_session.add(owner)
    proj = Project(
        id="proj-api-3b",
        owner_id=owner.id,
        name="API 503 Check",
        project_type="LONG_TO_SHORTS",
        language="ta-en",
        status="DRAFT",
    )
    db_session.add(proj)
    sm = SourceMedia(
        id="sm-api-3b",
        project_id=proj.id,
        file_name="sample.mp4",
        storage_path="projects/proj-api-3b/source/sample.mp4",
        file_size_bytes=SYNTHETIC_SAMPLE.stat().st_size,
        sha256_hash="b" * 64,
        mime_type="video/mp4",
        duration_seconds=3.0,
        status="READY",
    )
    db_session.add(sm)
    edl = EditDecisionList(
        id="edl-api-3b",
        project_id=proj.id,
        source_media_id=sm.id,
        title="Clip",
        start_time=0.0,
        end_time=2.0,
        duration_seconds=2.0,
    )
    db_session.add(edl)
    db_session.commit()

    def override_db():
        yield db_session

    def override_owner():
        return owner

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_owner] = override_owner
    try:
        client = TestClient(app)
        resp = client.post(f"/api/v1/render/start/{edl.id}?async_workflow=true")
        assert resp.status_code == 503
        assert "TEMPORAL_UNAVAILABLE" in json.dumps(resp.json())
    finally:
        app.dependency_overrides.clear()


def test_local_whisper_language_helper_and_honest_unconfigured_state(db_session, tmp_path, monkeypatch):
    assert resolve_whisper_language("ta") == ("ta", None)
    assert resolve_whisper_language("en") == ("en", None)
    lang_t, prompt_t = resolve_whisper_language("tanglish")
    assert lang_t is None and "Tanglish" in (prompt_t or "")

    if not is_faster_whisper_available() and not shutil.which("whisper"):
        adapter = LocalWhisperTranscriptionAdapter()
        assert adapter.is_configured() is False
        assert adapter.backend_runtime == "unconfigured"

        monkeypatch.setattr(settings, "LOCAL_STORAGE_DIR", str(tmp_path / "whisper_store"))
        owner = User(
            id="owner-w-1",
            username="w1_owner",
            email="w1@example.com",
            hashed_password="x",
            role="OWNER",
            is_active=True,
        )
        proj = Project(
            id="proj-w-1",
            owner_id=owner.id,
            name="Whisper Honest Test",
            project_type="LONG_TO_SHORTS",
            language="ta-en",
            status="DRAFT",
        )
        storage = LocalStorageDriver(str(tmp_path / "whisper_store"))
        key = "projects/proj-w-1/source/s.mp4"
        storage.save_file(SYNTHETIC_SAMPLE, key)
        sm = SourceMedia(
            id="sm-w-1",
            project_id=proj.id,
            file_name="s.mp4",
            storage_path=key,
            file_size_bytes=SYNTHETIC_SAMPLE.stat().st_size,
            sha256_hash="c" * 64,
            mime_type="video/mp4",
            status="READY",
        )
        db_session.add_all([owner, proj, sm])
        db_session.commit()

        monkeypatch.setattr(settings, "TRANSCRIPTION_API_KEY", None)
        with pytest.raises(TranscriptionNotConfiguredError):
            TranscriptionPipelineService(db_session, storage_driver=storage).start_transcription(
                media_id=sm.id,
                language="ta-en",
                require_temporal=False,
            )


def test_live_temporal_worker_crash_and_restart_recovery(tmp_path):
    temporal_bin = _resolve_temporal_binary()
    if not temporal_bin:
        pytest.skip("Temporal CLI binary not installed on host")

    db_file = tmp_path / "recovery.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    temporal_db = tmp_path / "temporal_recovery.db"

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    configure_sqlite_wal(engine)
    Base.metadata.create_all(bind=engine)
    upgrade_core_schema(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    with Session() as db:
        owner = User(
            id="owner-rec",
            username="rec_owner",
            email="rec@example.com",
            hashed_password="x",
            role="OWNER",
            is_active=True,
        )
        proj = Project(
            id="proj-rec",
            owner_id=owner.id,
            name="Recovery Project",
            project_type="LONG_TO_SHORTS",
            language="ta-en",
            status="DRAFT",
        )
        storage = LocalStorageDriver(str(storage_dir))
        rel_key = "projects/proj-rec/source/sample.mp4"
        storage.save_file(SYNTHETIC_SAMPLE, rel_key)
        sm = SourceMedia(
            id="sm-rec",
            project_id=proj.id,
            file_name="sample.mp4",
            storage_path=rel_key,
            file_size_bytes=SYNTHETIC_SAMPLE.stat().st_size,
            sha256_hash="d" * 64,
            mime_type="video/mp4",
            duration_seconds=3.0,
            status="READY",
        )
        edl = EditDecisionList(
            id="edl-rec",
            project_id=proj.id,
            source_media_id=sm.id,
            title="Recovery Clip",
            start_time=0.0,
            end_time=2.0,
            duration_seconds=2.0,
            target_aspect_ratio="9:16",
            target_resolution="720x1280",
            subtitle_enabled=False,
        )
        db.add_all([owner, proj, sm, edl])
        db.commit()

    grpc_port = _find_free_port()
    ui_port = _find_free_port()
    temporal_addr = f"127.0.0.1:{grpc_port}"
    task_queue = f"creator-os-rec-{grpc_port}"

    env = os.environ.copy()
    env.update({
        "DATABASE_URL": db_url,
        "LOCAL_STORAGE_DIR": str(storage_dir),
        "TEMPORAL_ADDRESS": temporal_addr,
        "TEMPORAL_NAMESPACE": "default",
        "CREATOR_OS_TASK_QUEUE": task_queue,
        "PYTHONUNBUFFERED": "1",
    })

    temporal_proc = None
    worker_proc_1 = None
    worker_proc_2 = None
    t_log = open(tmp_path / "t.log", "w", encoding="utf-8")
    w1_log = open(tmp_path / "w1.log", "w", encoding="utf-8")
    w2_log = open(tmp_path / "w2.log", "w", encoding="utf-8")

    try:
        temporal_proc = subprocess.Popen(
            [
                temporal_bin,
                "server",
                "start-dev",
                "--ip",
                "127.0.0.1",
                "--port",
                str(grpc_port),
                "--ui-port",
                str(ui_port),
                "--db-filename",
                str(temporal_db),
            ],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=t_log,
            stderr=subprocess.STDOUT,
        )
        assert _wait_tcp("127.0.0.1", grpc_port, timeout_s=20.0)

        worker_proc_1 = subprocess.Popen(
            [sys.executable, "-u", str(REPO_ROOT / "workers" / "worker.py")],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=w1_log,
            stderr=subprocess.STDOUT,
        )

        temporal_svc = TemporalWorkflowService(address=temporal_addr, task_queue=task_queue)
        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            probe = temporal_svc.probe_connectivity(task_queue=task_queue, check_worker=True)
            if probe.get("worker_online"):
                break
            time.sleep(0.3)
        assert probe.get("worker_online") is True

        # Enqueue ClipRenderingWorkflow with real worker #1
        with Session() as db:
            orig_storage = settings.LOCAL_STORAGE_DIR
            settings.LOCAL_STORAGE_DIR = str(storage_dir)
            try:
                job_info = RenderJobService(db, temporal_service=temporal_svc).enqueue_render(
                    edl_id="edl-rec",
                    require_temporal=True,
                    require_worker=True,
                )
            finally:
                settings.LOCAL_STORAGE_DIR = orig_storage
            job_id = job_info["id"]
            wf_id = job_info["temporal"]["workflow_id"]

        # Wait just until worker #1 starts updating DB or kill immediately mid-flight, then restart worker #2!
        mid_deadline = time.monotonic() + 8.0
        while time.monotonic() < mid_deadline:
            with Session() as db:
                rj = db.query(RenderJob).filter(RenderJob.id == job_id).first()
                if rj and rj.status in ("PREPARING", "RENDERING", "COMPLETED"):
                    break
            time.sleep(0.1)

        # Simulate unexpected worker crash
        _stop_proc(worker_proc_1)

        # Spawn replacement worker #2 cleanly on same Temporal task queue
        worker_proc_2 = subprocess.Popen(
            [sys.executable, "-u", str(REPO_ROOT / "workers" / "worker.py")],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=w2_log,
            stderr=subprocess.STDOUT,
        )

        done_deadline = time.monotonic() + 95.0
        wf_status = "UNKNOWN"
        while time.monotonic() < done_deadline:
            wf_desc = temporal_svc.describe_workflow(wf_id)
            wf_status = wf_desc.get("status", "UNKNOWN")
            if wf_status == "COMPLETED":
                break
            time.sleep(0.5)
        assert wf_status == "COMPLETED"

        # Verify zero duplicate versions & zero duplicate approvals
        with Session() as db:
            rj = db.query(RenderJob).filter(RenderJob.id == job_id).first()
            versions = db.query(RenderVersion).filter(RenderVersion.edl_id == "edl-rec").all()
            approvals = db.query(ApprovalRequest).filter(ApprovalRequest.project_id == "proj-rec").all()
            pub_jobs = db.query(PublishingJob).all()
            assert rj.status == "COMPLETED"
            assert rj.attempt_count >= 1
            assert rj.heartbeat_at is not None
            assert len(versions) == 1
            assert (storage_dir / versions[0].storage_path).is_file()
            assert len(approvals) == 1
            assert approvals[0].status == "AWAITING_REVIEW"
            assert approvals[0].publishing_mode == "MANUAL_EXPORT"
            assert len(pub_jobs) == 0
    finally:
        _stop_proc(worker_proc_1)
        _stop_proc(worker_proc_2)
        _stop_proc(temporal_proc)
        for fh in (w1_log, w2_log, t_log):
            fh.close()
        engine.dispose()


def test_mcp_stdio_33_tools_rbac_audit_and_scope_sync(tmp_path):
    db_file = tmp_path / "mcp_33.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    storage_dir = tmp_path / "mcp_storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    allowed_dir = tmp_path / "mcp_allowed"
    allowed_dir.mkdir(parents=True, exist_ok=True)
    staged_vid = allowed_dir / SYNTHETIC_SAMPLE.name
    shutil.copy2(SYNTHETIC_SAMPLE, staged_vid)

    token_file = tmp_path / "operator_token.txt"
    mcp_cfg = tmp_path / "mcp_config.json"

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    configure_sqlite_wal(engine)
    Base.metadata.create_all(bind=engine)
    upgrade_core_schema(engine)
    upgrade_bridge_schema(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    reviewer_token = None
    with Session() as db:
        svc = CreatorBridgeService(db)
        # Provision stale Stage 3A operator token with subset of scopes, then verify provision_operator syncs!
        op_res = provision_operator(db=db, token_file=token_file, mcp_config_path=mcp_cfg)
        assert op_res["status"] == "PROVISIONED"
        # Downgrade scopes temporarily to simulate existing Stage 3A token, then re-run provision_operator
        from backend.app.db.models import BridgeClientToken

        tok_obj = db.query(BridgeClientToken).first()
        tok_obj.scopes = ["operator:health:read"]
        db.commit()

        sync_res = provision_operator(db=db, token_file=token_file, mcp_config_path=mcp_cfg)
        assert sync_res["token_action"] == "reused_scopes_synced"
        assert sync_res["scopes_count"] == len(ROLE_DEFAULT_SCOPES[BridgeClientRole.OPERATOR.value])

        reviewer = svc.register_client(
            BridgeClientCreateRequest(
                client_name="Stage3B-Reviewer",
                client_role=BridgeClientRole.STRATEGIC_REVIEWER,
                description="Reviewer",
            )
        )
        _, reviewer_token = svc.create_client_token(
            reviewer.id,
            BridgeTokenCreateRequest(token_name="rev-tok"),
        )

    env = os.environ.copy()
    env.update({
        "DATABASE_URL": db_url,
        "LOCAL_STORAGE_DIR": str(storage_dir),
        "CREATOR_OS_ALLOWED_MEDIA_DIRS": str(allowed_dir),
        "CREATOR_OS_MCP_STDIO": "1",
        "CREATOR_BRIDGE_TOKEN_FILE": str(token_file),
        "PYTHONUNBUFFERED": "1",
    })

    async def _run_mcp_checks():
        server_params = StdioServerParameters(
            command=sys.executable,
            args=["-u", str(REPO_ROOT / "scripts" / "run_operator_mcp.py")],
            env=env,
            cwd=str(REPO_ROOT),
        )
        async with stdio_client(server_params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                tools_res = await session.list_tools()
                names = {t.name for t in tools_res.tools}
                expected_new = {
                    "operator_create_project",
                    "operator_import_local_media",
                    "operator_transcribe_media",
                    "operator_generate_highlights",
                    "operator_create_edl",
                    "operator_start_render",
                    "operator_check_render_qa",
                    "operator_prepare_animation",
                    "operator_prepare_export_package",
                    "operator_submit_for_approval",
                }
                assert len(names) >= 44
                assert expected_new.issubset(names)

                # Create project via real MCP stdio
                c_res = await session.call_tool(
                    "operator_create_project",
                    {"name": "MCP Test Project", "project_type": "LONG_TO_SHORTS", "language": "ta-en"},
                )
                assert not c_res.is_error
                proj = json.loads(c_res.content[0].text)
                assert proj["name"] == "MCP Test Project"

                # Reviewer token cannot execute operator write tool
                rev_res = await session.call_tool(
                    "operator_create_project",
                    {"name": "Should Fail", "auth_token": reviewer_token},
                )
                assert rev_res.is_error

                # Operator token cannot submit bridge strategic review (RBAC scope check)
                rb_res = await session.call_tool(
                    "bridge_submit_review",
                    {"task_id": "nonexistent", "verdict": "APPROVE", "review_comments": "Unauthorized review attempt"},
                )
                assert rb_res.is_error

    try:
        asyncio.run(_run_mcp_checks())

        # Prepare a rendered file in DB and exercise operator_check_render_qa + operator_prepare_export_package
        with Session() as db:
            proj = db.query(Project).first()
            storage = LocalStorageDriver(str(storage_dir))
            src_key = f"projects/{proj.id}/source/s.mp4"
            ren_key = f"projects/{proj.id}/renders/v1.mp4"
            storage.save_file(SYNTHETIC_SAMPLE, src_key)
            storage.save_file(SYNTHETIC_SAMPLE, ren_key)
            sm = SourceMedia(
                id="sm-mcp-1",
                project_id=proj.id,
                file_name="s.mp4",
                storage_path=src_key,
                file_size_bytes=SYNTHETIC_SAMPLE.stat().st_size,
                sha256_hash="e" * 64,
                mime_type="video/mp4",
                duration_seconds=3.0,
                status="READY",
            )
            edl = EditDecisionList(
                id="edl-mcp-1",
                project_id=proj.id,
                source_media_id=sm.id,
                title="MCP Render Clip",
                start_time=0.0,
                end_time=3.0,
                duration_seconds=3.0,
                target_aspect_ratio="16:9",
                target_resolution="320x240",
            )
            import hashlib

            h = hashlib.sha256(SYNTHETIC_SAMPLE.read_bytes()).hexdigest()
            rv = RenderVersion(
                id="rv-mcp-1",
                edl_id=edl.id,
                version_number=1,
                storage_path=ren_key,
                file_size_bytes=SYNTHETIC_SAMPLE.stat().st_size,
                sha256_hash=h,
                duration_seconds=3.0,
                width=320,
                height=240,
                aspect_ratio="4:3",
                frame_rate=30.0,
                video_codec="h264",
                audio_codec="aac",
            )
            db.add_all([sm, edl, rv])
            db.commit()

        async def _run_export_checks():
            server_params = StdioServerParameters(
                command=sys.executable,
                args=["-u", str(REPO_ROOT / "scripts" / "run_operator_mcp.py")],
                env=env,
                cwd=str(REPO_ROOT),
            )
            async with stdio_client(server_params) as (r, w):
                async with ClientSession(r, w) as session:
                    await session.initialize()
                    qa_res = await session.call_tool("operator_check_render_qa", {"version_id": "rv-mcp-1"})
                    assert not qa_res.is_error
                    qa_json = json.loads(qa_res.content[0].text)
                    assert qa_json["sha256_verified"] is True

                    pkg_res = await session.call_tool(
                        "operator_prepare_export_package",
                        {"render_version_id": "rv-mcp-1", "title": "MCP Package"},
                    )
                    assert not pkg_res.is_error
                    pkg = json.loads(pkg_res.content[0].text)
                    assert pkg["approval_status"] == "AWAITING_REVIEW"
                    assert pkg["publishing_mode"] == "MANUAL_EXPORT"
                    zip_path = storage_dir / pkg["package_zip_path"]
                    assert zip_path.is_file()
                    with zipfile.ZipFile(zip_path, "r") as zf:
                        assert "final.mp4" in zf.namelist()
                        assert "PUBLISHING_CHECKLIST.md" in zf.namelist()

        asyncio.run(_run_export_checks())

        # Verify BridgeAuditLog records & Section 20 OWNER guard
        with Session() as db:
            logs = db.query(BridgeAuditLog).filter(BridgeAuditLog.action.like("OPERATOR_%")).all()
            assert len(logs) >= 3
            appr = db.query(ApprovalRequest).filter(ApprovalRequest.render_version_id == "rv-mcp-1").first()
            assert appr.status == "AWAITING_REVIEW"
            with pytest.raises(ApprovalSecurityError):
                ApprovalService(storage_driver=LocalStorageDriver(str(storage_dir))).approve(
                    db=db,
                    approval_id=appr.id,
                    actor_id="operator-1",
                    actor_role="OPERATOR",
                )
    finally:
        engine.dispose()
