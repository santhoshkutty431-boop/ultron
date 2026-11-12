from datetime import timedelta
from typing import Any, Dict
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from workers.activities.render_activities import (
        prepare_render_subtitles_activity,
        execute_ffmpeg_render_activity,
    )


@workflow.defn
class ClipRenderingWorkflow:
    """
    Durable workflow coordinating clip rendering:
    1. Subtitle generation (.ass) with HarfBuzz complex shaping
    2. FFmpeg execution (vertical framing, audio ducking, subtitle burn-in)
    3. Post-render QA verification
    4. Immutable version publishing
    """

    @workflow.run
    async def run(self, input_payload: Dict[str, Any]) -> Dict[str, Any]:
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=2),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=20),
            maximum_attempts=3,
        )

        # Step 1: Subtitle preparation
        sub_res = await workflow.execute_activity(
            prepare_render_subtitles_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=2),
            heartbeat_timeout=timedelta(seconds=45),
            retry_policy=retry_policy,
        )

        # Merge subtitle result into payload
        payload_with_sub = dict(input_payload)
        payload_with_sub["subtitle_ass_path"] = sub_res.get("subtitle_ass_path")

        # Step 2: FFmpeg render & QA
        render_res = await workflow.execute_activity(
            execute_ffmpeg_render_activity,
            payload_with_sub,
            start_to_close_timeout=timedelta(minutes=15),
            heartbeat_timeout=timedelta(seconds=45),
            retry_policy=retry_policy,
        )

        return render_res
