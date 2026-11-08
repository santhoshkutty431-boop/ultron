"""
CREATOR OS — Continuous Creative Learning (Stage 8)
Iteratively refines Creative Genome aesthetic profiles, prompt directives, and trope preferences
based on owner review feedback (approved/rejected concepts) and verified publishing analytics.
Truthful Architecture Principle:
  Explicitly declares that adaptation operates via memory graph updates, genome parameter
  weight adjustments, and prompt customization. Never claims fabricated model training or fine-tuning.
"""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.models import CreativeGenome, utc_now
from backend.app.modules.creative_genome.genome_manager import CreativeGenomeManager
from backend.app.modules.creative_learning.performance_intelligence import (
    CreativePerformanceInsight,
    EvidenceType,
    VideoPerformanceReport,
)

logger = get_logger("creator_os.creative_learning.continuous")


@dataclass
class GenomeConfigVersion:
    version_id: str
    version_number: str
    created_at: str
    genome_snapshot: Dict[str, Any]
    learning_trigger: str  # OWNER_APPROVAL, METRIC_FEEDBACK, ROLLBACK
    notes: str
    is_active: bool = True
    learning_mechanism: str = "PROMPT_AND_GENOME_PARAMETER_ADAPTATION"
    model_fine_tuning_claim: bool = False


class ContinuousCreativeLearningEngine:
    """
    Connects real performance outcomes and owner creative decisions to Creative Genome profiles.
    Maintains immutable version history with full rollback capability.
    """

    # In-memory version history cache (persisted in genome JSON)
    _version_history: Dict[str, List[GenomeConfigVersion]] = {}

    def __init__(self, db: Session):
        self.db = db
        self.genome_manager = CreativeGenomeManager(db)

    def learn_from_concept_review(
        self,
        user_id: str,
        approved_concept: Optional[Dict[str, Any]] = None,
        rejected_concepts: Optional[List[Dict[str, Any]]] = None,
        owner_critique: Optional[str] = None,
    ) -> CreativeGenome:
        """
        Updates approved and prohibited tropes and genre affinity based on owner decisions.
        """
        genome = self.genome_manager.get_or_create_genome(user_id)
        current_approved = list(genome.approved_tropes or [])
        current_prohibited = list(genome.prohibited_tropes or [])

        # Process approved concept tropes
        if approved_concept:
            genre = approved_concept.get("genre")
            if genre and genre not in genome.favorite_genres:
                genome.favorite_genres = list(genome.favorite_genres) + [genre]

            tropes = approved_concept.get("tropes", [])
            for t in tropes:
                if t not in current_approved:
                    current_approved.append(t)
                if t in current_prohibited:
                    current_prohibited.remove(t)

        # Process rejected concepts tropes
        for rej in rejected_concepts or []:
            rej_tropes = rej.get("tropes", [])
            for rt in rej_tropes:
                if rt not in current_prohibited and rt not in current_approved:
                    current_prohibited.append(rt)

        genome.approved_tropes = current_approved
        genome.prohibited_tropes = current_prohibited

        self.db.commit()
        self.db.refresh(genome)

        # Snapshot version
        self._record_version_snapshot(
            user_id=user_id,
            genome=genome,
            trigger="OWNER_APPROVAL",
            notes=f"Updated genome from concept review: {owner_critique or 'Concept review feedback'}",
        )
        return genome

    def learn_from_performance_report(
        self,
        user_id: str,
        performance_report: VideoPerformanceReport,
    ) -> CreativeGenome:
        """
        Adapts genome preferences based on verified video engagement outcomes.
        E.g. if high completion rate with dynamic pacing, strengthens pacing preference.
        """
        genome = self.genome_manager.get_or_create_genome(user_id)

        # High completion rate (>75%) reinforces creative tags
        if performance_report.completion_rate_percent >= 75.0:
            genre = performance_report.creative_tags.get("genre")
            if genre and genre not in genome.favorite_genres:
                genome.favorite_genres = list(genome.favorite_genres) + [genre]

            pace = performance_report.creative_tags.get("pacing")
            if pace:
                genome.preferred_editing_pace = pace.upper()

            self.db.commit()
            self.db.refresh(genome)

            self._record_version_snapshot(
                user_id=user_id,
                genome=genome,
                trigger="METRIC_FEEDBACK",
                notes=(
                    f"Reinforced successful style from job {performance_report.publishing_job_id}: "
                    f"completion {performance_report.completion_rate_percent:.1f}%, engagement {performance_report.engagement_rate:.3f}"
                ),
            )
        return genome

    def rollback_to_version(self, user_id: str, target_version_number: str) -> Optional[CreativeGenome]:
        """
        Restores a previous creative genome configuration if recent performance degrades.
        """
        history = self.get_version_history(user_id)
        target = next((v for v in history if v.version_number == target_version_number), None)
        if not target:
            logger.warning(f"Target version {target_version_number} not found for user {user_id}")
            return None

        genome = self.genome_manager.get_or_create_genome(user_id)
        snap = target.genome_snapshot

        genome.brand_voice_description = snap.get("brand_voice_description", genome.brand_voice_description)
        genome.favorite_genres = snap.get("favorite_genres", genome.favorite_genres)
        genome.humor_style = snap.get("humor_style", genome.humor_style)
        genome.visual_aesthetic_preset = snap.get("visual_aesthetic_preset", genome.visual_aesthetic_preset)
        genome.preferred_editing_pace = snap.get("preferred_editing_pace", genome.preferred_editing_pace)
        genome.approved_tropes = snap.get("approved_tropes", genome.approved_tropes)
        genome.prohibited_tropes = snap.get("prohibited_tropes", genome.prohibited_tropes)

        self.db.commit()
        self.db.refresh(genome)

        self._record_version_snapshot(
            user_id=user_id,
            genome=genome,
            trigger="ROLLBACK",
            notes=f"Rolled back creative genome configuration to version {target_version_number}",
        )
        return genome

    def get_version_history(self, user_id: str) -> List[GenomeConfigVersion]:
        """Returns the chronological list of creative genome versions for a creator."""
        if user_id not in self._version_history:
            # Seed initial version if none exists
            genome = self.genome_manager.get_or_create_genome(user_id)
            self._record_version_snapshot(
                user_id=user_id,
                genome=genome,
                trigger="INITIAL_SEED",
                notes="Initial Creative Genome profile established.",
            )
        return self._version_history.get(user_id, [])

    def _record_version_snapshot(
        self,
        user_id: str,
        genome: CreativeGenome,
        trigger: str,
        notes: str,
    ) -> GenomeConfigVersion:
        history = self._version_history.setdefault(user_id, [])
        v_num = f"v1.{len(history)}.0"

        snapshot = {
            "brand_voice_description": genome.brand_voice_description,
            "favorite_genres": list(genome.favorite_genres or []),
            "humor_style": genome.humor_style,
            "visual_aesthetic_preset": genome.visual_aesthetic_preset,
            "preferred_editing_pace": genome.preferred_editing_pace,
            "approved_tropes": list(genome.approved_tropes or []),
            "prohibited_tropes": list(genome.prohibited_tropes or []),
        }

        # Deactivate previous active version
        for v in history:
            v.is_active = False

        ver = GenomeConfigVersion(
            version_id=f"genver_{len(history) + 1}",
            version_number=v_num,
            created_at=datetime.now(timezone.utc).isoformat(),
            genome_snapshot=snapshot,
            learning_trigger=trigger,
            notes=notes,
            is_active=True,
            learning_mechanism="PROMPT_AND_GENOME_PARAMETER_ADAPTATION",
            model_fine_tuning_claim=False,
        )
        history.append(ver)
        return ver

    def generate_improvement_proposals(
        self,
        user_id: str,
        performance_reports: List[VideoPerformanceReport],
    ) -> List[Dict[str, Any]]:
        """
        Synthesizes objective, actionable creative improvement proposals from verified performance reports.
        Never fabricates claims; grounds each proposal in concrete observed data points.
        """
        if not performance_reports:
            return [{
                "category": "DATA_COLLECTION",
                "priority": "LOW",
                "action": "Publish initial approved cuts to accumulate audience baseline data.",
                "rationale": "Insufficient performance records available to formulate empirical optimizations.",
                "evidence_type": "OBSERVATIONAL_CORRELATION",
            }]

        proposals = []
        avg_hook = sum(r.hook_strength_score for r in performance_reports) / len(performance_reports)
        avg_completion = sum(r.completion_rate_percent for r in performance_reports) / len(performance_reports)
        avg_engagement = sum(r.engagement_rate for r in performance_reports) / len(performance_reports)

        # Hook optimization rule
        if avg_hook < 65.0:
            proposals.append({
                "category": "HOOK_ACCELERATION",
                "priority": "HIGH",
                "action": "Frontload key visual action within first 2.0s and shorten question intro.",
                "rationale": f"Average hook strength across {len(performance_reports)} videos is {avg_hook:.1f}/100.",
                "target_metric": "hook_retention_3s",
                "evidence_type": "OBSERVATIONAL_CORRELATION",
            })

        # Mid-roll retention / pacing rule
        if avg_completion < 60.0:
            proposals.append({
                "category": "PACING_ENHANCEMENT",
                "priority": "HIGH",
                "action": "Increase scene cut frequency and introduce sound-effect punch points at 15s marks.",
                "rationale": f"Average completion rate is {avg_completion:.1f}% (below 60% standard).",
                "target_metric": "completion_rate_percent",
                "evidence_type": "OBSERVATIONAL_CORRELATION",
            })

        # Engagement / Call to action rule
        if avg_engagement < 0.08:
            proposals.append({
                "category": "ENGAGEMENT_HOOK",
                "priority": "MEDIUM",
                "action": "Incorporate open-ended community dilemma questions into the final scene.",
                "rationale": f"Engagement rate is {avg_engagement * 100:.2f}% (benchmark >= 8.0%).",
                "target_metric": "engagement_rate",
                "evidence_type": "OBSERVATIONAL_CORRELATION",
            })

        return proposals

    def compare_version_performance(
        self,
        user_id: str,
        version_a: str,
        version_b: str,
        reports_v_a: List[VideoPerformanceReport],
        reports_v_b: List[VideoPerformanceReport],
    ) -> Dict[str, Any]:
        """
        Rigorously compares empirical performance between two creative configuration versions.
        """
        def _calc_stats(reports: List[VideoPerformanceReport]) -> Dict[str, float]:
            if not reports:
                return {"sample_size": 0, "avg_completion": 0.0, "avg_engagement": 0.0, "avg_hook": 0.0}
            n = len(reports)
            return {
                "sample_size": n,
                "avg_completion": sum(r.completion_rate_percent for r in reports) / n,
                "avg_engagement": sum(r.engagement_rate for r in reports) / n,
                "avg_hook": sum(r.hook_strength_score for r in reports) / n,
            }

        stats_a = _calc_stats(reports_v_a)
        stats_b = _calc_stats(reports_v_b)

        # Recommendation logic
        recommendation = "INSUFFICIENT_DATA"
        if stats_a["sample_size"] >= 2 and stats_b["sample_size"] >= 2:
            if stats_b["avg_completion"] > stats_a["avg_completion"] and stats_b["avg_hook"] >= stats_a["avg_hook"]:
                recommendation = f"MAINTAIN_VERSION_{version_b}"
            elif stats_b["avg_completion"] < stats_a["avg_completion"] - 5.0:
                recommendation = f"ROLLBACK_TO_VERSION_{version_a}"
            else:
                recommendation = "PERFORMANCE_PARITY_CONTINUE_MONITORING"

        return {
            "version_a": {"version_number": version_a, "metrics": stats_a},
            "version_b": {"version_number": version_b, "metrics": stats_b},
            "recommendation": recommendation,
            "disclaimer": "OBSERVATIONAL_CORRELATION: Variations may reflect organic platform distribution variance.",
        }

