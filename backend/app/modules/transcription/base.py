import abc
from pathlib import Path
from typing import Optional
from backend.app.modules.transcription.schemas import TranscriptResult


class TranscriptionProviderError(Exception):
    """Base exception for transcription provider failures."""
    pass


class TranscriptionNotConfiguredError(TranscriptionProviderError):
    """Raised when an external transcription provider has missing API keys or runtimes."""
    pass


class BaseTranscriptionProvider(abc.ABC):
    """Abstract contract for speech-to-text (ASR) transcription providers."""

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Provider identifier."""
        pass

    @abc.abstractmethod
    def is_configured(self) -> bool:
        """Returns True if required credentials or binaries are verified available."""
        pass

    @abc.abstractmethod
    def transcribe(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        prompt: Optional[str] = None
    ) -> TranscriptResult:
        """
        Transcribes speech from audio file with word-level timestamps and segment breakdown.
        Supports Tamil (ta), English (en), and Tanglish mixed code-switching.
        """
        pass
