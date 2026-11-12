from datetime import timedelta
from typing import Any, Dict
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from workers.activities.media_activities import (
        extract_audio_stream_activity,
        extract_ffprobe_metadata_activity,
        generate_proxy_video_activity,
        generate_waveform_data_activity,
        validate_media_checksum_activity,
    )


@workflow.defn
class MediaIngestionWorkflow:
    """
    Durable workflow coordinating ingestion of source media:
    1. Checksum validation
    2. FFprobe technical metadata analysis
    3. Clean audio track extraction for transcription
    4. Fast 720p web scrubbing proxy generation
    5. Waveform peak data extraction
    """

    @workflow.run
    async def run(self, input_payload: Dict[str, Any]) -> Dict[str, Any]:
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=2),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
        )

        # Step 1: Validate checksum
        checksum_result = await workflow.execute_activity(
            validate_media_checksum_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=2),
            heartbeat_timeout=timedelta(seconds=45),
            retry_policy=retry_policy,
        )

        # Step 2: Extract FFprobe metadata
        metadata_result = await workflow.execute_activity(
            extract_ffprobe_metadata_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=1),
            heartbeat_timeout=timedelta(seconds=30),
            retry_policy=retry_policy,
        )

        # Step 3: Extract Audio Stream
        audio_result = await workflow.execute_activity(
            extract_audio_stream_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=5),
            heartbeat_timeout=timedelta(seconds=45),
            retry_policy=retry_policy,
        )

        # Step 4: Generate Proxy Video
        proxy_result = await workflow.execute_activity(
            generate_proxy_video_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=5),
            heartbeat_timeout=timedelta(seconds=45),
            retry_policy=retry_policy,
        )

        # Step 5: Generate Waveform Peaks
        waveform_result = await workflow.execute_activity(
            generate_waveform_data_activity,
            input_payload,
            start_to_close_timeout=timedelta(minutes=2),
            heartbeat_timeout=timedelta(seconds=45),
            retry_policy=retry_policy,
        )

        return {
            "status": "COMPLETED",
            "media_id": input_payload["media_id"],
            "project_id": input_payload["project_id"],
            "checksum": checksum_result,
            "metadata": metadata_result,
            "assets": {
                "audio": audio_result,
                "proxy": proxy_result,
                "waveform": waveform_result,
            }
        }
