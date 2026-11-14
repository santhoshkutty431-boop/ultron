"""
ULTRON Stage 7: Super Agent Runtime Service
Central service facade managing LangGraph stateful execution, mission and progress ledgers,
specialist delegation, and emergency control.
"""

import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.modules.agent_runtime.graph.state import UltronMissionState
from backend.app.modules.agent_runtime.graph.builder import build_ultron_super_agent_graph
from backend.app.modules.agent_runtime.ledger import global_mission_ledger, global_progress_ledger
from backend.app.modules.agent_runtime.control.guardian import global_guardian_service
from backend.app.modules.agent_runtime.control.watchdog import global_watchdog_service
from backend.app.modules.agent_runtime.specialists.registry import global_specialist_registry
from backend.app.modules.agent_runtime.schemas import MissionStatusEnum
from backend.app.modules.agent_runtime.db_models import UltronMissionRecord, UltronProgressRecord


class SuperAgentRuntimeService:
    """Super Agent Runtime coordinator driving LangGraph execution."""

    def __init__(self):
        self.graph = build_ultron_super_agent_graph()
        self.mission_ledger = global_mission_ledger
        self.progress_ledger = global_progress_ledger
        self.guardian = global_guardian_service
        self.watchdog = global_watchdog_service
        self.specialists = global_specialist_registry
        self.registry = self.specialists
        from backend.app.modules.agent_runtime.control.quality_controller import global_quality_controller
        self.quality_controller = global_quality_controller

    def execute_mission(
        self,
        objective: str,
        metadata: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Synchronously executes a mission."""
        import asyncio
        from backend.app.db.session import SessionLocal

        def _run_in_new_loop(session: Session) -> Dict[str, Any]:
            return asyncio.run(self.start_mission(user_objective=objective, db=session))

        def _run(session: Session) -> Dict[str, Any]:
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                # No active event loop in this thread: safe to run directly.
                return _run_in_new_loop(session)

            # Active event loop (e.g. FastAPI request thread): run mission in a
            # worker thread with its own loop. Avoid creating an un-awaited coroutine
            # in this branch.
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(_run_in_new_loop, session).result()

        if db is not None:
            return _run(db)
        else:
            with SessionLocal() as s:
                return _run(s)

    def get_mission_status(self, mission_id: str, db: Optional[Session] = None) -> Optional[Dict[str, Any]]:
        from backend.app.db.session import SessionLocal
        if db is not None:
            res = self.get_mission(mission_id=mission_id, db=db)
        else:
            with SessionLocal() as s:
                res = self.get_mission(mission_id=mission_id, db=s)
        if res:
            res["mission_id"] = res.get("id")
            res["status"] = (res.get("status") or "").lower()
        return res

    async def start_mission(
        self,
        user_objective: str,
        db: Session,
        task_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Initializes and runs a mission through the LangGraph StateGraph.
        """
        mission_id = f"mission_{uuid.uuid4().hex[:8]}"
        task_ref = task_id or f"task_{uuid.uuid4().hex[:8]}"

        # Check Global Emergency Stop Invariant
        if self.guardian.is_emergency_stopped():
            mission_rec = self.mission_ledger.create_mission(
                user_objective=user_objective,
                task_id=task_ref,
                mission_id=mission_id,
                initial_status=MissionStatusEnum.BLOCKED,
                db=db,
            )
            mission_rec.current_phase = "BLOCKED: GLOBAL_EMERGENCY_STOP_ACTIVE"
            db.commit()
            return {
                "mission_id": mission_id,
                "task_id": task_ref,
                "status": "blocked",
                "mission_status": "blocked",
                "guardian_verdict": "DENY",
                "quality_verdict": "failed",
                "final_report": "Mission blocked immediately: System-wide emergency stop is currently engaged.",
                "error": "GLOBAL_EMERGENCY_STOP_ACTIVE",
            }

        # 1. Record Mission in Ledger
        mission_rec = self.mission_ledger.create_mission(
            user_objective=user_objective,
            task_id=task_ref,
            mission_id=mission_id,
            db=db,
        )

        # 2. Initialize Graph State
        initial_state: UltronMissionState = {
            "mission_id": mission_id,
            "task_id": task_ref,
            "user_objective": user_objective,
            "interpreted_objective": "",
            "mission_status": MissionStatusEnum.INITIATED.value,
            "is_simple_query": False,
            "fast_response": None,
            "complexity": 1,
            "constraints": [],
            "selected_skills": [],
            "authorized_tools": [],
            "mission_plan": [],
            "assigned_specialists": [],
            "delegated_tasks": [],
            "execution_results": [],
            "guardian_verdict": "ALLOW",
            "guardian_reasons": [],
            "watchdog_status": "HEALTHY",
            "quality_verdict": "PENDING",
            "quality_evidence": [],
            "final_report": None,
            "errors": [],
            "retry_count": 0,
            "max_retries": 3,
            "mission_checkpoint_id": None,
            "correlation_id": f"corr_{uuid.uuid4().hex[:12]}",
            "graph_step_count": 0,
        }

        # 3. Execute Graph with Thread Isolation
        config = {"configurable": {"thread_id": mission_id}}
        # Keep the SQLAlchemy session in task-local runtime context. Putting it in
        # graph state/config would expose a non-serializable live resource to the
        # checkpointer and could leak it between concurrent missions.
        from backend.app.modules.agent_runtime.runtime_context import current_mission_db
        db_context_token = current_mission_db.set(db)
        try:
            final_state = await self.graph.ainvoke(initial_state, config=config)
        finally:
            current_mission_db.reset(db_context_token)

        # 4. Synchronize Final State with Ledger
        final_status_str = final_state.get("mission_status", MissionStatusEnum.COMPLETED.value)
        try:
            status_enum = MissionStatusEnum(final_status_str)
        except ValueError:
            status_enum = MissionStatusEnum.COMPLETED

        mission_rec.status = status_enum.value
        mission_rec.interpreted_objective = final_state.get("interpreted_objective")
        mission_rec.mission_plan = final_state.get("mission_plan", [])
        mission_rec.assigned_specialists = final_state.get("assigned_specialists", [])
        mission_rec.final_report = final_state.get("final_report")
        db.commit()

        # 5. Log Progress Entries
        for res in final_state.get("execution_results", []):
            result_status = str(res.get("status", "UNKNOWN")).upper()
            if result_status in {"BLOCKED", "FAILED"}:
                progress_status = result_status
            elif final_state.get("quality_verdict") == "VERIFIED":
                progress_status = "VERIFIED"
            else:
                progress_status = "EXECUTED"
            self.progress_ledger.log_progress(
                mission_id=mission_id,
                task_id=res.get("task_id", task_ref),
                assigned_agent=res.get("assigned_agent_id", "supervisor"),
                status=progress_status,
                planned_action=user_objective,
                completed_action=res.get("findings"),
                verified_result=(
                    "Artifacts verified by Quality Controller"
                    if progress_status == "VERIFIED"
                    else ""
                ),
                evidence_reference=", ".join(res.get("evidence_references", [])),
                db=db,
            )

        return {
            "mission_id": mission_id,
            "task_id": task_ref,
            "status": (final_state.get("mission_status") or "completed").lower(),
            "mission_status": (final_state.get("mission_status") or "completed").lower(),
            "is_simple_query": final_state.get("is_simple_query", False),
            "guardian_verdict": final_state.get("guardian_verdict"),
            "quality_verdict": (final_state.get("quality_verdict") or "verified").lower(),
            "assigned_specialists": final_state.get("assigned_specialists", []),
            "final_report": final_state.get("final_report"),
            "step_count": final_state.get("graph_step_count", 0),
            "plan_steps": final_state.get("mission_plan", []),
            "specialist_contracts": final_state.get("delegated_tasks", []),
            "task_results": final_state.get("execution_results", []),
            "deliverables": [
                {
                    "id": f"deliv_{idx}",
                    "name": r.get("task_id", f"Task {idx}"),
                    "content": r.get("findings", ""),
                    "evidence": r.get("evidence_references", []),
                }
                for idx, r in enumerate(final_state.get("execution_results", []))
                if r.get("evidence_references")
            ],
        }

    def get_mission(self, mission_id: str, db: Session) -> Optional[Dict[str, Any]]:
        rec = self.mission_ledger.get_mission(mission_id=mission_id, db=db)
        if not rec:
            return None
        progress = self.progress_ledger.get_mission_progress(mission_id=mission_id, db=db)
        return {
            "id": rec.id,
            "task_id": rec.task_id,
            "user_objective": rec.user_objective,
            "interpreted_objective": rec.interpreted_objective,
            "status": rec.status,
            "current_phase": rec.current_phase,
            "mission_plan": rec.mission_plan,
            "assigned_specialists": rec.assigned_specialists,
            "approvals": rec.approvals,
            "blockers": rec.blockers,
            "final_report": rec.final_report,
            "created_at": rec.created_at.isoformat() if rec.created_at else None,
            "completed_at": rec.completed_at.isoformat() if rec.completed_at else None,
            "progress_entries": [
                {
                    "id": p.id,
                    "task_id": p.task_id,
                    "agent": p.assigned_agent,
                    "status": p.status,
                    "planned": p.planned_action,
                    "completed": p.completed_action,
                    "evidence": p.evidence_reference,
                    "timestamp": p.timestamp.isoformat() if p.timestamp else None,
                }
                for p in progress
            ],
        }

    def list_missions(self, limit: int = 50, db: Optional[Session] = None) -> List[Dict[str, Any]]:
        records = self.mission_ledger.list_missions(limit=limit, db=db)
        return [
            {
                "id": r.id,
                "task_id": r.task_id,
                "user_objective": r.user_objective,
                "status": r.status,
                "current_phase": r.current_phase,
                "assigned_specialists": r.assigned_specialists,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ]

    def pause_mission(self, mission_id: str, db: Session) -> bool:
        return self.mission_ledger.pause_mission(mission_id=mission_id, db=db)

    def resume_mission(self, mission_id: str, db: Session) -> bool:
        return self.mission_ledger.resume_mission(mission_id=mission_id, db=db)

    def cancel_mission(self, mission_id: str, db: Session) -> bool:
        return self.mission_ledger.cancel_mission(mission_id=mission_id, db=db)

    def trigger_global_emergency_stop(
        self,
        reason: str = "Operator requested emergency halt",
        actor: str = "operator",
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Engages system-wide emergency halt:
        - Prevents new missions and tasks from starting.
        - Transitions active missions to BLOCKED.
        - Records committed actions that cannot be reversed.
        """
        self.guardian.trigger_emergency_stop(reason=reason, triggered_by=actor)
        affected_missions: List[str] = []
        committed_actions: List[Dict[str, Any]] = []

        from backend.app.db.session import SessionLocal

        def _halt_active(s: Session):
            active_missions = s.query(UltronMissionRecord).filter(
                UltronMissionRecord.status.in_([
                    MissionStatusEnum.INITIATED.value,
                    MissionStatusEnum.PLANNING.value,
                    MissionStatusEnum.DELEGATING.value,
                    MissionStatusEnum.EXECUTING.value,
                    MissionStatusEnum.ACTIVE.value,
                    MissionStatusEnum.OBSERVING.value,
                    MissionStatusEnum.EVALUATING.value,
                    MissionStatusEnum.RETRYING.value,
                ])
            ).all()
            for m in active_missions:
                m.status = MissionStatusEnum.BLOCKED.value
                m.current_phase = f"BLOCKED: GLOBAL_EMERGENCY_STOP ({reason})"
                affected_missions.append(m.id)
                # Find already executed actions that cannot be reversed
                progs = s.query(UltronProgressRecord).filter(
                    UltronProgressRecord.mission_id == m.id,
                    UltronProgressRecord.status.in_(["EXECUTED", "VERIFIED"])
                ).all()
                for p in progs:
                    committed_actions.append({
                        "mission_id": m.id,
                        "task_id": p.task_id,
                        "action": p.planned_action,
                        "status": "ALREADY_COMMITTED_IRREVERSIBLE",
                    })
            s.commit()

        if db is not None:
            _halt_active(db)
        else:
            with SessionLocal() as s:
                _halt_active(s)

        return {
            "emergency_stopped": True,
            "status": "SUCCESS",
            "alert": "GLOBAL_EMERGENCY_STOP_ENGAGED",
            "reason": reason,
            "triggered_by": actor,
            "affected_missions": affected_missions,
            "committed_unreversible_actions": committed_actions,
            "all_execution_halted": True,
        }

    def reset_global_emergency_stop(self, reset_by: str = "owner", role: str = "OWNER") -> bool:
        """
        Resets the global emergency stop after verifying owner authorization.
        Does NOT automatically resume previously stopped missions.
        """
        return self.guardian.reset_emergency_stop(reset_by=reset_by, role=role)

    async def recover_mission_from_checkpoint(
        self,
        mission_id: str,
        db: Session,
        recovered_by: str = "operator",
    ) -> Dict[str, Any]:
        """
        Recovers a mission after an unexpected interruption / process restart.
        Restores completed results, resumes pending specialists, and verifies deliverables.
        """
        from backend.app.modules.agent_runtime.persistence import global_idempotency_manager

        mission_rec = self.mission_ledger.get_mission(mission_id, db=db)
        if not mission_rec:
            raise ValueError(f"Mission '{mission_id}' not found in ledger.")

        # Load persisted checkpoint from disk
        cp_data = global_idempotency_manager.load_mission_checkpoint(mission_id)
        existing_progress = self.progress_ledger.get_mission_progress(mission_id, db=db)

        # Identify already completed tasks to prevent duplication
        completed_task_ids = {
            p.task_id for p in existing_progress if p.status in ["EXECUTED", "VERIFIED"]
        }

        # Check graph state
        config = {"configurable": {"thread_id": mission_id}}
        try:
            graph_snapshot = self.graph.get_state(config)
            current_state = dict(graph_snapshot.values) if graph_snapshot and graph_snapshot.values else (cp_data["state"] if cp_data else {})
        except Exception:
            current_state = cp_data["state"] if cp_data else {}

        # Log recovery attempt in Progress Ledger
        self.progress_ledger.log_progress(
            mission_id=mission_id,
            task_id=f"recovery_{uuid.uuid4().hex[:6]}",
            assigned_agent="supervisor",
            status="EXECUTED",
            planned_action="Recover mission from disk checkpoint after process restart",
            completed_action=f"Preserved {len(completed_task_ids)} completed tasks. Resuming remaining workflow.",
            evidence_reference=f"checkpoint_{cp_data.get('checkpoint_id') if cp_data else 'restored'}",
            db=db,
        )

        # Execute remaining steps
        final_state = await self.graph.ainvoke(current_state, config=config)

        # Update ledger
        mission_rec.status = MissionStatusEnum.COMPLETED.value
        mission_rec.current_phase = "RECOVERED_AND_COMPLETED"
        mission_rec.final_report = final_state.get("final_report")
        db.commit()

        return {
            "mission_id": mission_id,
            "status": "completed",
            "recovered": True,
            "preserved_completed_tasks": list(completed_task_ids),
            "final_report": final_state.get("final_report"),
            "quality_verdict": final_state.get("quality_verdict", "VERIFIED"),
        }


global_super_agent_runtime = SuperAgentRuntimeService()
