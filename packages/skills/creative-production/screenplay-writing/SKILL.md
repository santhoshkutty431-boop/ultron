---
name: screenplay-writing
description: "Write screenplays and production scripts. Activate when: Convert story ideas into scripts for screen or video."
metadata:
  pack: ultron-basic
  version: "1.0.0"
  status: draft
---

# Write screenplays and production scripts

## Purpose
Write screenplays and production scripts. This skill supplies task-specific expertise to ULTRON.

## Activation
Convert story ideas into scripts for screen or video.

## Required context
- Desired outcome and constraints.
- Relevant application, files, data, or connector capabilities.
- Current permission and approval state.

## Procedure
1. Confirm format, runtime, language, and constraints.
2. Structure scenes around dramatic purpose.
3. Write visual action and performable dialogue.
4. Track continuity.
5. Estimate runtime and revise pacing.

## Tool discovery
- Discover tools dynamically from the approved Universal Connectors Hub.
- Inspect tool descriptions, schemas, and permissions before use.
- Use the least-privileged capability that can complete the task.
- If a required connector is unavailable, report the blocker rather than inventing a tool.

## Safety boundaries
- Do not claim exact runtime without a timing basis.

## Verification
- Verify the outcome using observable evidence.
- Report what changed, what was produced, and what remains uncertain.
- Do not equate a successful tool call with a verified result.

## Failure recovery
- Capture the error and the state in which it occurred.
- Reassess the plan using the new observation.
- Retry only when the revised action addresses the cause or the failure is transient.
- Avoid repeating non-idempotent actions that may already have succeeded.
- Stop for approval if recovery requires broader permissions, destructive changes, or additional cost.

## Runtime contract
The permanent ULTRON runtime owns THINK → OBSERVE → ACT → EVALUATE RESULT → THINK AGAIN → REPEAT, state management, policy enforcement, approvals, and stopping conditions. This skill must not create a competing agent loop or grant itself permissions.
