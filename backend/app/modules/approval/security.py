import datetime
import hashlib
import hmac
import uuid
from typing import List, Optional, Union
from backend.app.core.config import settings


class ApprovalSecurityError(PermissionError):
    """Raised when an unauthorized actor attempts to approve a public release."""
    pass


class MediaIntegrityError(ValueError):
    """Raised when rendered media hash does not match the bound approval SHA-256."""
    pass


class TokenExpiredError(ValueError):
    """Raised when an approval token has passed its expiration timestamp."""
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


def _normalize_timestamp(ts: Optional[Union[str, datetime.datetime]]) -> str:
    if not ts:
        return "NONE"
    if isinstance(ts, datetime.datetime):
        return ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(ts, str):
        s = ts.replace("+00:00", "").rstrip("Z")
        if "." in s:
            s = s.split(".")[0]
        return s + "Z"
    return str(ts)


def redact_token(token: Optional[str]) -> str:
    """Redacts HMAC tokens for display in logs and user-facing reports."""
    if not token:
        return "[NONE]"
    if len(token) <= 12:
        return "[REDACTED]"
    return f"{token[:6]}...{token[-4:]} [REDACTED]"


def compute_approval_signature(
    approval_id: str,
    render_version_id: str,
    media_sha256: str,
    metadata_version: int,
    platforms: List[str],
    owner_id: str,
    timestamp_iso: Union[str, datetime.datetime],
    social_account_id: Optional[str] = None,
    visibility: str = "PUBLIC",
    scheduled_at: Optional[Union[str, datetime.datetime]] = None,
    nonce: Optional[str] = None,
    expires_at: Optional[Union[str, datetime.datetime]] = None,
    secret_key: Optional[str] = None
) -> str:
    """
    Computes an immutable HMAC-SHA256 cryptographic binding token.
    Binds together:
      - Owner user ID
      - Approval Request ID
      - Exact RenderVersion ID
      - Exact bitstream media SHA-256
      - Metadata version
      - Target destination platforms (sorted)
      - Exact connected social account ID (or MANUAL_NONE)
      - Content visibility (PUBLIC, UNLISTED, PRIVATE)
      - Publishing schedule (normalized or IMMEDIATE)
      - Normalized approval timestamp
      - Unique nonce (anti-replay)
      - Expiration timestamp
    """
    raw_key = (
        secret_key
        or getattr(settings, "SESSION_SECRET", None)
        or getattr(settings, "SECRET_ENCRYPTION_KEY", None)
        or "creator-os-approval-gateway-secret-2026"
    )
    key = raw_key.encode("utf-8")

    sorted_platforms = ",".join(sorted(platforms or []))
    norm_ts = _normalize_timestamp(timestamp_iso)
    norm_sched = _normalize_timestamp(scheduled_at) if scheduled_at else "IMMEDIATE"
    norm_exp = _normalize_timestamp(expires_at) if expires_at else "NO_EXPIRY"
    account_val = social_account_id or "MANUAL_NONE"
    vis_val = (visibility or "PUBLIC").upper()
    nonce_val = nonce or "DEFAULT_NONCE"

    message = (
        f"{owner_id}:{approval_id}:{render_version_id}:{media_sha256}:"
        f"{metadata_version}:{sorted_platforms}:{account_val}:{vis_val}:"
        f"{norm_sched}:{norm_ts}:{nonce_val}:{norm_exp}"
    ).encode("utf-8")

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
    social_account_id: Optional[str] = None,
    visibility: str = "PUBLIC",
    scheduled_at: Optional[Union[str, datetime.datetime]] = None,
    nonce: Optional[str] = None,
    expires_at: Optional[Union[str, datetime.datetime]] = None,
    secret_key: Optional[str] = None,
    current_time: Optional[datetime.datetime] = None
) -> bool:
    """
    Constant-time verification of the cryptographic approval binding token.
    Enforces expiration limits and anti-replay nonce matching.
    """
    if not token:
        return False

    # Check Token Expiration
    if expires_at:
        now = current_time or datetime.datetime.now(datetime.timezone.utc)
        if isinstance(expires_at, str):
            try:
                exp_dt = datetime.datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
                if now > exp_dt:
                    return False
            except Exception:
                pass
        elif isinstance(expires_at, datetime.datetime):
            exp_dt = expires_at.replace(tzinfo=datetime.timezone.utc) if expires_at.tzinfo is None else expires_at
            if now > exp_dt:
                return False

    expected = compute_approval_signature(
        approval_id=approval_id,
        render_version_id=render_version_id,
        media_sha256=media_sha256,
        metadata_version=metadata_version,
        platforms=platforms,
        owner_id=owner_id,
        timestamp_iso=timestamp_iso,
        social_account_id=social_account_id,
        visibility=visibility,
        scheduled_at=scheduled_at,
        nonce=nonce,
        expires_at=expires_at,
        secret_key=secret_key
    )

    return hmac.compare_digest(token, expected)
