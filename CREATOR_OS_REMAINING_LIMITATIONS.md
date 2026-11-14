# CREATOR OS — REMAINING OPERATIONAL BOUNDARIES & LIMITATIONS
## Truthful Architectural Disclosure and Platform Integration Boundaries

**Date:** 2026-11-12  
**Platform Version:** CREATOR OS v0.1.0  
**Repository Branch:** `feature/creator-os-master-autopilot`  

---

## 1. External AI Provider & Model Boundaries

1. **Google Flow Session Reliance:**
   - Video generation currently executes via the official Antigravity `browser` subagent operating the user's authenticated Google Flow web application (`https://flow.google.com`).
   - Private Google cookies, tokens, and internal `batchexecute` RPC calls are deliberately **never extracted, stored, or spoofed** to guarantee account security.
   - If Google Flow requires interactive re-authentication, MFA, or CAPTCHA, CREATOR OS pauses the mission cleanly and notifies the owner to complete the interaction in the browser pane.

2. **Flow Regional Watermarking:**
   - The user's Google Flow PRO account currently displays: *"Visible watermarking is required in your region"*.
   - All clips downloaded from Flow include the standard subtle bottom-right corner watermark applied by Google in that region. CREATOR OS preserves original media integrity and does not attempt destructive watermark removal.

3. **External AI API Keys Unconfigured:**
   - Third-party cloud AI API keys (`TEXT_MODEL_API_KEY`, `TRANSCRIPTION_API_KEY`, `IMAGE_MODEL_API_KEY`, `VIDEO_MODEL_API_KEY`) in `.env` are currently unconfigured.
   - CREATOR OS truthfully reports `overall_ai_status: NOT_CONFIGURED` in `operator_get_system_health` while relying on the Antigravity local operator and existing browser automation for creative intelligence and media generation.

---

## 2. Social Media & Direct Publishing Boundaries

1. **Meta Graph API Credentials:**
   - The Instagram Reels adapter (`InstagramReelsAdapter`) and Publishing Router (`PublishingRouter`) are fully implemented and unit-tested for Meta Graph API v27.0 with container creation, status polling, and verification.
   - However, live automatic publishing to Instagram requires real Meta App credentials (`META_APP_ID`, `META_APP_SECRET`) and a connected Instagram Professional (Creator/Business) account linked to a Facebook Page.
   - In the absence of live production OAuth tokens, CREATOR OS securely packages approved content as **`MANUAL_EXPORT`** ZIP packages inside the Section 20 Approval Center, ready for one-click manual publishing.

2. **Cryptographic Approval Gateway (Section 20):**
   - By strict architectural invariant, autonomous AI roles (`AI_AGENT`, `SYSTEM`, `CRITIC`) are permanently barred from triggering public publication directly.
   - Every publication must have an explicit owner signature or manual export confirmation; automated bypass of the Approval Center is prohibited by design.

---

## 3. Background Services & Worker Lifecycle

1. **Development vs. Production Process Tree:**
   - Local development launcher (`scripts/creator_os_dev.py`) manages child process trees on Windows using `subprocess.Popen` and Windows Job Objects / Taskkill.
   - When the terminal holding the launcher terminates, background processes may stop cleanly. To keep services running continuously, run `python scripts/creator_os_dev.py start --with-frontend --with-temporal` in a dedicated background terminal window or install as Windows services.

2. **Temporal Dev Server:**
   - Temporal CLI (`temporal.CMD`) runs in ephemeral development server mode on `localhost:7233`.
   - Long-term production deployments can be migrated to Dockerized Temporal Cluster with persistent PostgreSQL storage when multi-node scalability is required.

---

## 4. Hardware & Media Processing

1. **FFmpeg Execution:**
   - All multi-scene stitching, crossfade transitions, HarfBuzz subtitle rendering, and audio mastering execute locally via `ffmpeg 9.0.2`.
   - Complex transitions on very long multi-hour videos will consume local CPU/disk I/O proportionally.
   - High-resolution 4K rendering is supported by the architecture but defaults to `720p` or `1080p` for optimal speed and mobile delivery.
