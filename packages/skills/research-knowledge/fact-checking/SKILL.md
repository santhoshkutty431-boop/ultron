---
name: fact-checking
description: "Verify factual claims. Activate when: Assess whether claims are supported, contradicted, mixed, or unverified."
metadata:
  pack: ultron-basic
  version: "1.0.0"
  status: draft
---

# Verify factual claims

## Purpose
Verify factual claims. This skill supplies task-specific expertise to ULTRON.

## Activation
Assess whether claims are supported, contradicted, mixed, or unverified.

## Required context
- Desired outcome and constraints.
- Relevant application, files, data, or connector capabilities.
- Current permission and approval state.

## Procedure
1. Break claims into testable parts.
2. Identify confirming and disconfirming evidence.
3. Prioritize primary sources.
4. Check dates and context.
5. Classify each claim with reasoning.

## Tool discovery
- Discover tools dynamically from the approved Universal Connectors Hub.
- Inspect tool descriptions, schemas, and permissions before use.
- Use the least-privileged capability that can complete the task.
- If a required connector is unavailable, report the blocker rather than inventing a tool.

## Safety boundaries
- Absence of evidence is not automatically proof of falsity.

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
