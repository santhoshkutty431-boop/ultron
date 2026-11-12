"""
CREATOR OS — Shared Highlight Generation Domain Service
Connects Transcript loading, SceneDetector visual cut extraction, HighlightScoringEngine,
idempotent HighlightCandidate persistence, and durable Temporal workflow dispatch.
"""

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.db.models import HighlightCandidate, ProductionJob, SourceMedia, Transcript, utc_now
from backend.app.modules.analysis.scene_detector import SceneDetector
from backend.app.modules.highlights.engine import HighlightScoringEngine
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.transcription.schemas import (
    TranscriptResult,
    TranscriptSegmentSchema,
    TranscriptWordSchema,
)
from backend.app.modules.workflows.temporal_client import (
    TemporalWorkflowService,
    get_default_task_queue,
)


class HighlightService:
    """Shared highlight generation service used by REST endpoints, MCP tools, and Temporal."""

    def __init__(
        self,
        db: Session,
        storage_driver=None,
        temporal_service: Optional[TemporalWorkflowService] = None,
    ):
        self.db = db
        self.storage = storage_driver or get_storage_driver()
        self.temporal = temporal_service or TemporalWorkflowService()

    def execute_highlight_generation_sync(
        self,
        media_id: str,
        min_duration: float = 15.0,
        max_duration: float = 60.0,
        top_n: int = 5,
    ) -> List[HighlightCandidate]:
        """Generates and idempotently persists top highlight candidates for source media."""
        media = self.db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
        if not media:
            raise ValueError(f"Source media '{media_id}' not found.")

        transcript = (
            self.db.query(Transcript)
            .filter(Transcript.source_media_id == media.id)
            .order_by(Transcript.created_at.desc())
            .first()
        )
        if not transcript:
            raise ValueError(
                "Cannot generate highlights: media has not been transcribed yet. Run transcription first."
            )

        t_result = TranscriptResult(
            language=transcript.language,
            detected_language=transcript.detected_language or transcript.language,
            duration_seconds=transcript.duration_seconds,
            full_text=transcript.full_text,
            provider_name=transcript.provider_name,
            model_id=transcript.model_id,
            segments=[
                TranscriptSegmentSchema(
                    segment_index=s.segment_index,
                    start_time=s.start_time,
                    end_time=s.end_time,
                    text=s.text,
                    language=s.language,
                    confidence=s.confidence,
                    speaker_id=s.speaker_id,
                    words=[
                        TranscriptWordSchema(
                            word=w.word,
                            start_time=w.start_time,
                            end_time=w.end_time,
                            confidence=w.confidence,
                        )
                        for w in s.words
                    ],
                )
                for s in transcript.segments
            ],
        )

        cuts = []
        try:
            abs_video = self.storage.get_file_path(media.storage_path)
            if abs_video.exists():
                detector = SceneDetector()
                cuts = detector.detect_scenes(abs_video)
        except Exception:
            cuts = []

        engine = HighlightScoringEngine(min_duration=float(min_duration), max_duration=float(max_duration))
        candidates = engine.generate_candidates(t_result, cuts)
        if top_n and len(candidates) > int(top_n):
            candidates = candidates[: int(top_n)]

        # Idempotent clear-and-replace so retries never create duplicate candidates
        self.db.query(HighlightCandidate).filter(
            HighlightCandidate.source_media_id == media.id
        ).delete()

        created_records: List[HighlightCandidate] = []
        for c in candidates:
            rec = HighlightCandidate(
                source_media_id=media.id,
                project_id=media.project_id,
                title=c.title,
                start_time=c.start_time,
                end_time=c.end_time,
                duration_seconds=c.duration_seconds,
                category=c.category,
                overall_score=c.overall_score,
                hook_score=c.hook_score,
                retention_score=c.retention_score,
                flow_score=c.flow_score,
                explanation=c.explanation,
                transcript_excerpt=c.transcript_excerpt,
                status="CANDIDATE",
                metadata_json=c.metadata_json,
            )
            self.db.add(rec)
            created_records.append(rec)

        self.db.commit()
        for r in created_records:
            self.db.refresh(r)
        return created_records

    def start_highlight_generation(
        self,
        media_id: str,
        min_duration: float = 15.0,
        max_duration: float = 60.0,
        top_n: int = 5,
        trigger_workflow: bool = True,
        require_temporal: bool = True,
        require_worker: bool = False,
    ) -> Dict[str, Any]:
        """Validates transcript availability and enqueues HighlightGenerationWorkflow in Temporal."""
        media = self.db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
        if not media:
            raise ValueError(f"Source media '{media_id}' not found.")

        transcript = (
            self.db.query(Transcript)
            .filter(Transcript.source_media_id == media.id)
            .order_by(Transcript.created_at.desc())
            .first()
        )
        if not transcript:
            raise ValueError(
                "Cannot generate highlights: media has not been transcribed yet. Run transcription first."
            )

        if not trigger_workflow:
            recs = self.execute_highlight_generation_sync(
                media_id=media_id,
                min_duration=min_duration,
                max_duration=max_duration,
                top_n=top_n,
            )
            return {
                "status": "COMPLETED",
                "source_media_id": media.id,
                "count": len(recs),
                "highlights": [
                    {
                        "id": r.id,
                        "title": r.title,
                        "start_time": r.start_time,
                        "end_time": r.end_time,
                        "duration_seconds": r.duration_seconds,
                        "category": r.category,
                        "overall_score": r.overall_score,
                        "status": r.status,
                    }
                    for r in recs
                ],
            }

        if require_temporal:
            probe_res = self.temporal.probe_connectivity(check_worker=require_worker)
            if not probe_res.get("reachable"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"Temporal server unavailable at {self.temporal.address} for highlight generation.",
                    error_code="TEMPORAL_UNAVAILABLE",
                )
            if require_worker and not probe_res.get("worker_online"):
                from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

                raise TemporalUnavailableError(
                    f"No active Temporal worker polling '{probe_res.get('task_queue')}'.",
                    error_code="TEMPORAL_WORKER_UNAVAILABLE",
                )

        workflow_id = f"highlights-{media.id}-{int(utc_now().timestamp())}"
        job = ProductionJob(
            project_id=media.project_id,
            pipeline_type="HIGHLIGHT_GENERATION",
            current_step="QUEUED",
            status="QUEUED",
            progress_percent=5,
            temporal_workflow_id=workflow_id,
            task_queue=get_default_task_queue(),
            heartbeat_at=utc_now(),
            heartbeat_detail=f"Queued highlight generation (top_n={top_n})",
            state_data_json={
                "media_id": media.id,
                "transcript_id": transcript.id,
                "min_duration": min_duration,
                "max_duration": max_duration,
                "top_n": top_n,
            },
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        dispatch_info = self.temporal.start_workflow(
            "HighlightGenerationWorkflow",
            {
                "media_id": media.id,
                "project_id": media.project_id,
                "production_job_id": job.id,
                "min_duration": min_duration,
                "max_duration": max_duration,
                "top_n": top_n,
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
            "production_job_id": job.id,
            "source_media_id": media.id,
            "temporal": dispatch_info,
        }
