from pathlib import Path
from backend.app.modules.rendering.subtitles import SubtitleGenerator
from backend.app.modules.transcription.schemas import (
    TranscriptSegmentSchema,
    TranscriptWordSchema,
)


def test_subtitle_generator_tamil_word_highlighting(tmp_path):
    segments = [
        TranscriptSegmentSchema(
            segment_index=0,
            start_time=1.0,
            end_time=4.0,
            text="வணக்கம் நண்பர்களே இது தமிழ் சப்டைட்டில்",
            language="ta",
            words=[
                TranscriptWordSchema(word="வணக்கம்", start_time=1.0, end_time=1.8),
                TranscriptWordSchema(word="நண்பர்களே", start_time=2.0, end_time=2.8),
                TranscriptWordSchema(word="இது", start_time=2.9, end_time=3.1),
                TranscriptWordSchema(word="தமிழ்", start_time=3.2, end_time=3.6),
                TranscriptWordSchema(word="சப்டைட்டில்", start_time=3.7, end_time=4.0),
            ]
        )
    ]

    out_ass = tmp_path / "tamil_test.ass"
    SubtitleGenerator.generate_ass(
        segments=segments,
        output_ass_path=out_ass,
        clip_start_offset=1.0,  # Clip starts at 1.0s in source
        word_highlight=True
    )

    assert out_ass.is_file()
    content = out_ass.read_text(encoding="utf-8")

    assert "[Script Info]" in content
    assert "Noto Sans Tamil" in content
    # Verify relative time offset: 1.0s source -> 0.0s in clip
    assert "0:00:00.00" in content
    # Verify Tamil Unicode words preserved
    assert "வணக்கம்" in content
    assert "நண்பர்களே" in content
    # Verify word highlight ASS styling tag present
    assert "\\c&H0000FFFF" in content


def test_subtitle_generator_english_and_tanglish_fallback(tmp_path):
    # Segment without word timestamps (tests clean segment fallback)
    segments = [
        TranscriptSegmentSchema(
            segment_index=0,
            start_time=0.0,
            end_time=3.5,
            text="Welcome to Creator OS studio. Romba super ah irukku!",
            language="ta-en",
            words=[]  # No word-level timestamps
        )
    ]

    out_ass = tmp_path / "tanglish_test.ass"
    SubtitleGenerator.generate_ass(
        segments=segments,
        output_ass_path=out_ass,
        word_highlight=True  # Should fall back cleanly to segment text
    )

    content = out_ass.read_text(encoding="utf-8")
    assert "super ah irukku!" in content
    assert "Dialogue: 0,0:00:00.00,0:00:03.50" in content
