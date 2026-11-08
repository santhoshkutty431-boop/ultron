import pytest


@pytest.fixture
def owner_auth(client):
    unique_user = "device_owner_test"
    client.post(
        "/api/v1/auth/init",
        json={"username": unique_user, "password": "SecurePassword123!", "email": "device_owner@creator.ai"}
    )
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"username": unique_user, "password": "SecurePassword123!"}
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    token = login_resp.json()["session_token"]
    return {"client": client, "headers": {"Authorization": f"Bearer {token}"}}


def test_device_registration_and_heartbeat_lifecycle(owner_auth):
    client = owner_auth["client"]
    headers = owner_auth["headers"]

    # 1. Register PC Device
    reg_resp = client.post(
        "/api/v1/devices/register",
        headers=headers,
        json={
            "device_name": "Studio Windows Workstation",
            "device_type": "WINDOWS_PC",
            "client_version": "1.0.0",
            "capabilities": {"local_ffmpeg": True, "resumable_upload": True}
        }
    )
    assert reg_resp.status_code == 201
    device_data = reg_resp.json()
    device_id = device_data["device_id"]
    device_token = device_data["device_token"]
    assert device_token is not None
    assert len(device_token) == 64

    # 2. List Devices
    list_resp = client.get("/api/v1/devices", headers=headers)
    assert list_resp.status_code == 200
    devices = list_resp.json()
    assert any(d["id"] == device_id for d in devices)

    # 3. Heartbeat with Device Token
    hb_resp = client.post(
        "/api/v1/devices/heartbeat",
        headers={"X-Device-Token": device_token}
    )
    assert hb_resp.status_code == 200
    assert hb_resp.json()["status"] == "ACTIVE"
    assert hb_resp.json()["device_id"] == device_id

    # 4. Heartbeat with Invalid Token
    bad_hb = client.post(
        "/api/v1/devices/heartbeat",
        headers={"X-Device-Token": "invalid_fake_token_12345"}
    )
    assert bad_hb.status_code == 401

    # 5. Revoke Device
    revoke_resp = client.post(f"/api/v1/devices/{device_id}/revoke", headers=headers)
    assert revoke_resp.status_code == 200
    assert revoke_resp.json()["status"] == "REVOKED"

    # 6. Revoked Device Attempting Heartbeat -> 403 Forbidden
    blocked_hb = client.post(
        "/api/v1/devices/heartbeat",
        headers={"X-Device-Token": device_token}
    )
    assert blocked_hb.status_code == 403
    assert "revoked" in blocked_hb.json()["detail"].lower()
