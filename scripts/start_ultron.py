"""
ULTRON local development launcher and runtime supervisor
Windows-compatible local startup for the ULTRON workspace

Double-click or run:
  python scripts/start_ultron.py

Options:
  --check-only     Run pre-flight checks and exit
  --stop           Safely stop all running ULTRON services
  --host           Backend host (default: 127.0.0.1)
  --port           Backend port (default: 8001)
  --frontend-port  Frontend port (default: 3000)
  --no-frontend    Do not launch the web interface
  --no-browser     Do not automatically open default browser
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import secrets
import socket
import signal
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional
import urllib.request
import webbrowser

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

STORAGE_DIR = REPO_ROOT / "storage"
PID_FILE = STORAGE_DIR / "ultron_pids.json"
CLUSTER_DIR = Path(os.environ.get("ULTRON_CLUSTER_DIR", "C:/Users/Admin/Music/instabox.sh"))


def bootstrap_local_env() -> None:
    """Create fresh local secrets on first run without overwriting existing configuration."""
    env_path = REPO_ROOT / ".env"
    example_path = REPO_ROOT / ".env.example"
    if env_path.exists() or not example_path.exists():
        return
    contents = example_path.read_text(encoding="utf-8")
    contents = contents.replace("SECRET_ENCRYPTION_KEY=replace_me_with_a_secure_random_32_byte_hex_or_base64_key", f"SECRET_ENCRYPTION_KEY={secrets.token_urlsafe(48)}")
    contents = contents.replace("SESSION_SECRET=replace_me_with_a_secure_random_session_secret", f"SESSION_SECRET={secrets.token_urlsafe(48)}")
    env_path.write_text(contents, encoding="utf-8")
    try:
        env_path.chmod(0o600)
    except OSError:
        pass


bootstrap_local_env()

from backend.app.core.config import settings
from backend.app.core.logging import get_logger
from backend.app.db.models import Base
from backend.app.db.migrations import run_sqlite_migrations
from backend.app.db.session import engine, SessionLocal
from backend.app.modules.production_hardening.health_verifier import global_health_verifier
from backend.app.modules.ultron_core.build_tracker import global_build_tracker

logger = get_logger("ultron.supervisor")


def print_banner():
    print("""
================================================================================
  U L T R O N
  Personal AI workspace launcher
  Local API, web interface, and optional model providers
================================================================================
""")


def verify_environment() -> Dict[str, Any]:
    """Validates Python runtime, dependencies, database schema, and health verifier."""
    print("[*] STEP 1: Pre-Flight Environment & Runtime Verification...")
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"    -> Python Runtime: {py_ver} ({sys.executable})")
    if sys.version_info < (3, 10):
        print(f"[!] ERROR: Python 3.10+ required. Current: {py_ver}")
        sys.exit(1)

    print(f"    -> Workspace Root: {REPO_ROOT}")
    print(f"    -> Database URL:   {settings.DATABASE_URL}")

    # Ensure storage dir
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    # Initialize database tables and migrations
    Base.metadata.create_all(bind=engine)
    run_sqlite_migrations(engine)
    print("    -> Database schema verified.")

    # Run Stage 14 Pre-Flight Health Verifier
    db = SessionLocal()
    try:
        report = global_health_verifier.verify_system_health(db=db)
        print(f"    -> System Health Verdict: {report['verdict']} ({report['passed_checks']}/{report['total_checks']} checks passed)")
        for check in report["checks"]:
            label = "OK" if check["status"] == "PASSED" else "WARN"
            print(f"       [{label}] {check.get('component', 'Subsystem')}: {check.get('details', '')}")
    finally:
        db.close()

    # Verify Roadmap
    roadmap = global_build_tracker.get_roadmap_summary()
    print(f"    -> Roadmap inventory: {roadmap['completed_stages']}/{roadmap['total_stages']} stages marked complete ({roadmap['percent_complete']}%)")
    print("    -> This inventory is not a live test of every integration or capability.")

    return {
        "python_version": py_ver,
        "verdict": report["verdict"],
        "roadmap": roadmap,
    }


def ensure_cluster_gateway() -> Optional[subprocess.Popen]:
    """Verifies or launches the InstaBox 4-in-1 / 5-node Cluster Gateway on port 8000."""
    print("\n[*] STEP 2: Checking Distributed Intelligence Cluster (Port 8000)...")
    url = "http://127.0.0.1:8000/api/status"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "UltronSupervisor/1.0"})
        with urllib.request.urlopen(req, timeout=4.0) as res:
            if res.status == 200:
                data = json.loads(res.read().decode())
                print(f"    -> Cluster Gateway ONLINE: {data.get('cluster_name', 'InstaBox SuperCluster')}")
                nodes = data.get("nodes", [])
                total_nodes = data.get("total_nodes", len(nodes))
                running_nodes = data.get("running_nodes")
                if running_nodes is None:
                    running_nodes = sum(1 for node in nodes if node.get("is_running") or node.get("state") == "running")
                resources = data.get("total_resources", {})
                print(f"    -> Running nodes: {running_nodes}/{total_nodes}; allocated capacity: {resources.get('vcpus', 0)} vCPUs, {resources.get('ram_gib', 0)} GB RAM")
                if running_nodes < total_nodes:
                    print("    -> Cluster is DEGRADED; stopped nodes will not be started automatically.")
                return None
    except Exception:
        pass

    # Gateway not currently responding; check if server script exists
    cluster_server = CLUSTER_DIR / "server.py"
    if cluster_server.exists():
        print(f"    -> Starting InstaBox Gateway at {cluster_server}...")
        proc = subprocess.Popen(
            [sys.executable, str(cluster_server)],
            cwd=str(CLUSTER_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Wait up to 6 seconds for gateway
        for _ in range(12):
            time.sleep(0.5)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "UltronSupervisor/1.0"})
                with urllib.request.urlopen(req, timeout=2.0) as res:
                    if res.status == 200:
                        print("    -> Cluster Gateway launched and responding on port 8000.")
                        return proc
            except Exception:
                continue
        print("    -> Note: Cluster Gateway started in background.")
        return proc
    else:
        print("    -> Cluster server script not found in standard location. Running in local/cloud fallback mode.")
        return None


def start_backend(host: str = "127.0.0.1", port: int = 8001) -> subprocess.Popen:
    """Launches the Uvicorn FastAPI backend server on port 8001."""
    print(f"\n[*] STEP 3: Starting ULTRON Backend Server on http://{host}:{port}...")
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.app.main:app",
        "--host",
        host,
        "--port",
        str(port),
    ]
    log_dir = REPO_ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    log_file = open(log_dir / "backend.log", "a", encoding="utf-8")
    proc = subprocess.Popen(cmd, cwd=str(REPO_ROOT), stdout=log_file, stderr=subprocess.STDOUT)
    return proc


def check_backend_health(host: str = "127.0.0.1", port: int = 8001, timeout_secs: int = 25) -> bool:
    """Polls backend health endpoints to confirm live status."""
    url = f"http://{host}:{port}/api/v1/health"
    start_time = time.time()
    print(f"    -> Awaiting backend response at {url} ...")
    while time.time() - start_time < timeout_secs:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "UltronSupervisor/1.0"})
            with urllib.request.urlopen(req, timeout=2.0) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode())
                    print(f"    -> ULTRON Backend ONLINE: status={data.get('status')}")
                    return True
        except Exception:
            time.sleep(0.5)
    print(f"[!] Timeout waiting for backend at {url}")
    return False


def run_pnpm(*arguments: str) -> subprocess.CompletedProcess:
    """Run pnpm through its native Windows executable when available."""
    pnpm_cmd = shutil.which("pnpm") or shutil.which("pnpm.cmd") or "pnpm"
    if os.name == "nt":
        pnpm_exe = Path(pnpm_cmd).parent / "node_modules" / "pnpm" / "pnpm.exe"
        if pnpm_exe.is_file():
            return subprocess.run([str(pnpm_exe), *arguments], cwd=str(REPO_ROOT))
        command = f'call "{pnpm_cmd}" ' + subprocess.list2cmdline(list(arguments))
        return subprocess.run([os.environ.get("COMSPEC", "cmd.exe"), "/d", "/s", "/c", command], cwd=str(REPO_ROOT))
    return subprocess.run([pnpm_cmd, *arguments], cwd=str(REPO_ROOT))


def start_frontend(port: int = 3000) -> Optional[subprocess.Popen]:
    """Launches the Next.js Web Interface on port 3000."""
    print(f"\n[*] STEP 4: Starting ULTRON JARVIS Web Interface on http://127.0.0.1:{port}...")
    pnpm_cmd = shutil.which("pnpm") or shutil.which("pnpm.cmd") or "pnpm"
    pnpm_exe = Path(pnpm_cmd).parent / "node_modules" / "pnpm" / "pnpm.exe"
    log_dir = REPO_ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    log_file = open(log_dir / "frontend.log", "a", encoding="utf-8")
    frontend_env = os.environ.copy()
    frontend_env["PORT"] = str(int(port))
    if os.name == "nt" and pnpm_exe.is_file():
        cmd = [str(pnpm_exe), "--filter", "web", "start"]
    elif os.name == "nt":
        command = f'call "{pnpm_cmd}" --filter web start'
        cmd = [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/s", "/c", command]
    else:
        cmd = [pnpm_cmd, "--filter", "web", "start"]

    try:
        proc = subprocess.Popen(cmd, cwd=str(REPO_ROOT), stdout=log_file, stderr=subprocess.STDOUT, env=frontend_env)
        return proc
    except Exception as e:
        print(f"[!] Failed to launch Next.js frontend: {e}")
        return None


def check_frontend_health(port: int = 3000, timeout_secs: int = 20) -> bool:
    """Polls frontend web interface until responding."""
    url = f"http://127.0.0.1:{port}"
    start_time = time.time()
    print(f"    -> Awaiting web interface at {url} ...")
    while time.time() - start_time < timeout_secs:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "UltronSupervisor/1.0"})
            with urllib.request.urlopen(req, timeout=2.0) as response:
                if response.status in (200, 304):
                    print("    -> JARVIS Web Interface ONLINE.")
                    return True
        except Exception:
            time.sleep(0.5)
    print(f"[!] Frontend took longer than {timeout_secs}s to respond; continuing...")
    return False


def save_pids(backend_pid: int, frontend_pid: Optional[int] = None, cluster_pid: Optional[int] = None, host: str = "127.0.0.1", port: int = 8001, frontend_port: int = 3000):
    """Saves active process IDs to storage/ultron_pids.json for clean shutdown."""
    data = {
        "backend_pid": backend_pid,
        "frontend_pid": frontend_pid,
        "cluster_pid": cluster_pid,
        "backend_url": f"http://{host}:{port}",
        "frontend_url": f"http://127.0.0.1:{frontend_port}",
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    with open(PID_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def main():
    parser = argparse.ArgumentParser(description="ULTRON local service launcher and supervisor")
    parser.add_argument("--check-only", action="store_true", help="Run pre-flight checks and exit")
    parser.add_argument("--stop", action="store_true", help="Stop verified ULTRON backend and frontend processes")
    parser.add_argument("--host", default="127.0.0.1", help="Backend host interface")
    parser.add_argument("--port", type=int, default=8001, help="Backend port (default: 8001)")
    parser.add_argument("--frontend-port", type=int, default=3000, help="Frontend port (default: 3000)")
    parser.add_argument("--no-frontend", action="store_true", help="Skip launching Next.js frontend")
    parser.add_argument("--no-browser", dest="open_browser", action="store_false", default=True, help="Do not open browser automatically")
    args = parser.parse_args()

    if args.stop:
        from scripts.stop_ultron import stop_ultron
        stop_ultron()
        sys.exit(0)

    print_banner()
    verify_environment()

    if args.check_only:
        print("\n[+] Pre-flight verification complete. Exiting (--check-only).")
        sys.exit(0)

    # Refuse to take over a port owned by another application.
    for port in [args.port] + ([] if args.no_frontend else [args.frontend_port]):
        bind_host = args.host if port == args.port else "127.0.0.1"
        with socket.socket() as probe:
            try:
                probe.bind((bind_host, port))
            except OSError:
                print(f"[!] Port {port} is already in use. Choose another port or stop its owning app yourself.")
                sys.exit(1)

    # 1. Optional cluster gateway check
    cluster_proc = ensure_cluster_gateway()

    # 2. Start Backend
    backend_proc = start_backend(host=args.host, port=args.port)
    backend_ok = check_backend_health(host=args.host, port=args.port)
    if not backend_ok:
        print("[!] Backend failed to start. Terminating.")
        backend_proc.terminate()
        sys.exit(1)

    # 3. Start Frontend (if enabled)
    frontend_proc = None
    if not args.no_frontend:
        build_id = REPO_ROOT / "apps" / "web" / ".next" / "BUILD_ID"
        if not build_id.exists():
            print("\n[*] No production web build found; building the interface (first run can take a few minutes)...")
            build = run_pnpm("--filter", "web", "build")
            if build.returncode != 0:
                print("[!] Web build failed. Check dependencies and retry.")
                backend_proc.terminate()
                sys.exit(1)
        frontend_proc = start_frontend(port=args.frontend_port)
        if not frontend_proc or not check_frontend_health(port=args.frontend_port):
            print("[!] Web interface failed to start. Check logs/frontend.log.")
            backend_proc.terminate()
            sys.exit(1)

    # 4. Save PIDs
    save_pids(
        backend_pid=backend_proc.pid,
        frontend_pid=frontend_proc.pid if frontend_proc else None,
        cluster_pid=cluster_proc.pid if cluster_proc else None,
        host=args.host, port=args.port, frontend_port=args.frontend_port,
    )

    frontend_url = f"http://127.0.0.1:{args.frontend_port}"
    backend_url = f"http://{args.host}:{args.port}"

    print("\n================================================================================")
    print("  ULTRON LOCAL SERVICES STARTED")
    print("================================================================================")
    print(f"  Web interface: {frontend_url}")
    print(f"  API:            {backend_url}")
    print(f"  Health:         {backend_url}/api/v1/health")
    print(f"  API docs:       {backend_url}/docs")
    print("  Next: sign in, then configure and test an AI provider in Model Intelligence.")
    print("  External actions require configured connectors and may need approval.")
    print("================================================================================\n")

    # 5. Automatically open browser
    if args.open_browser and not args.no_frontend:
        print(f"[*] Opening your default browser to {frontend_url} ...")
        try:
            webbrowser.open(frontend_url)
        except Exception as e:
            print(f"[!] Could not open browser automatically: {e}")

    print("[*] ULTRON Supervisor is actively monitoring services.")
    print("[*] Press Ctrl+C at any time to safely shut down ULTRON.\n")

    # 6. Graceful Signal & Shutdown Handling
    def shutdown_handler(signum, frame):
        print("\n[*] Received shutdown signal. Stopping ULTRON services cleanly...")
        from scripts.stop_ultron import stop_ultron
        stop_ultron()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown_handler)

    try:
        # Keep supervisor alive while child processes are healthy
        while True:
            time.sleep(2)
            if backend_proc.poll() is not None:
                print("[!] Backend process exited unexpectedly.")
                break
            if frontend_proc and frontend_proc.poll() is not None:
                print("[!] Frontend process exited unexpectedly.")
                break
    except KeyboardInterrupt:
        shutdown_handler(None, None)


if __name__ == "__main__":
    main()
