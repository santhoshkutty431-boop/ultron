"""
ULTRON Stage 12: Advanced Skill Benchmark & Comparative Evaluation Engine

Performs rigorous head-to-head comparative evaluations between candidate versions
and baseline production versions across the 12 Stage 11 dimensions + Stage 12 regression metrics.

Produces structured tournament benchmarks with objective metrics:
- 12-dimensional delta breakdown
- Improvement percentage
- Regression probability
- Concrete promotion recommendations (PROMOTE / REFINE_FURTHER / REJECT)
"""

from typing import Any, Dict, List, Optional
from backend.app.core.logging import get_logger
from backend.app.modules.skill_kingdom.evaluation import global_evaluation_engine

logger = get_logger("ultron.skills.evolution.benchmark")


class SkillBenchmarkEngine:
    """
    Executes objective comparative benchmarking tournaments between candidate and baseline skills.
    """

    def compare_candidate_with_baseline(
        self,
        candidate_manifest: Dict[str, Any],
        baseline_manifest: Optional[Dict[str, Any]] = None,
        sandbox_results: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Conducts head-to-head evaluation between candidate and baseline.
        """
        c_tests = sandbox_results or {}
        pass_rate = float(c_tests.get("pass_rate", 1.0))
        sec_clean = bool(c_tests.get("security_clean", True))

        # Evaluate Candidate
        candidate_eval = global_evaluation_engine.evaluate_skill(
            candidate_manifest,
            test_results=c_tests,
        )
        c_score = candidate_eval["overall_score"]
        c_scores = candidate_eval["scores"]

        # Evaluate or Synthesize Baseline
        if baseline_manifest:
            baseline_eval = global_evaluation_engine.evaluate_skill(baseline_manifest)
            b_score = baseline_eval["overall_score"]
            b_scores = baseline_eval["scores"]
            b_version = baseline_manifest.get("version", "1.0.0")
        else:
            # Baseline benchmark for a completely new skill starts at a conservative neutral standard (0.75)
            b_score = 0.750
            b_scores = {k: 0.750 for k in c_scores.keys()}
            b_version = "0.0.0-none"

        delta_score = round(c_score - b_score, 3)
        improvement_pct = round((delta_score / max(b_score, 0.001)) * 100.0, 2)

        # Calculate regression probability across critical dimensions (accuracy, security, execution)
        regressions = 0
        critical_dims = ["accuracy", "security_compliance", "execution_reliability", "context_efficiency"]
        for dim in critical_dims:
            if c_scores.get(dim, 1.0) < b_scores.get(dim, 1.0) - 0.05:
                regressions += 1

        regression_probability = round(regressions / len(critical_dims), 2)

        # Formulate Recommendation
        if not sec_clean:
            recommendation = "REJECT"
            eval_notes = "Security violations detected during sandbox execution."
        elif pass_rate < 0.60 or regression_probability > 0.40:
            recommendation = "REJECT"
            eval_notes = f"High regression probability ({regression_probability}) or poor test pass rate ({pass_rate*100:.1f}%)."
        elif delta_score > 0 and pass_rate >= 0.85:
            recommendation = "PROMOTE"
            eval_notes = f"Demonstrated {improvement_pct}% measurable improvement with clean security and {pass_rate*100:.1f}% test pass rate."
        elif pass_rate >= 0.75:
            recommendation = "REFINE_FURTHER"
            eval_notes = "Promising candidate, but marginal improvement. Additional refinement iteration recommended."
        else:
            recommendation = "REJECT"
            eval_notes = "Failed to satisfy minimum acceptance thresholds."

        breakdown = {}
        for dim in c_scores:
            breakdown[dim] = {
                "candidate": c_scores[dim],
                "baseline": b_scores.get(dim, 0.75),
                "delta": round(c_scores[dim] - b_scores.get(dim, 0.75), 3),
            }

        result = {
            "skill_name": candidate_manifest.get("skill_name"),
            "candidate_version": candidate_manifest.get("version", "0.1.0-draft"),
            "baseline_version": b_version,
            "candidate_score": c_score,
            "baseline_score": b_score,
            "delta_score": delta_score,
            "improvement_pct": improvement_pct,
            "regression_probability": regression_probability,
            "scores_breakdown": breakdown,
            "test_pass_rate": pass_rate,
            "security_clean": sec_clean,
            "recommendation": recommendation,
            "evaluator_notes": eval_notes,
        }

        logger.info(
            f"Benchmark tournament for '{candidate_manifest.get('skill_name')}': "
            f"Candidate {c_score} vs Baseline {b_score} (Δ {delta_score}, {improvement_pct}%) -> {recommendation}"
        )
        return result


global_benchmark_engine = SkillBenchmarkEngine()
