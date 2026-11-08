# ChatGPT Bridge Compatibility Guide

This document records the official compatibility, authentication requirements, and current plan status for connecting **ChatGPT** to **Creator OS** via the Three-Way Intelligence Bridge.

---

## 1. Current Account Eligibility Audit

- **Environment Account Plan:** ChatGPT Go / Plus (Personal)
- **Direct Remote MCP Support:** Not available on personal consumer tiers as of November 2026.
- **Official Status Flag:**
  ```python
  CHATGPT_DIRECT_CONNECTION = "NOT_AVAILABLE_ON_CURRENT_PLAN"
  ```
- **Policy Invariant:** We do not fabricate a connected ChatGPT session or mock simulated chat interactions to claim an active integration. Direct connection will remain recorded as `NOT_CONFIGURED` until tested on an eligible OpenAI workspace.

---

## 2. Technical Prerequisites for ChatGPT Remote MCP / Custom Actions

To connect ChatGPT directly as a Strategic Reviewer client:

### A. Workspace Requirement
1. **OpenAI ChatGPT Team, Enterprise, or Edu Plan:** Provides organizational Custom GPT Actions and custom MCP connector support.
2. **Admin Authorization:** Ability to add external Custom Actions with custom domain verification.

### B. Ingress Requirement
1. **Public HTTPS Endpoint:** OpenAI servers cannot connect to `http://localhost:8000`. Ingress must be provided via a secure tunnel (e.g. Cloudflare Tunnel, ngrok) or cloud deployment with valid TLS certificate.
2. **CORS & Transport Security:** The server's `TransportSecuritySettings` must permit incoming OpenAI web requests and proxy headers.

### C. Authentication Protocol (OAuth 2.1 / API Key)
1. **OAuth 2.1 Authorization Code Flow:**
   - Authorization URL: `https://<your-bridge-domain>/api/v1/bridge/oauth/authorize`
   - Token URL: `https://<your-bridge-domain>/api/v1/bridge/oauth/token`
   - Supported Scopes: `bridge:status:read`, `bridge:docs:read`, `bridge:tasks:read`, `bridge:tasks:create`, `bridge:review:submit`
2. **Static Bearer Token (Custom GPT Actions):**
   - Alternatively, Custom GPT Actions can use API Key Bearer authentication using a dedicated token issued via `POST /api/v1/bridge/admin/tokens` with role `STRATEGIC_REVIEWER`.

---

## 3. Boundary & Safety Guarantees

Even when ChatGPT is connected with full Strategic Reviewer permissions:
- **Decoupled Approval Boundary:** ChatGPT reviews are purely strategic critiques (`APPROVE`, `REQUEST_CHANGES`, `COMMENT`, `REJECT`).
- **Owner Invariant:** An AI review verdict **never substitutes** for the human Owner's cryptographic HMAC-SHA256 digital signature. Sensitive operations (deployments, publishes, destructive migrations) strictly fail closed without human cryptographic sign-off.
- **Sandboxed File Access:** ChatGPT cannot browse the host filesystem or read un-allowlisted documents.

---

## 4. Activation Procedure (For Eligible Workspaces)

When migrating to an eligible Team/Enterprise workspace:
1. Start the Creator OS server and enable secure ingress via `python scripts/start_bridge_tunnel.py --enable-dev-tunnel`.
2. In ChatGPT Workspace, navigate to **My GPTs** -> **Create a GPT** -> **Configure** -> **Actions**.
3. Import the OpenAPI specification from [`docs/bridge_openapi_spec.json`](file:///C:/Users/Admin/Music/creator%20v1/docs/bridge_openapi_spec.json).
4. Select Authentication type (OAuth 2.1 or API Key Bearer) and paste the issued credentials.
5. Test the action: Ask the GPT to `get_project_status`. Verify that Creator OS records the audit log with client role `STRATEGIC_REVIEWER`.
