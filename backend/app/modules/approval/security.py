import datetime
import hashlib
import hmac
from typing import List, Optional, Union
from backend.app.core.config import settings


class ApprovalSecurityError(PermissionError):
    """Raised when an unauthorized actor attempts to approve a public release."""
    pass


class MediaIntegrityError(ValueError):
    """Raised when rendered media hash does not match the bound approval SHA-256."""
    pass


def verify_owner_actor(actor_role: str, actor_id: Optional[str] = None) -> None:
    """
    Enforces the Section 20 strict security boundary:
    Only authenticated human OWNER can approve public releases.
    AI agents, automated critics, and unprivileged roles are strictly rejected.
    """
    if not actor_role:
        raise ApprovalSecurityError("Approval rejected: Unauthenticated actor.")

    normalized_role = actor_role.strip().upper()
    if normalized_role in ("AI_AGENT", "CRITIC", "SYSTEM", "SUBAGENT", "ASSISTANT"):
        raise ApprovalSecurityError(
            f"Security Policy Violation: Role '{actor_role}' is an autonomous entity. "
            "AI agents and automated processes are strictly prohibited from approving public releases."
        )

    if normalized_role != "OWNER":
        raise ApprovalSecurityError(
            f"Security Policy Violation: Role '{actor_role}' does not have OWNER sign-off authority."
        )


def _normalize_timestamp(ts: Union[str, datetime.datetime]) -> str:
    if isinstance(ts, datetime.datetime):
        return ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(ts, str):
        s = ts.replace("+00:00", "").rstrip("Z")
        if "." in s:
            s = s.split(".")[0]
        return s + "Z"
    return str(ts)


def compute_approval_signature(
    approval_id: str,
    render_version_id: str,
    media_sha256: str,
    metadata_version: int,
    platforms: List[str],
    owner_id: str,
    timestamp_iso: Union[str, datetime.datetime],
    secret_key: Optional[str] = None
) -> str:
    """
    Computes an immutable HMAC-SHA256 cryptographic binding token.
    Binds together:
      - Approval Request ID
      - Exact RenderVersion ID
      - Exact bitstream media SHA-256
      - Metadata version
      - Target destination platforms (sorted)
      - Owner user ID
      - Normalized approval timestamp
    """
    raw_key = secret_key or getattr(settings, "SESSION_SECRET", None) or getattr(settings, "SECRET_ENCRYPTION_KEY", None) or "creator-os-approval-gateway-secret-2026"
    key = raw_key.encode("utf-8")
    sorted_platforms = ",".join(sorted(platforms or []))
    norm_ts = _normalize_timestamp(timestamp_iso)
    message = f"{approval_id}:{render_version_id}:{media_sha256}:{metadata_version}:{sorted_platforms}:{owner_id}:{norm_ts}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def verify_approval_signature(
    token: str,
    approval_id: str,
    render_version_id: str,
    media_sha256: str,
    metadata_version: int,
    platforms: List[str],
    owner_id: str,
    timestamp_iso: Union[str, datetime.datetime],
    secret_key: Optional[str] = None
) -> bool:
    """
    Constant-time verification of the cryptographic approval binding token.
    """
    if not token:
        return False
    expected = compute_approval_signature(
        approval_id=approval_id,
        render_version_id=render_version_id,
        media_sha256=media_sha256,
        metadata_version=metadata_version,
        platforms=platforms,
        owner_id=owner_id,
        timestamp_iso=timestamp_iso,
        secret_key=secret_key
    )
    return hmac.compare_digest(token, expected)
