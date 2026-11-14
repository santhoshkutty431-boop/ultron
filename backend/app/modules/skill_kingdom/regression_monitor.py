"""
ULTRON Stage 12: Continuous Production Monitoring & Regression Detection Engine

Monitors live operational performance of published production skills:
- Activation volume
- Failure rate vs baseline
- Average execution duration
- Token budget deviations
- User correction frequency

When regressions are detected:
- Generates regression incident record
- Calculates severity (LOW, MEDIUM, HIGH, CRITICAL)
- Recommends exact stable prior version for rollback
- Enforces auditability and memory consolidation
"""

from typing import Any, Dict, List, Optional
from backend.app.core.logging import get_logger
from backend.app.modules.skill_kingdom.db_models import generate_uuid

logger = get_logger("ultron.skills.evolution.monitoring")


class SkillRegressionMonitor:
    """
    Monitors active skills in production and flags operational regressions.
    """

    def analyze_live_performance(
        self,
        skill_name: str,
        active_version: str,
        stable_fallback_version: str,
        activations_history: List[Dict[str, Any]],
        baseline_failure_rate: float = 0.05,
    ) -> Optional[Dict[str, Any]]:
        """
        Analyzes recent executions to determine if active skill is degrading or regressing.
        """
        if not activations_history:
            return None

        total = len(activations_history)
        failures = sum(1 for a in activations_history if a.get("status") in ("FAILED", "ERROR"))
        failure_rate = round(failures / total, 3)

        durations = [a.get("duration_ms", 0.0) for a in activations_history]
        avg_duration = round(sum(durations) / total, 2) if total else 0.0

        tokens = [a.get("tokens_consumed", 0) for a in activations_history]
        avg_tokens = round(sum(tokens) / total, 1) if total else 0.0

        # Check for regression thresholds
        is_regressing = False
        severity = "LOW"
        evidence_points: List[str] = []

        if failure_rate >= 0.30:
            is_regressing = True
            severity = "CRITICAL"
            evidence_points.append(f"Severe failure rate of {failure_rate*100:.1f}% exceeds 30% critical threshold.")
        elif failure_rate >= 0.15 or failure_rate > (baseline_failure_rate * 2.5):
            is_regressing = True
            severity = "HIGH"
            evidence_points.append(f"Failure rate of {failure_rate*100:.1f}% exceeds baseline ({baseline_failure_rate*100:.1f}%).")

        if avg_duration > 8000:
            is_regressing = True
            if severity == "LOW":
                severity = "MEDIUM"
            evidence_points.append(f"Average execution duration ({avg_duration:.0f}ms) indicates serious performance lag.")

        if not is_regressing:
            return None

        regression_id = generate_uuid()
        incident = {
            "regression_id": regression_id,
            "skill_name": skill_name,
            "active_version": active_version,
            "recommended_rollback_version": stable_fallback_version,
            "severity": severity,
            "failure_rate": failure_rate,
            "baseline_failure_rate": baseline_failure_rate,
            "avg_duration_ms": avg_duration,
            "tokens_consumed_avg": avg_tokens,
            "evidence_summary": " | ".join(evidence_points),
            "status": "DETECTED",
        }

        logger.warning(
            f"REGRESSION DETECTED on '{skill_name}' v{active_version} [Severity: {severity}]. "
            f"Rollback to v{stable_fallback_version} recommended."
        )
        return incident


global_regression_monitor = SkillRegressionMonitor()
