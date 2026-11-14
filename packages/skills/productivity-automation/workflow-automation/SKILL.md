---
name: workflow-automation
description: "Automate repeatable workflows. Activate when: Connect tools and actions into repeatable processes."
metadata:
  pack: ultron-basic
  version: "1.0.0"
  status: draft
---

# Automate repeatable workflows

## Purpose
Automate repeatable workflows. This skill supplies task-specific expertise to ULTRON.

## Activation
Connect tools and actions into repeatable processes.

## Required context
- Desired outcome and constraints.
- Relevant application, files, data, or connector capabilities.
- Current permission and approval state.

## Procedure
1. Map trigger, inputs, steps, and outputs.
2. Reuse existing workflows where possible.
3. Design idempotent steps.
4. Add approval gates.
5. Test safely and monitor results.

## Tool discovery
- Discover tools dynamically from the approved Universal Connectors Hub.
- Inspect tool descriptions, schemas, and permissions before use.
- Use the least-privileged capability that can complete the task.
- If a required connector is unavailable, report the blocker rather than inventing a tool.

## Safety boundaries
- Do not activate recurring or external actions without authorization.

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
