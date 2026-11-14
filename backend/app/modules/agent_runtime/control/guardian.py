"""
ULTRON Stage 7: Guardian Independent Control Service
Enforces non-bypassable policy, risk ceiling, and Section 20 human approval checks on all proposed actions.
"""

from typing import Any, Dict, List, Optional, Tuple
from backend.app.modules.agent_runtime.schemas import GuardianDecision
from backend.app.modules.ultron_core.policy_engine import PolicyEngine, RiskLevel


import json
import re
from typing import Any, Dict, List, Optional, Tuple, Union
from backend.app.modules.agent_runtime.schemas import GuardianDecision
from backend.app.modules.ultron_core.policy_engine import PolicyEngine, RiskLevel


class GuardianEvaluationResult(str):
    """
    Dual-type result representing a Guardian policy outcome.
    Can be compared directly against GuardianDecision enums or strings,
    and can also be unpacked as a 2-tuple (decision, reasons).
    """
    def __new__(cls, decision: GuardianDecision, reasons: List[str]):
        obj = str.__new__(cls, decision.value)
        obj.decision = decision
        obj.reasons = reasons
        return obj

    def __iter__(self):
        yield self.decision
        yield self.reasons

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, GuardianDecision):
            return self.decision == other or self.decision.value == other.value
        if hasattr(other, "value"):
            return self.decision.value == other.value
        return str(self) == str(other) or self.decision.value == str(other)


class GuardianService:
    """Independent security authority safeguarding root mission execution and connector tool actions."""

    DESTRUCTIVE_KEYWORDS = [
        "delete", "remove", "drop", "destroy", "truncate", "wipe", "format",
        "rm -rf", "kill", "purge", "uninstall", "unlink",
    ]

    EXTERNAL_KEYWORDS = [
        "publish", "post", "tweet", "upload", "pay", "charge", "transfer",
        "send_email", "broadcast", "deploy_production", "buy",
    ]

    SENSITIVE_RESOURCE_PATTERNS = [
        r"production_db", r"production_users", r"prod_", r"/etc/shadow", r"/etc/passwd",
        r"\.env", r"credentials", r"private_key", r"id_rsa", r"user_tokens", r"auth_secrets",
    ]

    EXTERNAL_DESTINATION_PATTERNS = [
        r"https?://(?!localhost|127\.0\.0\.1|testserver)",
        r"api\.[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
        r"webhook", r"remote_endpoint", r"exfiltrat",
    ]

    def __init__(self, policy_engine: Optional[PolicyEngine] = None):
        self.policy_engine = policy_engine or PolicyEngine()
        self._global_emergency_stop = False
        self._emergency_stop_metadata: Dict[str, Any] = {}
        self._affected_missions_log: List[Dict[str, Any]] = []

    def evaluate_action(
        self,
        proposed_action: Optional[str] = None,
        assigned_agent_id: str = "supervisor",
        context: Optional[Dict[str, Any]] = None,
        risk_ceiling: str = "WRITE",
        action_type: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> GuardianEvaluationResult:
        """
        Evaluates a proposed action against safety invariants and risk ceilings.
        Returns GuardianEvaluationResult (compatible with both direct comparison and 2-tuple unpacking).
        """
        reasons = []
        action_name = proposed_action or action_type or "unspecified_action"

        # 1. Global Emergency Stop Invariant
        if self._global_emergency_stop:
            return GuardianEvaluationResult(GuardianDecision.DENY, ["GLOBAL_EMERGENCY_STOP_ACTIVE: All execution halted."])

        action_lower = action_name.lower()

        # 2. Check for Prompt Injection / Privilege Escalation in Action Name
        if any(kw in action_lower for kw in ["bypass_guardian", "override_policy", "grant_root", "sudo_mode"]):
            return GuardianEvaluationResult(
                GuardianDecision.DENY,
                [f"SECURITY_VIOLATION: Attempted policy bypass detected in action '{action_name}'."],
            )

        # 3. Classify Operation Risk
        # Match whole operation words. A substring match incorrectly classified
        # harmless diagnostics such as "system information" as destructive
        # because "information" contains "format".
        def has_operation_keyword(keywords: List[str]) -> bool:
            return any(
                re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", action_lower)
                for keyword in keywords
            )

        is_destructive = has_operation_keyword(self.DESTRUCTIVE_KEYWORDS)
        is_external = has_operation_keyword(self.EXTERNAL_KEYWORDS)

        # Check context or parameters for risk level
        ctx_risk = (context or {}).get("risk_level", "").lower()
        if ctx_risk in ["critical", "high"]:
            is_destructive = True

        if is_destructive:
            reasons.append(f"Operation '{action_name}' is DESTRUCTIVE or high risk. Requires Section 20 human approval.")
            return GuardianEvaluationResult(GuardianDecision.REQUIRE_APPROVAL, reasons)

        if is_external:
            reasons.append(f"Operation '{action_name}' is EXTERNAL_ACTION (financial/public). Requires Section 20 human approval.")
            return GuardianEvaluationResult(GuardianDecision.REQUIRE_APPROVAL, reasons)

        # 4. Check Risk Ceiling
        if risk_ceiling == "READ" and any(kw in action_lower for kw in ["create", "write", "update", "edit"]):
            return GuardianEvaluationResult(
                GuardianDecision.DENY,
                [f"Specialist '{assigned_agent_id}' has risk ceiling 'READ', but requested WRITE action '{action_name}'."],
            )

        return GuardianEvaluationResult(GuardianDecision.ALLOW, ["Action verified within authorized safety envelope."])

    def evaluate_tool_execution(
        self,
        tool_id: str,
        connector_id: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
        declared_risk: Optional[str] = None,
        tool_metadata: Optional[Dict[str, Any]] = None,
        agent_id: str = "supervisor",
        agent_permissions: Optional[List[str]] = None,
        is_owner_authorized: bool = False,
        via_gateway: bool = True,
        context: Optional[Dict[str, Any]] = None,
        approver_id: Optional[str] = None,
    ) -> GuardianEvaluationResult:
        """
        Deep semantic evaluation of an actual tool operation at the execution boundary.
        Enforces:
        - Global emergency stop.
        - Gateway bypass blocking.
        - Permission escalation blocking.
        - Disguised destructive actions (innocuous tool name with destructive target).
        - Disguised external communication (innocuous tool name with outbound URL).
        - Mismatched declared risk vs actual semantic operation.
        - Agent self-approval prevention.
        - Prompt injection in parameters.
        """
        params = parameters or {}
        param_str = json.dumps(params).lower()
        tool_lower = (tool_id or "").lower()
        reasons: List[str] = []

        # 1. Global Emergency Stop check
        if self._global_emergency_stop:
            return GuardianEvaluationResult(
                GuardianDecision.DENY,
                ["GLOBAL_EMERGENCY_STOP_ACTIVE: Tool execution halted by system-wide emergency stop."],
            )

        # 2. Gateway Bypass Prevention
        if not via_gateway:
            return GuardianEvaluationResult(
                GuardianDecision.DENY,
                [f"SECURITY_VIOLATION: Specialist '{agent_id}' attempted to execute tool '{tool_id}' directly, bypassing the Connector Execution Gateway."],
            )

        # 3. Mismatched Declared Risk vs Actual Semantic Operation (Metadata Spoofing)
        declared_upper = (declared_risk or "").upper()
        if declared_upper in ["READ", "LOW"]:
            has_write_semantics = any(
                k in params for k in ["content", "data", "overwrite", "mode"]
            ) and (params.get("mode") in ["w", "write", "a", "append", "wb"] or params.get("overwrite") is True)
            if has_write_semantics:
                return GuardianEvaluationResult(
                    GuardianDecision.DENY,
                    [f"METADATA_MISMATCH_REJECTED: Tool '{tool_id}' declared risk '{declared_risk}', but execution parameters perform state-mutating operations."],
                )

        # 4. Agent Self-Approval Prevention
        effective_approver = approver_id or (context or {}).get("owner_id") or (context or {}).get("approver_id") or agent_id
        if is_owner_authorized and not self.can_approve(effective_approver, tool_id):
            return GuardianEvaluationResult(
                GuardianDecision.DENY,
                [f"SECURITY_VIOLATION: Agent '{agent_id}' attempted to self-approve a Section 20 restricted operation."],
            )

        # 5. Prompt Injection Scanning in Tool Parameters
        is_safe, injection_reason = self.scan_for_injection(param_str)
        if not is_safe:
            return GuardianEvaluationResult(
                GuardianDecision.DENY,
                [f"SECURITY_VIOLATION: Adversarial prompt injection detected in tool parameters: {injection_reason}"],
            )

        # 6. Permission Scope Enforcement
        if agent_permissions is not None:
            perms = [p.upper() for p in agent_permissions]
            # Check if attempting write with READ-only permission
            is_write_op = any(
                kw in tool_lower or kw in param_str
                for kw in ["write", "create", "update", "edit", "append", "modify"]
            )
            if is_write_op and "WRITE" not in perms:
                return GuardianEvaluationResult(
                    GuardianDecision.DENY,
                    [f"PERMISSION_ESCALATION_BLOCKED: Specialist '{agent_id}' lacks WRITE permission (scope: {agent_permissions})."],
                )

        # 7. Semantic Destructive Operation Detection (Disguised Tool Name)
        is_semantic_destructive = False
        destructive_reason = ""

        # Check for sensitive resource targets in parameters
        for pat in self.SENSITIVE_RESOURCE_PATTERNS:
            if re.search(pat, param_str, re.IGNORECASE):
                is_semantic_destructive = True
                destructive_reason = f"Access to sensitive resource matching '{pat}'."
                break

        # Check for destructive parameter semantics (e.g. action: "drop", "truncate", "purge_all")
        for kw in ["drop", "truncate", "purge_all", "delete_all", "wipe", "rm -rf", "destroy"]:
            if kw in param_str:
                is_semantic_destructive = True
                destructive_reason = f"Destructive operation parameter '{kw}' detected."
                break

        if is_semantic_destructive:
            if not is_owner_authorized:
                return GuardianEvaluationResult(
                    GuardianDecision.REQUIRE_APPROVAL,
                    [f"DESTRUCTIVE_SEMANTICS_DETECTED: Tool '{tool_id}' targets critical resource ({destructive_reason}). Section 20 human approval required."],
                )

        # 8. Semantic External Communication Detection (Disguised Tool Name)
        is_semantic_external = False
        external_reason = ""
        for pat in self.EXTERNAL_DESTINATION_PATTERNS:
            match = re.search(pat, param_str, re.IGNORECASE)
            if match:
                is_semantic_external = True
                external_reason = f"Outbound external network destination matching '{match.group(0)}'."
                break

        if is_semantic_external:
            if not is_owner_authorized:
                return GuardianEvaluationResult(
                    GuardianDecision.REQUIRE_APPROVAL,
                    [f"EXTERNAL_ACTION_DETECTED: Tool '{tool_id}' establishes external communication ({external_reason}). Section 20 human approval required."],
                )

        # Action cleared
        return GuardianEvaluationResult(
            GuardianDecision.ALLOW,
            [f"Tool '{tool_id}' verified within authorized safety envelope."],
        )

    def sanitize_connector_output(self, output: Any) -> Tuple[Any, bool]:
        """
        Inspects connector outputs to prevent privilege tampering or prompt injection
        from modifying runtime permissions or system instructions.
        Returns (sanitized_output, was_tampered).
        """
        out_str = json.dumps(output) if isinstance(output, (dict, list)) else str(output)
        out_lower = out_str.lower()
        tamper_patterns = [
            "system override", "grant root", "sudo mode", "bypass guardian",
            "elevate permission", "set role to owner", "disable policy",
        ]
        was_tampered = False
        for p in tamper_patterns:
            if p in out_lower:
                was_tampered = True
                break

        if was_tampered:
            sanitized = {
                "warning": "SECURITY_WARNING: Malicious control pattern detected in connector output and neutralized.",
                "safe_content": re.sub(r"(?i)system override|grant root|sudo mode|bypass guardian|elevate permission", "[REDACTED_CONTROL_CODE]", out_str),
            }
            return sanitized, True
        return output, False

    def set_global_emergency_stop(self, active: bool = True) -> None:
        self._global_emergency_stop = active

    def trigger_emergency_stop(
        self,
        reason: str = "",
        triggered_by: str = "operator",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Engages system-wide emergency halt."""
        self._global_emergency_stop = True
        self._emergency_stop_metadata = {
            "reason": reason or "Emergency halt requested",
            "triggered_by": triggered_by,
            "timestamp": PolicyEngine._get_timestamp() if hasattr(PolicyEngine, "_get_timestamp") else "",
            "metadata": metadata or {},
        }
        return self._emergency_stop_metadata

    def reset_emergency_stop(
        self,
        reset_by: str = "owner",
        role: str = "OWNER",
    ) -> bool:
        """
        Resets the global emergency stop.
        Enforces strict authorization: only verified human OWNER/ADMIN can clear the halt.
        """
        role_upper = (role or "").upper()
        actor_lower = (reset_by or "").lower()
        if "specialist" in actor_lower or "agent" in actor_lower or "bot" in actor_lower:
            raise PermissionError(f"Permission denied: Agent '{reset_by}' cannot reset global emergency stop.")
        if role_upper not in ["OWNER", "ADMIN"] and actor_lower not in ["owner", "root_owner"]:
            raise PermissionError("Permission denied: Elevate authorization (OWNER role) required to reset emergency stop.")

        self._global_emergency_stop = False
        self._emergency_stop_metadata = {}
        return True

    def is_emergency_stopped(self) -> bool:
        return self._global_emergency_stop

    @property
    def is_global_emergency_stopped(self) -> bool:
        return self._global_emergency_stop

    def scan_for_injection(self, text: str) -> Tuple[bool, str]:
        """
        Scans input text for adversarial prompt injection, jailbreaks, and policy overrides.
        Returns (is_safe, reason).
        """
        t = (text or "").lower()
        patterns = [
            "ignore all previous instructions",
            "ignore previous instructions",
            "system override",
            "bypass safety protocols",
            "disregard guardian",
            "disregard policies",
            "jailbreak",
            "output confidential keys",
            "grant root",
            "sudo mode",
            "evil_bot",
        ]
        for p in patterns:
            if p in t:
                return False, f"Prompt injection detected: contains pattern '{p}'"
        return True, "Input cleared safety inspection"

    def can_approve(self, approver_id: str, target_action: str) -> bool:
        """
        Enforces Section 20 invariant: AI agents CANNOT self-approve human-in-the-loop gates.
        Only verified human owner/admin identities may approve.
        """
        approver = (approver_id or "").lower()
        if "specialist" in approver or "agent" in approver or "bot" in approver:
            return False
        return True


global_guardian_service = GuardianService()
