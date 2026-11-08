"""
CREATOR OS — Circuit Breakers & API Fault Tolerance (Stage 8)
Protects the platform against cascading failures from external API outages
(YouTube Data API, Meta Graph API, OpenAI, Anthropic, Gemini, Groq).
Maintains states: CLOSED, OPEN, HALF_OPEN.
"""

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, Optional, TypeVar

from backend.app.core.logging import get_logger

logger = get_logger("creator_os.reliability.circuit_breaker")

T = TypeVar("T")


class CircuitState(str, Enum):
    CLOSED = "CLOSED"      # Normal operation, traffic allowed
    OPEN = "OPEN"          # Outage detected, fast-fail immediate rejection
    HALF_OPEN = "HALF_OPEN"  # Testing recovery with single probe request


class CircuitBreakerOpenError(Exception):
    """Raised when an external API call is blocked by an open circuit breaker."""

    def __init__(self, service_name: str, time_remaining: float):
        super().__init__(
            f"Circuit breaker for service '{service_name}' is OPEN. "
            f"Failing fast to prevent cascading errors ({time_remaining:.1f}s until recovery probe)."
        )
        self.service_name = service_name
        self.time_remaining = time_remaining


class CircuitBreaker:
    """
    Standard state-machine circuit breaker with configurable failure threshold and reset cooldown.
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout_seconds: float = 30.0,
        half_open_success_threshold: int = 2,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout_seconds = recovery_timeout_seconds
        self.half_open_success_threshold = half_open_success_threshold

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: Optional[float] = None
        self.last_state_change: float = time.time()

    def can_execute(self) -> bool:
        """Determines if a request should be permitted."""
        now = time.time()
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            elapsed = now - (self.last_failure_time or 0)
            if elapsed >= self.recovery_timeout_seconds:
                # Transition to HALF_OPEN to test external service recovery
                logger.info(f"Circuit breaker '{self.name}' transitioning from OPEN to HALF_OPEN.")
                self.state = CircuitState.HALF_OPEN
                self.success_count = 0
                self.last_state_change = now
                return True
            return False

        if self.state == CircuitState.HALF_OPEN:
            return True

        return False

    def record_success(self) -> None:
        """Records a successful API call."""
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.half_open_success_threshold:
                logger.info(f"Circuit breaker '{self.name}' successfully recovered. Resetting to CLOSED.")
                self.state = CircuitState.CLOSED
                self.failure_count = 0
                self.success_count = 0
                self.last_state_change = time.time()
        elif self.state == CircuitState.CLOSED:
            # Gradually decay failure count on consecutive successes
            if self.failure_count > 0:
                self.failure_count -= 1

    def record_failure(self) -> None:
        """Records a failed API call (e.g. 503, network timeout, rate limit exhaustion)."""
        now = time.time()
        self.last_failure_time = now
        self.failure_count += 1

        if self.state == CircuitState.HALF_OPEN:
            # Probe failed, trip immediately back to OPEN
            logger.warning(f"Circuit breaker '{self.name}' probe failed in HALF_OPEN. Tripping back to OPEN.")
            self.state = CircuitState.OPEN
            self.last_state_change = now
        elif self.state == CircuitState.CLOSED:
            if self.failure_count >= self.failure_threshold:
                logger.error(
                    f"Circuit breaker '{self.name}' tripped to OPEN after {self.failure_count} consecutive failures."
                )
                self.state = CircuitState.OPEN
                self.last_state_change = now

    def execute(self, func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Executes a function through the circuit breaker."""
        now = time.time()
        if not self.can_execute():
            remaining = self.recovery_timeout_seconds - (now - (self.last_failure_time or 0))
            raise CircuitBreakerOpenError(self.name, max(0.0, remaining))

        try:
            result = func(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            raise e

    def get_status(self) -> Dict[str, Any]:
        now = time.time()
        time_until_probe = 0.0
        if self.state == CircuitState.OPEN and self.last_failure_time:
            time_until_probe = max(0.0, self.recovery_timeout_seconds - (now - self.last_failure_time))

        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "failure_threshold": self.failure_threshold,
            "time_until_recovery_probe_seconds": round(time_until_probe, 1),
        }


class CircuitBreakerRegistry:
    """Manages system-wide circuit breakers for third-party services."""

    _breakers: Dict[str, CircuitBreaker] = {}

    @classmethod
    def get_breaker(
        cls,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout_seconds: float = 30.0,
    ) -> CircuitBreaker:
        if name not in cls._breakers:
            cls._breakers[name] = CircuitBreaker(
                name=name,
                failure_threshold=failure_threshold,
                recovery_timeout_seconds=recovery_timeout_seconds,
            )
        return cls._breakers[name]

    @classmethod
    def get_all_statuses(cls) -> Dict[str, Dict[str, Any]]:
        return {name: b.get_status() for name, b in cls._breakers.items()}

    @classmethod
    def reset_all(cls) -> None:
        cls._breakers.clear()
