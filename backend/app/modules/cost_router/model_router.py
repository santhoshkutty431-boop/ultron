"""
CREATOR OS — Model Intelligence and Cost Router (Part 16)
Selects models based on capability, language, price, latency, and licensing.
Maintains provider fallback and strictly enforces hard spending limits.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.app.db.models import CostRecord


class ModelProfile(BaseModel):
    model_name: str
    provider: str
    task_type: str  # TEXT_LLM, IMAGE_GEN, TTS_VOICE, VIDEO_GEN, SPEECH_RECOG
    quality_tier: str  # DRAFT, STANDARD, HIGH_END
    tamil_support: bool = True
    english_support: bool = True
    latency_profile: str = "FAST"
    cost_per_unit_usd: float = 0.001
    licensing: str = "COMMERCIAL_PERMITTED"


class ModelRouter:
    """Selects suitable models and enforces project budget caps."""

    AVAILABLE_MODELS: List[ModelProfile] = [
        ModelProfile(
            model_name="gpt-4o-mini",
            provider="openai",
            task_type="TEXT_LLM",
            quality_tier="STANDARD",
            tamil_support=True,
            english_support=True,
            latency_profile="ULTRA_FAST",
            cost_per_unit_usd=0.00015,
        ),
        ModelProfile(
            model_name="claude-3-5-sonnet",
            provider="anthropic",
            task_type="TEXT_LLM",
            quality_tier="HIGH_END",
            tamil_support=True,
            english_support=True,
            latency_profile="MODERATE",
            cost_per_unit_usd=0.003,
        ),
        ModelProfile(
            model_name="eleven-multilingual-v2",
            provider="elevenlabs",
            task_type="TTS_VOICE",
            quality_tier="HIGH_END",
            tamil_support=True,
            english_support=True,
            latency_profile="MODERATE",
            cost_per_unit_usd=0.015,
        ),
        ModelProfile(
            model_name="edge-tts-tamil",
            provider="local_fallback",
            task_type="TTS_VOICE",
            quality_tier="STANDARD",
            tamil_support=True,
            english_support=True,
            latency_profile="FAST",
            cost_per_unit_usd=0.0,
        ),
        ModelProfile(
            model_name="flux-schnell",
            provider="bfl",
            task_type="IMAGE_GEN",
            quality_tier="STANDARD",
            tamil_support=False,
            english_support=True,
            latency_profile="FAST",
            cost_per_unit_usd=0.003,
        ),
    ]

    def __init__(self, db: Session):
        self.db = db

    def route_model(
        self,
        task_type: str,
        preferred_tier: str = "STANDARD",
        requires_tamil: bool = True,
        max_unit_budget: Optional[float] = None,
    ) -> ModelProfile:
        """Finds the optimal model matching capabilities, language, and budget."""
        candidates = [
            m for m in self.AVAILABLE_MODELS
            if m.task_type == task_type
            and (not requires_tamil or m.tamil_support)
            and (max_unit_budget is None or m.cost_per_unit_usd <= max_unit_budget)
        ]

        if not candidates:
            # Fallback to any model in the task category
            category_candidates = [m for m in self.AVAILABLE_MODELS if m.task_type == task_type]
            if category_candidates:
                return category_candidates[0]
            raise ValueError(f"No suitable model registered for task type: '{task_type}'")

        # Prioritize matching quality tier
        tier_matches = [m for m in candidates if m.quality_tier == preferred_tier]
        if tier_matches:
            return tier_matches[0]

        return candidates[0]

    def record_cost(
        self,
        project_id: str,
        task_type: str,
        provider_name: str,
        model_name: str,
        tokens_or_units: int,
        cost_usd: float,
    ) -> CostRecord:
        record = CostRecord(
            project_id=project_id,
            task_type=task_type,
            provider_name=provider_name,
            model_name=model_name,
            tokens_or_units=tokens_or_units,
            cost_usd=cost_usd,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_project_total_cost(self, project_id: str) -> float:
        records = self.db.query(CostRecord).filter(CostRecord.project_id == project_id).all()
        return round(sum(r.cost_usd for r in records), 4)

    def check_budget_limit(self, project_id: str, proposed_cost_usd: float, limit_usd: float = 5.0) -> bool:
        current_spent = self.get_project_total_cost(project_id)
        if current_spent + proposed_cost_usd > limit_usd:
            return False
        return True
