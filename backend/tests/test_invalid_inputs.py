import pytest
from backend.app.core.security import decrypt_secret
from backend.app.modules.creator_brain.schemas import MemoryItem
from backend.app.modules.creator_brain.service import CreatorBrainHandler


def test_invalid_project_inputs(client):
    # Initialize and login
    client.post("/api/v1/auth/init", json={"username": "validator", "password": "secure_password"})
    login_res = client.post("/api/v1/auth/login", json={"username": "validator", "password": "secure_password"})
    token = login_res.json()["session_token"]
    headers = {"X-Session-Token": token}

    # 1. Invalid project_type
    res_bad_type = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Bad Type", "project_type": "INVALID_TYPE"}
    )
    assert res_bad_type.status_code == 422

    # 2. Negative duration
    res_neg_duration = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Negative Duration", "project_type": "ORIGINAL_CREATION", "target_duration_seconds": -10}
    )
    assert res_neg_duration.status_code == 422

    # 3. Excessive duration (>180s in Shorts)
    res_max_duration = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "Too Long", "project_type": "ORIGINAL_CREATION", "target_duration_seconds": 9999}
    )
    assert res_max_duration.status_code == 422

    # 4. Empty name
    res_empty_name = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": "", "project_type": "ORIGINAL_CREATION"}
    )
    assert res_empty_name.status_code == 422


def test_invalid_brain_command_inputs(client):
    client.post("/api/v1/auth/init", json={"username": "brain_val", "password": "secure_password"})
    login_res = client.post("/api/v1/auth/login", json={"username": "brain_val", "password": "secure_password"})
    token = login_res.json()["session_token"]
    headers = {"X-Session-Token": token}

    # Empty prompt
    res_empty_prompt = client.post(
        "/api/v1/brain/command",
        headers=headers,
        json={"prompt": ""}
    )
    assert res_empty_prompt.status_code == 422


def test_credential_leak_prevention_in_memory(db_session):
    handler = CreatorBrainHandler(db_session)

    # Various sensitive tokens that must be rejected
    leak_attempts = [
        "Bearer eyJhbGciOi...",
        "My password is hunter2",
        "api_key=sk-1234567890abcdef",
        "client_secret=secret123"
    ]

    for attempt in leak_attempts:
        with pytest.raises(ValueError, match="strictly forbidden"):
            handler.memory.add_or_update(
                MemoryItem(
                    category="STYLE",
                    key="leak_test",
                    content=attempt
                )
            )


def test_corrupted_secret_decryption():
    with pytest.raises(ValueError, match="Decryption failed"):
        decrypt_secret("not_base64_data!!!")

    with pytest.raises(ValueError, match="Decryption failed"):
        decrypt_secret("AAAA")  # Too short to contain 12-byte nonce
