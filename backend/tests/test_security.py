from backend.app.core.security import (
    decrypt_secret,
    encrypt_secret,
    generate_session_token,
    hash_password,
    verify_password,
)


def test_password_hashing():
    pwd = "super_secure_password_123"
    hashed = hash_password(pwd)
    assert hashed != pwd
    assert "$" in hashed
    assert verify_password(pwd, hashed) is True
    assert verify_password("wrong_password", hashed) is False


def test_aes_gcm_secret_encryption():
    secret_token = "ya29.a0AfH6SMB_secret_oauth_refresh_token_xyz"
    encrypted = encrypt_secret(secret_token)
    assert encrypted != secret_token
    decrypted = decrypt_secret(encrypted)
    assert decrypted == secret_token


def test_session_token_entropy():
    token1 = generate_session_token()
    token2 = generate_session_token()
    assert len(token1) == 64
    assert token1 != token2
