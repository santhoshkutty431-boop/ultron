def test_auth_initialization_and_login(client):
    # 1. Initially uninitialized
    status_res = client.get("/api/v1/auth/status")
    assert status_res.status_code == 200
    assert status_res.json()["owner_initialized"] is False

    # 2. Initialize owner
    init_res = client.post(
        "/api/v1/auth/init",
        json={"username": "creator_boss", "password": "secure_password_99", "email": "owner@creator.local"}
    )
    assert init_res.status_code == 200
    owner_data = init_res.json()
    assert owner_data["username"] == "creator_boss"
    assert owner_data["role"] == "OWNER"

    # 3. Duplicate initialization is blocked
    dup_res = client.post(
        "/api/v1/auth/init",
        json={"username": "hacker", "password": "password123"}
    )
    assert dup_res.status_code == 400

    # 4. Login with valid credentials
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "creator_boss", "password": "secure_password_99"}
    )
    assert login_res.status_code == 200
    login_data = login_res.json()
    token = login_data["session_token"]
    assert token is not None

    # 5. Access protected /me route
    me_res = client.get("/api/v1/auth/me", headers={"X-Session-Token": token})
    assert me_res.status_code == 200
    assert me_res.json()["username"] == "creator_boss"


def test_project_creation_and_persistence(client):
    # Initialize & Login owner
    client.post(
        "/api/v1/auth/init",
        json={"username": "owner_test", "password": "secure_password_99"}
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "owner_test", "password": "secure_password_99"}
    )
    token = login_res.json()["session_token"]
    headers = {"X-Session-Token": token}

    # Create project
    create_res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": "Robo Comedy Tamil",
            "description": "Tamil-English comedy short series",
            "project_type": "ORIGINAL_CREATION",
            "language": "ta-en",
            "target_duration_seconds": 45,
            "target_aspect_ratio": "9:16",
            "burned_captions": True
        }
    )
    assert create_res.status_code == 201
    proj_data = create_res.json()
    proj_id = proj_data["id"]
    assert proj_data["name"] == "Robo Comedy Tamil"
    assert proj_data["settings"]["target_duration_seconds"] == 45

    # Retrieve project list
    list_res = client.get("/api/v1/projects", headers=headers)
    assert list_res.status_code == 200
    projects = list_res.json()
    assert len(projects) == 1
    assert projects[0]["id"] == proj_id

    # Retrieve single project
    get_res = client.get(f"/api/v1/projects/{proj_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Robo Comedy Tamil"


def test_passwordless_owner_mode_is_loopback_only(monkeypatch):
    from starlette.requests import Request
    from backend.app.api.v1.endpoints.auth import _is_loopback_trusted_request
    from backend.app.core.config import settings

    monkeypatch.setattr(settings, "ULTRON_LOCAL_TRUSTED_MODE", True)
    monkeypatch.setattr(settings, "APP_ENV", "development")

    local_request = Request({
        "type": "http",
        "method": "GET",
        "headers": [
            (b"origin", b"http://localhost:3000"),
            (b"x-forwarded-host", b"localhost:3000"),
        ],
        "client": ("127.0.0.1", 52341),
        "server": ("127.0.0.1", 8001),
    })
    assert _is_loopback_trusted_request(local_request) is True

    remote_origin = Request({
        "type": "http",
        "method": "GET",
        "headers": [(b"origin", b"https://public.example"), (b"x-forwarded-host", b"public.example")],
        "client": ("127.0.0.1", 52341),
        "server": ("127.0.0.1", 8001),
    })
    assert _is_loopback_trusted_request(remote_origin) is False

    monkeypatch.setattr(settings, "APP_ENV", "production")
    assert _is_loopback_trusted_request(local_request) is False
