from backend.app.modules.creator_brain.provider_registry import ProviderRegistry


def test_all_seven_provider_capabilities():
    registry = ProviderRegistry()
    statuses = registry.list_all_statuses()
    assert len(statuses) == 8

    status_map = {s.capability: s for s in statuses}

    # Core required capabilities present
    assert "TEXT_AND_PLANNING" in status_map
    assert "SPEECH_TO_TEXT" in status_map
    assert "LOCAL_SPEECH_TO_TEXT" in status_map
    assert "IMAGE_GENERATION" in status_map
    assert "VIDEO_GENERATION" in status_map
    assert "VOICE_SYNTHESIS" in status_map
    assert "MEDIA_PROCESSING" in status_map
    assert "DURABLE_WORKFLOWS" in status_map

    # Local engines verified
    assert status_map["MEDIA_PROCESSING"].is_configured is True
    assert status_map["MEDIA_PROCESSING"].status_label == "CONFIGURED_AND_VERIFIED"
    assert status_map["DURABLE_WORKFLOWS"].is_configured is True
    assert status_map["DURABLE_WORKFLOWS"].status_label == "CONFIGURED_AND_VERIFIED"

    # External providers unconfigured without API keys
    assert status_map["TEXT_AND_PLANNING"].is_configured is False
    assert status_map["TEXT_AND_PLANNING"].status_label == "NOT_CONFIGURED"
    assert "API_KEY" in status_map["TEXT_AND_PLANNING"].missing_fields


def test_provider_health_check_endpoint(client):
    # Initialize and login
    client.post("/api/v1/auth/init", json={"username": "prov_checker", "password": "secure_password"})
    login_res = client.post("/api/v1/auth/login", json={"username": "prov_checker", "password": "secure_password"})
    token = login_res.json()["session_token"]

    res = client.get("/api/v1/brain/providers", headers={"X-Session-Token": token})
    assert res.status_code == 200
    providers = res.json()
    assert len(providers) == 8

    # Verify no fake active state reported for unconfigured providers
    for p in providers:
        if p["capability"] in ["TEXT_AND_PLANNING", "SPEECH_TO_TEXT", "IMAGE_GENERATION"]:
            assert p["is_configured"] is False
            assert p["status_label"] == "NOT_CONFIGURED"
