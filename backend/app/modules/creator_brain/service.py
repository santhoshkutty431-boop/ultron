import re
import time
import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.db.models import CreatorPlan, Project
from backend.app.modules.creator_brain.intent import IntentParser
from backend.app.modules.creator_brain.memory import MemoryManager
from backend.app.modules.creator_brain.planner import TaskPlanner
from backend.app.modules.creator_brain.policy import PolicyEngine
from backend.app.modules.creator_brain.provider_registry import ProviderRegistry
from backend.app.modules.creator_brain.schemas import (
    CreatorCommandResponse,
    IntentCategory,
    IntentRequest,
    StepStatus,
    TaskPlan,
    ValidatedIntent,
)
from backend.app.modules.creator_brain.tool_registry import ToolRegistry
from backend.app.modules.creator_brain.traces import TraceRecorder
from backend.app.modules.social.audience_manager import AudienceManager
from backend.app.modules.story_universe.episode_continuity_service import EpisodeContinuityService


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

        # Resolve active project ID
        project_id = request.project_id
        if not project_id:
            latest_project = self.db.query(Project).order_by(Project.created_at.desc()).first()
            project_id = latest_project.id if latest_project else "default-creator-project"

        # 6. Execute Operational Intents Directly via Domain Services
        if validated_intent.category == IntentCategory.CONTINUE_EPISODE:
            ep_match = re.search(r"(\d+)", validated_intent.extracted_topic or "")
            if not ep_match:
                ep_match = re.search(r"\b(?:episode|ep|எபிசோட்)\s*(\d+)", request.prompt.lower())
            if ep_match:
                ep_num = int(ep_match.group(1))
            else:
                from backend.app.db.models import Episode, StoryUniverse
                u = self.db.query(StoryUniverse).filter(StoryUniverse.project_id == project_id).first()
                latest_ep = self.db.query(Episode).filter(Episode.universe_id == u.id).order_by(Episode.episode_number.desc()).first() if u else None
                ep_num = (latest_ep.episode_number + 1) if latest_ep else 8

            svc = EpisodeContinuityService(self.db)
            res = svc.continue_episode(project_id, ep_num, request.prompt)
            for s in plan.steps:
                s.status = StepStatus.COMPLETED
            plan.status = StepStatus.COMPLETED
            db_plan.status = "COMPLETED"
            db_plan.steps = [s.model_dump(mode="json") for s in plan.steps]
            self.db.commit()
            tracer.record(
                task_name="continue_episode",
                status="SUCCESS",
                details={"episode_number": ep_num, "result": res}
            )
            return CreatorCommandResponse(
                trace_id=tracer.trace_id,
                intent=validated_intent,
                plan=plan,
                status="COMPLETED",
                message=res["message"],
                is_configured=True,
                missing_configurations=[],
                data=res,
            )

        elif validated_intent.category == IntentCategory.CREATE_ENTERTAINMENT_CONCEPT:
            svc = EpisodeContinuityService(self.db)
            res = svc.make_something_entertaining(project_id, request.prompt)
            for s in plan.steps:
                s.status = StepStatus.COMPLETED
            plan.status = StepStatus.COMPLETED
            db_plan.status = "COMPLETED"
            db_plan.steps = [s.model_dump(mode="json") for s in plan.steps]
            self.db.commit()
            tracer.record(
                task_name="make_something_entertaining",
                status="SUCCESS",
                details={"result": res}
            )
            return CreatorCommandResponse(
                trace_id=tracer.trace_id,
                intent=validated_intent,
                plan=plan,
                status="COMPLETED",
                message=res["message"],
                is_configured=True,
                missing_configurations=[],
                data=res,
            )

        elif validated_intent.category == IntentCategory.PREPARE_DAILY_CONTENT:
            svc = EpisodeContinuityService(self.db)
            res = svc.prepare_todays_content(project_id)
            for s in plan.steps:
                s.status = StepStatus.COMPLETED
            plan.status = StepStatus.COMPLETED
            db_plan.status = "COMPLETED"
            db_plan.steps = [s.model_dump(mode="json") for s in plan.steps]
            self.db.commit()
            tracer.record(
                task_name="prepare_todays_content",
                status="SUCCESS",
                details={"result": res}
            )
            return CreatorCommandResponse(
                trace_id=tracer.trace_id,
                intent=validated_intent,
                plan=plan,
                status="COMPLETED",
                message=res["message"],
                is_configured=True,
                missing_configurations=[],
                data=res,
            )

        elif validated_intent.category == IntentCategory.CREATE_SERIES:
            svc = EpisodeContinuityService(self.db)
            series_name = (
                validated_intent.extracted_topic
                if (validated_intent.extracted_topic and validated_intent.extracted_topic != request.prompt)
                else "The Grove Chronicles (தோப்பு காவியங்கள்)"
            )
            res = svc.create_original_series(
                project_id=project_id,
                series_name=series_name,
                genre="Animated Mystery",
                premise=request.prompt,
            )
            for s in plan.steps:
                s.status = StepStatus.COMPLETED
            plan.status = StepStatus.COMPLETED
            db_plan.status = "COMPLETED"
            db_plan.steps = [s.model_dump(mode="json") for s in plan.steps]
            self.db.commit()
            tracer.record(
                task_name="create_original_series",
                status="SUCCESS",
                details={"result": res}
            )
            return CreatorCommandResponse(
                trace_id=tracer.trace_id,
                intent=validated_intent,
                plan=plan,
                status="COMPLETED",
                message=res["message"],
                is_configured=True,
                missing_configurations=[],
                data=res,
            )

        elif validated_intent.category == IntentCategory.SHOW_PENDING_REELS:
            svc = EpisodeContinuityService(self.db)
            pending = svc.get_pending_reels(project_id)
            for s in plan.steps:
                s.status = StepStatus.COMPLETED
            plan.status = StepStatus.COMPLETED
            db_plan.status = "COMPLETED"
            db_plan.steps = [s.model_dump(mode="json") for s in plan.steps]
            self.db.commit()
            tracer.record(
                task_name="get_pending_reels",
                status="SUCCESS",
                details={"count": len(pending)}
            )
            return CreatorCommandResponse(
                trace_id=tracer.trace_id,
                intent=validated_intent,
                plan=plan,
                status="COMPLETED",
                message=f"Found {len(pending)} pending Reel drafts staged in Approval Center.",
                is_configured=True,
                missing_configurations=[],
                data={"pending_reels": pending},
            )

        elif validated_intent.category == IntentCategory.AUDIENCE_COMMENTS:
            mgr = AudienceManager(self.db)
            interactions = mgr.list_interactions(requires_escalation=True)
            if not interactions:
                interactions = mgr.list_interactions(limit=20)
            for s in plan.steps:
                s.status = StepStatus.COMPLETED
            plan.status = StepStatus.COMPLETED
            db_plan.status = "COMPLETED"
            db_plan.steps = [s.model_dump(mode="json") for s in plan.steps]
            self.db.commit()
            tracer.record(
                task_name="list_audience_interactions",
                status="SUCCESS",
                details={"count": len(interactions)}
            )
            return CreatorCommandResponse(
                trace_id=tracer.trace_id,
                intent=validated_intent,
                plan=plan,
                status="COMPLETED",
                message=f"Found {len(interactions)} audience interactions requiring attention.",
                is_configured=True,
                missing_configurations=[],
                data={
                    "interactions": [
                        {
                            "id": i.id,
                            "author": i.author_username,
                            "content": i.content_text,
                            "category": i.category,
                            "sentiment": i.sentiment,
                            "language": i.language,
                            "requires_escalation": i.requires_escalation,
                            "escalation_reason": i.escalation_reason,
                            "suggested_reply": i.suggested_reply,
                            "status": i.status,
                        }
                        for i in interactions
                    ]
                },
            )

        elif validated_intent.category == IntentCategory.ANALYZE_REELS:
            svc = EpisodeContinuityService(self.db)
            res = svc.analyze_reels_performance(project_id)
            for s in plan.steps:
                s.status = StepStatus.COMPLETED
            plan.status = StepStatus.COMPLETED
            db_plan.status = "COMPLETED"
            db_plan.steps = [s.model_dump(mode="json") for s in plan.steps]
            self.db.commit()
            tracer.record(
                task_name="analyze_reels_performance",
                status="SUCCESS",
                details={"result": res}
            )
            return CreatorCommandResponse(
                trace_id=tracer.trace_id,
                intent=validated_intent,
                plan=plan,
                status="COMPLETED",
                message="Reels performance analysis completed successfully.",
                is_configured=True,
                missing_configurations=[],
                data=res,
            )

        # 7. Formulate Truthful Response for Generation Tasks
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
