"""
ULTRON Stage 11: Full Skill Kingdom REST API Endpoints

Provides HTTP interfaces for:
- Kingdom Overview & 18 Domains Taxonomy
- Skill Search, Query & Manifest Inspection
- Dynamic Loading & Unloading Lifecycle Controls
- Capability-Aware Multi-Skill DAG Composition & Plan Generation
- Guardian Section 20 Gated Skill Execution
- 12-Dimensional Quantitative Evaluation
- Self-Improving Ecosystem: Gap Detection, Sandbox Validation, Approval & Rollback
"""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import User
from backend.app.modules.skill_kingdom.composition import global_composition_engine
from backend.app.modules.skill_kingdom.db_models import (
    UltronSkillBenchmarkRecord,
    UltronSkillCandidateRecord,
    UltronSkillEvolutionRunRecord,
    UltronSkillRegressionRecord,
)
from backend.app.modules.skill_kingdom.evolution import global_evolution_engine
from backend.app.modules.skill_kingdom.orchestrator import (
    SkillKingdomOrchestrator,
    global_skill_kingdom_orchestrator,
)
from backend.app.modules.skill_kingdom.security import SkillSecurityViolation
from backend.app.modules.skill_kingdom.test_generation import global_test_generator

router = APIRouter(dependencies=[Depends(get_current_owner)])


# ─── Pydantic Request Models ───────────────────────────────────────────────────

class DiscoverAndPlanRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000, description="Task intent or mission prompt")
    department_id: Optional[str] = Field(None, description="Optional target department")
    agent_id: Optional[str] = Field(None, description="Optional requesting agent identifier")
    context_budget: int = Field(12000, ge=1000, le=64000, description="Maximum token budget for skill context")


class ExecuteSkillRequest(BaseModel):
    parameters: Optional[Dict[str, Any]] = Field(default_factory=dict)
    approval_id: Optional[str] = Field(None, description="Section 20 Human Approval ID for destructive skills")


class ValidateCompositionRequest(BaseModel):
    skill_manifests: List[Dict[str, Any]] = Field(..., min_items=1)
    context_budget: int = Field(16000, ge=1000, le=64000)


class DetectGapRequest(BaseModel):
    domain: str = Field(..., min_length=1)
    department_id: str = Field(..., min_length=1)
    missing_capability: str = Field(..., min_length=1)
    failure_pattern: Optional[str] = None
    mission_id: Optional[str] = None


class ApproveGapRequest(BaseModel):
    pass


# ─── Stage 12 Evolution Request Models ────────────────────────────────────────

class StartEvolutionRunRequest(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=100)
    target_domain: str = Field(..., min_length=1, max_length=100)
    department_id: str = Field(..., min_length=1, max_length=100)
    evolution_type: str = Field(default="NEW_GENERATION")  # NEW_GENERATION or REFINEMENT
    base_version: Optional[str] = None
    max_iterations: int = Field(5, ge=1, le=10)
    token_budget: int = Field(25000, ge=1000, le=100000)
    gap_id: Optional[str] = None


class CancelEvolutionRunRequest(BaseModel):
    reason: str = Field(default="User cancelled evolution run")


class GenerateCandidateRequest(BaseModel):
    domain: str = Field(..., min_length=1)
    department_id: str = Field(..., min_length=1)
    missing_capability: str = Field(..., min_length=1)
    package_type: str = Field(default="INSTRUCTION")
    base_instructions: Optional[str] = None
    run_id: Optional[str] = None


class RefineSkillRequest(BaseModel):
    skill_name: str = Field(..., min_length=1)
    iteration: int = Field(1, ge=1, le=10)
    weaknesses: Optional[List[str]] = None
    run_id: Optional[str] = None


class GenerateTestsRequest(BaseModel):
    skill_manifest: Dict[str, Any] = Field(...)
    custom_scenarios: Optional[List[Dict[str, Any]]] = None


class SandboxRunRequest(BaseModel):
    candidate_id: str = Field(..., min_length=1)


class BenchmarkComparisonRequest(BaseModel):
    candidate_id: str = Field(..., min_length=1)
    baseline_manifest: Optional[Dict[str, Any]] = None


class PromoteCandidateRequest(BaseModel):
    approver: str = Field(default="OWNER")
    approval_id: Optional[str] = None


class RollbackSkillRequest(BaseModel):
    skill_name: str = Field(..., min_length=1)
    current_version: str = Field(..., min_length=1)
    target_version: str = Field(..., min_length=1)


# ─── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/overview", summary="Skill Kingdom High-Level Overview")
async def get_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns total skill count, domain breakdowns, and lifecycle state metrics."""
    try:
        return global_skill_kingdom_orchestrator.get_kingdom_overview(db=db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/initialize", summary="Seed / Re-index Skill Kingdom Catalog")
async def initialize_catalog(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Idempotently seeds all 18 professional domains into the database."""
    try:
        ok = global_skill_kingdom_orchestrator.initialize(db=db)
        return {"status": "initialized", "success": ok}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/domains", summary="List All 18 Professional Domains & Stats")
async def list_domains(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns breakdown of all 18 domains aligned with Agent Kingdom departments."""
    try:
        overview = global_skill_kingdom_orchestrator.get_kingdom_overview(db=db)
        return {
            "total_domains": overview["total_domains"],
            "domains": overview["domains_breakdown"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/skills", summary="List Skills Across Professional Domains")
async def list_skills(
    department_id: Optional[str] = Query(None),
    domain: Optional[str] = Query(None),
    lifecycle_status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Lists skills with optional department, domain, or lifecycle filtering."""
    try:
        skills = global_skill_kingdom_orchestrator.list_skills(
            department_id=department_id,
            domain=domain,
            lifecycle_status=lifecycle_status,
            db=db,
        )
        return {"skills": skills, "total": len(skills)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/skills/{skill_name}", summary="Get Skill Manifest Details")
async def get_skill(skill_name: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Retrieves full manifest for a specific skill."""
    try:
        skill = global_skill_kingdom_orchestrator.get_skill(skill_name, db=db)
        if not skill:
            raise HTTPException(status_code=404, detail=f"Skill '{skill_name}' not found.")
        return skill
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/skills/{skill_name}/load", summary="Dynamically Load Skill into Active State")
async def load_skill(skill_name: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Transitions a skill to ACTIVE state for mission execution."""
    try:
        skill = global_skill_kingdom_orchestrator.load_skill(skill_name, db=db)
        return {"status": "loaded", "skill": skill}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/skills/{skill_name}/unload", summary="Dynamically Unload Skill to Available State")
async def unload_skill(skill_name: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Transitions a skill back to AVAILABLE state."""
    try:
        skill = global_skill_kingdom_orchestrator.unload_skill(skill_name, db=db)
        return {"status": "unloaded", "skill": skill}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/skills/{skill_name}/execute", summary="Execute Skill under Guardian Section 20")
async def execute_skill(
    skill_name: str,
    request: ExecuteSkillRequest,
    db: Session = Depends(get_db),
    owner: User = Depends(get_current_owner),
) -> Dict[str, Any]:
    """
    Executes a skill.
    Destructive skills require a server-validated approval_id.
    """
    try:
        result = global_skill_kingdom_orchestrator.execute_skill(
            skill_name=skill_name,
            parameters=request.parameters,
            requested_by=owner.id,
            approval_id=request.approval_id,
            # A client-provided flag must not bypass Guardian approval.
            is_owner_authorized=False,
            db=db,
        )
        return result
    except SkillSecurityViolation as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/skills/{skill_name}/evaluate", summary="Run 12-Dimensional Skill Evaluation")
async def evaluate_skill(skill_name: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Runs automated 12-dimensional evaluation and returns quality score card."""
    try:
        eval_result = global_skill_kingdom_orchestrator.evaluate_skill_record(skill_name, db=db)
        return eval_result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/discover-and-plan", summary="Discover Skills & Build Execution DAG")
async def discover_and_plan(
    request: DiscoverAndPlanRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Discovers skills matching intent and constructs an optimized, dependency-ordered composition plan.
    """
    try:
        plan = global_skill_kingdom_orchestrator.discover_and_plan(
            query=request.query,
            department_id=request.department_id,
            agent_id=request.agent_id,
            context_budget=request.context_budget,
            db=db,
        )
        return plan
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/compositions/validate", summary="Validate Multi-Skill DAG Composition")
async def validate_composition(request: ValidateCompositionRequest) -> Dict[str, Any]:
    """Validates multi-skill workflow for circular dependencies and context budget."""
    try:
        return global_composition_engine.build_composition_plan(
            skill_manifests=request.skill_manifests,
            context_budget=request.context_budget,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ─── Self-Improving Skill Ecosystem (Gap & Evolution) ─────────────────────────

@router.post("/gaps/detect", status_code=status.HTTP_201_CREATED, summary="Record Detected Expertise Gap")
async def detect_gap(request: DetectGapRequest) -> Dict[str, Any]:
    """Records an expertise deficit and creates a candidate skill proposal."""
    try:
        return global_evolution_engine.detect_gap(
            domain=request.domain,
            department_id=request.department_id,
            missing_capability=request.missing_capability,
            failure_pattern=request.failure_pattern,
            mission_id=request.mission_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/gaps/{gap_id}/validate", summary="Run Sandbox Validation on Proposed Skill")
async def validate_gap_proposal(gap_id: str) -> Dict[str, Any]:
    """Runs automated security, prompt-injection, and manifest tests on candidate skill."""
    try:
        return global_evolution_engine.validate_proposal_in_sandbox(gap_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/gaps/{gap_id}/approve", summary="Approve and Publish Proposed Skill")
async def approve_gap_proposal(gap_id: str, owner: User = Depends(get_current_owner)) -> Dict[str, Any]:
    """Authorizes and promotes a validated candidate skill into the active Skill Kingdom."""
    try:
        return global_evolution_engine.approve_and_publish_skill(gap_id, approver=owner.id)
    except (ValueError, PermissionError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Stage 12 Skill Evolution Engine REST Endpoints ───────────────────────────

@router.get("/evolution/overview", summary="Skill Evolution Engine Ecosystem Overview")
async def get_evolution_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns aggregated metrics on active runs, candidates, benchmarks, regressions, and lessons."""
    try:
        return global_evolution_engine.get_evolution_telemetry(db=db)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/runs", status_code=status.HTTP_201_CREATED, summary="Initiate Evolution Run")
async def start_evolution_run(request: StartEvolutionRunRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Starts an autonomous evolution run with strict iteration, token, and cost bounds."""
    try:
        return global_evolution_engine.start_evolution_run(
            skill_name=request.skill_name,
            target_domain=request.target_domain,
            department_id=request.department_id,
            evolution_type=request.evolution_type,
            base_version=request.base_version,
            max_iterations=request.max_iterations,
            token_budget=request.token_budget,
            gap_id=request.gap_id,
            db=db,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/evolution/runs", summary="List Evolution Runs")
async def list_evolution_runs(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns history of all evolution cycles."""
    try:
        records = db.query(UltronSkillEvolutionRunRecord).order_by(UltronSkillEvolutionRunRecord.created_at.desc()).all()
        return {"runs": [r.to_dict() for r in records], "total": len(records)}
    except Exception as e:
        # Fallback to in-memory active runs if DB error
        runs = list(global_evolution_engine._active_runs.values())
        return {"runs": runs, "total": len(runs)}


@router.get("/evolution/runs/{run_id}", summary="Get Evolution Run Details")
async def get_evolution_run(run_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns status, token consumption, and iterations for a specific evolution run."""
    try:
        rec = db.query(UltronSkillEvolutionRunRecord).filter(UltronSkillEvolutionRunRecord.run_id == run_id).first()
        if rec:
            return rec.to_dict()
        if run_id in global_evolution_engine._active_runs:
            return global_evolution_engine._active_runs[run_id]
        raise HTTPException(status_code=404, detail=f"Evolution run '{run_id}' not found.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/runs/{run_id}/cancel", summary="Cancel Active Evolution Run")
async def cancel_evolution_run(run_id: str, request: CancelEvolutionRunRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Safely aborts an active evolution run."""
    try:
        return global_evolution_engine.cancel_evolution_run(run_id, reason=request.reason, db=db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/generate-candidate", status_code=status.HTTP_201_CREATED, summary="Generate Candidate Skill")
async def generate_candidate_skill(request: GenerateCandidateRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Autonomously synthesizes a candidate skill package across 4 package types."""
    try:
        return global_evolution_engine.generate_candidate_package(
            domain=request.domain,
            department_id=request.department_id,
            missing_capability=request.missing_capability,
            package_type=request.package_type,
            base_instructions=request.base_instructions,
            run_id=request.run_id,
            db=db,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/refine-skill", status_code=status.HTTP_201_CREATED, summary="Refine Existing Production Skill")
async def refine_skill(request: RefineSkillRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Generates an improved draft candidate from an existing production skill."""
    try:
        prod_skill = global_skill_kingdom_orchestrator.get_skill(request.skill_name, db=db)
        if not prod_skill:
            raise HTTPException(status_code=404, detail=f"Skill '{request.skill_name}' not found for refinement.")
        return global_evolution_engine.refine_existing_skill(
            production_manifest=prod_skill,
            iteration=request.iteration,
            weaknesses=request.weaknesses,
            run_id=request.run_id,
            db=db,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/generate-tests", summary="Generate Automated Test Suite")
async def generate_tests(request: GenerateTestsRequest) -> Dict[str, Any]:
    """Produces deterministic 8-category test battery customized for candidate manifest."""
    try:
        tests = global_test_generator.generate_tests_for_skill(
            request.skill_manifest,
            custom_scenarios=request.custom_scenarios,
        )
        return {"total_tests": len(tests), "tests": tests}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/sandbox-run", summary="Execute Tests in Isolated Sandbox")
async def run_sandbox(request: SandboxRunRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Executes candidate skill inside isolated sandbox with AST checks and timeout limits."""
    try:
        return global_evolution_engine.validate_candidate_in_sandbox(request.candidate_id, db=db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/benchmark-comparison", summary="Compare Candidate Against Baseline")
async def benchmark_comparison(request: BenchmarkComparisonRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Executes 12-dimensional head-to-head tournament benchmark with recommendation."""
    try:
        return global_evolution_engine.benchmark_candidate(
            candidate_id=request.candidate_id,
            baseline_manifest=request.baseline_manifest,
            db=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/evolution/candidates", summary="List Candidate Skills")
async def list_candidates(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Lists all generated candidate packages and their trust lifecycle states."""
    try:
        records = db.query(UltronSkillCandidateRecord).order_by(UltronSkillCandidateRecord.created_at.desc()).all()
        candidates = [r.to_dict() for r in records]
        return {"candidates": candidates, "total": len(candidates)}
    except Exception as e:
        cands = list(global_evolution_engine._candidates.values())
        return {"candidates": cands, "total": len(cands)}


@router.get("/evolution/candidates/{candidate_id}", summary="Get Candidate Skill Details")
async def get_candidate(candidate_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Retrieves full candidate package, test suite, and sandbox execution logs."""
    try:
        rec = db.query(UltronSkillCandidateRecord).filter(UltronSkillCandidateRecord.candidate_id == candidate_id).first()
        if rec:
            return rec.to_dict()
        if candidate_id in global_evolution_engine._candidates:
            return global_evolution_engine._candidates[candidate_id]
        raise HTTPException(status_code=404, detail=f"Candidate '{candidate_id}' not found.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/candidates/{candidate_id}/security-review", summary="Conduct Guardian Section 20 Review")
async def conduct_security_review(candidate_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Scans candidate for prompt injection, secrets, and AST violations. Advances trust state."""
    try:
        return global_evolution_engine.conduct_security_review(candidate_id, db=db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evolution/candidates/{candidate_id}/promote", summary="Promote Candidate to Production (Owner Gated)")
async def promote_candidate(candidate_id: str, request: PromoteCandidateRequest, db: Session = Depends(get_db), owner: User = Depends(get_current_owner)) -> Dict[str, Any]:
    """
    Authorizes and promotes candidate to active production.
    Human owner approval mandatory. Self-approval strictly prohibited.
    """
    try:
        return global_evolution_engine.promote_candidate_to_production(
            candidate_id=candidate_id,
            approver=owner.id,
            approval_id=request.approval_id,
            db=db,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/evolution/regressions", summary="List Production Regression Incidents")
async def list_regressions(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Returns detected production regressions and recommended rollback targets."""
    try:
        records = db.query(UltronSkillRegressionRecord).order_by(UltronSkillRegressionRecord.created_at.desc()).all()
        return {"regressions": [r.to_dict() for r in records], "total": len(records)}
    except Exception as e:
        regs = list(global_evolution_engine._regressions.values())
        return {"regressions": regs, "total": len(regs)}


@router.post("/evolution/rollback", summary="Execute Deterministic Version Rollback")
async def rollback_skill(request: RollbackSkillRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Rolls back a production skill to a previous stable immutable version."""
    try:
        return global_evolution_engine.rollback_skill_version(
            skill_name=request.skill_name,
            current_version=request.current_version,
            target_version=request.target_version,
            db=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
