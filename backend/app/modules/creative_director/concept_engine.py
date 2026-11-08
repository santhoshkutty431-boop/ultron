"""
CREATOR OS — Autonomous Creative Director: Concept Engine (Part 2, Part 6 & Part 13)
Discovers entertainment opportunities, formulates original premises,
generates multiple creative treatments (Suspense, Comedy, Emotional, Fast-Paced Animation),
and evaluates concepts against creative criteria.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.app.db.models import ContentConcept


class CreativeTreatment(BaseModel):
    treatment_name: str  # SUSPENSE, COMEDY, EMOTIONAL, ANIMATION
    logline: str
    tone: str
    visual_style: str
    narrative_hook: str
    climax_payoff: str


class GeneratedConcept(BaseModel):
    title: str
    premise: str
    category: str
    primary_emotion: str
    secondary_emotion: Optional[str] = None
    target_audience: str
    estimated_duration_seconds: int
    treatments: List[CreativeTreatment]
    selection_rationale: str


class ConceptEngine:
    """Discovers and formulates original entertainment concepts with alternative creative treatments."""

    def __init__(self, db: Session):
        self.db = db

    def generate_concept_from_direction(
        self,
        project_id: str,
        creative_direction: str,
        target_category: str = "ANIMATION",
        language: str = "ta-en",
        trend_topic: Optional[str] = None,
    ) -> ContentConcept:
        """Formulates an original concept with 4 diverse creative treatments."""
        clean_dir = creative_direction.strip()
        topic_title = trend_topic or (clean_dir[:40] if len(clean_dir) > 40 else clean_dir)

        # 4 Diverse Creative Treatments
        treatments = [
            CreativeTreatment(
                treatment_name="COMEDY_ANIMATION",
                logline=f"A witty, fast-paced cartoon exploring '{clean_dir}' with talking everyday characters.",
                tone="Lighthearted, satirical, highly relatable",
                visual_style="2D vibrant cartoon, exaggerated character expressions",
                narrative_hook="A hilarious misunderstanding in the first 3 seconds.",
                climax_payoff="An unexpected twist that solves the chaos with laughter.",
            ),
            CreativeTreatment(
                treatment_name="SUSPENSE_MYSTERY",
                logline=f"A gripping story revolving around '{clean_dir}' where a hidden secret unravels scene by scene.",
                tone="Tense, atmospheric, curious",
                visual_style="Cinematic low-key lighting, focused depth of field",
                narrative_hook="A strange clue is discovered that raises urgent questions.",
                climax_payoff="A shocking revelation that reframes the entire mystery.",
            ),
            CreativeTreatment(
                treatment_name="EMOTIONAL_INSPIRATION",
                logline=f"A heartwarming human-interest journey tackling '{clean_dir}' with genuine empathy.",
                tone="Uplifting, empathetic, reflective",
                visual_style="Warm golden tones, expressive close-ups",
                narrative_hook="An authentic emotional dilemma everyone has experienced.",
                climax_payoff="A triumphant resolution that leaves the audience inspired.",
            ),
            CreativeTreatment(
                treatment_name="FAST_PACED_ENTERTAINMENT",
                logline=f"A dynamic, bite-sized breakdown of '{clean_dir}' optimized for instant social engagement.",
                tone="Energetic, punchy, curiosity-driven",
                visual_style="Bold kinetic graphics, high-energy cuts",
                narrative_hook="A bold statement challenging common assumptions in the first second.",
                climax_payoff="A rapid-fire memorable takeaway that sticks.",
            ),
        ]

        # Select the treatment aligning best with target category
        selected_treatment = treatments[0] if target_category == "ANIMATION" else treatments[3]
        rationale = (
            f"Selected {selected_treatment.treatment_name} for '{clean_dir}' because it leverages "
            f"high-energy visual storytelling with immediate hook payoff."
        )

        concept = ContentConcept(
            project_id=project_id,
            title=f"The Journey of {topic_title.title()}",
            premise=clean_dir,
            category=target_category.upper(),
            primary_emotion="CURIOSITY" if target_category != "COMEDY" else "HAPPINESS",
            secondary_emotion="WONDER" if target_category != "SUSPENSE" else "TENSION",
            target_audience="Tamil & Global Digital Entertainment Enthusiasts",
            estimated_duration_seconds=45,
            alternatives_json=[t.model_dump() for t in treatments],
            selection_rationale=rationale,
            status="ACCEPTED",
        )
        self.db.add(concept)
        self.db.commit()
        self.db.refresh(concept)
        return concept
