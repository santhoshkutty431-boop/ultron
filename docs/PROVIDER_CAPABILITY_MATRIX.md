# CREATOR OS — Provider Capability Matrix

This matrix documents verified provider capabilities, limitations, and current integration states.

| Provider / Adapter | Capability Modality | Supported Languages | File / Duration Limits | Pricing Unit | Configuration Status | Verified Live Date | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Local FFmpeg 9.0.2** | Media extraction, reframe, caption burn | All (with libharfbuzz) | Hardware storage limits | Free / Local CPU/GPU | CONFIGURED & VERIFIED | 2026-11-08 | Bundled with HarfBuzz, libass, libfreetype |
| **Temporal 1.10.0** | Durable workflow orchestration | N/A | Deterministic workflow state | Free / Local standalone server | CONFIGURED & VERIFIED | 2026-11-08 | Standalone dev server `temporal server start-dev` |
| **OpenAI GPT-4o / mini** | Text, script, highlight scoring | Tamil, English, Code-switch | 128k context | per 1M tokens | NOT_CONFIGURED | Pending API Key | Adapter ready in `backend/app/providers/` |
| **Anthropic Claude 3.5** | Scripting, storyboard, evaluation | Tamil, English | 200k context | per 1M tokens | NOT_CONFIGURED | Pending API Key | Adapter ready in `backend/app/providers/` |
| **Google Gemini 1.5/2.0** | Multimodal video analysis, script | Tamil, English, Tanglish | Up to 1M+ tokens | per 1M tokens | NOT_CONFIGURED | Pending API Key | Excellent native Tamil support |
| **Whisper (Local / Cloud)** | Transcription & timestamping | Tamil, English, Tanglish | 25MB per chunk (cloud) | Free (local) or $0.006/min | NOT_CONFIGURED | Pending Setup | Local whisper model can run via Python |
| **ElevenLabs / EdgeTTS** | Speech synthesis | Tamil, English | Text character limits | per character | NOT_CONFIGURED | Pending Setup | High quality Tamil & Indian English accents |
| **YouTube Data API v3** | Shorts publishing & analytics | Global | 60s max for Shorts | Free quota (10,000 units/day) | NOT_CONFIGURED | Pending OAuth Setup | Manual upload fallback available |
| **Instagram Graph API** | Reels publishing & analytics | Global | 90s max for Reels | Rate limit 200 calls/hr | NOT_CONFIGURED | Pending OAuth Setup | Manual upload fallback available |
