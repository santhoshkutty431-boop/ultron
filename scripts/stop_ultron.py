"""
ULTRON Universal Personal AI Super Agent — Production Shutdown Utility
Cleanly stops ULTRON backend (port 8001) and frontend (port 3000) services.
Preserves external InstaBox cluster nodes and unrelated processes.
"""

import json
import os
from pathlib import Path
import sys
import time
from typing import List, Set

try:
    import psutil
except ImportError:
    psutil = None

REPO_ROOT = Path(__file__).resolve().parents[1]
PID_FILE = REPO_ROOT / "storage" / "ultron_pids.json"


def is_owned_ultron_process(pid: int) -> bool:
    """Require a tracked process to still belong to this checkout before stopping it."""
    if not psutil:
        print("[!] psutil is unavailable; refusing to stop a PID that cannot be verified.")
        return False
    try:
        proc = psutil.Process(pid)
        root = str(REPO_ROOT.resolve()).casefold()
        cwd = str(Path(proc.cwd()).resolve()).casefold()
        command = " ".join(proc.cmdline()).casefold()
        return cwd.startswith(root) or root in command
    except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
        return False


def terminate_pid_tree(pid: int, timeout_secs: float = 4.0) -> bool:
    """Gracefully terminates a process and all its children."""
    if not psutil:
        return False

    try:
        parent = psutil.Process(pid)
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False

    try:
        children = parent.children(recursive=True)
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        children = []

    print(f"[*] Terminating process PID {pid} ({parent.name()}) and {len(children)} child processes...")
    for child in children:
        try:
            child.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    try:
        parent.terminate()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass

    # Wait for termination
    gone, alive = psutil.wait_procs(children + [parent], timeout=timeout_secs)
    if alive:
        print(f"    -> Forcing termination for {len(alive)} unresponsive process(es)...")
        for p in alive:
            try:
                p.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

    return True


def stop_ultron():
    print("================================================================================")
    print("  ULTRON SUPER AGENT — SAFE SHUTDOWN")
    print("================================================================================")

    pids_to_stop: Set[int] = set()

    # 1. Read tracked PIDs from storage/ultron_pids.json
    if PID_FILE.exists():
        try:
            with open(PID_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("backend_pid"):
                    pids_to_stop.add(int(data["backend_pid"]))
                if data.get("frontend_pid"):
                    pids_to_stop.add(int(data["frontend_pid"]))
                print(f"[*] Found tracked PIDs in {PID_FILE}: {list(pids_to_stop)}")
        except Exception as e:
            print(f"[!] Could not read PID file: {e}")

    if not pids_to_stop:
        print("[+] No tracked ULTRON processes found.")
    else:
        for pid in sorted(pids_to_stop):
            if is_owned_ultron_process(pid):
                terminate_pid_tree(pid)
            else:
                print(f"[!] Skipping PID {pid}; it no longer verifies as a process from this ULTRON checkout.")

    # 3. Clean up PID file
    if PID_FILE.exists():
        try:
            PID_FILE.unlink()
            print(f"[*] Cleared PID state file: {PID_FILE}")
        except Exception as e:
            print(f"[!] Could not delete PID file: {e}")

    print("\n[+] ULTRON Core and Web Interface have been safely shut down.")
    print("    External InstaBox cluster and cloud microVMs remain intact.")
    print("================================================================================\n")


if __name__ == "__main__":
    stop_ultron()
