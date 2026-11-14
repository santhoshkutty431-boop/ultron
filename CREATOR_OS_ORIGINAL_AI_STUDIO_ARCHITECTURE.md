# CREATOR OS — ORIGINAL AI FILMMAKING PLATFORM
## PRODUCT ARCHITECTURE AND FOUNDATION

**Document Type:** Read-Only Architectural Design Specification (No code modified, no packages installed, no GPU provisioned)  
**Product:** CREATOR OS — Original AI Creative Studio & Filmmaking Platform  
**Authors:** Owner & Antigravity Pro  
**Baseline Codebase Branch:** `feature/creator-os-stage-3b` (`3413f68`)  
**UX Inspiration Note:** Google Flow is referenced strictly as creative-workflow inspiration (shot-level generation, start/end keyframes, character/object ingredients, scene builder sequence assembly). CREATOR OS builds and owns its entire application, UI, orchestrator, and gateway independently with **zero integration or runtime dependency on Google Flow**.

---

## 1. Executive Summary & Core Product Objective

CREATOR OS evolves from its verified Stage 3B automation foundation (Temporal durable workflows, 33-tool `creator-os-operator` MCP server, Creator Brain, Story Universe, FFmpeg renderer, and Approval Center) into an **original, provider-neutral AI filmmaking studio**.

A creator enters a single premise, script, voice note, or visual reference in Tamil, English, or Tanglish (`ta-en`) and develops a complete production—story bible, locked characters, keyframes, generated shots, dialogue voices, synchronized Foley/music, multi-scene timeline assembly, quality checks, and immutable Approval-Center-ready renders—inside CREATOR OS.

### 1.1 Product Ownership Boundaries

| Layer | Owner | Status & Licensing Posture |
| :--- | :--- | :--- |
| **CREATOR OS Application & Source Code** (`backend/`, `apps/web/`, `workers/`, `packages/`) | **Owner (Proprietary)** | 100% original product source code authored by Owner & Antigravity Pro |
| **Creative Studio UI, Timeline, Scene Builder & Shot Inspector** | **Owner (Proprietary)** | Built inside Next.js `apps/web/` (`OriginalStudioView` evolution + shared types) |
| **Creator Brain (`CreatorBrainHandler`, Planner, Memory, Policy)** | **Owner (Proprietary)** | Central planning & conversational editing brain (no competing AI brain allowed) |
| **Story & Character Bibles (`StoryUniverse`, `CharacterBible`, `ClueTracker`)** | **Owner (Proprietary)** | World rules, visual seeds, character reference packs, voice profiles, continuity checks |
| **Scene, Timeline & Render Pipeline (`Storyboard`, `EditDecisionList`, `FFmpegRenderer`)** | **Owner (Proprietary)** | Multi-shot EDL assembly, cross-fades, bilingual ASS subtitles, audio mixing, QA |
| **Provider-Neutral Model Gateway & Cost Router** | **Owner (Proprietary)** | Unified abstraction swapping video/image/audio engines via config & adapters |
| **Durable Orchestration & Unified Operator (`Temporal`, `creator-os-operator` MCP)** | **Owner (Orchestration)** | Workflow definitions, heartbeats, retries, RBAC, audit logging, Section 20 approval gates |
| **Third-Party Foundation Model Weights & Inference Backends** | **Upstream Creators** | Strictly third-party weights (`Wan 2.2`, `LTX-2.5`, `FLUX.1`, `Qwen3-TTS`, `Kokoro`, `ACE-Step`, etc.) consumed under each checkpoint's verified license—never claimed as proprietary |

### 1.2 Coverage of the 17 Required Experience Pillars

| # | Required Capability | Architecture Realization in CREATOR OS | Primary Existing Anchor |
| :- | :--- | :--- | :--- |
| 1 | **Prompt-to-Image** | Keyframe, concept art, background plate & character turnaround generation (`FLUX.1 [schnell]`, `Qwen-Image`, `SDXL`) | `ProviderRegistry` (`image`), `AnimationAsset` |
| 2 | **Prompt-to-Video** | Text-to-video shot synthesis (`Wan 2.2 TI2V-5B / T2V-A14B`, `LTX-2.5`) via remote GPU gateway | `ProviderRegistry` (`video`), `Storyboard` |
| 3 | **Image-to-Video** | Animating locked keyframes, storyboards & character plates (`Wan 2.2 I2V-A14B / TI2V-5B`, `LTX-2.5 I2V`) | `Storyboard.generated_asset_id`, `AnimationAsset` |
| 4 | **Video-to-Video Transformation** | Style restyling, subject replacement, inpainting, outpainting & reframing (`Wan 2.2 VACE` / `Wan2.2-Animate` Replace & Move) | `SourceMedia`, `MediaAsset` |
| 5 | **Start-Frame & End-Frame Control** | Keyframe interpolation (`Wan 2.2 FLF2V` / `LTX-2.5` keyframe conditioning) between two locked `GenerationAsset` frames | `Storyboard`, `GenerationTake` (new) |
| 6 | **Character Reference Images** | Multi-angle face/outfit/turnaround reference sheets + voice reference clip per character (`reference_pack_json`) | `CharacterBible.reference_asset_id`, `MediaAsset` |
| 7 | **Persistent Character Consistency** | Dual-layer identity lock: visual conditioning (reference images / IP-Adapter / Stand-in / per-character LoRA + `visual_seed`) + continuity validation | `StoryUniverseManager`, `CharacterBible` |
| 8 | **Story & Storyboard Creation** | Multi-language premise → emotional arc → script → shot list (`WIDE_ESTABLISHING`, `CLOSE_UP_REACTION`, etc.) with camera & audio cues | `ConceptEngine`, `AutonomousScriptwriter`, `StoryboardPlanner` |
| 9 | **Multi-Scene Production** | Ordered Scene Graph grouping multi-shot `Storyboard` units into episodes/sequences with shared world rules & transitions | `Episode`, `Storyboard`, `SceneSequence` (new) |
| 10 | **Multiple Generation Variations** | Batched `N=1..4` take generation per shot (varied seeds/tiers) with side-by-side picker & active take promotion | `GenerationBatch` / `GenerationTake` (new) |
| 11 | **Conversational Editing** | Multi-turn natural-language instructions ("make lighting golden hour", "regenerate shot 2 closer", "swap line to Tanglish") routed through `CreatorBrainHandler` | `CreatorBrainHandler`, `CreatorPlan` |
| 12 | **Scene Builder** | Sequence assembly workspace chaining promoted shot clips with transitions (`cut`, `crossfade`, `match_cut`), camera continuity & pacing controls | New `SceneBuilder` tab + `TimelineTrack` / `TimelineClip` (new) |
| 13 | **Visual Timeline** | Multi-track NLE timeline (Video A/B, Dialogue Voice, SFX/Ambient, Music, Bilingual Subtitles) compiling down to deterministic FFmpeg filtergraphs | `EditDecisionList` extension + `TimelineClip` |
| 14 | **Voice & Audio Production** | Character-bound TTS/cloning (`Qwen3-TTS`, `Kokoro-82M`, `Chatterbox`), native A/V audio (`LTX-2.5`), background score (`ACE-Step`), SFX & FFmpeg `loudnorm` / ducking | `ProviderRegistry` (`speech`), `EDLService` audio fields |
| 15 | **Video Extension & Scene Continuation** | Last-frame extraction → seeded continuation shot or LTX-2.5 keyframe extension, stitched seamlessly in Scene Builder | `ExtensionWorkflow` + FFmpeg frame extractor |
| 16 | **Generation History & Version Control** | Immutable lineage tree (`parent_take_id`, prompt, seed, model, checkpoint hash, parameters, cost, SHA-256) + immutable `RenderVersion` snapshots | `GenerationTake` (new), `RenderVersion` |
| 17 | **Rendering & Export** | Local FFmpeg 9.0.2 compilation, multi-aspect deliverables (`16:9`, `9:16`, `1:1`), automated QA (`RenderQAVerifier`), Critic evaluation & Section 20 Approval Center `MANUAL_EXPORT` package | `RenderJobService`, `FFmpegRenderer`, `ApprovalService` |

---

## 2. Existing Codebase Audit: Reuse vs. Generative Gaps

Inspecting the actual CREATOR OS Stage 3B codebase shows that **most of the control plane already exists**, while **generative inference & multi-track sequence assembly** are the missing layers:

### 2.1 Existing Foundations Ready to Reuse Immediately

- **Control Plane & Intent (`backend/app/modules/creator_brain/`):** `CreatorBrainHandler` (`service.py`), `IntentParser` (`intent.py`), `TaskPlanner` (`planner.py`), `PolicyEngine` (`policy.py`), `MemoryManager` (`memory.py`), `TraceRecorder` (`traces.py`), and `ProviderRegistry` (`provider_registry.py`) already handle Tamil/English/Tanglish commands, RBAC checks, and truthful provider readiness reporting (`CONFIGURED` vs `NOT_CONFIGURED`).
- **Story & Continuity Core (`backend/app/modules/story_universe/manager.py`, `backend/app/db/models.py`):** `StoryUniverse`, `CharacterBible` (including `appearance_description`, `clothing_and_accessories`, `personality_traits`, `voice_profile_json`, `expressions_json`, `visual_seed`, `reference_asset_id`), `Episode`, `ClueTracker`, `ContentConcept`, `Script`, and `Storyboard` already model persistent storytelling.
- **Cost Governance (`backend/app/modules/cost_router/model_router.py`):** `ModelRouter`, `ModelProfile`, `CostRecord`, and `check_budget_limit` provide per-project spending caps and cost ledger tracking.
- **Orchestration & Operator Surface (`backend/app/modules/workflows/temporal_client.py`, `workers/worker.py`, `backend/app/modules/bridge/mcp_adapter.py`):** `TemporalWorkflowService` handles non-blocking workflow dispatch, poller verification, heartbeats, crash recovery, and deterministic workflow IDs. `creator-os-operator` exposes 33 RBAC-scoped tools (`12 bridge_*`, `21 operator_*`).
- **Rendering, QA, & Approval (`backend/app/modules/rendering/`, `backend/app/modules/approval/service.py`):** Local FFmpeg 9.0.2 renders clips, `RenderQAVerifier` probes technical streams, `VersionManager` produces immutable `RenderVersion` records with SHA-256, and `ApprovalService` enforces `AWAITING_REVIEW` + `MANUAL_EXPORT` Section 20 protection (`ApprovalSecurityError` if an `OPERATOR` tries to self-approve).
- **Frontend Scaffold (`apps/web/src/components/OriginalStudioView.tsx`, `Sidebar.tsx`, `src/app/page.tsx`):** `OriginalStudioView` already connects to `/api/v1/creative/universes/*`, `/api/v1/creative/characters`, `/api/v1/creative/concepts/*`, and `/api/v1/creative/production/start-animation`, while `Sidebar.tsx` already reserves navigation slots including `original_studio`, `idea_studio`, `editor`, `asset_library`, `approval_center`, and `cost_usage`.

### 2.2 Real Architectural Gaps to Address (No Modification Yet)

1. **Generative Engine Replacement (`animation/production_engine.py`):** Today, `AnimationProductionEngine` draws procedural 2D shapes using Pillow (`PIL.ImageDraw`) and FFmpeg Ken-Burns filters. It contains **no diffusion gateway** for neural images, photorealistic/stylized video, I2V, FLF2V, V2V, or neural SFX/music.
2. **Single-Clip EDL vs. Multi-Scene NLE Timeline (`EditDecisionList`):** Currently, `EditDecisionList` models a single trim range (`start_time`, `end_time`) over one `SourceMedia` with one optional `background_music_asset_id`. Multi-scene filmmaking requires ordered multi-clip sequences, transitions, multiple audio stems, and per-shot lip-sync/dialogue tracks.
3. **Simulated Progress UI (`OriginalStudioView.tsx` lines 167–180):** Progress updates in `OriginalStudioView` currently rely on client-side `setTimeout` steps instead of live polling/SSE streaming of `ProductionJob.heartbeat_detail`, `progress_percent`, and `GenerationTake` variation previews.
4. **Provider & License Awareness (`ProviderRegistry` / `ModelRouter`):** `ProviderRegistry` currently models static API-key strings (`TEXT_MODEL_API_KEY`, `IMAGE_PROVIDER_API_KEY`, `VIDEO_PROVIDER_API_KEY`, `SPEECH_PROVIDER_API_KEY`) and hardcoded legacy defaults (`dall-e-3`, `video-gen-v1`). It lacks remote self-hosted GPU endpoint health/VRAM telemetry, model capability manifests, and automated commercial license gates.
5. **No Remote GPU Execution Client:** Because this PC has Intel UHD 620 and zero CUDA, CREATOR OS needs an explicit asynchronous **Remote Inference Transport** (Temporal activity -> HTTPS/mTLS worker queue -> artifact pull + SHA-256 verification) so large models never execute on the local Windows GPU.

---

## 3. Creative Studio Interface Design (`CREATOR OS Studio`)

CREATOR OS will upgrade `OriginalStudioView` + the reserved `editor` workspace inside `apps/web/` into a unified **CREATOR OS Studio** (`original_studio`), keeping existing visual design tokens (`bg-surface-900`, `bg-surface-850`, `border-surface-800`, `brand-500`) and strict Next.js static compatibility.

### 3.1 Workspace Layout Blueprint

```text
+---------------------------------------------------------------------------------------------------+
| HEADER: Project Selector | Universe & Episode | Hardware Mode (CPU Control + GPU Node Status)     |
| Budget Meter ($0.42 / $5.00 cap) | Approval Status Badge | Operator Copilot Toggle               |
+------------------------+------------------------------------------------+-------------------------+
| LEFT DOCK (280px)      | CENTER STAGE (Flexible)                        | RIGHT INSPECTOR (320px) |
| [Tabs]                 |                                                |                         |
| 1. Characters Library  | TOP: Mode Switcher                             | SELECTED ITEM PANEL     |
|    - Identity cards    |   [Story & Board] [Shot Studio] [Scene Builder]|                         |
|    - Ref images (up to |                                                | Generation Settings     |
|      4 angles/character| VIEW A: Preview Monitor (16:9 / 9:16 toggle)   | - Task: T2I / T2V /     |
|    - Voice sample +    |   - Video/Image canvas, safe zones, timecode   |   I2V / V2V / FLF2V /   |
|      seed lock badge   |   - Frame capture -> Set Start / Set End Frame |   Extend / Audio        |
|                        |   - Multi-take grid (4 variations side-by-side)| - Model Profile & Tier  |
| 2. Reference Media     |   - Quick Compare (A vs B slider)              |   (Draft / Standard /   |
|    - Start Frame slot  |                                                |    Hero)                |
|    - End Frame slot    | MIDDLE: Prompt Composer & Conversational Edit  | - Duration, FPS, Aspect |
|    - Style / Motion    |   - Structured Prompt (Subject/Camera/Lighting)| - Seed Lock / Steps     |
|      Reference slot    |   - @Character & @Asset chip autocomplete      | - Character Locks [x]   |
|    - Allowed local     |   - "Revise via Creator Brain" chat bar        | - Est. Cost + ETA       |
|      uploads/scans     |                                                |                         |
|                        | BOTTOM: Unified Timeline / Storyboard Deck     | Version History & Diff  |
| 3. Asset Library       |   - Storyboard view: Drag-reorder shot cards   | - Tree of Takes (v1..v4)|
|    - Generated Images  |   - Visual Timeline view: Multi-track NLE      | - Seed/Prompt diff      |
|    - Generated Clips   |     * V1 Primary Video Clips + Transitions     | - Restore / Branch      |
|    - Dialogue/SFX/Music|     * V2 Overlays / Reframe Plates             |                         |
|    - Prompts/Checksums |     * A1 Dialogue (per-character TTS/cloned)   | Generation Queue        |
|                        |     * A2 Synchronized SFX & Ambience           | - Live Temporal status  |
|                        |     * A3 Background Score (with ducking curve) | - Heartbeat & stage     |
|                        |     * S1 Bilingual Subtitles (ta / en / ta-en) | - Cancel / Retry        |
+------------------------+------------------------------------------------+-------------------------+
| FOOTER BAR: FFmpeg Compile Draft/Final | Critic Review Score | Export & Send to Approval Center  |
+---------------------------------------------------------------------------------------------------+
```

### 3.2 Component Mapping for the 12 Required UI Modules

1. **Prompt Composer:** Rich prompt editor supporting `@character` and `#shot_style` tags, Tamil/English/Tanglish auto-translation preview for diffusion encoders, negative prompt drawer, and **"Enhance via Creator Brain"** button backed by `/api/v1/creator/command`.
2. **Reference Media Panel:** Drag-and-drop staging slots for **Start Frame**, **End Frame**, **Style Reference**, **Motion Reference (V2V)**, and **Voice Clone Reference** (`WAV`/`MP3`). Any frame from an existing video take can be promoted to **End Frame -> Next Shot Start Frame** in one click for seamless **Scene Continuation**.
3. **Character Library:** Evolved from the existing Character section in `OriginalStudioView.tsx`. Displays each `CharacterBible` with portrait turnaround thumbnails, locked `visual_seed`, multi-reference images, assigned voice model (`Qwen3-TTS` / `Kokoro-82M`), expression presets, and **"Verify Continuity"** badge.
4. **Asset Library:** Filterable media browser (`Generated Images`, `Video Takes`, `Voice Lines`, `SFX & Music`, `Imported Footage`) sourced from `MediaAsset`, `AnimationAsset`, and `GenerationTake`, with SHA-256 verification status and license tag (`APACHE_2_0`, `MIT`, `COMMUNITY_LT_10M`, `PROPRIETARY_OUTPUT`).
5. **Storyboard View:** Synchronized visual board bound to `Storyboard` rows—each card shows shot number, camera direction, dialogue line, emotional target, linked characters, start/end keyframe thumbnails, and a single-click **"Generate Keyframe"** / **"Animate Shot"** trigger.
6. **Scene Builder:** Bridges Storyboard shots into ordered cinematic sequences. Creators drag takes into scene slots, choose transition style (`Cut`, `Crossfade 0.5s`, `Dissolve`, `Extend Previous Tail`), adjust per-shot duration (`3s–10s`), and trigger **"Assemble Scene Cut"** without losing source takes.
7. **Generation Settings:** Explicit hardware-safe selector exposing **Quality Tier** (`DRAFT_FAST` quantized 4–8 steps vs `HERO_MASTER` high-precision), resolution (`480p`, `720p`, `1080p upscaled`), aspect ratio (`16:9`, `9:16`, `1:1`, `4:5`), `N` variations (`1–4`), seed control (`random` vs `locked`), and **Pre-Flight Cost + GPU Time Estimate**.
8. **Video Preview:** HTML5 / MSE proxy player with frame-by-frame stepping (`←`/`→`), A/B variation split comparison, aspect safe-zone overlays (Reels/Shorts/16:9 cinema guides), audio waveform scrub, and **"Grab Current Frame"** action.
9. **Editing Timeline (Visual Timeline):** Dedicated NLE component (shared between `OriginalStudioView` Timeline mode and `editor` ScreenId) displaying synchronized tracks (`V1`, `V2`, `A1-Dialogue`, `A2-SFX`, `A3-Music`, `S1-Subtitles`) compiled deterministically via local **FFmpeg 9.0.2**.
10. **Version History:** Non-destructive branching tree showing every `GenerationTake`, parameter delta (prompt edit, seed, model checkpoint), Critic score, and one-click **Rollback / Fork**.
11. **Generation Progress:** Live panel polling `/api/v1/studio/jobs/{id}` (and optional WebSocket/SSE stream) displaying Temporal workflow state (`QUEUED`, `WAITING_FOR_GPU_WORKER`, `DIFFUSING_STEP_12_OF_30`, `TRANSFERRING_ARTIFACT`, `FFMPEG_COMPOSITE`), live heartbeats, retry counters, and elapsed cost.
12. **Export & Approval Controls:** Triggers `ClipRenderingWorkflow` / `ExportPackageWorkflow` → runs `RenderQAVerifier` → creates immutable `RenderVersion` → routes strictly to **Approval Center** (`ApprovalRequest.status == "AWAITING_REVIEW"`, `publishing_mode == "MANUAL_EXPORT"`). No unapproved auto-publishing paths exist.

---

## 4. Data Model & Storage Architecture

### 4.1 Additive Extensions to Existing Tables (SQLite WAL & PostgreSQL 15 Compatible)

All schema additions follow the Stage 3B dual-engine pattern in `backend/app/db/migrations.py` (`upgrade_core_schema`, preserving existing tables and data):

| Existing Table | Proposed Additive Columns | Purpose |
| :--- | :--- | :--- |
| `character_bibles` | `reference_pack_json` (JSON), `lora_artifact_id` (String 36 nullable), `voice_clone_asset_id` (String 36 nullable), `identity_lock_mode` (String 32 default `'REF_AND_SEED'`) | Stores up to 4 multi-angle reference images, optional character LoRA metadata, and target voice sample for multi-scene identity persistence |
| `storyboards` | `scene_sequence_id` (String 36 nullable index), `start_frame_asset_id` (String 36 nullable), `end_frame_asset_id` (String 36 nullable), `motion_ref_asset_id` (String 36 nullable), `active_take_id` (String 36 nullable), `negative_prompt` (Text nullable), `generation_params_json` (JSON nullable) | Connects every storyboard shot cleanly to start/end keyframes, V2V motion references, and the promoted winning generation take |
| `provider_configs` | `endpoint_url` (String 512 nullable), `provider_type` (String 50: `'LOCAL_CPU'`, `'REMOTE_GPU_SELF_HOSTED'`, `'MANAGED_API'`), `license_type` (String 64), `vram_required_gb` (Float nullable), `supports_capabilities_json` (JSON nullable) | Tracks remote GPU worker URLs, VRAM constraints, capabilities (`T2V`, `I2V`, `V2V`, `FLF2V`, `TTS`, `SFX`, `MUSIC`), and license compliance metadata |
| `edit_decision_lists` | `scene_sequence_id` (String 36 nullable), `timeline_schema_version` (Integer default 1), `compositor_mode` (String 32 default `'SINGLE_CLIP'`) | Distinguishes legacy single-clip Shorts EDLs (`SINGLE_CLIP`) from multi-track Studio compositions (`MULTI_TRACK`) without breaking Long-to-Shorts workflows |

### 4.2 New Original Filmmaking Tables

1. **`model_profiles` (`backend/app/db/models.py`):** Persisted catalog backing `ModelRouter` (synced with checked configuration): `id`, `model_key` (e.g., `wan2.2-ti2v-5b-fp8`), `display_name`, `upstream_owner` (explicitly attributing Third Party), `task_types_json` (`["T2V","I2V","FLF2V"]`), `license_id` (`APACHE_2_0`, `LTX_COMMUNITY_LT_10M`, `MIT`, `CC_BY_NC`, `NON_COMMERCIAL`), `commercial_allowed` (Boolean), `vram_min_gb`, `disk_size_gb`, `default_cost_per_sec_usd`, `checkpoint_sha256`, `status`.
2. **`generation_batches`:** Tracks one user request producing `N=1..4` variations: `id`, `project_id`, `storyboard_id` (nullable), `production_job_id` (nullable), `parent_batch_id` (for conversational edits), `task_type` (`T2I`, `T2V`, `I2V`, `V2V`, `FLF2V`, `EXTEND`, `TTS`, `SFX`, `MUSIC`), `quality_tier` (`DRAFT`, `STANDARD`, `HERO`), `prompt_final`, `negative_prompt`, `input_refs_json` (start/end frame IDs, character IDs, source video ID), `model_key`, `variation_count`, `estimated_cost_usd`, `actual_cost_usd`, `status`, `created_at`.
3. **`generation_takes`:** Immutable record of each generated candidate image/video/audio variation: `id`, `batch_id`, `project_id`, `take_index`, `parent_take_id` (lineage root for versioning & conversational edits), `media_asset_id` (FK → `media_assets.id`), `preview_thumbnail_asset_id`, `seed`, `duration_seconds`, `width`, `height`, `fps`, `inference_seconds`, `worker_node_id`, `params_json`, `qa_status`, `critic_score`, `is_promoted` (Boolean), `sha256_hash`, `created_at`.
4. **`scene_sequences`:** Groups ordered shots into a Scene or Episode assembly: `id`, `project_id`, `episode_id` (nullable), `title`, `target_aspect_ratio`, `target_resolution`, `fps`, `status`, `created_at`, `updated_at`.
5. **`timeline_tracks` & `timeline_clips`:** Multi-track NLE representation feeding `FFmpegRenderer`:
   - `timeline_tracks`: `id`, `edl_id` (FK → `edit_decision_lists.id`), `track_index`, `track_type` (`VIDEO`, `OVERLAY`, `VOICE`, `SFX`, `MUSIC`, `SUBTITLE`), `label`, `is_muted`, `is_locked`, `gain_db`.
   - `timeline_clips`: `id`, `track_id`, `asset_id` (FK → `media_assets.id` or `source_media.id`), `take_id` (nullable), `timeline_start_sec`, `timeline_end_sec`, `source_in_sec`, `source_out_sec`, `transition_in` (`NONE`, `CROSSFADE`, `WIPE`, `CUT`), `transition_duration_sec`, `volume`, `effects_json` (e.g., color LUT, crop, speed).
6. **`conversational_edit_turns`:** Stores multi-turn Creator Brain refinement history scoped to a project/scene/take: `id`, `project_id`, `target_type` (`PROJECT`, `STORYBOARD`, `TAKE`, `TIMELINE`), `target_id`, `actor_id`, `user_message`, `parsed_intent_json`, `applied_plan_id`, `resulting_batch_id`, `created_at`.

### 4.3 Shared Content-Addressed Local Storage Layout

All assets stay inside `settings.LOCAL_STORAGE_DIR` (`SafeMediaDirectoryRegistry` compliant):

```text
<LOCAL_STORAGE_DIR>/
  projects/<project_id>/
    media/                       # Imported source footage + FFprobe proxies
    characters/<character_id>/   # Turnaround PNGs, reference sheets, voice clone WAV
    generations/<batch_id>/      # Remote worker downloaded takes + thumbnails + manifest.json
    scenes/<scene_id>/           # Assembled scene intermediate clips
    renders/<edl_id>/v<N>/       # Immutable RenderVersion MP4 + QA JSON
    exports/<approval_id>/       # MANUAL_EXPORT sealed ZIP packages
```

---

## 5. Model Strategy & Comprehensive Comparative Evaluation

To preserve product independence and optimize quality per dollar, CREATOR OS separates models by modality behind a single **Provider-Neutral `GenerationGateway`**. No model weights live inside CREATOR OS application code, and every upstream project retains its own license obligations.

### 5.1 Video Generation & Editing Models

| Metric | **Wan 2.2 `TI2V-5B`** (Alibaba Tongyi) | **Wan 2.2 `T2V-A14B` / `I2V-A14B` MoE** | **Wan 2.2 `VACE` & `Animate`** | **LTX-2.5 (`22B` + Gemma 4 `12B`)** (Lightricks) |
| :--- | :--- | :--- | :--- | :--- |
| **Architecture** | 5B dense DiT + high-compression 16×16×4 VAE | MoE 27B total (~14B active per step; high/low noise experts) | Unified Video Condition Unit + Context Adapter / Move & Replace | 22B Audio-Video DiT + Gemma 4 12B text encoder + diffusion video decoder |
| **Text-to-Video** | Yes (`720p @ 24fps`) | Yes — flagship cinematic quality (`480p / 720p`) | Yes (via conditioned VACE pipeline) | Yes — **with native synchronized audio in same pass** |
| **Image-to-Video** | Yes (unified TI2V checkpoint) | Yes (`I2V-A14B`, strong physics & low warp) | Yes (reference-conditioned & pose driven) | Yes (supports I2V & keyframe conditioning) |
| **Start & End Frame** | Yes (`FLF2V` latent conditioning) | Yes (`FLF2V` across MoE experts) | Yes (frame & mask conditioning natively) | Yes (keyframe conditioning & scene extension) |
| **Video Editing / V2V** | Limited (latent init noise only) | Limited | **Best in class**: Reframe, Outpaint, Inpaint, Character Replace/Move | Video continuation / multishot extension |
| **Native Audio Output** | **No** (video only) | **No** (video only) | **No** (video only) | **Yes — simultaneous dialogue, SFX & ambient audio** |
| **Character Consistency** | Moderate (ref image + seed) | Strong (especially I2V + Stand-in/LoRA) | **Very Strong** (`Animate Replace` + character reference inputs) | Strong within **native multishot cuts** (voice + face consistency) |
| **VRAM (Quantized / Native)** | ~12–24 GB (FP8/BF16 on single 24GB RTX 4090 feasible) | ~20–24 GB (FP8 + CPU offload) / **48–80 GB** (BF16 full speed) | **24 GB (offloaded) to 80 GB VRAM** for full Animate/S2V pipelines | **16–24 GB** (FP8/GGUF Q4 + encoder offload) / **48–80 GB** (BF16 / LoRA) |
| **Disk Footprint** | ~34–35 GB BF16 repo (~15.7 GB FP8; 3.4–5.4 GB GGUF DiT) | ~50–67 GB BF16 (~18–20 GB per FP8 expert) | Shares Wan2.2 VAE/Encoder + module checkpoints (~20–40 GB) | ~40–45 GB BF16 DiT (~12–20 GB FP8/GGUF) + ~15.4 GB Gemma 4 12B text enc |
| **Commercial License** | **Apache 2.0** (Permissive commercial) | **Apache 2.0** (Permissive commercial) | **Apache 2.0** (Permissive commercial + acceptable use policy) | **LTX-2.x Community License**: Commercial OK **only under \$10M annual gross revenue** |
| **CREATOR OS Role** | **Default Draft / Cost-Optimized 720p T2V/I2V** | **Hero Silent Cinematic Shots & Complex Physics** | **V2V Editing, Character Swap, Pose Move & Reframing** | **Dialogue / Foley-Sync Multishot & Fast Distilled 8-step Clips** |

> **Critical Licensing Note:** Because `Wan 2.2` carries an **Apache 2.0** license, it imposes **zero revenue cap** for CREATOR OS commercial growth, whereas `LTX-2.5` is free commercially only while annual gross revenue remains under **\$10M USD** (requiring a commercial Lightricks license at scale). Making both first-class adapters ensures CREATOR OS has zero lock-in to either ecosystem.

### 5.2 Image Generation & Editing Models (Keyframes, Character Turnarounds, Props)

| Model | Role in CREATOR OS | VRAM (FP8 / BF16) | Disk Size | Character Consistency / Editing | Commercial License | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`FLUX.1 [schnell]`** | **Primary Production Draft & Storyboard Keyframe Engine** (1–4 steps) | ~12 GB FP8 (~7 GB GGUF Q4) / ~24 GB FP16 | ~24 GB full (~12 GB FP8) | High visual quality; pairs with ControlNet / IP-Adapter / LoRA | **Apache 2.0 (Fully Commercial)** | **Primary Default** |
| **`Qwen-Image` / `Qwen-Image-Edit`** | **Typography (Tamil/English posters), Multi-Ref Character Sheets & Semantic Edit** | ~16–24 GB (FP8/INT8) / 30–60 GB BF16 | ~15–40 GB depending on 7B vs 20B tag | Up to multi-image reference locking & exact pixel/semantic edits | **Split by Version:** Earlier tags Apache 2.0; newer (`2.1`) **Research-Only** | **Conditional (Pin Apache 2.0 tag only for Commercial)** |
| **`FLUX.1-Kontext [dev]` / `FLUX.1 [dev]`** | Multi-turn instruction image editing & iterative character continuity | ~12–24 GB (FP8/FP4 TensorRT) / 24+ GB FP16 | ~24 GB weights + encoders | Top-tier low-drift iterative editing | **Non-Commercial Base License** (Commercial via BFL agreement or licensed API partners) | **Draft/API-Partner or Enterprise License Only** |
| **`SDXL` (1.0 Base + ControlNet/IP-Adapter)** | Lightweight fallback keyframes, pose skeletons & fast LoRA iterations | **6–12 GB VRAM** | ~7 GB | Huge open ecosystem (IP-Adapter FaceID, ControlNet OpenPose/Depth) | **CreativeML Open RAIL-++** (Commercial OK) | **Low-VRAM / Fallback Adapter** |

### 5.3 Speech, Voice Cloning, SFX & Music Models

| Model | Modality | Languages / Tamil-English Fit | VRAM / Hardware | Commercial License | Verdict for CREATOR OS |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`Qwen3-TTS`** | Speech Synthesis & 3s Zero-Shot Voice Cloning + Voice Design | 10 major languages + expressive cloning (validate `ta` accent vs English/Tanglish) | ~4–8 GB VRAM | **Apache 2.0** | **Primary Neural Voice & Character Cloning Adapter** |
| **`Kokoro-82M`** | Ultra-fast Lightweight TTS | Multi-voice (strong English; limited Tamil—pair with `edge-tts-tamil` / `Qwen3-TTS`) | **< 2 GB VRAM** (runs on **local CPU** cleanly!) | **Apache 2.0** | **Local CPU Fast Preview Narrator** |
| **`Chatterbox` (Resemble AI)** | Multilingual TTS & ~5s Emotion/Zero-Shot Voice Cloning | Strong English + multilingual cloning + watermark option | ~7 GB VRAM | **MIT** (Archived repo; pin verified mirror) | **Secondary Voice Adapter** |
| **`ACE-Step` (v1.5)** | Full Songs, Background Score, Vocals & Stem Repainting | Multi-language lyrics & instrumental BGM | **< 4 GB VRAM** | **MIT** | **Primary Commercial Music / BGM Generator** |
| **`Stable Audio Open / Small`** | Stereo 44.1kHz Sound Effects, Foley & Ambient Beds | Language-agnostic audio | ~4–8 GB VRAM | **Stability AI Community License** (check revenue tier) | **SFX / Ambient Bed Adapter** |
| **`F5-TTS` & `MMAudio`** | High-prosody Flow-Matching TTS / Synchronized Video-to-Audio SFX | Strong prosody (`F5-TTS`); Frame-locked Foley (`MMAudio`) | ~3–6 GB VRAM | **MIT code, `CC-BY-NC` WEIGHTS (NON-COMMERCIAL)** | **Strictly Gated: Research / Personal Only — Blocked in Commercial Mode** |
| **Existing `edge-tts-tamil` / Whisper** | Bilingual `ta-en` fallback speech & `faster-whisper` ASR | Native Tamil (`ta-IN`) & Tanglish (`ta-en`) | Local CPU / Network | Service Terms / Apache-MIT (Owner approval pending for `faster-whisper`) | **Keep as Active `ta-en` Speech Backbone until `Qwen3-TTS` Tamil benchmark passes** |

### 5.4 Provider-Neutral Generation Gateway Architecture

CREATOR OS defines a single abstract interface (`backend/app/modules/generation/gateway.py` in Stage 4) so models never bleed into business logic:

```python
# Conceptual Interface (Design Specification — Not Written to Code Yet)
class GenerationGateway(Protocol):
    def get_capabilities(self) -> ProviderCapabilityManifest: ...
    def estimate_cost(self, spec: GenerationRequestSpec) -> CostEstimate: ...
    def validate_license(self, project_commercial_mode: str, model_key: str) -> LicenseCheckResult: ...
    async def submit_job(self, spec: GenerationRequestSpec) -> RemoteJobHandle: ...
    async def poll_job(self, handle: RemoteJobHandle) -> RemoteJobStatus: ...
    async def fetch_artifact(self, handle: RemoteJobHandle, dest_path: Path) -> VerifiedArtifact: ...
```

All video adapters (`Wan22Adapter`, `LTX25Adapter`, `ExternalVideoAPIAdapter`), image adapters (`FluxSchnellAdapter`, `QwenImageAdapter`, `SDXLAdapter`), and audio adapters (`Qwen3TTSAdapter`, `KokoroLocalAdapter`, `ACEStepAdapter`, `EdgeTTSTamilAdapter`) implement this contract and register inside `ProviderRegistry` + `ModelRouter`.

---

## 6. Critical Hardware Restriction & GPU Deployment Options

### 6.1 Host Reality (Verified on This PC)

- **GPU:** Intel UHD 620 integrated graphics (**zero CUDA support**).
- **Host CPU & Memory:** 4 physical / 8 logical CPU cores, **15.35 GB total RAM** (~3.8–6 GB typically free alongside IDE/browser/Docker/Temporal).
- **Hard Architectural Rule:** This development PC must **never** download 15–60 GB diffusion checkpoints or execute PyTorch/CUDA diffusion models locally. Trying to offload a 5B–22B diffusion model onto Intel UHD 620 / shared 15 GB system RAM will hang Windows and produce unusable multi-hour timeouts.

### 6.2 Strict Split: Local Control Plane vs. Remote/Future GPU Compute Plane

| Runs on Current Windows PC (**Control Plane + Post-Production**) | Runs ONLY on Remote / Future Self-Hosted GPU (**Compute Plane**) |
| :--- | :--- |
| FastAPI backend, SQLite WAL / PostgreSQL 15 | `Wan 2.2` (`TI2V-5B`, `A14B`, `VACE`, `Animate`) |
| Next.js Creative Studio UI | `LTX-2.5` (`22B` Audio-Video DiT + Gemma 4 `12B`) |
| Creator Brain (`CreatorBrainHandler`), Planner, Memory | `FLUX.1 [schnell]`, `Qwen-Image`, `SDXL` |
| Temporal Server + CPU Worker (`creator-os-tasks`) | `Qwen3-TTS`, `Chatterbox`, `ACE-Step`, `Stable Audio Open` |
| Unified `creator-os-operator` MCP server | Optional large-model Whisper / voice LoRA training |
| FFmpeg 9.0.2 (multi-track compositing, transitions, ASS subtitles, audio normalization, thumbnails, proxy transcoding) | Model weight storage cache (NVMe network volume) |
| Lightweight CPU previews (`Kokoro-82M` quantized or existing `edge-tts-tamil`, `faster-whisper tiny/base` once approved) | |

### 6.3 GPU Deployment Options Comparison (No Provisioning or Spend Without Approval)

| Option | Target Hardware | Verified Reference Hourly Rates | Pros | Cons / Fit for CREATOR OS |
| :--- | :--- | :--- | :--- | :--- |
| **Option A: Serverless Scale-to-Zero GPU** (RunPod Serverless / Modal) | L40S 48GB / A100 80GB / H100 80GB | RunPod Serverless H100 ~\$4.55/hr active billed per-second; Modal L40S ~\$1.95/hr, A100 80GB ~\$2.10–\$2.50/hr, H100 ~\$3.95/hr | **Zero idle cost (\$0/hr when not generating)**; instant scale-to-zero; best while solo testing or low volume | Cold start latency (15s–90s unless weights cached on persistent network volume) |
| **Option B: On-Demand Dedicated Pod** (RunPod Secure/Community / Lambda Labs) | RTX 4090 24GB / L40S 48GB / A100 80GB | RunPod RTX 4090 ~\$0.34/hr (Community) or \$0.74–\$0.89/hr (Secure); L40S ~\$0.79–\$1.09/hr; A100 80GB ~\$1.79/hr; Lambda A100 ~\$1.99–\$2.79/hr | Warm weights in VRAM = fast ~10–40s shots; supports ComfyUI/vLLM/FastAPI worker container directly | Bills continuously if left running; requires strict **auto-stop idle timer** |
| **Option C: Managed Pay-Per-Generation APIs** (via Gateway adapters only) | Cloud partner GPUs | Typically ~\$0.003–\$0.05/image; ~\$0.05–\$0.40/5s clip | Zero DevOps or network volume setup | Per-clip markup at high volume; less control over custom character LoRAs |
| **Option D: Future Owned Self-Hosted GPU Box** (LAN or Colocated Workstation) | Single RTX 4090 / 5090 (24–32GB) + 64GB+ DDR5 + 2TB NVMe (or RTX PRO 48–96GB) | CapEx purchase (no hourly fee; electricity only) | Full data sovereignty, zero external upload, fixed long-term cost | High upfront CapEx; waits until product workflow & unit economics are proven |

**Recommended Phased GPU Path (Owner Approval Required Before Any Spend):**
1. **Stage 4A–4B Dev (Free / \$0):** Build the gateway, schemas, NLE timeline UI, and FFmpeg multi-track compositor on this PC using **Deterministic Mock/Stub Video+Audio Adapters** + local CPU assets.
2. **Stage 4C Alpha (Low-Cost Pay-Per-Second Serverless / Short Pods):** Enable 1 remote GPU worker on **L40S 48GB (~\$1.09–\$1.95/hr active)** or **RTX 4090 24GB (~\$0.74/hr Secure)** running `Wan 2.2 TI2V-5B` + `FLUX.1 [schnell]` + `Qwen3-TTS` / `ACE-Step` with a mandatory **10-minute idle shutdown** and network-volume checkpoint cache.
3. **Stage 4E Production Scale:** Add `Wan 2.2 A14B` / `LTX-2.5` on 48–80GB GPU nodes (or migrate seamlessly to an owned LAN GPU workstation via changing only `provider_configs.endpoint_url`).

---

## 7. End-to-End Generation, Conversational Editing & Rendering Workflows

All long-running AI generation, multi-scene rendering, and export jobs run asynchronously inside **Temporal workflows** (`workers/workflows/`), never blocking HTTP requests or MCP stdio calls:

1. **Pre-Flight Check:** `CreatorBrainHandler` / Studio UI submits an intent -> `ModelRouter` verifies budget + `LicenseGate` checks commercial eligibility -> `TemporalWorkflowService` verifies Temporal + worker reachability (returning honest `503 TEMPORAL_UNAVAILABLE` if stopped).
2. **`StudioStoryPlanWorkflow`:** User idea -> `ConceptEngine` -> `EmotionalArcDesigner` -> `StoryUniverseManager` (creates/links `StoryUniverse` + `CharacterBible` + reference checks) -> `AutonomousScriptwriter` -> `StoryboardPlanner` (creates `Storyboard` rows with initial prompts & audio cues).
3. **`ShotGenerationBatchWorkflow` (Dispatched per Shot, `N=1..4` Variations):**
   - Step A (Local): Resolve character reference sheets, start/end keyframes, `visual_seed`, and construct grounded prompt payload. Record `GenerationBatch` (`status="QUEUED"`).
   - Step B (Remote GPU Activity with 30s Heartbeats & Retries): Submit signed job manifest + short-lived signed URLs/stream upload to Remote GPU Worker -> poll GPU worker progress (`10%..85%`) -> download result(s) locally -> verify SHA-256 checksum & FFprobe metadata (`width`, `height`, `fps`, `duration`, codec).
   - Step C (Local QA): Generate proxy thumbnail/preview -> store immutable `MediaAsset` + `GenerationTake` -> update `ProductionJob` -> surface variations in Studio grid.
4. **Conversational Editing Loop:** User types `"Make shot 3 closer on Kavi's face, warm sunset lighting, keep same outfit"` -> `CreatorBrainHandler` loads `GenerationTake` metadata (`parent_take_id`, prompt, seed, character lock) -> generates delta prompt keeping `character_bible.visual_seed` + reference image locked -> dispatches a linked `ShotGenerationBatchWorkflow` so the previous take remains intact in **Version History**.
5. **Video Extension & Multi-Scene Chaining:** User clicks **"Extend Clip"** on Shot $K$ -> Local FFmpeg extracts last high-res PNG frame -> `ShotGenerationBatchWorkflow(task_type="I2V")` or `FLF2V` (with optional Shot $K+1$ start frame as End Frame) generates continuation clip -> appends cleanly to `SceneSequence` and `TimelineTrack`.
6. **Multi-Track Audio & Bilingual Subtitles:** Voice lines synthesize via `Qwen3-TTS` / `Kokoro-82M` / `edge-tts-tamil` per character's `voice_profile_json` -> music via `ACE-Step` -> SFX via `Stable Audio Open` (or `LTX-2.5` native audio extracted to stem) -> Temporal `StudioTimelineRenderWorkflow` runs local **FFmpeg 9.0.2** (`xfade` transitions + `amix`/`sidechaincompress` audio ducking + `loudnorm -16 LUFS` + `Noto Sans Tamil` ASS word-highlight subtitles) -> produces immutable `RenderVersion`.
7. **Section 20 Approval Gate:** `RenderQAVerifier` + `AutonomousCreativeCritic` score the `RenderVersion` -> `ApprovalService.create_approval_request(..., publishing_mode="MANUAL_EXPORT", status="AWAITING_REVIEW")`. Only the Owner in Approval Center (never AI agents or `OPERATOR` MCP tokens) can approve or export final distribution packages.

### 7.1 Additive `creator-os-operator` MCP Tools (Preserving Single Unified Server)

No new MCP server will be created. Future Stage 4 implementation simply adds domain-specific tools to the existing 33-tool `creator-os-operator` server (all calling shared Studio services):
- `operator_create_character_bible`, `operator_generate_shot_batch`, `operator_edit_shot_conversational`, `operator_extend_clip`, `operator_assemble_scene_timeline`, `operator_list_gpu_workers` (`operator:studio:read` / `operator:studio:write` RBAC scopes, strictly denied to `STRATEGIC_REVIEWER`, never bypassing Approval Center).

---

## 8. Cost Control, Licensing Compliance & Security

### 8.1 Cost Control Architecture
- **Pre-Flight Cost Estimation & Hard Caps:** Every generation batch displays estimated GPU seconds/credits before dispatch and calls `ModelRouter.check_budget_limit(project_id, proposed_cost_usd, limit_usd)`. Exceeding `ProductionJob.budget_limit_usd` blocks automatic dispatch and requires explicit Owner override.
- **Draft-First Workflow Policy:** Storyboard previews (`T2I FLUX.1 schnell` 4-step) and motion roughs (`Wan 2.2 TI2V-5B FP8` 480p or `LTX-2.5` 8-step distilled) cost a fraction of Hero 14B/22B BF16 runs. Only promoted **Hero Takes** escalate to full precision + upscaling.
- **Deduplicated Batches & Idle Auto-Stop:** Identical `(prompt_hash, model_key, seed, ref_hashes)` within a project prompts cache reuse instead of re-spending GPU compute. Cloud pods enforce idle shutdown watchdogs (`max_idle_minutes <= 10`).

### 8.2 Automated License Compliance Gate
- Every `ModelProfile` includes `license_id`, `commercial_allowed`, `revenue_cap_usd` (e.g., `10_000_000` for `LTX-2.5`, `1_000_000` for `Krea 2`), and `attribution_required`.
- Projects carry `is_commercial: bool = True` by default:
  - `CC-BY-NC` weights (`F5-TTS`, `MMAudio`) and `Non-Commercial` weights (`FLUX.1 [dev]`, `FLUX.1-Kontext [dev]`, `Qwen-Image-2.1`) are **hard-blocked** for `is_commercial=True` unless paired with an explicit commercial license key/enterprise partner endpoint.
  - Every `RenderVersion` export bundle automatically writes a `THIRD_PARTY_MODEL_NOTICES.json` manifest listing model IDs, licenses, and hashes without claiming ownership over third-party foundation weights.

### 8.3 Security, Privacy & Brand Safety
- **Zero-Trust Worker Transport:** CREATOR OS holds all long-lived credentials locally. Remote GPU workers receive ephemeral, single-job HMAC-signed tasks containing only asset download grants and upload targets—never database access, social tokens, or cross-project visibility.
- **Artifact Integrity & Redaction:** Every returned image/video/audio file undergoes local `FFprobe`/header verification and SHA-256 comparison against the worker's signed receipt before database registration. Prompt/API logs pass through existing secret redaction filters (`backend/app/core/logging.py`).
- **Originality & Deepfake Guardrails:** Extends `StoryUniverseManager.add_character` copyright guardrails and adds explicit Owner-consent flags on any real-human likeness/voice-cloning reference (`voice_consent_verified: bool`), blocking unauthorized impersonation.

---

## 9. Phased Implementation Roadmap (Waiting for Owner Review)

No code will be written until the Owner reviews and approves Stage 4A:

- **Stage 4A — Studio Foundation, Schemas & Mock-First Provider Gateway (Local CPU Only, \$0 GPU Cost):**
  - Implement `GenerationGateway`, `ModelProfile` registry + license gate, SQLite/PostgreSQL schema migrations (`generation_batches`, `generation_takes`, `scene_sequences`, `timeline_tracks`, `timeline_clips`, `conversational_edit_turns`), multi-track `FFmpegRenderer` upgrades, and the upgraded Next.js Creative Studio UI (`OriginalStudioView` + visual Timeline) verified end-to-end with deterministic local mock/FFmpeg generators.
- **Stage 4B — Conversational Editing, Audio Mix & Character Reference Packing:**
  - Wire `CreatorBrainHandler` multi-turn editing, `CharacterBible` turnaround/reference sheets, bilingual subtitle burn-in, `Kokoro-82M` / `edge-tts-tamil` / `Qwen3-TTS` abstraction, and Temporal progress streaming + 6 Studio MCP tools.
- **Stage 4C — First Remote Self-Hosted GPU Pilot (Owner Budget Sign-Off Required):**
  - Deploy authenticated remote GPU worker image running `FLUX.1 [schnell]` (Apache 2.0) + `Wan 2.2 TI2V-5B` (Apache 2.0) on pay-per-second serverless/pod L40S or RTX 4090 with budget cap guardrails and verify real T2I, T2V, I2V, and FLF2V round-trips.
- **Stage 4D — Hero Cinema, V2V Editing & Synchronized Audio (`Wan 2.2 A14B / VACE`, `LTX-2.5`, `ACE-Step`):**
  - Enable `Wan 2.2 VACE` / `Animate` character replacement & reframing, `LTX-2.5` multishot audio-video (under `<$10M` community terms), `ACE-Step` MIT BGM synthesis, and clip extension chains.
- **Stage 4E — Automated Critic Loop, Multi-Resolution Upscaling & Optional Dedicated Workstation:**
  - Integrate automated visual/lip-sync Critic scoring loops, 1080p/4K post-upscaling, and optional cutover to an Owner-owned LAN/colocated GPU server by updating only `provider_configs.endpoint_url`.
