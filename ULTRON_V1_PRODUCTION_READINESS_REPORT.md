# ULTRON V1 — Operational Readiness Report

**Audit date:** 2026-11-14

**Project:** `C:\Users\Admin\Music\creator v1`

## Readiness verdict

**Local startup is preflight-ready; the product is not production-ready as a fully autonomous JARVIS system.** The launcher’s check-only pass succeeded, the web build passed earlier in this readiness pass, and one model request through the live InstaBox gateway succeeded. The gateway is degraded (3 of 5 nodes running). Ordinary JARVIS chat does not execute autonomous missions or external actions. External action support therefore remains dependent on working connectors, permissions, and approvals.

The repository roadmap marks 14 of 14 stages complete. That value is project inventory metadata, not evidence that all stages or integrations have passed live verification.

## Verified in this audit

- `python scripts/start_ultron.py --check-only`: **passed, 7/7 checks**. SQLite schema, credential vault, adapters, department/skill registries, Guardian circuit breaker, and host resource checks initialized successfully.
- Local web production build: **passed** in this readiness pass.
- Live InstaBox gateway status: **3/5 nodes running**, 2 suspended; cluster health is degraded. The launcher does not automatically start suspended nodes.
- Live model inference: one request to `qwen2.5-coder:3b` returned the requested response through the gateway’s chat-completions endpoint. This does not establish reachability of other models or nodes.
- Backend regression suite: **1,484 passed** (`python -m pytest backend/tests -q`, 204.78 seconds).
- Regression behavior: simple informational mission fast path remains available. A mission with no executed action evidence is reported as failed/blocked and no longer receives synthetic successful deliverables.
- Bridge `/status` now enforces `bridge:status:read` and returns a proper 403 for a valid token without that scope. Mission graph runtime now passes the database session to specialist connector calls through task-local context; the session is kept out of graph state and checkpoints. Focused security and mission suites: **39 passed**.
- Added a manual and 5-minute, read-only n8n Bridge status workflow template at `integrations/n8n/ultron-bridge-status.json`; its import/configuration instructions are in `integrations/n8n/README.md`. JSON parses successfully. It has not been connected to a live n8n instance.
- Session credentials in URLs are rejected; use the supported authorization header or session cookie.
- A tracked gateway configuration with blank example S3 credentials selects local storage rather than an unimplemented S3 backend.

## Known limitations and blockers

- **JARVIS chat and autonomous missions are not connected.** The primary chat flow can record/classify goals and answer limited status/device prompts, but it does not invoke the mission graph to perform arbitrary work.
- **Mission tool execution is not operational end to end.** The database context is now available to the connector gateway, but the current mission planner does not yet produce executable registered-tool calls. No execution or evidence means a failed/blocked result.
- **n8n is not connected live.** The workflow requires a reachable private HTTPS ULTRON URL and a dedicated least-privilege Bridge token configured in n8n. Those settings are not present in this checkout, and no live n8n instance was reachable during this pass.
- **InstaBox is degraded.** Five nodes are configured, but only three are running during this audit. Do not claim five-node availability based on model inventory.
- **Image generation and the suspended nodes were not exercised.** No claim is made that they are working.
- **External provider credentials and usage limits are user-owned.** Blank provider credentials mean hosted models require the user’s own valid configuration. No provider can guarantee unlimited usage or remove service-side limits.
- **Device and cloud adapters loading is not the same as connected devices/accounts.** For example, ADB was unavailable in the preflight output; the Home Assistant adapter was initialized with a local endpoint but no live service verification was recorded.

## Current start/stop workflow

- Start: double-click `start_ultron.bat`, or run `python scripts/start_ultron.py` from the project folder.
- Web UI: `http://127.0.0.1:3000`
- Core API health: `http://127.0.0.1:8001/api/v1/health`
- API docs: `http://127.0.0.1:8001/docs`
- Optional InstaBox gateway: `http://127.0.0.1:8000`
- Stop: `stop_ultron.bat` or `python scripts/stop_ultron.py`. The stop script verifies checkout ownership before stopping tracked processes.

The launcher preflight confirms local prerequisites and registry initialization. It does not prove live model, device, connector, or mission execution.

## Live local startup check

The launcher was run with `--no-browser`. After correcting the Windows pnpm invocation and passing the port through `PORT`, both the Next.js production interface and FastAPI health endpoint returned HTTP 200. The supervisor is still running; `storage/ultron_pids.json` contains the tracked backend and frontend process IDs for shutdown.

## Follow-up needed for the stated ULTRON/JARVIS goal

1. Have the mission planner select only registered connector tools, create bounded tool-call contracts, and verify approval requirements and emergency-stop behavior end to end.
2. Connect ordinary JARVIS chat to an explicit plan/approve/execute mission workflow, showing real action results and evidence.
3. Bring the two suspended InstaBox nodes online if they are required, then test each advertised model and multimodal route individually.
4. Add integration coverage for approved tool execution, rejected actions, evidence persistence, and emergency stop during execution.
5. Validate each external connector against a real service/account before describing it as ready.

See `ULTRON_V1_QUICKSTART.md` for setup steps and the user-facing limitations.
See `integrations/n8n/README.md` to import the read-only n8n status workflow.
