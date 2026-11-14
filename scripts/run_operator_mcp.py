"""
CREATOR OS — Unified Local Operator MCP Stdio Launcher

Guarantees deterministic repository working directory, sys.path setup, and clean stdout
before importing backend modules (so relative sqlite:///./creator_os.db resolves inside
the repository root and JSON-RPC frames over stdio are never corrupted).
"""

import asyncio
import os
import sys
from pathlib import Path


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    os.chdir(str(repo_root))
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    os.environ.setdefault("CREATOR_OS_MCP_STDIO", "1")

    from backend.app.core.logging import get_logger
    from backend.app.modules.bridge.mcp_adapter import run_stdio_server

    logger = get_logger("creator_os.mcp_launcher")
    logger.info("Starting Creator OS Unified Operator MCP server over stdio.")
    try:
        asyncio.run(run_stdio_server())
    except (KeyboardInterrupt, SystemExit):
        sys.exit(0)
    except Exception as exc:
        logger.info(f"Operator MCP server shutdown: {exc}")
        sys.exit(0)


if __name__ == "__main__":
    main()
