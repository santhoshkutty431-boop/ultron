from pathlib import Path
from typing import List, Optional
from backend.app.modules.transcription.schemas import TranscriptSegmentSchema, TranscriptWordSchema


class SubtitleGenerator:
    """
    Generates Advanced SubStation Alpha (.ass) files with HarfBuzz complex shaping
    for bilingual Tamil, English, and Tanglish text.
    """

    DEFAULT_FONT = "Noto Sans Tamil"

    @classmethod
    def generate_ass(
        cls,
        segments: List[TranscriptSegmentSchema],
        output_ass_path: Path,
        clip_start_offset: float = 0.0,
        play_res_x: int = 720,
        play_res_y: int = 1280,
        font_name: str = "Noto Sans Tamil",
        font_size: int = 24,
        primary_color: str = "&H00FFFFFF",  # ASS BGR hex: White
        highlight_color: str = "&H0000FFFF",  # ASS BGR hex: Yellow
        outline_color: str = "&H00000000",  # Black
        margin_v: int = 120,
        word_highlight: bool = True
    ) -> Path:
        target = Path(output_ass_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)

        header = f"""[Script Info]
Title: Creator OS Studio Subtitles
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {play_res_x}
PlayResY: {play_res_y}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{primary_color},{highlight_color},{outline_color},&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,40,40,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

        dialogue_lines = []

        for seg in segments:
            # Adjust time relative to clip start offset
            seg_start = max(0.0, seg.start_time - clip_start_offset)
            seg_end = max(seg_start + 0.2, seg.end_time - clip_start_offset)

            # Check if word-level timestamps are present and enabled
            if word_highlight and seg.words and len(seg.words) > 1:
                # Generate dynamic word highlight dialogue events
                # For each word in the segment, show the full sentence with current word highlighted in yellow
                for w_idx, active_word in enumerate(seg.words):
                    w_start = max(0.0, active_word.start_time - clip_start_offset)
                    w_end = max(w_start + 0.1, active_word.end_time - clip_start_offset)

                    # Build styled line
                    word_tokens = []
                    for k, w in enumerate(seg.words):
                        if k == w_idx:
                            # Highlight active word with highlight color and slight scale
                            word_tokens.append(f"{{\\c{highlight_color}\\b1}}{w.word}{{\\r}}")
                        else:
                            word_tokens.append(w.word)

                    line_text = cls._wrap_text(" ".join(word_tokens), max_chars=36)
                    start_str = cls._format_ass_time(w_start)
                    end_str = cls._format_ass_time(w_end)
                    dialogue_lines.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{line_text}")

            else:
                # Clean segment fallback
                line_text = cls._wrap_text(seg.text.strip(), max_chars=36)
                start_str = cls._format_ass_time(seg_start)
                end_str = cls._format_ass_time(seg_end)
                dialogue_lines.append(f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{line_text}")

        content = header + "\n".join(dialogue_lines) + "\n"
        target.write_text(content, encoding="utf-8")
        return target

    @staticmethod
    def _format_ass_time(seconds: float) -> str:
        """Formats seconds as H:MM:SS.cs"""
        hrs = int(seconds // 3600)
        mins = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        cs = int(round((seconds - int(seconds)) * 100))
        if cs >= 100:
            cs = 99
        return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"

    @staticmethod
    def _wrap_text(text: str, max_chars: int = 36) -> str:
        """Wraps text with ASS line break \\N without breaking Tamil words."""
        words = text.split(" ")
        lines = []
        cur_line = []
        cur_len = 0

        for w in words:
            # Strip tags for length calculation
            clean_w = w
            if "{\\" in clean_w:
                import re
                clean_w = re.sub(r"\{.*?\}", "", w)

            if cur_len + len(clean_w) > max_chars and cur_line:
                lines.append(" ".join(cur_line))
                cur_line = [w]
                cur_len = len(clean_w)
            else:
                cur_line.append(w)
                cur_len += len(clean_w) + 1

        if cur_line:
            lines.append(" ".join(cur_line))

        return "\\N".join(lines)
