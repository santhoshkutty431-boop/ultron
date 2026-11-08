# CREATOR OS — System Architecture

```mermaid
graph TD
    subgraph Client ["Client Layer"]
        Web["Web Dashboard (Next.js / React / TS)"]
        Desktop["Tauri Desktop Shell / Companion"]
    end

    subgraph Gateway ["API & Auth Gateway"]
        FastAPI["FastAPI Modular Monolith (:8000)"]
        Auth["Owner Authorization & Session Guard"]
    end

    subgraph Brain ["Central Control Plane: Creator Brain Core"]
        Intent["Intent Parser (Tamil / English / Tanglish)"]
        Planner["Typed Task Planner (DAG)"]
        Router["Model Router"]
        Tools["Allowlisted Tool Registry"]
        Memory["Creator Memory Store"]
        Policy["Policy & Approval Gate Guard"]
        Evaluator["Output Schema Evaluator"]
        Traces["Execution Traces & Observability"]
    end

    subgraph Storage ["Durable Storage & State"]
        DB[("PostgreSQL / SQLite Storage")]
        MediaStore[("Object Storage (S3 / MinIO / Local)")]
    end

    subgraph Workers ["Durable Workflow Workers"]
        Temporal["Temporal Workflow Engine (:7233)"]
        MediaWorker["FFmpeg 9.0.2 Media Engine (Libharfbuzz)"]
        PublishWorker["Social Publishing Dispatcher"]
    end

    subgraph Providers ["Replaceable External Providers"]
        LLM["Text Models (OpenAI / Anthropic / Gemini / Local)"]
        ASR["Speech-to-Text (Whisper / Local / Cloud)"]
        Vision["Image & Video Generators"]
        TTS["Voice Synthesis (Tamil / English)"]
        YouTube["YouTube Shorts API"]
        Instagram["Instagram Graph API"]
    end

    Web --> FastAPI
    Desktop --> FastAPI
    FastAPI --> Auth
    Auth --> Brain
    Brain --> Intent
    Intent --> Planner
    Planner --> Router
    Router --> Tools
    Tools --> Temporal
    Brain --> Memory
    Brain --> Policy
    Policy -.->|Rejects AI Auto-Publish| PublishWorker
    Temporal --> MediaWorker
    Temporal --> PublishWorker
    MediaWorker --> Storage
    FastAPI --> DB
    FastAPI --> MediaStore
    Router --> Providers
```

## Architectural Components

### 1. Web & Desktop Client
- **Web App:** Next.js with React 19, Tailwind CSS, TypeScript, and Lucide icons.
- **15 Navigation Screens:** Command Center, AI Assistant, Idea Studio, Original Studio, Long-to-Shorts, Editor, Asset Library, Approval Center, Publishing Calendar, Social Accounts, Analytics, Brand Brain, Cost & Usage, System Monitor, Settings.

### 2. FastAPI Modular Monolith
- Endpoints structured under `/api/v1/`.
- Strict Pydantic v2 schemas for all inputs and outputs.
- Comprehensive HTTP error envelopes with actionable resolution hints.

### 3. Creator Brain Core
- Owned internal intelligence engine coordinating workflows and enforcing policies.
- See `docs/BRAIN_ARCHITECTURE.md` for in-depth design.

### 4. Temporal Durable Workflows
- Handles resilient video processing, chunked uploads, candidate highlight generation, rendering, and publishing.
- State persists across crashes or PC disconnects.

### 5. Media Processing Pipeline
- Powered by FFmpeg 9.0.2 with `libharfbuzz` and `libass` for complex Tamil glyph shaping.
- Bundled `Noto Sans Tamil` font guarantees uniform cross-platform caption rendering.
