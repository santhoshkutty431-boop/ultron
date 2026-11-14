# CREATOR OS — GOOGLE FLOW BROWSER AUTOMATION
## FULL AUTOMATION ARCHITECTURE & FEASIBILITY SPECIFICATION

**Document Type:** Read-Only Architectural Design & Live Feasibility Report (Zero production code modified, zero Flow credits consumed)  
**Project:** CREATOR OS × Antigravity Pro Full Automation Mode  
**Baseline Codebase Branch:** `feature/creator-os-stage-3b` (`3413f68`)  
**Sibling Design Spec:** [`CREATOR_OS_ORIGINAL_AI_STUDIO_ARCHITECTURE.md`](file:///c:/Users/Admin/Music/creator%20v1/CREATOR_OS_ORIGINAL_AI_STUDIO_ARCHITECTURE.md) (Self-hosted GPU path; this document covers **Zero-Extra-API / Existing-Account Full Automation** via Google Flow + Antigravity Pro).

---

## 1. Executive Summary & Architectural Principle

The Owner wants to enter **one natural-language prompt** in Tamil, English, or Tanglish (`ta-en`) and have CREATOR OS + Antigravity automatically plan, generate, assemble, subtitle, QA-verify, and package a complete multi-scene video using **already-owned subscriptions** (Antigravity Pro, Gemini, Google Flow, local CREATOR OS engine) with **zero extra AI API keys and zero cloud GPU spend**.

To satisfy the strict separation of concerns already established in CREATOR OS:
1. **No competing AI brain or custom browser bot:** Orchestration runs through **Creator Brain** (`CreatorBrainHandler`), **Antigravity Workspace Skill** (`.agents/skills/creator-os-flow-automation/SKILL.md`), **`TemporalWorkflowService`**, **`creator-os-operator` MCP**, and the **official Antigravity `browser` subagent**.
2. **Supported UI interaction only:** Google Flow (`https://flow.google.com`) is operated strictly through normal browser DOM clicks/inputs/uploads/downloads in the visible webview—never via private RPC reverse-engineering (`_/AiSandboxAngularFrontend/data/batchexecute`), cookie extraction, or CAPTCHA/login bypassing.
3. **Human-in-the-loop security boundaries preserved:** Sign-in / MFA / CAPTCHA / billing / credit exhaustion automatically **pause and prompt the Owner**, and every finished video ends in CREATOR OS Approval Center (`status == "AWAITING_REVIEW"`, `publishing_mode == "MANUAL_EXPORT"`).

---

## 2. Existing Antigravity Browser Subagent Capabilities (Verified)

Inspection of Antigravity's built-in `browser` subagent contract and live runtime execution verified the following real constraints and capabilities:

| Capability / Constraint | Verified Behavior in This Environment | Architectural Implication |
| :--- | :--- | :--- |
| **Engine & Execution Model** | Built-in Chromium webview (`Chromium 152` observed in live HUD) driven via async Playwright scripts (`page.goto`, `locator`, `ariaSnapshot`, clicks, form fills, file uploads/downloads). Recommended model: `flash`. | Can drive dynamic Angular/SPA apps like Google Flow cleanly via ARIA roles & semantic locators. |
| **Shell & Filesystem Sandbox** | Browser subagent has **no shell**. It can read files only from `<ArtifactDir>/browser_sandbox/references/`, upload files only from `<ArtifactDir>/browser_sandbox/uploads/<filename>` (via `setInputFiles`/`fileChooser.setFiles`), and save downloads inside its sandbox. | The main Antigravity agent (or a local CREATOR OS helper) must stage reference images into `browser_sandbox/uploads/` before generation and transfer downloaded MP4s from browser sandbox into CREATOR OS allowlisted storage afterward. |
| **Uploads Auto-Wipe Rule** | `browser_sandbox/uploads/` is **wiped automatically on cross-domain navigation and subagent turn exit**. | Reference images must be staged immediately before sending the upload instruction in the same subagent step/message. |
| **Session & Tab Reuse** | An idle `browser` subagent **costs zero tokens**, does not block the user's normal desktop browser, and retains its open tab & page cookies across `send_message` calls to the same `conversationId`. | All scenes for one production run should reuse **one** `browser` subagent `conversationId` via `send_message` so project context and login state stay warm. |
| **Login / Auth / Payment Protection** | Host sends hidden `BROWSER_HOST_FACTS` telemetry listing `visited_origins`, `blocked_origins` (including protected authentication hosts and payment hosts), and `latest_screenshot`. Browser agent must pause for Owner login/MFA/payment rather than bypassing auth. | Flow automation **cannot run completely unattended if Google sign-in expires or prompts MFA**; workflow state must checkpoint cleanly and ask the Owner to sign in interactively in the open browser pane. |
| **Untrusted Page Content Guard** | All DOM text from the target web app is treated strictly as untrusted data and verified against `BROWSER_HOST_FACTS` and saved file hashes. | Prevents prompt injection from third-party/user content rendered in Flow. |

---

## 3. Live Google Flow Interaction Feasibility Report

### 3.1 Read-Only Browser Inspection Executed (Zero Credits Used)

On `2026-11-12` (`subagent=38b881fc-0dec-400e-878c-6a59ce54fe63`), we navigated the official `browser` subagent strictly read-only to `https://labs.google/fx/tools/flow` without clicking Sign In, creating projects, or triggering generation:

- **Host-Verified Facts (`BROWSER_HOST_FACTS`):**
  - `visited_origins`: `https://flow.google.com` (`labs.google/fx/tools/flow` redirected cleanly to `https://flow.google.com/about`, `HTTP 200`).
  - `blocked_origins`: `none`.
  - `latest_screenshot`: `browser_evidence/38b881fc-0dec-400e-878c-6a59ce54fe63/final_step_10.png` (rendered desktop layout after `setViewportSize(1280, 800)` with no CAPTCHA or regional block on `/about`).
- **Observed Live State:**
  - Antigravity’s browser webview opened in an **unauthenticated session** (`POST https://flow.google.com/_/AiSandboxAngularFrontend/data/batchexecute` returned `HTTP 401`).
  - The `/about` showcase displayed **"Create with Google Flow"** and documented three active model families inside Flow: **Veo 3.1** (video + native audio), **Gemini Omni** (multimodal video generation/editing from real or generated inputs), and **Nano Banana** (image generation/editing + character consistency), alongside custom Flow Tools & pricing tiers (Free, Google AI Plus \$4.99/mo, Google AI Pro \$19.99/mo, Google AI Ultra \$99.99/\$199.99/mo).
  - Because the session was unauthenticated and sign-in was prohibited during read-only inspection, the authenticated workspace project DOM, exact button selectors, and live credit counter were **not visible yet**.

### 3.2 Feature-by-Feature Feasibility Matrix

| Flow Capability | Verification Status | Technical Mechanism via Official Browser Subagent | Condition / Prerequisite |
| :--- | :--- | :--- | :--- |
| **1. Open authenticated Flow interface** | **Partially Verified** (`/about` loads cleanly with 0 blocks; auth workspace requires interactive login) | Navigate to `https://flow.google.com`; if unauthenticated (`/about` or sign-in gate), pause and notify Owner to complete Google login/MFA in the browser pane, then resume via `send_message`. | Owner must sign into Google Flow manually when browser profile has no active Google session. |
| **2. Create a new project** | **Design-Feasible (Pending Post-Login UI Selector Audit)** | Locate "New project" / "Create with Google Flow" CTA (`getByRole('button', ...)`) after workspace mount, wait for workspace URL change (`/project/<id>`), record Flow project URL in CREATOR OS DB. | Requires 1-time post-login DOM inspection. |
| **3. Submit generation prompts** | **Design-Feasible (Standard DOM Input)** | Fill Flow's prompt composer textarea using Creator Brain's scene prompt; verify text reflected before clicking Generate. | Requires credit check pass first. |
| **4. Select models & settings** | **Design-Feasible (DOM Controls)** | Open model/aspect-ratio/outputs-per-prompt popover (`Veo 3.1`, `Gemini Omni`, `Nano Banana`, `16:9`/`9:16`, count `1..4`) and verify selected badge matches scene spec. | Only models included in Owner's Flow tier may be selected. |
| **5. Upload reference images** | **Verified Supported Mechanism** | Copy character sheet / start-end frame PNGs into `<ArtifactDir>/browser_sandbox/uploads/<file>`, trigger Flow's file chooser / `<input type="file">`, wait for upload thumbnail preview before generating. | Must re-stage files if browser subagent turn exits before upload completes. |
| **6. Generate scenes** | **Design-Feasible (Async UI Polling)** | Click Generate after Owner/budget confirmation; poll progress indicator in the Flow workspace without fixed sleeps until clip card transitions from `Generating...` to playable thumbnail/video or error banner. | Subject to Google AI Pro monthly credit balance & peak-hour throttling rules. |
| **7. Flow editing tools (Scene Builder / Extend / Jump To / Camera)** | **Design-Feasible (UI Automation)** | Open generated take inside Flow Scene Builder / Timeline, invoke built-in camera preset or Extend/Add-to-scene action, or download per-shot MP4 directly and do multi-track NLE stitching locally in FFmpeg. | **Recommendation:** Prefer downloading clean per-shot clips from Flow and running transitions, Tamil subtitles, voiceover & audio mixing locally in CREATOR OS **FFmpeg 9.0.2** for deterministic quality & lower DOM fragility. |
| **8. Download generated videos** | **Verified Supported Mechanism** | Use Playwright `page.waitForEvent('download')` triggered by the clip's Download button (choosing MP4 / target resolution) so file lands deterministically in sandbox downloads folder. | Verify downloaded byte size > 0 and run `FFprobe` locally to confirm video codec & non-still motion (`nb_frames > 1` or distinct frames). |
| **9. Capture generation results & errors** | **Verified Supported Mechanism** | Capture visible error banners (e.g., policy safety filter, low credits, quota limit, timeout) + network status codes via HUD + screenshot evidence on failure, updating Temporal state accurately. | Never retry infinitely on policy block or zero-credit errors. |

---

## 4. Complete End-to-End Full Automation Workflow

A user issues **one natural-language instruction** (e.g., *"Create a 45-second Tamil comedy story video about a clever street cat and an angry tea shop owner using Google Flow, vertical 9:16, with Tanglish subtitles"*):

```text
[1. SINGLE OWNER PROMPT]
         │
         ▼
[2. CREATOR BRAIN PLANNING LAYER (Local CPU)]
  CreatorBrainHandler -> IntentParser (ta/en/ta-en) -> ConceptEngine -> EmotionalArcDesigner
  -> StoryUniverseManager (CharacterBible + Visual Seeds) -> AutonomousScriptwriter
  -> StoryboardPlanner (Scene 1..K prompts, model hints, refs, duration, dialogue audio plan)
  -> Persist Plan + ProductionJob in CREATOR OS DB -> Dispatch Temporal FullAutomationWorkflow
         │
         ▼
[3. REFERENCE ASSET PREP (Local / Native Image Subagent)]
  * Reuse existing CharacterBible portraits OR generate character reference plates via Antigravity
    `image-generator` (or Flow's Nano Banana step) and save under LOCAL_STORAGE_DIR/projects/<id>/refs/
  * Optional: Synthesize Tamil/Tanglish character dialogue audio stems early via configured speech
    provider (`edge-tts-tamil` / future TTS) so pacing & clip count match audio duration.
         │
         ▼
[4. FLOW AUTH & CREDIT PRE-FLIGHT GATE (Browser Subagent)]
  * Open https://flow.google.com using dedicated browser conversationId
  * Check auth state: if logged out -> Checkpoint Temporal -> PAUSE & ASK OWNER TO SIGN IN
  * Read visible Flow credit balance & tier limits; compare vs estimated scene credit cost
  * If balance insufficient or unverified -> PAUSE & REQUEST OWNER REVIEW (never buy credits)
         │
         ▼
[5. SCENE-BY-SCENE FLOW GENERATION LOOP (Temporal Checkpointed)]
  For each uncompleted Scene i = 1..K:
    5a. Stage reference image(s) (character / previous scene end-frame) into browser_sandbox/uploads/
    5b. Browser subagent: select/create Flow project -> select Veo/Nano Banana/Gemini Omni + aspect ratio
    5c. Enter Scene i prompt -> verify credit cost badge <= remaining per-scene budget -> Generate
    5d. Poll DOM until video clip completes or errors; record visible credits used
    5e. Trigger Download -> copy downloaded MP4 to CREATOR_OS storage + FFprobe + SHA-256 verify
        (Reject if still-image/corrupt! Never pretend a slideshow is a genuine generated video.)
    5f. Import via MediaIngestionService + mark Scene i `COMPLETED` in DB & Temporal heartbeat
         │
         ▼
[6. CREATOR OS MEDIA ASSEMBLY & QA (Local FFmpeg 9.0.2)]
  * Assemble ordered scene MP4s with transitions (crossfade/cut) -> Multi-Scene EditDecisionList
  * Mix Flow native audio + Creator OS Tamil/English voiceover + BGM + `loudnorm` / audio ducking
  * Burn `Noto Sans Tamil` HarfBuzz word-highlighted ASS subtitles
  * Run RenderQAVerifier + AutonomousCreativeCritic + VersionManager (immutable RenderVersion)
         │
         ▼
[7. APPROVAL & COMPLETION GATE]
  * ExportPackageWorkflow -> ApprovalService (AWAITING_REVIEW, MANUAL_EXPORT)
  * Emit structured Completion Report (scene manifest, credit log, QA scores, clickable local file links)
```

---

## 5. Creator Brain Automation Extensions (Design Only)

Existing `CreatorBrainHandler` ([`service.py`](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/creator_brain/service.py)) and `TaskPlanner` ([`planner.py`](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/creator_brain/planner.py)) already turn Tamil/English/Tanglish prompts into a `TaskPlan` DAG. To plan **complete Flow-backed productions** from one instruction without external LLM API keys:

1. **Skill-Driven Planning Assist (Zero Extra API Keys):** Inside an Antigravity session, the **main Antigravity agent** (running under the Owner's existing Antigravity Pro / Gemini subscription) expands the Owner's high-level prompt into structured JSON containing:
   - `concept` (premise, tone, target language `ta`/`en`/`ta-en`)
   - `characters[]` (`name`, `archetype`, `appearance_description`, `clothing`, `voice_profile`, `visual_seed`)
   - `script` (per-scene headings, visual action, dialogue lines with timing)
   - `scenes[]` (`scene_number`, `flow_mode`: `TEXT_TO_VIDEO | IMAGE_TO_VIDEO | FRAMES_TO_VIDEO | V2V_EDIT`, `flow_model_preference`: `Veo 3.1 | Gemini Omni | Nano Banana`, `aspect_ratio`, `duration_target_sec`, `positive_prompt`, `camera_motion`, `reference_character_names[]`, `continuity_from_prev_last_frame: bool`)
   - `audio_plan` (`keep_flow_native_audio: bool`, `tts_lines[]`, `bgm_mood`, `ducking_enabled`)
   - `editing_plan` (`transitions`, `subtitle_language`, `subtitle_font="Noto Sans Tamil"`)
   - `export_requirements` (`aspect_ratio`, `resolution`, `approval_mode="MANUAL_EXPORT"`)
2. **Backend Persistence:** The plan persists atomically in existing CREATOR OS tables (`Project`, `ContentConcept`, `StoryUniverse`, `CharacterBible`, `Script`, `Storyboard`, `ProductionJob`, plus a new `ProductionExecutionManifest` JSON/table) via shared domain services and `creator-os-operator` MCP tools—so CREATOR OS remains the sole source of truth even if Antigravity restarts.

---

## 6. Antigravity Skill Integration Design (No Separate Browser Agent)

Per Antigravity's customization discovery specification ([`skills.md`](file:///C:/Users/Admin/.gemini/antigravity/builtin/skills/agy-customizations/docs/skills.md)), this workflow will live as a **Workspace Skill** at:

```text
.agents/skills/creator-os-flow-automation/
├── SKILL.md
├── references/
│   ├── flow-ui-playbook.md      # Safe ARIA selectors, wait strategies & credit-check patterns
│   └── error-recovery-matrix.md # Pause conditions (MFA/CAPTCHA/Quota) & retry rules
└── scripts/
    └── stage_media.py           # Safe copy helper: LOCAL_STORAGE_DIR <-> browser_sandbox
```

### How `SKILL.md` Guides the Main Antigravity Agent

- **Activation (`description`):** Triggers when the Owner asks CREATOR OS to produce an automated end-to-end video via Google Flow (e.g., `/flow-produce` or natural-language full production request).
- **Mandatory Step Order:**
  1. Call `creator-os-operator` (`operator_create_project` / plan creation endpoint) to create/load the project and persist the full multi-scene storyboard + `ProductionJob` **before** opening the browser.
  2. Call `operator_get_workflow_status` to check whether an interrupted job already has completed scenes (skip completed scenes cleanly).
  3. Launch **one** `browser` subagent (`Model: "flash"`, `Role: "Google Flow Studio Operator"`) to open `https://flow.google.com` and run an **Auth & Credit Inspection Step** first.
  4. **Strict Pause Rule:** If `browser` reports unauthenticated login (`accounts.google.com`), 2FA/MFA, CAPTCHA, low credits, or billing/upgrade modal → call no generation actions, leave the `browser` subagent idle (preserving tab state), and ask the Owner to intervene manually before resuming via `send_message`.
  5. For each pending scene `i`: stage references cleanly to `browser_sandbox/uploads/`, instruct `browser` via `send_message` to generate **1 verified scene clip** (unless variations explicitly approved within budget), download the `.mp4` (never screenshots posing as video!), verify real motion frames + move/import via `operator_import_local_media` (`MediaIngestionService`), and checkpoint Scene `i` completion.
  6. Run local FFmpeg assembly, Tamil/Tanglish subtitle burn-in, `operator_check_render_qa`, and `operator_submit_for_approval` (`MANUAL_EXPORT` / `AWAITING_REVIEW`), then deliver the final completion report.

---

## 7. Temporal Task Coordination & Durable State Tracking

Extending the Stage 3B Temporal architecture (`workers/workflows/`, [`temporal_client.py`](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/workflows/temporal_client.py)) cleanly separates **durable tracking/post-production** from **interactive browser actions**:

### 7.1 Hybrid Coordination Model (Why Temporal Tracks & Signal-Drives Browser Execution)

Because Antigravity's `browser` subagent runs inside the **IDE host**, a detached Temporal Python worker process cannot directly call `invoke_subagent`. Therefore:
- **Temporal Workflow (`FullAutomationProductionWorkflow`)** acts as the **durable state machine & post-production engine**:
  - Tracks `current_scene`, `completed_scenes[]`, `failed_scenes[]`, `downloaded_assets[]`, `remaining_scenes[]`, `credits_snapshot`, and `flow_project_url` via **Temporal Signals** (`record_scene_generated`, `record_scene_failed`, `record_credit_snapshot`, `pause_for_owner_input`, `resume_production`) and **Temporal Queries** (`get_execution_checkpoint`).
  - Persists mirror state on every signal into PostgreSQL / SQLite WAL (`ProductionJob.state_data_json` + additive `SceneGenerationCheckpoint` records) so queries work even when reading DB directly.
  - Executes all **local CPU/FFmpeg activities** directly inside `workers/worker.py`: `import_flow_downloads_activity`, `synthesize_voice_lines_activity`, `assemble_multi_scene_edl_activity`, `render_final_cut_activity`, `qa_and_critic_activity`, and `export_approval_package_activity`.
- **Antigravity Main Agent** drives the `browser` subagent step-by-step and emits MCP/REST checkpoints (`operator_checkpoint_automation_scene`), guaranteeing idempotent recovery if the IDE, network, or browser restarts.

### 7.2 Persisted Checkpoint Schema per Scene

| Field | Purpose |
| :--- | :--- |
| `production_job_id`, `storyboard_id`, `scene_number` | Links Flow operation cleanly back to CREATOR OS Storyboard & ProductionJob |
| `status` | `PENDING`, `REFS_STAGED`, `FLOW_GENERATING`, `DOWNLOADED`, `IMPORTED`, `FAILED_RETRYABLE`, `PAUSED_OWNER_ACTION`, `SKIPPED` |
| `flow_project_url`, `flow_generation_label`, `model_used` | Records where the asset lives inside Flow and which model (`Veo 3.1`, `Gemini Omni`, `Nano Banana`) ran |
| `downloaded_file_path`, `imported_source_media_id`, `sha256_hash` | Proves real MP4 download + deduplicated ingestion into `SourceMedia` |
| `credits_before`, `credits_after`, `credits_estimated` | Observable credit ledger per scene |
| `attempt_count`, `last_error_code`, `last_error_message` | Prevents blind loops and preserves exact failure diagnostics |

---

## 8. Credit Management & Cost Protection Guardrails

- **Zero Purchases / Zero Paid Upgrades Rule:** The `SKILL.md` and browser prompts explicitly forbid clicking *"Get started"*, *"Google AI Plus/Pro/Ultra"* upgrade buttons, credit top-up links, or payment screens (`payment hosts` are also host-blocked in `BROWSER_HOST_FACTS`).
- **Pre-Flight Balance Check:** Before Scene 1 is submitted, the `browser` subagent must inspect any visible Flow credit indicator / plan badge and report it cleanly:
  - Example policy checks: `credit_reserve_floor` (e.g., keep at least `N` credits untouched if configured), `max_credits_per_job`, and `max_variations_per_scene = 1` default unless Owner overrides.
- **Peak-Hour / Free-Tier Throttle Detection:** If Flow displays a queue pause, daily cap, or *"credit count unavailable"*, the agent **must not guess** cost and must ask the Owner before spending unverified credits (unless the Owner explicitly configured *"proceed up to K scenes"*).
- **Per-Scene Ledger:** Observable credits before/after each scene log into `CostRecord` (`provider_name="google_flow_web"`, `task_type="VIDEO_GEN"`, `tokens_or_units=credits_delta`, `cost_usd=0.0` for included subscription credits).

---

## 9. Download, Integrity Verification & CREATOR OS Import Pipeline

Every clip produced via Google Flow passes a strict **4-stage ingestion gate** so fake/corrupt files or slideshows never slip through:

1. **Deterministic Download Capture:** Inside the `browser` subagent, clicking Download uses `page.waitForEvent('download')` and saves the file into the browser sandbox download directory with explicit filename logging (`scene_<NN>_<uuid>.mp4`).
2. **Allowlisted Sandbox Transfer:** The main agent moves/copies the verified download into an allowlisted CREATOR OS staging folder inside `settings.LOCAL_STORAGE_DIR` (compliant with [`SafeMediaDirectoryRegistry`](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/bridge/documentation.py#L168-L281)), checking `file_size > 0` and `.mp4`/`.webm`/`.mov` extension.
3. **Genuine Motion Verification (`FFprobe` + Integrity Check):** Before registering, [`MediaIngestionService.import_local_media`](file:///c:/Users/Admin/Music/creator%20v1/backend/app/modules/media/ingestion_service.py#L53-L240) runs `FFprobeExtractor` + a **frame-motion verification check** (`nb_frames > 1`, `duration_seconds >= 1.0`, valid `video_codec`) and computes **SHA-256 deduplication**:
   - **Zero-Misrepresentation Policy:** Static images (`image-generator` outputs or PNGs) can **only** serve as reference frames or storyboard previews and are **never** labeled or counted as generated video scenes unless Flow actually produced an animated video stream.
4. **Multi-Scene Local Assembly (`FFmpeg 9.0.2`):** CREATOR OS stitches the imported scene `SourceMedia` clips into a multi-scene `EditDecisionList`, blends dialogue/BGM/SFX with `loudnorm`, burns Tamil/Tanglish ASS subtitles (`Noto Sans Tamil`), executes `RenderQAVerifier` + `AutonomousCreativeCritic`, and creates an immutable `RenderVersion` + `MANUAL_EXPORT` package in **Approval Center**.

---

## 10. Failure Recovery Matrix

| Failure Mode | Detection Signal | Automated / Safe Recovery Behavior |
| :--- | :--- | :--- |
| **Unauthenticated / Expired Google Session (`HTTP 401`, Sign-In page)** | Redirect to `accounts.google.com` or Flow `/about` unauth banner | Temporal state saved (`PAUSED_AUTH_REQUIRED`); browser tab left open; ask Owner to sign in in UI, then resume exact pending scene via `send_message`. |
| **MFA / CAPTCHA Challenge** | Visible OTP/authenticator/CAPTCHA widget or `blocked_origins` auth gate | **Never bypass.** Immediately halt automation, preserve Temporal checkpoint, ask Owner to solve in browser pane, then resume. |
| **Mid-Run Generation Timeout (Slow Queue)** | Flow spinner remains active past timeout (e.g., 180s) | Poll Flow History/Project gallery on reload first **before** re-submitting—if Flow completed asynchronously in background, download existing clip instead of burning duplicate credits! |
| **Flow Safety/Content Policy Rejection** | Policy error toast/banner visible in Flow DOM | Record failure in `SceneGenerationCheckpoint` (`FAILED_POLICY`); ask Creator Brain/Owner to soften scene wording; max 1–2 safe rewrites only with consent. |
| **Credit Exhausted / Quota Reached** | "Out of credits" / upgrade CTA modal | Record remaining scenes (`PENDING`); never click upgrade/purchase; pause job cleanly and report completed vs. remaining scenes to Owner. |
| **IDE Crash or Temporal Worker Restart** | Incomplete `ProductionJob` on startup (`status in ["RUNNING","PAUSED"]`) | Skill inspects `operator_get_workflow_status` + `SceneGenerationCheckpoint`; skips all scenes already marked `IMPORTED` with valid SHA-256 on disk and resumes strictly from first `PENDING` scene. |

---

## 11. Security & Governance Boundaries

1. **No Credential or Token Harvesting:** Neither the Skill, CREATOR OS backend, nor any script ever reads browser cookie stores, extracts Google OAuth/SAPISID session headers, or calls undocumented Flow endpoints directly.
2. **RBAC Isolation (`creator-os-operator`):** Existing Stage 3B scopes apply (`OPERATOR` executes automation & import tools; `STRATEGIC_REVIEWER` cannot invoke write tools; `ApprovalService` strictly blocks `OPERATOR` from self-approving releases via `ApprovalSecurityError`).
3. **Path Containment & Secret Redaction:** Browser uploads come strictly from caller-staged `<ArtifactDir>/browser_sandbox/uploads/`, downloads ingest strictly through `SafeMediaDirectoryRegistry` + `MediaIngestionService`, and prompt/error logs pass through CREATOR OS's secret-redacting logger.
4. **Honest Reporting:** Every automated report distinguishes AI-generated video clips (`Veo 3.1` / `Gemini Omni`) from local still references (`Nano Banana` / `image-generator`) and reports any skipped/paused/failed scenes explicitly.

---

## 12. Actual Limitations (Verified & Transparent)

1. **Manual Login & Session Boundary:** Automated headless overnight runs without human presence are **fragile** whenever Google requires interactive sign-in, 2FA, or re-authentication inside Antigravity's Chromium webview.
2. **DOM Selector Coupling:** Google Flow (`AiSandboxAngularFrontend`) is a live consumer web app without a public DOM stability SLA. UI layout updates by Google can break button/textarea selectors and require periodic maintenance in `SKILL.md` / `flow-ui-playbook.md` (mitigated via Playwright accessibility role locators & visual HUD fallback).
3. **Subscription Credit & Peak-Hour Caps:** Output throughput is capped by your Google Flow plan allowance (monthly credits + possible peak-hour queue limits on Free/lower tiers) and generation latency (~30s–180s per clip).
4. **No Batch Headless API Semantics:** Generation must run sequentially/small-batch inside the interactive Chromium webview rather than parallel 20-worker GPU queues.
5. **Local Rendering Speed:** Final multi-scene FFmpeg encoding, HarfBuzz Tamil subtitle burn-in, and audio mixing run on the Windows PC’s CPU (Intel UHD 620, 4 cores / 8 threads)—fast enough for 30–90s vertical/16:9 cuts, though 1080p multi-filter exports will take proportionate CPU seconds.
6. **Workspace Read/Write Isolation Until Implementation:** Temporal workflows cannot invoke Antigravity's `browser` subagent autonomously while no Antigravity agent session is active; execution is initiated and driven within an active Antigravity session.

---

## 13. Acceptance Test Plan (For Post-Authorization Execution)

Do **not** run credit-consuming tests until the Owner authorizes implementation and approves exact credit budget:

1. **Gate 1 — Unit & Contract Tests (\$0 / 0 Credits):**
   - Test Creator Brain full-manifest planner (`Concept` + `CharacterBible` + `Script` + `Storyboard` + `AudioPlan` + `EditingPlan`) across Tamil (`ta`), English (`en`), and Tanglish (`ta-en`).
   - Test Temporal `FullAutomationProductionWorkflow` checkpoint persistence, signal handling (`record_scene_generated`, `pause_for_owner_input`), and crash/resume deduplication (asserting completed scenes are skipped cleanly).
   - Test credit-guardrails (zero-credit / exceeding `max_credits_per_job` / upgrade-modal abort) using mocked browser telemetry & `ApprovalSecurityError` Section 20 checks.
   - Test corrupted/still-image rejection inside `MediaIngestionService` (verifying static images never pass off as generated video scenes).
2. **Gate 2 — Interactive Browser Auth & Read-Only Workspace Audit (0 Credits):**
   - Owner manually signs into `https://flow.google.com` in the open `browser` subagent pane.
   - Agent captures exact post-login project creation button, model switcher (`Veo 3.1`, `Gemini Omni`, `Nano Banana`), reference uploader selector, credit counter text, and download button behavior into `flow-ui-playbook.md` **without** clicking Generate.
3. **Gate 3 — Single-Scene Controlled E2E Smoke Test (Minimal Owner-Approved Credits):**
   - Execute 1 short prompt through `.agents/skills/creator-os-flow-automation/SKILL.md` → generate 1 clip in Flow → download MP4 → `MediaIngestionService` import → FFmpeg Tamil subtitle overlay + loudnorm → `RenderQAVerifier` PASS → Approval Center (`AWAITING_REVIEW` + `MANUAL_EXPORT`).
4. **Gate 4 — Interruption & Resume Recovery Test (Minimal Credits):**
   - Produce a 2-scene project; after Scene 1 downloads and imports, simulate interruption (kill worker / stop turn); resume workflow and verify Scene 1 is **not regenerated** (0 extra credits spent on Scene 1), Scene 2 completes, and both scenes stitch seamlessly via FFmpeg.
