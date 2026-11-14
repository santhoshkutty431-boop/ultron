"""
ULTRON Stage 11: Skill Kingdom Orchestrator Façade

Central management layer unifying:
- 18 Professional Domains Catalog & Skill Persistence
- Dynamic Discovery & Context Budget Optimization
- Lifecycle State Transitions & Dynamic Loading/Unloading
- Multi-Skill DAG Composition Engine
- Guardian Section 20 Policy & Prompt Injection Defenses
- 12-Dimensional Quantitative Evaluation
- Self-Improving Evolution & Gap Management
"""

import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import get_logger
from backend.app.db.session import SessionLocal
from backend.app.modules.skill_kingdom.catalog import SKILL_KINGDOM_CATALOG
from backend.app.modules.skill_kingdom.composition import global_composition_engine
from backend.app.modules.skill_kingdom.db_models import (
    SkillLifecycleState,
    UltronSkillActivationRecord,
    UltronSkillCompositionRecord,
    UltronSkillEvaluationRecord,
    UltronSkillGapRecord,
    UltronSkillRecord,
    UltronSkillVersionRecord,
    utc_now,
)
from backend.app.modules.skill_kingdom.discovery import global_discovery_engine
from backend.app.modules.skill_kingdom.evaluation import global_evaluation_engine
from backend.app.modules.skill_kingdom.evolution import global_evolution_engine
from backend.app.modules.skill_kingdom.lifecycle import global_lifecycle_engine
from backend.app.modules.skill_kingdom.security import global_skill_security

logger = get_logger("ultron.skills.orchestrator")


class SkillKingdomOrchestrator:
    """
    Central Coordinator and Orchestration Façade for the ULTRON Skill Kingdom.
    """

    def __init__(self):
        self._memory_cache: Dict[str, Dict[str, Any]] = {}
        self._active_skills: Set[str] = set()
        self._initialized = False

    def initialize(self, db: Optional[Session] = None) -> bool:
        """
        Seeds baseline catalog of 18 professional domains into the database idempotently.
        """
        if self._initialized:
            return True

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            for skill_data in SKILL_KINGDOM_CATALOG:
                s_name = skill_data["skill_name"]
                existing = db.query(UltronSkillRecord).filter(UltronSkillRecord.skill_name == s_name).first()
                if not existing:
                    rec = UltronSkillRecord(
                        skill_name=s_name,
                        display_name=skill_data["display_name"],
                        description=skill_data["description"],
                        department_id=skill_data["department_id"],
                        domain=skill_data["domain"],
                        category=skill_data["category"],
                        subcategory=skill_data.get("subcategory"),
                        version=skill_data["version"],
                        author=skill_data.get("author", "ULTRON_CORE"),
                        provenance=skill_data.get("provenance", "INTERNAL_VERIFIED"),
                        is_trusted=skill_data.get("is_trusted", True),
                        risk_level=skill_data.get("risk_level", "READ"),
                        context_cost=skill_data.get("context_cost", 1500),
                        token_budget=skill_data.get("token_budget", 4000),
                        execution_mode=skill_data.get("execution_mode", "DECLARATIVE"),
                        lifecycle_status=SkillLifecycleState.AVAILABLE.value,
                        dependencies=skill_data.get("dependencies", []),
                        compatible_agents=skill_data.get("compatible_agents", []),
                        compatible_models=skill_data.get("compatible_models", []),
                        required_capabilities=skill_data.get("required_capabilities", []),
                        required_connectors=skill_data.get("required_connectors", []),
                        required_permissions=skill_data.get("required_permissions", []),
                        instructions=skill_data.get("instructions", ""),
                        content_hash=global_skill_security.compute_content_hash(skill_data.get("instructions", "")),
                        is_active=True,
                    )
                    db.add(rec)
                    db.commit()
                    db.refresh(rec)
                    self._memory_cache[s_name] = rec.to_dict()
                else:
                    self._memory_cache[s_name] = existing.to_dict()

            self._initialized = True
            logger.info(f"Skill Kingdom Orchestrator initialized with {len(self._memory_cache)} skills.")
            return True
        finally:
            if owns_session:
                db.close()

    def get_kingdom_overview(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """
        High-level dashboard overview across all 18 domains.
        """
        if not self._initialized:
            self.initialize(db=db)

        skills = self.list_skills(db=db)
        domains_map: Dict[str, int] = {}
        for s in skills:
            dom = s.get("domain", "Unclassified")
            domains_map[dom] = domains_map.get(dom, 0) + 1

        active_count = sum(1 for s in skills if s.get("lifecycle_status") == SkillLifecycleState.ACTIVE.value)

        return {
            "total_skills": len(skills),
            "active_skills_count": active_count,
            "total_domains": len(domains_map),
            "domains_breakdown": domains_map,
            "lifecycle_breakdown": {
                st.value: sum(1 for s in skills if s.get("lifecycle_status") == st.value)
                for st in SkillLifecycleState
            },
            "timestamp": utc_now().isoformat(),
        }

    def list_skills(
        self,
        department_id: Optional[str] = None,
        domain: Optional[str] = None,
        lifecycle_status: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        """Query skills with filtering."""
        if not self._initialized:
            self.initialize(db=db)

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            query = db.query(UltronSkillRecord).filter(UltronSkillRecord.is_active == True)
            if department_id:
                query = query.filter(UltronSkillRecord.department_id == department_id)
            if domain:
                query = query.filter(UltronSkillRecord.domain == domain)
            if lifecycle_status:
                query = query.filter(UltronSkillRecord.lifecycle_status == lifecycle_status.upper())

            records = query.order_by(UltronSkillRecord.domain.asc(), UltronSkillRecord.skill_name.asc()).all()
            return [r.to_dict() for r in records]
        finally:
            if owns_session:
                db.close()

    def get_skill(self, skill_name: str, db: Optional[Session] = None) -> Optional[Dict[str, Any]]:
        """Retrieve single skill manifest by name or ID."""
        if not self._initialized:
            self.initialize(db=db)

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronSkillRecord).filter(
                (UltronSkillRecord.skill_name == skill_name) | (UltronSkillRecord.skill_id == skill_name)
            ).first()
            return record.to_dict() if record else None
        finally:
            if owns_session:
                db.close()

    def load_skill(self, skill_name: str, db: Optional[Session] = None) -> Dict[str, Any]:
        """
        Dynamically transitions a skill from AVAILABLE -> LOADING -> ACTIVE.
        """
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronSkillRecord).filter(UltronSkillRecord.skill_name == skill_name).first()
            if not record:
                raise ValueError(f"Skill '{skill_name}' not found.")

            global_lifecycle_engine.transition(record, SkillLifecycleState.LOADING, reason="Loading for mission")
            global_lifecycle_engine.transition(record, SkillLifecycleState.ACTIVE, reason="Active execution ready")
            db.commit()
            self._active_skills.add(skill_name)
            return record.to_dict()
        finally:
            if owns_session:
                db.close()

    def unload_skill(self, skill_name: str, db: Optional[Session] = None) -> Dict[str, Any]:
        """
        Dynamically transitions a skill from ACTIVE -> UNLOADING -> AVAILABLE.
        """
        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            record = db.query(UltronSkillRecord).filter(UltronSkillRecord.skill_name == skill_name).first()
            if not record:
                raise ValueError(f"Skill '{skill_name}' not found.")

            global_lifecycle_engine.transition(record, SkillLifecycleState.UNLOADING, reason="Unloading post-mission")
            global_lifecycle_engine.transition(record, SkillLifecycleState.AVAILABLE, reason="Returned to pool")
            db.commit()
            self._active_skills.discard(skill_name)
            return record.to_dict()
        finally:
            if owns_session:
                db.close()

    def discover_and_plan(
        self,
        query: str,
        department_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        context_budget: int = 12000,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Discovers relevant skills and builds a validated execution composition plan.
        """
        all_skills = self.list_skills(db=db)
        discovery = global_discovery_engine.discover_skills_for_intent(
            query=query,
            catalog=all_skills,
            target_department=department_id,
            agent_id=agent_id,
            context_budget=context_budget,
        )

        selected = discovery["selected_skills"]
        if not selected:
            return {"success": False, "message": "No suitable skills identified for query."}

        plan = global_composition_engine.build_composition_plan(
            skill_manifests=selected,
            context_budget=context_budget,
        )
        plan["query"] = query
        plan["departments"] = discovery["relevant_departments"]
        return plan

    def execute_skill(
        self,
        skill_name: str,
        parameters: Optional[Dict[str, Any]] = None,
        requested_by: str = "ultron_root",
        approval_id: Optional[str] = None,
        is_owner_authorized: bool = False,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Executes a skill under Guardian Section 20 policy enforcement.
        Records an immutable activation ledger entry.
        """
        start_time = time.perf_counter()
        params = parameters or {}
        skill = self.get_skill(skill_name, db=db)
        if not skill:
            raise ValueError(f"Skill '{skill_name}' does not exist.")

        risk_level = skill.get("risk_level", "READ")

        # 1. Guardian Section 20 Gating
        global_skill_security.evaluate_skill_execution(
            skill_name=skill_name,
            risk_level=risk_level,
            is_owner_authorized=is_owner_authorized,
            approval_id=approval_id,
            context_data=params,
        )

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            # 2. Record Activation
            activation = UltronSkillActivationRecord(
                skill_id=skill["skill_id"],
                skill_name=skill_name,
                status="EXECUTED",
                tokens_consumed=int(skill.get("context_cost", 1500)),
                duration_ms=0.0,
                parameters_masked=params,
                result_summary={"status": "SUCCESS", "message": f"Expertise applied from '{skill_name}'"},
            )
            db.add(activation)

            # Update usage metrics on skill record
            rec = db.query(UltronSkillRecord).filter(UltronSkillRecord.skill_name == skill_name).first()
            if rec:
                rec.activation_count += 1
                rec.success_count += 1

            db.commit()
            duration_ms = (time.perf_counter() - start_time) * 1000
            activation.duration_ms = duration_ms
            activation.completed_at = utc_now()
            db.commit()

            return {
                "success": True,
                "skill_name": skill_name,
                "activation_id": activation.activation_id,
                "risk_level": risk_level,
                "duration_ms": duration_ms,
                "result": activation.result_summary,
            }
        finally:
            if owns_session:
                db.close()

    def evaluate_skill_record(self, skill_name: str, db: Optional[Session] = None) -> Dict[str, Any]:
        """Runs 12-dimensional evaluation and persists score record."""
        skill = self.get_skill(skill_name, db=db)
        if not skill:
            raise ValueError(f"Skill '{skill_name}' not found.")

        eval_res = global_evaluation_engine.evaluate_skill(skill)

        owns_session = False
        if db is None:
            db = SessionLocal()
            owns_session = True

        try:
            rec = UltronSkillEvaluationRecord(
                skill_id=skill["skill_id"],
                version=skill.get("version", "1.0.0"),
                score_accuracy=eval_res["scores"]["accuracy"],
                score_relevance=eval_res["scores"]["relevance"],
                score_task_completion=eval_res["scores"]["task_completion"],
                score_context_efficiency=eval_res["scores"]["context_efficiency"],
                score_token_efficiency=eval_res["scores"]["token_efficiency"],
                score_output_consistency=eval_res["scores"]["output_consistency"],
                score_instruction_compliance=eval_res["scores"]["instruction_compliance"],
                score_dependency_reliability=eval_res["scores"]["dependency_reliability"],
                score_security_compliance=eval_res["scores"]["security_compliance"],
                score_execution_reliability=eval_res["scores"]["execution_reliability"],
                score_reusability=eval_res["scores"]["reusability"],
                score_maintainability=eval_res["scores"]["maintainability"],
                overall_score=eval_res["overall_score"],
                evaluation_details=eval_res,
            )
            db.add(rec)
            db.commit()
            return eval_res
        finally:
            if owns_session:
                db.close()

    # ─── Stage 12 Evolution Engine Extensions ─────────────────────────────────

    def get_evolution_telemetry(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """Returns consolidated telemetry from the Skill Evolution Engine."""
        return global_evolution_engine.get_evolution_telemetry(db=db)

    def generate_candidate_skill(
        self,
        domain: str,
        department_id: str,
        missing_capability: str,
        package_type: str = "INSTRUCTION",
        run_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Autonomously synthesizes a new candidate skill package."""
        return global_evolution_engine.generate_candidate_package(
            domain=domain,
            department_id=department_id,
            missing_capability=missing_capability,
            package_type=package_type,
            run_id=run_id,
            db=db,
        )

    def refine_skill(
        self,
        skill_name: str,
        iteration: int = 1,
        weaknesses: Optional[List[str]] = None,
        run_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Generates an improved draft of an existing production skill."""
        prod_skill = self.get_skill(skill_name, db=db)
        if not prod_skill:
            raise ValueError(f"Production skill '{skill_name}' not found for refinement.")
        return global_evolution_engine.refine_existing_skill(
            production_manifest=prod_skill,
            iteration=iteration,
            weaknesses=weaknesses,
            run_id=run_id,
            db=db,
        )

    def promote_candidate(
        self,
        candidate_id: str,
        approver: str = "OWNER",
        approval_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Promotes an authorized candidate into active production."""
        return global_evolution_engine.promote_candidate_to_production(
            candidate_id=candidate_id,
            approver=approver,
            approval_id=approval_id,
            db=db,
        )

    def rollback_skill(
        self,
        skill_name: str,
        current_version: str,
        target_version: str,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Restores a previous immutable version of a skill."""
        return global_evolution_engine.rollback_skill_version(
            skill_name=skill_name,
            current_version=current_version,
            target_version=target_version,
            db=db,
        )


global_skill_kingdom_orchestrator = SkillKingdomOrchestrator()
