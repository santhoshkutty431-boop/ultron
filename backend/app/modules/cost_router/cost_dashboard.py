"""
CREATOR OS — Production Cost Intelligence & Budget Hard Stop (Stage 8)
Tracks operational expenditure across LLMs, diffusion image generation, neural speech,
transcription, video rendering, cloud storage, and bandwidth.
Enforces pre-execution budget caps to prevent unexpected API overruns.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.models import CostRecord, CreativeGenome, Project, utc_now

logger = get_logger("creator_os.cost_intelligence")


class BudgetExceededError(Exception):
    """Raised when an operation is halted prior to launch due to budget caps."""
    pass


@dataclass
class CostBreakdownSummary:
    total_cost_usd: float
    by_task_type: Dict[str, float]
    by_provider: Dict[str, float]
    by_project: Dict[str, float]
    record_count: int
    period_start: str
    period_end: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_cost_usd": round(self.total_cost_usd, 4),
            "by_task_type": {k: round(v, 4) for k, v in self.by_task_type.items()},
            "by_provider": {k: round(v, 4) for k, v in self.by_provider.items()},
            "by_project": {k: round(v, 4) for k, v in self.by_project.items()},
            "record_count": self.record_count,
            "period_start": self.period_start,
            "period_end": self.period_end,
        }


class ProductionCostIntelligence:
    """
    Monitors all API and rendering expenditure, provides budget visibility,
    and enforces pre-execution budget hard stops.
    """

    DEFAULT_MAX_VIDEO_BUDGET_USD = 5.0
    DEFAULT_MONTHLY_BUDGET_USD = 100.0

    def __init__(self, db: Session):
        self.db = db

    def record_expenditure(
        self,
        project_id: str,
        task_type: str,  # TEXT_LLM, IMAGE_GEN, TTS_VOICE, VIDEO_GEN, SPEECH_RECOG, RENDERING, STORAGE
        provider: str,
        model_name: str,
        units_used: float,
        cost_usd: float,
        unit_type: str = "TOKENS",
    ) -> CostRecord:
        """Records an immutable financial expenditure entry."""
        rec = CostRecord(
            project_id=project_id,
            task_type=task_type,
            provider_name=provider,
            model_name=model_name,
            tokens_or_units=int(units_used),
            cost_usd=cost_usd,
        )
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def check_pre_execution_budget(
        self,
        project_id: str,
        estimated_cost_usd: float,
    ) -> Tuple[bool, str]:
        """
        Pre-execution stop check:
        Evaluates project total cost + estimated cost against the creator's configured spending boundaries.
        Returns (is_permitted, reason).
        """
        # Sum existing project costs
        spent = (
            self.db.query(func.sum(CostRecord.cost_usd))
            .filter(CostRecord.project_id == project_id)
            .scalar()
            or 0.0
        )

        # Get spending limits from project owner's genome
        proj = self.db.query(Project).filter(Project.id == project_id).first()
        max_per_video = self.DEFAULT_MAX_VIDEO_BUDGET_USD
        if proj:
            genome = self.db.query(CreativeGenome).filter(CreativeGenome.user_id == proj.owner_id).first()
            if genome and genome.spending_limits_json:
                max_per_video = float(genome.spending_limits_json.get("max_cost_per_video_usd", max_per_video))

        projected_total = spent + estimated_cost_usd
        if projected_total > max_per_video:
            reason = (
                f"Budget cap exceeded: Projected cost ${projected_total:.4f} USD "
                f"(current spent: ${spent:.4f} + estimated: ${estimated_cost_usd:.4f}) "
                f"exceeds per-video budget limit of ${max_per_video:.2f} USD."
            )
            logger.warning(reason)
            return False, reason

        return True, f"Budget check passed: Projected total ${projected_total:.4f} USD is within limit ${max_per_video:.2f} USD."

    def get_cost_summary(
        self,
        project_id: Optional[str] = None,
        days: int = 30,
    ) -> CostBreakdownSummary:
        """
        Aggregates operational costs grouped by task type, provider, and project.
        """
        query = self.db.query(CostRecord)
        if project_id:
            query = query.filter(CostRecord.project_id == project_id)

        records = query.all()

        total = sum(r.cost_usd for r in records)
        by_task: Dict[str, float] = {}
        by_prov: Dict[str, float] = {}
        by_proj: Dict[str, float] = {}

        for r in records:
            by_task[r.task_type] = by_task.get(r.task_type, 0.0) + r.cost_usd
            by_prov[r.provider_name] = by_prov.get(r.provider_name, 0.0) + r.cost_usd
            by_proj[r.project_id] = by_proj.get(r.project_id, 0.0) + r.cost_usd

        now_iso = datetime.now(timezone.utc).isoformat()
        return CostBreakdownSummary(
            total_cost_usd=total,
            by_task_type=by_task,
            by_provider=by_prov,
            by_project=by_proj,
            record_count=len(records),
            period_start=now_iso,
            period_end=now_iso,
        )
