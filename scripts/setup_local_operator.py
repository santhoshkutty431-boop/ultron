"""
CREATOR OS — Safe Local Operator Provisioning & Antigravity MCP Registration

Provisions the dedicated scoped OPERATOR bridge client ('Antigravity-Local-Operator'),
stores the generated bearer token strictly outside Git (~/.creator_os/operator_token),
and registers the unified 'creator-os-operator' stdio server inside Antigravity's
global MCP config (~/.gemini/config/mcp_config.json) without disturbing other servers.
"""

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
os.chdir(str(REPO_ROOT))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from sqlalchemy.orm import Session  # noqa: E402

from backend.app.db.migrations import run_sqlite_migrations  # noqa: E402
from backend.app.db.models import Base, BridgeClient  # noqa: E402
from backend.app.db.session import SessionLocal, engine  # noqa: E402
from backend.app.modules.bridge.exceptions import BridgeError  # noqa: E402
from backend.app.modules.bridge.schemas import (  # noqa: E402
    BridgeClientCreateRequest,
    BridgeClientRole,
    BridgeTokenCreateRequest,
)
from backend.app.modules.bridge.service import (  # noqa: E402
    ROLE_DEFAULT_SCOPES,
    CreatorBridgeService,
)

DEFAULT_CLIENT_NAME = "Antigravity-Local-Operator"
DEFAULT_TOKEN_FILE = Path.home() / ".creator_os" / "operator_token"
DEFAULT_MCP_CONFIG = Path.home() / ".gemini" / "config" / "mcp_config.json"


def _restrict_file_permissions(file_path: Path) -> None:
    try:
        os.chmod(file_path, 0o600)
    except Exception:
        pass


def provision_operator(
    db: Optional[Session] = None,
    *,
    client_name: str = DEFAULT_CLIENT_NAME,
    token_file: Path = DEFAULT_TOKEN_FILE,
    mcp_config_path: Path = DEFAULT_MCP_CONFIG,
    rotate: bool = False,
) -> Dict[str, Any]:
    """Provisions scoped OPERATOR credentials and updates Antigravity mcp_config.json safely."""
    owns_db = db is None
    if owns_db:
        Base.metadata.create_all(bind=engine)
        run_sqlite_migrations(engine)
        db = SessionLocal()

    assert db is not None
    try:
        service = CreatorBridgeService(db)
        client = (
            db.query(BridgeClient)
            .filter(BridgeClient.client_name == client_name)
            .first()
        )
        if not client:
            client = service.register_client(
                BridgeClientCreateRequest(
                    client_name=client_name,
                    client_role=BridgeClientRole.OPERATOR,
                    description="Antigravity local Windows unified operator (Stage 3A)",
                    rate_limit_per_minute=240,
                )
            )
            client_action = "registered"
        else:
            if not client.is_active:
                client.is_active = True
                db.commit()
            if client.client_role != BridgeClientRole.OPERATOR.value:
                raise RuntimeError(
                    f"Existing client '{client_name}' has unexpected role '{client.client_role}'."
                )
            client_action = "reused"

        token_file = token_file.expanduser().resolve()
        token_file.parent.mkdir(parents=True, exist_ok=True)

        token_action = "generated"
        token_prefix_redacted = None
        if token_file.is_file() and not rotate:
            existing_raw = token_file.read_text(encoding="utf-8").strip()
            if existing_raw:
                try:
                    auth_client, auth_tok = service.authenticate_token(existing_raw)
                    if auth_client.id == client.id:
                        expected_scopes = list(ROLE_DEFAULT_SCOPES[BridgeClientRole.OPERATOR.value])
                        if list(auth_tok.scopes or []) != expected_scopes:
                            auth_tok.scopes = expected_scopes
                            db.commit()
                            token_action = "reused_scopes_synced"
                        else:
                            token_action = "reused"
                        token_prefix_redacted = f"{auth_tok.token_prefix}****"
                except BridgeError:
                    token_action = "regenerated"

        if token_action not in ("reused", "reused_scopes_synced"):
            tok_record, raw_secret = service.create_client_token(
                client.id,
                BridgeTokenCreateRequest(
                    token_name="Antigravity-Local-Operator-Stdio",
                    scopes=ROLE_DEFAULT_SCOPES[BridgeClientRole.OPERATOR.value],
                    expires_in_days=90,
                ),
            )
            token_file.write_text(raw_secret, encoding="utf-8")
            _restrict_file_permissions(token_file)
            token_prefix_redacted = f"{tok_record.token_prefix}****"

        # Update Antigravity MCP config while preserving all existing servers untouched
        mcp_config_path = mcp_config_path.expanduser().resolve()
        mcp_config_path.parent.mkdir(parents=True, exist_ok=True)
        existing_cfg: Dict[str, Any] = {}
        if mcp_config_path.is_file():
            raw_cfg = mcp_config_path.read_text(encoding="utf-8").strip()
            if raw_cfg:
                existing_cfg = json.loads(raw_cfg)

        mcp_servers = existing_cfg.setdefault("mcpServers", {})
        launcher_script = str((REPO_ROOT / "scripts" / "run_operator_mcp.py").resolve())
        mcp_servers["creator-os-operator"] = {
            "command": sys.executable,
            "args": ["-u", launcher_script],
            "env": {
                "CREATOR_OS_MCP_STDIO": "1",
                "CREATOR_BRIDGE_TOKEN_FILE": str(token_file),
            },
        }
        mcp_config_path.write_text(json.dumps(existing_cfg, indent=2) + "\n", encoding="utf-8")

        return {
            "status": "PROVISIONED",
            "client_name": client.client_name,
            "client_role": client.client_role,
            "client_action": client_action,
            "token_action": token_action,
            "token_prefix": token_prefix_redacted,
            "token_file": str(token_file),
            "mcp_server_name": "creator-os-operator",
            "mcp_config_path": str(mcp_config_path),
            "preserved_mcp_servers": [k for k in mcp_servers.keys() if k != "creator-os-operator"],
            "scopes_count": len(ROLE_DEFAULT_SCOPES[BridgeClientRole.OPERATOR.value]),
        }
    finally:
        if owns_db:
            db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision local Creator OS Operator MCP for Antigravity IDE")
    parser.add_argument("--rotate", action="store_true", help="Force minting a new operator token")
    parser.add_argument("--token-file", type=Path, default=DEFAULT_TOKEN_FILE, help="External token file path")
    parser.add_argument("--mcp-config", type=Path, default=DEFAULT_MCP_CONFIG, help="Antigravity mcp_config.json path")
    args = parser.parse_args()

    result = provision_operator(
        token_file=args.token_file,
        mcp_config_path=args.mcp_config,
        rotate=args.rotate,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
