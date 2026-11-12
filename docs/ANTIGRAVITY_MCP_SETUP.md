# Antigravity IDE Integration Guide — Creator OS Unified Local Operator (`creator-os-operator`)

This guide explains how **Antigravity** connects to **Creator OS** over one unified Model Context Protocol (MCP) server named `creator-os-operator` (implemented in `backend/app/modules/bridge/mcp_adapter.py` using the pinned official Python MCP SDK `mcp==2.3.0`).

---

## 1. Unified Operator Role & Security Boundaries

Antigravity operates locally under the dedicated **`OPERATOR`** role (`Antigravity-Local-Operator`), strictly separate from:
- `STRATEGIC_REVIEWER` (independent plan/code review & verdict submission)
- `OWNER` (human Owner cryptographic HMAC-SHA256 release sign-off & client/token admin)

### Allowed Capabilities (`OPERATOR`)
- **Bridge Coordination (`bridge_*`)**: project status, dynamic Git checkpoints, whitelisted documentation, task listing, claiming, heartbeats, status transitions, evidence submission, blockers, and requesting Owner approval.
- **Unified Platform Inspection (`operator_*`)**:
  - `operator_list_documentation`, `operator_get_task_details`
  - `operator_get_system_health` (truthful DB, storage, FFmpeg, Temporal server TCP probe, AI providers, local ports)
  - `operator_get_provider_status` (verified provider key presence + local whisper / OAuth / FFmpeg / Temporal status — no secrets exposed)
  - `operator_list_creator_projects`
  - `operator_list_render_jobs`
  - `operator_get_workflow_status`
  - `operator_read_system_logs` (rotating log tail with secret redaction)
  - `operator_get_pc_diagnostics` (CPU/RAM/GPU/tools/ports/running processes)
  - `operator_get_backup_status` (read-only SQLite, PostgreSQL PITR report, Git bundle inventory)
  - `operator_list_allowed_media` (explicit allowlisted local media directories only; path traversal denied)

### Forbidden Capabilities
- Cannot submit independent strategic reviews (`bridge_submit_review` denied).
- Cannot create or revoke Bridge client tokens (`/api/v1/bridge/admin/*` denied).
- Cannot execute Section 20 HMAC Owner approvals (`ApprovalSecurityError` enforced by `verify_owner_actor`).
- Cannot read `.env`, `~/.creator_os/operator_token`, private keys, or arbitrary system directories outside allowlisted paths.

---

## 2. Out-of-Repo Credential Storage & Antigravity Provisioning

**Zero Secrets in Git:** Active tokens are NEVER stored in the repository or inside `mcp_config.json`.

Run the repeatable provisioning script:

```powershell
python scripts/setup_local_operator.py
```

This script:
1. Registers `Antigravity-Local-Operator` (`OPERATOR` role) in Creator OS.
2. Saves the generated secret token strictly outside Git at `%USERPROFILE%\.creator_os\operator_token`.
3. Registers `creator-os-operator` in Antigravity IDE's global MCP config at `C:\Users\<User>\.gemini\config\mcp_config.json`, referencing `CREATOR_BRIDGE_TOKEN_FILE` and preserving any existing MCP servers untouched:

```json
{
  "mcpServers": {
    "creator-os-operator": {
      "command": "C:\\Users\\<User>\\python3\\tools\\python.exe",
      "args": [
        "-u",
        "C:\\Users\\<User>\\Music\\creator v1\\scripts\\run_operator_mcp.py"
      ],
      "env": {
        "CREATOR_OS_MCP_STDIO": "1",
        "CREATOR_BRIDGE_TOKEN_FILE": "C:\\Users\\<User>\\.creator_os\\operator_token"
      }
    }
  }
}
```

> Why `scripts/run_operator_mcp.py`? It fixes the working directory to the repository root before backend imports (so relative SQLite paths resolve consistently) and routes all logging strictly to `sys.stderr` + `logs/creator_os.log` so stdio JSON-RPC frames remain uncorrupted.

---

## 3. Local Development Service Lifecycle

Start or inspect local Creator OS services cleanly without altering PostgreSQL 15:

```powershell
# Inspect stopped/running state honestly
python scripts/creator_os_dev.py status
python scripts/creator_os_dev.py health

# Start Backend API (:8000)
python scripts/creator_os_dev.py start

# Start Backend (:8000) + Frontend (:3000) + Temporal (:7233) & Worker
python scripts/creator_os_dev.py start --with-frontend --with-temporal

# Stop managed Creator OS processes cleanly
python scripts/creator_os_dev.py stop
```

---

## 4. Verification

```powershell
python -m pytest backend/tests/test_stage3a_local_operator.py -v
```
