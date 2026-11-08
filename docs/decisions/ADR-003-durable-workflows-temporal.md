# ADR-003: Durable Workflow Engine with Temporal

## Context
Video creation, transcription, highlight generation, rendering, and publishing are long-running, multi-step asynchronous processes that can take minutes to hours. If the user's PC disconnects, power drops, or a worker restarts, the process must not be lost, restarted from scratch, or trigger duplicate uploads.

## Decision
Use **Temporal** as the authoritative durable workflow engine:
- Long-running jobs run as Temporal Workflows with fine-grained Activities.
- Checkpointed state ensures completed activities (such as audio extraction or transcription) are never re-executed upon worker restart.
- Disconnected local PCs do not impede cloud execution.
- Idempotency tokens prevent duplicate publishing attempts.
- Temporal CLI (`temporal server start-dev`) is used for local zero-overhead development, and Temporal Cloud or cluster is used in production.

## Consequences
- Workflows are fully deterministic and resume from checkpoints.
- Transient network or provider failures recover automatically via configured retry policies with exponential backoff and jitter.
