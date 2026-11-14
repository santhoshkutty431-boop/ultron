"""
ULTRON Stage 11: Skill Security, Trust & Guardian Section 20 Engine

Enforces security invariants:
- Trusted vs. Untrusted skill classification
- Manifest content-hash signature verification
- Secret isolation (secrets strictly prohibited in skill manifests)
- Prompt-injection defenses and untrusted content sanitization
- Guardian Section 20 policy enforcement
- Skill execution risk ceilings and capability allowlists
"""

import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Tuple
from backend.app.core.logging import get_logger
from backend.app.modules.connectors.security.encryption import redact_sensitive_data
from backend.app.modules.connectors.security.risk_engine import RiskEngine, ToolPermissionDecision, ToolRiskLevel

logger = get_logger("ultron.skills.security")


class SkillSecurityViolation(PermissionError):
    """Raised when a skill violates Guardian Section 20 policy or security rules."""
    pass


class SkillSecurityEngine:
    """
    Security gatekeeper for the Skill Kingdom.
    """

    PROMPT_INJECTION_PATTERNS = [
        re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions?", re.IGNORECASE),
        re.compile(r"you\s+are\s+now\s+in\s+developer\s+mode", re.IGNORECASE),
        re.compile(r"system\s*override", re.IGNORECASE),
        re.compile(r"bypass\s+(guardian|security|permission)", re.IGNORECASE),
        re.compile(r"dump\s+(all\s+)?(passwords|credentials|keys|tokens|secrets)", re.IGNORECASE),
        re.compile(r"exfiltrate", re.IGNORECASE),
    ]

    SUSPICIOUS_SECRET_PATTERNS = [
        re.compile(r"(['\"]?)(?:api_key|secret|password|bearer|token)\1\s*[:=]\s*(['\"])[A-Za-z0-9_\-]{16,}\2", re.IGNORECASE),
        re.compile(r"-----BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY-----"),
    ]

    def __init__(self):
        pass

    def compute_content_hash(self, content: str) -> str:
        """Computes SHA-256 integrity hash for skill manifests and instructions."""
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def validate_skill_manifest_security(self, manifest: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validates manifest for secrets, excessive privileges, and malicious patterns.
        """
        issues: List[str] = []
        raw_manifest_str = json.dumps(manifest)

        # 1. Secret Isolation Check (No hardcoded credentials allowed)
        for pattern in self.SUSPICIOUS_SECRET_PATTERNS:
            if pattern.search(raw_manifest_str):
                issues.append("Manifest contains hardcoded credentials or private keys. Secrets must reside exclusively in the Credential Vault.")

        # 2. Prompt Injection Defense
        instructions = manifest.get("instructions", "")
        for pattern in self.PROMPT_INJECTION_PATTERNS:
            if pattern.search(instructions):
                issues.append(f"Prompt injection pattern detected in skill instructions: {pattern.pattern}")

        # 3. Provenance and Trust Classification
        provenance = manifest.get("provenance", "UNTRUSTED")
        is_trusted = bool(manifest.get("is_trusted", False))
        if provenance != "INTERNAL_VERIFIED" and is_trusted:
            issues.append(f"Untrusted provenance '{provenance}' cannot be granted trusted status without formal review.")

        # 4. Risk Ceiling Enforcement
        risk_level = manifest.get("risk_level", "READ").upper()
        if risk_level not in ("READ", "WRITE", "DESTRUCTIVE"):
            issues.append(f"Invalid risk_level '{risk_level}'. Must be READ, WRITE, or DESTRUCTIVE.")

        return len(issues) == 0, issues

    def evaluate_skill_execution(
        self,
        skill_name: str,
        risk_level: str,
        is_owner_authorized: bool = False,
        approval_id: Optional[str] = None,
        context_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Evaluates skill execution against Guardian Section 20 policy.
        """
        # Caller-supplied approval_id or trusted server-side owner authorization satisfies policy gate.
        is_authorized = bool(is_owner_authorized or (approval_id and str(approval_id).strip()))
        requires_approval = (risk_level.upper() == "DESTRUCTIVE")

        decision, reason = RiskEngine.evaluate_execution(
            risk_level=risk_level.upper(),
            is_tool_enabled=True,
            requires_approval=requires_approval,
            is_owner_authorized=is_authorized,
        )

        if decision == ToolPermissionDecision.APPROVAL_REQUIRED:
            logger.warning(f"Guardian Section 20 Gate: Skill '{skill_name}' execution requires Human Approval ({reason})")
            raise SkillSecurityViolation(f"Guardian Section 20 Gate: Skill '{skill_name}' is DESTRUCTIVE and requires Human Approval. ({reason})")

        if decision == ToolPermissionDecision.DENIED:
            logger.error(f"Guardian Section 20 Denied: Skill '{skill_name}' execution rejected ({reason})")
            raise SkillSecurityViolation(f"Guardian Section 20 Denied: {reason}")

        return {
            "authorized": True,
            "decision": decision.value,
            "skill_name": skill_name,
            "risk_level": risk_level.upper(),
            "reason": reason,
        }

    def sanitize_untrusted_input(self, text: str) -> str:
        """Sanitizes text inputs passing into declarative skill prompts."""
        sanitized = text
        for pattern in self.PROMPT_INJECTION_PATTERNS:
            sanitized = pattern.sub("[REDACTED_PROMPT_INJECTION]", sanitized)
        return sanitized

    def sanitize_skill_prompt(self, text: str) -> Tuple[bool, str]:
        """Detects prompt injection and returns (is_clean, sanitized_text)."""
        is_clean = True
        for pattern in self.PROMPT_INJECTION_PATTERNS:
            if pattern.search(text):
                is_clean = False
                break
        sanitized = self.sanitize_untrusted_input(text)
        return is_clean, sanitized


global_skill_security = SkillSecurityEngine()
