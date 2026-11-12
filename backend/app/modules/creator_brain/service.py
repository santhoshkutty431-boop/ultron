import time
import uuid
from typing import List, Optional
from sqlalchemy.orm import Session
from backend.app.db.models import CreatorPlan
from backend.app.modules.creator_brain.intent import IntentParser
from backend.app.modules.creator_brain.memory import MemoryManager
from backend.app.modules.creator_brain.planner import TaskPlanner
from backend.app.modules.creator_brain.policy import PolicyEngine
from backend.app.modules.creator_brain.provider_registry import ProviderRegistry
from backend.app.modules.creator_brain.schemas import (
    CreatorCommandResponse,
    IntentRequest,
    StepStatus,
    TaskPlan,
    ValidatedIntent,
)
from backend.app.modules.creator_brain.tool_registry import ToolRegistry
from backend.app.modules.creator_brain.traces import TraceRecorder


class CreatorBrainHandler:
    """The central Handler and control plane for CREATOR OS."""

    def __init__(self, db: Session):
        self.db = db
        self.intent_parser = IntentParser()
        self.planner = TaskPlanner()
        self.policy = PolicyEngine()
        self.providers = ProviderRegistry()
        self.tools = ToolRegistry()
        self.memory = MemoryManager(db)

    def handle_command(self, request: IntentRequest, actor_role: str = "OWNER") -> CreatorCommandResponse:
        start_time = time.time()
        tracer = TraceRecorder(self.db)

        # 1. Parse Intent (Tamil, English, Tanglish)
        validated_intent = self.intent_parser.parse(request)
        tracer.record(
            task_name="parse_intent",
            status="SUCCESS",
            latency_ms=int((time.time() - start_time) * 1000),
            details={"intent": validated_intent.model_dump(mode="json")}
        )

        # 2. Check Provider Configuration
        text_provider_status = self.providers.get_status("text")
        missing: List[str] = []
        if not text_provider_status.is_configured:
            missing.append("TEXT_MODEL_API_KEY (e.g. OpenAI / Anthropic / Gemini)")

        # 3. Build Task DAG
        plan = self.planner.plan(validated_intent)

        # 4. Enforce Safety Policy on Plan Steps
        for step in plan.steps:
            allowed, reason = self.policy.validate_action(step.tool_name, actor_role)
            if not allowed:
                step.status = StepStatus.REJECTED_BY_POLICY
                step.error_message = reason

        # 5. Persist Plan to Database
        db_plan = CreatorPlan(
            id=plan.plan_id,
            project_id=request.project_id,
            intent_type=validated_intent.category.value,
            original_prompt=request.prompt,
            language=validated_intent.detected_language.value,
            status=plan.status.value,
            steps=[s.model_dump(mode="json") for s in plan.steps],
            estimated_cost=plan.total_estimated_cost
        )
        self.db.add(db_plan)
        self.db.commit()

        # 6. Formulate Truthful Response
        if not text_provider_status.is_configured:
            status_msg = (
                f"Creator Brain successfully parsed your {validated_intent.detected_language.value} request and planned "
                f"{len(plan.steps)} execution steps. However, external text model execution is currently UNCONFIGURED. "
                "Please configure TEXT_MODEL_API_KEY in your settings to execute automated generation, or use manual export."
            )
            tracer.record(
                task_name="plan_execution",
                status="BLOCKED_UNCONFIGURED",
                details={"missing": missing}
            )
            return CreatorCommandResponse(
                trace_id=tracer.trace_id,
                intent=validated_intent,
                plan=plan,
                status="PLANNED_PENDING_CONFIG",
                message=status_msg,
                is_configured=False,
                missing_configurations=missing
            )

        status_msg = f"Task plan '{plan.plan_id}' created and ready for execution."
        tracer.record(
            task_name="plan_ready",
            status="SUCCESS",
            details={"plan_id": plan.plan_id}
        )
        return CreatorCommandResponse(
            trace_id=tracer.trace_id,
            intent=validated_intent,
            plan=plan,
            status="PLANNED",
            message=status_msg,
            is_configured=True,
            missing_configurations=[]
        )

    def analyze_mission_instruction(self, project_id: str, instruction: str, actor_role: str = "OWNER") -> dict:
        """
        Parse multilingual creative instructions through the single Creator Brain
        for downstream ProductionMissionService planning (no competing brain).
        """
        validated_intent = self.intent_parser.parse(
            IntentRequest(project_id=project_id, prompt=instruction)
        )
        allowed, reason = self.policy.validate_action("create_production_mission", actor_role)
        return {
            "category": validated_intent.category.value,
            "detected_language": validated_intent.detected_language.value,
            "confidence": validated_intent.confidence,
            "extracted_topic": validated_intent.extracted_topic,
            "target_duration_seconds": validated_intent.target_duration_seconds,
            "policy_allowed": allowed,
            "policy_reason": reason,
        }
