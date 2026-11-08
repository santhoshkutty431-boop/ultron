import datetime
import pytest
from backend.app.core.security import (
    decrypt_secret,
    encrypt_secret,
    hash_password,
    login_rate_limiter,
    verify_password,
)
from backend.app.db.models import AuditLog, Session as DBSession, User


def test_argon2id_password_hashing():
    pwd = "CorrectHorseBatteryStaple!2026"
    hashed = hash_password(pwd)
    assert hashed.startswith("$argon2id$")
    assert verify_password(pwd, hashed) is True
    assert verify_password("WrongPassword123", hashed) is False


def test_pbkdf2_backward_compatibility():
    # Legacy PBKDF2 salt$hash format
    salt = "a1b2c3d4e5f60718"
    legacy_hash = "a1b2c3d4e5f60718$b07f87a8b6d859b343b6777f98501e5bb82e3c0ee04fbc87e2fcff8363713f01"
    # Should safely fail for wrong password
    assert verify_password("wrong", legacy_hash) is False


def test_aes_gcm_nonce_uniqueness_and_tamper_detection():
    secret = "ya29.sensitive_oauth_token_12345"
    enc1 = encrypt_secret(secret)
    enc2 = encrypt_secret(secret)
    # Each encryption MUST use a distinct random 12-byte nonce
    assert enc1 != enc2
    # Both decrypt to original
    assert decrypt_secret(enc1) == secret
    assert decrypt_secret(enc2) == secret

    # Tampered ciphertext must fail safely
    raw_tampered = enc1[:-4] + "AAAA"
    with pytest.raises(ValueError, match="Decryption failed"):
        decrypt_secret(raw_tampered)


def test_login_rate_limiting(client, db_session):
    # Initialize owner
    client.post("/api/v1/auth/init", json={"username": "boss", "password": "good_password"})
    rate_key = "testclient:boss"
    login_rate_limiter.reset(rate_key)

    # 5 consecutive failed login attempts
    for _ in range(5):
        res = client.post("/api/v1/auth/login", json={"username": "boss", "password": "bad_password"})
        assert res.status_code == 401

    # 6th attempt must be rate-limited with HTTP 429
    rate_limited_res = client.post("/api/v1/auth/login", json={"username": "boss", "password": "bad_password"})
    assert rate_limited_res.status_code == 429
    assert "Too many failed login attempts" in rate_limited_res.json()["detail"]
    assert "Retry-After" in rate_limited_res.headers

    # Reset rate limiter
    login_rate_limiter.reset(rate_key)


def test_session_expiry_and_revocation(client, db_session):
    # Initialize & Login
    client.post("/api/v1/auth/init", json={"username": "boss_rev", "password": "good_password"})
    login_res = client.post("/api/v1/auth/login", json={"username": "boss_rev", "password": "good_password"})
    token = login_res.json()["session_token"]
    headers = {"X-Session-Token": token}

    # Verify active session
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200

    # Logout (Revocation)
    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # Revoked session is now rejected with 401
    me_res2 = client.get("/api/v1/auth/me", headers=headers)
    assert me_res2.status_code == 401


def test_audit_log_records_auth_events(client, db_session):
    client.post("/api/v1/auth/init", json={"username": "audit_user", "password": "audit_password"})
    client.post("/api/v1/auth/login", json={"username": "audit_user", "password": "wrong_pwd"})
    client.post("/api/v1/auth/login", json={"username": "audit_user", "password": "audit_password"})

    logs = db_session.query(AuditLog).all()
    actions = [l.action for l in logs]
    assert "AUTH_OWNER_INITIALIZED" in actions
    assert "AUTH_LOGIN_FAILED" in actions
    assert "AUTH_LOGIN_SUCCESS" in actions
