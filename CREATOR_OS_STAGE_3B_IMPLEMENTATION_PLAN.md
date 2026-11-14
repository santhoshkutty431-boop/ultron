# CREATOR OS — STAGE 3B READINESS & IMPLEMENTATION PLAN

**Baseline Branch:** `feature/creator-os-stage-3a`  
**Baseline Commit:** `0817d62b80b516fd1742155fdf81121278367c56`  
**Audit Date:** 2026-11-12  
**Mode:** Read-Only Discovery, Architecture Evaluation & Stage 3B Implementation Planning (No code modified, no packages installed, no production workflows started)

---

## Executive Summary

Stage 3A verified a genuine live Antigravity IDE connection to CREATOR OS via the single unified `creator-os-operator` stdio MCP server (`23` registered tools: `12` Bridge + `11` read-only Operator). However, an end-to-end inspection of every media, AI, rendering, workflow, approval, and storage subsystem shows that **CREATOR OS is not yet ready for autonomous creator production operations without Stage 3B upgrades**.

Specifically:
1. **Local FFmpeg 9.0.2 + HarfBuzz rendering, FFprobe inspection, heuristic highlight scoring, EDL modeling, ZIP manual export packaging, SQLite/PostgreSQL hot backups, and Section 20 HMAC Owner Approval already work cleanly.**
2. **Temporal durable workflows are implemented as worker definitions (`workers/`), but completely disconnected from FastAPI and MCP (`0` `temporalio.client.Client` call sites in `backend/`).** All long-running routes (`POST /render/start/{edl_id}`, `POST /transcripts/transcribe/{media_id}`, `POST /media/upload/complete/{session_id}`, `POST /creative/production/start-animation`) execute synchronously inside HTTP handlers, while the Temporal server and worker are `STOPPED`.
3. **All external AI providers (text, transcription, image, video, speech) and local Whisper (`faster-whisper` / `whisper` CLI / `ctranslate2`) are `NOT_CONFIGURED` / not installed.** Worse, `LocalWhisperTranscriptionAdapter` only checks for a `whisper` CLI binary and does not yet support Python `faster-whisper`.
4. **Several concrete defects block production reliability**, including nonexistent `settings.STORAGE_LOCAL_ROOT` calls in animation modules, `RenderJob` / `ProductionJob` lacking Temporal workflow/heartbeat columns, `Bridge` status queries checking `"PENDING"` instead of `"AWAITING_REVIEW"`, stale `total_tests: 1063` regex fallback vs `1095` collected tests, missing SQLite WAL/`busy_timeout` for multi-process worker + MCP writes, and `ProjectService` / `EDLService` logic trapped inside FastAPI endpoints.

This document provides the complete, evidence-grounded Stage 3B blueprint across Parts 1–7 to turn CREATOR OS into a genuine, safe, Temporal-backed production system operated through the single existing `creator-os-operator` MCP server.

---

## 1. Architecture Review & Capability Audit (Part 1)

### 1.1 Observed Runtime & Repository State

- **Git & Cleanliness:** Branch `feature/creator-os-stage-3a`, HEAD `0817d62b80b516fd1742155fdf81121278367c56`. Untracked Stage 3A verification artifact present ([CREATOR_OS_STAGE_3A_IDE_CONNECTION_VERIFICATION.md](file:///c:/Users/Admin/Music/creator%20v1/CREATOR_OS_STAGE_3A_IDE_CONNECTION_VERIFICATION.md)); tracked files clean.
- **Configuration & Database:** No `.env` file present (`backend/app/core/config.py` defaults apply). Active engine is SQLite ([creator_os.db](file:///c:/Users/Admin/Music/creator%20v1/creator_os.db)), though PostgreSQL 15 is listening on `127.0.0.1:5432`.
- **Service State (Observed Live via `creator-os-operator` MCP):**
  - `creator-os-operator` stdio MCP server: **LIVE (`23` tools)**
  - `backend_api` (`:8000`): **STOPPED**
  - `frontend_web` (`:3000`): **STOPPED**
  - `temporal_grpc` (`:7233`) & `temporal_ui` (`:8233`): **STOPPED** (`temporal` CLI installed)
  - `redis` (`:6379`): **STOPPED**
  - `ffmpeg` / `ffprobe` (`9.0.2` with HarfBuzz): **AVAILABLE**
- **Test Suite Baseline:** `pytest --collect-only -q backend/tests` collects **`1095` unique tests** (`pytest.ini`).

### 1.2 Subsystem Audit: Working vs Needs Changes vs Not Configured

| Subsystem | Key Files Inspected | Status | Evidence & Exact Findings |
| :--- | :--- | :--- | :--- |
| **`ProjectService`** | [backend/app/modules/projects/service.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/projects/service.py)<br>[backend/app/api/v1/endpoints/projects.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/api/v1/endpoints/projects.py) | **Needs Changes** | `ProjectService` only implements `list_projects_summary()`. `create_project` and `get_project` live inside HTTP routes in `projects.py`, duplicating logic instead of exposing shared service methods for REST and MCP. |
| **Media Ingestion** | [backend/app/api/v1/endpoints/media.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/api/v1/endpoints/media.py)<br>[workers/workflows/media_ingestion.py](file:///c:/Users/Admin/Music/creator%20v1/workers/workflows/media_ingestion.py)<br>[workers/activities/media_activities.py](file:///c:/Users/Admin/Music/creator%20v1/workers/activities/media_activities.py) | **Needs Changes** | Chunked HTTP upload (`/upload/init`, `/upload/chunk`, `/upload/complete`) works synchronously inside FastAPI. **Missing:** safe local-PC file import from allowlisted folders; `complete_upload_session` does not enqueue `MediaIngestionWorkflow`; `media_activities.py` computes audio/proxy/waveform on disk but never persists `MediaAsset` rows or updates job progress in DB; `async def` activities call blocking `subprocess`/`open()` inside the event loop. |
| **Local Storage** | [backend/app/modules/media/storage.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/media/storage.py)<br>[backend/app/core/config.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/core/config.py) | **Working** (Caller bug elsewhere) | `LocalStorageDriver` safely resolves paths within `settings.LOCAL_STORAGE_DIR` (`storage/`), prevents directory traversal (`StorageSecurityError`), and streams files reliably. `S3StorageDriver` fails honestly as unconfigured. |
| **FFprobe** | [backend/app/modules/media/ffprobe.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/media/ffprobe.py) | **Working** | `FFprobeExtractor` executes argument-array `ffprobe` safely with 20s timeout, Windows fallback paths, rotation/aspect-ratio parsing, and typed exceptions (`FFprobeTimeoutError`, `CorruptMediaFileError`). |
| **Transcription Adapters** | [backend/app/modules/transcription/service.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/transcription/service.py)<br>[backend/app/modules/transcription/adapters/local_whisper.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/transcription/adapters/local_whisper.py)<br>[backend/app/api/v1/endpoints/transcripts.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/api/v1/endpoints/transcripts.py)<br>[backend/app/modules/transcription/whisper_adapter.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/transcription/whisper_adapter.py) | **Not Configured & Needs Changes** | `OPENAI_API_KEY`, `GROQ_API_KEY`, and `TRANSCRIPTION_API_KEY` are unset. Neither `faster-whisper`, `ctranslate2`, `torch`, nor `whisper` CLI is installed (`local_whisper_configured: false`). `LocalWhisperTranscriptionAdapter` only checks `shutil.which("whisper")` CLI (no `faster-whisper` Python runtime, defaults to `"base"`, lacks `--word_timestamps True`). `POST /transcripts/transcribe/{media_id}` runs synchronously in HTTP with no Temporal workflow. Redundant `whisper_adapter.py` overlaps `local_whisper.py`. |
| **Highlight Generation** | [backend/app/modules/highlights/engine.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/highlights/engine.py)<br>[backend/app/modules/analysis/scene_detector.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/analysis/scene_detector.py)<br>[backend/app/api/v1/endpoints/highlights.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/api/v1/endpoints/highlights.py) | **Working Core / Needs Service & Workflow** | `HighlightScoringEngine` + `SceneDetector` operate completely offline without external LLM API keys (5 deterministic heuristics + FFmpeg scene cuts + clip deduplication). Needs extraction from `endpoints/highlights.py` into a shared `HighlightService` and Temporal execution for longer videos (`SceneDetector` has fixed 60s timeout). |
| **EDL Creation** | [backend/app/api/v1/endpoints/edl.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/api/v1/endpoints/edl.py)<br>[backend/app/db/models.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/db/models.py#L358-L414) | **Working Model & Routes / Needs Service Extraction** | Full `EditDecisionList` schema and endpoints exist (timebounds, 9:16 crop, ASS font `Noto Sans Tamil`, word highlight, audio normalization/ducking). Business logic resides inside `edl.py` routes; must move to a shared `EDLService`. |
| **Rendering Pipeline** | [backend/app/modules/rendering/ffmpeg_renderer.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/rendering/ffmpeg_renderer.py)<br>[backend/app/modules/rendering/subtitles.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/rendering/subtitles.py)<br>[backend/app/modules/rendering/aspect_ratio.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/rendering/aspect_ratio.py)<br>[backend/app/modules/rendering/audio.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/rendering/audio.py)<br>[backend/app/modules/rendering/qa_verifier.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/rendering/qa_verifier.py)<br>[backend/app/modules/rendering/version_manager.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/rendering/version_manager.py)<br>[backend/app/api/v1/endpoints/render.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/api/v1/endpoints/render.py) | **Working Engine / Critical Endpoint Defect** | Core engine (`FFmpegRenderer`, `SubtitleGenerator` with bundled `packages/fonts/NotoSansTamil.ttf`, `AudioProcessor`, `RenderQAVerifier` full-decode + `blackdetect`, immutable `VersionManager`) is solid. **Defect:** `POST /api/v1/render/start/{edl_id}` (`render.py:56-105`) executes `prepare_render_subtitles_activity` and `execute_ffmpeg_render_activity` **synchronously inside FastAPI** while falsely returning `202_ACCEPTED`, bypassing Temporal completely. |
| **`RenderJobService`** | [backend/app/modules/rendering/job_service.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/rendering/job_service.py) | **Needs Changes** | Currently read-only (`list_jobs`, `get_render_overview`). Lacks shared `enqueue_render_job`, `get_job_details`, and `verify_version_qa` methods needed by REST and MCP. |
| **Animation Production** | [backend/app/modules/animation/production_engine.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/animation/production_engine.py)<br>[backend/app/modules/production_manager/autonomous_manager.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/production_manager/autonomous_manager.py)<br>[backend/app/api/v1/endpoints/creative.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/api/v1/endpoints/creative.py) | **Not Configured (Cloud) / Crashing Bug (Local)** | `TEXT_MODEL_API_KEY`, `IMAGE_PROVIDER_API_KEY`, `VIDEO_PROVIDER_API_KEY`, `SPEECH_PROVIDER_API_KEY` (and `edge-tts`/`ollama`) are **not configured**. Local PIL 2D vector drawing + FFmpeg zoompan/sine-wave pipeline works conceptually, **but** both `production_engine.py:35` and `autonomous_manager.py:69` crash on `settings.STORAGE_LOCAL_ROOT` (nonexistent on `Settings`), `production_engine.py:164` hardcodes `"ffmpeg"` without path fallback, and `creative.py:318` runs synchronously inside HTTP. |
| **Temporal Workflows & Workers** | [workers/worker.py](file:///c:/Users/Admin/Music/creator%20v1/workers/worker.py)<br>[workers/workflows/](file:///c:/Users/Admin/Music/creator%20v1/workers/workflows)<br>[workers/activities/](file:///c:/Users/Admin/Music/creator%20v1/workers/activities) | **Stopped & Disconnected** | Worker defines `MediaIngestionWorkflow`, `ClipRenderingWorkflow`, `SocialPublishingWorkflow`, and 10 activities on queue `creator-os-tasks`. **Gaps:** Temporal server and worker are stopped; **zero** code in `backend/` connects to `temporalio.client.Client`; no workflows exist for transcription, highlights, animation, or export packaging; `RenderJob`/`ProductionJob` omit workflow/run/heartbeat columns; `media_activities.py` runs blocking I/O inside `async def` activities. |
| **Approval Center** | [backend/app/modules/approval/service.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/approval/service.py)<br>[backend/app/modules/approval/security.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/approval/security.py)<br>[backend/app/api/v1/endpoints/approval.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/api/v1/endpoints/approval.py) | **Working / Needs Bridge Alignment** | Section 20 HMAC-SHA256 `OWNER`-only approval, bitstream hash checks, replay nonces, expiry, and `export_manual_package()` ZIP generation (`final.mp4`, `thumbnail.jpg`, `captions.srt`, `metadata.json`, `PUBLISHING_CHECKLIST.md`) work cleanly. **Gaps:** `export_manual_package()` requires `approval_id` first and flips `AWAITING_REVIEW` -> `EXPORT_READY` without HMAC review distinction; `render_activities.py` silently catches approval creation failures; `CreatorBridgeService` queries `"PENDING"` instead of `"AWAITING_REVIEW"`; `bridge_propose_approval` does not create `ApprovalRequest` rows. |
| **Backup Management** | [backend/app/core/backup.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/core/backup.py) | **Working** | Hot SQLite backups (`sqlite3.backup`), SHA-256 verification, PITR audit inspection, and Git baseline bundle tracking work reliably. Note: `pg_dump`/`psql` binaries are absent on Windows PATH (falls back to manifest + PITR audit). |
| **Existing 23 MCP Tools** | [backend/app/modules/bridge/mcp_adapter.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/bridge/mcp_adapter.py)<br>[backend/app/modules/bridge/service.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/bridge/service.py)<br>[backend/app/modules/bridge/documentation.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/bridge/documentation.py) | **Working (Minor Defects)** | All 23 tools verified live inside Antigravity IDE (`12 bridge_*`, `11 operator_*`), scoped via `OPERATOR` bearer token in `~/.creator_os/operator_token`. **Defects:** (1) `service.py:418` regex misses `**Total Unique Node IDs:** 1095`, reporting stale `1063`; (2) `service.py:439` queries `ApprovalRequest.status == "PENDING"` instead of `AWAITING_REVIEW`; (3) `OPERATOR` default scopes lack write/execution scopes (`operator:*:write`). |

---

## 2. Missing Operator Capabilities & MCP Additions (Part 2)

**Architectural Rule:** Preserve the single `creator-os-operator` MCP server in [mcp_adapter.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/bridge/mcp_adapter.py) and official `mcp==2.3.0` stdio transport. All MCP tools, REST endpoints, and Temporal workflows must invoke shared service classes (`ProjectService`, `MediaIngestionService`, `TranscriptionService`, `HighlightService`, `EDLService`, `RenderJobService`, `AnimationPrepService`, `ApprovalService`, `TemporalWorkflowService`) with unified RBAC, validation, and `BridgeAuditLog` auditing.

### 2.1 Reuse & Enhance Existing Tools (No Duplication)

Do **not** create duplicate listing or bridge-coordination tools. Reuse and minimally enhance these existing `creator-os-operator` tools:

1. **Listing projects** -> Keep **`operator_list_creator_projects`**. Enhance with optional `project_id` parameter (returns single project details + settings + media/EDL/transcript counts when provided).
2. **Scanning approved media folders** -> Keep **`operator_list_allowed_media`**. Add optional `media_only: bool = True` filter (defaults to filtering video/audio extensions only when scanning noisy folders like `C:\Users\Admin\Videos\Captures` while preserving `ALLOWED_MEDIA_EXTENSIONS` enforcement).
3. **Listing and monitoring render jobs / workflows** -> Keep **`operator_list_render_jobs`** and **`operator_get_workflow_status`**. Add optional `job_id`, `workflow_id`, and `project_id` filters so Antigravity can monitor Temporal `ProductionJob` / `RenderJob` / heartbeat progress live without creating redundant polling tools.
4. **Requesting operational vs content approval** -> Preserve **`bridge_propose_approval`** for Bridge operational/security/task approval proposals, while adding **`operator_submit_for_approval`** strictly for binding rendered `RenderVersion` artifacts into the Stage 6 Content Approval Center (`ApprovalRequest`).

### 2.2 Planned New MCP Tools on `creator-os-operator`

Adding **`10`** focused, non-duplicative tools expands `creator-os-operator` cleanly from `23` to `33` tools:

| Tool Name | Required Scope | Shared Backend Service Method | Parameters & Behavior |
| :--- | :--- | :--- | :--- |
| `operator_create_project` | `operator:projects:write` | `ProjectService.create_project()` | Creates `Project` + `ProjectSettings` (`name`, `project_type`, `language="ta-en"`, `target_duration_seconds=45`, `target_aspect_ratio="9:16"`, `burned_captions=True`, `description`). Resolves owner from bound bridge client / single local owner cleanly. |
| `operator_import_local_media` | `operator:media:write` | `MediaIngestionService.import_local_file()` | Validates source path against `SafeMediaDirectoryRegistry` allowlist (strictly blocks traversal, hidden files, unapproved extensions, >10 GB default cap), streams copy to `LocalStorageDriver` (`projects/{project_id}/media/{sha[:16]}_{name}`), computes authoritative SHA-256, extracts FFprobe metadata, creates `SourceMedia`, and starts Temporal `MediaIngestionWorkflow` (`require_temporal=True` by default). |
| `operator_transcribe_media` | `operator:transcription:write` | `TranscriptionService.enqueue_transcription()` | Validates `SourceMedia`, verifies configured provider (`LocalWhisperTranscriptionAdapter` / `faster-whisper` preflight), creates `ProductionJob` (`MEDIA_TRANSCRIPTION`), and starts Temporal `MediaTranscriptionWorkflow` (`media_id`, `language`, `model_size="small"`, `word_timestamps=True`, `prompt`). Fails honestly (`NOT_CONFIGURED` / `TEMPORAL_STOPPED`) if prerequisites are absent. |
| `operator_generate_highlights` | `operator:highlights:write` | `HighlightService.enqueue_or_generate()` | Requires existing `Transcript`. Dispatches Temporal `HighlightGenerationWorkflow` (creates `ProductionJob` `HIGHLIGHT_GENERATION`), runs `SceneDetector` + `HighlightScoringEngine`, deduplicates candidates, and persists `HighlightCandidate` rows. |
| `operator_create_edl` | `operator:edl:write` | `EDLService.create_edl()` | Creates/updates `EditDecisionList` either from a `highlight_candidate_id` or explicit `start_time`/`end_time`, `target_aspect_ratio`, `target_resolution`, crop overrides, `Noto Sans Tamil` subtitle styling (`subtitle_enabled=True`, `subtitle_word_highlight=True`), and audio loudness/ducking flags. |
| `operator_start_render` | `operator:render:write` | `RenderJobService.enqueue_render()` | Verifies EDL ownership and `TEMPORAL_SERVER == UP`, allocates monotonic `next_version`, creates `RenderJob` (`QUEUED`), and starts Temporal `ClipRenderingWorkflow` returning `job_id`, `workflow_id`, `run_id`. Never runs FFmpeg inline. |
| `operator_check_render_qa` | `operator:render:read` | `RenderJobService.verify_render_version_qa()` | Inspects existing `RenderVersion` QA metadata and/or executes read-only `RenderQAVerifier` (SHA-256, FFprobe specs, full FFmpeg null bitstream decode, `blackdetect`) against the stored MP4 and returns structured pass/fail metrics. |
| `operator_prepare_animation` | `operator:animation:write` | `AnimationPrepService.prepare_production()` | Fixes `LOCAL_STORAGE_DIR`, creates `StoryUniverse`, `CharacterBible`, `ContentConcept`, `Script`, `Storyboard`, and local 2D PIL `AnimationAsset` frames (`DRY_RUN` / `PREP_ONLY` or enqueues `AnimationProductionWorkflow` on Temporal for local 2D scene compilation). Explicitly reports `NOT_CONFIGURED` for cloud TTS/image/video rather than mocking them. |
| `operator_prepare_export_package` | `operator:approval:write` | `ApprovalService.export_manual_package()` | Creates/refreshes a local `PublishingPackage` ZIP (`final.mp4`, `thumbnail.jpg`, `captions.srt`, `metadata.json`, `PUBLISHING_CHECKLIST.md`) with SHA-256 checksum inside `storage/projects/{project_id}/exports/` via Temporal `ExportPackageWorkflow` (or fast local packaging). Does **not** mark approved for API publishing or touch external social APIs. |
| `operator_submit_for_approval` | `operator:approval:write` | `ApprovalService.create_approval_request()` | Binds an immutable `RenderVersion` + bitstream `media_sha256` + metadata into Stage 6 `ApprovalRequest` (`status="AWAITING_REVIEW"`, `publishing_mode="MANUAL_EXPORT"`, `publication_verification_status="NONE"`) + `BridgeAuditLog`. Strictly cannot call `ApprovalService.approve()` or trigger social upload. |

*(Plus shared `execute_operator_write(...)` helper inside [mcp_adapter.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/bridge/mcp_adapter.py) enforcing bearer auth, scope check, `BridgeAuditLog`, correlation IDs, and secret sanitization.)*

---

## 3. Temporal Durable Workflow Architecture (Part 3)

### 3.1 Core Guarantees & Non-Negotiable Rules

1. **No Long Synchronous Work in HTTP or MCP Handlers:** FastAPI endpoints (`media.py`, `transcripts.py`, `highlights.py`, `render.py`, `creative.py`) and Stage 3B MCP write tools must return `202 Accepted` / `QUEUED` immediately after DB validation and Temporal workflow start, **never** running `ffmpeg`, `ffprobe` full-file scans, `SceneDetector`, or `faster-whisper` synchronously in request threads.
2. **Honest Rejection When Temporal Is Stopped (Zero Faking):** Introduce `TemporalWorkflowService` (`backend/app/modules/workflows/client.py`) wrapping `temporalio.client.Client.connect(settings.TEMPORAL_ADDRESS, namespace=settings.TEMPORAL_NAMESPACE)`:
   - Before starting any durable job, check live connectivity (`probe_temporal_server` + gRPC `Client.connect`).
   - If Temporal server is unreachable (or no worker is polling `creator-os-tasks`), **reject explicitly** with a structured, actionable error (`TEMPORAL_UNAVAILABLE`: start Temporal + worker via `python scripts/creator_os_dev.py start --with-temporal`).
   - Optional internal unit-test injection only when `APP_ENV == "testing"` — **never** auto-fallback to fake in-request execution in `development` or `production`.
3. **Database Concurrency Prerequisite:** Configure SQLite `WAL` mode (`PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=5000;`) via SQLAlchemy `connect` event listener in [backend/app/db/session.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/db/session.py) so `workers/worker.py`, `uvicorn`, and `creator-os-operator` stdio do not hit `sqlite3.OperationalError: database is locked`. Document switching `DATABASE_URL` in `.env` to the already-running PostgreSQL 15 instance (`:5432`) for heavier multi-worker concurrency.

### 3.2 Workflow Topology (`task_queue = "creator-os-tasks"`)

| Workflow Name | Deterministic Workflow ID | Activities & Heartbeats | Timeouts & RetryPolicy | Persisted Progress (`ProductionJob` / `RenderJob`) |
| :--- | :--- | :--- | :--- | :--- |
| `MediaIngestionWorkflow` | `ingest-{project_id}-{media_id}` | 1. `validate_media_checksum_activity` (chunked SHA-256)<br>2. `extract_ffprobe_metadata_activity`<br>3. `extract_audio_stream_activity` -> persists `MediaAsset(AUDIO_TRACK)`<br>4. `generate_proxy_video_activity` -> persists `MediaAsset(PROXY_VIDEO)`<br>5. `generate_waveform_data_activity` -> persists `MediaAsset(WAVEFORM)` | `start_to_close`: 2–10m<br>`heartbeat_timeout`: 30s<br>`maximum_attempts`: 3 (non-retryable on `CorruptMediaFileError` / checksum mismatch) | Updates `ProductionJob` (`MEDIA_INGESTION`): `CHECKSUM` (15%) -> `FFPROBE` (30%) -> `EXTRACT_AUDIO` (55%) -> `PROXY_VIDEO` (80%) -> `WAVEFORM` (95%) -> `COMPLETED` (100%). |
| `MediaTranscriptionWorkflow` | `transcribe-{media_id}-{lang}-{model}` | 1. `prepare_transcription_audio_activity` (uses extracted audio or extracts 16kHz mono PCM WAV via FFmpeg)<br>2. `run_local_whisper_activity` (periodically calls `activity.heartbeat(f"segment {idx} @ {end}s")` per Whisper segment + persists DB progress)<br>3. `persist_transcript_activity` (idempotent save of `Transcript`, `TranscriptSegment`, `TranscriptWord`) | `start_to_close`: 30m<br>`heartbeat_timeout`: 60s<br>`maximum_attempts`: 2 (non-retryable on `TranscriptionNotConfiguredError` / `FileNotFoundError`) | Updates `ProductionJob` (`MEDIA_TRANSCRIPTION`): `PREPARE_AUDIO` (15%) -> `WHISPER_INFERENCE` (25–85% updated every N segments) -> `PERSIST_TRANSCRIPT` (95%) -> `COMPLETED` (100%). |
| `HighlightGenerationWorkflow` | `highlights-{media_id}-{transcript_id[:8]}` | 1. `detect_scenes_activity` (FFmpeg scene cut detection with progress heartbeats)<br>2. `score_and_persist_highlights_activity` (`HighlightScoringEngine` + `ClipDeduplicator`) | `start_to_close`: 10m<br>`heartbeat_timeout`: 45s<br>`maximum_attempts`: 2 | Updates `ProductionJob` (`HIGHLIGHT_GENERATION`): `SCENE_DETECT` (40%) -> `SCORE_CANDIDATES` (80%) -> `COMPLETED` (100%). |
| `ClipRenderingWorkflow` | `render-{edl_id}-v{version_number}` | 1. `prepare_render_subtitles_activity` (`.ass` with `NotoSansTamil.ttf`)<br>2. `execute_ffmpeg_render_activity` (progress parsed from FFmpeg `-progress pipe:1` `out_time_ms` to drive live `activity.heartbeat()` & `RenderJob.progress_percent` + QA + immutable `VersionManager`) | `prepare`: 2m<br>`execute_ffmpeg`: 15m<br>`heartbeat_timeout`: 45s<br>`maximum_attempts`: 2 (non-retryable on `RenderQAError` / invalid dimensions) | Updates `RenderJob`: `PREPARE_SUBTITLES` (15%) -> `FFMPEG_RENDER` (25–80%) -> `QA_VERIFY` (90%) -> `PUBLISH_VERSION` (98%) -> `COMPLETED` (100%). |
| `AnimationProductionWorkflow` | `anim-{project_id}-{job_id[:8]}` | `prepare_story_and_script_activity` -> `generate_character_frames_activity` -> `compile_scene_video_activity` -> dispatches/runs clip render QA | `start_to_close`: 15m<br>`heartbeat_timeout`: 45s<br>`maximum_attempts`: 2 | Updates `ProductionJob` (`ORIGINAL_ANIMATION`) across all 12 steps (`5% -> 100%`). |
| `ExportPackageWorkflow` | `export-{project_id}-{approval_id_or_version}` | `build_manual_export_zip_activity` (copies `final.mp4`, extracts `thumbnail.jpg`, builds `captions.srt`, `metadata.json`, `PUBLISHING_CHECKLIST.md`, SHA-256) | `start_to_close`: 3m<br>`heartbeat_timeout`: 30s<br>`maximum_attempts`: 2 | Updates `ProductionJob` (`EXPORT_PACKAGE`) and creates `PublishingPackage`. |

### 3.3 Worker Threading, Cancellation & Crash Recovery

- **Fix Blocking `async def` Activities:** Convert blocking file/FFmpeg calls in [workers/activities/media_activities.py](file:///c:/Users/Admin/Music/creator%20v1/workers/activities/media_activities.py) to sync `def` activities (dispatched on `ThreadPoolExecutor(max_workers=4)`) or wrap blocking subprocesses in `asyncio.to_thread` with periodic heartbeats.
- **CPU/RAM Admission Control in `workers/worker.py`:** Configure `max_concurrent_activities=2` (and an in-process mutex/semaphore for heavy ML/FFmpeg encode steps so `faster-whisper` and `libx264` do not thrash 4 cores or exhaust the 4.1 GB free RAM headroom).
- **Idempotency & Crash Recovery:** Checksums, FFprobe extractions, extracted AAC audio (`{media_id}_audio.aac`), transcripts, and `RenderVersion` directories (`v{n}/final.mp4`) validate existing artifacts or safely clean partial `.tmp` files before re-attempting, preventing corrupt half-written outputs after worker restart or Temporal retry.
- **True Worker Liveness Check:** Register an active heartbeat / worker poll check (e.g., querying Temporal `describe_task_queue` poller count in `TemporalWorkflowService`) so `operator_get_workflow_status` distinguishes *"Temporal server UP, worker STOPPED"* from *"Temporal server + Worker UP"*.

---

## 4. Local Media Processing Evaluation & Whisper Benchmark Plan (Part 4)

### 4.1 Measured Hardware Profile (Observed Live on Windows 10)

| Resource | Measured Value | Stage 3B Implication |
| :--- | :--- | :--- |
| **OS & Python** | Windows 10 Pro (`10.0.19045-SP0`), AMD64, Python `3.12.5` | `faster-whisper` (`CTranslate2`) has prebuilt Windows Python 3.12 CPU wheels; no CUDA toolkit required for CPU `int8`. |
| **CPU** | `Intel(R) Core(TM) i5-8365U @ 1.60GHz` (`4` cores / `8` logical threads, Whiskey Lake AVX2) | Sufficient for short-to-medium CPU Whisper (`small`, `int8`, `cpu_threads=4`) and 720p/1080p `libx264 -preset fast` vertical renders; long 1h+ videos will run multiple minutes cleanly only in background Temporal jobs. |
| **GPU** | `Intel(R) UHD Graphics 620` (`1 GB` shared, **no CUDA/NVIDIA GPU**) | GPU `float16`/`cuda` Whisper acceleration is unavailable. Must configure `device="cpu"`, `compute_type="int8"`. FFmpeg must stay on reliable `libx264` software encoding. |
| **RAM** | `15.35 GB` physical total (**`4.10 GB` available / `11.25 GB` used = `73%` load** observed at baseline) | **Primary constraint.** With IDE/node/postgres/python processes already consuming `11.25 GB`, free headroom was measured at **`4.10 GB`**. Running larger Whisper models (`medium` / `large-v3`) or concurrent Whisper + FFmpeg encodes risks Windows pagefile thrashing or OOM. |
| **Storage & Media Binaries** | `302.84 GB` free / `476.83 GB` total; `ffmpeg 9.0.2` + `ffprobe` + `NotoSansTamil.ttf` | Ample disk headroom for source imports, 16kHz mono WAV extraction, local Whisper model weights cache (exact size to be measured during Step 3), and immutable render versions. |
| **ML Libraries** | `faster_whisper: False`, `ctranslate2: False`, `whisper: False`, `torch: False` | Currently absent. Needs explicit approval & installation of `faster-whisper` (pin tested version) into Python 3.12 environment in Stage 3B. |

### 4.2 Local Transcription Strategy (`faster-whisper` `small`, CPU `int8`)

1. **Extend [local_whisper.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/transcription/adapters/local_whisper.py) (and consolidate/deprecate duplicate [whisper_adapter.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/transcription/whisper_adapter.py)):**
   - Detect `importlib.util.find_spec("faster_whisper")` **first**, keeping `shutil.which("whisper")` CLI only as secondary fallback.
   - Default config for Stage 3B PC: `model_size="small"`, `device="cpu"`, `compute_type="int8"`, `cpu_threads=4`, `num_workers=1`, `vad_filter=True`, `word_timestamps=True`, plus lazy singleton cache with explicit unload hook after idle timeout so memory returns to the OS when transcription finishes.
   - Preprocess input video/AAC to **16 kHz mono WAV** into a scoped temp file before `WhisperModel.transcribe(...)` (avoids PyAV container edge cases and speeds CPU decoding).
   - Map `segment.words` (`word`, `start`, `end`, `probability`) directly into `TranscriptWordSchema` and segments into `TranscriptSegmentSchema` for HarfBuzz word-level ASS captioning.
   - Fix `SystemMonitor.check_ai_providers_health()` and `ProviderRegistry` so when `faster-whisper` is installed and model loading checks pass, `local_whisper_configured` reports `True` honestly alongside `"total_configured"` (distinguishing local CPU STT from external cloud keys).
2. **Language Handling & Honesty Boundary:**
   - **English (`en`) & Tamil (`ta`):** Whisper `small` handles native English cleanly and supports Tamil Unicode tokenization; however, word/character accuracy and punctuation spacing vary by accent and audio cleanliness.
   - **Tanglish (`ta-en` code-switching):** **Do NOT claim Tanglish transcription quality without testing.** Open-weights Whisper `small` frequently struggles when speakers switch rapidly mid-sentence between Tamil and English (sometimes outputting mixed Tamil script vs phonetic Latin words, or splitting agglutinative Tamil suffixes awkwardly in word timestamps). That behavior must be **measured empirically** in the benchmark below and exposed honestly to the operator/UI.

### 4.3 Local Whisper Benchmark Plan (Stage 3B Verification Gate)

Before declaring local transcription production-ready, run a dedicated, repeatable benchmark script (`scripts/benchmark_local_whisper.py`) + unit/integration test against controlled local audio fixtures:

1. **Test Corpus (Fixed Controlled Fixtures inside `storage/benchmarks/`):**
   - `en_sample.wav` (~30s clear English spoken sample with reference transcript)
   - `ta_sample.wav` (~30s clear Tamil spoken sample with reference Tamil Unicode transcript)
   - `tanglish_sample.wav` (~30s mixed Tamil+English spoken sample with reference transcript; never fabricated or extrapolated)
   - `silence_edge.wav` (~5s near-silence/noise floor guard check)
2. **Configuration Under Test:**
   - Primary candidate: `faster-whisper` `small` (`device="cpu"`, `compute_type="int8"`, `cpu_threads=4`, `vad_filter=True`, `word_timestamps=True`)
   - Baseline comparison (optional if needed when RAM tight): `tiny` or `base` (`int8`) strictly for speed vs Tamil accuracy delta.
3. **Measured Metrics & Pass Criteria:**
   - **Model Cold Load Time (s)** & **Download/Cache Footprint (MB)**
   - **Inference Wall-Clock Time (s)** and **Real-Time Factor (`RTF = inference_s / audio_s`)**
   - **Peak Process RSS Memory (MB)** and **System Available RAM Minimum (MB)**
   - **Timestamp Integrity:** 100% segments & words satisfy `0.0 <= start <= end <= duration + 0.25`, strictly non-decreasing `start`, zero empty/NaN timestamps, subtitle `.ass` generation renders cleanly via HarfBuzz `ffmpeg` without errors.
   - **Recognition Output Audit (Printed Verbatim, No Inflated Claims):** Print actual `detected_language`, `language_probability`, full transcript text, and measured WER/CER for English, Tamil, and Tanglish separately, explicitly documenting any Tanglish script-mixing limitations and whether `initial_prompt` improves code-switched terms.

---

## 5. Safety Policy & Bounded Autonomy Model (Part 5)

Preserve CREATOR OS safety invariants across MCP, REST, Creator Brain `PolicyEngine`, and Stage 6 `ApprovalSecurity`:

### 5.1 Permission & Autonomy Tiers

| Tier | Autonomy Mode | Allowed Operations | Guardrails |
| :--- | :--- | :--- | :--- |
| **Tier 1: Read-Only Inspection** | **Auto-Run** | All health, logs, PC diagnostics, backup status, project/media/EDL/transcript/render/workflow listing, QA verification reads, documentation, Bridge task reads. | Enforces `SafeDocumentationRegistry` & `SafeMediaDirectoryRegistry` path canonicalization, secret redaction in logs, `operator:*:read` RBAC scopes. |
| **Tier 2: Bounded Local Production** | **Allowed within Strict Sandbox** | Create projects; import media **only** from allowlisted directories (`storage/`, `~/Videos`, `CREATOR_OS_ALLOWED_MEDIA_DIRS`); run local Whisper transcription; generate heuristic highlights; create/edit EDLs; enqueue bounded Temporal renders; create local animation drafts; generate local export ZIP packages; create `ApprovalRequest` (`AWAITING_REVIEW`, `MANUAL_EXPORT`). | Strict size/duration caps (default max import 10 GB, max render clip 180s), append-only immutable `RenderVersion` (`v1`, `v2`... never overwrites), no writes outside `settings.LOCAL_STORAGE_DIR` and Creator OS DB, zero network egress except optional pre-approved model download during Stage 3B setup, all actions logged in `BridgeAuditLog`. |
| **Tier 3: High-Impact / External / Destructive** | **STRICTLY BLOCKED without Human Owner Approval** | **1.** Permanent file deletion (`unlink` / `rmtree` on source media, render versions, backups, DBs)<br>**2.** Destructive database actions (`DROP`, `TRUNCATE`, `DELETE` projects/versions/audit logs, schema downgrades)<br>**3.** System/OS/admin operations (modifying `.env` secrets, Windows registry/services, arbitrary shell/eval, rotating keys, firewall/tunnel exposure)<br>**4.** External deployments & remote pushes<br>**5.** Public social publishing (YouTube Data API, Instagram Graph API, `ApprovalService.approve()`, `confirm_manual_publish()`). | **Hard Architectural Block:**<br>- MCP `OPERATOR` role (`CREATOR_OS_MCP_STDIO`) **never** receives `operator:admin`, `operator:delete`, `operator:publish`, or `OWNER` signing identity.<br>- `ApprovalService.approve()` strictly calls `verify_owner_actor("OWNER", owner_id)` and computes **Section 20 HMAC-SHA256** (`approval_token` + single-use `approval_nonce` + 7-day `approval_expires_at` + physical MP4 SHA-256 verification).<br>- Fix [approval/service.py#L546-L547](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/approval/service.py#L546-L547) so running `export_manual_package()` in staging/prep mode keeps `ApprovalRequest.status` cleanly constrained and **never** implies HMAC owner approval for API publishing. |

---

## 6. Database Changes, Dependencies & Hardware Constraints (Part 7 Details)

### 6.1 Required Database & Config Changes

- **Extend `RenderJob` and `ProductionJob` ([backend/app/db/models.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/db/models.py)) + [migrations.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/db/migrations.py):**
  - Add columns cleanly to both tables:
    - `temporal_workflow_id VARCHAR(255)` (indexed, nullable)
    - `temporal_run_id VARCHAR(255)` (nullable)
    - `task_queue VARCHAR(100) DEFAULT 'creator-os-tasks'`
    - `heartbeat_at DATETIME` (nullable)
    - `heartbeat_detail VARCHAR(255)` (nullable)
    - `attempt_count INTEGER DEFAULT 0`
    - `error_code VARCHAR(64)` (nullable)
  - Add nullable `source_origin_path VARCHAR(1024)` and `ingest_mode VARCHAR(32) DEFAULT 'CHUNKED_UPLOAD'` (`CHUNKED_UPLOAD` | `LOCAL_IMPORT` | `GENERATED_ANIMATION`) to `SourceMedia`.
- **SQLite Concurrency Fix ([backend/app/db/session.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/db/session.py)):**
  - Enable `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, `PRAGMA busy_timeout=5000`, `PRAGMA foreign_keys=ON` on SQLite connection checkout so concurrent `uvicorn`, Temporal `worker.py`, and `creator-os-operator` processes operate safely without lock failures.
- **Settings Defect Fix:**
  - Replace nonexistent `settings.STORAGE_LOCAL_ROOT` in [animation/production_engine.py#L35](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/animation/production_engine.py#L35) and [production_manager/autonomous_manager.py#L69](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/production_manager/autonomous_manager.py#L69) with `settings.LOCAL_STORAGE_DIR` (or add a backwards-compatible property alias on `Settings` too).
  - Add typed local Whisper config defaults on `Settings`: `LOCAL_WHISPER_MODEL: str = "small"`, `LOCAL_WHISPER_DEVICE: str = "cpu"`, `LOCAL_WHISPER_COMPUTE_TYPE: str = "int8"`, `LOCAL_WHISPER_CPU_THREADS: int = 4`.

### 6.2 Dependencies Required for Stage 3B

- **Pinned Python additions ([backend/requirements.txt](file:///c:/Users/Admin/Music/creator%20v1/backend/requirements.txt)):**
  - `faster-whisper>=1.1.0` (pulls `ctranslate2`, `huggingface-hub`, `tokenizers`, `av` — verify exact pinned versions on Python 3.12 Windows after install and run full security/test suite).
  - `psutil>=6.0.0` (optional lightweight helper for accurate Worker/Benchmark RSS memory telemetry on Windows).
- **No Cloud API Keys Required for Local Stage 3B Production Flow:**
  - Media ingestion, local Whisper transcription (`faster-whisper`), scene detection, heuristic highlights, EDL, vertical FFmpeg rendering with HarfBuzz Tamil/English subtitles, QA verification, ZIP manual export packaging, and Approval Center submission run **100% locally**.
  - Cloud LLM / Image / Video / TTS (`TEXT_MODEL_API_KEY`, `IMAGE_PROVIDER_API_KEY`, `VIDEO_PROVIDER_API_KEY`, `SPEECH_PROVIDER_API_KEY`) remain cleanly optional and honestly reported as `NOT_CONFIGURED` until configured.

---

## 7. Real End-to-End Acceptance Test Design (Part 6)

Execute this 10-step real acceptance test via Antigravity calling live **`creator-os-operator` MCP tools** while Temporal Dev Server (`:7233`), Creator OS Temporal Worker (`workers/worker.py`), and Backend API (`:8000`) are running (zero `TestTranscriptionProvider`, zero mocked FFmpeg, zero mocked DB, zero public social publishing):

| Step | Action | Operator MCP Tool(s) / System Actors | Objective Verification Criteria |
| :--- | :--- | :--- | :--- |
| **0 (Precheck)** | Verify services UP & benchmark baseline | `operator_get_system_health`<br>`operator_get_provider_status`<br>`operator_get_workflow_status` | `temporal_runtime == UP`, active worker connected on `creator-os-tasks`, `local_whisper_configured == True`, SQLite WAL enabled, external social providers `NOT_CONFIGURED`. |
| **1** | Create project & import a real spoken PC video from an allowlisted folder (`C:\Users\Admin\Videos\...`) | `operator_list_allowed_media`<br>`operator_create_project`<br>`operator_import_local_media` | `Project` + `ProjectSettings` created (`9:16`, `45s`, `burned_captions=True`); source file safely copied into `storage/projects/{id}/media/...`; traversal paths rejected in negative assertion. |
| **2** | Verify SHA-256 checksum, FFprobe metadata & Temporal ingestion | `operator_get_workflow_status(workflow_id=...)` | `MediaIngestionWorkflow` completes on Temporal: `SourceMedia.sha256_hash` matches actual file SHA-256; `duration_seconds`, codecs, `width x height`, `fps` match FFprobe; extracted `AUDIO_TRACK` and `PROXY_VIDEO` persisted in `MediaAsset`. |
| **3** | Transcribe real audio with local `faster-whisper` (`small`, CPU `int8`) via Temporal | `operator_transcribe_media`<br>`operator_get_workflow_status` | `MediaTranscriptionWorkflow` reports heartbeats and completes on Temporal; `Transcript`, `TranscriptSegment`, and `TranscriptWord` records persisted with valid monotonic timestamps and non-empty text (`provider_name == LocalWhisperTranscriptionAdapter`, `model_id == small`). |
| **4** | Generate highlight candidates offline | `operator_generate_highlights`<br>`operator_get_workflow_status` | `HighlightGenerationWorkflow` runs `SceneDetector` + `HighlightScoringEngine` and persists >=1 scored `HighlightCandidate` grounded inside `[0, duration_seconds]`. |
| **5** | Create vertical `9:16` EDL with subtitles | `operator_create_edl` | `EditDecisionList` persisted (`target_aspect_ratio="9:16"`, `target_resolution="720x1280"`, `subtitle_enabled=True`, `subtitle_font_name="Noto Sans Tamil"`, `subtitle_word_highlight=True`). |
| **6** | Start durable Temporal FFmpeg render | `operator_start_render` | Returns `RenderJob` (`QUEUED`, non-null `temporal_workflow_id` & `temporal_run_id`). Zero synchronous blocking in caller. |
| **7** | Retrieve live status, heartbeats & completion via Antigravity MCP | `operator_get_workflow_status` / `operator_list_render_jobs` | Observed progression `QUEUED -> RENDERING` (`PREPARE_SUBTITLES -> FFMPEG_RENDER -> QA_VERIFY -> COMPLETED`), updated `heartbeat_at` & `heartbeat_detail`, and `progress_percent == 100`. |
| **8** | Verify rendered MP4 output quality independently | `operator_check_render_qa` | Passes `RenderQAVerifier`: `width == 720`, `height == 1280`, `video_codec == h264`, `audio_codec == aac`, `abs(duration - edl_duration) <= 0.45s`, full null-decode zero bitstream errors, non-black video (`black_duration < 90%`), immutable `RenderVersion` (`v1`) saved with matching SHA-256. |
| **9** | Prepare final local manual export package | `operator_prepare_export_package` | Creates `manual_export_package.zip` (`PublishingPackage` row + SHA-256) verified to contain `final.mp4` (bit-identical SHA-256 to `v1`), `thumbnail.jpg`, `captions.srt`, `metadata.json` (redacted token), and `PUBLISHING_CHECKLIST.md`. |
| **10** | Submit to Stage 6 Approval Center **without** public publishing | `operator_submit_for_approval`<br>`bridge_get_project_status` | `ApprovalRequest` persisted with `status == "AWAITING_REVIEW"`, `publishing_mode == "MANUAL_EXPORT"`, `approval_token == None`, `publication_verification_status == "NONE"`, zero `PublishingJob` rows, zero outbound YouTube/Instagram calls; negative check confirms MCP `OPERATOR` token cannot call `ApprovalService.approve()` or publish. |

---

## 8. Ordered Stage 3B Implementation Roadmap (Part 7)

Wait for explicit Owner authorization before executing any step below. Once approved on branch `feature/creator-os-stage-3b` (created cleanly from verified `0817d62` after Git bundle backup):

1. **Step 1 — Branch & Foundation Fixes (DB, Config, Known Stage 3A Bugs)**
   - Create verified backup bundle of `0817d62` and branch `feature/creator-os-stage-3b`.
   - Enable SQLite `WAL` + `busy_timeout=5000` in [session.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/db/session.py).
   - Add Temporal tracking columns (`temporal_workflow_id`, `temporal_run_id`, `task_queue`, `heartbeat_at`, `heartbeat_detail`, `attempt_count`, `error_code`) to `RenderJob` & `ProductionJob` and import metadata to `SourceMedia` ([models.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/db/models.py) + [migrations.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/db/migrations.py)).
   - Fix `STORAGE_LOCAL_ROOT` -> `LOCAL_STORAGE_DIR` in animation modules, fix `service.py:418` `total_tests` regex (`1095+`), and fix `pending_approvals_count` query (`AWAITING_REVIEW`) in [bridge/service.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/bridge/service.py).

2. **Step 2 — Shared Business-Logic Services (Single Source of Truth)**
   - Expand `ProjectService` (`create_project`, `get_project_details`), extract `MediaIngestionService` (`import_local_file`, `finalize_chunked_upload`), `HighlightService`, `EDLService`, expand `RenderJobService`, and add `AnimationPrepService`.
   - Refactor FastAPI endpoints (`projects.py`, `media.py`, `transcripts.py`, `highlights.py`, `edl.py`, `render.py`, `creative.py`) to call those shared services instead of containing inline DB/FFmpeg orchestration.

3. **Step 3 — Local `faster-whisper` Adapter & Empirical Benchmark**
   - Install pinned `faster-whisper` (`small`, `cpu`, `int8`), consolidate duplicate `whisper_adapter.py` logic cleanly into [local_whisper.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/transcription/adapters/local_whisper.py) with 16kHz mono WAV extraction, segment progress callbacks, and word-level timestamps.
   - Update `SystemMonitor` & `ProviderRegistry` truthful reporting for configured local Whisper.
   - Run `scripts/benchmark_local_whisper.py` on English, Tamil, and mixed Tanglish audio clips; record real RTF, peak RAM, timestamp precision, and script accuracy without exaggeration.

4. **Step 4 — Temporal Client Integration & Durable Workflows**
   - Implement `TemporalWorkflowService` (`temporalio.client.Client`) with strict connectivity/worker checks (zero silent synchronous fallback when stopped).
   - Add `MediaTranscriptionWorkflow`, `HighlightGenerationWorkflow`, `AnimationProductionWorkflow`, and `ExportPackageWorkflow`; update `MediaIngestionWorkflow` & `ClipRenderingWorkflow` to persist `MediaAsset`, `ProductionJob`, `RenderJob`, heartbeats (`out_time_ms` / segment progress), and deterministic retries cleanly; fix `media_activities.py` blocking async loops and set `workers/worker.py` CPU/RAM concurrency guards.
   - Convert `POST /render/start/{edl_id}`, `/transcribe/{media_id}`, `/upload/complete/{session_id}`, and `/creative/production/start-animation` to enqueue Temporal workflows truthfully.

5. **Step 5 — Extend `creator-os-operator` MCP Server, Scopes & Approval Alignment**
   - Add the new `operator:*:write` scopes (`operator:projects:write`, `operator:media:write`, `operator:transcription:write`, `operator:highlights:write`, `operator:edl:write`, `operator:render:write`, `operator:animation:write`, `operator:approval:write`) cleanly in `ROLE_DEFAULT_SCOPES[OPERATOR]`, keeping admin/delete/deploy/approve/publish strictly withheld.
   - Implement `execute_operator_write()` and register the `10` new Stage 3B tools (plus parameter enhancements to `operator_list_creator_projects`, `operator_list_allowed_media`, `operator_list_render_jobs`, `operator_get_workflow_status`) inside [mcp_adapter.py](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/bridge/mcp_adapter.py).
   - Ensure `ApprovalService.export_manual_package()` safely preserves review/HMAC semantics so export prep cannot bypass Owner sign-off.
   - Run `python scripts/setup_local_operator.py` to refresh scoped `Antigravity-Local-Operator` token scopes cleanly.

6. **Step 6 — Automated Tests & Real End-to-End 10-Step Verification**
   - Add Stage 3B unit/integration tests (service parity, path-traversal/delete/publish policy blocks, Temporal unavailable honest error, Temporal activity heartbeats/retries, `faster-whisper` parsing, QA checks, Section 20 HMAC enforcement).
   - Execute full pytest suite + `scripts/audit_security_release.py` + `scripts/audit_test_inventory.py`.
   - Start Temporal + Worker + Backend (`scripts/creator_os_dev.py start --with-temporal`), execute the real 10-step end-to-end flow via live Antigravity `creator-os-operator` MCP calls (no public publishing), inspect results, and generate Stage 3B Verification Report.

---

## 9. Blockers, Risks & Prerequisites

| Category | Specific Item Observed | Mitigation in Stage 3B |
| :--- | :--- | :--- |
| **Hard Dependency Blocker** | `faster-whisper`, `ctranslate2`, and `whisper` CLI are **not installed** (`False`); local transcription cannot run yet. | Owner authorizes installing pinned `faster-whisper` (and downloading the `small` INT8 CTranslate2 model once) in Step 3. |
| **Architecture Blocker** | Temporal server & worker are **stopped**, and `backend/` has **zero** `temporalio.client.Client` workflow starters. | Implement `TemporalWorkflowService`, keep strict non-faking preflight error when Temporal is stopped, and document reliable startup via `creator_os_dev.py --with-temporal`. |
| **RAM / CPU Constraint** | Measured `4.10 GB` free RAM (`73%` used out of `15.35 GB`) on 4C/8T i5-8365U with no CUDA GPU. | Default Whisper to `small` CPU `int8` (`cpu_threads=4`), unload/limit model cache, cap `workers/worker.py` concurrent ML/encode activities via mutex/semaphore (`<=1` heavy job at a time). |
| **Tanglish Accuracy Risk** | Mixed Tamil + English audio accuracy and word-timestamp alignment on Whisper `small` are **unverified** on this codebase. | Execute real Stage 3B benchmark across English, Tamil, and Tanglish clips first; report measured output faithfully instead of guessing quality. |
| **Code Bugs Found** | 1. `settings.STORAGE_LOCAL_ROOT` `AttributeError` in `animation/production_engine.py` & `autonomous_manager.py`<br>2. Sync HTTP execution in `render.py:56` & `transcripts.py:68`<br>3. `bridge/service.py:418` regex (`1063` vs `1095`) & `439` `"PENDING"` vs `"AWAITING_REVIEW"`<br>4. No SQLite WAL mode / `busy_timeout` for concurrent MCP + Worker writes | Fixed explicitly in Stage 3B Step 1 & Step 4 before E2E testing. |
| **Sample Media Prerequisite** | Controlled spoken Tamil/English creator video fixture needed for Step 1–10 acceptance test (user `Videos/BlueStacks` clips cannot be assumed to contain spoken Tamil dialogue). | Stage or select an approved creator-owned video in `C:\Users\Admin\Videos` or `CREATOR_OS_ALLOWED_MEDIA_DIRS` containing clean speech for benchmark + E2E verification. |
| **Unconfigured External GenAI** | Zero cloud API keys configured (`TEXT`, `IMAGE`, `VIDEO`, `SPEECH`, YouTube/Meta OAuth). | Production video-repurposing & 2D local animation prep work 100% locally; generative voice/image/video & direct API publishing remain honestly `NOT_CONFIGURED` unless credentials or local models (`edge-tts` / `ollama`) are separately authorized later. |

---

**Ready Status:** Planning and inspection complete. Awaiting Owner authorization to create branch `feature/creator-os-stage-3b` and proceed with Step 1.
