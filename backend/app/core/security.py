import base64
import hashlib
import hmac
import os
import time
from collections import defaultdict
from typing import Dict, List, Optional, Tuple
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from backend.app.core.config import settings

# OWASP Recommended Argon2id configuration
argon2_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MB RAM
    parallelism=4,
    hash_len=32,
    type=Type.ID
)


def hash_password(password: str) -> str:
    """Hash password using OWASP-recommended Argon2id."""
    return argon2_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password supporting Argon2id with legacy PBKDF2 fallback."""
    if hashed_password.startswith("$argon2id$") or hashed_password.startswith("$argon2"):
        try:
            return argon2_hasher.verify(hashed_password, plain_password)
        except VerifyMismatchError:
            return False
        except Exception:
            return False

    # Fallback to PBKDF2 verification for legacy hashes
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
    """Derive 256-bit encryption key using HKDF-SHA256 from application secret."""
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"creator_os_aes_gcm_salt_v1",
        info=b"creator_os_secret_token_encryption",
    )
    return hkdf.derive(settings.SECRET_ENCRYPTION_KEY.encode("utf-8"))


def encrypt_secret(plain_secret: str) -> str:
    """Encrypt sensitive token/secret using AES-256-GCM with a unique 12-byte nonce."""
    key = _get_encryption_key()
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, plain_secret.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("utf-8")


def decrypt_secret(encrypted_secret: str) -> str:
    """Decrypt AES-256-GCM encrypted secret. Raises ValueError if tampered or corrupt."""
    try:
        key = _get_encryption_key()
        aesgcm = AESGCM(key)
        raw = base64.b64decode(encrypted_secret.encode("utf-8"))
        if len(raw) < 13:
            raise ValueError("Invalid encrypted secret length")
        nonce = raw[:12]
        ciphertext = raw[12:]
        return aesgcm.decrypt(nonce, ciphertext, None).decode("utf-8")
    except Exception as e:
        raise ValueError(f"Decryption failed: corrupted or invalid secret ({str(e)})")


def generate_session_token() -> str:
    """Generate high-entropy 256-bit random session token."""
    return os.urandom(32).hex()


def generate_csrf_token() -> str:
    """Generate random CSRF token."""
    return os.urandom(32).hex()


class LoginRateLimiter:
    """In-memory sliding window rate limiter for login attempts."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 300):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: Dict[str, List[float]] = defaultdict(list)

    def is_rate_limited(self, key: str) -> Tuple[bool, int]:
        now = time.time()
        # Filter attempts within window
        valid_attempts = [t for t in self._attempts[key] if now - t < self.window_seconds]
        self._attempts[key] = valid_attempts

        if len(valid_attempts) >= self.max_attempts:
            oldest = valid_attempts[0]
            retry_after = int(self.window_seconds - (now - oldest)) + 1
            return True, max(1, retry_after)
        return False, 0

    def record_failure(self, key: str):
        now = time.time()
        self._attempts[key].append(now)

    def reset(self, key: str):
        if key in self._attempts:
            del self._attempts[key]


# Global rate limiter instance
login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=300)
