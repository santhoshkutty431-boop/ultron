# CREATOR OS — Requirements Traceability Matrix

| Requirement ID | Exact Requirement Specification | Implementation Location | Test ID | Status | Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-CORE-001** | Build owned central Handler: Creator Brain Core | `backend/app/modules/creator_brain/` | `TEST-BRAIN-001` | PASS | `test_intent_parsing_tamil`, `test_intent_parsing_tanglish`, `test_task_planner_dag_generation` |
| **REQ-CORE-002** | External AI models must connect via replaceable adapters | `backend/app/modules/creator_brain/provider_registry.py` | `TEST-PROV-001` | PASS | `ProviderRegistry` enforces modular adapter interface and isolation |
| **REQ-CORE-003** | No fake AI responses, simulated success, or fabricated costs | `backend/app/modules/creator_brain/service.py` | `TEST-BRAIN-002` | PASS | `test_truthful_unconfigured_provider_handling` |
| **REQ-APPROVAL-001** | Human approval mandatory before every automated publishing job | `backend/app/modules/approval/` | `TEST-APPR-001` | NOT_STARTED | Scheduled for Stage 6 |
| **REQ-APPROVAL-002** | AI agents must never bypass approval service or call publishers directly | `backend/app/modules/creator_brain/policy.py` | `TEST-APPR-002` | PASS | `test_policy_engine_blocks_ai_self_approval` |
| **REQ-APPROVAL-003** | Approval binds to owner, project, media SHA-256, metadata, destination, method, schedule | `backend/app/modules/approval/` | `TEST-APPR-003` | NOT_STARTED | Scheduled for Stage 6 |
| **REQ-APPROVAL-004** | Any change to video, crop, captions, title, or destination invalidates approval | `backend/app/modules/approval/` | `TEST-APPR-004` | NOT_STARTED | Scheduled for Stage 6 |
| **REQ-LANG-001** | Support Tamil speech and Tamil Unicode text rendering | `backend/app/modules/creator_brain/intent.py`, `packages/fonts/` | `TEST-LANG-001` | PASS | FFmpeg 9.0.2 with HarfBuzz test render verified with `NotoSansTamil.ttf` |
| **REQ-LANG-002** | Support English speech and English text | `backend/app/modules/creator_brain/intent.py` | `TEST-LANG-002` | PASS | `test_language_detection` |
| **REQ-LANG-003** | Support mixed Tamil-English code-switching (Tanglish) | `backend/app/modules/creator_brain/intent.py` | `TEST-LANG-003` | PASS | `test_intent_parsing_tanglish` |
| **REQ-LANG-004** | Bundled font fallback with verified font license (OFL) | `packages/fonts/` | `TEST-LANG-004` | PASS | Bundled `NotoSansTamil.ttf` with `OFL.txt` |
| **REQ-PUB-001** | Implement `AUTO_API`, `MANUAL_EXPORT`, and `HYBRID` publishing modes | `backend/app/modules/publishing/` | `TEST-PUB-001` | NOT_STARTED | Scheduled for Stage 7 |
| **REQ-PUB-002** | Manual export must always work without API credentials or eligibility | `backend/app/modules/publishing/manual.py` | `TEST-PUB-002` | NOT_STARTED | Scheduled for Stage 7 |
| **REQ-PUB-003** | Manual package includes MP4, thumbnail, manifest, SRT/VTT, checklist, timestamps | `backend/app/modules/publishing/manual.py` | `TEST-PUB-003` | NOT_STARTED | Scheduled for Stage 7 |
| **REQ-PUB-004** | Manual publication labeled `OWNER_CONFIRMED_MANUAL`, not API-verified | `backend/app/modules/publishing/` | `TEST-PUB-004` | NOT_STARTED | Scheduled for Stage 7 |
| **REQ-PUB-005** | No browser automation or scraping for social publishing | `backend/app/modules/publishing/` | `TEST-PUB-005` | NOT_STARTED | Architectural constraint in place |
| **REQ-MEDIA-001** | Resumable chunked upload for source videos up to 2 hours | `backend/app/api/v1/endpoints/media.py` | `TEST-MEDIA-001` | PASS | `test_chunked_upload_and_resume_end_to_end` |
| **REQ-MEDIA-002** | Checksum verification on upload and processing | `backend/app/api/v1/endpoints/media.py`, `workers/activities/media_activities.py` | `TEST-MEDIA-002` | PASS | `test_chunk_checksum_mismatch_rejection`, `test_validate_checksum_activity` |
| **REQ-MEDIA-003** | Safe FFprobe metadata extraction (duration, codecs, dimensions) | `backend/app/modules/media/ffprobe.py` | `TEST-MEDIA-003` | PASS | `test_ffprobe_extraction_on_valid_video`, `test_ffprobe_corrupt_file_handling` |
| **REQ-MEDIA-004** | Multi-signal highlight candidates (not fixed-interval cutting) | `backend/app/modules/highlights/` | `TEST-MEDIA-004` | NOT_STARTED | Scheduled for Stage 3 |
| **REQ-MEDIA-005** | 9:16 vertical reframe with active speaker and caption safe area | `backend/app/modules/rendering/` | `TEST-MEDIA-005` | NOT_STARTED | Scheduled for Stage 4 |
| **REQ-MEDIA-006** | Preserve original source video; all edits are derived assets | `backend/app/modules/media/storage.py`, `backend/app/db/models.py` | `TEST-MEDIA-006` | PASS | `SourceMedia` and `MediaAsset` separation; original file immutable |
| **REQ-ORIG-001** | Original creation from brief: script, storyboard, voice, rendering | `backend/app/modules/creation/` | `TEST-ORIG-001` | NOT_STARTED | Scheduled for Stage 5 |
| **REQ-ORIG-002** | Scene-level regeneration and generation cost estimation | `backend/app/modules/creation/` | `TEST-ORIG-002` | NOT_STARTED | Scheduled for Stage 5 |
| **REQ-SEC-001** | Single-owner authorization in v1 enforced server-side on private endpoints | `backend/app/api/v1/endpoints/auth.py` | `TEST-SEC-001` | PASS | `test_auth_initialization_and_login`, `test_argon2id_password_hashing` |
| **REQ-SEC-002** | Encrypt OAuth refresh tokens using external secret key | `backend/app/core/security.py` | `TEST-SEC-002` | PASS | `test_aes_gcm_secret_encryption`, `test_aes_gcm_nonce_uniqueness_and_tamper_detection` |
| **REQ-SEC-003** | No secrets in frontend bundles, logs, or repository | `backend/app/core/logging.py` | `TEST-SEC-003` | PASS | `SecretSanitizingFormatter` and test verification |
| **REQ-SEC-004** | FFmpeg invoked with safe argument arrays, no shell string concatenation | `backend/app/modules/media/ffprobe.py`, `workers/activities/media_activities.py` | `TEST-SEC-004` | PASS | Argument arrays without `shell=True` verified in `test_ffprobe_extractor.py` and `test_media_ingestion_workflow.py` |
| **REQ-WORKFLOW-001** | Durable workflow execution via Temporal; PC disconnect does not stop cloud workflow | `workers/workflows/media_ingestion.py` | `TEST-WORK-001` | PASS | `MediaIngestionWorkflow` and activities tested in `test_media_ingestion_workflow.py` |
| **REQ-WORKFLOW-002** | Checkpointed processing so completed steps are reused | `workers/activities/media_activities.py` | `TEST-WORK-002` | PASS | Assets stored with SHA-256 and reusable derivative assets |
| **REQ-UI-001** | 15 functional navigation screens (no dead buttons or lorem ipsum) | `apps/web/` | `TEST-UI-001` | PASS | Next.js production build verified across all 15 screens |
| **REQ-UI-002** | Truthful provider status chips (`CONFIGURED`, `NOT_CONFIGURED`, `ELIGIBLE`, `INELIGIBLE`) | `apps/web/src/components/SystemStatusView.tsx` | `TEST-UI-002` | PASS | Provider matrix displays real status |
| **REQ-TEST-001** | Total test volume target of 1,000+ distinct meaningful automated test cases | `tests/`, `backend/tests/` | `TEST-INV-ALL` | IN_PROGRESS | 53 automated test cases active & passing |
