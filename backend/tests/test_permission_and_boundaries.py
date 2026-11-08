import pytest
from backend.app.modules.creator_brain.policy import BrainPolicyViolation, PolicyEngine
from backend.app.modules.creator_brain.tool_registry import ToolRegistry


def test_tool_allowlist_enforcement():
    registry = ToolRegistry()
    assert registry.is_allowlisted("generate_script") is True
    assert registry.is_allowlisted("render_video_composition") is True
    assert registry.is_allowlisted("package_manual_export") is True

    # Disallowed tools
    assert registry.is_allowlisted("execute_shell") is False
    assert registry.is_allowlisted("eval_arbitrary_python") is False
    assert registry.is_allowlisted("download_unverified_binary") is False


def test_policy_engine_strictly_restricts_forbidden_actions():
    policy = PolicyEngine()

    forbidden_actions = [
        "approve_publishing",
        "bypass_approval",
        "publish_directly_to_youtube",
        "publish_directly_to_instagram",
        "delete_project_permanent",
        "execute_shell",
        "eval_code"
    ]

    for action in forbidden_actions:
        # Must be rejected for AI Agent
        with pytest.raises(BrainPolicyViolation):
            policy.assert_permitted(action, actor_role="CREATOR_AGENT")

        # Must be rejected for anonymous/unauthenticated
        with pytest.raises(BrainPolicyViolation):
            policy.assert_permitted(action, actor_role="ANONYMOUS")


def test_unauthenticated_api_requests_rejected(client):
    # Mutating / private endpoints must reject without session
    res_proj = client.post("/api/v1/projects", json={"name": "Hacked", "project_type": "ORIGINAL_CREATION"})
    assert res_proj.status_code == 401

    res_brain = client.post("/api/v1/brain/command", json={"prompt": "Do something"})
    assert res_brain.status_code == 401

    res_devices = client.get("/api/v1/system/devices")
    assert res_devices.status_code == 401
