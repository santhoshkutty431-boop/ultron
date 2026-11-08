import os
from typing import Optional
from backend.app.core.config import settings
from backend.app.modules.transcription.adapters.groq_whisper import GroqTranscriptionAdapter
from backend.app.modules.transcription.adapters.local_whisper import LocalWhisperTranscriptionAdapter
from backend.app.modules.transcription.adapters.openai_whisper import OpenAITranscriptionAdapter
from backend.app.modules.transcription.base import BaseTranscriptionProvider
from backend.app.modules.transcription.test_provider import TestTranscriptionProvider


def get_transcription_provider(
    provider_name: Optional[str] = None,
    force_test: bool = False
) -> BaseTranscriptionProvider:
    """
    Factory providing speech-to-text adapter.
    Uses real production adapters (OpenAI, Groq, LocalWhisper).
    Never substitutes TestTranscriptionProvider in production requests.
    """
    if force_test or (settings.APP_ENV == "testing" and provider_name != "production_whisper"):
        return TestTranscriptionProvider()

    # If specific provider requested:
    req = (provider_name or "").lower()
    if req in ("openai", "openai_whisper"):
        return OpenAITranscriptionAdapter()
    if req in ("groq", "groq_whisper"):
        return GroqTranscriptionAdapter()
    if req in ("local", "local_whisper"):
        return LocalWhisperTranscriptionAdapter()

    # Auto-detection among configured production providers
    openai_adapter = OpenAITranscriptionAdapter()
    if openai_adapter.is_configured():
        return openai_adapter

    groq_adapter = GroqTranscriptionAdapter()
    if groq_adapter.is_configured():
        return groq_adapter

    local_adapter = LocalWhisperTranscriptionAdapter()
    if local_adapter.is_configured():
        return local_adapter

    # Truthful unconfigured fallback: returns LocalWhisperTranscriptionAdapter which raises TranscriptionNotConfiguredError
    return local_adapter
