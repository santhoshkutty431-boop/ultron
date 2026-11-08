# CREATOR OS — Creator Brain Core Architecture

## Overview

**Creator Brain Core** is the central application control plane of CREATOR OS. It is an owned application subsystem implemented in `backend/app/modules/creator_brain/`. It orchestrates creative workflows, enforces human publishing boundaries, manages creator memory, routes tasks to replaceable AI models, and tracks durable execution traces.

> **Crucial Rule:** Creator Brain Core is NOT a claim of having trained a foundation model from scratch. It is our custom handler, planner, and governor that utilizes external or local foundation models through independent adapters.

## Core Modules & Responsibilities

```mermaid
graph TD
    UserReq["Natural Language Request (Tamil / English / Tanglish)"] --> IntentParser["1. Intent Parser"]
    IntentParser --> ValidatedIntent["Typed Creator Intent"]
    ValidatedIntent --> Planner["2. Task Planner"]
    Planner --> TaskDAG["Persisted Task Plan (DAG)"]
    
    TaskDAG --> Policy["3. Policy Engine"]
    Policy -->|Permitted| Router["4. Model Router"]
    Policy -.->|Approval Attempt Blocked| Rejection["Reject: Approval is Human Only"]
    
    Router --> ProviderRegistry["5. Provider Registry"]
    ProviderRegistry --> Adapters["External / Local Provider Adapters"]
    
    Adapters --> Evaluator["6. Output Evaluator"]
    Evaluator -->|Schema Match| ToolRegistry["7. Allowlisted Tool Registry"]
    Evaluator -.->|Invalid Output| Repair["Repair / Clarification Request"]
    
    ToolRegistry --> TemporalExec["8. Workflow Executor (Temporal)"]
    
    Memory["9. Creator Memory"] <--> Planner
    Memory <--> Router
    
    Traces["10. Observability & Traces"] -.-> All["Records Trace IDs & Costs"]
```

### 1. `intent`: Intent Parser
- Parses creative requests in Tamil (தமிழ்), English, and mixed Tanglish (e.g., "Oru 45s funny video generate pannu robot pathi").
- Produces typed schemas (`IntentRequest`, `ValidatedIntent`).
- Asks clarifying questions only when critical constraints (e.g., duration, project type) are ambiguous.

### 2. `planner`: Typed Task Planner
- Decomposes validated intents into directed acyclic graphs (DAGs) of tasks (`TaskPlan`, `PlanStep`).
- Defines dependency order, expected artifacts, time limits, and budget ceilings.
- Persists plan states to disk/database for resumption across restarts.

### 3. `policy`: Policy & Safety Engine
- Strictly enforces owner authorization and workflow guardrails.
- **Publishing Boundary:** The Brain is categorically blocked from approving content on the owner's behalf or invoking publishing endpoints directly.
- **Budget Guard:** Suspends or requests human confirmation if estimated provider costs exceed owner limits.

### 4. `provider_registry`: Verified Capability Registry
- Maintains metadata for all integrated models (model ID, API version, supported modalities, supported languages, max token/duration limits, pricing, and health).
- Rejects unconfigured or ineligible providers with truthful `NOT_CONFIGURED` status. Never hallucinates provider availability.

### 5. `model_router`: Capability-Aware Router
- Matches task requirements (e.g., Tamil transcription, 9:16 video generation, scriptwriting) to the optimal configured provider.
- Transparently logs routing decisions, costs, and fallbacks.

### 6. `tool_registry`: Allowlisted Tool Execution
- Exposes typed, allowlisted creator tools only:
  - `generate_script`
  - `extract_audio`
  - `transcribe_audio`
  - `detect_scenes`
  - `generate_highlight_candidates`
  - `burn_captions`
  - `render_video_version`
  - `package_manual_export`
- Forbids arbitrary command execution or unrestricted shell access.

### 7. `evaluator`: Structured Output Evaluator
- Validates LLM outputs against strict Pydantic schemas.
- Distinguishes HTTP 200 provider responses from successful product outputs.
- Triggers safe retries with exponential backoff on transient errors.

### 8. `memory`: Creator Memory
- Stores brand tone, visual styling, recurring characters, language preferences, and previous project context.
- Allows full owner inspection, editing, and deletion.
- Strictly excludes passwords, API secrets, or OAuth tokens from AI memory.

### 9. `observability`: Execution Traces
- Assigns a unique `trace_id` to every user request, plan step, tool execution, and provider call.
- Generates transparent audit trails displaying exact provider version, tokens used, latency, and costs.
