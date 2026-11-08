# CREATOR OS — Architecture Decision Records (ADR) Summary

This document summarizes the architectural decisions adopted for CREATOR OS. Full records are stored in `docs/decisions/`.

| ADR ID | Title | Status | Date | Decision Summary |
| :--- | :--- | :--- | :--- | :--- |
| **ADR-001** | Modular Monolith Architecture | ACCEPTED | 2026-11-08 | Use a FastAPI modular monolith with independent worker processes rather than dozens of microservices. |
| **ADR-002** | Creator Brain Core Application Plane | ACCEPTED | 2026-11-08 | Build our own central Handler (`creator_brain`) for intent, planning, tool allowlisting, memory, and model routing. Connect external AI models through replaceable adapters. |
| **ADR-003** | Durable Workflow Engine with Temporal | ACCEPTED | 2026-11-08 | Use Temporal for long-running workflows (transcription, rendering, publishing) to guarantee checkpoint recovery and resilience against PC disconnects. |
| **ADR-004** | Cryptographic Immutable Approval Gateway | ACCEPTED | 2026-11-08 | Enforce publishing approvals in backend logic bound to SHA-256 of media, metadata hashes, destination accounts, and schedules. Edits invalidate approval. AI agents cannot self-approve. |
| **ADR-005** | Tamil Unicode Font Bundling & Shaping | ACCEPTED | 2026-11-08 | Bundle `Noto Sans Tamil` with OFL license. Use FFmpeg with `libharfbuzz` and `libass` to ensure correct complex Tamil script shaping and subtitle rendering across all platforms. |
| **ADR-006** | Publishing Fallback & Manual Mode | ACCEPTED | 2026-11-08 | Never block video generation or manual export when social APIs are ineligible or unconfigured. Manual export creates a full standalone ZIP package. |
| **ADR-007** | Dual-Database Compatibility Strategy | ACCEPTED | 2026-11-08 | Use SQLAlchemy 2.0 with standard SQL types and Alembic so the system connects to PostgreSQL in production/staging while running seamlessly on SQLite for local zero-dependency testing. |
| **ADR-008** | Resumable Chunked Ingestion & Safe FFprobe | ACCEPTED | 2026-11-08 | Chunked upload with SHA-256 validation, safe subprocess argument arrays without shell concatenation, and HTTP 206 Partial Content Range streaming. |
