---
name: creator-os-flow-automation
description: Coordinates end-to-end CREATOR OS autonomous creative production missions across Creator Brain planning, the unified creator-os-operator MCP server, the official Antigravity browser subagent on Google Flow, FFmpeg multi-scene editing, RenderQA verification, and Section 20 Approval Center handoff.
---

# CREATOR OS — Google Flow & Autonomous Mission Operator Skill

Use this skill whenever the owner gives a natural-language creative production instruction targeting **CREATOR OS** and **Google Flow** (e.g., short films, animated Tamil/English stories, multi-scene reels, reference-image video generation).

## Hard Safety & Product Boundaries

1. **One Platform, One Brain, One MCP Server**:
   - Always operate through the existing unified `creator-os-operator` MCP server and Creator Brain (`ProductionMissionService`).
   - Never create a second MCP server, standalone AI agent brain, or custom Playwright/Puppeteer replacement for Antigravity's built-in `browser` subagent.
2. **Supported Browser Interaction Only**:
   - Use ONLY Antigravity's official `browser` subagent against `https://flow.google.com`.
   - Never extract or store Google cookies, tokens, or `batchexecute` RPC payloads.
   - Never bypass login, MFA, CAPTCHA, or anti-bot gates. If Google Flow prompts for sign-in, MFA, CAPTCHA, or credit purchase:
     - Call `operator_pause_mission` with `flow_account_status="LOGIN_REQUIRED"` / `"CAPTCHA_BLOCKED"` and `reason=...`.
     - Ask the owner clearly to complete the interactive step in the open browser pane, then call `send_message` on the same `browser` subagent ID + `operator_resume_mission`.
3. **Credit Cap Guardrails**:
   - Never purchase credits or upgrade subscriptions.
   - Before submitting each scene generation in Google Flow, call `operator_authorize_mission_scene` so CREATOR OS enforces `max_credits_authorized` and observed `credit_allowance`.
4. **Honest Genuine-Motion Verification**:
   - After downloading each generated MP4 from Flow into CREATOR OS project downloads, call `operator_ingest_mission_scene(..., verify_genuine_motion=True)`.
   - Never substitute static stills or corrupted files as genuine Flow video clips.
5. **Section 20 Approval Center Protection**:
   - After all scenes are imported, call `operator_assemble_mission_video`, then `operator_complete_mission`.
   - Never auto-approve or auto-publish publicly; output always lands in `AWAITING_REVIEW` + `MANUAL_EXPORT` ZIP package.

## Canonical Execution Sequence

See [references/mission_workflow.md](references/mission_workflow.md) for the exact step-by-step tool sequence and checkpoint recovery rules.
