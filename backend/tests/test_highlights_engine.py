from backend.app.modules.analysis.scene_detector import SceneCut
from backend.app.modules.highlights.engine import HighlightScoringEngine
from backend.app.modules.transcription.schemas import (
    TranscriptResult,
    TranscriptSegmentSchema,
    TranscriptWordSchema,
)


def _make_sample_segment(index: int, start: float, end: float, text: str, words_count: int = 5):
    words = []
    dur = (end - start) / words_count
    for k in range(words_count):
        w_start = start + (k * dur)
        w_end = w_start + dur
        words.append(TranscriptWordSchema(word=f"word_{k}", start_time=w_start, end_time=w_end, confidence=0.98))

    return TranscriptSegmentSchema(
        segment_index=index,
        start_time=start,
        end_time=end,
        text=text,
        language="ta-en",
        confidence=0.98,
        speaker_id="speaker_1",
        words=words
    )


def test_highlight_scoring_bilingual_cues():
    # Transcript with Tamil hook in segment 0, Tanglish insight in segment 1, punchline in segment 2
    segments = [
        _make_sample_segment(0, 0.0, 7.0, "வணக்கம் நண்பர்களே! இந்த வீடியோவில் மிக முக்கியமான ரகசியம் பார்க்க போறோம்."),
        _make_sample_segment(1, 7.0, 16.0, "Easy-ah create pannalam, how to setup step by step solren."),
        _make_sample_segment(2, 16.0, 24.0, "Mudivula final result surprise ah irukum kandippa."),
    ]
    transcript = TranscriptResult(
        language="ta-en",
        detected_language="ta-en",
        duration_seconds=24.0,
        full_text=" ".join(s.text for s in segments),
        segments=segments,
        provider_name="TestProvider"
    )

    scene_cuts = [
        SceneCut(timestamp_seconds=0.0, scene_score=1.0),
        SceneCut(timestamp_seconds=16.0, scene_score=0.45),
    ]

    engine = HighlightScoringEngine(min_duration=10.0, max_duration=30.0)
    candidates = engine.generate_candidates(transcript, scene_cuts)

    assert len(candidates) >= 1
    top_candidate = candidates[0]

    # Verify score ranges
    assert 50.0 <= top_candidate.overall_score <= 100.0
    assert 50.0 <= top_candidate.hook_score <= 100.0
    assert 50.0 <= top_candidate.retention_score <= 100.0
    assert 50.0 <= top_candidate.flow_score <= 100.0

    # Verify category and explanation
    assert top_candidate.category in ("HOOK", "STORY", "INSIGHT", "PUNCHLINE")
    assert len(top_candidate.explanation) > 10

    # Verify sentence completeness
    assert top_candidate.start_time == 0.0
    assert top_candidate.end_time in (16.0, 24.0)

    # Verify transparency rules: heuristic disclaimer present, no fake view counts
    assert "disclaimer" in top_candidate.metadata_json or "estimation_model" in top_candidate.metadata_json
    metadata_text = str(top_candidate.metadata_json).lower()
    assert "guaranteed" not in metadata_text or "not guaranteed" in metadata_text


def test_highlight_scoring_empty_transcript():
    transcript = TranscriptResult(
        language="en",
        detected_language="en",
        duration_seconds=0.0,
        full_text="",
        segments=[],
        provider_name="TestProvider"
    )
    engine = HighlightScoringEngine(min_duration=15.0, max_duration=60.0)
    candidates = engine.generate_candidates(transcript)

    assert len(candidates) == 1
    assert candidates[0].category == "HOOK"
    assert "Default opening" in candidates[0].explanation or "fallback" in candidates[0].metadata_json.get("estimation_model", "")


def test_language_specific_pacing_rules():
    from backend.app.modules.highlights.heuristics.pacing import SpeechPacingHeuristic

    pacing = SpeechPacingHeuristic()

    # 16 words spoken over 10 seconds = 1.6 words per second
    # For Tamil: 1.6 wps is ideal for agglutinative compounds, scoring 85+
    tamil_score = pacing.evaluate(total_words=16, duration_seconds=10.0, language="ta")
    assert tamil_score >= 85.0

    # For English: 1.6 wps is slow (expected 2.2-3.2 wps), scoring 60.0
    english_score = pacing.evaluate(total_words=16, duration_seconds=10.0, language="en")
    assert english_score <= 65.0

    # For Tanglish: 1.6 wps is in the hybrid acceptance range
    tanglish_score = pacing.evaluate(total_words=20, duration_seconds=10.0, language="ta-en")
    assert tanglish_score >= 85.0

