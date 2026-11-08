"""
CREATOR OS — Creator Bridge Domain Exceptions
"""


class BridgeError(Exception):
    """Base exception for all Creator Bridge errors."""
    pass


class ClientNotFoundError(BridgeError):
    """Raised when a bridge client is not found."""
    pass


class ClientInactiveError(BridgeError):
    """Raised when a bridge client is deactivated."""
    pass


class AuthenticationFailedError(BridgeError):
    """Raised when authentication credentials or token are invalid."""
    pass


class TokenRevokedError(BridgeError):
    """Raised when a client token has been explicitly revoked."""
    pass


class TokenExpiredError(BridgeError):
    """Raised when a client token has passed its expiration time."""
    pass


class PermissionDeniedError(BridgeError):
    """Raised when a client lacks the required scope or role for an operation."""
    pass


class TaskNotFoundError(BridgeError):
    """Raised when a specified task ID or task number does not exist."""
    pass


class InvalidStateTransitionError(BridgeError):
    """Raised when an illegal status transition is attempted on a task."""
    pass


class OptimisticLockError(BridgeError):
    """Raised when a concurrent modification is detected via version mismatch."""
    pass


class PayloadHashMismatchError(BridgeError):
    """Raised when an idempotency key is reused with conflicting payload data."""
    pass


class CyclicDependencyError(BridgeError):
    """Raised when adding a task dependency would create a directed cycle."""
    pass


class TaskAlreadyClaimedError(BridgeError):
    """Raised when claiming a task that is currently actively claimed by another worker."""
    pass


class TaskLeaseExpiredError(BridgeError):
    """Raised when attempting an operation on a task whose lease has expired."""
    pass


class RateLimitExceededError(BridgeError):
    """Raised when a client exceeds its permitted request rate."""
    def __init__(self, message: str, retry_after: int = 60):
        super().__init__(message)
        self.retry_after = retry_after


class DocumentNotFoundError(BridgeError):
    """Raised when a requested documentation file is not found in the approved registry."""
    pass


class AccessDeniedError(BridgeError):
    """Raised when access to a path outside the approved documentation root is attempted."""
    pass


class OwnerApprovalRequiredError(BridgeError):
    """Raised when an operation strictly requires Section 20 cryptographic Owner approval."""
    pass


class RateLimitBackendUnavailableError(BridgeError):
    """Raised when the shared rate-limiter backend is unavailable in production (fail-closed)."""
    pass

