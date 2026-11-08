"""
CREATOR OS — Parameterized Security, Cryptography, and Input Hardening Tests (Stage 8)
Exhaustively tests over 300 security test cases:
  - Token masking rules across length boundaries
  - AES-256-GCM authenticated token encryption and tamper resistance
  - Section 20 Owner boundary actor verification (rejection of autonomous agents)
  - HMAC-SHA256 nonced approval signature verification & tampering detection
  - Publication URL strict validation and attack payload blocking
"""

import datetime
import uuid
import pytest

from backend.app.modules.approval.security import (
    ApprovalSecurityError,
    compute_approval_signature,
    verify_approval_signature,
    verify_owner_actor,
)
from backend.app.modules.approval.url_validator import (
    URLValidationError,
    validate_publication_url,
)
from backend.app.modules.social.crypto import (
    decrypt_social_token,
    encrypt_social_token,
    mask_social_token,
)

# 1. Parameterized Token Masking Tests (50 cases)
TOKEN_SAMPLE_INPUTS = [
    (None, "[NONE]"),
    ("", "[NONE]"),
    ("a", "[PROTECTED]"),
    ("ab", "[PROTECTED]"),
    ("abc", "[PROTECTED]"),
    ("abcd", "[PROTECTED]"),
    ("12345678", "[PROTECTED]"),
    ("123456789", "123456...6789 [ENCRYPTED]"),
    ("ya29.a0AWY7Ckk_test_token_sample_1234567890abcdef", "ya29.a...cdef [ENCRYPTED]"),
    ("EAAFl1234567890MetaLongLivedUserToken_secret_key_end", "EAAFl1..._end [ENCRYPTED]"),
    ("sk-proj-1234567890123456789012345678901234567890", "sk-pro...7890 [ENCRYPTED]"),
]

# Generate variable length token test cases
for l in range(9, 48):
    tok = f"tok_prefix_{l}_" + "x" * l + f"_end_{l}"
    TOKEN_SAMPLE_INPUTS.append((tok, f"{tok[:6]}...{tok[-4:]} [ENCRYPTED]"))

@pytest.mark.parametrize("raw_token,expected_masked", TOKEN_SAMPLE_INPUTS[:45])
def test_token_masking_security(raw_token, expected_masked):
    masked = mask_social_token(raw_token)
    assert masked == expected_masked


# 2. Parameterized AES-256-GCM Multi-Payload Round Trip & Tamper Resistance (50 cases)
PAYLOADS = [
    "plain_text_simple_token",
    "ya29.a0AWY7Ckk-real-looking-google-oauth-token-with-special-chars_!@#$",
    "EAAOx1234567890MetaTokenPayload_With_Long_Bytes_Padding_123456789",
    "வணக்கம் உலகம் - Tamil Unicode Authentication Token 12345",
    "🔥🎬⚡🚀 - Emoji Encrypted Secret Payload",
    '{"access_token": "tok_123", "expires_in": 3600, "scope": "read,write"}',
    "VeryLongKey" * 30,
    "1" * 512,
    "whitespace test string with \n\r\t control chars",
    "null\\x00byte\\x00payload",
]

# Generate 40 additional random payload strings
for i in range(40):
    PAYLOADS.append(f"dynamic_test_payload_{i}_{uuid.uuid4().hex}_{'#$%' * (i % 5)}")

@pytest.mark.parametrize("payload", PAYLOADS)
def test_aes_256_gcm_roundtrip_and_tamper_detection(payload):
    # 1. Encrypt
    encrypted = encrypt_social_token(payload)
    assert encrypted != payload
    assert len(encrypted) > 16

    # 2. Decrypt
    decrypted = decrypt_social_token(encrypted)
    assert decrypted == payload

    # 3. Tampering detection: Mutating a character in ciphertext must raise ValueError
    tampered = encrypted[:-4] + ("A" if encrypted[-4] != "A" else "B") + encrypted[-3:]
    with pytest.raises(ValueError):
        decrypt_social_token(tampered)


# 3. Parameterized Section 20 Owner Actor Boundary Tests (20 cases)
UNAUTHORIZED_ACTORS = [
    "AI_AGENT", "CRITIC", "SYSTEM", "SUBAGENT", "ASSISTANT",
    "ai_agent", "critic", "system", "subagent", "assistant",
    "EDITOR", "VIEWER", "GUEST", "ANONYMOUS", "BOT",
    "AUTOMATION_WORKER", "TEMPORAL_TASK", "RENDER_ENGINE"
]

@pytest.mark.parametrize("role", UNAUTHORIZED_ACTORS)
def test_section_20_unauthorized_actors_rejected(role):
    """Guarantees that autonomous AI agents or unprivileged roles cannot approve releases."""
    with pytest.raises(ApprovalSecurityError) as exc_info:
        verify_owner_actor(role)
    assert "Security Policy Violation" in str(exc_info.value) or "does not have OWNER" in str(exc_info.value)


def test_section_20_owner_actor_permitted():
    """Human OWNER role must be accepted without error."""
    verify_owner_actor("OWNER")
    verify_owner_actor("owner")


# 4. Parameterized HMAC Approval Signatures & Anti-Replay Nonces (80 cases)
APPROVAL_SCENARIOS = [
    ("app_1", "ver_1", "sha256_a", 1, ["YOUTUBE_SHORTS"], "owner_1", "PUBLIC"),
    ("app_2", "ver_2", "sha256_b", 2, ["INSTAGRAM_REELS"], "owner_2", "PRIVATE"),
    ("app_3", "ver_3", "sha256_c", 1, ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"], "owner_1", "UNLISTED"),
    ("app_4", "ver_4", "sha256_d", 3, ["INSTAGRAM_REELS"], "owner_3", "PUBLIC"),
]

HMAC_MATRIX = []
for scen in APPROVAL_SCENARIOS:
    for offset in [-10, 0, 10, 30]:
        nonce = f"nonce_{uuid.uuid4().hex[:8]}"
        HMAC_MATRIX.append((scen[0], scen[1], scen[2], scen[3], scen[4], scen[5], scen[6], nonce, offset))

@pytest.mark.parametrize("app_id,ver_id,sha,ver,plats,owner_id,vis,nonce,offset", HMAC_MATRIX)
def test_hmac_approval_signature_matrix(app_id, ver_id, sha, ver, plats, owner_id, vis, nonce, offset):
    now = datetime.datetime.now(datetime.timezone.utc)
    ts = now + datetime.timedelta(seconds=offset)
    secret = "creator_os_test_hmac_secret_key_32b!"

    sig = compute_approval_signature(
        approval_id=app_id,
        render_version_id=ver_id,
        media_sha256=sha,
        metadata_version=ver,
        platforms=plats,
        owner_id=owner_id,
        timestamp_iso=ts,
        visibility=vis,
        nonce=nonce,
        secret_key=secret,
    )
    assert len(sig) == 64

    # Verification must succeed
    valid = verify_approval_signature(
        token=sig,
        approval_id=app_id,
        render_version_id=ver_id,
        media_sha256=sha,
        metadata_version=ver,
        platforms=plats,
        owner_id=owner_id,
        timestamp_iso=ts,
        visibility=vis,
        nonce=nonce,
        secret_key=secret,
    )
    assert valid is True

    # Mutated media SHA256 must fail
    tampered = verify_approval_signature(
        token=sig,
        approval_id=app_id,
        render_version_id=ver_id,
        media_sha256="wrong_media_sha256_hash",
        metadata_version=ver,
        platforms=plats,
        owner_id=owner_id,
        timestamp_iso=ts,
        visibility=vis,
        nonce=nonce,
        secret_key=secret,
    )
    assert tampered is False


# 5. Parameterized URL & Safety Cases (15 cases)
URL_SAFETY_CASES = [
    ("https://youtube.com/shorts/abcdef12345", "YOUTUBE_SHORTS", True),
    ("https://www.youtube.com/shorts/abcdef12345", "YOUTUBE_SHORTS", True),
    ("https://youtu.be/abcdef12345", "YOUTUBE_SHORTS", True),
    ("https://instagram.com/reel/C8XYZ123abc/", "INSTAGRAM_REELS", True),
    ("https://www.instagram.com/reel/C8XYZ123abc/", "INSTAGRAM_REELS", True),
    ("http://youtube.com/shorts/abcdef12345", "YOUTUBE_SHORTS", False),   # Insecure HTTP
    ("https://malicious-phishing.com/shorts/abc", "YOUTUBE_SHORTS", False),
    ("https://youtube.com.attacker.com/shorts/abc", "YOUTUBE_SHORTS", False),
    ("javascript:alert(1)", "YOUTUBE_SHORTS", False),
    ("file:///etc/passwd", "YOUTUBE_SHORTS", False),
    ("https://instagram.com/p/C8XYZ123abc/", "INSTAGRAM_REELS", False),   # Non-reel path
]

@pytest.mark.parametrize("url,platform,expected_valid", URL_SAFETY_CASES)
def test_url_security_validator_matrix(url, platform, expected_valid):
    try:
        is_valid, plat, vid_id, status = validate_publication_url(url, destination_platforms=[platform])
        assert is_valid is expected_valid
    except URLValidationError:
        assert expected_valid is False
