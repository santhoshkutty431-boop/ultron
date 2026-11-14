"""
ULTRON Stage 9: Central Management Coordinators
- ChiefCoordinatorAgent: High-level cross-department routing and conflict escalation.
- MissionCoordinationAgent: Decomposes missions into DAG task graphs across 18 departments.
- TaskAllocationAgent: Matches tasks to department specialists by capability and workload.
- ParallelExecutionCoordinator: Schedules concurrent execution, tracks dependencies, merges results.
"""

from __future__ import annotations
import datetime
import logging
import uuid
from typing import Any, Dict, List, Optional, Set

from backend.app.modules.kingdom.registry import kingdom_registry
from backend.app.modules.kingdom.db_models import AgentLifecycleState, utc_now

logger = logging.getLogger("ultron.kingdom.coordinator")


class TaskGraphNode:
    """Represents a discrete task within a decomposed mission DAG."""

    def __init__(
        self,
        task_id: str,
        title: str,
        department_id: str,
        preferred_template_id: str,
        description: str,
        dependencies: Optional[List[str]] = None,
        estimated_duration_sec: int = 60,
        token_budget: int = 8000,
        risk_ceiling: str = "WRITE",
    ) -> None:
        self.task_id = task_id
        self.title = title
        self.department_id = department_id
        self.preferred_template_id = preferred_template_id
        self.description = description
        self.dependencies: List[str] = dependencies or []
        self.estimated_duration_sec = estimated_duration_sec
        self.token_budget = token_budget
        self.risk_ceiling = risk_ceiling
        self.status = "PENDING"  # PENDING, READY, RUNNING, COMPLETED, FAILED, BLOCKED
        self.assigned_specialist_id: Optional[str] = None
        self.worker_id: Optional[str] = None
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        self.created_at = utc_now().isoformat()
        self.completed_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "department_id": self.department_id,
            "preferred_template_id": self.preferred_template_id,
            "description": self.description,
            "dependencies": self.dependencies,
            "estimated_duration_sec": self.estimated_duration_sec,
            "token_budget": self.token_budget,
            "risk_ceiling": self.risk_ceiling,
            "status": self.status,
            "assigned_specialist_id": self.assigned_specialist_id,
            "worker_id": self.worker_id,
            "result": self.result,
            "error": self.error,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


class MissionCoordinationAgent:
    """
    Decomposes an approved high-level mission into a directed acyclic task graph (DAG)
    spanning the required departments.
    """

    def __init__(self) -> None:
        self.agent_id = "mission_coordination_agent"

    def decompose_mission(self, mission: Dict[str, Any]) -> List[TaskGraphNode]:
        """
        Decomposes mission into standard DAG task nodes.
        Specializes dynamically for Android Marketplace and general multi-department missions.
        """
        mission_id = mission.get("mission_id", f"mission_{uuid.uuid4().hex[:8]}")
        domain = mission.get("domain", "software_engineering")
        title = mission.get("title", "Autonomous Mission")

        tasks: List[TaskGraphNode] = []

        if "android" in title.lower() and ("shopping" in title.lower() or "marketplace" in title.lower() or "commerce" in title.lower()):
            # Scenario: End-to-End Android Shopping Marketplace Build
            t1 = TaskGraphNode(
                task_id=f"{mission_id}_t1_architecture",
                title="System Architecture & Database Schema",
                department_id="software_engineering",
                preferred_template_id="specialist_backend_developer",
                description="Define data models for Products, Categories, Cart, and Orders with Room SQLite schema.",
                dependencies=[],
                token_budget=12000,
            )
            t2 = TaskGraphNode(
                task_id=f"{mission_id}_t2_uiux_specs",
                title="UI/UX Wireframes & Component Specs",
                department_id="design_ui_ux",
                preferred_template_id="specialist_ui_designer",
                description="Design mobile component hierarchy: CatalogGrid, ProductDetailCard, CartDrawer, and CheckoutFlow.",
                dependencies=[],  # Can run in parallel with Architecture!
                token_budget=10000,
            )
            t3 = TaskGraphNode(
                task_id=f"{mission_id}_t3_android_frontend",
                title="Android Jetpack Compose UI Implementation",
                department_id="software_engineering",
                preferred_template_id="specialist_android_developer",
                description="Implement Jetpack Compose views with Material 3 styling, navigation graph, and ViewModel state.",
                dependencies=[t1.task_id, t2.task_id],
                token_budget=16000,
            )
            t4 = TaskGraphNode(
                task_id=f"{mission_id}_t4_offline_room_repo",
                title="Room SQLite Persistence & Repository Layer",
                department_id="software_engineering",
                preferred_template_id="specialist_android_developer",
                description="Implement Room DAOs, offline cache sync, and Cart repository with Flow reactivity.",
                dependencies=[t1.task_id],
                token_budget=14000,
            )
            t5 = TaskGraphNode(
                task_id=f"{mission_id}_t5_security_audit",
                title="Cybersecurity & Guardian Policy Audit",
                department_id="cybersecurity",
                preferred_template_id="specialist_appsec_code_auditor",
                description="Verify encrypted local storage, network security config, and zero plaintext secret exposure.",
                dependencies=[t3.task_id, t4.task_id],
                token_budget=8000,
            )
            t6 = TaskGraphNode(
                task_id=f"{mission_id}_t6_qa_verification",
                title="Automated Test Suite & Acceptance Verification",
                department_id="quality_testing",
                preferred_template_id="specialist_qa_automation_engineer",
                description="Execute automated unit tests, cart state simulation, and final delivery report.",
                dependencies=[t5.task_id],
                token_budget=10000,
            )
            tasks = [t1, t2, t3, t4, t5, t6]
        else:
            # Generic multi-stage workflow
            t1 = TaskGraphNode(
                task_id=f"{mission_id}_t1_spec",
                title=f"Initial Planning & Analysis for {title}",
                department_id="research_intelligence",
                preferred_template_id="specialist_technical_researcher",
                description=f"Gather foundational technical requirements and constraints for {title}.",
                dependencies=[],
            )
            t2 = TaskGraphNode(
                task_id=f"{mission_id}_t2_build",
                title=f"Implementation Phase for {title}",
                department_id="software_engineering",
                preferred_template_id="specialist_fullstack_engineer",
                description=f"Core implementation and artifact generation for {title}.",
                dependencies=[t1.task_id],
            )
            t3 = TaskGraphNode(
                task_id=f"{mission_id}_t3_verify",
                title=f"Verification & Quality Audit for {title}",
                department_id="quality_testing",
                preferred_template_id="specialist_qa_automation_engineer",
                description=f"Automated verification and validation of deliverables for {title}.",
                dependencies=[t2.task_id],
            )
            tasks = [t1, t2, t3]

        return tasks


class TaskAllocationAgent:
    """
    Evaluates pending tasks against candidate specialists, matching capability,
    workload balance, and availability.
    """

    def __init__(self) -> None:
        self.agent_id = "task_allocation_agent"

    def allocate_task(self, task: TaskGraphNode, mission_id: str) -> Dict[str, Any]:
        """
        Dynamically instantiates or assigns the target specialist agent.
        """
        template_id = task.preferred_template_id
        # Verify template existence
        template = kingdom_registry.get_template(template_id)
        if not template:
            # Fallback to software engineering generalist
            template_id = "specialist_frontend_developer"
            template = kingdom_registry.get_template(template_id)

        # Dynamically instantiate runtime agent instance
        instance = kingdom_registry.instantiate_specialist(
            template_id=template_id,
            department_id=task.department_id,
            mission_id=mission_id,
            task_id=task.task_id,
            overrides={
                "risk_ceiling": task.risk_ceiling,
                "context_budget": task.token_budget,
            },
        )

        task.assigned_specialist_id = instance["instance_id"]
        logger.info("Allocated task %s to specialist instance %s", task.task_id, instance["instance_id"])
        return instance


class ParallelExecutionCoordinator:
    """
    Coordinates concurrent execution of tasks whose dependencies have been satisfied.
    Prevents deadlocks, tracks worker states, and integrates deliverables.
    """

    def __init__(self, max_concurrency: int = 5) -> None:
        self.agent_id = "parallel_execution_coordinator"
        self.max_concurrency = max_concurrency

    def get_ready_tasks(self, tasks: List[TaskGraphNode]) -> List[TaskGraphNode]:
        """
        Identifies tasks whose dependencies have all completed successfully.
        """
        completed_ids: Set[str] = {t.task_id for t in tasks if t.status == "COMPLETED"}
        ready: List[TaskGraphNode] = []

        for task in tasks:
            if task.status == "PENDING":
                if all(dep in completed_ids for dep in task.dependencies):
                    ready.append(task)

        return ready

    def check_deadlock(self, tasks: List[TaskGraphNode]) -> bool:
        """
        Checks if there are incomplete tasks but no tasks are ready or running.
        """
        incomplete = [t for t in tasks if t.status not in ("COMPLETED", "FAILED")]
        running = [t for t in tasks if t.status == "RUNNING"]
        ready = self.get_ready_tasks(tasks)

        if incomplete and not running and not ready:
            return True
        return False


class ChiefCoordinatorAgent:
    """
    Root kingdom coordinator.
    Owns cross-department communication, resolves inter-agent resource contention,
    and reports to ULTRON Core.
    """

    def __init__(self) -> None:
        self.agent_id = "chief_coordinator_agent"
        self.mission_coordinator = MissionCoordinationAgent()
        self.task_allocator = TaskAllocationAgent()
        self.parallel_coordinator = ParallelExecutionCoordinator()

    def plan_and_decompose(self, mission: Dict[str, Any]) -> List[TaskGraphNode]:
        return self.mission_coordinator.decompose_mission(mission)

    def allocate(self, task: TaskGraphNode, mission_id: str) -> Dict[str, Any]:
        return self.task_allocator.allocate_task(task, mission_id)

    def get_runnable_slice(self, tasks: List[TaskGraphNode]) -> List[TaskGraphNode]:
        return self.parallel_coordinator.get_ready_tasks(tasks)


# Global singleton instance
chief_coordinator = ChiefCoordinatorAgent()
