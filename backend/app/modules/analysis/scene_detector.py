import logging
import re
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel

logger = logging.getLogger("creator_os.analysis.scene")


class SceneCut(BaseModel):
    timestamp_seconds: float
    scene_score: float
    frame_number: Optional[int] = None


class SceneDetector:
    """Safe scene boundary detector executing FFmpeg argument array."""

    def __init__(self, threshold: float = 0.35, timeout_seconds: int = 60):
        self.threshold = threshold
        self.timeout_seconds = timeout_seconds
        self.ffmpeg_binary = self._resolve_ffmpeg()

    @staticmethod
    def _resolve_ffmpeg() -> str:
        resolved = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
        if not resolved:
            candidates = [
                r"C:\Users\Admin\AppData\Roaming\npm\ffmpeg.exe",
                r"C:\Users\Admin\tools\ffmpeg\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe",
            ]
            for c in candidates:
                if Path(c).is_file():
                    return c
        return resolved or "ffmpeg"

    def detect_scenes(self, video_path: Path) -> List[SceneCut]:
        target = Path(video_path).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Video file not found: {target}")

        # FFmpeg filter: select scene cuts greater than threshold, dump showinfo to stderr
        cmd = [
            self.ffmpeg_binary,
            "-i", str(target),
            "-vf", f"select='gt(scene,{self.threshold})',showinfo",
            "-f", "null",
            "-"
        ]

        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
                timeout=self.timeout_seconds
            )
        except subprocess.TimeoutExpired:
            logger.warning(f"Scene detection timed out after {self.timeout_seconds}s for {target}")
            return [SceneCut(timestamp_seconds=0.0, scene_score=1.0)]

        # Parse FFmpeg showinfo output
        # Example line: [Parsed_showinfo_1 @ ...] n:   1 pts:   1536 pts_time:0.1 pos: ...
        cuts: List[SceneCut] = []
        pts_pattern = re.compile(r"pts_time:\s*([\d\.]+)")
        frame_pattern = re.compile(r"n:\s*(\d+)")

        output = res.stderr or ""
        for line in output.splitlines():
            if "Parsed_showinfo" in line:
                pts_match = pts_pattern.search(line)
                frame_match = frame_pattern.search(line)
                if pts_match:
                    try:
                        ts = round(float(pts_match.group(1)), 3)
                        fn = int(frame_match.group(1)) if frame_match else None
                        cuts.append(SceneCut(timestamp_seconds=ts, scene_score=self.threshold, frame_number=fn))
                    except ValueError:
                        pass

        # Always ensure timestamp 0.0 is present as beginning of video
        if not any(c.timestamp_seconds == 0.0 for c in cuts):
            cuts.insert(0, SceneCut(timestamp_seconds=0.0, scene_score=1.0, frame_number=0))

        cuts.sort(key=lambda c: c.timestamp_seconds)
        return cuts
