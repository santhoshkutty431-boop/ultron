from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class ProviderCapability(BaseModel):
    provider_id: str
    provider_name: str
    supported_languages: List[str]
    word_timestamps_supported: bool
    segment_timestamps_supported: bool
    speaker_diarization_supported: bool
    max_input_size_bytes: int
    supported_formats: List[str]
    available_models: List[str]
    default_model: str
    auth_state: str  # CONFIGURED | NOT_CONFIGURED | BLOCKED_EXTERNAL
    pricing_info: str
    notes: Optional[str] = None


class TranscriptionProviderRegistry:
    """Registry managing transcription provider metadata, models, and capabilities."""

    @staticmethod
    def get_capabilities() -> Dict[str, ProviderCapability]:
        return {
            "openai_whisper": ProviderCapability(
                provider_id="openai_whisper",
                provider_name="OpenAI Whisper API",
                supported_languages=["ta", "en", "ta-en", "auto"],
                word_timestamps_supported=True,
                segment_timestamps_supported=True,
                speaker_diarization_supported=False,  # Whisper API does not provide speaker diarization natively
                max_input_size_bytes=25 * 1024 * 1024,  # 25MB limit on OpenAI API
                supported_formats=[".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".wav", ".webm"],
                available_models=["whisper-1"],
                default_model="whisper-1",
                auth_state="NOT_CONFIGURED",
                pricing_info="$0.006 / minute ($0.36 / hour)",
                notes="Official OpenAI Whisper v2 cloud API endpoint with timestamp_granularities=['word', 'segment']."
            ),
            "groq_whisper": ProviderCapability(
                provider_id="groq_whisper",
                provider_name="Groq Cloud Whisper",
                supported_languages=["ta", "en", "ta-en", "auto"],
                word_timestamps_supported=True,
                segment_timestamps_supported=True,
                speaker_diarization_supported=False,
                max_input_size_bytes=25 * 1024 * 1024,  # 25MB Groq API limit
                supported_formats=[".mp3", ".wav", ".m4a", ".ogg", ".flac", ".webm"],
                available_models=["whisper-large-v3", "whisper-large-v3-turbo"],
                default_model="whisper-large-v3",
                auth_state="NOT_CONFIGURED",
                pricing_info="Approx. $0.00067 / minute ($0.04 / hour for turbo)",
                notes="Ultra-low-latency LPU inference on open-weights Whisper Large v3."
            ),
            "local_whisper": ProviderCapability(
                provider_id="local_whisper",
                provider_name="Local Whisper CLI / faster-whisper",
                supported_languages=["ta", "en", "ta-en", "auto"],
                word_timestamps_supported=True,
                segment_timestamps_supported=True,
                speaker_diarization_supported=False,  # Standalone Whisper has no diarization without PyAnnote
                max_input_size_bytes=2 * 1024 * 1024 * 1024,  # 2GB local memory limit
                supported_formats=[".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".webm", ".mp4"],
                available_models=["tiny", "base", "small", "medium", "large-v3"],
                default_model="base",
                auth_state="NOT_CONFIGURED",
                pricing_info="$0.00 (Self-hosted local hardware compute)",
                notes="Local execution via whisper CLI or Python faster-whisper binary."
            ),
            "test_provider": ProviderCapability(
                provider_id="test_provider",
                provider_name="Isolated Deterministic Test Provider",
                supported_languages=["ta", "en", "ta-en"],
                word_timestamps_supported=True,
                segment_timestamps_supported=True,
                speaker_diarization_supported=True,  # Test fixture simulates multi-speaker tracking
                max_input_size_bytes=100 * 1024 * 1024,
                supported_formats=[".mp3", ".wav", ".m4a"],
                available_models=["deterministic-test"],
                default_model="deterministic-test",
                auth_state="CONFIGURED",
                pricing_info="$0.00 (Strictly isolated to unit & integration testing)",
                notes="Never substituted in production requests."
            )
        }
