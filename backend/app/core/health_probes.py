"""
CREATOR OS — Shared Local Service & Socket Health Probes
Single shared implementation for probing TCP endpoints (Temporal, DB, Backend, Frontend, Redis)
and resolving binary installation vs live server state honestly.
"""

import shutil
import socket
from typing import Any, Dict, Tuple


def parse_host_port(address: str, default_host: str = "127.0.0.1", default_port: int = 7233) -> Tuple[str, int]:
    """Parses a host:port string safely."""
    raw = (address or "").strip()
    if not raw:
        return default_host, default_port
    if ":" in raw and not raw.startswith("["):
        host_part, port_part = raw.rsplit(":", 1)
        try:
            return host_part or default_host, int(port_part)
        except ValueError:
            return raw, default_port
    return raw, default_port


def probe_tcp_service(host: str, port: int, timeout: float = 0.4) -> Dict[str, Any]:
    """Performs an actual TCP connect check against a local or remote socket."""
    check_host = "127.0.0.1" if host in ("0.0.0.0", "localhost", "") else host
    try:
        with socket.create_connection((check_host, int(port)), timeout=timeout):
            return {
                "reachable": True,
                "status": "UP",
                "host": check_host,
                "port": int(port),
                "error": None,
            }
    except OSError as exc:
        return {
            "reachable": False,
            "status": "STOPPED",
            "host": check_host,
            "port": int(port),
            "error": str(exc),
        }


def probe_temporal_server(temporal_address: str, namespace: str = "default", timeout: float = 0.4) -> Dict[str, Any]:
    """
    Truthfully probes whether a Temporal server is actually listening.
    Never reports Temporal as UP/RUNNING merely because the CLI binary is installed.
    """
    host, port = parse_host_port(temporal_address, default_host="127.0.0.1", default_port=7233)
    cli_path = shutil.which("temporal")
    tcp = probe_tcp_service(host, port, timeout=timeout)
    return {
        "status": "UP" if tcp["reachable"] else "STOPPED",
        "reachable": tcp["reachable"],
        "cli_installed": cli_path is not None,
        "cli_path": cli_path,
        "address": temporal_address,
        "namespace": namespace,
        "host": tcp["host"],
        "port": tcp["port"],
        "error": tcp["error"],
    }
