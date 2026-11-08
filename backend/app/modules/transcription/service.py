import os
from pathlib import Path
from typing import Optional
from backend.app.core.config import settings
from backend.app.modules.transcription.base import BaseTranscriptionProvider
from backend.app.modules.transcription.schemas import TranscriptResult
from backend.app.modules.transcription.test_provider import TestTranscriptionProvider
from backend.app.modules.transcription.whisper_adapter import WhisperTranscriptionProvider


def get_transcription_provider(force_test: bool = False) -> BaseTranscriptionProvider:
    """
    Factory providing speech-to-text adapter.
    Uses real Whisper adapter in production/development, or isolated test adapter when requested.
    """
    if force_test or settings.APP_ENV == "testing":
        return TestTranscriptionProvider()

    whisper = WhisperTranscriptionProvider()
    if whisper.is_configured():
        return whisper

    # Truthful fallback: if no real provider is configured, return unconfigured Whisper instance
    return whisper
