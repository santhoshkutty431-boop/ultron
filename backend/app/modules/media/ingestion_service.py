"""
CREATOR OS — Shared Safe Media Ingestion Domain Service
Handles allowlisted local video import, streaming SHA-256 deduplication,
FFprobe verification, storage persistence, and durable Temporal workflow dispatch.
"""

import hashlib
import mimetypes
from pathlib import Path
from typing import Any, Dict, Optional
import uuid

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import get_logger
from backend.app.db.models import ProductionJob, Project, SourceMedia, utc_now
from backend.app.modules.bridge.documentation import (
    ALLOWED_MEDIA_EXTENSIONS,
    SafeMediaDirectoryRegistry,
)
from backend.app.modules.media.ffprobe import FFprobeExtractor
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.workflows.temporal_client import (
    TemporalWorkflowService,
    get_default_task_queue,
)

logger = get_logger("creator_os.media.ingestion")


def compute_file_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    hasher = hashlib.sha256()
    with open(file_path, "rb") as fh:
        while chunk := fh.read(chunk_size):
            hasher.update(chunk)
    return hasher.hexdigest()


class MediaIngestionService:
    """Shared local & uploaded media ingestion service backed by Temporal durability."""

    def __init__(
        self,
        db: Session,
        storage_driver=None,
        temporal_service: Optional[TemporalWorkflowService] = None,
    ):
        self.db = db
        self.storage = storage_driver or get_storage_driver()
        self.temporal = temporal_service or TemporalWorkflowService()

    def import_local_media(
        self,
        project_id: str,
        file_path: str,
        trigger_workflow: bool = True,
        require_temporal: bool = True,
        require_worker: bool = False,
        directory_registry: Optional[SafeMediaDirectoryRegistry] = None,
    ) -> Dict[str, Any]:
        """
        Safely imports an allowlisted local media file into Creator OS storage:
          1. Validates project existence and allowlisted path containment.
          2. Streams SHA-256 checksum & deduplicates existing identical SourceMedia.
          3. Probes metadata with FFprobe before writing into managed storage.
          4. Checks Temporal availability BEFORE disk/DB mutations when Temporal is required.
          5. Copies into storage, creates SourceMedia + ProductionJob, and queues
             MediaIngestionWorkflow cleanly.
        """
        proj = self.db.query(Project).filter(Project.id == project_id).first()
        if not proj:
            raise ValueError(f"Project '{project_id}' not found.")

        reg = directory_registry or SafeMediaDirectoryRegistry()
        resolved_source = reg.resolve_allowed_file(file_path)

        ext = resolved_source.suffix.lower()
        if ext not in ALLOWED_MEDIA_EXTENSIONS:
            raise ValueError(
                f"Unsupported file extension '{ext}'. Allowed media formats: {sorted(ALLOWED_MEDIA_EXTENSIONS)}"
            )

        file_size = resolved_source.stat().st_size
        if file_size <= 0:
            raise ValueError(f"Media file '{resolved_source.name}' is empty (0 bytes).")

        sha256_hash = compute_file_sha256(resolved_source)

        # Idempotent deduplication by project + SHA-256
        existing = (
            self.db.query(SourceMedia)
            .filter(
                SourceMedia.project_id == proj.id,
                SourceMedia.sha256_hash == sha256_hash,
            )
            .first()
        )
        if existing:
            try:
                existing_disk_path = self.storage.get_file_path(existing.storage_path)
            except Exception:
                existing_disk_path = Path(existing.storage_path)
            if existing_disk_path.exists():
                return {
                    "status": "DEDUPLICATED",
                    "deduplicated": True,
                    "media_id": existing.id,
                    "project_id": proj.id,
                    "file_name": existing.file_name,
                    "storage_path": existing.storage_path,
                    "sha256_hash": existing.sha256_hash,
                    "duration_seconds": existing.duration_seconds,
                    "width": existing.width,
                    "height": existing.height,
                    "aspect_ratio": existing.aspect_ratio,
                    "media_status": existing.status,
                    "message": "Identical media already imported into this project (SHA-256 match).",
                }

        # Probe media metadata before copying/mutating
        probe = FFprobeExtractor().extract(resolved_source)

        # Fail fast honestly if durable workflow execution is required and Temporal is offline
        if trigger_workflow and require_temporal:
            probe_res = self.temporal.probe_connectivity(check_worker=require_worker)
            if not probe_res.get("reachable"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"Temporal server is unavailable at {self.temporal.address} (status={probe_res.get('status')}). "
                    "Media import halted cleanly before mutating storage or DB.",
                    error_code="TEMPORAL_UNAVAILABLE",
                )
            if require_worker and not probe_res.get("worker_online"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"Temporal server reachable, but no active worker is polling '{probe_res.get('task_queue')}'.",
                    error_code="TEMPORAL_WORKER_UNAVAILABLE",
                )

        media_id = str(uuid.uuid4())
        safe_name = resolved_source.name.replace(" ", "_")
        storage_rel_key = f"projects/{proj.id}/source/{media_id}_{safe_name}"
        self.storage.save_file(resolved_source, storage_rel_key)

        guessed_mime, _ = mimetypes.guess_type(resolved_source.name)
        mime_type = guessed_mime or "video/mp4"
        video_meta = probe.video_stream
        audio_meta = probe.audio_stream

        source_media = SourceMedia(
            id=media_id,
            project_id=proj.id,
            file_name=resolved_source.name,
            file_size_bytes=file_size,
            storage_path=storage_rel_key,
            sha256_hash=sha256_hash,
            mime_type=mime_type,
            duration_seconds=probe.duration_seconds,
            width=video_meta.width if video_meta else 0,
            height=video_meta.height if video_meta else 0,
            aspect_ratio=video_meta.aspect_ratio if video_meta else "16:9",
            frame_rate=video_meta.frame_rate if video_meta else 0.0,
            video_codec=video_meta.codec if video_meta else None,
            audio_codec=audio_meta.codec if audio_meta else None,
            audio_channels=audio_meta.channels if audio_meta else 0,
            audio_sample_rate=audio_meta.sample_rate if audio_meta else 0,
            overall_bitrate=probe.overall_bitrate,
            rotation=video_meta.rotation if video_meta else 0,
            status="PROCESSING" if trigger_workflow else "READY",
            source_origin_path=str(resolved_source),
            ingest_mode="LOCAL_IMPORT",
            metadata_json=probe.model_dump(),
        )
        self.db.add(source_media)
        self.db.flush()

        job_id = None
        dispatch_info: Optional[Dict[str, Any]] = None
        if trigger_workflow:
            workflow_id = f"ingest-{media_id}"
            job = ProductionJob(
                project_id=proj.id,
                pipeline_type="MEDIA_INGESTION",
                current_step="QUEUED",
                status="QUEUED",
                progress_percent=5,
                temporal_workflow_id=workflow_id,
                task_queue=get_default_task_queue(),
                heartbeat_at=utc_now(),
                heartbeat_detail="Queued local media ingestion workflow",
                state_data_json={
                    "media_id": media_id,
                    "source_path": storage_rel_key,
                    "sha256_hash": sha256_hash,
                },
            )
            self.db.add(job)
            self.db.commit()
            self.db.refresh(job)
            job_id = job.id

            if settings.APP_ENV != "testing" or require_temporal:
                dispatch_info = self.temporal.start_workflow(
                    "MediaIngestionWorkflow",
                    {
                        "media_id": media_id,
                        "project_id": proj.id,
                        "production_job_id": job.id,
                        "storage_path": storage_rel_key,
                        "expected_sha256": sha256_hash,
                    },
                    workflow_id=workflow_id,
                    require_worker=require_worker,
                )
                job.temporal_run_id = dispatch_info.get("run_id")
                job.task_queue = dispatch_info.get("task_queue")
                job.updated_at = utc_now()
                self.db.commit()
        else:
            self.db.commit()

        return {
            "status": "QUEUED" if dispatch_info else source_media.status,
            "deduplicated": False,
            "media_id": source_media.id,
            "project_id": proj.id,
            "file_name": source_media.file_name,
            "file_size_bytes": source_media.file_size_bytes,
            "storage_path": source_media.storage_path,
            "sha256_hash": source_media.sha256_hash,
            "duration_seconds": source_media.duration_seconds,
            "width": source_media.width,
            "height": source_media.height,
            "aspect_ratio": source_media.aspect_ratio,
            "production_job_id": job_id,
            "temporal": dispatch_info,
        }
