# CREATOR OS × Google Flow Mission Execution Reference

## Step 1: Plan the Mission via Unified MCP
1. Ensure target `project_id` exists via `operator_list_creator_projects` or `operator_create_project`.
2. Call `operator_create_mission(project_id, user_instruction, aspect_ratio, language, preferred_model, max_credits_authorized)`.
3. Inspect returned `mission_id`, `characters` (StoryUniverse bible), and ordered `scenes` list with enriched prompts.

## Step 2: Prepare Official Browser Subagent on Google Flow
1. Invoke (or reuse) the built-in `browser` subagent with `Model="flash"`.
2. Navigate to `https://flow.google.com` and inspect visible workspace state, login state, project view, available video models (`Veo 3.1`, `Gemini Omni`, etc.), and visible credit balance.
3. Update CREATOR OS mission state immediately using `operator_update_mission_flow_session(mission_id, browser_conversation_id, browser_status, flow_project_url, flow_account_status, credit_allowance)`.
4. If not signed in or gated by MFA/CAPTCHA: call `operator_pause_mission(...)` and ask the owner once to complete interactive sign-in inside the browser pane.

## Step 3: Scene-by-Scene Checkpointed Generation
For each scene in `mission.scenes` NOT already in `IMPORTED` or `QA_PASSED`:
1. Call `operator_authorize_mission_scene(mission_id, scene_number, estimated_cost)` BEFORE generating. If credit cap is exceeded, pause and ask owner confirmation before increasing cap.
2. Submit the scene prompt (and stage any reference frames into `<Artifact Directory>/browser_sandbox/uploads/` via `scripts/stage_reference_assets.py` if uploading character refs).
3. Wait for Flow generation completion cleanly using supported UI observation; download the resulting `.mp4` into the workspace download folder.
4. Immediately verify & import into CREATOR OS:
   `operator_ingest_mission_scene(mission_id, scene_number, file_path, credits_charged, flow_generation_label, selected_model, verify_genuine_motion=True)`.

## Step 4: Multi-Scene Assembly, QA & Approval Center
1. Once all planned scenes are `IMPORTED`, call:
   `operator_assemble_mission_video(mission_id, burn_subtitles=True, verify_genuine_motion=True)`.
   This stitches clips via `MultiSceneAssembler`, burns HarfBuzz Tamil/English `.ass` subtitles, normalizes audio (`-16 LUFS`), runs `RenderQAVerifier` + `AutonomousCreativeCritic`, and creates a `MANUAL_EXPORT` + `AWAITING_REVIEW` ApprovalRequest with downloadable ZIP package.
2. Call `operator_complete_mission(mission_id)` to verify every completion gate passed cleanly.
