from typing import Any, AsyncIterator, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.gateway import ModelExecutionGateway
from backend.app.modules.ai_intelligence.models import (
    ModelProviderRecord,
    ModelRegistrationRecord,
    ModelRoutingProfileRecord,
    ModelUsageAuditRecord,
)
from backend.app.modules.ai_intelligence.registry import ModelRegistry
from backend.app.modules.ai_intelligence.router import IntelligentModelRouter, RoutingDecision
from backend.app.modules.ai_intelligence.schemas import (
    Message,
    MessageRole,
    ModelCapability,
    ModelRequest,
    ModelResponse,
    ModelStreamChunk,
    ProviderType,
    TaskProfile,
)
from backend.app.modules.ai_intelligence.tool_bridge import ModelToolBridge
from backend.app.modules.connectors.brain_interface import CreatorBrainToolInterface
from backend.app.modules.skills.service import global_skill_service

logger = get_logger("creator_os.ai_intelligence.service")


class UniversalModelService:
    """
    Central service facade for ULTRON's Model Provider Layer & Intelligence Infrastructure.
    Coordinates registry, router, resilient gateway, skill context, and connector tool bridging.
    """

    def __init__(self):
        self.registry = ModelRegistry()
        self.router = IntelligentModelRouter(self.registry)
        self.gateway = ModelExecutionGateway(self.registry, self.router)
        self.tool_bridge = ModelToolBridge()

    def initialize(self, db: Optional[Session] = None) -> None:
        """Initializes providers, models, and loads persistent state."""
        self.registry.initialize(db=db)

    async def generate(self, request: ModelRequest, db: Optional[Session] = None) -> ModelResponse:
        """Standard model-independent generation with automated routing and fallback."""
        if not self.registry._initialized:
            self.initialize(db=db)
        return await self.gateway.execute(request, db=db)

    async def generate_stream(self, request: ModelRequest, db: Optional[Session] = None) -> AsyncIterator[ModelStreamChunk]:
        """Streaming generation through primary routed model."""
        if not self.registry._initialized:
            self.initialize(db=db)
        self.gateway._ensure_identity_prompt(request)
        routing = self.router.route_task(task_profile=request.task_profile, preferred_model_id=request.model_id, db=db)
        adapter = self.registry.get_adapter(routing.primary_model.provider_id)
        if not adapter:
            raise ValueError(f"No adapter found for provider '{routing.primary_model.provider_id}'")
        request.model_id = routing.primary_model.model_id
        async for chunk in adapter.generate_stream(request):
            yield chunk

    async def generate_with_skills_and_tools(
        self,
        prompt: str,
        task_profile: TaskProfile = TaskProfile.REASONING,
        skill_names: Optional[List[str]] = None,
        discover_tools: bool = True,
        max_tokens: int = 4000,
        db: Optional[Session] = None,
    ) -> ModelResponse:
        """
        High-level orchestration assembling:
        1. User prompt
        2. Selected SKILL.md instructions from Skill Handler
        3. Relevant tool schemas from Universal Connectors Hub
        4. Model routing and resilient execution
        """
        if not self.registry._initialized:
            self.initialize(db=db)

        messages: List[Message] = []

        # 1. Load skill instructions into bounded context if requested
        if skill_names:
            try:
                skill_ctx = global_skill_service.build_context(
                    skill_names=skill_names,
                    max_tokens=max_tokens,
                    db=db,
                )
                skill_blocks = []
                for doc in skill_ctx.loaded_skills:
                    skill_blocks.append(f"\n### SKILL: {doc.metadata.name}\n{doc.instructions}")
                if skill_blocks:
                    messages.append(Message(
                        role=MessageRole.SYSTEM,
                        content=f"## ACTIVE SKILL EXPERTISE:\n" + "\n".join(skill_blocks),
                    ))
            except Exception as e:
                logger.warning(f"Skill context build warning: {e}")

        # 2. Add user prompt
        messages.append(Message(role=MessageRole.USER, content=prompt))

        # 3. Discover relevant tools from Connectors Hub if requested
        tools = []
        if discover_tools and db is not None:
            raw_tools = CreatorBrainToolInterface.discover_tools_for_intent(intent_query=prompt, db=db, limit=4)
            tools = self.tool_bridge.format_hub_tools_for_model(raw_tools)

        # 4. Construct standardized ModelRequest
        request = ModelRequest(
            messages=messages,
            model_id="",  # Model Router will determine optimal model
            task_profile=task_profile,
            tools=tools,
            context_budget_tokens=max_tokens,
        )

        return await self.generate(request, db=db)

    async def test_provider(self, provider_id: str) -> Dict[str, Any]:
        """Probes connectivity and health for a registered provider."""
        adapter = self.registry.get_adapter(provider_id)
        if not adapter:
            return {"status": "NOT_FOUND", "message": f"Provider '{provider_id}' is not registered."}
        return await adapter.check_health()

    async def discover_models_from_provider(self, provider_id: str) -> List[Dict[str, Any]]:
        """Queries provider endpoint for available and verified models."""
        adapter = self.registry.get_adapter(provider_id)
        if not adapter:
            return []
        return await adapter.discover_models()

    def list_models(self, include_disabled: bool = False) -> List[Dict[str, Any]]:
        return self.registry.list_models(include_disabled=include_disabled)

    def list_providers(self) -> List[Dict[str, Any]]:
        return self.registry.list_providers()

    def get_routing_profiles(self) -> Dict[str, Dict[str, Any]]:
        return self.router.list_profiles()

    def update_routing_profile(
        self,
        profile_name: str,
        primary_model_id: str,
        fallback_model_ids: List[str],
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        profile = TaskProfile(profile_name) if profile_name in [e.value for e in TaskProfile] else TaskProfile.REASONING
        self.router.set_profile_models(
            profile=profile,
            primary_model_id=primary_model_id,
            fallback_model_ids=fallback_model_ids,
            db=db,
        )
        return {
            "profile": profile_name,
            "primary_model_id": primary_model_id,
            "fallback_model_ids": fallback_model_ids,
            "status": "UPDATED",
        }

    def get_usage_metrics(self, db: Session, limit: int = 50) -> Dict[str, Any]:
        """Returns token usage summary, estimated costs, and recent audit logs."""
        audits = db.query(ModelUsageAuditRecord).order_by(ModelUsageAuditRecord.created_at.desc()).limit(limit).all()
        total_prompt_tokens = 0
        total_completion_tokens = 0
        total_cost = 0.0
        fallback_count = 0

        logs = []
        for a in audits:
            total_prompt_tokens += a.prompt_tokens
            total_completion_tokens += a.completion_tokens
            total_cost += a.estimated_cost_usd
            if a.is_fallback:
                fallback_count += 1
            logs.append({
                "id": a.id,
                "model_id": a.model_id,
                "provider_id": a.provider_id,
                "profile": a.task_profile,
                "prompt_tokens": a.prompt_tokens,
                "completion_tokens": a.completion_tokens,
                "total_tokens": a.total_tokens,
                "latency_ms": a.latency_ms,
                "cost_usd": a.estimated_cost_usd,
                "status": a.status,
                "is_fallback": a.is_fallback,
                "timestamp": a.created_at.isoformat() if a.created_at else None,
            })

        return {
            "summary": {
                "total_requests": len(audits),
                "total_prompt_tokens": total_prompt_tokens,
                "total_completion_tokens": total_completion_tokens,
                "total_tokens": total_prompt_tokens + total_completion_tokens,
                "total_cost_usd": round(total_cost, 6),
                "fallback_requests": fallback_count,
            },
            "recent_requests": logs,
        }


# Global Singleton Instance
global_model_service = UniversalModelService()
