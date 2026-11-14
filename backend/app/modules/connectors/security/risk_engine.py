from enum import Enum
from typing import Optional, Tuple


class ToolRiskLevel(str, Enum):
    READ = "READ"                          # Read-only query, inspect, fetch
    WRITE = "WRITE"                        # Create/modify draft or local record
    DESTRUCTIVE = "DESTRUCTIVE"            # Delete record, wipe state, revoke
    EXTERNAL_ACTION = "EXTERNAL_ACTION"    # Publish publicly, transfer funds, send external comms


class ToolPermissionDecision(str, Enum):
    ALLOWED = "ALLOWED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    DENIED = "DENIED"


class RiskEngine:
    """
    Evaluates tool risk classifications against connector policies
    and human-in-the-loop governance invariants.
    """

    @staticmethod
    def classify_tool(tool_name: str, description: str = "", method: str = "") -> ToolRiskLevel:
        """Heuristically infers risk level if not explicitly defined."""
        name_lower = tool_name.lower()
        desc_lower = description.lower()
        method_upper = method.upper()

        if any(w in name_lower or w in desc_lower for w in ["delete", "remove", "drop", "wipe", "destroy", "purge"]):
            return ToolRiskLevel.DESTRUCTIVE
        
        if any(w in name_lower or w in desc_lower for w in ["publish", "upload_post", "send_email", "charge", "pay", "broadcast", "tweet", "post"]):
            return ToolRiskLevel.EXTERNAL_ACTION

        if method_upper in {"POST", "PUT", "PATCH"} or any(w in name_lower for w in ["create", "update", "set", "write", "generate", "add"]):
            return ToolRiskLevel.WRITE

        return ToolRiskLevel.READ

    @staticmethod
    def evaluate_execution(
        risk_level: str,
        is_tool_enabled: bool,
        requires_approval: bool,
        is_owner_authorized: bool = False
    ) -> Tuple[ToolPermissionDecision, str]:
        """
        Determines whether tool execution is permitted immediately,
        blocked, or requires human-in-the-loop approval.
        """
        if not is_tool_enabled:
            return ToolPermissionDecision.DENIED, "Tool is explicitly disabled in the Connectors Hub."

        # If user explicitly marked this tool as requiring approval
        if requires_approval and not is_owner_authorized:
            return ToolPermissionDecision.APPROVAL_REQUIRED, "Tool policy requires explicit owner approval."

        # Hard Section 20 invariant: DESTRUCTIVE and EXTERNAL_ACTION require authorization
        if risk_level in {ToolRiskLevel.DESTRUCTIVE.value, ToolRiskLevel.EXTERNAL_ACTION.value}:
            if not is_owner_authorized:
                return (
                    ToolPermissionDecision.APPROVAL_REQUIRED,
                    f"Execution of '{risk_level}' operations requires explicit owner approval."
                )

        return ToolPermissionDecision.ALLOWED, "Tool execution permitted."
