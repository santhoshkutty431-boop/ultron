from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.core.logging import get_logger
from backend.app.modules.ai_intelligence.adapters import (
    AnthropicAdapter,
    BaseModelProviderAdapter,
    GeminiAPIAdapter,
    InstaboxClusterAdapter,
    LocalModelAdapter,
    MockTestingAdapter,
    OpenAICompatibleAdapter,
)
from backend.app.modules.ai_intelligence.models import (
    ModelProviderRecord,
    ModelRegistrationRecord,
)
from backend.app.modules.ai_intelligence.schemas import (
    ModelCapability,
    ModelModality,
    ProviderHealthStatus,
    ProviderType,
)
from backend.app.modules.connectors.security.encryption import (
    decrypt_credential,
    encrypt_credential,
    redact_sensitive_data,
)

logger = get_logger("creator_os.ai_intelligence.registry")


class RegisteredModel:
    def __init__(
        self,
        model_id: str,
        provider_id: str,
        display_name: str,
        capability: ModelCapability,
        is_enabled: bool = True,
        default_profiles: Optional[List[str]] = None,
    ):
        self.model_id = model_id
        self.provider_id = provider_id
        self.display_name = display_name
        self.capability = capability
        self.is_enabled = is_enabled
        self.default_profiles = default_profiles or ["FAST", "REASONING"]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model_id": self.model_id,
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "is_enabled": self.is_enabled,
            "is_local": self.capability.is_local,
            "context_window": self.capability.context_window,
            "modalities": [m.value for m in self.capability.modalities],
            "supports_tools": self.capability.supports_tools,
            "supports_structured": self.capability.supports_structured,
            "supports_streaming": self.capability.supports_streaming,
            "supports_reasoning": self.capability.supports_reasoning,
            "pricing_prompt_1k": self.capability.pricing_prompt_1k,
            "pricing_completion_1k": self.capability.pricing_completion_1k,
            "verification_source": self.capability.verification_source,
            "default_profiles": self.default_profiles,
        }


class ModelRegistry:
    """
    Dynamic model and provider inventory.
    Maintains provider configurations, encrypted credentials, verified model capabilities,
    and instantiated runtime adapters.
    """

    def __init__(self):
        self._providers: Dict[str, Dict[str, Any]] = {}
        self._adapters: Dict[str, BaseModelProviderAdapter] = {}
        self._models: Dict[str, RegisteredModel] = {}
        self._initialized = False

    def initialize(self, db: Optional[Session] = None) -> None:
        """Initializes built-in default providers and syncs from database/environment."""
        if self._initialized:
            return

        # 1. Register Mock Testing Provider (always available for testing)
        self.register_provider(
            provider_id="mock_provider",
            display_name="ULTRON Mock Intelligence Engine",
            provider_type=ProviderType.MOCK,
            base_url="mock://internal",
            credentials={"api_key": "mock_test_key"},
            is_enabled=True,
            persist=False,
        )
        self.register_model(
            model_id="mock-general-v1",
            provider_id="mock_provider",
            display_name="Mock General Reasoner",
            capability=ModelCapability(
                context_window=32768,
                modalities=[ModelModality.TEXT],
                supports_tools=True,
                supports_structured=True,
                supports_streaming=True,
                supports_reasoning=True,
                is_local=True,
            ),
            default_profiles=["FAST", "REASONING", "CODING", "LOCAL_PRIVATE", "DEFENSIVE_SECURITY", "FALLBACK"],
            persist=False,
        )

        # 2. Register Local Inference Providers (Ollama & LM Studio defaults)
        self.register_provider(
            provider_id="ollama_local",
            display_name="Ollama Local Inference",
            provider_type=ProviderType.OLLAMA,
            base_url="http://localhost:11434",
            is_enabled=True,
            persist=False,
        )
        self.register_model(
            model_id="qwen2.5-coder:7b",
            provider_id="ollama_local",
            display_name="Qwen 2.5 Coder 7B (Local)",
            capability=ModelCapability(
                context_window=32768,
                modalities=[ModelModality.TEXT],
                supports_tools=True,
                supports_structured=True,
                supports_streaming=True,
                supports_reasoning=True,
                is_local=True,
            ),
            default_profiles=["CODING", "LOCAL_PRIVATE", "DEFENSIVE_SECURITY"],
            persist=False,
        )

        self.register_provider(
            provider_id="lm_studio_local",
            display_name="LM Studio Local Server",
            provider_type=ProviderType.LM_STUDIO,
            base_url="http://localhost:1234/v1",
            is_enabled=True,
            persist=False,
        )

        # 3. Register Cloud Providers from Environment if keys present
        openai_key = getattr(settings, "TEXT_MODEL_API_KEY", None) or getattr(settings, "OPENAI_API_KEY", None)
        self.register_provider(
            provider_id="openai",
            display_name="OpenAI Cloud Platform",
            provider_type=ProviderType.OPENAI_COMPATIBLE,
            base_url="https://api.openai.com/v1",
            credentials={"api_key": openai_key} if openai_key else {},
            is_enabled=bool(openai_key),
            persist=False,
        )
        self.register_model(
            model_id="gpt-4o-mini",
            provider_id="openai",
            display_name="GPT-4o Mini",
            capability=ModelCapability(
                context_window=128000,
                modalities=[ModelModality.TEXT, ModelModality.IMAGE],
                supports_tools=True,
                supports_structured=True,
                supports_streaming=True,
                is_local=False,
                pricing_prompt_1k=0.00015,
                pricing_completion_1k=0.00060,
            ),
            default_profiles=["FAST", "REASONING"],
            is_enabled=bool(openai_key),
            persist=False,
        )

        gemini_key = getattr(settings, "GEMINI_API_KEY", None)
        self.register_provider(
            provider_id="gemini",
            display_name="Google Gemini Platform",
            provider_type=ProviderType.GEMINI,
            base_url="https://generativelanguage.googleapis.com/v1beta",
            credentials={"api_key": gemini_key} if gemini_key else {},
            is_enabled=bool(gemini_key),
            persist=False,
        )
        self.register_model(
            model_id="gemini-1.5-flash",
            provider_id="gemini",
            display_name="Gemini 1.5 Flash",
            capability=ModelCapability(
                context_window=1000000,
                modalities=[ModelModality.TEXT, ModelModality.IMAGE, ModelModality.AUDIO, ModelModality.VIDEO],
                supports_tools=True,
                supports_structured=True,
                supports_streaming=True,
                is_local=False,
                pricing_prompt_1k=0.000075,
                pricing_completion_1k=0.00030,
            ),
            default_profiles=["FAST", "VISION", "MULTIMODAL"],
            is_enabled=bool(gemini_key),
            persist=False,
        )

        # 4. Register InstaBox 5-Node SuperCluster Distributed Intelligence Engine
        if getattr(settings, "INSTABOX_ENABLED", True):
            gateway_url = getattr(settings, "INSTABOX_GATEWAY_URL", "http://127.0.0.1:8000")
            self.register_provider(
                provider_id="instabox_cluster",
                display_name="InstaBox 5-Node SuperCluster (Distributed Linux microVMs)",
                provider_type=ProviderType.INSTABOX_CLUSTER,
                base_url=gateway_url,
                credentials={},
                is_enabled=True,
                persist=False,
            )
            self.register_model(
                model_id="qwen2.5:7b",
                provider_id="instabox_cluster",
                display_name="Qwen 2.5 7B Powerhouse (Flagship Node 5)",
                capability=ModelCapability(
                    context_window=32768,
                    modalities=[ModelModality.TEXT],
                    supports_tools=True,
                    supports_structured=True,
                    supports_streaming=True,
                    supports_reasoning=True,
                    is_local=False,
                    pricing_prompt_1k=0.0,
                    pricing_completion_1k=0.0,
                    verification_source="DISCOVERED",
                ),
                default_profiles=["REASONING", "FAST", "CODING", "DEFENSIVE_SECURITY"],
                persist=False,
            )
            self.register_model(
                model_id="qwen2.5-coder:3b",
                provider_id="instabox_cluster",
                display_name="Qwen 2.5 Coder 3B (Coding Node 3)",
                capability=ModelCapability(
                    context_window=32768,
                    modalities=[ModelModality.TEXT],
                    supports_tools=True,
                    supports_structured=True,
                    supports_streaming=True,
                    supports_reasoning=False,
                    is_local=False,
                    pricing_prompt_1k=0.0,
                    pricing_completion_1k=0.0,
                    verification_source="DISCOVERED",
                ),
                default_profiles=["CODING", "FAST"],
                persist=False,
            )
            self.register_model(
                model_id="deepseek-r1:1.5b",
                provider_id="instabox_cluster",
                display_name="DeepSeek R1 1.5B Reasoning Engine (Nodes 1 & 2)",
                capability=ModelCapability(
                    context_window=16384,
                    modalities=[ModelModality.TEXT],
                    supports_tools=True,
                    supports_structured=True,
                    supports_streaming=True,
                    supports_reasoning=True,
                    is_local=False,
                    pricing_prompt_1k=0.0,
                    pricing_completion_1k=0.0,
                    verification_source="DISCOVERED",
                ),
                default_profiles=["REASONING", "DEFENSIVE_SECURITY"],
                persist=False,
            )
            self.register_model(
                model_id="qwen2.5:1.5b",
                provider_id="instabox_cluster",
                display_name="Qwen 2.5 1.5B Fast Inference (Nodes 3 & 4)",
                capability=ModelCapability(
                    context_window=16384,
                    modalities=[ModelModality.TEXT],
                    supports_tools=True,
                    supports_structured=True,
                    supports_streaming=True,
                    supports_reasoning=False,
                    is_local=False,
                    pricing_prompt_1k=0.0,
                    pricing_completion_1k=0.0,
                    verification_source="DISCOVERED",
                ),
                default_profiles=["FAST"],
                persist=False,
            )
            self.register_model(
                model_id="llama3.2:3b",
                provider_id="instabox_cluster",
                display_name="Llama 3.2 3B Chat Engine (Nodes 1, 2, 4)",
                capability=ModelCapability(
                    context_window=8192,
                    modalities=[ModelModality.TEXT],
                    supports_tools=True,
                    supports_structured=True,
                    supports_streaming=True,
                    supports_reasoning=False,
                    is_local=False,
                    pricing_prompt_1k=0.0,
                    pricing_completion_1k=0.0,
                    verification_source="DISCOVERED",
                ),
                default_profiles=["FAST", "REASONING"],
                persist=False,
            )
            self.register_model(
                model_id="moondream",
                provider_id="instabox_cluster",
                display_name="Moondream Vision Specialist (Node 1)",
                capability=ModelCapability(
                    context_window=8192,
                    modalities=[ModelModality.TEXT, ModelModality.IMAGE],
                    supports_tools=False,
                    supports_structured=True,
                    supports_streaming=False,
                    supports_reasoning=False,
                    is_local=False,
                    pricing_prompt_1k=0.0,
                    pricing_completion_1k=0.0,
                    verification_source="DISCOVERED",
                ),
                default_profiles=["VISION", "MULTIMODAL"],
                persist=False,
            )

        # 5. Sync from Database if DB session is provided
        if db is not None:
            self.load_from_db(db)

        self._initialized = True
        logger.info(f"ModelRegistry initialized with {len(self._providers)} providers and {len(self._models)} models.")

    def register_provider(
        self,
        provider_id: str,
        display_name: str,
        provider_type: ProviderType,
        base_url: Optional[str] = None,
        credentials: Optional[Dict[str, Any]] = None,
        is_enabled: bool = True,
        db: Optional[Session] = None,
        persist: bool = True,
    ) -> None:
        creds = credentials or {}
        self._providers[provider_id] = {
            "id": provider_id,
            "display_name": display_name,
            "provider_type": provider_type.value if hasattr(provider_type, "value") else str(provider_type),
            "base_url": base_url,
            "credentials": creds,
            "is_enabled": is_enabled,
            "health_status": ProviderHealthStatus.HEALTHY.value,
        }

        # Instantiate Adapter
        p_type = provider_type.value if hasattr(provider_type, "value") else str(provider_type)
        if p_type == ProviderType.OPENAI_COMPATIBLE.value:
            adapter = OpenAICompatibleAdapter(provider_id=provider_id, base_url=base_url, credentials=creds)
        elif p_type == ProviderType.GEMINI.value:
            adapter = GeminiAPIAdapter(provider_id=provider_id, base_url=base_url, credentials=creds)
        elif p_type == ProviderType.ANTHROPIC.value:
            adapter = AnthropicAdapter(provider_id=provider_id, base_url=base_url, credentials=creds)
        elif p_type in (ProviderType.OLLAMA.value, ProviderType.LM_STUDIO.value, ProviderType.LOCAL_GENERIC.value):
            adapter = LocalModelAdapter(provider_id=provider_id, base_url=base_url, credentials=creds)
        elif p_type == ProviderType.MOCK.value:
            adapter = MockTestingAdapter(provider_id=provider_id, base_url=base_url, credentials=creds)
        elif p_type == ProviderType.INSTABOX_CLUSTER.value:
            adapter = InstaboxClusterAdapter(provider_id=provider_id, base_url=base_url, credentials=creds)
        else:
            adapter = OpenAICompatibleAdapter(provider_id=provider_id, base_url=base_url, credentials=creds)

        self._adapters[provider_id] = adapter

        if persist and db is not None:
            try:
                rec = db.query(ModelProviderRecord).filter(ModelProviderRecord.id == provider_id).first()
                enc_creds = encrypt_credential(creds) if creds else None
                if not rec:
                    rec = ModelProviderRecord(
                        id=provider_id,
                        display_name=display_name,
                        provider_type=p_type,
                        base_url=base_url,
                        encrypted_credentials=enc_creds,
                        is_enabled=is_enabled,
                    )
                    db.add(rec)
                else:
                    rec.display_name = display_name
                    rec.provider_type = p_type
                    rec.base_url = base_url
                    if enc_creds:
                        rec.encrypted_credentials = enc_creds
                    rec.is_enabled = is_enabled
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning(f"Failed to persist provider {provider_id} to DB: {e}")

    def register_model(
        self,
        model_id: str,
        provider_id: str,
        display_name: str,
        capability: ModelCapability,
        default_profiles: Optional[List[str]] = None,
        is_enabled: bool = True,
        db: Optional[Session] = None,
        persist: bool = True,
    ) -> None:
        registered = RegisteredModel(
            model_id=model_id,
            provider_id=provider_id,
            display_name=display_name,
            capability=capability,
            is_enabled=is_enabled,
            default_profiles=default_profiles,
        )
        self._models[model_id] = registered

        if persist and db is not None:
            try:
                rec = db.query(ModelRegistrationRecord).filter(ModelRegistrationRecord.id == model_id).first()
                if not rec:
                    rec = ModelRegistrationRecord(
                        id=model_id,
                        provider_id=provider_id,
                        display_name=display_name,
                        is_local=capability.is_local,
                        context_window=capability.context_window,
                        modalities_json=[m.value for m in capability.modalities],
                        capabilities_json={
                            "supports_tools": capability.supports_tools,
                            "supports_structured": capability.supports_structured,
                            "supports_streaming": capability.supports_streaming,
                            "supports_reasoning": capability.supports_reasoning,
                        },
                        pricing_json={
                            "pricing_prompt_1k": capability.pricing_prompt_1k,
                            "pricing_completion_1k": capability.pricing_completion_1k,
                        },
                        is_enabled=is_enabled,
                        default_profiles_json=registered.default_profiles,
                    )
                    db.add(rec)
                else:
                    rec.display_name = display_name
                    rec.is_enabled = is_enabled
                    rec.context_window = capability.context_window
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning(f"Failed to persist model {model_id} to DB: {e}")

    def get_adapter(self, provider_id: str) -> Optional[BaseModelProviderAdapter]:
        return self._adapters.get(provider_id)

    def get_model(self, model_id: str) -> Optional[RegisteredModel]:
        return self._models.get(model_id)

    def list_models(self, include_disabled: bool = False) -> List[Dict[str, Any]]:
        results = []
        for m in self._models.values():
            if not include_disabled and not m.is_enabled:
                continue
            results.append(m.to_dict())
        return results

    def list_providers(self) -> List[Dict[str, Any]]:
        results = []
        for p in self._providers.values():
            safe_copy = dict(p)
            safe_copy["credentials"] = redact_sensitive_data(safe_copy.get("credentials", {}))
            results.append(safe_copy)
        return results

    def load_from_db(self, db: Session) -> None:
        """Loads and decrypts saved providers and models from SQLite / PostgreSQL."""
        try:
            for p_rec in db.query(ModelProviderRecord).all():
                creds = decrypt_credential(p_rec.encrypted_credentials) if p_rec.encrypted_credentials else {}
                self.register_provider(
                    provider_id=p_rec.id,
                    display_name=p_rec.display_name,
                    provider_type=ProviderType(p_rec.provider_type) if p_rec.provider_type in [e.value for e in ProviderType] else ProviderType.OPENAI_COMPATIBLE,
                    base_url=p_rec.base_url,
                    credentials=creds,
                    is_enabled=p_rec.is_enabled,
                    persist=False,
                )

            for m_rec in db.query(ModelRegistrationRecord).all():
                mods = [ModelModality(m) for m in (m_rec.modalities_json or ["text"]) if m in [e.value for e in ModelModality]]
                caps = m_rec.capabilities_json or {}
                prices = m_rec.pricing_json or {}
                capability = ModelCapability(
                    context_window=m_rec.context_window,
                    modalities=mods or [ModelModality.TEXT],
                    supports_tools=caps.get("supports_tools", True),
                    supports_structured=caps.get("supports_structured", True),
                    supports_streaming=caps.get("supports_streaming", True),
                    supports_reasoning=caps.get("supports_reasoning", False),
                    is_local=m_rec.is_local,
                    pricing_prompt_1k=prices.get("pricing_prompt_1k", 0.0),
                    pricing_completion_1k=prices.get("pricing_completion_1k", 0.0),
                )
                self.register_model(
                    model_id=m_rec.id,
                    provider_id=m_rec.provider_id,
                    display_name=m_rec.display_name,
                    capability=capability,
                    default_profiles=m_rec.default_profiles_json or ["FAST", "REASONING"],
                    is_enabled=m_rec.is_enabled,
                    persist=False,
                )
        except Exception as e:
            logger.warning(f"Error loading providers/models from DB: {e}")
