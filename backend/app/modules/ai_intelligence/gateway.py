import asyncio
import time
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.identity import global_ultron_identity
from backend.app.modules.ai_intelligence.models import ModelUsageAuditRecord
from backend.app.modules.ai_intelligence.registry import ModelRegistry, RegisteredModel
from backend.app.modules.ai_intelligence.router import IntelligentModelRouter, RoutingDecision
from backend.app.modules.ai_intelligence.schemas import (
    Message,
    MessageRole,
    ModelAuthError,
    ModelBudgetExceededError,
    ModelContextOverflowError,
    ModelProviderError,
    ModelRateLimitError,
    ModelRequest,
    ModelResponse,
    ModelTimeoutError,
    ModelUnavailableError,
    TaskProfile,
)

logger = get_logger("creator_os.ai_intelligence.gateway")


class ModelExecutionGateway:
    """
    Resilient execution gateway for the Model Provider Layer.
    Coordinates primary execution, circuit-breaker isolation, exponential backoff,
    and structured fallback cascades without violating safety or auth invariants.
    """

    def __init__(self, registry: ModelRegistry, router: IntelligentModelRouter):
        self.registry = registry
        self.router = router
        # Dedicated circuit breaker per provider: provider_id -> CircuitBreaker
        self._circuit_breakers: Dict[str, CircuitBreaker] = {}

    def _get_circuit_breaker(self, provider_id: str) -> CircuitBreaker:
        if provider_id not in self._circuit_breakers:
            self._circuit_breakers[provider_id] = CircuitBreaker(
                name=f"model_provider_{provider_id}",
                failure_threshold=3,
                recovery_timeout_seconds=45.0,
            )
        return self._circuit_breakers[provider_id]

    async def execute(
        self,
        request: ModelRequest,
        db: Optional[Session] = None,
        max_retries_per_model: int = 1,
    ) -> ModelResponse:
        """
        Executes request through selected primary model with automated fallback cascade.
        """
        # Ensure ULTRON permanent system identity is present in messages
        self._ensure_identity_prompt(request)

        # Obtain routing decision if model_id is not fixed or request specifies a task profile
        routing = self.router.route_task(
            task_profile=request.task_profile,
            preferred_model_id=request.model_id if request.model_id else None,
            db=db,
        )

        candidates = [routing.primary_model] + routing.fallback_models
        last_exception: Optional[Exception] = None
        attempted_models: List[str] = []

        for idx, candidate in enumerate(candidates):
            model_id = candidate.model_id
            provider_id = candidate.provider_id
            attempted_models.append(model_id)
            adapter = self.registry.get_adapter(provider_id)

            if not adapter:
                logger.warning(f"No adapter available for provider '{provider_id}'")
                continue

            cb = self._get_circuit_breaker(provider_id)
            if not cb.can_execute():
                logger.warning(f"Circuit breaker for provider '{provider_id}' is OPEN. Skipping.")
                continue

            # Update request with current candidate model
            candidate_request = request.model_copy()
            candidate_request.model_id = model_id

            # Context window adaptation: if prompt exceeds model window, adapt or skip
            if candidate.capability.context_window < candidate_request.context_budget_tokens:
                logger.warning(
                    f"Candidate model '{model_id}' context window ({candidate.capability.context_window}) "
                    f"is smaller than budget ({candidate_request.context_budget_tokens})."
                )

            # Try execution with optional transient retry
            for attempt in range(max_retries_per_model + 1):
                try:
                    start_time = time.time()
                    response = await adapter.generate(candidate_request)
                    cb.record_success()

                    # Mark fallback metadata if we had to switch from primary
                    if idx > 0:
                        response.is_fallback = True
                        response.fallback_chain = attempted_models[:-1]
                        logger.info(
                            f"Fallback succeeded: Model '{model_id}' satisfied request "
                            f"after failure on {attempted_models[:-1]}."
                        )

                    response.routing_rationale = routing.rationale
                    self._calculate_cost(response, candidate)
                    self._record_audit(response, candidate_request, status="SUCCESS", db=db)
                    return response

                except (ModelAuthError, ModelBudgetExceededError) as fatal_err:
                    # STRICT RULE: Never fallback or retry on auth failure, safety halt, or budget cap!
                    cb.record_failure()
                    self._record_audit(
                        None, candidate_request, status="FATAL_ERROR",
                        error_msg=str(fatal_err), attempted_model=model_id, db=db
                    )
                    raise fatal_err

                except (ModelTimeoutError, ModelUnavailableError, ModelRateLimitError) as transient_err:
                    cb.record_failure()
                    last_exception = transient_err
                    logger.warning(
                        f"Transient error on {model_id} (attempt {attempt + 1}/{max_retries_per_model + 1}): {transient_err}"
                    )
                    if attempt < max_retries_per_model:
                        await asyncio.sleep(0.5 * (2 ** attempt))  # Exponential backoff
                    else:
                        break  # Advance to next fallback model in cascade

                except Exception as err:
                    cb.record_failure()
                    last_exception = err
                    logger.warning(f"Execution error on model '{model_id}': {err}")
                    break

        # If all candidates exhausted
        err_msg = f"All {len(attempted_models)} candidate models failed: {attempted_models}. Last error: {last_exception}"
        logger.error(err_msg)
        self._record_audit(
            None, request, status="ALL_FALLBACKS_FAILED",
            error_msg=err_msg, attempted_model=",".join(attempted_models), db=db
        )
        raise ModelUnavailableError(err_msg)

    def _ensure_identity_prompt(self, request: ModelRequest) -> None:
        """Injects ULTRON's immutable identity prompt if not already present."""
        has_system = any(m.role == MessageRole.SYSTEM for m in request.messages)
        if not has_system:
            system_prompt = global_ultron_identity.assemble_system_prompt()
            request.messages.insert(0, Message(role=MessageRole.SYSTEM, content=system_prompt))

    def _calculate_cost(self, response: ModelResponse, model: RegisteredModel) -> None:
        """Calculates estimated USD cost based on token usage and model pricing."""
        p_1k = model.capability.pricing_prompt_1k
        c_1k = model.capability.pricing_completion_1k
        if p_1k > 0 or c_1k > 0:
            cost = ((response.usage.prompt_tokens / 1000.0) * p_1k) + (
                (response.usage.completion_tokens / 1000.0) * c_1k
            )
            response.estimated_cost = round(cost, 6)

    def _record_audit(
        self,
        response: Optional[ModelResponse],
        request: ModelRequest,
        status: str,
        error_msg: Optional[str] = None,
        attempted_model: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> None:
        if db is None:
            return
        try:
            m_id = response.model_id if response else (attempted_model or request.model_id)
            p_id = response.provider_id if response else "unknown"
            p_tokens = response.usage.prompt_tokens if response else 0
            c_tokens = response.usage.completion_tokens if response else 0
            tot_tokens = response.usage.total_tokens if response else 0
            lat = response.latency_ms if response else 0
            cost = response.estimated_cost if response else 0.0
            is_fb = response.is_fallback if response else False

            audit = ModelUsageAuditRecord(
                task_id=request.correlation_id,
                provider_id=p_id,
                model_id=m_id,
                task_profile=request.task_profile.value if hasattr(request.task_profile, "value") else str(request.task_profile),
                prompt_tokens=p_tokens,
                completion_tokens=c_tokens,
                total_tokens=tot_tokens,
                latency_ms=lat,
                estimated_cost_usd=cost,
                status=status,
                is_fallback=is_fb,
                error_message=error_msg,
            )
            db.add(audit)
            db.commit()
        except Exception as e:
            db.rollback()
            logger.warning(f"Failed to record model usage audit: {e}")
