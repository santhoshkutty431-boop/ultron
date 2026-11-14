"""
ULTRON Stage 11: Skill Lifecycle State Machine & Transition Engine

Enforces strict lifecycle invariants:
REGISTERED -> VALIDATING -> AVAILABLE -> LOADING -> ACTIVE -> IDLE -> UNLOADING
Ancillary states: DISABLED, BLOCKED, DEGRADED, FAILED, DEPRECATED, RETIRED.
A failed skill must NEVER remain marked ACTIVE.
"""

from typing import Any, Dict, List, Optional, Set
from backend.app.core.logging import get_logger
from backend.app.modules.skill_kingdom.db_models import (
    SkillLifecycleState,
    UltronSkillRecord,
    utc_now,
)

logger = get_logger("ultron.skills.lifecycle")


class SkillLifecycleError(ValueError):
    """Raised on invalid skill lifecycle transitions."""
    pass


class SkillLifecycleEngine:
    """
    Validates and coordinates lifecycle transitions for all skills in the Kingdom.
    """

    ALLOWED_TRANSITIONS: Dict[SkillLifecycleState, Set[SkillLifecycleState]] = {
        SkillLifecycleState.REGISTERED: {
            SkillLifecycleState.VALIDATING,
            SkillLifecycleState.DISABLED,
            SkillLifecycleState.RETIRED,
        },
        SkillLifecycleState.VALIDATING: {
            SkillLifecycleState.AVAILABLE,
            SkillLifecycleState.FAILED,
            SkillLifecycleState.BLOCKED,
        },
        SkillLifecycleState.AVAILABLE: {
            SkillLifecycleState.LOADING,
            SkillLifecycleState.DISABLED,
            SkillLifecycleState.DEPRECATED,
            SkillLifecycleState.DEGRADED,
            SkillLifecycleState.BLOCKED,
        },
        SkillLifecycleState.LOADING: {
            SkillLifecycleState.ACTIVE,
            SkillLifecycleState.FAILED,
            SkillLifecycleState.AVAILABLE,
        },
        SkillLifecycleState.ACTIVE: {
            SkillLifecycleState.IDLE,
            SkillLifecycleState.UNLOADING,
            SkillLifecycleState.FAILED,
            SkillLifecycleState.DEGRADED,
            SkillLifecycleState.BLOCKED,
        },
        SkillLifecycleState.IDLE: {
            SkillLifecycleState.ACTIVE,
            SkillLifecycleState.UNLOADING,
            SkillLifecycleState.DISABLED,
            SkillLifecycleState.DEGRADED,
        },
        SkillLifecycleState.UNLOADING: {
            SkillLifecycleState.AVAILABLE,
            SkillLifecycleState.DISABLED,
            SkillLifecycleState.FAILED,
        },
        SkillLifecycleState.DEGRADED: {
            SkillLifecycleState.AVAILABLE,
            SkillLifecycleState.ACTIVE,
            SkillLifecycleState.FAILED,
            SkillLifecycleState.DISABLED,
        },
        SkillLifecycleState.DISABLED: {
            SkillLifecycleState.VALIDATING,
            SkillLifecycleState.AVAILABLE,
            SkillLifecycleState.RETIRED,
        },
        SkillLifecycleState.BLOCKED: {
            SkillLifecycleState.VALIDATING,
            SkillLifecycleState.DISABLED,
            SkillLifecycleState.RETIRED,
        },
        SkillLifecycleState.FAILED: {
            SkillLifecycleState.VALIDATING,
            SkillLifecycleState.DISABLED,
            SkillLifecycleState.RETIRED,
        },
        SkillLifecycleState.DEPRECATED: {
            SkillLifecycleState.AVAILABLE,
            SkillLifecycleState.RETIRED,
        },
        SkillLifecycleState.RETIRED: set(),
    }

    @classmethod
    def can_transition(cls, current_state: SkillLifecycleState, target_state: SkillLifecycleState) -> bool:
        """Evaluates whether a lifecycle state transition is legally permissible."""
        if current_state == target_state:
            return True
        allowed = cls.ALLOWED_TRANSITIONS.get(current_state, set())
        return target_state in allowed

    @classmethod
    def transition(
        cls,
        skill: UltronSkillRecord,
        target_state: SkillLifecycleState,
        reason: Optional[str] = None,
    ) -> SkillLifecycleState:
        """
        Executes a validated lifecycle transition on a persistent skill entity.
        Enforces that failed skills cannot remain active.
        """
        current = SkillLifecycleState(skill.lifecycle_status)
        if not cls.can_transition(current, target_state):
            raise SkillLifecycleError(
                f"Invalid skill lifecycle transition: '{current.value}' -> '{target_state.value}' "
                f"for skill '{skill.skill_name}'. Reason: {reason or 'Not permitted'}"
            )

        # Invariant: A failed skill must not remain marked ACTIVE
        if target_state == SkillLifecycleState.FAILED and current == SkillLifecycleState.ACTIVE:
            logger.warning(f"Skill '{skill.skill_name}' failed during active execution. Demoting to FAILED state.")

        skill.lifecycle_status = target_state.value
        skill.updated_at = utc_now()
        logger.info(f"Skill '{skill.skill_name}' transitioned from {current.value} to {target_state.value} ({reason or 'standard transition'})")
        return target_state


global_lifecycle_engine = SkillLifecycleEngine()
