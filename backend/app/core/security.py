import base64
import hashlib
import hmac
import os
import time
from typing import Optional
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from backend.app.core.config import settings


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash password using PBKDF2-HMAC-SHA256."""
    if salt is None:
        salt = os.urandom(16).hex()
    pwd_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations=100_000
    ).hex()
    return f"{salt}${pwd_hash}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against stored salt$hash."""
    try:
        salt, expected_hash = hashed_password.split("$", 1)
        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations=100_000
        ).hex()
        return hmac.compare_digest(actual_hash, expected_hash)
    except Exception:
        return False


def _get_encryption_key() -> bytes:
    """Derive 256-bit encryption key from secret."""
    return hashlib.sha256(settings.SECRET_ENCRYPTION_KEY.encode("utf-8")).digest()


def encrypt_secret(plain_secret: str) -> str:
    """Encrypt sensitive string (e.g., OAuth refresh token) using AES-256-GCM."""
    key = _get_encryption_key()
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, plain_secret.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("utf-8")


def decrypt_secret(encrypted_secret: str) -> str:
    """Decrypt AES-256-GCM encrypted secret."""
    key = _get_encryption_key()
    aesgcm = AESGCM(key)
    raw = base64.b64decode(encrypted_secret.encode("utf-8"))
    nonce = raw[:12]
    ciphertext = raw[12:]
    return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")


def generate_session_token() -> str:
    """Generate high-entropy random session token."""
    return os.urandom(32).hex()
