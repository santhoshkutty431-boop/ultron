"""
CREATOR OS — Platform Media Validator
Validates video and audio bitstream specifications against official YouTube Shorts
and Instagram Reels requirements prior to upload dispatch.

Strict Rule: Never silently modify or distort media. Explain validation failures
clearly and provide actionable Stage 4 re-render recommendations.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
from backend.app.core.logging import get_logger

logger = get_logger("creator_os.social.media_validator")


class MediaValidationError(ValueError):
    """Raised when media does not satisfy platform-specific specifications."""
    def __init__(self, platform: str, errors: List[str], recommendation: Optional[str] = None):
        self.platform = platform
        self.errors = errors
        self.recommendation = recommendation
        message = f"Media validation failed for {platform}: {'; '.join(errors)}"
        if recommendation:
            message += f" | Recommendation: {recommendation}"
        super().__init__(message)


@dataclass
class ValidationResult:
    is_valid: bool
    platform: str
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    recommendation: Optional[str] = None
    inspected_specs: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "platform": self.platform,
            "errors": self.errors,
            "warnings": self.warnings,
            "recommendation": self.recommendation,
            "inspected_specs": self.inspected_specs,
        }


class PlatformMediaValidator:
    """
    Enforces strict platform media specifications.
    """

    # YouTube Shorts limits
    YOUTUBE_MAX_DURATION_SECONDS = 60.5  # Official 60s with 0.5s container tolerance
    YOUTUBE_RECOMMENDED_ASPECT = "9:16"

    # Instagram Reels limits
    INSTAGRAM_MIN_DURATION_SECONDS = 3.0
    INSTAGRAM_MAX_DURATION_SECONDS = 90.0
    INSTAGRAM_MAX_FILE_SIZE_BYTES = 1024 * 1024 * 1024  # 1 GB
    INSTAGRAM_MIN_FPS = 23.0
    INSTAGRAM_MAX_FPS = 60.0

    @classmethod
    def validate_for_platform(
        cls,
        platform: str,
        duration_seconds: float,
        width: int,
        height: int,
        aspect_ratio: str,
        file_size_bytes: int,
        frame_rate: float = 30.0,
        video_codec: str = "h264",
        audio_codec: str = "aac",
    ) -> ValidationResult:
        plat = platform.upper()
        if "YOUTUBE" in plat:
            return cls.validate_youtube_shorts(
                duration_seconds=duration_seconds,
                width=width,
                height=height,
                aspect_ratio=aspect_ratio,
                file_size_bytes=file_size_bytes,
                frame_rate=frame_rate,
                video_codec=video_codec,
                audio_codec=audio_codec,
            )
        elif "INSTAGRAM" in plat:
            return cls.validate_instagram_reels(
                duration_seconds=duration_seconds,
                width=width,
                height=height,
                aspect_ratio=aspect_ratio,
                file_size_bytes=file_size_bytes,
                frame_rate=frame_rate,
                video_codec=video_codec,
                audio_codec=audio_codec,
            )
        else:
            raise ValueError(f"Unsupported destination platform for validation: {platform}")

    @classmethod
    def validate_youtube_shorts(
        cls,
        duration_seconds: float,
        width: int,
        height: int,
        aspect_ratio: str,
        file_size_bytes: int,
        frame_rate: float = 30.0,
        video_codec: str = "h264",
        audio_codec: str = "aac",
    ) -> ValidationResult:
        errors: List[str] = []
        warnings: List[str] = []
        recommendations: List[str] = []

        # 1. Duration check
        if duration_seconds > cls.YOUTUBE_MAX_DURATION_SECONDS:
            errors.append(
                f"Video duration ({duration_seconds:.2f}s) exceeds the YouTube Shorts maximum of 60.0 seconds."
            )
            recommendations.append(
                f"Trim video duration to under 60 seconds via Stage 4 FFmpegRenderer (current: {duration_seconds:.2f}s)."
            )

        if duration_seconds < 1.0:
            errors.append(f"Video duration ({duration_seconds:.2f}s) is too short (minimum 1.0s).")

        # 2. Aspect Ratio check (must be vertical: height >= width)
        if height < width:
            errors.append(
                f"YouTube Shorts requires vertical or square orientation (width={width}, height={height}). Landscape video detected."
            )
            recommendations.append(
                "Apply Stage 4 vertical 9:16 reframe crop (Smart Reframe 1080x1920) before publishing."
            )

        # Ratio calculation
        ratio_val = width / height if height > 0 else 0
        if ratio_val > 1.0:
            errors.append("Aspect ratio must not exceed 1:1 for YouTube Shorts.")

        # 3. Codecs
        v_codec = (video_codec or "").lower()
        if v_codec not in ("h264", "avc1", "libx264"):
            warnings.append(
                f"Recommended video codec is H.264 (detected: '{video_codec}'). Upload may take longer to process."
            )

        a_codec = (audio_codec or "").lower()
        if a_codec and a_codec not in ("aac", "mp4a"):
            warnings.append(
                f"Recommended audio codec is AAC (detected: '{audio_codec}')."
            )

        is_valid = len(errors) == 0
        rec_str = " | ".join(recommendations) if recommendations else None

        return ValidationResult(
            is_valid=is_valid,
            platform="YOUTUBE_SHORTS",
            errors=errors,
            warnings=warnings,
            recommendation=rec_str,
            inspected_specs={
                "duration_seconds": duration_seconds,
                "width": width,
                "height": height,
                "aspect_ratio": aspect_ratio,
                "file_size_bytes": file_size_bytes,
                "frame_rate": frame_rate,
                "video_codec": video_codec,
                "audio_codec": audio_codec,
            },
        )

    @classmethod
    def validate_instagram_reels(
        cls,
        duration_seconds: float,
        width: int,
        height: int,
        aspect_ratio: str,
        file_size_bytes: int,
        frame_rate: float = 30.0,
        video_codec: str = "h264",
        audio_codec: str = "aac",
    ) -> ValidationResult:
        errors: List[str] = []
        warnings: List[str] = []
        recommendations: List[str] = []

        # 1. Duration check (3s - 90s)
        if duration_seconds < cls.INSTAGRAM_MIN_DURATION_SECONDS:
            errors.append(
                f"Video duration ({duration_seconds:.2f}s) is shorter than Instagram Reels minimum of 3.0 seconds."
            )
            recommendations.append("Extend video length to at least 3.0s in Stage 4.")
        elif duration_seconds > cls.INSTAGRAM_MAX_DURATION_SECONDS:
            errors.append(
                f"Video duration ({duration_seconds:.2f}s) exceeds Instagram Reels maximum of 90.0 seconds."
            )
            recommendations.append("Trim video length to 90.0s or less in Stage 4.")

        # 2. Aspect ratio: Meta requires 9:16 vertical (0.5625)
        ratio_val = width / height if height > 0 else 0
        expected_ratio = 9 / 16  # 0.5625
        if abs(ratio_val - expected_ratio) > 0.05:
            errors.append(
                f"Instagram Reels requires 9:16 vertical aspect ratio (current resolution: {width}x{height}, ratio: {ratio_val:.4f})."
            )
            recommendations.append("Re-render at 1080x1920 (9:16 vertical) using Stage 4 FFmpegRenderer.")

        # 3. File size check (Max 1 GB)
        if file_size_bytes > cls.INSTAGRAM_MAX_FILE_SIZE_BYTES:
            errors.append(
                f"File size ({file_size_bytes / (1024*1024):.1f} MB) exceeds Instagram maximum of 1024 MB."
            )
            recommendations.append("Lower the CRF / bitrate during Stage 4 rendering.")

        # 4. Frame rate (23 - 60 fps)
        if frame_rate < cls.INSTAGRAM_MIN_FPS or frame_rate > cls.INSTAGRAM_MAX_FPS:
            warnings.append(
                f"Frame rate ({frame_rate:.1f} fps) outside recommended range (23-60 fps)."
            )

        # 5. Codecs
        v_codec = (video_codec or "").lower()
        if v_codec not in ("h264", "avc1", "libx264"):
            errors.append(
                f"Instagram Reels strictly requires H.264 video compression (detected: '{video_codec}')."
            )
            recommendations.append("Transcode video to H.264 via Stage 4 FFmpegRenderer.")

        is_valid = len(errors) == 0
        rec_str = " | ".join(recommendations) if recommendations else None

        return ValidationResult(
            is_valid=is_valid,
            platform="INSTAGRAM_REELS",
            errors=errors,
            warnings=warnings,
            recommendation=rec_str,
            inspected_specs={
                "duration_seconds": duration_seconds,
                "width": width,
                "height": height,
                "aspect_ratio": aspect_ratio,
                "file_size_bytes": file_size_bytes,
                "frame_rate": frame_rate,
                "video_codec": video_codec,
                "audio_codec": audio_codec,
            },
        )
