"""
ULTRON Stage 12: Autonomous Skill Generation Engine

Synthesizes complete candidate skill packages across 4 core types:
- KNOWLEDGE: Structured domain facts, best practices, and conceptual taxonomies.
- INSTRUCTION: Step-by-step procedural guidelines and reasoning protocols.
- WORKFLOW: Multi-skill DAG orchestrations and coordinated chains.
- EXECUTABLE: Sandboxed, capability-restricted programmatic procedures.

Strict Invariants:
- Generated candidates ALWAYS start with is_trusted=False and DRAFT status.
- Never directly modify production skills.
- Compute SHA-256 cryptographic content hashes for integrity.
"""

from typing import Any, Dict, List, Optional
import hashlib
import json

from backend.app.core.logging import get_logger
from backend.app.modules.skill_kingdom.db_models import (
    SkillCandidateTrustState,
    SkillExecutionMode,
    SkillPackageType,
    SkillRiskLevel,
    generate_uuid,
)
from backend.app.modules.skill_kingdom.security import global_skill_security

logger = get_logger("ultron.skills.evolution.generation")


class SkillGenerationEngine:
    """
    Synthesizes complete, schema-compliant candidate skill packages.
    """

    def generate_candidate(
        self,
        domain: str,
        department_id: str,
        missing_capability: str,
        package_type: str = SkillPackageType.INSTRUCTION.value,
        base_instructions: Optional[str] = None,
        context_cost: int = 1500,
        token_budget: int = 4000,
        risk_level: str = SkillRiskLevel.READ.value,
        run_id: Optional[str] = None,
        parent_version: Optional[str] = None,
        draft_version: str = "0.1.0-draft",
    ) -> Dict[str, Any]:
        """
        Synthesizes a complete candidate skill package with manifest, schemas, and instructions.
        """
        clean_name = f"skill_gen_{missing_capability.lower().replace(' ', '_').replace('-', '_')}"
        display_name = f"Specialized {missing_capability.title()}"
        
        # Build structured instructions based on package type
        if base_instructions:
            instructions = base_instructions
        elif package_type == SkillPackageType.KNOWLEDGE.value:
            instructions = (
                f"# Domain Knowledge: {missing_capability.title()}\n"
                f"## Core Concepts\n- Structured domain expertise for {missing_capability} in {domain}.\n"
                f"- High-confidence conceptual reference, architectural patterns, and constraint definitions.\n"
                f"## Guidelines\n- Verify all assumptions against known standards.\n- Avoid speculation."
            )
        elif package_type == SkillPackageType.WORKFLOW.value:
            instructions = (
                f"# Workflow Procedure: {missing_capability.title()}\n"
                f"## Stage 1: Preparation & Input Validation\n- Ingest mission context and verify pre-conditions.\n"
                f"## Stage 2: Coordinated Execution DAG\n- Step 2.1: Execute primary task for {missing_capability}.\n"
                f"- Step 2.2: Verify step integrity and intermediate outputs.\n"
                f"## Stage 3: Synthesis & Verification\n- Consolidate results and output standardized payload."
            )
        elif package_type == SkillPackageType.EXECUTABLE.value:
            instructions = (
                f"# Executable Procedure: {missing_capability.title()}\n"
                f"## Sandbox Constraints\n- Strict sandbox execution mode with isolated context.\n"
                f"## Procedural Algorithm\n1. Validate input schema fields.\n"
                f"2. Execute deterministic transformation for {missing_capability}.\n"
                f"3. Return validated dictionary response."
            )
        else:  # INSTRUCTION
            instructions = (
                f"# Procedural Expertise: {missing_capability.title()}\n"
                f"## Objective\nProvide step-by-step reasoning and execution instructions for {missing_capability}.\n"
                f"## Protocol\n1. Analyze input parameters and target environment.\n"
                f"2. Apply domain-specific logic for {domain}.\n"
                f"3. Handle boundary conditions and report structured outcomes.\n"
                f"## Safety Guardrails\n- Strictly adhere to Guardian Section 20 authorization."
            )

        content_hash = global_skill_security.compute_content_hash(instructions)

        manifest = {
            "skill_name": clean_name,
            "display_name": display_name,
            "description": f"Autonomous candidate skill for '{missing_capability}' in {domain}.",
            "department_id": department_id,
            "domain": domain,
            "category": "Evolved Capabilities",
            "subcategory": missing_capability.title(),
            "version": draft_version,
            "author": "ULTRON_AUTONOMOUS_EVOLUTION",
            "provenance": "AUTONOMOUS_SYNTHESIS",
            "is_trusted": False,  # Strict Invariant: Always untrusted at generation
            "risk_level": risk_level,
            "context_cost": context_cost,
            "token_budget": token_budget,
            "execution_mode": (
                SkillExecutionMode.ISOLATED_SANDBOX.value
                if package_type == SkillPackageType.EXECUTABLE.value
                else SkillExecutionMode.DECLARATIVE.value
            ),
            "package_type": package_type,
            "dependencies": [],
            "compatible_agents": [department_id, "Chief Coordinator", "ULTRON Core"],
            "compatible_models": ["gemini-2.5-pro", "gemini-2.5-flash", "claude-3-7-sonnet", "gpt-4o"],
            "required_capabilities": [f"skill:{clean_name}"],
            "required_connectors": [],
            "required_permissions": [f"perm:{department_id.lower()}:{risk_level.lower()}"],
            "activation_conditions": {
                "keywords": [w.lower() for w in missing_capability.split() if len(w) > 3],
                "domain": domain,
            },
            "input_schema": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "description": "Specific action to perform"},
                    "context": {"type": "object", "description": "Input execution context"},
                },
                "required": ["action"],
            },
            "output_schema": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["SUCCESS", "FAILED"]},
                    "data": {"type": "object"},
                    "message": {"type": "string"},
                },
                "required": ["status"],
            },
            "validation_rules": [
                "action must be non-empty",
                "response must match output schema",
            ],
            "instructions": instructions,
            "content_hash": content_hash,
        }

        candidate_id = generate_uuid()
        candidate = {
            "candidate_id": candidate_id,
            "run_id": run_id,
            "skill_name": clean_name,
            "parent_version": parent_version,
            "candidate_version": draft_version,
            "package_type": package_type,
            "manifest_json": manifest,
            "instructions": instructions,
            "content_hash": content_hash,
            "trust_state": SkillCandidateTrustState.DRAFT.value,
            "is_trusted": False,
            "provenance": "AUTONOMOUS_SYNTHESIS",
            "risk_level": risk_level,
            "generated_tests": [],
            "sandbox_results": {},
        }

        logger.info(
            f"Generated candidate skill '{clean_name}' (Version: {draft_version}, Type: {package_type}, Untrusted)"
        )
        return candidate


global_skill_generation_engine = SkillGenerationEngine()
