---
name: image-generation
description: "Generate and edit images. Activate when: Create or edit images when an image output is explicitly requested."
metadata:
  pack: ultron-basic
  version: "1.0.0"
  status: draft
---

# Generate and edit images

## Purpose
Generate and edit images. This skill supplies task-specific expertise to ULTRON.

## Activation
Create or edit images when an image output is explicitly requested.

## Required context
- Desired outcome and constraints.
- Relevant application, files, data, or connector capabilities.
- Current permission and approval state.

## Procedure
1. Confirm image intent and use.
2. Define subject, composition, style, and constraints.
3. Use approved image-generation capability.
4. Inspect output against brief.
5. Iterate on observed mismatches.

## Tool discovery
- Discover tools dynamically from the approved Universal Connectors Hub.
- Inspect tool descriptions, schemas, and permissions before use.
- Use the least-privileged capability that can complete the task.
- If a required connector is unavailable, report the blocker rather than inventing a tool.

## Safety boundaries
- Follow image safety and rights policies; do not claim editable source when output is rendered only.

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
