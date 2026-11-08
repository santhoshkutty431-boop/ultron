# Antigravity IDE Integration Guide — Creator OS Bridge

This document explains how to connect **Antigravity** (the local AI coding and implementation agent) to **Creator OS** via the Model Context Protocol (MCP) using either **stdio transport** or **remote Streamable HTTP transport**.

---

## 1. Overview & Role Invariants

In the Three-Way Intelligence Architecture:
- **Role:** Antigravity operates under the `IMPLEMENTER` role.
- **Allowed Capabilities:**
  - Read project status and release checkpoints.
  - Read allowlisted architectural specifications.
  - List and inspect assigned development tasks.
  - Claim tasks with time-bounded worker leases (`bridge_claim_task`).
  - Renew worker leases via heartbeats (`bridge_heartbeat_task`).
  - Submit completion evidence with real Git commit SHAs and test run metrics (`bridge_submit_evidence`).
  - Report blockers and diagnostic error traces (`bridge_report_blocker`).
- **Forbidden Capabilities:**
  - Cannot approve production deployments or code releases (requires human Owner HMAC-SHA256 signature).
  - Cannot modify tasks claimed by other active workers until the lease expires.
  - Cannot access files outside the documented allowlist.

---

## 2. Authentication & Credential Management

**Security Invariant:** Never commit active bridge tokens into Git or `mcp_config.json`. Always use environment variable expansion (`${env:CREATOR_BRIDGE_TOKEN}`).

### Generating an Antigravity Implementer Token

Tokens are issued by the human Owner using the administrative API:

```bash
# 1. Register Antigravity client (if not already registered)
curl -X POST http://127.0.0.1:8000/api/v1/bridge/admin/clients \
  -H "Authorization: Bearer <OWNER_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "client_name": "Antigravity-Local-Agent",
    "client_role": "IMPLEMENTER",
    "description": "Antigravity coding assistant agent for Creator OS",
    "rate_limit_per_minute": 120
  }'

# 2. Issue a scoped token
curl -X POST "http://127.0.0.1:8000/api/v1/bridge/admin/tokens?client_id=<ANTIGRAVITY_CLIENT_ID>" \
  -H "Authorization: Bearer <OWNER_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "token_name": "Antigravity Workspace Token",
    "scopes": [
      "bridge:status:read",
      "bridge:checkpoints:read",
      "bridge:docs:read",
      "bridge:tasks:read",
      "bridge:tasks:claim",
      "bridge:evidence:submit",
      "bridge:tasks:update"
    ],
    "expires_in_days": 30
  }'
```

Set the generated token in your shell environment:

```powershell
# PowerShell
$env:CREATOR_BRIDGE_TOKEN = "cr_bridge_<generated_token_secret>"
```

---

## 3. Configuration in Antigravity IDE

Antigravity loads MCP configuration from:
- Global: `C:\Users\<User>\.gemini\config\mcp_config.json`
- Workspace: `antigravity_mcp_config.json`

### Option A: Local Stdio Connection (Recommended for Local Dev)

Runs the bridge adapter as a child process over standard input/output:

```json
{
  "mcpServers": {
    "creator-os-bridge": {
      "command": "python",
      "args": [
        "-m",
        "backend.app.modules.bridge.mcp_adapter"
      ],
      "env": {
        "CREATOR_BRIDGE_TOKEN": "${env:CREATOR_BRIDGE_TOKEN}",
        "PYTHONPATH": "."
      }
    }
  }
}
```

### Option B: Remote Streamable HTTP Connection

Connects to a running Creator OS backend instance over HTTP with Streamable HTTP transport:

```json
{
  "mcpServers": {
    "creator-os-bridge": {
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer ${env:CREATOR_BRIDGE_TOKEN}"
      }
    }
  }
}
```

---

## 4. Verification & Acceptance Procedure

The acceptance test verifies all 8 stages of the external client connection:

1. **Discovery:** Antigravity connects and initializes the session.
2. **Tool Listing:** Server exposes all 12 bridge tools with JSON schemas.
3. **Project Status:** Agent calls `bridge_get_project_status` and retrieves real git head and test inventory.
4. **Task Listing:** Agent calls `bridge_list_tasks` to identify pending/assigned tasks.
5. **Task Claim:** Agent claims an authorized task with `lease_minutes=30`. Lease expiration is recorded.
6. **Evidence Submission:** Agent submits commit SHA, modified file paths, and test metrics via `bridge_submit_evidence`.
7. **Persistence Audit:** Creator OS records the evidence record and transitions task to `PENDING_REVIEW`.
8. **Security Enforcement:** Unauthorized requests without credentials or with expired/revoked tokens are rejected with `401 Unauthorized`.

To run the automated acceptance test script:
```bash
python scripts/test_antigravity_mcp_connection.py
```
