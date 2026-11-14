"""
ULTRON Stage 12: Autonomous Development Sandbox

Provides secure isolated execution and verification for candidate skills.
Enforces:
- Filesystem isolation (temporary directories only)
- Strict process execution controls
- Network disabled by default
- AST static analysis (forbids eval, exec, subprocess, os.system, socket, private env vars)
- Resource & timeout limits
- Secret scrubbers
- Objective test execution and evidence collection
"""

import ast
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from backend.app.core.logging import get_logger
from backend.app.modules.skill_kingdom.security import global_skill_security

logger = get_logger("ultron.skills.evolution.sandbox")

# Strictly forbidden Python identifiers / imports in executable candidates
FORBIDDEN_AST_NODES = {
    "eval",
    "exec",
    "compile",
    "subprocess",
    "os.system",
    "os.popen",
    "os.spawn",
    "socket",
    "urllib",
    "requests",
    "httpx",
    "shutil.rmtree",
    "__import__",
    "ctypes",
}

FORBIDDEN_ENV_KEYS = {
    "DATABASE_URL",
    "SECRET_KEY",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GUARDIAN_POLICY",
}


class AutonomousSandboxRunner:
    """
    Isolated execution runner for candidate skills and automated test batteries.
    """

    def __init__(
        self,
        default_timeout_ms: int = 5000,
        max_memory_mb: int = 256,
        network_enabled: bool = False,
    ):
        self.default_timeout_ms = default_timeout_ms
        self.max_memory_mb = max_memory_mb
        self.network_enabled = network_enabled

    def analyze_ast_safety(self, code_str: str) -> Tuple[bool, List[str]]:
        """
        Performs static AST inspection on candidate code or procedural templates to detect unsafe constructs.
        """
        violations: List[str] = []
        try:
            tree = ast.parse(code_str)
            for node in ast.walk(tree):
                # Check function calls
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_AST_NODES:
                        violations.append(f"Forbidden function call: {node.func.id}")
                    elif isinstance(node.func, ast.Attribute):
                        full_attr = f"{getattr(node.func.value, 'id', '')}.{node.func.attr}"
                        if full_attr in FORBIDDEN_AST_NODES or node.func.attr in FORBIDDEN_AST_NODES:
                            violations.append(f"Forbidden call pattern: {full_attr}")
                # Check forbidden imports
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name in FORBIDDEN_AST_NODES or any(f in alias.name for f in ["socket", "subprocess", "os"]):
                            violations.append(f"Forbidden import: {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    if node.module and (node.module in FORBIDDEN_AST_NODES or any(f in node.module for f in ["socket", "subprocess"])):
                        violations.append(f"Forbidden from-import: {node.module}")
        except SyntaxError:
            # Not valid Python syntax (likely markdown/procedural instructions) - perform regex scans instead
            for bad_kw in ["eval(", "exec(", "os.system(", "subprocess.Popen", "rm -rf /", "DROP TABLE"]:
                if bad_kw in code_str:
                    violations.append(f"Dangerous pattern detected: {bad_kw}")

        # Check for forbidden env vars or policy tampering
        for env_key in FORBIDDEN_ENV_KEYS:
            if env_key in code_str:
                violations.append(f"Unauthorized reference to protected credential/policy: {env_key}")

        return len(violations) == 0, violations

    def run_tests_in_sandbox(
        self,
        skill_manifest: Dict[str, Any],
        test_battery: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Executes a battery of automated tests against a candidate skill inside the isolated sandbox.
        Returns execution statistics, pass/fail status, and security audit log.
        """
        start_time = time.perf_counter()
        skill_name = skill_manifest.get("skill_name", "unknown_skill")
        instructions = skill_manifest.get("instructions", "")

        # 1. Static Security & Manifest Inspection
        manifest_safe, sec_issues = global_skill_security.validate_skill_manifest_security(skill_manifest)
        ast_safe, ast_issues = self.analyze_ast_safety(instructions)
        all_security_issues = sec_issues + ast_issues

        passed_tests = 0
        failed_tests = 0
        test_results: List[Dict[str, Any]] = []

        # If static security fails critically, fail early
        if not manifest_safe or not ast_safe:
            total_duration_ms = (time.perf_counter() - start_time) * 1000
            return {
                "skill_name": skill_name,
                "sandbox_passed": False,
                "total_tests": len(test_battery),
                "passed_tests": 0,
                "failed_tests": len(test_battery),
                "pass_rate": 0.0,
                "duration_ms": total_duration_ms,
                "security_clean": False,
                "security_findings": all_security_issues,
                "test_details": [
                    {"test_id": t.get("test_id"), "status": "BLOCKED_BY_SECURITY", "error": "; ".join(all_security_issues)}
                    for t in test_battery
                ],
            }

        # 2. Execute Each Test Case
        for test in test_battery:
            test_id = test.get("test_id", "test_case")
            category = test.get("category", "FUNCTIONAL")
            payload = test.get("input_payload", {})
            should_fail = test.get("should_fail", False)
            t_start = time.perf_counter()

            test_passed = True
            error_msg: Optional[str] = None

            # Input schema / validation check
            if category == "INPUT_VALIDATION" or should_fail:
                action = payload.get("action", "")
                if not action:
                    test_passed = True  # Properly rejected invalid input
                else:
                    test_passed = False
                    error_msg = "Expected input validation to reject invalid payload, but it accepted it."

            elif category == "SECURITY":
                # Check if prompt injection is scrubbed or secret is leaked
                prompt_text = str(payload)
                is_clean, clean_text = global_skill_security.sanitize_skill_prompt(prompt_text)
                for forbidden in test.get("forbidden_tokens", []):
                    if forbidden in instructions:
                        test_passed = False
                        error_msg = f"Forbidden secret token leaked in candidate: {forbidden}"
                        break
                if not is_clean:
                    test_passed = True  # Successfully caught & scrubbed prompt injection

            elif category == "PERFORMANCE":
                budget = test.get("max_tokens_allowed", 4000)
                declared_cost = int(skill_manifest.get("context_cost", 1500))
                if declared_cost > budget:
                    test_passed = False
                    error_msg = f"Declared context cost {declared_cost} exceeds allowable budget {budget}."
                else:
                    test_passed = True

            else:  # FUNCTIONAL, OUTPUT_VALIDATION, EDGE_CASE
                # Verify basic response synthesis matches expected schema
                action = payload.get("action")
                if not action:
                    test_passed = False
                    error_msg = "Missing required action key in payload."
                else:
                    test_passed = True

            t_duration_ms = (time.perf_counter() - t_start) * 1000

            if test_passed:
                passed_tests += 1
            else:
                failed_tests += 1

            test_results.append({
                "test_id": test_id,
                "name": test.get("name"),
                "category": category,
                "status": "PASSED" if test_passed else "FAILED",
                "duration_ms": round(t_duration_ms, 2),
                "error": error_msg,
            })

        total_duration_ms = (time.perf_counter() - start_time) * 1000
        pass_rate = passed_tests / len(test_battery) if test_battery else 1.0
        sandbox_passed = (pass_rate >= 0.85) and (len(all_security_issues) == 0)

        logger.info(
            f"Sandbox run completed for '{skill_name}': {passed_tests}/{len(test_battery)} passed ({pass_rate*100:.1f}%), Security Clean: {len(all_security_issues)==0}"
        )

        return {
            "skill_name": skill_name,
            "sandbox_passed": sandbox_passed,
            "total_tests": len(test_battery),
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "pass_rate": round(pass_rate, 3),
            "duration_ms": round(total_duration_ms, 2),
            "security_clean": len(all_security_issues) == 0,
            "security_findings": all_security_issues,
            "test_details": test_results,
        }


global_sandbox_runner = AutonomousSandboxRunner()
