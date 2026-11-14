from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.modules.ai_intelligence.schemas import (
    ModelCapability,
    ModelModality,
    ModelProviderError,
    ModelRequest,
    ModelResponse,
    ProviderType,
    TaskProfile,
)
from backend.app.modules.ai_intelligence.service import global_model_service

router = APIRouter(dependencies=[Depends(get_current_owner)])


class ProviderConfigRequest(BaseModel):
    provider_id: str = Field(..., description="Unique provider ID (e.g. 'openai', 'gemini', 'ollama_local')")
    display_name: str = Field(..., description="Human-readable provider name")
    provider_type: str = Field(..., description="Provider type (openai_compatible, gemini, anthropic, ollama, lm_studio, mock)")
    base_url: Optional[str] = Field(None, description="Base API endpoint URL")
    api_key: Optional[str] = Field(None, description="API Key or Bearer Token (will be Fernet-encrypted at rest)")
    is_enabled: bool = Field(True, description="Whether this provider is currently enabled")


class RegisterModelRequest(BaseModel):
    model_id: str = Field(..., description="Unique model identifier")
    provider_id: str = Field(..., description="Owning provider ID")
    display_name: str = Field(..., description="Human-readable model name")
    is_local: bool = Field(False, description="Whether the model runs locally on PC")
    context_window: int = Field(8192, description="Maximum context window size")
    modalities: List[str] = Field(default_factory=lambda: ["text"], description="Supported modalities (text, image, audio, video)")
    supports_tools: bool = Field(True, description="Whether the model supports function/tool calling")
    supports_structured: bool = Field(True, description="Whether the model supports structured JSON output")
    supports_streaming: bool = Field(True, description="Whether streaming is supported")
    supports_reasoning: bool = Field(False, description="Whether reasoning capabilities are declared")
    default_profiles: List[str] = Field(default_factory=lambda: ["REASONING"], description="Default routing profiles")


class UpdateProfileRequest(BaseModel):
    primary_model_id: str = Field(..., description="Primary model ID for this profile")
    fallback_model_ids: List[str] = Field(default_factory=list, description="Ordered fallback model IDs")


class RouteQueryRequest(BaseModel):
    task_profile: str = Field("REASONING", description="Task profile (FAST, REASONING, CODING, VISION, LOCAL_PRIVATE, DEFENSIVE_SECURITY)")
    min_context_window: int = Field(4000, description="Minimum required context window")
    require_local: bool = Field(False, description="Strictly local execution without data egress")
    preferred_model_id: Optional[str] = Field(None, description="User preferred model ID override")


class GenerateForTaskRequest(BaseModel):
    prompt: str = Field(..., min_length=1, description="User instruction or prompt")
    task_profile: str = Field("REASONING", description="Task profile to use for routing")
    skill_names: Optional[List[str]] = Field(None, description="Optional skills to load from Skill Handler")
    discover_tools: bool = Field(True, description="Whether to discover tools from Universal Connectors Hub")
    max_tokens: int = Field(4000, description="Context budget limit")


@router.get("/providers", response_model=List[Dict[str, Any]])
def list_providers(db: Session = Depends(get_db)):
    """Lists all configured AI model providers with credentials safely redacted."""
    global_model_service.initialize(db=db)
    return global_model_service.list_providers()


@router.post("/providers", response_model=Dict[str, Any])
def configure_provider(request: ProviderConfigRequest, db: Session = Depends(get_db)):
    """Configures a model provider, securely encrypting API credentials at rest."""
    global_model_service.initialize(db=db)
    creds = {"api_key": request.api_key} if request.api_key else {}
    p_type = ProviderType(request.provider_type) if request.provider_type in [e.value for e in ProviderType] else ProviderType.OPENAI_COMPATIBLE

    global_model_service.registry.register_provider(
        provider_id=request.provider_id,
        display_name=request.display_name,
        provider_type=p_type,
        base_url=request.base_url,
        credentials=creds,
        is_enabled=request.is_enabled,
        db=db,
        persist=True,
    )
    return {"status": "SUCCESS", "provider_id": request.provider_id, "message": "Provider registered and secured."}


@router.post("/providers/{provider_id}/test", response_model=Dict[str, Any])
async def test_provider_connection(provider_id: str, db: Session = Depends(get_db)):
    """Tests live network and authentication connectivity to a provider endpoint."""
    global_model_service.initialize(db=db)
    return await global_model_service.test_provider(provider_id)


@router.get("/models", response_model=List[Dict[str, Any]])
def list_models(include_disabled: bool = Query(False), db: Session = Depends(get_db)):
    """Lists all registered models with their verified capabilities, modalities, and profiles."""
    global_model_service.initialize(db=db)
    return global_model_service.list_models(include_disabled=include_disabled)


@router.post("/models/discover", response_model=List[Dict[str, Any]])
async def discover_models_from_provider(provider_id: str = Query(...), db: Session = Depends(get_db)):
    """Queries a provider endpoint (e.g. local Ollama or cloud) to discover installed/available models."""
    global_model_service.initialize(db=db)
    return await global_model_service.discover_models_from_provider(provider_id)


@router.post("/models/register", response_model=Dict[str, Any])
def register_model(request: RegisterModelRequest, db: Session = Depends(get_db)):
    """Registers a new model with declared capabilities and default task profiles."""
    global_model_service.initialize(db=db)
    mods = [ModelModality(m) for m in request.modalities if m in [e.value for e in ModelModality]] or [ModelModality.TEXT]
    cap = ModelCapability(
        context_window=request.context_window,
        modalities=mods,
        supports_tools=request.supports_tools,
        supports_structured=request.supports_structured,
        supports_streaming=request.supports_streaming,
        supports_reasoning=request.supports_reasoning,
        is_local=request.is_local,
    )
    global_model_service.registry.register_model(
        model_id=request.model_id,
        provider_id=request.provider_id,
        display_name=request.display_name,
        capability=cap,
        default_profiles=request.default_profiles,
        db=db,
        persist=True,
    )
    return {"status": "SUCCESS", "model_id": request.model_id}


@router.get("/profiles", response_model=Dict[str, Any])
def get_routing_profiles(db: Session = Depends(get_db)):
    """Returns all task routing profiles and their current primary/fallback model assignments."""
    global_model_service.initialize(db=db)
    return global_model_service.get_routing_profiles()


@router.put("/profiles/{profile_name}", response_model=Dict[str, Any])
def update_routing_profile(profile_name: str, request: UpdateProfileRequest, db: Session = Depends(get_db)):
    """Updates the primary and fallback model cascade for a specific task profile."""
    global_model_service.initialize(db=db)
    return global_model_service.update_routing_profile(
        profile_name=profile_name,
        primary_model_id=request.primary_model_id,
        fallback_model_ids=request.fallback_model_ids,
        db=db,
    )


@router.post("/route", response_model=Dict[str, Any])
def evaluate_model_route(request: RouteQueryRequest, db: Session = Depends(get_db)):
    """Queries the Model Router to determine which model would be chosen and its fallback cascade."""
    global_model_service.initialize(db=db)
    prof = TaskProfile(request.task_profile) if request.task_profile in [e.value for e in TaskProfile] else TaskProfile.REASONING
    decision = global_model_service.router.route_task(
        task_profile=prof,
        min_context_window=request.min_context_window,
        require_local=request.require_local,
        preferred_model_id=request.preferred_model_id,
        db=db,
    )
    return decision.to_dict()


@router.post("/generate", response_model=Dict[str, Any])
async def universal_generate(request: ModelRequest, db: Session = Depends(get_db)):
    """Executes a universal model-independent generation request with automated routing and fallback."""
    global_model_service.initialize(db=db)
    try:
        response = await global_model_service.generate(request, db=db)
        return response.model_dump()
    except ModelProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code or status.HTTP_502_BAD_GATEWAY,
            detail={"error": exc.__class__.__name__, "message": exc.message, "provider_id": exc.provider_id, "model_id": exc.model_id},
        )


@router.post("/generate-for-task", response_model=Dict[str, Any])
async def generate_for_task(request: GenerateForTaskRequest, db: Session = Depends(get_db)):
    """
    End-to-end task generation:
    Integrates Skill Handler instructions + Universal Connectors Hub tool discovery + Model Router.
    """
    global_model_service.initialize(db=db)
    prof = TaskProfile(request.task_profile) if request.task_profile in [e.value for e in TaskProfile] else TaskProfile.REASONING
    try:
        response = await global_model_service.generate_with_skills_and_tools(
            prompt=request.prompt,
            task_profile=prof,
            skill_names=request.skill_names,
            discover_tools=request.discover_tools,
            max_tokens=request.max_tokens,
            db=db,
        )
        return response.model_dump()
    except ModelProviderError as exc:
        raise HTTPException(
            status_code=exc.status_code or status.HTTP_502_BAD_GATEWAY,
            detail={"error": exc.__class__.__name__, "message": exc.message},
        )


@router.get("/usage", response_model=Dict[str, Any])
def get_model_usage_metrics(limit: int = Query(50), db: Session = Depends(get_db)):
    """Returns token accounting, estimated costs, and recent model request audit logs."""
    global_model_service.initialize(db=db)
    return global_model_service.get_usage_metrics(db=db, limit=limit)
