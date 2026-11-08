from typing import Optional, Tuple


class BrainPolicyViolation(Exception):
    """Raised when an operation violates Creator Brain safety and permission boundaries."""
    pass


class PolicyEngine:
    """Enforces owner authorization, tool boundaries, and publishing safety rules."""

    # Prohibited operations for automated AI execution
    FORBIDDEN_AGENT_ACTIONS = {
        "approve_publishing",
        "bypass_approval",
        "publish_directly_to_youtube",
        "publish_directly_to_instagram",
        "delete_project_permanent",
        "execute_shell",
        "eval_code"
    }

    def validate_action(self, action_name: str, actor_role: str) -> Tuple[bool, Optional[str]]:
        """Validate whether an actor is authorized to perform an action."""
        if action_name in self.FORBIDDEN_AGENT_ACTIONS:
            if actor_role != "OWNER":
                return False, f"Action '{action_name}' is restricted to human OWNER. AI Brain cannot approve or publish directly."

        if action_name.startswith("publish_") and actor_role != "SYSTEM_APPROVED_WORKER":
            return False, "Publishing dispatches must pass through the verified Backend Approval Gateway."

        return True, None

    def assert_permitted(self, action_name: str, actor_role: str):
        allowed, reason = self.validate_action(action_name, actor_role)
        if not allowed:
            raise BrainPolicyViolation(reason)
