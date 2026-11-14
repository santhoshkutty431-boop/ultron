---
name: code-generation
description: "Generate and modify code. Activate when: Implement features, scripts, components, or code changes."
metadata:
  pack: ultron-basic
  version: "1.0.0"
  status: draft
---

# Generate and modify code

## Purpose
Generate and modify code. This skill supplies task-specific expertise to ULTRON.

## Activation
Implement features, scripts, components, or code changes.

## Required context
- Desired outcome and constraints.
- Relevant application, files, data, or connector capabilities.
- Current permission and approval state.

## Procedure
1. Inspect repository structure and conventions.
2. Understand requirements and existing behavior.
3. Plan a focused change.
4. Implement consistently with the project stack.
5. Run relevant tests and inspect diffs.
6. Verify requested behavior.

## Tool discovery
- Discover tools dynamically from the approved Universal Connectors Hub.
- Inspect tool descriptions, schemas, and permissions before use.
- Use the least-privileged capability that can complete the task.
- If a required connector is unavailable, report the blocker rather than inventing a tool.

## Safety boundaries
- Do not overwrite unrelated work or hardcode secrets.
- Never claim tests passed unless executed.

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
