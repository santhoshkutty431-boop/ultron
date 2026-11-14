"""
ULTRON Stage 11: Full Skill Kingdom Database Models & Lifecycle Schema

Defines persistent entities for:
- UltronSkillRecord: Skill identity, domain taxonomy, lifecycle state, budget & governance
- UltronSkillVersionRecord: Immutable version history, rollback tracking, and content hashes
- UltronSkillCompositionRecord: Directed multi-skill execution DAGs and workflow chains
- UltronSkillActivationRecord: Skill runtime execution ledger, duration, and token usage
- UltronSkillEvaluationRecord: 12-dimensional automated quality benchmarking
- UltronSkillGapRecord: Self-improving skill ecosystem gap detection and evolution proposals
"""

import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, JSON, String, Text
from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class SkillLifecycleState(str, Enum):
    REGISTERED = "REGISTERED"
    VALIDATING = "VALIDATING"
    AVAILABLE = "AVAILABLE"
    LOADING = "LOADING"
    ACTIVE = "ACTIVE"
    IDLE = "IDLE"
    UNLOADING = "UNLOADING"
    DISABLED = "DISABLED"
    BLOCKED = "BLOCKED"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"


class SkillRiskLevel(str, Enum):
    READ = "READ"
    WRITE = "WRITE"
    DESTRUCTIVE = "DESTRUCTIVE"


class SkillExecutionMode(str, Enum):
    DECLARATIVE = "DECLARATIVE"
    INTERPRETED = "INTERPRETED"
    ISOLATED_SANDBOX = "ISOLATED_SANDBOX"


class SkillPackageType(str, Enum):
    KNOWLEDGE = "KNOWLEDGE"
    INSTRUCTION = "INSTRUCTION"
    WORKFLOW = "WORKFLOW"
    EXECUTABLE = "EXECUTABLE"


class SkillCandidateTrustState(str, Enum):
    REGISTERED = "REGISTERED"
    GENERATING = "GENERATING"
    DRAFT = "DRAFT"
    VALIDATING = "VALIDATING"
    EVALUATING = "EVALUATING"
    SECURITY_REVIEW = "SECURITY_REVIEW"
    APPROVAL_PENDING = "APPROVAL_PENDING"
    APPROVED = "APPROVED"
    PUBLISHED = "PUBLISHED"
    REJECTED = "REJECTED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    DEPRECATED = "DEPRECATED"
    ROLLED_BACK = "ROLLED_BACK"


class SkillEvolutionRunStatus(str, Enum):
    INITIATED = "INITIATED"
    GENERATING = "GENERATING"
    TESTING = "TESTING"
    BENCHMARKING = "BENCHMARKING"
    EVALUATING = "EVALUATING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TERMINATED = "TERMINATED"


class UltronSkillRecord(Base):
    """
    Core persistent entity for a professional skill in the Skill Kingdom.
    Maintains manifest specifications, domain classification, context costs, and lifecycle state.
    """
    __tablename__ = "ultron_skill_records"

    skill_id = Column(String(64), primary_key=True, default=generate_uuid)
    skill_name = Column(String(100), unique=True, nullable=False, index=True)
    display_name = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    department_id = Column(String(100), nullable=False, index=True)
    domain = Column(String(100), nullable=False, index=True)
    category = Column(String(100), nullable=False, index=True)
    subcategory = Column(String(100), nullable=True)
    version = Column(String(50), default="1.0.0", nullable=False)
    author = Column(String(100), default="ULTRON_CORE", nullable=False)
    provenance = Column(String(100), default="INTERNAL_VERIFIED", nullable=False)
    is_trusted = Column(Boolean, default=True, nullable=False)
    risk_level = Column(String(50), default="READ", nullable=False)
    context_cost = Column(Integer, default=1500, nullable=False)
    token_budget = Column(Integer, default=4000, nullable=False)
    execution_mode = Column(String(50), default="DECLARATIVE", nullable=False)
    lifecycle_status = Column(String(50), default=SkillLifecycleState.AVAILABLE.value, nullable=False, index=True)
    
    dependencies = Column(JSON, default=list, nullable=False)
    compatible_agents = Column(JSON, default=list, nullable=False)
    compatible_models = Column(JSON, default=list, nullable=False)
    required_capabilities = Column(JSON, default=list, nullable=False)
    required_connectors = Column(JSON, default=list, nullable=False)
    required_permissions = Column(JSON, default=list, nullable=False)
    activation_conditions = Column(JSON, default=dict, nullable=False)
    input_schema = Column(JSON, default=dict, nullable=False)
    output_schema = Column(JSON, default=dict, nullable=False)
    validation_rules = Column(JSON, default=list, nullable=False)
    test_suite = Column(JSON, default=dict, nullable=False)
    instructions = Column(Text, nullable=True)
    content_hash = Column(String(64), nullable=True)

    activation_count = Column(Integer, default=0, nullable=False)
    success_count = Column(Integer, default=0, nullable=False)
    failure_count = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "skill_name": self.skill_name,
            "display_name": self.display_name,
            "description": self.description,
            "department_id": self.department_id,
            "domain": self.domain,
            "category": self.category,
            "subcategory": self.subcategory,
            "version": self.version,
            "author": self.author,
            "provenance": self.provenance,
            "is_trusted": self.is_trusted,
            "risk_level": self.risk_level,
            "context_cost": self.context_cost,
            "token_budget": self.token_budget,
            "execution_mode": self.execution_mode,
            "lifecycle_status": self.lifecycle_status,
            "dependencies": self.dependencies or [],
            "compatible_agents": self.compatible_agents or [],
            "compatible_models": self.compatible_models or [],
            "required_capabilities": self.required_capabilities or [],
            "required_connectors": self.required_connectors or [],
            "required_permissions": self.required_permissions or [],
            "activation_conditions": self.activation_conditions or {},
            "input_schema": self.input_schema or {},
            "output_schema": self.output_schema or {},
            "validation_rules": self.validation_rules or [],
            "test_suite": self.test_suite or {},
            "instructions": self.instructions or "",
            "content_hash": self.content_hash,
            "activation_count": self.activation_count,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UltronSkillVersionRecord(Base):
    """
    Immutable version history of skill manifests and instructions supporting rollback.
    """
    __tablename__ = "ultron_skill_version_records"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    skill_id = Column(String(64), nullable=False, index=True)
    version = Column(String(50), nullable=False)
    manifest_json = Column(JSON, nullable=False)
    instructions = Column(Text, nullable=True)
    content_hash = Column(String(64), nullable=True)
    change_summary = Column(Text, nullable=True)
    released_by = Column(String(100), default="ULTRON_CORE", nullable=False)
    is_current = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "skill_id": self.skill_id,
            "version": self.version,
            "manifest_json": self.manifest_json or {},
            "instructions": self.instructions or "",
            "content_hash": self.content_hash,
            "change_summary": self.change_summary,
            "released_by": self.released_by,
            "is_current": self.is_current,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UltronSkillCompositionRecord(Base):
    """
    Orchestrated multi-skill workflow composition with dependency DAG and token budgeting.
    """
    __tablename__ = "ultron_skill_composition_records"

    composition_id = Column(String(64), primary_key=True, default=generate_uuid)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=True)
    department_id = Column(String(100), nullable=False, index=True)
    skill_ids = Column(JSON, default=list, nullable=False)
    execution_dag = Column(JSON, default=dict, nullable=False)
    estimated_tokens = Column(Integer, default=4000, nullable=False)
    max_context_budget = Column(Integer, default=16000, nullable=False)
    is_parallelizable = Column(Boolean, default=False, nullable=False)
    created_by = Column(String(100), default="CHIEF_COORDINATOR", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "composition_id": self.composition_id,
            "name": self.name,
            "description": self.description,
            "department_id": self.department_id,
            "skill_ids": self.skill_ids or [],
            "execution_dag": self.execution_dag or {},
            "estimated_tokens": self.estimated_tokens,
            "max_context_budget": self.max_context_budget,
            "is_parallelizable": self.is_parallelizable,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UltronSkillActivationRecord(Base):
    """
    Audited execution history of a skill activation by an agent or mission.
    """
    __tablename__ = "ultron_skill_activation_records"

    activation_id = Column(String(64), primary_key=True, default=generate_uuid)
    skill_id = Column(String(64), nullable=False, index=True)
    skill_name = Column(String(100), nullable=True, index=True)
    mission_id = Column(String(64), nullable=True, index=True)
    agent_id = Column(String(100), nullable=True, index=True)
    status = Column(String(50), default="REQUESTED", nullable=False, index=True)
    tokens_consumed = Column(Integer, default=0, nullable=False)
    duration_ms = Column(Float, default=0.0, nullable=False)
    parameters_masked = Column(JSON, default=dict, nullable=True)
    result_summary = Column(JSON, default=dict, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "activation_id": self.activation_id,
            "skill_id": self.skill_id,
            "skill_name": self.skill_name,
            "mission_id": self.mission_id,
            "agent_id": self.agent_id,
            "status": self.status,
            "tokens_consumed": self.tokens_consumed,
            "duration_ms": self.duration_ms,
            "parameters_masked": self.parameters_masked or {},
            "result_summary": self.result_summary or {},
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class UltronSkillEvaluationRecord(Base):
    """
    12-dimensional quantitative quality and reliability evaluation record.
    """
    __tablename__ = "ultron_skill_evaluation_records"

    evaluation_id = Column(String(64), primary_key=True, default=generate_uuid)
    skill_id = Column(String(64), nullable=False, index=True)
    version = Column(String(50), nullable=False)
    score_accuracy = Column(Float, default=1.0, nullable=False)
    score_relevance = Column(Float, default=1.0, nullable=False)
    score_task_completion = Column(Float, default=1.0, nullable=False)
    score_context_efficiency = Column(Float, default=1.0, nullable=False)
    score_token_efficiency = Column(Float, default=1.0, nullable=False)
    score_output_consistency = Column(Float, default=1.0, nullable=False)
    score_instruction_compliance = Column(Float, default=1.0, nullable=False)
    score_dependency_reliability = Column(Float, default=1.0, nullable=False)
    score_security_compliance = Column(Float, default=1.0, nullable=False)
    score_execution_reliability = Column(Float, default=1.0, nullable=False)
    score_reusability = Column(Float, default=1.0, nullable=False)
    score_maintainability = Column(Float, default=1.0, nullable=False)
    overall_score = Column(Float, default=1.0, nullable=False)
    evaluation_details = Column(JSON, default=dict, nullable=True)
    evaluated_by = Column(String(100), default="ULTRON_EVALUATOR", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "evaluation_id": self.evaluation_id,
            "skill_id": self.skill_id,
            "version": self.version,
            "scores": {
                "accuracy": self.score_accuracy,
                "relevance": self.score_relevance,
                "task_completion": self.score_task_completion,
                "context_efficiency": self.score_context_efficiency,
                "token_efficiency": self.score_token_efficiency,
                "output_consistency": self.score_output_consistency,
                "instruction_compliance": self.score_instruction_compliance,
                "dependency_reliability": self.score_dependency_reliability,
                "security_compliance": self.score_security_compliance,
                "execution_reliability": self.score_execution_reliability,
                "reusability": self.score_reusability,
                "maintainability": self.score_maintainability,
            },
            "overall_score": self.overall_score,
            "evaluation_details": self.evaluation_details or {},
            "evaluated_by": self.evaluated_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UltronSkillGapRecord(Base):
    """
    Self-improving skill ecosystem: tracks identified capability gaps and proposals.
    """
    __tablename__ = "ultron_skill_gap_records"

    gap_id = Column(String(64), primary_key=True, default=generate_uuid)
    detected_domain = Column(String(100), nullable=False, index=True)
    department_id = Column(String(100), nullable=False, index=True)
    mission_id = Column(String(64), nullable=True)
    missing_capability = Column(String(200), nullable=False)
    failure_pattern = Column(Text, nullable=True)
    proposed_skill_name = Column(String(100), nullable=False)
    proposed_manifest = Column(JSON, default=dict, nullable=False)
    status = Column(String(50), default="DETECTED", nullable=False, index=True)
    approved_by = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "gap_id": self.gap_id,
            "detected_domain": self.detected_domain,
            "department_id": self.department_id,
            "mission_id": self.mission_id,
            "missing_capability": self.missing_capability,
            "failure_pattern": self.failure_pattern,
            "proposed_skill_name": self.proposed_skill_name,
            "proposed_manifest": self.proposed_manifest or {},
            "status": self.status,
            "approved_by": self.approved_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ─── Stage 12 Skill Evolution Engine Models ───────────────────────────────────

class UltronSkillEvolutionRunRecord(Base):
    """
    Stage 12: Tracks end-to-end evolution cycles, iterative mutations, token consumption,
    and convergence status for autonomous skill generation or refinement.
    """
    __tablename__ = "ultron_skill_evolution_run_records"

    run_id = Column(String(64), primary_key=True, default=generate_uuid)
    skill_name = Column(String(100), nullable=False, index=True)
    target_domain = Column(String(100), nullable=False, index=True)
    department_id = Column(String(100), nullable=False, index=True)
    evolution_type = Column(String(50), default="NEW_GENERATION", nullable=False)  # NEW_GENERATION or REFINEMENT
    base_version = Column(String(50), nullable=True)
    current_iteration = Column(Integer, default=1, nullable=False)
    max_iterations = Column(Integer, default=5, nullable=False)
    status = Column(String(50), default=SkillEvolutionRunStatus.INITIATED.value, nullable=False, index=True)
    token_budget = Column(Integer, default=25000, nullable=False)
    tokens_consumed = Column(Integer, default=0, nullable=False)
    cost_estimate_usd = Column(Float, default=0.0, nullable=False)
    initiated_by = Column(String(100), default="ULTRON_CORE", nullable=False)
    gap_id = Column(String(64), nullable=True, index=True)
    selected_candidate_id = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "skill_name": self.skill_name,
            "target_domain": self.target_domain,
            "department_id": self.department_id,
            "evolution_type": self.evolution_type,
            "base_version": self.base_version,
            "current_iteration": self.current_iteration,
            "max_iterations": self.max_iterations,
            "status": self.status,
            "token_budget": self.token_budget,
            "tokens_consumed": self.tokens_consumed,
            "cost_estimate_usd": self.cost_estimate_usd,
            "initiated_by": self.initiated_by,
            "gap_id": self.gap_id,
            "selected_candidate_id": self.selected_candidate_id,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class UltronSkillCandidateRecord(Base):
    """
    Stage 12: Immutable candidate skill package generated or refined during evolution.
    Contains full manifest, generated test suite, sandbox verification evidence, and trust lifecycle state.
    """
    __tablename__ = "ultron_skill_candidate_records"

    candidate_id = Column(String(64), primary_key=True, default=generate_uuid)
    run_id = Column(String(64), nullable=True, index=True)
    skill_name = Column(String(100), nullable=False, index=True)
    parent_version = Column(String(50), nullable=True)
    candidate_version = Column(String(50), nullable=False)
    package_type = Column(String(50), default=SkillPackageType.INSTRUCTION.value, nullable=False)
    manifest_json = Column(JSON, default=dict, nullable=False)
    instructions = Column(Text, nullable=True)
    content_hash = Column(String(64), nullable=True)
    generated_tests = Column(JSON, default=list, nullable=False)
    sandbox_results = Column(JSON, default=dict, nullable=True)
    trust_state = Column(String(50), default=SkillCandidateTrustState.DRAFT.value, nullable=False, index=True)
    is_trusted = Column(Boolean, default=False, nullable=False)  # Invariant: Starts untrusted
    provenance = Column(String(100), default="AUTONOMOUS_EVOLUTION", nullable=False)
    risk_level = Column(String(50), default="READ", nullable=False)
    approval_id = Column(String(64), nullable=True)
    approved_by = Column(String(100), nullable=True)
    rejection_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "run_id": self.run_id,
            "skill_name": self.skill_name,
            "parent_version": self.parent_version,
            "candidate_version": self.candidate_version,
            "package_type": self.package_type,
            "manifest_json": self.manifest_json or {},
            "instructions": self.instructions or "",
            "content_hash": self.content_hash,
            "generated_tests": self.generated_tests or [],
            "sandbox_results": self.sandbox_results or {},
            "trust_state": self.trust_state,
            "is_trusted": self.is_trusted,
            "provenance": self.provenance,
            "risk_level": self.risk_level,
            "approval_id": self.approval_id,
            "approved_by": self.approved_by,
            "rejection_reason": self.rejection_reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class UltronSkillBenchmarkRecord(Base):
    """
    Stage 12: Quantitative head-to-head evaluation comparing a candidate version
    against the baseline production version across 12 dimensions + regression metrics.
    """
    __tablename__ = "ultron_skill_benchmark_records"

    benchmark_id = Column(String(64), primary_key=True, default=generate_uuid)
    candidate_id = Column(String(64), nullable=False, index=True)
    skill_name = Column(String(100), nullable=False, index=True)
    baseline_version = Column(String(50), nullable=False)
    candidate_version = Column(String(50), nullable=False)
    baseline_score = Column(Float, default=0.0, nullable=False)
    candidate_score = Column(Float, default=0.0, nullable=False)
    delta_score = Column(Float, default=0.0, nullable=False)
    improvement_pct = Column(Float, default=0.0, nullable=False)
    regression_probability = Column(Float, default=0.0, nullable=False)
    scores_breakdown = Column(JSON, default=dict, nullable=False)
    test_pass_rate = Column(Float, default=1.0, nullable=False)
    security_clean = Column(Boolean, default=True, nullable=False)
    recommendation = Column(String(50), default="PENDING_REVIEW", nullable=False)  # PROMOTE, REJECT, REFINE_FURTHER
    evaluator_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "benchmark_id": self.benchmark_id,
            "candidate_id": self.candidate_id,
            "skill_name": self.skill_name,
            "baseline_version": self.baseline_version,
            "candidate_version": self.candidate_version,
            "baseline_score": self.baseline_score,
            "candidate_score": self.candidate_score,
            "delta_score": self.delta_score,
            "improvement_pct": self.improvement_pct,
            "regression_probability": self.regression_probability,
            "scores_breakdown": self.scores_breakdown or {},
            "test_pass_rate": self.test_pass_rate,
            "security_clean": self.security_clean,
            "recommendation": self.recommendation,
            "evaluator_notes": self.evaluator_notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UltronSkillRegressionRecord(Base):
    """
    Stage 12: Continuous production monitoring record capturing regressions,
    quality degradation, or latency/token spikes with automated rollback recommendation.
    """
    __tablename__ = "ultron_skill_regression_records"

    regression_id = Column(String(64), primary_key=True, default=generate_uuid)
    skill_name = Column(String(100), nullable=False, index=True)
    active_version = Column(String(50), nullable=False)
    recommended_rollback_version = Column(String(50), nullable=False)
    severity = Column(String(50), default="MEDIUM", nullable=False)  # LOW, MEDIUM, HIGH, CRITICAL
    failure_rate = Column(Float, default=0.0, nullable=False)
    baseline_failure_rate = Column(Float, default=0.0, nullable=False)
    avg_duration_ms = Column(Float, default=0.0, nullable=False)
    tokens_consumed_avg = Column(Float, default=0.0, nullable=False)
    evidence_summary = Column(Text, nullable=False)
    status = Column(String(50), default="DETECTED", nullable=False, index=True)  # DETECTED, ROLLED_BACK, RESOLVED, IGNORED
    resolved_by = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "regression_id": self.regression_id,
            "skill_name": self.skill_name,
            "active_version": self.active_version,
            "recommended_rollback_version": self.recommended_rollback_version,
            "severity": self.severity,
            "failure_rate": self.failure_rate,
            "baseline_failure_rate": self.baseline_failure_rate,
            "avg_duration_ms": self.avg_duration_ms,
            "tokens_consumed_avg": self.tokens_consumed_avg,
            "evidence_summary": self.evidence_summary,
            "status": self.status,
            "resolved_by": self.resolved_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
        }
