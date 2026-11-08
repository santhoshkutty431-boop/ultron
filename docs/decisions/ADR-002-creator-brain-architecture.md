# ADR-002: Creator Brain Core Application Plane

## Context
The project specification requires building our own central Handler, named **Creator Brain Core**, without claiming to have trained a foundation model from scratch. The Brain must manage intent parsing, typed task planning, provider routing, creator memory, tool allowlisting, policy checks, result validation, and execution traces.

## Decision
Build `backend/app/modules/creator_brain/` as an independently owned Python control plane:
1. `intent`: Accepts natural language (Tamil, English, Tanglish) and parses typed intents.
2. `planner`: Generates typed task DAGs with dependencies and cost ceilings.
3. `provider_registry`: Tracks configured real model providers and their verified capabilities.
4. `model_router`: Dispatches tasks to providers based on language, media constraints, cost, and availability.
5. `memory`: Persists brand guidelines, channel style, recurring characters, and owner preferences.
6. `tool_registry`: Exposes allowlisted, permissioned creator operations only (no arbitrary shell or code execution).
7. `policy`: Prevents AI self-approval, enforces budget limits, and guards publishing boundaries.
8. `evaluator`: Validates structured model responses against Pydantic schemas.
9. `observability`: Logs execution traces with stable IDs for every task and provider call.

External foundation models (OpenAI, Anthropic, Gemini, Mistral, Ollama, Whisper, etc.) are connected exclusively through replaceable provider adapters implementing abstract contracts.

## Consequences
- Clean separation between application intelligence / governance and replaceable third-party LLM APIs.
- The product never claims capabilities it does not possess.
- Providers can be swapped or added with zero disruption to creator workflows.
