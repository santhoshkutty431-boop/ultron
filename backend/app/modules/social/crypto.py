"""
CREATOR OS — Social Account Credential Cryptography
Handles AES-256-GCM HKDF token encryption at rest for social platform OAuth credentials.
"""

from typing import Optional
from backend.app.core.security import decrypt_secret, encrypt_secret


def encrypt_social_token(plain_token: str) -> str:
    """
    Encrypts sensitive OAuth access or refresh tokens using AES-256-GCM with HKDF key derivation.
    Uses a fresh 12-byte random nonce per encryption.
    """
    if not plain_token:
        raise ValueError("Cannot encrypt empty token.")
    return encrypt_secret(plain_token)


def decrypt_social_token(encrypted_token: str) -> str:
    """
    Decrypts an AES-256-GCM encrypted OAuth token.
    Raises ValueError if ciphertext has been tampered with or corrupted.
    """
    if not encrypted_token:
        raise ValueError("Cannot decrypt empty token.")
    return decrypt_secret(encrypted_token)


def mask_social_token(token: Optional[str]) -> str:
    """
    Returns a safe masked version of a token for UI presentation and audit logging.
    Example: ya29.a0...9xYz [ENCRYPTED]
    """
    if not token:
        return "[NONE]"
    if len(token) <= 8:
        return "[PROTECTED]"
    return f"{token[:6]}...{token[-4:]} [ENCRYPTED]"
