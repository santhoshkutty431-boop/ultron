"""
CREATOR OS — Durable Stage 3B Production Temporal Workflows
Includes retries, retry limits, heartbeat timeouts, and activity idempotency for:
  - MediaTranscriptionWorkflow
  - HighlightGenerationWorkflow
  - AnimationProductionWorkflow
  - ExportPackageWorkflow
"""

from datetime import timedelta
from typing import Any, Dict
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from workers.activities.production_activities import (
        execute_animation_prep_activity,
        execute_export_package_activity,
        execute_highlight_generation_activity,
        execute_media_transcription_activity,
    )


@workflow.defn
class MediaTranscriptionWorkflow:
    """Durable workflow executing CPU-safe local or API speech transcription."""

    @workflow.run
    async def run(self, input_payload: Dict[str, Any]) -> Dict[str, Any]:
        return await workflow.execute_activity(
            execute_media_transcription_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=30),
            heartbeat_timeout=timedelta(seconds=60),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=3),
                backoff_coefficient=2.0,
                maximum_interval=timedelta(seconds=30),
                maximum_attempts=3,
            ),
        )


@workflow.defn
class HighlightGenerationWorkflow:
    """Durable workflow scoring transcript & scene cuts into highlight candidates."""

    @workflow.run
    async def run(self, input_payload: Dict[str, Any]) -> Dict[str, Any]:
        return await workflow.execute_activity(
            execute_highlight_generation_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=10),
            heartbeat_timeout=timedelta(seconds=45),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=2),
                backoff_coefficient=2.0,
                maximum_interval=timedelta(seconds=20),
                maximum_attempts=3,
            ),
        )


@workflow.defn
class AnimationProductionWorkflow:
    """Durable workflow preparing autonomous animation concept/storyboard/pre-viz."""

    @workflow.run
    async def run(self, input_payload: Dict[str, Any]) -> Dict[str, Any]:
        return await workflow.execute_activity(
            execute_animation_prep_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=20),
            heartbeat_timeout=timedelta(seconds=60),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=3),
                backoff_coefficient=2.0,
                maximum_interval=timedelta(seconds=30),
                maximum_attempts=3,
            ),
        )


@workflow.defn
class ExportPackageWorkflow:
    """Durable workflow packaging render output into MANUAL_EXPORT + AWAITING_REVIEW."""

    @workflow.run
    async def run(self, input_payload: Dict[str, Any]) -> Dict[str, Any]:
        return await workflow.execute_activity(
            execute_export_package_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=5),
            heartbeat_timeout=timedelta(seconds=45),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=2),
                backoff_coefficient=2.0,
                maximum_interval=timedelta(seconds=15),
                maximum_attempts=3,
            ),
        )
