"""
CREATOR OS — Creative Genome and Experiment Lab (Part 11 & Part 13)
Maintains persistent creative identity, channel voice, stylistic aesthetics,
humor preferences, spending boundaries, and multi-treatment experiment records.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.app.db.models import CreativeExperiment, CreativeGenome


class GenomeProfile(BaseModel):
    channel_name: Optional[str] = "Creator OS Originals"
    brand_voice_description: str = "Witty, energetic, authentic storytelling with cultural resonance"
    favorite_genres: List[str] = Field(default_factory=lambda: ["Animation", "Comedy", "Tech", "Suspense"])
    humor_style: str = "WITTY_RELATABLE"
    visual_aesthetic_preset: str = "MODERN_VIBRANT"
    preferred_editing_pace: str = "DYNAMIC"
    approved_tropes: List[str] = Field(default_factory=lambda: ["Twist endings", "Relatable everyday struggles", "Talking sidekicks"])
    prohibited_tropes: List[str] = Field(default_factory=lambda: ["Cheap jump scares", "Misleading cliffhangers", "Low effort jokes"])
    spending_limits: Dict[str, float] = Field(default_factory=lambda: {
        "max_cost_per_video_usd": 5.0,
        "max_monthly_budget_usd": 100.0,
    })


class CreativeGenomeManager:
    """Manages persistent creator identity, aesthetic preferences, and multi-treatment experiments."""

    def __init__(self, db: Session):
        self.db = db

    def get_or_create_genome(self, user_id: str, default_profile: Optional[GenomeProfile] = None) -> CreativeGenome:
        genome = self.db.query(CreativeGenome).filter(CreativeGenome.user_id == user_id).first()
        if not genome:
            prof = default_profile or GenomeProfile()
            genome = CreativeGenome(
                user_id=user_id,
                channel_name=prof.channel_name,
                brand_voice_description=prof.brand_voice_description,
                favorite_genres=prof.favorite_genres,
                humor_style=prof.humor_style,
                visual_aesthetic_preset=prof.visual_aesthetic_preset,
                preferred_editing_pace=prof.preferred_editing_pace,
                approved_tropes=prof.approved_tropes,
                prohibited_tropes=prof.prohibited_tropes,
                spending_limits_json=prof.spending_limits,
            )
            self.db.add(genome)
            self.db.commit()
            self.db.refresh(genome)
        return genome

    def update_genome(self, user_id: str, updates: Dict[str, Any]) -> CreativeGenome:
        genome = self.get_or_create_genome(user_id)
        for key, val in updates.items():
            if hasattr(genome, key) and val is not None:
                setattr(genome, key, val)
        self.db.commit()
        self.db.refresh(genome)
        return genome

    def record_experiment(
        self,
        project_id: str,
        hypothesis: str,
        treatments: Dict[str, Any],
        winning_treatment: Optional[str] = None,
        owner_feedback: Optional[str] = None,
    ) -> CreativeExperiment:
        exp = CreativeExperiment(
            project_id=project_id,
            hypothesis=hypothesis,
            treatments_json=treatments,
            winning_treatment=winning_treatment,
            owner_feedback=owner_feedback,
            status="ACTIVE" if not winning_treatment else "COMPLETED",
        )
        self.db.add(exp)
        self.db.commit()
        self.db.refresh(exp)
        return exp
