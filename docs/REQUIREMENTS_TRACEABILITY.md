# CREATOR OS — Requirements Traceability Matrix

| Requirement ID | Exact Requirement Specification | Implementation Location | Test ID | Status | Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-CORE-001** | Build owned central Handler: Creator Brain Core | `backend/app/modules/creator_brain/` | `TEST-BRAIN-001` | IN_PROGRESS | Architecture and module boundaries defined |
| **REQ-CORE-002** | External AI models must connect via replaceable adapters | `backend/app/providers/` | `TEST-PROV-001` | IN_PROGRESS | Interfaces defined |
| **REQ-CORE-003** | No fake AI responses, simulated success, or fabricated costs | `backend/app/modules/creator_brain/` | `TEST-BRAIN-002` | NOT_STARTED | Requires explicit unconfigured state |
| **REQ-APPROVAL-001** | Human approval mandatory before every automated publishing job | `backend/app/modules/approval/` | `TEST-APPR-001` | NOT_STARTED | Backend gate required |
| **REQ-APPROVAL-002** | AI agents must never bypass approval service or call publishers directly | `backend/app/modules/creator_brain/policy.py` | `TEST-APPR-002` | NOT_STARTED | Policy boundary test |
| **REQ-APPROVAL-003** | Approval binds to owner, project, media SHA-256, metadata, destination, method, schedule | `backend/app/modules/approval/` | `TEST-APPR-003` | NOT_STARTED | Snapshot hashing required |
| **REQ-APPROVAL-004** | Any change to video, crop, captions, title, or destination invalidates approval | `backend/app/modules/approval/` | `TEST-APPR-004` | NOT_STARTED | Invalidation triggers |
| **REQ-LANG-001** | Support Tamil speech and Tamil Unicode text rendering | `backend/app/modules/rendering/` | `TEST-LANG-001` | IN_PROGRESS | FFmpeg 9.0.2 with libharfbuzz + Noto Sans Tamil |
| **REQ-LANG-002** | Support English speech and English text | `backend/app/modules/transcription/` | `TEST-LANG-002` | NOT_STARTED | Transcription adapters |
| **REQ-LANG-003** | Support mixed Tamil-English code-switching (Tanglish) | `backend/app/modules/transcription/` | `TEST-LANG-003` | NOT_STARTED | Segment detection |
| **REQ-LANG-004** | Bundled font fallback with verified font license (OFL) | `packages/fonts/` | `TEST-LANG-004` | IN_PROGRESS | Noto Sans Tamil OFL |
| **REQ-PUB-001** | Implement `AUTO_API`, `MANUAL_EXPORT`, and `HYBRID` publishing modes | `backend/app/modules/publishing/` | `TEST-PUB-001` | NOT_STARTED | Publishing dispatch |
| **REQ-PUB-002** | Manual export must always work without API credentials or eligibility | `backend/app/modules/publishing/manual.py` | `TEST-PUB-002` | NOT_STARTED | Manual ZIP generator |
| **REQ-PUB-003** | Manual package includes MP4, thumbnail, manifest, SRT/VTT, checklist, timestamps | `backend/app/modules/publishing/manual.py` | `TEST-PUB-003` | NOT_STARTED | Package validator |
| **REQ-PUB-004** | Manual publication labeled `OWNER_CONFIRMED_MANUAL`, not API-verified | `backend/app/modules/publishing/` | `TEST-PUB-004` | NOT_STARTED | Confirmation endpoint |
| **REQ-PUB-005** | No browser automation or scraping for social publishing | `backend/app/modules/publishing/` | `TEST-PUB-005` | NOT_STARTED | Official APIs and manual export only |
| **REQ-MEDIA-001** | Resumable chunked upload for source videos up to 2 hours | `backend/app/modules/media/` | `TEST-MEDIA-001` | NOT_STARTED | Upload sessions |
| **REQ-MEDIA-002** | Checksum verification on upload and processing | `backend/app/modules/media/` | `TEST-MEDIA-002` | NOT_STARTED | SHA-256 checks |
| **REQ-MEDIA-003** | Safe FFprobe metadata extraction (duration, codecs, dimensions) | `backend/app/modules/media/ffprobe.py` | `TEST-MEDIA-003` | NOT_STARTED | Safe argument arrays |
| **REQ-MEDIA-004** | Multi-signal highlight candidates (not fixed-interval cutting) | `backend/app/modules/highlights/` | `TEST-MEDIA-004` | NOT_STARTED | Candidate ranking |
| **REQ-MEDIA-005** | 9:16 vertical reframe with active speaker and caption safe area | `backend/app/modules/rendering/` | `TEST-MEDIA-005` | NOT_STARTED | Reframe filter |
| **REQ-MEDIA-006** | Preserve original source video; all edits are derived assets | `backend/app/modules/media/` | `TEST-MEDIA-006` | NOT_STARTED | Immutable source media |
| **REQ-ORIG-001** | Original creation from brief: script, storyboard, voice, rendering | `backend/app/modules/creation/` | `TEST-ORIG-001` | NOT_STARTED | Brief planner |
| **REQ-ORIG-002** | Scene-level regeneration and generation cost estimation | `backend/app/modules/creation/` | `TEST-ORIG-002` | NOT_STARTED | Generation adapter |
| **REQ-SEC-001** | Single-owner authorization in v1 enforced server-side on private endpoints | `backend/app/modules/auth/` | `TEST-SEC-001` | NOT_STARTED | Auth dependency |
| **REQ-SEC-002** | Encrypt OAuth refresh tokens using external secret key | `backend/app/core/security.py` | `TEST-SEC-002` | NOT_STARTED | AES-256-GCM / Fernet |
| **REQ-SEC-003** | No secrets in frontend bundles, logs, or repository | `backend/app/core/logging.py` | `TEST-SEC-003` | NOT_STARTED | Secret redaction filter |
| **REQ-SEC-004** | FFmpeg invoked with safe argument arrays, no shell string concatenation | `backend/app/modules/rendering/` | `TEST-SEC-004` | NOT_STARTED | Subprocess array invoke |
| **REQ-WORKFLOW-001** | Durable workflow execution via Temporal; PC disconnect does not stop cloud workflow | `workers/workflows/` | `TEST-WORK-001` | NOT_STARTED | Temporal workflow |
| **REQ-WORKFLOW-002** | Checkpointed processing so completed steps are reused | `workers/workflows/` | `TEST-WORK-002` | NOT_STARTED | Activity checkpointing |
| **REQ-UI-001** | 15 functional navigation screens (no dead buttons or lorem ipsum) | `apps/web/` | `TEST-UI-001` | NOT_STARTED | Next.js screens |
| **REQ-UI-002** | Truthful provider status chips (`CONFIGURED`, `NOT_CONFIGURED`, `ELIGIBLE`, `INELIGIBLE`) | `apps/web/` | `TEST-UI-002` | NOT_STARTED | Provider status components |
| **REQ-TEST-001** | Total test volume target of 1,000+ distinct meaningful automated test cases | `tests/`, `backend/tests/` | `TEST-INV-ALL` | IN_PROGRESS | Test inventory cataloged |
