"""
CREATOR OS — Social Publishing Workflow
Durable Temporal workflow managing resilient video uploads with anti-duplicate checks.
"""

from datetime import timedelta
from typing import Any, Dict
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from workers.activities.publishing_activities import (
        execute_platform_upload_activity,
        reconcile_remote_publishing_state_activity,
        validate_publishing_prerequisites_activity,
    )


@workflow.defn
class SocialPublishingWorkflow:
    """
    Durable workflow executing social publishing:
      1. Validate cryptographic approval signature, SHA-256 integrity, and platform media specs.
      2. Check remote platform state to reconcile existing uploads (anti-duplicate guard).
      3. If not already published, execute upload activity with chunking/container polling.
    """

    @workflow.run
    async def run(self, input_payload: Dict[str, Any]) -> Dict[str, Any]:
        # Step 1: Validate Prerequisites
        val_res = await workflow.execute_activity(
            validate_publishing_prerequisites_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=2),
            retry_policy=RetryPolicy(maximum_attempts=1),
        )

        merged_payload = dict(input_payload)
        merged_payload.update(val_res)

        # Step 2: Reconcile Remote State (Anti-duplicate check)
        reconcile_res = await workflow.execute_activity(
            reconcile_remote_publishing_state_activity,
            merged_payload,
            start_to_close_timeout=timedelta(minutes=2),
            retry_policy=RetryPolicy(maximum_attempts=2),
        )

        if reconcile_res.get("reconciled"):
            return {
                "status": "PUBLISHED",
                "published_url": reconcile_res.get("published_url"),
                "remote_media_id": reconcile_res.get("video_id") or reconcile_res.get("remote_media_id"),
                "reconciled": True,
            }

        # Step 3: Execute Upload Activity with safe retry
        upload_retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=5),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(minutes=1),
            maximum_attempts=3,
        )

        upload_res = await workflow.execute_activity(
            execute_platform_upload_activity,
            merged_payload,
            start_to_close_timeout=timedelta(minutes=15),
            retry_policy=upload_retry_policy,
        )

        return upload_res
