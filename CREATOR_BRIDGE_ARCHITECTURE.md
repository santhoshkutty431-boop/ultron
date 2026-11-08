# CREATOR OS — THREE-WAY INTELLIGENCE BRIDGE ARCHITECTURE
## Unified Communication & Coordination Layer: ChatGPT × Creator OS × Antigravity

- **Document Version:** 1.0.0-PROPOSAL
- **Baseline Git Commit:** `d2690b4d8ad1ab1fcfa1295bfd1bb8aee971a343`
- **Target Subsystem:** `backend/app/modules/bridge/`
- **Status:** Architectural Specification (Phase 1 Deliverable — Pre-Implementation)

---

## 1. Executive Summary & Vision

The **Creator Bridge** establishes a secure, persistent, bi-directional communication and coordination architecture connecting three distinct entities in the CREATOR OS ecosystem:

1. **ChatGPT (Strategic Intelligence & Reviewer):** Performs high-level architectural analysis, creative ideation, requirements decomposition, independent review of test reports, and development proposal drafting.
2. **Creator OS (Central Brain, System of Record, and Coordinator):** The authoritative repository of project truth, state machine, task manager, cryptographic approval gateway, and persistent memory.
3. **Antigravity (Implementation & Coding Agent):** Executes code modifications, builds features, runs automated test suites, performs git operations, and submits cryptographic commit evidence and diagnostics.

```mermaid
flowchart TD
    subgraph StrategicPlane ["Strategic Review & Ideation"]
        ChatGPT["ChatGPT\n(Strategic Reviewer)"]
    end

    subgraph CoordinationPlane ["Central System of Record & Brain"]
        CreatorOS["CREATOR OS\n(Creator Brain & System of Record)"]
        BridgeAPI["Bridge API & Security Gateway"]
        SharedMemory["Persistent Project Memory & Task DAG"]
        ApprovalGW["Section 20 Cryptographic Approval Gateway"]
        CreatorOS --- BridgeAPI
        BridgeAPI --- SharedMemory
        BridgeAPI --- ApprovalGW
    end

    subgraph ImplementationPlane ["Code Execution & Construction"]
        Antigravity["Antigravity\n(Implementation Coding Agent)"]
        Repo["Git Repository & Test Harness\n(Local Workspace)"]
        Antigravity --- Repo
    end

    ChatGPT <-->|"HTTPS REST / Streamable HTTP MCP\n(Role: STRATEGIC_REVIEWER)"| BridgeAPI
    Antigravity <-->|"Local Stdio MCP / Authenticated REST\n(Role: IMPLEMENTER)"| BridgeAPI
```

### Core Invariants:
1. **Creator OS is the Single Source of Truth:** Neither ChatGPT nor Antigravity store authoritative project state. All tasks, decisions, test evidence, and memory snapshots are permanently committed to Creator OS's transactional database.
2. **Model & Provider Agnosticism:** Creator Brain remains independent. Connecting ChatGPT and Antigravity does not tie the core application to OpenAI or any single proprietary vendor. If ChatGPT or Antigravity are offline, Creator OS remains 100% operational.
3. **Explicit Human Gatekeeping:** Neither AI client possesses authority to perform destructive modifications, deploy production releases, or execute public social publishing without explicit human owner cryptographic sign-off (HMAC-SHA256).
4. **Zero Reasoning/Scratchpad Leakage:** The bridge strictly passes authorized structured project specifications, tasks, reports, and evidence. Private chain-of-thought, internal hidden scratchpads, or proprietary prompt headers are never persisted into shared memory.

---

## 2. Repository Inspection & Baseline Audit

An exhaustive inspection of Git HEAD (`d2690b4`) confirms the current repository baseline:

### 2.1 Git Repository State
- **HEAD Commit:** `d2690b4` (`verify(pitr): prove physical postgresql point-in-time recovery on isolated instance`)
- **Working Tree:** 100% clean (`nothing to commit, working tree clean`).
- **Protected Tags:** `v0.5.0-checkpoint2`, `v0.6.0-approval-center`, `v0.7.0-publishing`, `v0.8.0-checkpoint3`, `v0.8.0-release-candidate`, `v0.8.1-pitr-verified`.
- **Baseline Git Bundles:** Verified in `storage/backups/creator_os_d2690b4_release_final.bundle`.

### 2.2 Test Suite & Production Build Baseline
- **Pytest Suite:** **1,044 unique test nodes passed in 19.02s** (0 errors, 0 duplicates).
- **Security Audit:** **0 hardcoded secrets or leaked keys** across 100% of Git history and workspace files (`scripts/audit_full_repository_security.py`).
- **Frontend Build:** **Next.js 16.4.5 Turbopack production build compiled cleanly** with zero TypeScript or packaging errors.
- **Disaster Recovery:** Physical PostgreSQL 15 Point-in-Time Recovery (PITR) to exact microsecond timestamp with continuous WAL archiving verified (`scripts/verify_postgres_pitr_isolated.py`).

### 2.3 Existing Reusable Subsystems
| Existing Module | Path | Reusable Capability for Bridge |
| :--- | :--- | :--- |
| **Creator Brain Core** | [`backend/app/modules/creator_brain/`](file:///C:/Users/Admin/Music/creator%20v1/backend/app/modules/creator_brain/) | `TaskPlanner` (DAG generation), `PolicyEngine` (actor permission validation), `MemoryManager` (brand & project recall), `TraceRecorder` (audit traces). |
| **Data Models** | [`backend/app/db/models.py`](file:///C:/Users/Admin/Music/creator%20v1/backend/app/db/models.py) | `CreatorMemory`, `CreatorPlan`, `ExecutionTrace`, `AuditLog`, `User`, `Session`, `Device`, `ApprovalRequest`, `ApprovalAuditLog`. |
| **Security & Cryptography** | [`backend/app/core/security.py`](file:///C:/Users/Admin/Music/creator%20v1/backend/app/core/security.py) | Argon2id password hashing, AES-256-GCM token encryption, HKDF key derivation, high-entropy token generators, sliding window rate limiter. |
| **Approval Gateway** | [`backend/app/modules/approval/`](file:///C:/Users/Admin/Music/creator%20v1/backend/app/modules/approval/) | Two-stage approval state machine, HMAC-SHA256 signature verification, tamper-detection payload hashing. |
| **Reliability** | [`backend/app/core/circuit_breaker.py`](file:///C:/Users/Admin/Music/creator%20v1/backend/app/core/circuit_breaker.py) | Fault tolerance, circuit tripping, automatic self-healing probe state machine (`CircuitBreakerRegistry`). |

### 2.4 Identified Blockers & Technical Constraints
1. **Absence of Native MCP Stack:** The repository currently has no MCP protocol implementation. The Bridge must introduce a lightweight, standards-compliant JSON-RPC 2.0 MCP server without heavy external frameworks.
2. **ChatGPT Network Ingress:** A standard local FastAPI instance (`localhost:8000`) cannot receive inbound HTTP requests from ChatGPT Cloud without either:
   - A secure reverse-proxy tunnel (e.g. Cloudflare Tunnel, ngrok, or WireGuard).
   - Staging cloud deployment on a publicly accessible domain.
   - An asynchronous polling / webhook architecture.
3. **ChatGPT MCP vs REST Actions:** Not all ChatGPT tiers support custom remote MCP transports. To ensure 100% universal compatibility, the bridge must offer **dual interfaces**:
   - **Protocol A:** Model Context Protocol (MCP) over `stdio` (for local Antigravity) and Server-Sent Events (SSE) (for remote MCP clients).
   - **Protocol B:** Authenticated OpenAPI 3.1 REST API (compatible with standard ChatGPT Actions / GPTs).

---

## 3. Creator Bridge Architecture

### 3.1 Dual-Interface Protocol Topology

```mermaid
flowchart LR
    subgraph Clients ["AI & Human Clients"]
        CGPT["ChatGPT\n(Remote Strategic Intelligence)"]
        AGY["Antigravity\n(Local Implementation Agent)"]
        Owner["Owner Admin\n(Human Gatekeeper)"]
    end

    subgraph Ingress ["Bridge Ingress & Security Boundary"]
        Tunnel["Cloudflare / TLS Tunnel\n(Remote HTTPS)"]
        LocalStdio["Local Stdio / IPC\n(Protected Pipe)"]
        AuthGW["Bridge Authentication Gateway\n(Token Scoping & RBAC)"]
    end

    subgraph CoreEngine ["Creator OS Core"]
        BridgeService["Bridge Orchestration Service"]
        TaskManager["Bridge Task Manager & State Machine"]
        MemoryStore["Shared Memory Repository"]
        AuditTrail["Bridge Audit & Replay Logger"]
    end

    CGPT -->|"HTTPS (Actions/SSE)"| Tunnel --> AuthGW
    AGY -->|"stdio / HTTP localhost"| LocalStdio --> AuthGW
    Owner -->|"REST / Admin Session"| AuthGW

    AuthGW --> BridgeService
    BridgeService --> TaskManager
    BridgeService --> MemoryStore
    BridgeService --> AuditTrail
```

### 3.2 Client Identities & Permission Scopes (RBAC Matrix)

Every client connecting to the Bridge must authenticate with a dedicated client credential mapped to an explicit Role. All permissions are **deny-by-default**.

| Scope | Description | `STRATEGIC_REVIEWER` (ChatGPT) | `IMPLEMENTER` (Antigravity) | `OWNER` (Admin Human) |
| :--- | :--- | :---: | :---: | :---: |
| `bridge:status:read` | Read high-level project health & status | **ALLOWED** | **ALLOWED** | **ALLOWED** |
| `bridge:docs:read` | Read whitelisted documentation & specs | **ALLOWED** | **ALLOWED** | **ALLOWED** |
| `bridge:checkpoints:read` | Read checkpoint history & baseline tags | **ALLOWED** | **ALLOWED** | **ALLOWED** |
| `bridge:tasks:read` | List tasks, acceptance criteria, & reports | **ALLOWED** | **ALLOWED** | **ALLOWED** |
| `bridge:tasks:propose` | Submit new development task proposals | **ALLOWED** | DENIED | **ALLOWED** |
| `bridge:tasks:claim` | Claim / transition assigned task to in-progress | DENIED | **ALLOWED** | **ALLOWED** |
| `bridge:tasks:update` | Update task status & technical notes | DENIED | **ALLOWED** | **ALLOWED** |
| `bridge:evidence:submit` | Submit Git commit hash, test logs, diffs | DENIED | **ALLOWED** | **ALLOWED** |
| `bridge:evidence:read` | Inspect submitted test outputs & diffs | **ALLOWED** | **ALLOWED** | **ALLOWED** |
| `bridge:review:submit` | Submit strategic review & critique of tasks | **ALLOWED** | DENIED | **ALLOWED** |
| `bridge:approval:request`| Request approval for sensitive modifications | DENIED | **ALLOWED** | **ALLOWED** |
| `bridge:approval:grant` | Grant cryptographic HMAC owner sign-off | DENIED | DENIED | **ALLOWED** |
| `bridge:admin:revoke` | Revoke client tokens & rotate secrets | DENIED | DENIED | **ALLOWED** |

---

## 4. Shared Project Memory & Task Management Data Models

To ensure strict ACID guarantees and prevent task collisions, four dedicated entities are introduced to the database schema:

### 4.1 Database Entity Relationship

```mermaid
erDiagram
    BRIDGE_CLIENTS ||--o{ BRIDGE_CLIENT_TOKENS : owns
    BRIDGE_CLIENTS ||--o{ BRIDGE_TASKS : created_or_assigned
    BRIDGE_TASKS ||--o{ BRIDGE_TASK_EVIDENCE : contains
    BRIDGE_TASKS ||--o{ BRIDGE_TASK_REVIEWS : receives
    BRIDGE_CLIENTS ||--o{ BRIDGE_AUDIT_LOGS : records

    BRIDGE_CLIENTS {
        string id PK
        string client_name UK
        string client_role
        boolean is_active
        datetime created_at
    }

    BRIDGE_CLIENT_TOKENS {
        string id PK
        string client_id FK
        string token_hash UK
        string token_prefix
        datetime expires_at
        boolean is_revoked
    }

    BRIDGE_TASKS {
        string id PK
        string task_number UK
        string title
        text description
        string phase
        string status
        string priority
        string created_by_client_id FK
        string assigned_to_client_id FK
        json requirements
        json target_files
        string idempotency_key UK
        integer version
        datetime created_at
        datetime updated_at
    }

    BRIDGE_TASK_EVIDENCE {
        string id PK
        string task_id FK
        string commit_hash
        string branch_name
        json modified_files
        integer tests_passed
        integer tests_failed
        text test_output_summary
        string verification_status
        datetime submitted_at
    }

    BRIDGE_TASK_REVIEWS {
        string id PK
        string task_id FK
        string reviewer_client_id FK
        string verdict
        text review_comments
        json suggested_improvements
        datetime reviewed_at
    }

    BRIDGE_AUDIT_LOGS {
        string id PK
        string client_id FK
        string client_role
        string action
        string resource_type
        string resource_id
        string ip_address
        integer status_code
        integer latency_ms
        datetime timestamp
    }
```

### 4.2 Task State Machine & Concurrency Control

Tasks follow a deterministic state machine. Race conditions and conflicting updates are prevented using **Optimistic Concurrency Control (OCC)** with atomic version increments (`version = version + 1 WHERE version = :expected_version`).

```mermaid
stateDiagram-v2
    [*] --> PROPOSED : ChatGPT submits proposal
    PROPOSED --> REJECTED : Owner rejects proposal
    PROPOSED --> ASSIGNED : Owner/Brain approves & assigns
    ASSIGNED --> IN_PROGRESS : Antigravity claims task
    IN_PROGRESS --> BLOCKED : Antigravity reports blocker / missing prerequisite
    BLOCKED --> IN_PROGRESS : Blocker resolved
    IN_PROGRESS --> PENDING_REVIEW : Antigravity submits commit & test evidence
    PENDING_REVIEW --> CHANGES_REQUESTED : ChatGPT / Owner review requests fixes
    CHANGES_REQUESTED --> IN_PROGRESS : Antigravity resumes remediation
    PENDING_REVIEW --> COMPLETED : Review passed & Owner signs off
    COMPLETED --> [*]
```

### 4.3 Deduplication & Idempotency
- Every task creation and status transition accepts an optional `idempotency_key` (UUID v4).
- If a client experiences a timeout or network disconnect and resends the payload with the identical `idempotency_key`, Creator OS returns the previously recorded result with HTTP `200 OK` rather than generating a duplicate record.

---

## 5. Client Integration Protocols

### 5.1 ChatGPT Integration (Strategic Reviewer)

ChatGPT interfaces with Creator OS via **OpenAPI 3.1 REST Endpoints** (for Custom GPT Actions) and remote **Streamable HTTP / SSE MCP**:

#### Authorized Tools & Endpoints for ChatGPT:
1. `GET /api/v1/bridge/status` (`bridge_get_project_status`)
   - Returns repository HEAD, baseline commit, test inventory count, provider status, active phase, and overall system health.
2. `GET /api/v1/bridge/docs/{doc_name}` (`bridge_read_documentation`)
   - Safely reads whitelisted architecture documents (`ARCHITECTURE.md`, `ROADMAP.md`, `CREATOR_BRIDGE_ARCHITECTURE.md`, `docs/*.md`).
   - Strictly enforces path traversal checks (`path.resolve().is_relative_to(PROJECT_ROOT)`).
3. `GET /api/v1/bridge/checkpoints` (`bridge_get_checkpoints`)
   - Returns verified Git milestone tags, dates, commit hashes, and verification statuses.
4. `GET /api/v1/bridge/tasks` (`bridge_list_tasks`)
   - Queries tasks filtered by status (`PROPOSED`, `ASSIGNED`, `IN_PROGRESS`, `PENDING_REVIEW`, `COMPLETED`).
5. `POST /api/v1/bridge/tasks/propose` (`bridge_submit_proposal`)
   - Submits a structured implementation proposal including title, architectural justification, target files, acceptance criteria, and suggested priority.
   - Initial state: `PROPOSED`.
6. `GET /api/v1/bridge/tasks/{task_id}/evidence` (`bridge_get_task_evidence`)
   - Retrieves full test output summaries, pytest logs, Git diff statistics, and commit SHAs submitted by Antigravity.
7. `POST /api/v1/bridge/tasks/{task_id}/review` (`bridge_submit_review`)
   - Submits a strategic review verdict (`APPROVE`, `REQUEST_CHANGES`, `COMMENT`) with actionable engineering feedback.

---

### 5.2 Antigravity Integration (Implementation Agent)

Antigravity interfaces with Creator OS via **Local Stdio MCP Server** (`python -m backend.app.modules.bridge.mcp_server`) and local REST:

#### Authorized Tools for Antigravity:
1. `bridge_get_assigned_tasks`
   - Queries tasks currently assigned to `antigravity-builder` with status `ASSIGNED` or `CHANGES_REQUESTED`.
2. `bridge_get_task_specification`
   - Fetches complete technical requirements, affected file paths, invariant rules, and expected acceptance tests for a specific task.
3. `bridge_claim_task`
   - Transitions task status from `ASSIGNED` to `IN_PROGRESS` (validates optimistic locking version).
4. `bridge_submit_task_evidence`
   - Submits completed implementation evidence:
     - Exact Git commit hash (`git rev-parse HEAD`).
     - List of modified/created files (`git diff --name-only`).
     - Number of passing/failing tests and test execution duration.
     - Pytest output snippet.
   - Transitions status to `PENDING_REVIEW`.
5. `bridge_report_task_blocker`
   - Transitions status to `BLOCKED` with detailed error traces, environment mismatches, or missing API credentials.
6. `bridge_request_sensitive_approval`
   - Forwards high-risk operations (e.g. database schema migrations, cloud infrastructure deployment) to the Section 20 Approval Center, generating an `ApprovalRequest` record.

---

## 6. End-to-End Data Flow

```mermaid
sequenceDiagram
    autonumber
    actor Owner as Human Owner
    participant CGPT as ChatGPT (Reviewer)
    participant Bridge as Creator OS Bridge
    participant DB as Shared Database
    participant AGY as Antigravity (Builder)
    participant Git as Local Git / Pytest

    Note over CGPT,AGY: Phase A: Strategic Planning & Proposal
    CGPT->>Bridge: GET /api/v1/bridge/status
    Bridge->>DB: Query project state & test inventory
    DB-->>Bridge: Return active commit (d2690b4) & 1044 passing tests
    Bridge-->>CGPT: Project status response

    CGPT->>Bridge: POST /api/v1/bridge/tasks/propose (Task: "Build Bridge Schema")
    Bridge->>DB: Insert BRIDGE_TASKS (Status: PROPOSED, version: 1)
    DB-->>Bridge: Task created (TASK-001)
    Bridge-->>CGPT: Proposal recorded (TASK-001)

    Note over Owner,Bridge: Phase B: Owner Approval & Assignment
    Owner->>Bridge: POST /api/v1/bridge/tasks/TASK-001/assign (Assignee: antigravity-builder)
    Bridge->>DB: Update status to ASSIGNED
    DB-->>Bridge: OK

    Note over AGY,Git: Phase C: Implementation & Evidence Generation
    AGY->>Bridge: call_tool("bridge_get_assigned_tasks")
    Bridge-->>AGY: Return TASK-001 requirements & target files
    AGY->>Bridge: call_tool("bridge_claim_task", task_id="TASK-001")
    Bridge-->>AGY: Status: IN_PROGRESS

    AGY->>Git: Edit source files & execute tests
    Git-->>AGY: 1,044 passed, 0 errors, commit e1f2a3b created
    AGY->>Bridge: call_tool("bridge_submit_task_evidence", commit="e1f2a3b", tests_passed=1044)
    Bridge->>DB: Insert BRIDGE_TASK_EVIDENCE & set status PENDING_REVIEW
    DB-->>Bridge: OK
    Bridge-->>AGY: Evidence recorded successfully

    Note over CGPT,Owner: Phase D: Independent Review & Completion
    CGPT->>Bridge: GET /api/v1/bridge/tasks/TASK-001/evidence
    Bridge-->>CGPT: Return commit e1f2a3b & test logs
    CGPT->>Bridge: POST /api/v1/bridge/tasks/TASK-001/review (Verdict: APPROVE)
    Bridge->>DB: Insert BRIDGE_TASK_REVIEWS
    Owner->>Bridge: POST /api/v1/bridge/tasks/TASK-001/complete
    Bridge->>DB: Update status to COMPLETED
    Bridge-->>Owner: Task TASK-001 finalized
```

---

## 7. Security & Threat Modeling (STRIDE / Defense-in-Depth)

| STRIDE Threat Category | Potential Attack Vector | Bridge Security Mitigation |
| :--- | :--- | :--- |
| **Spoofing** | Rogue client impersonating ChatGPT or Antigravity | Unique client credentials (`cr_bridge_...`) hashed with Argon2id; separate roles; bearer token authorization required on every invocation. |
| **Tampering** | In-flight payload alteration or task race conditions | TLS 1.3 enforced on remote tunnels; optimistic concurrency control (`version` check); SHA-256 evidence hashing. |
| **Repudiation** | Client denies submitting a destructive change or false evidence | Immutable `BRIDGE_AUDIT_LOGS` recording client ID, timestamp, IP, action, payload checksum, and response status. |
| **Information Disclosure** | Leakage of private `.env` secrets, social tokens, or system files | Strict whitelisted API responses; paths validated with `is_relative_to(PROJECT_ROOT)`; credential stripping from all log outputs. |
| **Denial of Service** | Rapid tool invocation flooding server memory or CPU | Token-bucket sliding window rate limiting (60 requests/minute per client); maximum payload body limit (1 MB). |
| **Elevation of Privilege** | ChatGPT or Antigravity attempting shell execution or direct DB edits | Zero shell execution tools in Bridge MCP; no raw SQL endpoints; destructive actions require Owner HMAC sign-off. |

### Strict Operational Boundaries:
- **NO Unrestricted Shell Access:** Bridge MCP exposes only parameterized, strongly typed functions.
- **NO Unrestricted Filesystem Access:** Clients cannot read outside designated whitelisted documentation and artifact directories.
- **NO Direct Database Credentials:** AI clients connect exclusively via FastAPI routes with Pydantic v2 input sanitization.
- **NO Autonomous Deployment or Social Publishing:** Publishing and deployment pipelines remain strictly isolated behind Section 20 cryptographic sign-off.

---

## 8. Failure Modes & Disaster Recovery

| Failure Scenario | Immediate Impact | Automatic Recovery Mechanism |
| :--- | :--- | :--- |
| **Network Disconnect during Evidence Submission** | Antigravity completes test run but fails to deliver report to Creator OS | Client retries with identical `idempotency_key`. Bridge recognizes idempotent retry, stores evidence if missing, and returns existing state without duplication. |
| **Creator OS Process Crash / Restart** | In-flight tasks in memory could be lost | All task transitions are transactional (`db.commit()`). Upon restart, tasks in `IN_PROGRESS` remain intact with timestamp and heartbeat tracking. |
| **Conflicting Concurrent Updates** | ChatGPT and Antigravity attempt simultaneous task mutation | Optimistic Concurrency Control detects version mismatch (`version != current_version`), aborts the stale update, and returns `409 Conflict`. |
| **Client Token Compromise** | Secret token exposed or leaked | Owner executes token revocation endpoint (`POST /api/v1/bridge/admin/revoke-token`). Token immediately flagged `is_revoked = True` and invalidated in cache. |

---

## 9. Acceptance Verification Test Plan

The bridge implementation must pass the following six automated verification tests:

- **TEST A (Project Status Verification):** ChatGPT client requests `/api/v1/bridge/status`; Creator OS returns genuine persisted project status, active commit `d2690b4`, test inventory count (1,044), and unconfigured provider states with 100% truthfulness.
- **TEST B (Task Submission & Retrieval):** ChatGPT client submits task proposal `TASK-001`; Creator OS stores it in `BRIDGE_TASKS`; Antigravity client retrieves the identical task with matching acceptance criteria and target files.
- **TEST C (Evidence Submission):** Antigravity marks task `IN_PROGRESS`, executes local work, and submits real Git commit SHA and pytest logs; Creator OS records `BRIDGE_TASK_EVIDENCE` and transitions status to `PENDING_REVIEW`.
- **TEST D (Strategic Review Verification):** ChatGPT client queries task evidence, verifies commit and test metrics, and submits formal review (`APPROVE`); Creator OS records review in `BRIDGE_TASK_REVIEWS`.
- **TEST E (Security & Revocation Enforcement):** Unauthorized request without token is rejected (`401 Unauthorized`); client with `STRATEGIC_REVIEWER` role attempting `bridge_submit_task_evidence` is denied (`403 Forbidden`); revoked token is immediately rejected.
- **TEST F (Resilience & Idempotency):** Simulating a server restart during task transitions results in zero data loss; duplicate submission with identical `idempotency_key` returns original record without duplicate rows.

---

## 10. Phased Implementation Roadmap

Implementation will proceed strictly in phased sequence only after architecture sign-off:

1. **Stage 1 (Core Schema & Migrations):** Create database tables (`bridge_clients`, `bridge_client_tokens`, `bridge_tasks`, `bridge_task_evidence`, `bridge_task_reviews`, `bridge_audit_logs`) and Alembic/SQLite migration routines.
2. **Stage 2 (Bridge Service & Business Logic):** Implement `BridgeService`, state machine, concurrency locking, and audit logger in `backend/app/modules/bridge/`.
3. **Stage 3 (REST API & RBAC Security Gateway):** Implement endpoints in `backend/app/api/v1/endpoints/bridge.py` with OpenAPI 3.1 documentation and rate limiting.
4. **Stage 4 (Local Stdio MCP Server):** Implement lightweight JSON-RPC 2.0 stdio MCP server for Antigravity in `backend/app/modules/bridge/mcp_server.py`.
5. **Stage 5 (Streamable HTTP / SSE MCP Server):** Implement remote MCP transport for ChatGPT connectivity.
6. **Stage 6 (Acceptance Verification Suite):** Implement and execute `scripts/verify_creator_bridge_acceptance.py` demonstrating Tests A through F.
