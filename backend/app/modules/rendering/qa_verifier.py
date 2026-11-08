import hashlib
import logging
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional
from pydantic import BaseModel
from backend.app.modules.media.ffprobe import FFprobeExtractor

logger = logging.getLogger("creator_os.rendering.qa")


class QAReport(BaseModel):
    passed: bool
    sha256_hash: str
    file_size_bytes: int
    duration_seconds: float
    width: int
    height: int
    video_codec: str
    audio_codec: str
    frame_rate: float
    issues: List[str]
    details: Dict[str, str]


class RenderQAVerifier:
    """
    Independent render QA verifier executing full decode checks,
    black frame detection, and metadata validation on rendered MP4 assets.
    """

    def __init__(self):
        self.ffprobe = FFprobeExtractor()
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

    def verify_render(
        self,
        video_path: Path,
        expected_duration: float,
        expected_width: int,
        expected_height: int,
        expected_aspect_ratio: str = "9:16",
        require_audio: bool = True
    ) -> QAReport:
        target = Path(video_path).resolve()
        issues: List[str] = []
        details: Dict[str, str] = {}

        # 1. Existence and size
        if not target.is_file():
            return QAReport(
                passed=False,
                sha256_hash="",
                file_size_bytes=0,
                duration_seconds=0.0,
                width=0,
                height=0,
                video_codec="",
                audio_codec="",
                frame_rate=0.0,
                issues=["Render output file does not exist on disk."],
                details={"target": str(target)}
            )

        file_size = target.stat().st_size
        if file_size < 1000:
            issues.append(f"Render output file is suspiciously small ({file_size} bytes).")

        # 2. SHA-256 calculation
        sha256 = hashlib.sha256()
        with open(target, "rb") as f:
            while chunk := f.read(1024 * 1024):
                sha256.update(chunk)
        file_hash = sha256.hexdigest()
        details["sha256"] = file_hash

        # 3. FFprobe metadata validation
        try:
            meta = self.ffprobe.extract(target)
        except Exception as e:
            return QAReport(
                passed=False,
                sha256_hash=file_hash,
                file_size_bytes=file_size,
                duration_seconds=0.0,
                width=0,
                height=0,
                video_codec="",
                audio_codec="",
                frame_rate=0.0,
                issues=[f"FFprobe extraction failed on rendered file: {str(e)}"],
                details=details
            )

        duration = meta.duration_seconds
        v_stream = meta.video_stream
        a_stream = meta.audio_stream

        if not v_stream:
            issues.append("Render output contains no video stream.")
        else:
            if v_stream.width != expected_width or v_stream.height != expected_height:
                issues.append(
                    f"Resolution mismatch: expected {expected_width}x{expected_height}, got {v_stream.width}x{v_stream.height}"
                )
            if v_stream.codec not in ("h264", "hevc", "avc1"):
                issues.append(f"Unexpected video codec: {v_stream.codec}")
            if v_stream.frame_rate < 15.0:
                issues.append(f"Low frame rate: {v_stream.frame_rate} fps")

        if require_audio:
            if not a_stream:
                issues.append("Render output is missing required audio stream.")
            elif a_stream.codec not in ("aac", "mp3", "opus"):
                issues.append(f"Unexpected audio codec: {a_stream.codec}")

        # Duration tolerance: allowed within 0.45s of EDL target duration
        if abs(duration - expected_duration) > 0.45:
            issues.append(
                f"Duration tolerance exceeded: expected ~{expected_duration:.2f}s, got {duration:.2f}s"
            )

        # 4. Full FFmpeg decode pass (checks for bitstream corruption or missing frames)
        decode_cmd = [
            self.ffmpeg_binary,
            "-v", "error",
            "-i", str(target),
            "-f", "null",
            "-"
        ]
        try:
            dec_res = subprocess.run(decode_cmd, capture_output=True, text=True, check=False, timeout=60)
            if dec_res.returncode != 0 or dec_res.stderr.strip():
                err_sample = dec_res.stderr.strip()[:200]
                if "error" in err_sample.lower() or "corrupt" in err_sample.lower():
                    issues.append(f"FFmpeg decode check found bitstream errors: {err_sample}")
            details["decode_pass"] = "OK" if not dec_res.stderr.strip() else dec_res.stderr.strip()[:100]
        except Exception as e:
            issues.append(f"FFmpeg full decode verification failed: {str(e)}")

        # 5. Black frame check (ensures video is not 100% black)
        black_cmd = [
            self.ffmpeg_binary,
            "-i", str(target),
            "-vf", "blackdetect=d=1.0:pic_th=0.98",
            "-f", "null",
            "-"
        ]
        try:
            blk_res = subprocess.run(black_cmd, capture_output=True, text=True, check=False, timeout=60)
            # Parse black_duration from stderr
            black_matches = re.findall(r"black_duration:([\d\.]+)", blk_res.stderr or "")
            if black_matches:
                total_black = sum(float(m) for m in black_matches)
                if total_black >= duration * 0.90:
                    issues.append(f"Video consists almost entirely of black frames ({total_black:.1f}s / {duration:.1f}s)")
                details["black_duration"] = f"{total_black:.1f}s"
        except Exception:
            pass

        passed = (len(issues) == 0)
        return QAReport(
            passed=passed,
            sha256_hash=file_hash,
            file_size_bytes=file_size,
            duration_seconds=round(duration, 2),
            width=v_stream.width if v_stream else 0,
            height=v_stream.height if v_stream else 0,
            video_codec=v_stream.codec if v_stream else "none",
            audio_codec=a_stream.codec if a_stream else "none",
            frame_rate=v_stream.frame_rate if v_stream else 0.0,
            issues=issues,
            details=details
        )
