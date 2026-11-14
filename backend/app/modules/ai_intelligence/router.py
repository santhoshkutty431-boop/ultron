from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.models import ModelRoutingProfileRecord
from backend.app.modules.ai_intelligence.registry import ModelRegistry, RegisteredModel
from backend.app.modules.ai_intelligence.schemas import (
    ModelModality,
    ModelUnavailableError,
    TaskProfile,
)

logger = get_logger("creator_os.ai_intelligence.router")


class RoutingDecision:
    def __init__(
        self,
        primary_model: RegisteredModel,
        fallback_models: List[RegisteredModel],
        profile: TaskProfile,
        rationale: str,
    ):
        self.primary_model = primary_model
        self.fallback_models = fallback_models
        self.profile = profile
        self.rationale = rationale

    def to_dict(self) -> Dict[str, Any]:
        return {
            "selected_model_id": self.primary_model.model_id,
            "provider_id": self.primary_model.provider_id,
            "profile": self.profile.value if hasattr(self.profile, "value") else str(self.profile),
            "fallback_model_ids": [m.model_id for m in self.fallback_models],
            "rationale": self.rationale,
            "is_local": self.primary_model.capability.is_local,
            "context_window": self.primary_model.capability.context_window,
        }


class IntelligentModelRouter:
    """
    Central intelligent routing engine controlled by ULTRON Core.
    Selects suitable models dynamically based on task requirements, modalities,
    privacy/locality, context budget, and fallback resilience.
    """

    def __init__(self, registry: ModelRegistry):
        self.registry = registry
        self._profiles: Dict[str, Dict[str, Any]] = {
            TaskProfile.FAST.value: {
                "preferred_models": ["gpt-4o-mini", "gemini-1.5-flash", "mock-general-v1", "qwen2.5:1.5b", "llama3.2:3b", "qwen2.5-coder:7b"],
                "description": "Low-latency classification, quick replies, lightweight tasks",
            },
            TaskProfile.REASONING.value: {
                "preferred_models": ["claude-3-5-sonnet-20241022", "qwen2.5:7b", "deepseek-r1:1.5b", "gpt-4o-mini", "mock-general-v1", "gemini-1.5-flash"],
                "description": "Multi-step planning, deep analysis, complex investigation",
            },
            TaskProfile.CODING.value: {
                "preferred_models": ["claude-3-5-sonnet-20241022", "qwen2.5-coder:7b", "qwen2.5-coder:3b", "qwen2.5:7b", "mock-general-v1", "gpt-4o-mini"],
                "description": "Code generation, architecture, debugging, technical analysis",
            },
            TaskProfile.VISION.value: {
                "preferred_models": ["gpt-4o-mini", "gemini-1.5-flash", "moondream", "claude-3-5-sonnet-20241022"],
                "description": "Visual document understanding and image analysis",
            },
            TaskProfile.MULTIMODAL.value: {
                "preferred_models": ["gemini-1.5-flash", "moondream", "gpt-4o-mini"],
                "description": "Cross-modal processing (audio, video, image, text)",
            },
            TaskProfile.LOCAL_PRIVATE.value: {
                "preferred_models": ["qwen2.5-coder:7b", "mock-general-v1"],
                "description": "Strictly local execution, zero network egress",
            },
            TaskProfile.DEFENSIVE_SECURITY.value: {
                "preferred_models": ["claude-3-5-sonnet-20241022", "qwen2.5:7b", "qwen2.5-coder:7b", "mock-general-v1"],
                "description": "Security log audit, vulnerability review, threat modeling",
            },
            TaskProfile.FALLBACK.value: {
                "preferred_models": ["mock-general-v1", "qwen2.5:1.5b", "gpt-4o-mini", "gemini-1.5-flash"],
                "description": "Disaster recovery when primary endpoints are degraded",
            },
        }

    def route_task(
        self,
        task_profile: TaskProfile = TaskProfile.REASONING,
        min_context_window: int = 4000,
        required_modalities: Optional[List[ModelModality]] = None,
        require_local: bool = False,
        preferred_model_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> RoutingDecision:
        """
        Executes dynamic model selection:
        1. Checks task constraints and required capabilities.
        2. Filters out incompatible models.
        3. Evaluates candidates against profile preferences and provider health.
        4. Selects primary model and constructs a fallback cascade.
        """
        if not self.registry._initialized:
            self.registry.initialize(db=db)

        # Sync profile overrides from DB if present
        if db is not None:
            self._sync_profiles_from_db(db)

        modalities = required_modalities or [ModelModality.TEXT]
        is_private = require_local or (task_profile == TaskProfile.LOCAL_PRIVATE)

        # 1. Gather all registered and enabled models with active providers
        all_models = [
            m for m in self.registry._models.values()
            if m.is_enabled and self.registry._providers.get(m.provider_id, {}).get("is_enabled", False)
        ]

        # 2. Filter incompatible models
        compatible_models: List[RegisteredModel] = []
        for model in all_models:
            cap = model.capability
            # Check context window
            if cap.context_window < min_context_window:
                continue
            # Check privacy constraint
            if is_private and not cap.is_local:
                continue
            # Check modalities
            if not all(mod in cap.modalities for mod in modalities):
                continue
            compatible_models.append(model)

        if not compatible_models:
            # If strictly local was requested and no local model met the context limit,
            # fallback to any available local model or mock
            if is_private:
                local_fallback = [m for m in all_models if m.capability.is_local]
                if local_fallback:
                    compatible_models = local_fallback

            if not compatible_models:
                raise ModelUnavailableError(
                    f"No compatible models available for profile {task_profile.value} "
                    f"(require_local={is_private}, min_context={min_context_window})."
                )

        # 3. Score and Rank Models
        profile_key = task_profile.value if hasattr(task_profile, "value") else str(task_profile)
        preferred_list = self._profiles.get(profile_key, {}).get("preferred_models", [])

        # If user explicitly preferred a model and it's compatible, prioritize it
        if preferred_model_id:
            for m in compatible_models:
                if m.model_id == preferred_model_id:
                    fallback_chain = [cand for cand in compatible_models if cand.model_id != preferred_model_id]
                    return RoutingDecision(
                        primary_model=m,
                        fallback_models=fallback_chain,
                        profile=task_profile,
                        rationale=f"User explicitly requested model '{preferred_model_id}'.",
                    )

        # Sort based on profile preference rank, then context window, then local preference if private
        def model_sort_key(m: RegisteredModel) -> Tuple[int, int]:
            try:
                rank = preferred_list.index(m.model_id)
            except ValueError:
                rank = 999
            # Lower rank is better; secondary sort by larger context window
            return (rank, -m.capability.context_window)

        ranked = sorted(compatible_models, key=model_sort_key)
        primary = ranked[0]
        fallbacks = ranked[1:]

        rationale = (
            f"Selected '{primary.model_id}' under profile '{profile_key}' "
            f"(Local: {primary.capability.is_local}, Context: {primary.capability.context_window}). "
            f"Fallback candidates: {[f.model_id for f in fallbacks[:3]]}."
        )

        logger.info(f"Model Router decision: {rationale}")
        return RoutingDecision(
            primary_model=primary,
            fallback_models=fallbacks,
            profile=task_profile,
            rationale=rationale,
        )

    def set_profile_models(
        self,
        profile: TaskProfile,
        primary_model_id: str,
        fallback_model_ids: List[str],
        db: Optional[Session] = None,
    ) -> None:
        p_key = profile.value if hasattr(profile, "value") else str(profile)
        self._profiles[p_key] = {
            "preferred_models": [primary_model_id] + fallback_model_ids,
            "description": f"User configured profile {p_key}",
        }
        if db is not None:
            try:
                rec = db.query(ModelRoutingProfileRecord).filter(ModelRoutingProfileRecord.profile_name == p_key).first()
                if not rec:
                    rec = ModelRoutingProfileRecord(
                        profile_name=p_key,
                        primary_model_id=primary_model_id,
                        fallback_model_ids_json=fallback_model_ids,
                    )
                    db.add(rec)
                else:
                    rec.primary_model_id = primary_model_id
                    rec.fallback_model_ids_json = fallback_model_ids
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning(f"Failed to persist routing profile {p_key}: {e}")

    def list_profiles(self) -> Dict[str, Dict[str, Any]]:
        return dict(self._profiles)

    def _sync_profiles_from_db(self, db: Session) -> None:
        try:
            for rec in db.query(ModelRoutingProfileRecord).all():
                self._profiles[rec.profile_name] = {
                    "preferred_models": [rec.primary_model_id] + (rec.fallback_model_ids_json or []),
                    "description": rec.description or f"Profile {rec.profile_name}",
                }
        except Exception as e:
            logger.debug(f"Profile DB sync: {e}")
