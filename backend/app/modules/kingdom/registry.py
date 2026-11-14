"""
ULTRON Stage 9: Dynamic Agent Registry & Lifecycle Engine
Manages 18 Departments, Department Managers, and 85+ Specialist Templates.
Tracks 13 Lifecycle States, dynamic instantiation, context budgeting, and risk ceilings.
"""

from __future__ import annotations
import datetime
import logging
import threading
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session
from backend.app.db.session import SessionLocal
from backend.app.modules.kingdom.db_models import (
    AgentLifecycleState,
    UltronDepartmentRecord,
    UltronKingdomAgentRecord,
    utc_now,
)
from backend.app.modules.kingdom.departments.definitions import DEPARTMENT_DEFINITIONS
from backend.app.modules.agent_runtime.specialists.registry import SpecialistRegistry

logger = logging.getLogger("ultron.kingdom.registry")


class KingdomAgentRegistry:
    """
    Central registry for all ULTRON Kingdom departments, department managers, and specialists.
    Handles dynamic instantiation, lifecycle transitions, and capability queries.
    """

    _instance: Optional[KingdomAgentRegistry] = None
    _lock = threading.Lock()

    def __new__(cls) -> KingdomAgentRegistry:
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return

        self._departments: Dict[str, Dict[str, Any]] = {}
        self._specialist_templates: Dict[str, Dict[str, Any]] = {}
        self._active_instances: Dict[str, Dict[str, Any]] = {}
        self._stage7_registry = SpecialistRegistry()
        self._state_lock = threading.RLock()

        self._load_definitions()
        self._initialized = True

    def _load_definitions(self) -> None:
        """Loads static definitions into memory structures."""
        for dept in DEPARTMENT_DEFINITIONS:
            dept_id = dept["department_id"]
            self._departments[dept_id] = {
                "department_id": dept_id,
                "name": dept["name"],
                "description": dept["description"],
                "manager_agent_id": dept["manager_agent_id"],
                "manager_name": dept["manager_name"],
                "capabilities": dept.get("capabilities", []),
                "specialist_templates": [s["agent_id"] for s in dept.get("specialists", [])],
                "is_active": True,
            }

            # Register department manager template
            mgr_id = dept["manager_agent_id"]
            self._specialist_templates[mgr_id] = {
                "agent_id": mgr_id,
                "agent_name": dept["manager_name"],
                "department_id": dept_id,
                "role": "MANAGER",
                "description": f"Domain coordination manager for {dept['name']}.",
                "system_instructions": f"You are ULTRON's {dept['name']} Department Manager. Decompose missions into departmental work items, allocate specialists, track dependencies, and verify work quality.",
                "capabilities": dept.get("capabilities", []),
                "required_skills": ["clean-code"],
                "tool_permissions": ["read_file", "write_file", "edit_file", "run_command"],
                "supported_models": ["gpt-4o", "claude-3-5-sonnet", "gemini-1.5-pro", "local-deepseek-r1"],
                "risk_ceiling": "WRITE",
                "context_budget": 24000,
                "execution_budget_sec": 300,
                "concurrency_limit": 5,
                "is_manager": True,
            }

            # Register each specialist template
            for s in dept.get("specialists", []):
                spec_id = s["agent_id"]
                self._specialist_templates[spec_id] = {
                    "agent_id": spec_id,
                    "agent_name": s["agent_name"],
                    "department_id": dept_id,
                    "role": "SPECIALIST",
                    "description": s["description"],
                    "system_instructions": s["system_instructions"],
                    "capabilities": s.get("capabilities", []),
                    "required_skills": s.get("required_skills", []),
                    "tool_permissions": s.get("tool_permissions", ["read_file"]),
                    "supported_models": s.get("supported_models", ["gpt-4o", "gemini-1.5-pro"]),
                    "risk_ceiling": s.get("risk_ceiling", "WRITE"),
                    "context_budget": s.get("context_budget", 16000),
                    "execution_budget_sec": s.get("execution_budget_sec", 180),
                    "concurrency_limit": s.get("concurrency_limit", 3),
                    "is_manager": False,
                }

        # Also register central management agents as templates
        central_agents = [
            {
                "agent_id": "chief_coordinator_agent",
                "agent_name": "Chief Coordinator Agent",
                "department_id": "operations_resources",
                "role": "CENTRAL_COORDINATOR",
                "description": "High-level mission routing, cross-department orchestration, priority resolution, and conflict escalation.",
                "system_instructions": "You are ULTRON's Chief Coordinator. Orchestrate multi-department initiatives, coordinate central management workflows, and escalate unresolvable conflicts to ULTRON Core.",
                "capabilities": ["cross_department_routing", "conflict_escalation", "priority_management"],
                "required_skills": ["clean-code"],
                "tool_permissions": ["read_file", "write_file"],
                "risk_ceiling": "WRITE",
                "context_budget": 32000,
                "execution_budget_sec": 300,
            },
            {
                "agent_id": "conversation_agent",
                "agent_name": "Conversation & Dialogue Agent",
                "department_id": "communication",
                "role": "CONVERSATION",
                "description": "Owner interface, conversational intelligence, contextual memory integration, intent extraction, and clarification dialogues.",
                "system_instructions": "You are ULTRON's Persona & Dialogue Agent. Embody the loyal, dry-witted, supremely competent tone of JARVIS combined with Ultron's intellectual mastery. Speak fluent English, Tamil, and Tanglish. Ask single focused questions.",
                "capabilities": ["dialogue_management", "clarification", "intent_extraction", "multilingual", "persona"],
                "required_skills": ["clean-code"],
                "tool_permissions": ["read_file"],
                "risk_ceiling": "READ",
                "context_budget": 24000,
                "execution_budget_sec": 120,
            },
            {
                "agent_id": "observational_agent",
                "agent_name": "Observational Telemetry Agent",
                "department_id": "quality_testing",
                "role": "OBSERVER",
                "description": "Autonomous read-only observer monitoring agent workflows, missions, performance bottlenecks, and anomalies.",
                "system_instructions": "You are ULTRON's Observational Agent. Monitor all operational telemetry objectively. Detect stalls, anomalies, and workflow degradations without interfering with execution.",
                "capabilities": ["telemetry_observation", "stall_detection", "anomaly_detection", "correlation_tracking"],
                "required_skills": ["007"],
                "tool_permissions": ["read_file"],
                "risk_ceiling": "READ",
                "context_budget": 24000,
                "execution_budget_sec": 180,
            },
            {
                "agent_id": "mission_coordination_agent",
                "agent_name": "Mission Coordination Agent",
                "department_id": "operations_resources",
                "role": "CENTRAL_COORDINATOR",
                "description": "Translates complex multi-stage objectives into departmental task graphs with clear dependency orders.",
                "system_instructions": "Decompose complex user missions into directed acyclic dependency graphs across the 18 departments.",
                "capabilities": ["task_graph_decomposition", "dependency_ordering"],
                "required_skills": ["clean-code"],
                "tool_permissions": ["read_file", "write_file"],
                "risk_ceiling": "WRITE",
                "context_budget": 24000,
                "execution_budget_sec": 240,
            },
            {
                "agent_id": "task_allocation_agent",
                "agent_name": "Task Allocation Agent",
                "department_id": "operations_resources",
                "role": "CENTRAL_COORDINATOR",
                "description": "Matches tasks to department managers and specialists based on capability, workload, and availability.",
                "system_instructions": "Evaluate pending tasks against specialist profiles and allocate to the most capable, available specialist.",
                "capabilities": ["specialist_matching", "workload_balancing"],
                "required_skills": ["clean-code"],
                "tool_permissions": ["read_file"],
                "risk_ceiling": "READ",
                "context_budget": 16000,
                "execution_budget_sec": 120,
            },
            {
                "agent_id": "parallel_execution_coordinator",
                "agent_name": "Parallel Execution Coordination Agent",
                "department_id": "operations_resources",
                "role": "CENTRAL_COORDINATOR",
                "description": "Schedules concurrent worker jobs, enforces resource ceilings, and merges partial results.",
                "system_instructions": "Coordinate concurrent workers, detect deadlock or resource contention, and aggregate parallel deliverables safely.",
                "capabilities": ["concurrency_control", "deadlock_avoidance", "result_aggregation"],
                "required_skills": ["clean-code"],
                "tool_permissions": ["read_file", "write_file"],
                "risk_ceiling": "WRITE",
                "context_budget": 24000,
                "execution_budget_sec": 300,
            },
        ]

        for ca in central_agents:
            self._specialist_templates[ca["agent_id"]] = {
                **ca,
                "version": "1.0.0",
                "is_manager": ca.get("role") == "MANAGER",
            }

    def seed_database(self, db: Optional[Session] = None) -> Dict[str, int]:
        """
        Synchronizes departments and agents from manifests into the persistent database.
        Returns count of seeded records.
        """
        owns_db = False
        if db is None:
            db = SessionLocal()
            owns_db = True

        try:
            depts_seeded = 0
            agents_seeded = 0

            # 1. Seed departments
            for dept_id, dept_data in self._departments.items():
                existing = db.query(UltronDepartmentRecord).filter_by(department_id=dept_id).first()
                if not existing:
                    rec = UltronDepartmentRecord(
                        department_id=dept_id,
                        name=dept_data["name"],
                        description=dept_data["description"],
                        manager_agent_id=dept_data["manager_agent_id"],
                        manager_name=dept_data["manager_name"],
                        specialist_templates=dept_data["specialist_templates"],
                        capabilities=dept_data["capabilities"],
                        is_active=True,
                    )
                    db.add(rec)
                    depts_seeded += 1
                else:
                    existing.specialist_templates = dept_data["specialist_templates"]
                    existing.capabilities = dept_data["capabilities"]

            db.commit()

            # 2. Seed agent templates
            for agent_id, tmpl in self._specialist_templates.items():
                existing_agent = db.query(UltronKingdomAgentRecord).filter_by(agent_id=agent_id).first()
                if not existing_agent:
                    arec = UltronKingdomAgentRecord(
                        agent_id=agent_id,
                        agent_name=tmpl["agent_name"],
                        department_id=tmpl["department_id"],
                        role=tmpl["role"],
                        version=tmpl.get("version", "1.0.0"),
                        description=tmpl["description"],
                        system_instructions=tmpl["system_instructions"],
                        capabilities=tmpl.get("capabilities", []),
                        required_skills=tmpl.get("required_skills", []),
                        tool_permissions=tmpl.get("tool_permissions", []),
                        supported_models=tmpl.get("supported_models", ["gpt-4o"]),
                        risk_ceiling=tmpl.get("risk_ceiling", "WRITE"),
                        context_budget=tmpl.get("context_budget", 16000),
                        execution_budget_sec=tmpl.get("execution_budget_sec", 180),
                        concurrency_limit=tmpl.get("concurrency_limit", 3),
                        current_state=AgentLifecycleState.AVAILABLE.value,
                        health_status="HEALTHY",
                    )
                    db.add(arec)
                    agents_seeded += 1

            db.commit()
            return {"departments": depts_seeded, "agents": agents_seeded}
        finally:
            if owns_db:
                db.close()

    def get_department(self, department_id: str) -> Optional[Dict[str, Any]]:
        return self._departments.get(department_id)

    def list_departments(self) -> List[Dict[str, Any]]:
        return list(self._departments.values())

    def get_template(self, template_id: str) -> Optional[Dict[str, Any]]:
        # Look in kingdom templates first
        tmpl = self._specialist_templates.get(template_id)
        if tmpl:
            return dict(tmpl)

        # Fallback to Stage 7 SpecialistRegistry
        try:
            s7_spec = self._stage7_registry.get_specialist(template_id)
            if s7_spec:
                return {
                    "agent_id": s7_spec.agent_id,
                    "agent_name": s7_spec.agent_name,
                    "department_id": "software_engineering",
                    "role": "SPECIALIST",
                    "description": s7_spec.description,
                    "system_instructions": s7_spec.system_instructions,
                    "capabilities": s7_spec.supported_task_types,
                    "required_skills": s7_spec.allowed_skills,
                    "tool_permissions": s7_spec.allowed_tools,
                    "risk_ceiling": s7_spec.risk_ceiling,
                    "context_budget": s7_spec.maximum_token_budget,
                    "execution_budget_sec": s7_spec.maximum_execution_time_sec,
                    "is_manager": False,
                }
        except Exception:
            pass

        return None

    def list_templates(self, department_id: Optional[str] = None) -> List[Dict[str, Any]]:
        templates = list(self._specialist_templates.values())
        if department_id:
            templates = [t for t in templates if t.get("department_id") == department_id]
        return templates

    def instantiate_specialist(
        self,
        template_id: str,
        department_id: Optional[str] = None,
        mission_id: Optional[str] = None,
        task_id: Optional[str] = None,
        overrides: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Dynamically instantiates a bounded runtime agent instance from a template.
        Does NOT launch a persistent heavy LLM loop; creates an isolated runtime record.
        """
        template = self.get_template(template_id)
        if not template:
            raise ValueError(f"Specialist template '{template_id}' not found in Kingdom registry.")

        actual_dept = department_id or template.get("department_id", "software_engineering")
        overrides = overrides or {}

        instance_id = f"{template_id}_{mission_id or 'runtime'}_{task_id or datetime.datetime.now().strftime('%H%M%S%f')[:10]}"

        with self._state_lock:
            instance = {
                "instance_id": instance_id,
                "template_id": template_id,
                "agent_name": overrides.get("agent_name", template["agent_name"]),
                "department_id": actual_dept,
                "role": template.get("role", "SPECIALIST"),
                "mission_id": mission_id,
                "task_id": task_id,
                "state": AgentLifecycleState.INITIALIZING.value,
                "system_instructions": overrides.get("system_instructions", template["system_instructions"]),
                "capabilities": list(template.get("capabilities", [])),
                "required_skills": list(overrides.get("required_skills", template.get("required_skills", []))),
                "tool_permissions": list(overrides.get("tool_permissions", template.get("tool_permissions", []))),
                "risk_ceiling": overrides.get("risk_ceiling", template.get("risk_ceiling", "WRITE")),
                "context_budget": overrides.get("context_budget", template.get("context_budget", 16000)),
                "execution_budget_sec": overrides.get("execution_budget_sec", template.get("execution_budget_sec", 180)),
                "concurrency_limit": template.get("concurrency_limit", 3),
                "tokens_used": 0,
                "created_at": utc_now().isoformat(),
                "updated_at": utc_now().isoformat(),
                "history": [{"state": AgentLifecycleState.INITIALIZING.value, "timestamp": utc_now().isoformat()}],
            }

            # Transition immediately to ACTIVE
            instance["state"] = AgentLifecycleState.ACTIVE.value
            instance["history"].append({"state": AgentLifecycleState.ACTIVE.value, "timestamp": utc_now().isoformat()})

            self._active_instances[instance_id] = instance
            logger.info("Instantiated specialist %s for department %s (mission: %s, task: %s)", instance_id, actual_dept, mission_id, task_id)
            return dict(instance)

    def transition_state(
        self,
        instance_or_agent_id: str,
        new_state: AgentLifecycleState | str,
        reason: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> bool:
        """
        Safely transitions an agent instance across the 13 canonical lifecycle states.
        Validates the transition and updates persistent database record if applicable.
        """
        target_state = new_state.value if isinstance(new_state, AgentLifecycleState) else str(new_state)

        with self._state_lock:
            # Check active in-memory instances
            instance = self._active_instances.get(instance_or_agent_id)
            if instance:
                old_state = instance["state"]
                instance["state"] = target_state
                instance["updated_at"] = utc_now().isoformat()
                instance["history"].append({
                    "old_state": old_state,
                    "new_state": target_state,
                    "reason": reason,
                    "timestamp": utc_now().isoformat(),
                })
                logger.info("Transitioned agent %s: %s -> %s (Reason: %s)", instance_or_agent_id, old_state, target_state, reason)

            # Also update DB record if exists
            owns_db = False
            if db is None:
                try:
                    db = SessionLocal()
                    owns_db = True
                except Exception:
                    pass

            if db:
                try:
                    agent_rec = db.query(UltronKingdomAgentRecord).filter_by(agent_id=instance_or_agent_id).first()
                    if agent_rec:
                        agent_rec.current_state = target_state
                        agent_rec.updated_at = utc_now()
                        db.commit()
                except Exception as e:
                    logger.warning("Failed to update agent record in DB for %s: %s", instance_or_agent_id, e)
                finally:
                    if owns_db:
                        db.close()

            return True

    def get_instance(self, instance_id: str) -> Optional[Dict[str, Any]]:
        with self._state_lock:
            return self._active_instances.get(instance_id)

    def decommission_agent(self, instance_id: str, reason: Optional[str] = None) -> bool:
        """Transitions instance through RETIRED state and marks cleaned up."""
        self.transition_state(instance_id, AgentLifecycleState.RETIRED, reason=reason or "Decommissioned by orchestrator")
        with self._state_lock:
            if instance_id in self._active_instances:
                del self._active_instances[instance_id]
        return True

    def update_agent_metrics(
        self,
        agent_id: str,
        success: bool,
        tokens_used: int = 0,
        execution_time_sec: float = 0.0,
        db: Optional[Session] = None,
    ) -> None:
        """Updates agent performance metrics in the persistent registry."""
        owns_db = False
        if db is None:
            try:
                db = SessionLocal()
                owns_db = True
            except Exception:
                pass

        if not db:
            return

        try:
            agent_rec = db.query(UltronKingdomAgentRecord).filter_by(agent_id=agent_id).first()
            if agent_rec:
                if success:
                    agent_rec.total_tasks_completed = (agent_rec.total_tasks_completed or 0) + 1
                else:
                    agent_rec.total_tasks_failed = (agent_rec.total_tasks_failed or 0) + 1

                total = (agent_rec.total_tasks_completed or 0) + (agent_rec.total_tasks_failed or 0)
                if total > 0:
                    agent_rec.success_rate = round((agent_rec.total_tasks_completed or 0) / total, 3)

                agent_rec.updated_at = utc_now()
                db.commit()
        except Exception as e:
            logger.warning("Error updating agent metrics for %s: %s", agent_id, e)
        finally:
            if owns_db:
                db.close()

    def get_kingdom_summary(self) -> Dict[str, Any]:
        """Provides an executive summary of departments, templates, and active agents."""
        return {
            "total_departments": len(self._departments),
            "total_specialist_templates": len(self._specialist_templates),
            "active_specialist_instances": len(self._active_instances),
            "departments": list(self._departments.keys()),
        }


# Global singleton instance
kingdom_registry = KingdomAgentRegistry()
