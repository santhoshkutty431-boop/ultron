import pytest
from pathlib import Path
from backend.app.modules.transcription.base import (
    TranscriptionNotConfiguredError,
    TranscriptionProviderError,
)
from backend.app.modules.transcription.whisper_adapter import WhisperTranscriptionProvider
from backend.app.modules.transcription.test_provider import TestTranscriptionProvider


def test_whisper_truthful_unconfigured_state(tmp_path):
    # Ensure without API key or local whisper binary, provider truthfully reports unconfigured
    provider = WhisperTranscriptionProvider(api_key="", local_model="base")
    provider.has_local_binary = False  # Explicitly simulate missing binary

    assert provider.is_configured() is False
    assert provider.name == "WhisperTranscriptionProvider"

    dummy_audio = tmp_path / "sample.mp3"
    dummy_audio.write_bytes(b"dummy audio content")

    with pytest.raises(TranscriptionNotConfiguredError) as exc_info:
        provider.transcribe(dummy_audio)

    assert "unconfigured" in str(exc_info.value).lower()


def test_test_transcription_provider_tamil_unicode(tmp_path):
    provider = TestTranscriptionProvider()
    assert provider.is_configured() is True
    assert provider.name == "TestTranscriptionProvider"

    tamil_audio = tmp_path / "tamil_clip.wav"
    tamil_audio.write_bytes(b"dummy wav data")

    result = provider.transcribe(tamil_audio, language="ta")
    assert result.language == "ta"
    assert result.detected_language == "ta"
    assert result.duration_seconds > 0
    assert len(result.segments) >= 2

    # Verify Tamil Unicode integrity, pulli marks, vowel signs
    first_seg = result.segments[0]
    assert "வணக்கம்" in first_seg.text
    assert "நண்பர்களே" in first_seg.text
    assert "தொழில்நுட்பம்" in first_seg.text
    assert first_seg.speaker_id == "speaker_1"

    # Verify word timestamps
    assert len(first_seg.words) > 0
    for w in first_seg.words:
        assert w.start_time <= w.end_time
        assert w.confidence > 0.90
        assert len(w.word) > 0


def test_test_transcription_provider_tanglish(tmp_path):
    provider = TestTranscriptionProvider()
    tanglish_audio = tmp_path / "tanglish_vlog.wav"
    tanglish_audio.write_bytes(b"dummy wav data")

    result = provider.transcribe(tanglish_audio, language="ta-en")
    assert result.language == "ta-en"
    assert "video-la" in result.full_text
    assert "kandippa" in result.full_text

    # Verify timing monotonicity
    prev_end = 0.0
    for seg in result.segments:
        assert seg.start_time >= prev_end or abs(seg.start_time - prev_end) < 0.5
        assert seg.end_time > seg.start_time
        prev_end = seg.end_time


def test_test_transcription_provider_english(tmp_path):
    provider = TestTranscriptionProvider()
    en_audio = tmp_path / "english_tutorial.mp3"
    en_audio.write_bytes(b"dummy mp3 data")

    result = provider.transcribe(en_audio, language="en")
    assert result.language == "en"
    assert "Creator OS" in result.full_text
    assert result.segments[0].words[0].word == "Welcome"


def test_provider_capability_registry():
    from backend.app.modules.transcription.registry import TranscriptionProviderRegistry

    caps = TranscriptionProviderRegistry.get_capabilities()
    assert "openai_whisper" in caps
    assert "groq_whisper" in caps
    assert "local_whisper" in caps
    assert "test_provider" in caps

    # Verify honest speaker diarization capability: production whisper models do NOT support native diarization
    assert caps["openai_whisper"].speaker_diarization_supported is False
    assert caps["groq_whisper"].speaker_diarization_supported is False
    assert caps["local_whisper"].speaker_diarization_supported is False
    # Only test fixture simulates multi-speaker tracking
    assert caps["test_provider"].speaker_diarization_supported is True


def test_openai_and_groq_adapters_unconfigured_truthfulness(tmp_path):
    from backend.app.modules.transcription.adapters.openai_whisper import OpenAITranscriptionAdapter
    from backend.app.modules.transcription.adapters.groq_whisper import GroqTranscriptionAdapter

    dummy_audio = tmp_path / "sample.mp3"
    dummy_audio.write_bytes(b"dummy")

    openai_adapter = OpenAITranscriptionAdapter(api_key="invalid_or_empty")
    assert openai_adapter.is_configured() is False
    with pytest.raises(TranscriptionNotConfiguredError):
        openai_adapter.transcribe(dummy_audio)

    groq_adapter = GroqTranscriptionAdapter(api_key="invalid_or_empty")
    assert groq_adapter.is_configured() is False
    with pytest.raises(TranscriptionNotConfiguredError):
        groq_adapter.transcribe(dummy_audio)


def test_audio_chunker_timestamp_reconstruction():
    from backend.app.modules.transcription.chunker import AudioChunker
    from backend.app.modules.transcription.schemas import (
        TranscriptResult,
        TranscriptSegmentSchema,
        TranscriptWordSchema,
    )

    chunk_1 = TranscriptResult(
        language="ta",
        detected_language="ta",
        duration_seconds=5.0,
        full_text="வணக்கம் நண்பர்களே",
        segments=[
            TranscriptSegmentSchema(
                segment_index=0,
                start_time=0.0,
                end_time=4.8,
                text="வணக்கம் நண்பர்களே",
                language="ta",
                words=[
                    TranscriptWordSchema(word="வணக்கம்", start_time=0.0, end_time=2.0),
                    TranscriptWordSchema(word="நண்பர்களே", start_time=2.2, end_time=4.8),
                ]
            )
        ],
        provider_name="ChunkTest"
    )

    chunk_2 = TranscriptResult(
        language="ta",
        detected_language="ta",
        duration_seconds=5.0,
        full_text="இது புதிய வீடியோ",
        segments=[
            TranscriptSegmentSchema(
                segment_index=0,
                start_time=1.0,
                end_time=4.5,
                text="இது புதிய வீடியோ",
                language="ta",
                words=[
                    TranscriptWordSchema(word="இது", start_time=1.0, end_time=2.0),
                    TranscriptWordSchema(word="புதிய", start_time=2.1, end_time=3.2),
                    TranscriptWordSchema(word="வீடியோ", start_time=3.3, end_time=4.5),
                ]
            )
        ],
        provider_name="ChunkTest"
    )

    # Chunk 1 starts at 0.0s, Chunk 2 starts at offset 4.0s (1s overlap)
    merged = AudioChunker.merge_chunk_transcripts([(chunk_1, 0.0), (chunk_2, 4.0)])

    assert len(merged.segments) == 2
    # Verify second segment offset adjusted: 1.0 + 4.0 = 5.0s, 4.5 + 4.0 = 8.5s
    assert merged.segments[1].start_time == 5.0
    assert merged.segments[1].end_time == 8.5
    assert merged.segments[1].words[0].start_time == 5.0
    assert merged.full_text == "வணக்கம் நண்பர்களே இது புதிய வீடியோ"

