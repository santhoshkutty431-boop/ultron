"""
CREATOR OS — Repeatable Local Development Launcher & Lifecycle Manager

Safely starts, monitors, health-checks, and stops local Creator OS development
services on Windows without altering PostgreSQL 15, backups, or .env secrets:
  - Backend FastAPI + Streamable HTTP MCP (uvicorn backend.app.main:app)
  - Optional Next.js Frontend (--with-frontend)
  - Optional Temporal Dev Server + Creator OS Worker (--with-temporal)
"""

import argparse
import ctypes
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.health_probes import probe_tcp_service  # noqa: E402


RUNTIME_DIR = REPO_ROOT / ".runtime"
PID_FILE = RUNTIME_DIR / "dev_pids.json"
LOGS_DIR = REPO_ROOT / "logs"


def _is_pid_running(pid: Optional[int]) -> bool:
    """Checks accurately on Windows/POSIX whether a specific PID is still active."""
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return False
            return exit_code.value == STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def _stop_pid_tree(pid: int) -> None:
    """Terminates a managed process and its child tree cleanly without touching unrelated apps."""
    if not _is_pid_running(pid):
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return
    try:
        os.kill(pid, 15)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline and _is_pid_running(pid):
            time.sleep(0.2)
        if _is_pid_running(pid):
            os.kill(pid, 9)
    except OSError:
        pass


def _load_pid_state() -> Dict[str, Any]:
    if not PID_FILE.exists():
        return {"services": {}}
    try:
        return json.loads(PID_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"services": {}}


def _save_pid_state(state: Dict[str, Any]) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def _http_get_json(url: str, timeout: float = 2.0) -> Dict[str, Any]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return {
                "ok": resp.status == 200,
                "status_code": resp.status,
                "data": json.loads(body) if body else {},
            }
    except urllib.error.HTTPError as e:
        return {"ok": False, "status_code": e.code, "error": str(e)}
    except Exception as e:
        return {"ok": False, "status_code": None, "error": str(e)}


def _wait_for_port(host: str, port: int, pid: Optional[int], timeout_seconds: float) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if pid is not None and not _is_pid_running(pid):
            return False
        probe = probe_tcp_service(host, port, timeout=0.4)
        if probe["reachable"]:
            return True
        time.sleep(0.4)
    return False


def _wait_for_http_health(port: int, pid: Optional[int], timeout_seconds: float) -> Dict[str, Any]:
    url = f"http://127.0.0.1:{port}/api/v1/health"
    deadline = time.monotonic() + timeout_seconds
    last_result: Dict[str, Any] = {"ok": False, "error": "timeout"}
    while time.monotonic() < deadline:
        if pid is not None and not _is_pid_running(pid):
            return {"ok": False, "error": "Process exited prematurely during startup."}
        res = _http_get_json(url, timeout=1.5)
        if res.get("ok"):
            return res
        last_result = res
        time.sleep(0.5)
    return last_result


def _spawn_detached(
    cmd: List[str],
    log_path: Path,
    extra_env: Optional[Dict[str, str]] = None,
) -> subprocess.Popen:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)

    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW

    with open(log_path, "a", encoding="utf-8") as log_handle:
        proc = subprocess.Popen(
            cmd,
            cwd=str(REPO_ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log_handle,
            stderr=log_handle,
            creationflags=creationflags,
            close_fds=True,
        )
    return proc


def inspect_status(
    backend_port: int = 8000,
    frontend_port: int = 3000,
    temporal_port: int = 7233,
) -> Dict[str, Any]:
    """Builds an honest snapshot of managed PIDs and real listening sockets."""
    state = _load_pid_state()
    tracked = state.get("services", {})

    backend_probe = probe_tcp_service("127.0.0.1", backend_port)
    frontend_probe = probe_tcp_service("127.0.0.1", frontend_port)
    temporal_probe = probe_tcp_service("127.0.0.1", temporal_port)

    backend_http = _http_get_json(f"http://127.0.0.1:{backend_port}/api/v1/health", timeout=1.5) if backend_probe["reachable"] else {
        "ok": False,
        "status_code": None,
        "error": f"Port {backend_port} not listening",
    }

    backend_pid = tracked.get("backend", {}).get("pid")
    frontend_pid = tracked.get("frontend", {}).get("pid")
    temporal_pid = tracked.get("temporal_server", {}).get("pid")
    worker_pid = tracked.get("temporal_worker", {}).get("pid")

    components = {
        "backend": {
            "status": "UP" if backend_http.get("ok") else ("DEGRADED" if backend_probe["reachable"] else "STOPPED"),
            "port": backend_port,
            "port_listening": backend_probe["reachable"],
            "tracked_pid": backend_pid,
            "pid_running": _is_pid_running(backend_pid),
            "http_health": backend_http,
            "log_file": str(LOGS_DIR / "backend.log"),
        },
        "frontend": {
            "status": "UP" if frontend_probe["reachable"] else "STOPPED",
            "port": frontend_port,
            "port_listening": frontend_probe["reachable"],
            "tracked_pid": frontend_pid,
            "pid_running": _is_pid_running(frontend_pid),
            "log_file": str(LOGS_DIR / "frontend.log"),
        },
        "temporal_server": {
            "status": "UP" if temporal_probe["reachable"] else "STOPPED",
            "port": temporal_port,
            "port_listening": temporal_probe["reachable"],
            "tracked_pid": temporal_pid,
            "pid_running": _is_pid_running(temporal_pid),
            "log_file": str(LOGS_DIR / "temporal_server.log"),
        },
        "temporal_worker": {
            "status": "UP" if _is_pid_running(worker_pid) else "STOPPED",
            "tracked_pid": worker_pid,
            "pid_running": _is_pid_running(worker_pid),
            "log_file": str(LOGS_DIR / "temporal_worker.log"),
        },
    }

    overall = "RUNNING" if components["backend"]["status"] == "UP" else "STOPPED"
    return {
        "overall_status": overall,
        "repo_root": str(REPO_ROOT),
        "components": components,
    }


def cmd_start(args: argparse.Namespace) -> int:
    state = _load_pid_state()
    tracked = state.setdefault("services", {})
    started_now: List[str] = []

    try:
        # 1. Start Backend FastAPI
        backend_probe = probe_tcp_service("127.0.0.1", args.port)
        existing_backend_pid = tracked.get("backend", {}).get("pid")
        if backend_probe["reachable"]:
            if existing_backend_pid and _is_pid_running(existing_backend_pid):
                pass  # Already running cleanly under launcher management
            else:
                print(json.dumps({"error": f"Port {args.port} is already occupied by an external process."}, indent=2))
                return 1
        else:
            backend_log = LOGS_DIR / "backend.log"
            proc = _spawn_detached(
                [
                    sys.executable,
                    "-u",
                    "-m",
                    "uvicorn",
                    "backend.app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(args.port),
                ],
                log_path=backend_log,
            )
            tracked["backend"] = {"pid": proc.pid, "port": args.port}
            started_now.append("backend")
            _save_pid_state(state)

            health_res = _wait_for_http_health(args.port, proc.pid, timeout_seconds=25.0)
            if not health_res.get("ok"):
                raise RuntimeError(f"Backend failed health verification on port {args.port}: {health_res}")

        # 2. Optional Frontend Next.js
        if args.with_frontend:
            fe_probe = probe_tcp_service("127.0.0.1", args.frontend_port)
            existing_fe_pid = tracked.get("frontend", {}).get("pid")
            if fe_probe["reachable"]:
                if not (existing_fe_pid and _is_pid_running(existing_fe_pid)):
                    raise RuntimeError(f"Frontend port {args.frontend_port} is already occupied by an external process.")
            else:
                pnpm_bin = shutil.which("pnpm")
                if not pnpm_bin:
                    raise RuntimeError("pnpm binary not found in PATH.")
                fe_proc = _spawn_detached(
                    [pnpm_bin, "--filter", "web", "dev", "-p", str(args.frontend_port)],
                    log_path=LOGS_DIR / "frontend.log",
                    extra_env={"PORT": str(args.frontend_port)},
                )
                tracked["frontend"] = {"pid": fe_proc.pid, "port": args.frontend_port}
                started_now.append("frontend")
                _save_pid_state(state)

                if not _wait_for_port("127.0.0.1", args.frontend_port, fe_proc.pid, timeout_seconds=30.0):
                    raise RuntimeError(f"Frontend Next.js failed to bind port {args.frontend_port}.")

        # 3. Optional Temporal Dev Server + Creator OS Worker
        if args.with_temporal:
            temp_probe = probe_tcp_service("127.0.0.1", args.temporal_port)
            existing_temp_pid = tracked.get("temporal_server", {}).get("pid")
            if not temp_probe["reachable"]:
                temporal_bin = shutil.which("temporal")
                if not temporal_bin:
                    raise RuntimeError("temporal CLI not found in PATH.")
                RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
                temp_proc = _spawn_detached(
                    [
                        temporal_bin,
                        "server",
                        "start-dev",
                        "--ip",
                        "127.0.0.1",
                        "--port",
                        str(args.temporal_port),
                        "--ui-port",
                        "8233",
                        "--db-filename",
                        str(RUNTIME_DIR / "temporal_dev.db"),
                    ],
                    log_path=LOGS_DIR / "temporal_server.log",
                )
                tracked["temporal_server"] = {"pid": temp_proc.pid, "port": args.temporal_port}
                started_now.append("temporal_server")
                _save_pid_state(state)

                if not _wait_for_port("127.0.0.1", args.temporal_port, temp_proc.pid, timeout_seconds=25.0):
                    raise RuntimeError(f"Temporal server failed to listen on port {args.temporal_port}.")
            elif not (existing_temp_pid and _is_pid_running(existing_temp_pid)):
                pass  # External Temporal already listening on target port

            worker_pid = tracked.get("temporal_worker", {}).get("pid")
            if not _is_pid_running(worker_pid):
                worker_proc = _spawn_detached(
                    [sys.executable, "-u", str(REPO_ROOT / "workers" / "worker.py")],
                    log_path=LOGS_DIR / "temporal_worker.log",
                )
                tracked["temporal_worker"] = {"pid": worker_proc.pid}
                started_now.append("temporal_worker")
                _save_pid_state(state)
                time.sleep(1.0)
                if not _is_pid_running(worker_proc.pid):
                    raise RuntimeError("Creator OS Temporal worker exited immediately. Check logs/temporal_worker.log.")

        snapshot = inspect_status(
            backend_port=args.port,
            frontend_port=args.frontend_port,
            temporal_port=args.temporal_port,
        )
        snapshot["started_now"] = started_now
        print(json.dumps(snapshot, indent=2))
        return 0
    except Exception as exc:
        # Roll back only processes started during this failed start invocation
        for svc_key in reversed(started_now):
            pid = tracked.get(svc_key, {}).get("pid")
            if pid:
                _stop_pid_tree(int(pid))
            tracked.pop(svc_key, None)
        _save_pid_state(state)
        print(json.dumps({"error": str(exc)}, indent=2))
        return 1


def cmd_stop(args: argparse.Namespace) -> int:
    state = _load_pid_state()
    tracked = state.get("services", {})
    stopped: List[str] = []

    for key in ["temporal_worker", "temporal_server", "frontend", "backend"]:
        info = tracked.get(key)
        if not info:
            continue
        pid = info.get("pid")
        if pid and _is_pid_running(int(pid)):
            _stop_pid_tree(int(pid))
            stopped.append(f"{key}:{pid}")

    if PID_FILE.exists():
        PID_FILE.unlink()

    status = inspect_status(
        backend_port=args.port,
        frontend_port=args.frontend_port,
        temporal_port=args.temporal_port,
    )
    status["stopped"] = stopped
    print(json.dumps(status, indent=2))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    status = inspect_status(
        backend_port=args.port,
        frontend_port=args.frontend_port,
        temporal_port=args.temporal_port,
    )
    print(json.dumps(status, indent=2))
    return 0


def cmd_health(args: argparse.Namespace) -> int:
    status = inspect_status(
        backend_port=args.port,
        frontend_port=args.frontend_port,
        temporal_port=args.temporal_port,
    )
    healthy = status["components"]["backend"]["status"] == "UP"
    if args.with_frontend and status["components"]["frontend"]["status"] != "UP":
        healthy = False
    if args.with_temporal:
        if status["components"]["temporal_server"]["status"] != "UP":
            healthy = False
        if status["components"]["temporal_worker"]["status"] != "UP":
            healthy = False

    status["health_check_passed"] = healthy
    print(json.dumps(status, indent=2))
    return 0 if healthy else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CREATOR OS Local Development Service Launcher")
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd_name in ["start", "stop", "status", "health"]:
        p = sub.add_parser(cmd_name)
        p.add_argument("--port", type=int, default=8000, help="FastAPI backend port (default: 8000)")
        p.add_argument("--frontend-port", type=int, default=3000, help="Next.js frontend port (default: 3000)")
        p.add_argument("--temporal-port", type=int, default=7233, help="Temporal gRPC port (default: 7233)")
        if cmd_name in ("start", "health"):
            p.add_argument("--with-frontend", action="store_true", help="Include Next.js frontend")
            p.add_argument("--with-temporal", action="store_true", help="Include Temporal dev server and worker")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    handlers = {
        "start": cmd_start,
        "stop": cmd_stop,
        "status": cmd_status,
        "health": cmd_health,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
