# ULTRON local quickstart

ULTRON is a local creator workspace with a JARVIS chat interface, project tools, model routing, connectors, and approval controls. This guide describes the current working setup path; individual capabilities depend on the providers and connectors you configure.

## Start ULTRON

Requirements: Python 3.10 or newer, Node.js, pnpm, and the repository's Python and JavaScript dependencies. On a fresh checkout, install them once from PowerShell in the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
corepack pnpm install
```

Then double-click `start_ultron.bat`, or run:

```powershell
python scripts/start_ultron.py
```

On first launch, the launcher creates a local `.env` with unique encryption and session secrets, initializes the database, runs the local health checks, builds the web interface if needed, and starts the API and web interface. The generated `.env` is private local configuration; keep it out of source control and backups you share.

The default addresses are:

- Web interface: http://127.0.0.1:3000
- API health: http://127.0.0.1:8001/api/v1/health
- API documentation: http://127.0.0.1:8001/docs

If a default port is in use, the launcher stops and reports it instead of terminating the other application. Choose a different port with `--port` or `--frontend-port`.

## Default Owner Sign-In

When opening `http://127.0.0.1:3000`, sign in with the configured Owner account:

- **Username**: `admin` (or `ultron`)
- **Password**: `admin123`

To change the password or add another owner at any time:
```powershell
python scripts/set_owner_password.py <username> <new_password>
```

## First-use setup

1. Create the owner account in the browser.
2. Open **Model Intelligence** and connect a provider. For a local service, start Ollama or LM Studio first. For a hosted provider, enter your own API key; ULTRON encrypts it in the local database.
3. Test the provider connection and discover its available models. Register a model, then select it in **Routing Profiles** for the task types you want to use.
4. Open **Connectors** to configure external services you want ULTRON to access. Only add credentials for services you intend to use. Approval prompts and the action approval inbox are available for gated actions.
5. Start with a small request, inspect its plan and progress, and verify the resulting action or artifact before relying on it.

A provider being saved does not prove it is reachable. Use **Test Connection** to check current connectivity. If no real provider is configured, ULTRON can still store and organize work, but it cannot provide real model-generated responses. A configured model does not automatically grant access to external accounts or execute every task; supported connectors, permissions, and approvals determine those actions.

### InstaBox gateway (optional)

When an InstaBox-compatible gateway is available at `http://127.0.0.1:8000`, ULTRON can check its node health and use models exposed by its OpenAI-compatible API. The current gateway check found **3 of 5 nodes running**; treat the cluster as degraded. The `qwen2.5-coder:3b` model answered one live chat-completions request successfully. Model inventory alone does not prove each model or node is reachable. ULTRON does not start suspended nodes automatically.

### What JARVIS chat does today

The primary chat path can accept a message, classify or record a goal, and return the supported status/device responses. It does **not** currently run the autonomous mission graph or execute external actions from ordinary chat. Mission submissions with no real tool execution evidence now end as failed/blocked; they must not be treated as completed work. Use provider and connector test actions to verify those integrations independently, and inspect approvals and evidence before relying on an external action.

## Optional n8n status integration

An importable, read-only n8n workflow is provided in `integrations/n8n/ultron-bridge-status.json`. Follow `integrations/n8n/README.md` to set the reachable ULTRON HTTPS base URL and configure an n8n Header Auth credential backed by a dedicated Bridge token with only `bridge:status:read`. The workflow reads status only; it does not execute missions or tools. A live n8n connection has not been configured in this checkout.

## Stop ULTRON

Use `stop_ultron.bat` or press Ctrl+C in the launcher window. Shutdown only stops tracked processes that still verify as belonging to this checkout; it does not scan and kill unrelated applications based on port numbers.

Useful options:

```powershell
python scripts/start_ultron.py --check-only
python scripts/start_ultron.py --no-frontend
python scripts/start_ultron.py --no-browser
python scripts/start_ultron.py --port 8010 --frontend-port 3010
```

The optional cluster integration can be pointed to another checkout using the `ULTRON_CLUSTER_DIR` environment variable. It is not required for local startup.
