import shutil
from typing import Any, Dict, List, Optional
from pydantic import BaseModel
from backend.app.core.config import settings
from backend.app.core.health_probes import probe_temporal_server


class ProviderStatus(BaseModel):
    name: str
    capability: str
    is_configured: bool
    model_id: Optional[str] = None
    status_label: str
    missing_fields: List[str] = []
    error_details: Optional[str] = None
    is_running: Optional[bool] = None
    runtime_status: Optional[str] = None


class ProviderRegistry:
    """Maintains truthful metadata and configuration status for model providers."""

    def __init__(self):
        self._providers: Dict[str, Dict[str, Any]] = {
            "text": {
                "name": settings.TEXT_MODEL_PROVIDER or "Unconfigured Text Provider",
                "api_key": settings.TEXT_MODEL_API_KEY,
                "capability": "TEXT_AND_PLANNING",
                "default_model": "gpt-4o",
            },
            "transcription": {
                "name": settings.TRANSCRIPTION_PROVIDER or "Local Whisper / API Provider",
                "api_key": settings.TRANSCRIPTION_API_KEY,
                "capability": "SPEECH_TO_TEXT",
                "default_model": getattr(settings, "LOCAL_WHISPER_MODEL", "base"),
            },
            "local_whisper": {
                "name": "Local Faster-Whisper (CPU INT8) / Whisper CLI",
                "api_key": "LOCAL_WHISPER",
                "capability": "LOCAL_SPEECH_TO_TEXT",
                "default_model": getattr(settings, "LOCAL_WHISPER_MODEL", "base"),
            },
            "image": {
                "name": settings.IMAGE_PROVIDER or "Unconfigured Image Provider",
                "api_key": settings.IMAGE_PROVIDER_API_KEY,
                "capability": "IMAGE_GENERATION",
                "default_model": "dall-e-3",
            },
            "video": {
                "name": settings.VIDEO_PROVIDER or "Unconfigured Video Provider",
                "api_key": settings.VIDEO_PROVIDER_API_KEY,
                "capability": "VIDEO_GENERATION",
                "default_model": "video-gen-v1",
            },
            "speech": {
                "name": settings.SPEECH_PROVIDER or "Unconfigured Speech Provider",
                "api_key": settings.SPEECH_PROVIDER_API_KEY,
                "capability": "VOICE_SYNTHESIS",
                "default_model": "eleven_multilingual_v2",
            },
            "media_engine": {
                "name": "Local FFmpeg 9.0.2 with HarfBuzz",
                "api_key": "LOCAL_BINARY",
                "capability": "MEDIA_PROCESSING",
                "default_model": "ffmpeg-9.0.2",
            },
            "workflow_engine": {
                "name": "Temporal CLI Server",
                "api_key": "LOCAL_GRPC",
                "capability": "DURABLE_WORKFLOWS",
                "default_model": "temporal-server",
            },
        }

    def get_status(self, capability_key: str) -> ProviderStatus:
        info = self._providers.get(capability_key)
        if not info:
            return ProviderStatus(
                name="Unknown",
                capability=capability_key,
                is_configured=False,
                status_label="NOT_FOUND",
                missing_fields=["ALL"],
                is_running=False,
                runtime_status="NOT_FOUND",
            )

        api_key = info.get("api_key")
        if api_key == "LOCAL_BINARY":
            ffmpeg_path = shutil.which("ffmpeg")
            installed = ffmpeg_path is not None
            return ProviderStatus(
                name=info["name"],
                capability=info["capability"],
                is_configured=installed,
                model_id=info["default_model"],
                status_label="CONFIGURED_AND_VERIFIED" if installed else "NOT_CONFIGURED",
                missing_fields=[] if installed else ["FFMPEG_BINARY"],
                is_running=installed,
                runtime_status="AVAILABLE" if installed else "MISSING",
            )

        if api_key == "LOCAL_GRPC":
            probe = probe_temporal_server(settings.TEMPORAL_ADDRESS, settings.TEMPORAL_NAMESPACE)
            return ProviderStatus(
                name=info["name"],
                capability=info["capability"],
                is_configured=bool(probe["cli_installed"] or probe["reachable"]),
                model_id=info["default_model"],
                status_label="CONFIGURED_AND_VERIFIED" if probe["cli_installed"] else "NOT_CONFIGURED",
                missing_fields=[] if probe["cli_installed"] else ["TEMPORAL_CLI"],
                error_details=None if probe["reachable"] else f"Temporal server not running at {probe['address']}",
                is_running=probe["reachable"],
                runtime_status=probe["status"],
            )

        if api_key == "LOCAL_WHISPER":
            from backend.app.modules.transcription.adapters.local_whisper import (
                LocalWhisperTranscriptionAdapter,
            )

            lw = LocalWhisperTranscriptionAdapter()
            configured = lw.is_configured()
            return ProviderStatus(
                name=info["name"],
                capability=info["capability"],
                is_configured=configured,
                model_id=info["default_model"] if configured else None,
                status_label="CONFIGURED_AND_VERIFIED" if configured else "NOT_CONFIGURED",
                missing_fields=[] if configured else ["faster-whisper (or whisper CLI)"],
                error_details=None if configured else "Local faster-whisper/whisper runtime not installed",
                is_running=configured,
                runtime_status=lw.backend_runtime.upper() if configured else "NOT_INSTALLED",
            )

        if not api_key or not api_key.strip():
            return ProviderStatus(
                name=info["name"],
                capability=info["capability"],
                is_configured=False,
                model_id=None,
                status_label="NOT_CONFIGURED",
                missing_fields=["API_KEY"],
                is_running=False,
                runtime_status="NOT_CONFIGURED",
            )

        return ProviderStatus(
            name=info["name"],
            capability=info["capability"],
            is_configured=True,
            model_id=info["default_model"],
            status_label="CONFIGURED",
            missing_fields=[],
            is_running=True,
            runtime_status="CONFIGURED",
        )

    def list_all_statuses(self) -> List[ProviderStatus]:
        return [self.get_status(k) for k in self._providers]

    def is_provider_available(self, capability_key: str) -> bool:
        return self.get_status(capability_key).is_configured
