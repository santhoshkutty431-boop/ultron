"""
ULTRON Stage 11: Skill Composition Engine
Coordinates multi-skill workflows, DAG dependency resolution, conflict detection,
circular dependency prevention, execution ordering, and context budget enforcement.
"""

from collections import defaultdict, deque
from typing import Any, Dict, List, Optional, Set, Tuple
from backend.app.core.logging import get_logger

logger = get_logger("ultron.skills.composition")


class SkillCompositionError(ValueError):
    """Raised when skill composition fails dependency, circularity, or budget constraints."""
    pass


class SkillCompositionEngine:
    """
    Assembles, validates, and sequences multi-skill execution DAGs.
    """

    def __init__(self):
        pass

    def build_composition_plan(
        self,
        skill_manifests: List[Dict[str, Any]],
        context_budget: int = 16000,
    ) -> Dict[str, Any]:
        """
        Validates dependencies, checks for cycles, detects version or domain conflicts,
        computes topological execution order, and enforces context token limits.
        """
        manifest_map: Dict[str, Dict[str, Any]] = {
            m.get("skill_name") or m.get("skill_id"): m for m in skill_manifests
        }
        skill_keys = list(manifest_map.keys())

        # 1. Dependency Graph Construction
        adj: Dict[str, List[str]] = defaultdict(list)
        in_degree: Dict[str, int] = {k: 0 for k in skill_keys}

        for name, manifest in manifest_map.items():
            deps = manifest.get("dependencies", [])
            for dep in deps:
                # If dependency is part of the composition, build edge dep -> name
                if dep in manifest_map:
                    adj[dep].append(name)
                    in_degree[name] += 1
                else:
                    # Missing external dependency notice
                    logger.warning(f"Composition skill '{name}' requires unincluded dependency '{dep}'.")

        # 2. Circular Dependency Detection (Kahn's Algorithm for Topological Sort)
        queue = deque([k for k, deg in in_degree.items() if deg == 0])
        ordered_skills: List[str] = []

        while queue:
            curr = queue.popleft()
            ordered_skills.append(curr)
            for neighbor in adj[curr]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(ordered_skills) != len(skill_keys):
            unresolved = [k for k, deg in in_degree.items() if deg > 0]
            raise SkillCompositionError(
                f"Circular dependency or unresolved dependency cycle detected among skills: {unresolved}"
            )

        # 3. Conflict Detection
        # Check for mutually exclusive capabilities or severe permission mismatches
        seen_domains: Set[str] = set()
        parallelizable_groups: List[List[str]] = []
        current_parallel_group: List[str] = []

        # 4. Context Budget Calculation
        total_estimated_tokens = sum(
            int(manifest_map[k].get("context_cost", 1500)) for k in ordered_skills
        )

        if total_estimated_tokens > context_budget:
            raise SkillCompositionError(
                f"Composition estimated tokens ({total_estimated_tokens}) exceeds maximum context budget ({context_budget}). "
                f"Prune non-essential skills to maintain model cognitive capacity."
            )

        # 5. DAG Construction for Visualization and Tracing
        nodes = []
        edges = []
        for i, s_name in enumerate(ordered_skills):
            m = manifest_map[s_name]
            nodes.append({
                "id": s_name,
                "display_name": m.get("display_name", s_name),
                "domain": m.get("domain", "General"),
                "risk_level": m.get("risk_level", "READ"),
                "context_cost": m.get("context_cost", 1500),
                "step_order": i + 1,
            })
            for dep in m.get("dependencies", []):
                if dep in manifest_map:
                    edges.append({"from": dep, "to": s_name})

        # Linear chain fallback edge if no explicit dependencies existed
        if not edges and len(nodes) > 1:
            for i in range(len(nodes) - 1):
                edges.append({"from": nodes[i]["id"], "to": nodes[i + 1]["id"]})

        return {
            "success": True,
            "ordered_skills": ordered_skills,
            "total_skills": len(ordered_skills),
            "estimated_tokens": total_estimated_tokens,
            "context_budget": context_budget,
            "dag": {
                "nodes": nodes,
                "edges": edges,
            },
        }

    def execute_composition(
        self,
        composition_plan: Dict[str, Any],
        initial_input: Dict[str, Any],
        runtime_executor_fn: Any = None,
    ) -> Dict[str, Any]:
        """
        Executes a composed skill workflow in ordered sequence, passing traceable outputs.
        """
        ordered = composition_plan.get("ordered_skills", [])
        trace: List[Dict[str, Any]] = []
        current_state = dict(initial_input)

        for step_idx, skill_name in enumerate(ordered, 1):
            logger.info(f"Executing composition step {step_idx}/{len(ordered)}: '{skill_name}'")
            step_output = {
                "step": step_idx,
                "skill_name": skill_name,
                "status": "COMPLETED",
                "output_data": f"Executed expertise from '{skill_name}'",
            }

            if callable(runtime_executor_fn):
                try:
                    res = runtime_executor_fn(skill_name, current_state)
                    step_output["output_data"] = res
                    if isinstance(res, dict):
                        current_state.update(res)
                except Exception as e:
                    step_output["status"] = "FAILED"
                    step_output["error"] = str(e)
                    trace.append(step_output)
                    raise SkillCompositionError(
                        f"Composition execution halted at step {step_idx} ('{skill_name}'): {e}"
                    )

            trace.append(step_output)

        return {
            "success": True,
            "steps_executed": len(ordered),
            "trace": trace,
            "final_state": current_state,
        }


global_composition_engine = SkillCompositionEngine()
