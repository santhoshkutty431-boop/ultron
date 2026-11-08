import os
import shutil
import subprocess
import tempfile
import numpy as np
from PIL import Image


def test_ffmpeg_libass_harfbuzz_tamil_shaping():
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None, "FFmpeg binary must be installed and in PATH"

    font_path = os.path.abspath("packages/fonts/NotoSansTamil.ttf")
    assert os.path.exists(font_path), "Bundled NotoSansTamil.ttf font must exist"

    with tempfile.TemporaryDirectory() as tmp_dir:
        ass_path = os.path.join(tmp_dir, "subtitles.ass")
        output_mp4 = os.path.join(tmp_dir, "output.mp4")
        frame_png = os.path.join(tmp_dir, "frame.png")

        # ASS subtitle with complex Tamil Unicode, pulli dots, vowel signs, and Tanglish
        ass_content = f"""[Script Info]
Title: Tamil Subtitle Engine Test
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans Tamil,42,&H00FFFFFF,&H000000FF,&H00110E1C,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,40,40,140,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:02.00,Default,,0,0,0,,வணக்கம்! தமிழ் அனிமேஷன்\\nஸ்ரீ கிருஷ்ணா Tanglish Video
"""
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(ass_content)

        fonts_dir_arg = os.path.dirname(font_path).replace("\\", "/").replace(":", "\\:")
        ass_file_arg = ass_path.replace("\\", "/").replace(":", "\\:")

        # 1. Render test video
        render_cmd = [
            ffmpeg_bin,
            "-f", "lavfi",
            "-i", "color=c=blue:s=720x1280:d=1",
            "-vf", f"ass='{ass_file_arg}':fontsdir='{fonts_dir_arg}'",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-t", "1",
            "-y",
            output_mp4
        ]
        res = subprocess.run(render_cmd, capture_output=True, text=True, timeout=15)
        assert res.returncode == 0, f"FFmpeg render failed: {res.stderr}"
        assert os.path.exists(output_mp4), "Rendered MP4 file must exist"

        # 2. Extract PNG frame
        extract_cmd = [
            ffmpeg_bin,
            "-ss", "00:00:00.5",
            "-i", output_mp4,
            "-vframes", "1",
            "-y",
            frame_png
        ]
        res_extract = subprocess.run(extract_cmd, capture_output=True, text=True, timeout=10)
        assert res_extract.returncode == 0, f"Frame extraction failed: {res_extract.stderr}"
        assert os.path.exists(frame_png), "Extracted PNG frame must exist"

        # 3. Analyze frame pixels
        img = Image.open(frame_png)
        w, h = img.size
        assert (w, h) == (720, 1280), f"Expected 720x1280 dimensions, got {w}x{h}"

        arr = np.array(img)
        # Check subtitle area near bottom (y: 950 to 1200)
        sub_region = arr[950:1200, 40:680]
        # Background is blue [0, 0, 255]
        diff_from_bg = np.abs(sub_region.astype(int) - np.array([0, 0, 255]))
        text_pixels = np.sum(diff_from_bg.sum(axis=2) > 50)

        assert text_pixels > 5000, f"Expected >5000 subtitle text pixels, found {text_pixels}"
