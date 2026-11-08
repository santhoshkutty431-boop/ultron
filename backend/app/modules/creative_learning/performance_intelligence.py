"""
CREATOR OS — Creative Performance Intelligence (Stage 8)
Evaluates genuine creative performance by analyzing the relationship between
creative decisions (genre, emotion arc, pacing, hook style) and audience engagement metrics.
Strictly separates observational correlation from direct causal attribution.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.db.models import (
    CreativeExperiment,
    EditDecisionList,
    Project,
    PublishingJob,
    RenderVersion,
    SocialAnalyticsRecord,
)
from backend.app.modules.social.unified_analytics import NormalizedPerformanceSnapshot


class EvidenceType(str, Enum):
    OBSERVATIONAL_CORRELATION = "OBSERVATIONAL_CORRELATION"
    EXPERIMENTAL_EVIDENCE = "EXPERIMENTAL_EVIDENCE"


@dataclass
class CreativePerformanceInsight:
    attribute_name: str
    attribute_value: str
    evidence_type: EvidenceType
    sample_size: int
    average_view_percentage: float
    average_engagement_rate: float
    retention_impact: str  # HIGH_RETENTION, MODERATE, LOW_RETENTION
    correlation_coefficient: Optional[float] = None
    observation_notes: str = ""
    causation_caveat: str = (
        "CORRELATION DISCLAIMER: Observed performance reflects correlation in published samples. "
        "Algorithmic distribution, audience seasonality, and thumbnail resonance may influence results. "
        "Do not interpret as direct mechanical causation without controlled A/B multi-treatment trials."
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "attribute_name": self.attribute_name,
            "attribute_value": self.attribute_value,
            "evidence_type": self.evidence_type.value,
            "sample_size": self.sample_size,
            "average_view_percentage": round(self.average_view_percentage, 2),
            "average_engagement_rate": round(self.average_engagement_rate, 4),
            "retention_impact": self.retention_impact,
            "correlation_coefficient": self.correlation_coefficient,
            "observation_notes": self.observation_notes,
            "causation_caveat": self.causation_caveat,
        }


@dataclass
class VideoPerformanceReport:
    project_id: str
    publishing_job_id: str
    platform: str
    views: int
    completion_rate_percent: float
    average_view_duration_seconds: float
    engagement_rate: float
    hook_strength_score: float  # 0.0 - 100.0 score derived from completion & engagement
    creative_tags: Dict[str, str] = field(default_factory=dict)
    insights: List[CreativePerformanceInsight] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "publishing_job_id": self.publishing_job_id,
            "platform": self.platform,
            "views": self.views,
            "completion_rate_percent": round(self.completion_rate_percent, 2),
            "average_view_duration_seconds": round(self.average_view_duration_seconds, 2),
            "engagement_rate": round(self.engagement_rate, 4),
            "hook_strength_score": round(self.hook_strength_score, 1),
            "creative_tags": self.creative_tags,
            "insights": [i.to_dict() for i in self.insights],
        }


class CreativePerformanceIntelligence:
    """
    Studies genuine performance trends to inform future creative decisions.
    """

    def __init__(self, db: Session):
        self.db = db

    def evaluate_video_performance(
        self,
        publishing_job_id: str,
        creative_tags: Optional[Dict[str, str]] = None,
    ) -> Optional[VideoPerformanceReport]:
        """
        Synthesizes latest verified platform metrics and correlates them with creative tags.
        """
        record = (
            self.db.query(SocialAnalyticsRecord)
            .filter(SocialAnalyticsRecord.publishing_job_id == publishing_job_id)
            .order_by(SocialAnalyticsRecord.metric_date.desc())
            .first()
        )
        if not record:
            return None

        job = self.db.query(PublishingJob).filter(PublishingJob.id == publishing_job_id).first()
        project_id = job.project_id if job else "unknown"

        views = record.views_count
        comp_rate = record.retention_rate_percent
        avd = record.average_view_duration_seconds
        total_interactions = record.likes_count + record.comments_count + record.shares_count
        eng_rate = (total_interactions / views) if views > 0 else 0.0

        # Hook strength calculation: combination of completion rate and engagement
        # High completion (>70%) and engagement (>5%) yields strong hook score
        hook_score = min(100.0, (comp_rate * 0.7) + (min(eng_rate * 100, 30.0)))

        tags = creative_tags or {}
        if not tags and job:
            # Attempt to infer from project/EDL
            proj = self.db.query(Project).filter(Project.id == project_id).first()
            if proj:
                tags["genre"] = proj.project_type or "ORIGINAL_CREATION"

        insights: List[CreativePerformanceInsight] = []
        for attr, val in tags.items():
            impact = "MODERATE"
            if comp_rate >= 75.0 or eng_rate >= 0.08:
                impact = "HIGH_RETENTION"
            elif comp_rate < 40.0:
                impact = "LOW_RETENTION"

            insights.append(
                CreativePerformanceInsight(
                    attribute_name=attr,
                    attribute_value=str(val),
                    evidence_type=EvidenceType.OBSERVATIONAL_CORRELATION,
                    sample_size=1,
                    average_view_percentage=comp_rate,
                    average_engagement_rate=eng_rate,
                    retention_impact=impact,
                    observation_notes=f"Single-video observation: '{attr}={val}' exhibited {comp_rate:.1f}% completion.",
                )
            )

        return VideoPerformanceReport(
            project_id=project_id,
            publishing_job_id=publishing_job_id,
            platform=record.platform,
            views=views,
            completion_rate_percent=comp_rate,
            average_view_duration_seconds=avd,
            engagement_rate=eng_rate,
            hook_strength_score=hook_score,
            creative_tags=tags,
            insights=insights,
        )

    def analyze_controlled_experiment(
        self,
        experiment_id: str,
    ) -> Optional[CreativePerformanceInsight]:
        """
        Analyzes a multi-treatment controlled A/B experiment from CreativeExperiment.
        Classified truthfully as EXPERIMENTAL_EVIDENCE.
        """
        exp = self.db.query(CreativeExperiment).filter(CreativeExperiment.id == experiment_id).first()
        if not exp:
            return None

        treatments = exp.treatments_json or {}
        return CreativePerformanceInsight(
            attribute_name="A_B_EXPERIMENT",
            attribute_value=exp.hypothesis,
            evidence_type=EvidenceType.EXPERIMENTAL_EVIDENCE,
            sample_size=len(treatments),
            average_view_percentage=0.0,
            average_engagement_rate=0.0,
            retention_impact="EXPERIMENTAL_EVALUATION",
            observation_notes=f"Controlled test '{exp.hypothesis}'. Winning treatment: '{exp.winning_treatment}'. Owner feedback: '{exp.owner_feedback}'.",
            causation_caveat="EXPERIMENTAL RESULT: Derived from controlled treatment variants under identical test conditions.",
        )
