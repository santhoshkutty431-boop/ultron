"""
ULTRON Stage 7.2: LLM Gateway
Provides unified, central model access integrating Stage 5 Model Provider Layer,
intelligent routing, capability matching, fallback cascades, token budgets, and cost accounting.
"""

import time
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple, Type
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.modules.ai_intelligence.gateway import ModelExecutionGateway
from backend.app.modules.ai_intelligence.registry import ModelRegistry
from backend.app.modules.ai_intelligence.router import IntelligentModelRouter
from backend.app.modules.ai_intelligence.service import global_model_service
from backend.app.modules.ai_intelligence.schemas import (
    ModelRequest,
    ModelResponse,
    TaskProfile,
    Message,
    MessageRole,
    ModelBudgetExceededError,
)
from backend.app.modules.agent_runtime.control.guardian import (
    GuardianService,
    global_guardian_service,
)


class LLMGateway:
    """
    Central model access gateway for ULTRON runtime.
    Wraps and reuses the Stage 5 UniversalModelService, IntelligentModelRouter, and ModelRegistry.
    Strict Invariant: Models are interchangeable reasoning engines; ULTRON remains the central authority.
    """

    def __init__(
        self,
        registry: Optional[ModelRegistry] = None,
        router: Optional[IntelligentModelRouter] = None,
        guardian: Optional[GuardianService] = None,
        max_cost_limit_dollars: float = 25.0,
    ):
        self.model_service = global_model_service
        self.registry = registry or self.model_service.registry
        self.router = router or self.model_service.router
        self.guardian = guardian or global_guardian_service
        self.max_cost_limit_dollars = max_cost_limit_dollars

        # Reuses Stage 5 ModelExecutionGateway directly
        self.execution_gateway = self.model_service.gateway

        # Rate limiting / concurrency tracking
        self._active_requests = 0
        self._max_concurrent_requests = 20
        self._total_cost_accumulated = 0.0

    async def generate_response(
        self,
        messages: List[Message],
        task_profile: TaskProfile = TaskProfile.REASONING,
        model_id: Optional[str] = None,
        context_budget_tokens: int = 4096,
        temperature: float = 0.7,
        db: Optional[Session] = None,
    ) -> ModelResponse:
        """
        Executes a reasoning request through the central model router with automated fallback.
        """
        # 1. Global Emergency Stop check
        if self.guardian.is_emergency_stopped():
            raise RuntimeError("GLOBAL_EMERGENCY_STOP_ACTIVE: LLM Gateway halted by system-wide emergency stop.")

        # 2. Check cumulative financial budget
        if self._total_cost_accumulated >= self.max_cost_limit_dollars:
            raise ModelBudgetExceededError(
                f"Financial budget limit exceeded (${self._total_cost_accumulated:.2f} >= ${self.max_cost_limit_dollars:.2f})."
            )

        # 3. Construct ModelRequest
        request = ModelRequest(
            messages=messages,
            task_profile=task_profile,
            model_id=model_id or "",
            context_budget_tokens=context_budget_tokens,
            temperature=temperature,
        )

        # 4. Route and execute through resilient execution gateway
        self._active_requests += 1
        try:
            response = await self.execution_gateway.execute(request, db=db)
            self._total_cost_accumulated += (response.estimated_cost or 0.0)
            return response
        finally:
            self._active_requests = max(0, self._active_requests - 1)

    async def generate_prompt(
        self,
        prompt: str,
        system_instructions: Optional[str] = None,
        task_profile: TaskProfile = TaskProfile.REASONING,
        db: Optional[Session] = None,
    ) -> str:
        """Convenience method returning plain text generation from a string prompt."""
        messages: List[Message] = []
        if system_instructions:
            messages.append(Message(role=MessageRole.SYSTEM, content=system_instructions))
        messages.append(Message(role=MessageRole.USER, content=prompt))

        response = await self.generate_response(messages=messages, task_profile=task_profile, db=db)
        return response.content

    def get_provider_health(self) -> Dict[str, Any]:
        """Returns health and circuit-breaker status across registered model providers."""
        statuses = {}
        for p in self.registry.list_providers():
            p_id = p.provider_id if hasattr(p, "provider_id") else str(p)
            cb = self.execution_gateway._get_circuit_breaker(p_id)
            statuses[p_id] = {
                "circuit_state": cb.state.value if hasattr(cb.state, "value") else str(cb.state),
                "is_healthy": cb.can_execute(),
                "failure_count": cb.failure_count,
            }
        return {
            "providers": statuses,
            "active_concurrent_requests": self._active_requests,
            "total_cost_accumulated": round(self._total_cost_accumulated, 6),
            "max_cost_limit": self.max_cost_limit_dollars,
        }


global_llm_gateway = LLMGateway()
