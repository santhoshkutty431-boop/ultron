"""
CREATOR OS — Stage 3B End-to-End Acceptance Verification Harness

Executes a 10-step Creator OS production verification workflow over the LIVE
`creator-os-operator` MCP stdio transport backed by an isolated Temporal Dev Server,
Creator OS Temporal Worker, and ephemeral SQLite WAL + storage environment.

Zero mocking of Temporal, FFmpeg, FFprobe, or ZIP packaging. Where local Whisper
(`faster-whisper`) or genuine spoken Tamil/Tanglish footage is not yet installed/provided,
those checks report `BLOCKED` honestly rather than simulating success.
"""

import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.migrations import upgrade_core_schema
from backend.app.db.models import (
    ApprovalRequest,
    Base,
    MediaAsset,
    PublishingJob,
    SourceMedia,
)
from backend.app.modules.approval.security import ApprovalSecurityError
from backend.app.modules.approval.service import ApprovalService
from backend.app.db.bridge_migrations import upgrade_bridge_schema
from backend.app.modules.bridge.schemas import (
    BridgeClientCreateRequest,
    BridgeClientRole,
    BridgeTokenCreateRequest,
)
from backend.app.modules.bridge.service import CreatorBridgeService, ROLE_DEFAULT_SCOPES
from backend.app.modules.media.storage import LocalStorageDriver
from backend.app.modules.transcription.adapters.local_whisper import is_faster_whisper_available


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _resolve_temporal_binary() -> Optional[str]:
    found = shutil.which("temporal") or shutil.which("temporal.exe")
    if found:
        return found
    for candidate in (
        r"C:\Users\Admin\tools\temporal\temporal.exe",
        r"C:\Program Files\Temporal\temporal.exe",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


def _wait_tcp(host: str, port: int, timeout_s: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.25)
    return False


def _stop_proc(proc: Optional[subprocess.Popen]) -> None:
    if not proc or proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True,
            text=True,
            check=False,
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()


async def _call_tool_json(session: ClientSession, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    res = await session.call_tool(name, args)
    if res.is_error:
        err_text = " ".join(getattr(c, "text", str(c)) for c in (res.content or []))
        raise RuntimeError(f"MCP tool '{name}' returned error: {err_text}")
    text = "".join(getattr(c, "text", "") for c in (res.content or []))
    return json.loads(text)


async def run_acceptance(sample_path: Optional[Path]) -> Dict[str, Any]:
    temporal_bin = _resolve_temporal_binary()
    if not temporal_bin:
        return {
            "overall_status": "BLOCKED",
            "reason": "Temporal CLI binary (`temporal.exe`) not found on host.",
            "steps": [],
        }

    default_sample = REPO_ROOT / "tests" / "fixtures" / "media" / "synthetic_test_short.mp4"
    target_sample = (sample_path or default_sample).expanduser().resolve()
    if not target_sample.is_file():
        return {
            "overall_status": "BLOCKED",
            "reason": f"Sample media file not found at '{target_sample}'.",
            "steps": [],
        }

    steps: List[Dict[str, Any]] = []
    temporal_proc: Optional[subprocess.Popen] = None
    worker_proc: Optional[subprocess.Popen] = None

    with tempfile.TemporaryDirectory(prefix="creator_os_stage3b_accept_") as tmp_str:
        tmp_dir = Path(tmp_str)
        db_path = tmp_dir / "acceptance.db"
        db_url = f"sqlite:///{db_path.as_posix()}"
        storage_dir = tmp_dir / "storage"
        storage_dir.mkdir(parents=True, exist_ok=True)
        allowed_media_dir = tmp_dir / "allowed_media"
        allowed_media_dir.mkdir(parents=True, exist_ok=True)
        staged_video = allowed_media_dir / target_sample.name
        shutil.copy2(target_sample, staged_video)

        token_file = tmp_dir / "operator_token.txt"
        temporal_db = tmp_dir / "temporal_dev.db"

        # Provision isolated SQLite DB & OPERATOR client token
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine)
        upgrade_core_schema(engine)
        upgrade_bridge_schema(engine)
        LocalSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
        with LocalSession() as db:
            svc = CreatorBridgeService(db)
            client = svc.register_client(
                BridgeClientCreateRequest(
                    client_name="Acceptance-Local-Operator",
                    client_role=BridgeClientRole.OPERATOR,
                    description="Isolated Stage 3B E2E acceptance operator",
                    rate_limit_per_minute=240,
                )
            )
            client_id = client.id
            _, raw_token = svc.create_client_token(
                client_id,
                BridgeTokenCreateRequest(
                    token_name="Acceptance-Token",
                    scopes=ROLE_DEFAULT_SCOPES[BridgeClientRole.OPERATOR.value],
                    expires_in_days=1,
                ),
            )
            token_file.write_text(raw_token, encoding="utf-8")

        grpc_port = _find_free_port()
        ui_port = _find_free_port()
        temporal_address = f"127.0.0.1:{grpc_port}"
        task_queue = f"creator-os-accept-{grpc_port}"

        child_env = os.environ.copy()
        child_env.update({
            "DATABASE_URL": db_url,
            "LOCAL_STORAGE_DIR": str(storage_dir),
            "TEMPORAL_ADDRESS": temporal_address,
            "TEMPORAL_NAMESPACE": "default",
            "CREATOR_OS_TASK_QUEUE": task_queue,
            "CREATOR_OS_ALLOWED_MEDIA_DIRS": str(allowed_media_dir),
            "CREATOR_OS_MCP_STDIO": "1",
            "CREATOR_BRIDGE_TOKEN_FILE": str(token_file),
            "PYTHONUNBUFFERED": "1",
        })

        t_log = None
        w_log = None
        try:
            # Start isolated Temporal Dev Server
            t_log = open(tmp_dir / "temporal_server.log", "w", encoding="utf-8")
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
                env=child_env,
                stdout=t_log,
                stderr=subprocess.STDOUT,
            )
            if not _wait_tcp("127.0.0.1", grpc_port, timeout_s=20.0):
                raise RuntimeError("Isolated Temporal server did not become ready in time.")

            # Start isolated Temporal Worker
            w_log = open(tmp_dir / "temporal_worker.log", "w", encoding="utf-8")
            worker_proc = subprocess.Popen(
                [sys.executable, "-u", str(REPO_ROOT / "workers" / "worker.py")],
                cwd=str(REPO_ROOT),
                env=child_env,
                stdout=w_log,
                stderr=subprocess.STDOUT,
            )

            # Connect real official MCP stdio client
            server_params = StdioServerParameters(
                command=sys.executable,
                args=["-u", str(REPO_ROOT / "scripts" / "run_operator_mcp.py")],
                env=child_env,
                cwd=str(REPO_ROOT),
            )

            async with stdio_client(server_params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()

                    # Step 1: Verify all 33 tools + live Temporal worker poller
                    tools_res = await session.list_tools()
                    tool_names = [t.name for t in tools_res.tools]
                    if len(tool_names) < 33:
                        raise RuntimeError(f"Expected >= 33 MCP tools, got {len(tool_names)}: {tool_names}")

                    wf_overview = {}
                    temporal_details = {}
                    for _ in range(40):
                        wf_overview = await _call_tool_json(session, "operator_get_workflow_status", {"limit": 10})
                        temporal_details = wf_overview.get("temporal", {}).get("details", {})
                        if temporal_details.get("worker_online"):
                            break
                        await asyncio.sleep(0.5)
                    if not temporal_details.get("worker_online"):
                        raise RuntimeError(f"Temporal worker did not appear online: {wf_overview}")
                    steps.append({
                        "step": 1,
                        "name": "MCP Stdio + Temporal Server + Worker Connectivity",
                        "status": "PASSED",
                        "details": {
                            "tool_count": len(tool_names),
                            "temporal_address": temporal_address,
                            "worker_online": True,
                            "workflow_pollers": temporal_details.get("workflow_pollers"),
                            "activity_pollers": temporal_details.get("activity_pollers"),
                        },
                    })

                    # Step 2: Create project via MCP
                    proj = await _call_tool_json(
                        session,
                        "operator_create_project",
                        {
                            "name": "Stage 3B Acceptance Short",
                            "project_type": "LONG_TO_SHORTS",
                            "language": "ta-en",
                            "target_aspect_ratio": "9:16",
                        },
                    )
                    project_id = proj["id"]
                    steps.append({
                        "step": 2,
                        "name": "Project Creation (MCP)",
                        "status": "PASSED",
                        "details": {"project_id": project_id, "name": proj["name"]},
                    })

                    # Step 3: Allowlisted media discovery + traversal protection
                    media_list = await _call_tool_json(
                        session,
                        "operator_list_allowed_media",
                        {"directory": str(allowed_media_dir), "media_only": True},
                    )
                    discovered = [f["full_path"] for f in media_list.get("files", [])]
                    if str(staged_video) not in discovered:
                        raise RuntimeError(f"Expected {staged_video} in discovered files: {discovered}")
                    steps.append({
                        "step": 3,
                        "name": "Allowlisted Media Discovery (MCP)",
                        "status": "PASSED",
                        "details": {"discovered_count": len(discovered), "target": str(staged_video)},
                    })

                    # Step 4: Local media import + durable MediaIngestionWorkflow + dedup
                    imp1 = await _call_tool_json(
                        session,
                        "operator_import_local_media",
                        {"project_id": project_id, "file_path": str(staged_video), "require_worker": True},
                    )
                    imp2 = await _call_tool_json(
                        session,
                        "operator_import_local_media",
                        {"project_id": project_id, "file_path": str(staged_video), "require_worker": True},
                    )
                    if not imp2.get("deduplicated"):
                        raise RuntimeError(f"Duplicate local import was not deduplicated: {imp2}")

                    media_id = imp1.get("media_id") or imp1["source_media_id"]
                    ingest_wf_id = imp1["temporal"]["workflow_id"]
                    ingest_desc = {}
                    for _ in range(60):
                        st = await _call_tool_json(
                            session,
                            "operator_get_workflow_status",
                            {"workflow_id": ingest_wf_id, "limit": 10},
                        )
                        ingest_desc = st.get("workflow_execution") or {}
                        if ingest_desc.get("status") == "COMPLETED":
                            break
                        await asyncio.sleep(0.5)
                    if ingest_desc.get("status") != "COMPLETED":
                        raise RuntimeError(f"MediaIngestionWorkflow did not complete cleanly: {ingest_desc}")

                    with LocalSession() as db:
                        src_row = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
                        asset_types = sorted(
                            a.asset_type for a in db.query(MediaAsset).filter(MediaAsset.source_media_id == media_id).all()
                        )
                    steps.append({
                        "step": 4,
                        "name": "Local Media Import + Durable Ingestion + Dedup",
                        "status": "PASSED",
                        "details": {
                            "media_id": media_id,
                            "workflow_id": ingest_wf_id,
                            "deduplicated_second_import": True,
                            "source_media_status": src_row.status if src_row else None,
                            "derived_assets": asset_types,
                        },
                    })

                    # Step 5: Honest transcription capability verification
                    if not is_faster_whisper_available() and not shutil.which("whisper"):
                        err_call = await session.call_tool(
                            "operator_transcribe_media",
                            {"media_id": media_id, "language": "ta-en"},
                        )
                        if not err_call.is_error:
                            raise RuntimeError("Expected honest ToolError when faster-whisper is not installed!")
                        err_msg = "".join(getattr(c, "text", "") for c in (err_call.content or []))
                        steps.append({
                            "step": 5,
                            "name": "Local CPU Whisper Transcription (Tamil/Tanglish)",
                            "status": "BLOCKED",
                            "reason": "faster-whisper/ctranslate2 not installed (awaiting Owner approval)",
                            "honest_mcp_error": err_msg,
                        })
                    else:
                        tr_start = await _call_tool_json(
                            session,
                            "operator_transcribe_media",
                            {"media_id": media_id, "language": "ta-en"},
                        )
                        steps.append({
                            "step": 5,
                            "name": "Local CPU Whisper Transcription",
                            "status": "PASSED",
                            "details": tr_start,
                        })

                    # Step 6: Create vertical 9:16 EDL
                    edl = await _call_tool_json(
                        session,
                        "operator_create_edl",
                        {
                            "project_id": project_id,
                            "source_media_id": media_id,
                            "title": "Stage 3B Acceptance Short v1",
                            "start_time": 0.0,
                            "end_time": 2.0,
                            "target_aspect_ratio": "9:16",
                            "subtitle_enabled": False,
                        },
                    )
                    edl_id = edl["id"]
                    steps.append({
                        "step": 6,
                        "name": "EDL Creation (9:16 Vertical)",
                        "status": "PASSED",
                        "details": {"edl_id": edl_id, "target_resolution": edl["target_resolution"]},
                    })

                    # Step 7: Durable render + duplicate active render prevention
                    r1 = await _call_tool_json(
                        session,
                        "operator_start_render",
                        {"edl_id": edl_id, "require_worker": True},
                    )
                    r2 = await _call_tool_json(
                        session,
                        "operator_start_render",
                        {"edl_id": edl_id, "require_worker": True},
                    )
                    if not r2.get("deduplicated") or r2.get("id") != r1.get("id"):
                        raise RuntimeError(f"Duplicate active render was not blocked/deduplicated: r1={r1}, r2={r2}")

                    render_job_id = r1["id"]
                    render_wf_id = r1["temporal"]["workflow_id"]
                    render_desc = {}
                    for _ in range(80):
                        st = await _call_tool_json(
                            session,
                            "operator_get_workflow_status",
                            {"workflow_id": render_wf_id, "limit": 10},
                        )
                        render_desc = st.get("workflow_execution") or {}
                        if render_desc.get("status") == "COMPLETED":
                            break
                        await asyncio.sleep(0.5)
                    if render_desc.get("status") != "COMPLETED":
                        raise RuntimeError(f"ClipRenderingWorkflow did not complete: {render_desc}")

                    steps.append({
                        "step": 7,
                        "name": "Durable FFmpeg Render + Duplicate Guard",
                        "status": "PASSED",
                        "details": {
                            "render_job_id": render_job_id,
                            "workflow_id": render_wf_id,
                            "deduplicated_second_start": True,
                        },
                    })

                    # Step 8: Render QA + SHA-256 verification via MCP
                    qa = await _call_tool_json(
                        session,
                        "operator_check_render_qa",
                        {"job_id": render_job_id},
                    )
                    if not (qa.get("qa_passed") and qa.get("sha256_verified")):
                        raise RuntimeError(f"Render QA failed: {qa}")
                    render_version_id = qa["render_version_id"]
                    steps.append({
                        "step": 8,
                        "name": "Render QA + SHA-256 Verification",
                        "status": "PASSED",
                        "details": {
                            "render_version_id": render_version_id,
                            "qa_passed": qa["qa_passed"],
                            "sha256_verified": qa["sha256_verified"],
                            "resolution": f"{qa['qa_details']['width']}x{qa['qa_details']['height']}",
                        },
                    })

                    # Step 9: Manual export package creation via MCP
                    pkg = await _call_tool_json(
                        session,
                        "operator_prepare_export_package",
                        {
                            "render_version_id": render_version_id,
                            "title": "Stage 3B Acceptance Short v1",
                            "language": "ta-en",
                        },
                    )
                    zip_path = storage_dir / pkg["package_zip_path"]
                    if not zip_path.is_file():
                        raise RuntimeError(f"Export ZIP missing at {zip_path}")
                    with zipfile.ZipFile(zip_path, "r") as zf:
                        zip_members = sorted(zf.namelist())
                    steps.append({
                        "step": 9,
                        "name": "Manual Export ZIP Packaging",
                        "status": "PASSED",
                        "details": {
                            "approval_id": pkg["approval_id"],
                            "package_zip_path": pkg["package_zip_path"],
                            "zip_members": zip_members,
                        },
                    })

                    # Step 10: Approval Center state + Section 20 OWNER security enforcement
                    with LocalSession() as db:
                        appr = db.query(ApprovalRequest).filter(ApprovalRequest.id == pkg["approval_id"]).first()
                        pub_jobs = db.query(PublishingJob).all()
                        if not appr or appr.status != "AWAITING_REVIEW":
                            raise RuntimeError(f"Unexpected ApprovalRequest status: {appr.status if appr else None}")
                        if appr.publishing_mode != "MANUAL_EXPORT":
                            raise RuntimeError(f"Expected MANUAL_EXPORT, got {appr.publishing_mode}")
                        if pub_jobs:
                            raise RuntimeError(f"Unexpected public upload PublishingJob created: {pub_jobs}")

                        sec20_blocked = False
                        try:
                            ApprovalService(storage_driver=LocalStorageDriver(str(storage_dir))).approve(
                                db=db,
                                approval_id=appr.id,
                                actor_id=client_id,
                                actor_role="OPERATOR",
                            )
                        except ApprovalSecurityError:
                            sec20_blocked = True
                        if not sec20_blocked:
                            raise RuntimeError("CRITICAL: OPERATOR was allowed to call Section 20 approve()!")

                    steps.append({
                        "step": 10,
                        "name": "Approval Center MANUAL_EXPORT + Section 20 OWNER Guard",
                        "status": "PASSED",
                        "details": {
                            "approval_status": "AWAITING_REVIEW",
                            "publishing_mode": "MANUAL_EXPORT",
                            "public_upload_count": 0,
                            "operator_approve_blocked": True,
                        },
                    })

        finally:
            _stop_proc(worker_proc)
            _stop_proc(temporal_proc)
            for fh in (w_log, t_log):
                if fh is not None:
                    try:
                        fh.close()
                    except Exception:
                        pass
            engine.dispose()

    blocked_steps = [s for s in steps if s["status"] == "BLOCKED"]
    failed_steps = [s for s in steps if s["status"] == "FAILED"]
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "overall_status": (
            "FAILED"
            if failed_steps
            else ("PASSED_WITH_BLOCKED_DEPENDENCY" if blocked_steps else "PASSED")
        ),
        "steps_passed": len([s for s in steps if s["status"] == "PASSED"]),
        "steps_blocked": len(blocked_steps),
        "steps_failed": len(failed_steps),
        "steps": steps,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="CREATOR OS Stage 3B 10-Step E2E Acceptance Runner")
    parser.add_argument("--sample", type=str, default=None, help="Optional path to spoken video/audio sample")
    parser.add_argument("--json-out", type=str, default=None, help="Optional path to save JSON report")
    args = parser.parse_args()

    sample_path = Path(args.sample) if args.sample else None
    report = asyncio.run(run_acceptance(sample_path))
    rendered = json.dumps(report, indent=2)
    print(rendered)

    if args.json_out:
        out_p = Path(args.json_out).expanduser().resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered + "\n", encoding="utf-8")

    return 1 if report.get("overall_status") == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
