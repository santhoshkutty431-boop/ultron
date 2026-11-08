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
