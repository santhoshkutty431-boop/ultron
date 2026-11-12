"""
CREATOR OS — Temporal Durable Workflow Worker Entrypoint

Connects to the configured Temporal server (settings.TEMPORAL_ADDRESS / TEMPORAL_NAMESPACE)
and executes Creator OS ingestion, rendering, and publishing workflows and activities.
"""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
import sys
from pathlib import Path
from typing import Optional

from temporalio.client import Client
from temporalio.worker import Worker

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


async def run_worker(
    temporal_address: Optional[str] = None,
    namespace: Optional[str] = None,
    task_queue: Optional[str] = None,
    max_workers: int = 2,
    max_concurrent_activities: int = 2,
) -> None:
    """Connects to Temporal and runs the Creator OS worker until cancelled."""
    os.chdir(str(REPO_ROOT))

    from backend.app.core.config import settings
    from backend.app.core.logging import get_logger
    from backend.app.db.migrations import run_sqlite_migrations
    from backend.app.db.models import Base
    from backend.app.db.session import engine
    from workers.activities.media_activities import (
        extract_audio_stream_activity,
        extract_ffprobe_metadata_activity,
        generate_proxy_video_activity,
        generate_waveform_data_activity,
        validate_media_checksum_activity,
    )
    from workers.activities.mission_activities import (
        assemble_and_verify_mission_activity,
        checkpoint_scene_clip_activity,
        plan_mission_activity,
        prepare_flow_session_activity,
    )
    from workers.activities.production_activities import (
        execute_animation_prep_activity,
        execute_export_package_activity,
        execute_highlight_generation_activity,
        execute_media_transcription_activity,
    )
    from workers.activities.publishing_activities import (
        execute_platform_upload_activity,
        reconcile_remote_publishing_state_activity,
        validate_publishing_prerequisites_activity,
    )
    from workers.activities.render_activities import (
        execute_ffmpeg_render_activity,
        prepare_render_subtitles_activity,
    )
    from workers.workflows.media_ingestion import MediaIngestionWorkflow
    from workers.workflows.mission_workflow import AutonomousMissionWorkflow
    from workers.workflows.production_workflows import (
        AnimationProductionWorkflow,
        ExportPackageWorkflow,
        HighlightGenerationWorkflow,
        MediaTranscriptionWorkflow,
    )
    from workers.workflows.publishing_workflow import SocialPublishingWorkflow
    from workers.workflows.rendering_workflow import ClipRenderingWorkflow

    # Ensure schema & WAL/busy_timeout migrations are applied before polling
    Base.metadata.create_all(bind=engine)
    run_sqlite_migrations(engine)

    logger = get_logger("creator_os.temporal_worker")
    target_address = temporal_address or settings.TEMPORAL_ADDRESS
    target_namespace = namespace or settings.TEMPORAL_NAMESPACE
    target_queue = task_queue or os.environ.get("CREATOR_OS_TASK_QUEUE", "creator-os-tasks")

    logger.info(
        f"Connecting Temporal worker to {target_address} "
        f"(namespace={target_namespace}, task_queue={target_queue})..."
    )
    client = await Client.connect(target_address, namespace=target_namespace)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        worker = Worker(
            client,
            task_queue=target_queue,
            workflows=[
                MediaIngestionWorkflow,
                MediaTranscriptionWorkflow,
                HighlightGenerationWorkflow,
                ClipRenderingWorkflow,
                AnimationProductionWorkflow,
                ExportPackageWorkflow,
                SocialPublishingWorkflow,
                AutonomousMissionWorkflow,
            ],
            activities=[
                validate_media_checksum_activity,
                extract_ffprobe_metadata_activity,
                extract_audio_stream_activity,
                generate_proxy_video_activity,
                generate_waveform_data_activity,
                execute_media_transcription_activity,
                execute_highlight_generation_activity,
                prepare_render_subtitles_activity,
                execute_ffmpeg_render_activity,
                execute_animation_prep_activity,
                execute_export_package_activity,
                validate_publishing_prerequisites_activity,
                reconcile_remote_publishing_state_activity,
                execute_platform_upload_activity,
                plan_mission_activity,
                prepare_flow_session_activity,
                checkpoint_scene_clip_activity,
                assemble_and_verify_mission_activity,
            ],
            activity_executor=executor,
            max_concurrent_activities=max_concurrent_activities,
        )
        logger.info(f"Creator OS Temporal worker polling task queue '{target_queue}'.")
        await worker.run()


def main() -> None:
    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
