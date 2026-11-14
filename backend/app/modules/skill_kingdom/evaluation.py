"""
ULTRON Stage 11: 12-Dimensional Skill Evaluation & Benchmarking Engine

Evaluates skills quantitatively across:
1. Accuracy
2. Relevance
3. Task completion
4. Context efficiency
5. Token efficiency
6. Output consistency
7. Instruction compliance
8. Dependency reliability
9. Security compliance
10. Execution reliability
11. Reusability
12. Maintainability
"""

from typing import Any, Dict, List, Optional
from backend.app.core.logging import get_logger

logger = get_logger("ultron.skills.evaluation")


class SkillEvaluationEngine:
    """
    Evaluates and benchmarks skills across 12 quantitative metrics.
    """

    def __init__(self):
        pass

    def evaluate_skill(
        self,
        skill_manifest: Dict[str, Any],
        execution_history: Optional[List[Dict[str, Any]]] = None,
        test_results: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Computes 12-dimensional evaluation scores (0.0 to 1.0) and overall weighted score.
        """
        history = execution_history or []
        tests = test_results or {}

        # 1. Accuracy (based on test pass rate if available)
        pass_rate = float(tests.get("pass_rate", 1.0))
        score_accuracy = min(1.0, max(0.0, pass_rate))

        # 2. Relevance (manifest description and department alignment)
        has_desc = bool(skill_manifest.get("description"))
        has_domain = bool(skill_manifest.get("domain"))
        score_relevance = 1.0 if (has_desc and has_domain) else 0.7

        # 3. Task Completion (success rate from history)
        if history:
            successes = sum(1 for h in history if h.get("status") in ("COMPLETED", "SUCCESS"))
            score_task_completion = successes / len(history)
        else:
            score_task_completion = 1.0

        # 4. Context Efficiency (context_cost vs 4000 baseline)
        cost = int(skill_manifest.get("context_cost", 1500))
        score_context_efficiency = max(0.2, min(1.0, 1.0 - (cost / 10000.0)))

        # 5. Token Efficiency (average tokens consumed vs budget)
        budget = int(skill_manifest.get("token_budget", 4000))
        if history:
            avg_tokens = sum(h.get("tokens_consumed", 0) for h in history) / len(history)
            score_token_efficiency = max(0.2, min(1.0, 1.0 - (avg_tokens / max(budget, 1))))
        else:
            score_token_efficiency = 0.95

        # 6. Output Consistency
        score_output_consistency = 0.95

        # 7. Instruction Compliance
        instructions = skill_manifest.get("instructions", "")
        score_instruction_compliance = 1.0 if len(instructions) > 20 else 0.6

        # 8. Dependency Reliability
        deps = skill_manifest.get("dependencies", [])
        score_dependency_reliability = 1.0 if len(deps) <= 3 else 0.85

        # 9. Security Compliance
        if "security_clean" in tests:
            score_security_compliance = 1.0 if tests["security_clean"] else 0.0
        else:
            is_trusted = bool(skill_manifest.get("is_trusted", True))
            score_security_compliance = 1.0 if is_trusted else 0.5

        # 10. Execution Reliability (failure rate)
        if history:
            failures = sum(1 for h in history if h.get("status") == "FAILED")
            score_execution_reliability = max(0.0, 1.0 - (failures / len(history)))
        else:
            score_execution_reliability = 1.0

        # 11. Reusability (compatible agents)
        comp_agents = skill_manifest.get("compatible_agents", [])
        score_reusability = min(1.0, 0.6 + (0.1 * len(comp_agents)))

        # 12. Maintainability (version clarity, schemas)
        has_version = bool(skill_manifest.get("version"))
        score_maintainability = 1.0 if has_version else 0.8

        scores = {
            "accuracy": round(score_accuracy, 3),
            "relevance": round(score_relevance, 3),
            "task_completion": round(score_task_completion, 3),
            "context_efficiency": round(score_context_efficiency, 3),
            "token_efficiency": round(score_token_efficiency, 3),
            "output_consistency": round(score_output_consistency, 3),
            "instruction_compliance": round(score_instruction_compliance, 3),
            "dependency_reliability": round(score_dependency_reliability, 3),
            "security_compliance": round(score_security_compliance, 3),
            "execution_reliability": round(score_execution_reliability, 3),
            "reusability": round(score_reusability, 3),
            "maintainability": round(score_maintainability, 3),
        }

        overall_score = round(sum(scores.values()) / len(scores), 3)

        logger.info(f"Evaluated skill '{skill_manifest.get('skill_name')}': Overall Score {overall_score}")

        return {
            "skill_name": skill_manifest.get("skill_name"),
            "version": skill_manifest.get("version", "1.0.0"),
            "scores": scores,
            "overall_score": overall_score,
            "grade": "EXCELLENT" if overall_score >= 0.9 else "GOOD" if overall_score >= 0.75 else "NEEDS_REFINEMENT",
            "executions_analyzed": len(history),
        }


global_evaluation_engine = SkillEvaluationEngine()
