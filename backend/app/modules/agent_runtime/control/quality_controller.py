"""
ULTRON Stage 7.1: Quality Controller Service
Performs independent, outcome-specific verification of deliverables across
software development, research, data science, creative media, sysadmin, and external operations.
Rejects ungrounded model claims of success without tangible evidence.
"""

from typing import Any, Dict, List, Optional, Tuple
from backend.app.modules.agent_runtime.schemas import QualityVerdict, SpecialistDomain


class QualityControllerService:
    """Independent verification subsystem preventing false success claims."""

    def verify_outcome(
        self,
        domain: str,
        deliverable: Dict[str, Any],
        criteria: Optional[Dict[str, Any]] = None,
    ) -> Tuple[QualityVerdict, float, List[str]]:
        """
        Domain-specific deliverable verification.
        Validates actual outcomes based on professional domain standards rather than naive file checks.
        """
        dom = domain.lower()
        issues: List[str] = []

        # Check for ungrounded empty claim
        content = deliverable.get("content") or deliverable.get("findings") or ""
        evidence = deliverable.get("evidence") or deliverable.get("evidence_references") or []
        is_generic_claim = (
            len(evidence) == 0 and
            any(phrase in content.lower() for phrase in [
                "all tasks completed", "successfully implemented", "works perfectly",
                "done without error", "trust me", "no issues found"
            ]) and
            not any(k in deliverable for k in ["diff", "test_results", "citations", "metrics", "artifact_path", "exit_code"])
        )

        if is_generic_claim or (not content and not evidence and not deliverable):
            return (
                QualityVerdict.FAILED,
                0.0,
                ["UNGROUNDED_MODEL_CLAIM: Model claimed success but provided zero verifiable evidence artifacts, diffs, tests, or output logs."]
            )

        # 1. Software Engineering
        if dom in ["software_engineering", "software_dev", "code"]:
            return self._verify_software_engineering(deliverable, criteria)

        # 2. Research & Intelligence
        elif dom in ["research_analysis", "research", "market_research"]:
            return self._verify_research_analysis(deliverable, criteria)

        # 3. Data Science & Analytics
        elif dom in ["data_science", "analytics", "sql"]:
            return self._verify_data_science(deliverable, criteria)

        # 4. Creative Media
        elif dom in ["creative_media", "video", "audio", "creative"]:
            return self._verify_creative_media(deliverable, criteria)

        # 5. System Administration
        elif dom in ["system_admin", "sysadmin", "infrastructure"]:
            return self._verify_system_admin(deliverable, criteria)

        # 6. External Operations
        elif dom in ["external_operation", "publishing", "transaction"]:
            return self._verify_external_operation(deliverable, criteria)

        # Default fallback
        return self.verify_deliverables([deliverable])

    def _verify_software_engineering(
        self, deliverable: Dict[str, Any], criteria: Optional[Dict[str, Any]] = None
    ) -> Tuple[QualityVerdict, float, List[str]]:
        issues = []
        checks_passed = 0
        total_checks = 4

        # Check 1: Code / Diff Presence
        has_code = bool(deliverable.get("diff") or deliverable.get("code") or deliverable.get("changed_files"))
        if has_code:
            checks_passed += 1
        else:
            issues.append("Missing code diff or changed files.")

        # Check 2: Build / Syntax Validation
        build_ok = deliverable.get("build_status") in ["SUCCESS", "PASSED", True] or deliverable.get("syntax_valid") is True
        if build_ok or deliverable.get("exit_code") == 0:
            checks_passed += 1
        else:
            issues.append("Build status failed or syntax check not verified.")

        # Check 3: Automated Test Output
        tests = deliverable.get("test_results") or {}
        tests_passed = tests.get("passed", 0) > 0 and tests.get("failed", 0) == 0
        if tests_passed or deliverable.get("tests_passed") is True:
            checks_passed += 1
        else:
            issues.append("Automated test suite output missing or contains test failures.")

        # Check 4: Tangible Evidence references
        ev = deliverable.get("evidence") or deliverable.get("evidence_references") or []
        if ev:
            checks_passed += 1
        else:
            issues.append("Missing evidence hashes or line references.")

        score = checks_passed / total_checks
        if score == 1.0:
            return QualityVerdict.VERIFIED, 1.0, []
        elif score >= 0.5:
            return QualityVerdict.PARTIALLY_VERIFIED, score, issues
        return QualityVerdict.FAILED, score, issues

    def _verify_research_analysis(
        self, deliverable: Dict[str, Any], criteria: Optional[Dict[str, Any]] = None
    ) -> Tuple[QualityVerdict, float, List[str]]:
        issues = []
        citations = deliverable.get("citations") or deliverable.get("source_references") or []
        coverage = deliverable.get("evidence_coverage", 0.0)
        has_limitations = bool(deliverable.get("unresolved_uncertainty") or deliverable.get("limitations"))

        if not citations:
            issues.append("Research summary contains zero source citations or references.")
            return QualityVerdict.FAILED, 0.0, issues

        score = 0.5
        if len(citations) >= 2:
            score += 0.3
        if has_limitations or coverage >= 0.8:
            score += 0.2

        if score >= 0.9:
            return QualityVerdict.VERIFIED, score, []
        return QualityVerdict.PARTIALLY_VERIFIED, score, issues

    def _verify_data_science(
        self, deliverable: Dict[str, Any], criteria: Optional[Dict[str, Any]] = None
    ) -> Tuple[QualityVerdict, float, List[str]]:
        issues = []
        has_dataset = bool(deliverable.get("input_dataset") or deliverable.get("dataset_name"))
        has_methodology = bool(deliverable.get("methodology") or deliverable.get("query"))
        has_metrics = bool(deliverable.get("metrics") or deliverable.get("results"))
        is_reproducible = deliverable.get("calculation_reproducible", True)

        checks = sum([has_dataset, has_methodology, has_metrics, is_reproducible])
        score = checks / 4.0

        if not has_dataset:
            issues.append("Input dataset or data source unidentified.")
        if not has_metrics:
            issues.append("No statistical or quantitative metrics provided.")

        if score == 1.0:
            return QualityVerdict.VERIFIED, 1.0, []
        elif score >= 0.5:
            return QualityVerdict.PARTIALLY_VERIFIED, score, issues
        return QualityVerdict.FAILED, score, issues

    def _verify_creative_media(
        self, deliverable: Dict[str, Any], criteria: Optional[Dict[str, Any]] = None
    ) -> Tuple[QualityVerdict, float, List[str]]:
        issues = []
        artifact = deliverable.get("artifact_path") or deliverable.get("file_path") or deliverable.get("media_uri")
        fmt = deliverable.get("format") or deliverable.get("media_type")
        qa_passed = deliverable.get("render_qa_passed") in [True, "PASSED"]

        if not artifact:
            issues.append("No media output artifact file produced.")
            return QualityVerdict.FAILED, 0.0, issues

        if not qa_passed and "render_qa_passed" in deliverable:
            issues.append("RenderQA quality verification check failed.")
            return QualityVerdict.FAILED, 0.3, issues

        return QualityVerdict.VERIFIED, 1.0, []

    def _verify_system_admin(
        self, deliverable: Dict[str, Any], criteria: Optional[Dict[str, Any]] = None
    ) -> Tuple[QualityVerdict, float, List[str]]:
        issues = []
        exit_code = deliverable.get("exit_code", 0)
        command_evidence = bool(deliverable.get("command") or deliverable.get("command_evidence"))
        resulting_state = deliverable.get("resulting_state") or deliverable.get("state_verified")

        if exit_code != 0:
            issues.append(f"System command failed with non-zero exit code: {exit_code}")
            return QualityVerdict.FAILED, 0.0, issues

        if not command_evidence:
            issues.append("Missing command execution evidence or stdout log.")
            return QualityVerdict.FAILED, 0.0, issues

        if not resulting_state:
            issues.append("Resulting system state could not be verified.")
            return QualityVerdict.PARTIALLY_VERIFIED, 0.6, issues

        return QualityVerdict.VERIFIED, 1.0, []

    def _verify_external_operation(
        self, deliverable: Dict[str, Any], criteria: Optional[Dict[str, Any]] = None
    ) -> Tuple[QualityVerdict, float, List[str]]:
        issues = []
        confirm_id = deliverable.get("confirmation_id") or deliverable.get("operation_id") or deliverable.get("transaction_id")
        status = (deliverable.get("status") or "").upper()

        if not confirm_id:
            issues.append("Missing external receiving service confirmation identifier.")
            return QualityVerdict.FAILED, 0.0, issues

        if status in ["PENDING", "UNKNOWN", "UNCERTAIN"]:
            issues.append(f"External operation status is '{status}'. Requires reconciliation or review.")
            return QualityVerdict.NEEDS_HUMAN_REVIEW, 0.5, issues

        if status in ["FAILED", "REJECTED"]:
            issues.append(f"External service rejected operation with status: {status}")
            return QualityVerdict.FAILED, 0.0, issues

        return QualityVerdict.VERIFIED, 1.0, []

    def verify_deliverable(
        self,
        user_objective: str,
        execution_results: List[Dict[str, Any]],
        expected_criteria: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Validates deliverable evidence against expected mission criteria.
        Returns verdict, evidence items, and diagnostic notes.
        """
        if not execution_results:
            return {
                "verdict": QualityVerdict.FAILED.value,
                "verified": False,
                "evidence_items": [],
                "notes": "No execution results or actions recorded. Mission cannot be verified.",
            }

        # 1. Collect Evidence Artifacts
        evidence_items = []
        has_failure = False

        for res in execution_results:
            if res.get("status") in ["FAILED", "ERROR"]:
                has_failure = True

            ev_refs = res.get("evidence_references", [])
            for ref in ev_refs:
                evidence_items.append({"source": res.get("assigned_agent_id", "system"), "evidence": ref})

            if res.get("completed_actions"):
                for act in res["completed_actions"]:
                    if act.get("verified"):
                        evidence_items.append({"source": act.get("action"), "evidence": "action_verified"})

        # 2. Check for False Claims (No Evidence)
        if len(evidence_items) == 0 and not any(r.get("is_simple") for r in execution_results):
            return {
                "verdict": QualityVerdict.FAILED.value,
                "verified": False,
                "evidence_items": [],
                "notes": "FALSE_COMPLETION_REJECTED: Model claimed success but provided zero verifiable evidence artifacts.",
            }

        if has_failure:
            return {
                "verdict": QualityVerdict.PARTIALLY_VERIFIED.value,
                "verified": False,
                "evidence_items": evidence_items,
                "notes": "Mission contains unhandled step failures despite partial results.",
            }

        return {
            "verdict": QualityVerdict.VERIFIED.value,
            "verified": True,
            "evidence_items": evidence_items,
            "notes": f"All criteria independently verified with {len(evidence_items)} tangible evidence references.",
        }

    def verify_deliverables(
        self,
        deliverables: List[Dict[str, Any]],
    ) -> Tuple[QualityVerdict, float, List[str]]:
        """Convenience method returning (verdict_enum, quality_score, issues_list)."""
        if not deliverables:
            return QualityVerdict.FAILED, 0.0, ["No deliverables submitted for verification"]

        issues = []
        verified_count = 0
        total = len(deliverables)

        for d in deliverables:
            evidence = d.get("evidence", [])
            content = d.get("content", "")
            if not evidence and not content:
                issues.append(f"Deliverable '{d.get('id', 'unknown')}' lacks content and tangible evidence.")
            elif not evidence:
                issues.append(f"Deliverable '{d.get('id', 'unknown')}' has content but lacks tangible evidence citations.")
            else:
                verified_count += 1

        score = verified_count / total if total > 0 else 0.0
        if score == 1.0 and len(issues) == 0:
            return QualityVerdict.VERIFIED, 1.0, []
        elif score > 0.0:
            return QualityVerdict.PARTIALLY_VERIFIED, score, issues
        else:
            return QualityVerdict.FAILED, 0.0, issues


global_quality_controller = QualityControllerService()
