# CREATOR OS — Next Session Handoff

> **Mandatory Resumption Protocol:**
> When starting a new session or resuming context:
> 1. Read `docs/NEXT_SESSION_HANDOFF.md`, `docs/PROJECT_STATE.md`, and `docs/ROADMAP.md`.
> 2. Inspect `git status` and verify all tests pass.
> 3. Never repeat completed stages merely because conversation history reset.

## Current Milestone & Progress
- **Current Stage:** Stage 0 Complete -> Implementing Stage 1.
- **Stage 0 Completed:**
  - Workspace and dependencies audited.
  - MinGit, pnpm, FFmpeg 9.0.2 with HarfBuzz, and Temporal CLI installed and operational.
  - Python environment validated (FastAPI, SQLAlchemy, Pydantic, temporalio, psycopg).
  - All architecture documentation, ADRs, requirement traceability matrix, and test inventories created.
  - Monorepo structure and config files established.

## Exact Next Three Actions
1. **Implement Backend Core & Creator Brain Skeleton (Stage 1):**
   - Create `backend/pyproject.toml`, `backend/requirements.txt`, and FastAPI application in `backend/app/main.py`.
   - Implement Creator Brain module boundaries: `intent.py`, `planner.py`, `provider_registry.py`, `tool_registry.py`, `policy.py`, `memory.py`, and `traces.py`.
   - Setup SQLAlchemy models and database session for project and session persistence.
2. **Implement Frontend Web Shell (Stage 1):**
   - Setup Next.js workspace in `apps/web/` with shared navigation covering all 15 screens.
   - Build truthful Creator Brain Command Center displaying real connection and `NOT_CONFIGURED` status.
3. **Execute Stage 1 Automated Tests & Verification:**
   - Run backend test suite for Creator Brain schemas, intent routing, and project persistence.
   - Verify health and version API endpoints.
