import base64
import hashlib
import json
import os
from typing import Any, Dict, Optional
from cryptography.fernet import Fernet
from backend.app.core.config import settings

# Sensitive keys to redact from logs and summaries
SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "client_secret",
    "password",
    "authorization",
    "bearer",
    "private_key",
    "auth_token",
    "credential",
    "credentials",
}


def _get_encryption_key() -> bytes:
    """
    Derives a stable, secure 32-byte Fernet key from environment master secret
    or system secret key using SHA-256. The key is never persisted in the database.
    """
    secret = os.getenv("CREATOR_CONNECTORS_SECRET_KEY") or settings.SECRET_ENCRYPTION_KEY
    development_default = "creator_os_encryption_key_32bytes_sample_dev!"
    if settings.APP_ENV.lower() in {"production", "prod"} and secret == development_default:
        raise RuntimeError(
            "Set CREATOR_CONNECTORS_SECRET_KEY or SECRET_ENCRYPTION_KEY to a unique production secret."
        )
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_credential(data: Dict[str, Any]) -> str:
    """Encrypts credential dictionary into a Fernet-secured string."""
    key = _get_encryption_key()
    fernet = Fernet(key)
    serialized = json.dumps(data).encode("utf-8")
    return fernet.encrypt(serialized).decode("utf-8")


def decrypt_credential(encrypted_str: str) -> Dict[str, Any]:
    """Decrypts a Fernet-secured string back into a credential dictionary."""
    if not encrypted_str:
        return {}
    key = _get_encryption_key()
    fernet = Fernet(key)
    decrypted_bytes = fernet.decrypt(encrypted_str.encode("utf-8"))
    return json.loads(decrypted_bytes.decode("utf-8"))


def redact_sensitive_data(obj: Any) -> Any:
    """
    Recursively redacts sensitive values from dictionaries, lists, or strings
    so secrets never leak into logs, audit records, or UI responses.
    """
    if isinstance(obj, dict):
        redacted = {}
        for k, v in obj.items():
            if any(s in str(k).lower() for s in SENSITIVE_KEYS):
                redacted[k] = "[REDACTED]"
            else:
                redacted[k] = redact_sensitive_data(v)
        return redacted
    elif isinstance(obj, list):
        return [redact_sensitive_data(item) for item in obj]
    elif isinstance(obj, str):
        # Look for standard Bearer or key patterns
        if obj.lower().startswith("bearer ") and len(obj) > 10:
            return "Bearer [REDACTED]"
        return obj
    return obj
