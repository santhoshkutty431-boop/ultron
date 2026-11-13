import os
import subprocess
from pathlib import Path

srt_path = Path("storage/audio_scratch/ep1_subtitles.srt").resolve().as_posix()
# In ffmpeg subtitles filter on Windows, colons in drive letters (C:) must be escaped
escaped_srt = srt_path.replace(":", r"\:")

input_video = "storage/episodes/family_affair_ep01/final_30s_tamil_audio.mp4"
output_video = "storage/episodes/family_affair_ep01/final_30s_tamil_master.mp4"

style = "Fontname=Arial,Fontsize=17,PrimaryColour=&H00FFFFFF,BackColour=&H80000000,BorderStyle=3,Outline=1,Shadow=0,MarginV=50"
vf = f"subtitles='{escaped_srt}':force_style='{style}'"

cmd = [
    "ffmpeg", "-y",
    "-i", input_video,
    "-vf", vf,
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-b:v", "3500k",
    "-c:a", "copy",
    "-t", "30.0",
    output_video
]

print("Running command:", " ".join(cmd))
res = subprocess.run(cmd, capture_output=True, text=True)
if res.returncode != 0:
    print("FFmpeg error:", res.stderr)
else:
    print("Successfully produced final master with Tamil audio and burned subtitles:", output_video)
    print("File size:", os.path.getsize(output_video), "bytes")
