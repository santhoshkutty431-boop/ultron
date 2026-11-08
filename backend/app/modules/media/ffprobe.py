import fractions
import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("creator_os.ffprobe")


class FFprobeError(Exception):
    """Base exception for FFprobe analysis."""
    pass


class FFprobeNotFoundError(FFprobeError):
    """FFprobe binary was not found on system PATH."""
    pass


class FFprobeTimeoutError(FFprobeError):
    """FFprobe process execution timed out."""
    pass


class CorruptMediaFileError(FFprobeError):
    """Target media file is invalid, zero-byte, or corrupted."""
    pass


class VideoStreamMetadata(BaseModel):
    codec: str
    codec_long_name: Optional[str] = None
    profile: Optional[str] = None
    width: int
    height: int
    display_width: int
    display_height: int
    aspect_ratio: str  # e.g. "16:9", "9:16", "1:1"
    frame_rate: float
    pixel_format: Optional[str] = None
    bitrate: Optional[int] = None
    rotation: int = 0  # 0, 90, 180, 270


class AudioStreamMetadata(BaseModel):
    codec: str
    codec_long_name: Optional[str] = None
    channels: int
    channel_layout: Optional[str] = None
    sample_rate: int
    bitrate: Optional[int] = None


class MediaMetadata(BaseModel):
    file_path: str
    format_name: str
    duration_seconds: float
    file_size_bytes: int
    overall_bitrate: Optional[int] = None
    video_stream: Optional[VideoStreamMetadata] = None
    audio_stream: Optional[AudioStreamMetadata] = None
    raw_streams: List[Dict[str, Any]] = Field(default_factory=list)
    raw_format: Dict[str, Any] = Field(default_factory=dict)


class FFprobeExtractor:
    """Safe media metadata extractor using FFprobe argument array execution."""

    def __init__(self, ffprobe_binary: str = "ffprobe", timeout_seconds: int = 20):
        resolved = shutil.which(ffprobe_binary) or shutil.which(f"{ffprobe_binary}.exe")
        if not resolved:
            candidates = [
                r"C:\Users\Admin\AppData\Roaming\npm\ffprobe.exe",
                r"C:\Users\Admin\tools\ffmpeg\ffmpeg-9.0.2-essentials_build\bin\ffprobe.exe",
            ]
            for c in candidates:
                if Path(c).is_file():
                    resolved = c
                    break
        self.ffprobe_binary = resolved or ffprobe_binary
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def _parse_fps(rate_str: Optional[str]) -> float:
        if not rate_str or rate_str == "0/0":
            return 0.0
        try:
            if "/" in rate_str:
                num, den = rate_str.split("/")
                d = float(den)
                if d == 0:
                    return 0.0
                return round(float(num) / d, 3)
            return round(float(rate_str), 3)
        except Exception:
            return 0.0

    @staticmethod
    def _calculate_aspect_ratio(width: int, height: int) -> str:
        if width <= 0 or height <= 0:
            return "unknown"
        # Standard common aspect ratios with tolerance
        ratio = width / height
        if abs(ratio - (9 / 16)) < 0.05:
            return "9:16"
        elif abs(ratio - (16 / 9)) < 0.05:
            return "16:9"
        elif abs(ratio - 1.0) < 0.05:
            return "1:1"
        elif abs(ratio - (4 / 5)) < 0.05:
            return "4:5"
        elif abs(ratio - (4 / 3)) < 0.05:
            return "4:3"

        # Mathematical gcd simplification
        import math
        g = math.gcd(width, height)
        sim_w = width // g
        sim_h = height // g
        if sim_w <= 32 and sim_h <= 32:
            return f"{sim_w}:{sim_h}"
        return f"{ratio:.2f}:1"

    @staticmethod
    def _extract_rotation(stream_data: Dict[str, Any]) -> int:
        """Extract video rotation from stream tags or side_data_list."""
        # Check tags
        tags = stream_data.get("tags", {})
        if "rotate" in tags:
            try:
                return int(tags["rotate"]) % 360
            except ValueError:
                pass

        # Check side_data_list
        side_data = stream_data.get("side_data_list", [])
        for item in side_data:
            if "rotation" in item:
                try:
                    return int(item["rotation"]) % 360
                except (ValueError, TypeError):
                    pass

        return 0

    def extract(self, file_path: Path) -> MediaMetadata:
        target = Path(file_path).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Media file does not exist: {target}")

        if target.stat().st_size == 0:
            raise CorruptMediaFileError(f"Media file is empty (0 bytes): {target}")

        cmd = [
            self.ffprobe_binary,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(target)
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False
            )
        except FileNotFoundError:
            raise FFprobeNotFoundError(f"FFprobe executable '{self.ffprobe_binary}' not found on PATH.")
        except subprocess.TimeoutExpired:
            raise FFprobeTimeoutError(f"FFprobe analysis timed out after {self.timeout_seconds} seconds.")

        if result.returncode != 0 or not result.stdout.strip():
            stderr_msg = result.stderr.strip() if result.stderr else "Unknown error"
            raise CorruptMediaFileError(f"FFprobe failed to read media: {stderr_msg}")

        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError as e:
            raise CorruptMediaFileError(f"Failed to parse FFprobe JSON output: {str(e)}")

        streams = data.get("streams", [])
        fmt = data.get("format", {})

        if not streams and not fmt:
            raise CorruptMediaFileError("No media streams or format data identified.")

        duration = float(fmt.get("duration", 0.0))
        file_size = int(fmt.get("size", target.stat().st_size))
        overall_bitrate = int(fmt["bit_rate"]) if "bit_rate" in fmt else None

        video_meta: Optional[VideoStreamMetadata] = None
        audio_meta: Optional[AudioStreamMetadata] = None

        for stream in streams:
            codec_type = stream.get("codec_type")
            if codec_type == "video" and video_meta is None:
                width = int(stream.get("width", 0))
                height = int(stream.get("height", 0))
                rotation = self._extract_rotation(stream)

                # Swap display dimensions if rotated 90 or 270 degrees
                if rotation in (90, 270):
                    disp_w, disp_h = height, width
                else:
                    disp_w, disp_h = width, height

                aspect_ratio = self._calculate_aspect_ratio(disp_w, disp_h)
                fps = self._parse_fps(stream.get("r_frame_rate")) or self._parse_fps(stream.get("avg_frame_rate"))
                bitrate = int(stream["bit_rate"]) if "bit_rate" in stream and stream["bit_rate"].isdigit() else None

                video_meta = VideoStreamMetadata(
                    codec=stream.get("codec_name", "unknown"),
                    codec_long_name=stream.get("codec_long_name"),
                    profile=stream.get("profile"),
                    width=width,
                    height=height,
                    display_width=disp_w,
                    display_height=disp_h,
                    aspect_ratio=aspect_ratio,
                    frame_rate=fps,
                    pixel_format=stream.get("pix_fmt"),
                    bitrate=bitrate,
                    rotation=rotation
                )
            elif codec_type == "audio" and audio_meta is None:
                channels = int(stream.get("channels", 0))
                sample_rate = int(stream.get("sample_rate", 0))
                bitrate = int(stream["bit_rate"]) if "bit_rate" in stream and stream["bit_rate"].isdigit() else None

                audio_meta = AudioStreamMetadata(
                    codec=stream.get("codec_name", "unknown"),
                    codec_long_name=stream.get("codec_long_name"),
                    channels=channels,
                    channel_layout=stream.get("channel_layout"),
                    sample_rate=sample_rate,
                    bitrate=bitrate
                )

        return MediaMetadata(
            file_path=str(target),
            format_name=fmt.get("format_name", "unknown"),
            duration_seconds=duration,
            file_size_bytes=file_size,
            overall_bitrate=overall_bitrate,
            video_stream=video_meta,
            audio_stream=audio_meta,
            raw_streams=streams,
            raw_format=fmt
        )
