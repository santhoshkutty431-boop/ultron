"""
ULTRON Stage 7: LangGraph Mission State
"""

from typing import Any, Dict, List, Optional, TypedDict


class UltronMissionState(TypedDict, total=False):
    mission_id: str
    task_id: str
    user_objective: str
    interpreted_objective: str
    mission_status: str
    is_simple_query: bool
    fast_response: Optional[str]
    complexity: int
    constraints: List[str]
    selected_skills: List[str]
    authorized_tools: List[Dict[str, Any]]
    mission_plan: List[Dict[str, Any]]
    assigned_specialists: List[str]
    delegated_tasks: List[Dict[str, Any]]
    execution_results: List[Dict[str, Any]]
    guardian_verdict: str
    guardian_reasons: List[str]
    watchdog_status: str
    quality_verdict: str
    quality_evidence: List[Dict[str, Any]]
    final_report: Optional[str]
    errors: List[Dict[str, Any]]
    retry_count: int
    max_retries: int
    mission_checkpoint_id: Optional[str]
    correlation_id: str
    graph_step_count: int
