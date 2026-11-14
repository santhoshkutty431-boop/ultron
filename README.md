# ULTRON

> Universal Personal AI Assistant & Professional Bilingual AI Entertainment Production Platform.

**ULTRON** is an owner-controlled personal AI assistant and entertainment studio. It acts as the single central head, operating through a modular **Skills Subsystem** for domain expertise and the **Universal Connectors Hub** for tool discovery, credential isolation, and authorized execution.

---

## Core System Invariants

1. **Single Central Head (ULTRON Core):** ULTRON Core owns user objective, policy, task state, approval authority, and stopping conditions. The LLM is a replaceable reasoning engine.
2. **Skills Supply Expertise, Connectors Supply Tools:** Skills provide task-specific knowledge and instructions (`SKILL.md`); the Universal Connectors Hub provides tool discovery, input schemas, credentials, and execution security. Skills cannot execute arbitrary scripts or grant themselves permissions.
3. **Mandatory Human-in-the-Loop Governance (Section 20):** Destructive actions, financial transactions, and public social publishing strictly require explicit, unrevoked human owner approval.
4. **On-Demand Context Efficiency:** Skill instructions load on demand only when selected by ULTRON Core. Context budgets are enforced strictly without silent truncation.
5. **Durable Orchestration:** Cloud-authoritative workflow states with Temporal and SQLite/PostgreSQL recovery across PC disconnects.

---

## 10 Logical Monorepo Categories

The repository is organized into ten distinct architectural zones:

| Category | Primary Paths | Purpose |
| :--- | :--- | :--- |
| **1. Application Source Code** | `apps/web/`, `backend/app/` | Frontend Next.js client and FastAPI web application. |
| **2. Backend Services & APIs** | `backend/app/api/`, `backend/app/modules/` | Domain services: Skills, Connectors, Creator Brain, Story Universe, Audio/Video, Social, Approval. |
| **3. Shared Packages & Libraries** | `packages/skills/`, `packages/shared-types/`, `packages/pc-agent/`, `packages/fonts/` | Shared TypeScript types, 51 foundational ULTRON skills, PC companion agent, and typography assets. |
| **4. Worker Processes** | `workers/` | Temporal workflow activities, background video rendering, and audio transcription workers. |
| **5. Deployment & Infrastructure** | `deploy/`, `docker/`, `docker-compose*.yml` | Docker containers, Nginx reverse proxy configurations, and deployment manifests. |
| **6. Documentation & Architecture** | `docs/` | Architectural blueprints, security audit reports, OpenAPI specifications, and stage verification reports. |
| **7. Development & Maintenance Scripts**| `scripts/` | Operational setup, operator MCP daemon, bridge tunnels, security audits, and scratch utilities (`scripts/scratch/`). |
| **8. Tests & Test Fixtures** | `backend/tests/`, `tests/` | Comprehensive automated test suites (50+ pytest regression and acceptance tests). |
| **9. Persistent Application Data** | `creator_os.db`, `storage/` | SQLite/PostgreSQL durable relational state, project media, and generated screenplays. |
| **10. Temporary Runtime & Caches** | `.runtime/`, `logs/`, `local_storage/` | Ephemeral test artifacts, runtime logs, ffmpeg render scratch buffers, and temporary caches (gitignored). |

---

## ULTRON Skills Subsystem

Located in `packages/skills/` and managed by `backend/app/modules/skills/`.

### 51 Foundational Skills across 8 Categories

- **Computer Operation (6):** `computer-control`, `file-management`, `application-management`, `terminal-operations`, `system-monitoring`, `browser-automation`
- **Research & Knowledge (6):** `web-research`, `deep-research`, `fact-checking`, `document-analysis`, `knowledge-extraction`, `summarization`
- **Coding & Development (8):** `code-generation`, `code-understanding`, `debugging`, `project-architecture`, `testing`, `git-version-control`, `api-integration`, `database-operations`
- **Writing & Communication (6):** `content-writing`, `grammar-correction`, `email-management`, `translation`, `message-writing`, `conversation-management`
- **Productivity & Automation (6):** `task-management`, `calendar-management`, `reminder-management`, `workflow-automation`, `report-generation`, `planning`
- **Data Analysis (5):** `data-analysis`, `data-cleaning`, `statistical-analysis`, `data-visualization`, `spreadsheet-operations`
- **Troubleshooting & Maintenance (6):** `error-diagnosis`, `performance-optimization`, `system-configuration`, `network-troubleshooting`, `software-installation`, `log-analysis`
- **Creative Production (8):** `story-writing`, `screenplay-writing`, `video-production`, `video-editing`, `audio-production`, `subtitle-generation`, `image-generation`, `social-media-content`

### Two-Stage Cognitive Pipeline

```
[ User Request ]
       │
       ▼
[ Stage 1: Intent Assessment & Triviality Check ] ──(Trivial)──> [ Direct Response ]
       │
       ▼ (Non-Trivial / Operational)
[ Stage 2: Skill Candidate Search (Metadata-Only) ]
       │
       ▼
[ Skill Selection & On-Demand SKILL.md Loading ]
       │
       ▼
[ Bounded Context Assembly (Strict Token & Count Budget) ]
       │
       ▼
[ Dynamic Tool Discovery (Universal Connectors Hub) ]
       │
       ▼
[ Risk Classification & Section 20 Human Approval Check ]
       │
       ▼
[ Execution via Gateway / Task Completion ]
```

---

## API Quick Reference

### Skills API (`/api/v1/skills`)

- `GET /api/v1/skills` — List compact metadata for all discovered skills.
- `GET /api/v1/skills/status` — Return diagnostic health, category counts, and issues.
- `POST /api/v1/skills/search` — Search skills using keyword and metadata relevance.
- `GET /api/v1/skills/{name}` — Retrieve metadata and on-demand instruction body (`SKILL.md`).
- `POST /api/v1/skills/{name}/toggle` — Enable or disable a skill.
- `POST /api/v1/skills/refresh` — Hot reload skills from disk and invalidate loader caches.
- `POST /api/v1/skills/build-context` — Build bounded context enforcing token and count budgets.
- `POST /api/v1/skills/evaluate-plan` — Execute the end-to-end two-stage cognitive pipeline.

### Connectors Hub API (`/api/v1/connectors`)

- `GET /api/v1/connectors` — List registered connectors (MCP, OpenAPI, Custom HTTP, Webhook, Local).
- `POST /api/v1/connectors` — Register a new connector.
- `GET /api/v1/connectors/capabilities` — Search authorized tools and schemas.
- `POST /api/v1/connectors/execute` — Execute a connected tool through the secure execution gateway.

---

## Quick Start

### 1. Prerequisites
- Python 3.12+
- Node.js LTS (v20+) & pnpm (v10+)
- FFmpeg 9.0.2+ & FFprobe

### 2. Backend Setup
```powershell
# Set up Python environment
python -m pip install -r backend/requirements.txt

# Run backend API server
python -m uvicorn backend.app.main:app --reload --port 8000
```

### 3. Frontend Setup
```powershell
# Install dependencies & run development server
pnpm install
pnpm --filter web dev
```

### 4. Running Verification Test Suites
```powershell
# Run ULTRON Skills System Acceptance Suite (17 tests)
python -m pytest -o pythonpath=. -v backend/tests/test_ultron_skills_system.py

# Run Complete Regression Suite (50 tests total)
python -m pytest -o pythonpath=. -v backend/tests/test_ultron_skills_system.py backend/tests/test_universal_connectors_hub.py backend/tests/test_master_autopilot_mission.py backend/tests/test_priority3_continuity_social_autopilot.py
```
