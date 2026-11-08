import pytest
from backend.app.modules.creator_brain.intent import IntentParser, detect_language
from backend.app.modules.creator_brain.planner import TaskPlanner
from backend.app.modules.creator_brain.policy import BrainPolicyViolation, PolicyEngine
from backend.app.modules.creator_brain.provider_registry import ProviderRegistry
from backend.app.modules.creator_brain.schemas import (
    IntentCategory,
    IntentRequest,
    LanguageMode,
    MemoryItem,
    StepStatus,
)
from backend.app.modules.creator_brain.service import CreatorBrainHandler


def test_language_detection():
    # Pure Tamil
    assert detect_language("ஒரு 45 வினாடி நகைச்சுவை வீடியோ") == LanguageMode.TAMIL
    # Pure English
    assert detect_language("Create a 45 second video about robots") == LanguageMode.ENGLISH
    # Tanglish code-switching
    assert detect_language("Oru 30s funny video create pannu robot pathi") == LanguageMode.TANGLISH


def test_intent_parsing_tamil():
    parser = IntentParser()
    req = IntentRequest(prompt="ஒரு 30 வினாடி நகைச்சுவை வீடியோ உருவாக்கு ரோபோ பற்றி")
    intent = parser.parse(req)
    assert intent.category == IntentCategory.CREATE_ORIGINAL_VIDEO
    assert intent.detected_language == LanguageMode.TAMIL
    assert intent.target_duration_seconds == 30


def test_intent_parsing_tanglish():
    parser = IntentParser()
    req = IntentRequest(prompt="Oru 60s funny Tanglish short create pannu robot pathi")
    intent = parser.parse(req)
    assert intent.category == IntentCategory.CREATE_ORIGINAL_VIDEO
    assert intent.detected_language == LanguageMode.TANGLISH
    assert intent.target_duration_seconds == 60


def test_task_planner_dag_generation():
    parser = IntentParser()
    planner = TaskPlanner()
    intent = parser.parse(IntentRequest(prompt="Make a 45s comedy video about cats"))
    plan = planner.plan(intent)

    assert plan.plan_id.startswith("plan-")
    assert len(plan.steps) == 6
    # Verify topological dependency ordering
    step_ids = [s.id for s in plan.steps]
    for step in plan.steps:
        for dep in step.dependencies:
            assert dep in step_ids
            assert step_ids.index(dep) < step_ids.index(step.id)


def test_policy_engine_blocks_ai_self_approval():
    policy = PolicyEngine()
    # Creator Brain / AI Agent cannot approve publishing
    with pytest.raises(BrainPolicyViolation):
        policy.assert_permitted("approve_publishing", actor_role="CREATOR_AGENT")

    # Human Owner can approve
    policy.assert_permitted("approve_publishing", actor_role="OWNER")


def test_truthful_unconfigured_provider_handling(db_session):
    handler = CreatorBrainHandler(db_session)
    req = IntentRequest(prompt="Make a 30s video about space exploration")
    res = handler.handle_command(req, actor_role="OWNER")

    assert res.intent.category == IntentCategory.CREATE_ORIGINAL_VIDEO
    assert res.is_configured is False
    assert res.status == "PLANNED_PENDING_CONFIG"
    assert any("TEXT_MODEL_API_KEY" in m for m in res.missing_configurations)
    assert "UNCONFIGURED" in res.message


def test_memory_manager_rejects_credentials(db_session):
    handler = CreatorBrainHandler(db_session)
    with pytest.raises(ValueError):
        handler.memory.add_or_update(
            MemoryItem(
                category="STYLE",
                key="api_leak",
                content="My secret token is sk-1234567890abcdef"
            )
        )
