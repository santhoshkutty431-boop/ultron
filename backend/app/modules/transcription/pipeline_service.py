"""
CREATOR OS — Shared Transcription Pipeline Domain Service
Unifies local Whisper / API provider resolution, idempotent Transcript persistence,
ProductionJob tracking, and durable Temporal workflow dispatch across REST & MCP.
"""

import os
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db.models import (
    ProductionJob,
    SourceMedia,
    Transcript,
    TranscriptSegment,
    TranscriptWord,
    utc_now,
)
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.transcription.adapters.local_whisper import (
    LocalWhisperTranscriptionAdapter,
)
from backend.app.modules.transcription.base import TranscriptionNotConfiguredError
from backend.app.modules.transcription.service import get_transcription_provider
from backend.app.modules.workflows.temporal_client import (
    TemporalWorkflowService,
    get_default_task_queue,
)


class TranscriptionPipelineService:
    """Shared transcription execution and Temporal orchestration service."""

    def __init__(
        self,
        db: Session,
        storage_driver=None,
        temporal_service: Optional[TemporalWorkflowService] = None,
    ):
        self.db = db
        self.storage = storage_driver or get_storage_driver()
        self.temporal = temporal_service or TemporalWorkflowService()

    @staticmethod
    def resolve_provider(model_size: Optional[str] = None):
        """
        Resolves active transcription provider.
        Prefers configured cloud provider if TRANSCRIPTION_API_KEY is set, otherwise
        LocalWhisperTranscriptionAdapter (or deterministic test provider in APP_ENV=testing).
        """
        provider_pref = (settings.TRANSCRIPTION_PROVIDER or "").strip().lower()
        if not settings.TRANSCRIPTION_API_KEY and provider_pref in ("", "local_whisper", "whisper", "faster-whisper"):
            if settings.APP_ENV == "testing":
                return get_transcription_provider()
            return LocalWhisperTranscriptionAdapter(model_size=model_size)
        return get_transcription_provider()

    def execute_transcription_sync(
        self,
        media_id: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
        model_size: Optional[str] = None,
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> Transcript:
        """
        Runs actual speech-to-text transcription and persists Transcript/Segments/Words
        idempotently. Executed inside Temporal activity (production/dev) or test fixture runner.
        """
        media = self.db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
        if not media:
            raise ValueError(f"Source media '{media_id}' not found.")

        audio_path = self.storage.get_file_path(media.storage_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Media file not found on storage disk: {media.storage_path}")

        provider = self.resolve_provider(model_size=model_size)
        if not provider.is_configured():
            raise TranscriptionNotConfiguredError(
                "Transcription provider is not configured. Install 'faster-whisper' for offline CPU "
                "transcription or configure TRANSCRIPTION_API_KEY in .env."
            )

        if isinstance(provider, LocalWhisperTranscriptionAdapter):
            result = provider.transcribe(
                audio_path,
                language=language,
                prompt=prompt,
                progress_callback=progress_callback,
            )
        else:
            result = provider.transcribe(audio_path, language=language, prompt=prompt)

        # Replace existing transcript for same media cleanly on forced re-run or retry
        existing = self.db.query(Transcript).filter(Transcript.source_media_id == media.id).all()
        for old_t in existing:
            self.db.delete(old_t)
        self.db.flush()

        transcript_record = Transcript(
            source_media_id=media.id,
            project_id=media.project_id,
            language=result.language,
            detected_language=result.detected_language,
            provider_name=result.provider_name,
            model_id=result.model_id,
            status="COMPLETED",
            duration_seconds=result.duration_seconds,
            full_text=result.full_text,
        )
        self.db.add(transcript_record)
        self.db.flush()

        for seg in result.segments:
            seg_rec = TranscriptSegment(
                transcript_id=transcript_record.id,
                segment_index=seg.segment_index,
                start_time=seg.start_time,
                end_time=seg.end_time,
                text=seg.text,
                language=seg.language,
                confidence=seg.confidence,
                speaker_id=seg.speaker_id,
            )
            self.db.add(seg_rec)
            self.db.flush()

            for w in seg.words:
                word_rec = TranscriptWord(
                    segment_id=seg_rec.id,
                    word=w.word,
                    start_time=w.start_time,
                    end_time=w.end_time,
                    confidence=w.confidence,
                )
                self.db.add(word_rec)

        self.db.commit()
        self.db.refresh(transcript_record)
        return transcript_record

    def start_transcription(
        self,
        media_id: str,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
        model_size: Optional[str] = None,
        force: bool = False,
        trigger_workflow: bool = True,
        require_temporal: bool = True,
        require_worker: bool = False,
    ) -> Dict[str, Any]:
        """
        Validates media + provider readiness, prevents duplicate active jobs,
        and dispatches durable MediaTranscriptionWorkflow via Temporal.
        """
        media = self.db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
        if not media:
            raise ValueError(f"Source media '{media_id}' not found.")

        audio_path = self.storage.get_file_path(media.storage_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"Source media file missing on disk: {media.storage_path}")

        if not force:
            existing_t = (
                self.db.query(Transcript)
                .filter(Transcript.source_media_id == media.id, Transcript.status == "COMPLETED")
                .order_by(Transcript.created_at.desc())
                .first()
            )
            if existing_t:
                return {
                    "status": "COMPLETED",
                    "deduplicated": True,
                    "transcript_id": existing_t.id,
                    "source_media_id": media.id,
                    "provider_name": existing_t.provider_name,
                    "model_id": existing_t.model_id,
                    "language": existing_t.language,
                    "message": "Existing completed transcript reused (set force=True to regenerate).",
                }

        provider = self.resolve_provider(model_size=model_size)
        if not provider.is_configured():
            raise TranscriptionNotConfiguredError(
                "Local/API transcription provider is not configured. Install approved 'faster-whisper' "
                "dependencies or configure TRANSCRIPTION_API_KEY in .env."
            )

        if not trigger_workflow:
            t_rec = self.execute_transcription_sync(
                media_id=media_id,
                language=language,
                prompt=prompt,
                model_size=model_size,
            )
            return {
                "status": "COMPLETED",
                "deduplicated": False,
                "transcript_id": t_rec.id,
                "source_media_id": media.id,
                "provider_name": t_rec.provider_name,
                "model_id": t_rec.model_id,
                "language": t_rec.language,
            }

        # Check active job dedup
        active_jobs = (
            self.db.query(ProductionJob)
            .filter(
                ProductionJob.project_id == media.project_id,
                ProductionJob.pipeline_type == "TRANSCRIPTION",
                ProductionJob.status.in_(["QUEUED", "RUNNING", "PROCESSING"]),
            )
            .all()
        )
        for aj in active_jobs:
            if (aj.state_data_json or {}).get("media_id") == media.id:
                return {
                    "status": aj.status,
                    "deduplicated": True,
                    "production_job_id": aj.id,
                    "source_media_id": media.id,
                    "temporal_workflow_id": aj.temporal_workflow_id,
                    "temporal_run_id": aj.temporal_run_id,
                }

        workflow_id = f"transcribe-{media.id}"
        if force:
            workflow_id = f"transcribe-{media.id}-{int(utc_now().timestamp())}"

        if require_temporal:
            probe_res = self.temporal.probe_connectivity(check_worker=require_worker)
            if not probe_res.get("reachable"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"Temporal server is unavailable at {self.temporal.address}. Cannot enqueue durable transcription.",
                    error_code="TEMPORAL_UNAVAILABLE",
                )
            if require_worker and not probe_res.get("worker_online"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"No active Temporal worker polling '{probe_res.get('task_queue')}'.",
                    error_code="TEMPORAL_WORKER_UNAVAILABLE",
                )

        job = ProductionJob(
            project_id=media.project_id,
            pipeline_type="TRANSCRIPTION",
            current_step="QUEUED",
            status="QUEUED",
            progress_percent=5,
            temporal_workflow_id=workflow_id,
            task_queue=get_default_task_queue(),
            heartbeat_at=utc_now(),
            heartbeat_detail=f"Queued transcription ({model_size or settings.LOCAL_WHISPER_MODEL})",
            state_data_json={
                "media_id": media.id,
                "language": language,
                "model_size": model_size or settings.LOCAL_WHISPER_MODEL,
            },
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        dispatch_info = self.temporal.start_workflow(
            "MediaTranscriptionWorkflow",
            {
                "media_id": media.id,
                "project_id": media.project_id,
                "production_job_id": job.id,
                "language": language,
                "prompt": prompt,
                "model_size": model_size,
            },
            workflow_id=workflow_id,
            require_worker=require_worker,
        )
        job.temporal_run_id = dispatch_info.get("run_id")
        job.task_queue = dispatch_info.get("task_queue")
        job.updated_at = utc_now()
        self.db.commit()

        return {
            "status": "QUEUED",
            "deduplicated": bool(dispatch_info.get("deduplicated")),
            "production_job_id": job.id,
            "source_media_id": media.id,
            "temporal": dispatch_info,
        }
