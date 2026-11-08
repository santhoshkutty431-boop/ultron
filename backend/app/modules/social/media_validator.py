"""
CREATOR OS — Platform Media Validator
Validates video and audio bitstream specifications against official YouTube Shorts
and Instagram Reels requirements prior to upload dispatch.

Strict Rules:
  - Never silently modify, crop, transcode, or distort approved media.
  - Explain validation failures clearly and offer an explicit Stage 4 re-render.
  - YouTube Shorts supports up to 180s (3 minutes) for vertical/square video,
    with rights-handling warnings for >60s third-party claimed audio.
  - Local inspection cannot claim copyright clearance.
  - Instagram Reels supports MP4/MOV, H.264 & HEVC, AAC audio (44.1/48kHz),
    23-60 FPS, 3s-900s (up to 15m), max 1GB, recommended 9:16 vertical export.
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
    rights_notice: Optional[str] = None
    recommendation: Optional[str] = None
    inspected_specs: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "platform": self.platform,
            "errors": self.errors,
            "warnings": self.warnings,
            "rights_notice": self.rights_notice,
            "recommendation": self.recommendation,
            "inspected_specs": self.inspected_specs,
        }


class PlatformMediaValidator:
    """
    Enforces official platform media specifications according to current rules.
    """

    # YouTube Shorts limits (Current rules: up to 3 minutes / 180s for square or vertical video)
    YOUTUBE_MAX_DURATION_SECONDS = 180.5  # 3 minutes with 0.5s container tolerance
    YOUTUBE_SHORTS_CLAIMED_AUDIO_LIMIT = 60.0  # 1-minute audio claims policy limit
    YOUTUBE_RECOMMENDED_ASPECT = "9:16"

    # Instagram Reels limits (Current Meta Graph API rules)
    INSTAGRAM_MIN_DURATION_SECONDS = 3.0
    INSTAGRAM_MAX_DURATION_SECONDS = 900.0  # Up to 15 minutes supported by API
    INSTAGRAM_RECOMMENDED_MAX_DURATION = 90.0  # 90s recommended for feed recommendation algorithms
    INSTAGRAM_MAX_FILE_SIZE_BYTES = 1024 * 1024 * 1024  # 1 GB
    INSTAGRAM_MIN_FPS = 23.0
    INSTAGRAM_MAX_FPS = 60.0
    INSTAGRAM_SUPPORTED_SAMPLE_RATES = (44100, 48000)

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
        audio_sample_rate: Optional[int] = 48000,
        container_format: Optional[str] = "mp4",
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
                container_format=container_format,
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
                audio_sample_rate=audio_sample_rate,
                container_format=container_format,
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
        container_format: Optional[str] = "mp4",
    ) -> ValidationResult:
        errors: List[str] = []
        warnings: List[str] = []
        recommendations: List[str] = []
        rights_notice: Optional[str] = None

        # 1. Duration check (Current rule: square or vertical videos up to 180s / 3 minutes)
        if duration_seconds > cls.YOUTUBE_MAX_DURATION_SECONDS:
            errors.append(
                f"Video duration ({duration_seconds:.2f}s) exceeds the YouTube Shorts maximum of 180.0 seconds (3 minutes)."
            )
            recommendations.append(
                f"Trim video duration to under 180 seconds via Stage 4 FFmpegRenderer (current: {duration_seconds:.2f}s)."
            )

        if duration_seconds < 1.0:
            errors.append(f"Video duration ({duration_seconds:.2f}s) is too short (minimum 1.0s).")

        # 2. Rights-handling warning for Shorts > 60 seconds
        if duration_seconds > cls.YOUTUBE_SHORTS_CLAIMED_AUDIO_LIMIT and duration_seconds <= cls.YOUTUBE_MAX_DURATION_SECONDS:
            warnings.append(
                f"Video duration ({duration_seconds:.1f}s) exceeds 60 seconds. YouTube Shorts allows up to 180s for square/vertical video, "
                "but third-party claimed audio tracks or Shorts Sound Library selections may result in Content ID claims, muting, or revenue restrictions. "
                "Note: Local inspection cannot claim external copyright clearance. Use original or cleared production audio."
            )
            rights_notice = (
                "RIGHTS NOTICE: Shorts > 60s require original audio or fully licensed commercial tracks. "
                "YouTube policies apply Content ID muting on claimed sound library tracks exceeding 1 minute."
            )

        # 3. Orientation & Aspect Ratio check (must be vertical: height >= width, or square 1:1)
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
            errors.append("Aspect ratio must not exceed 1:1 for YouTube Shorts (vertical or square required).")

        # 4. Codecs & Container
        v_codec = (video_codec or "").lower()
        if v_codec not in ("h264", "avc1", "libx264"):
            warnings.append(
                f"Recommended video codec is H.264 (detected: '{video_codec}'). Processing may be delayed by YouTube transcoding."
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
            rights_notice=rights_notice,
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
                "container_format": container_format,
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
        audio_sample_rate: Optional[int] = 48000,
        container_format: Optional[str] = "mp4",
    ) -> ValidationResult:
        errors: List[str] = []
        warnings: List[str] = []
        recommendations: List[str] = []

        # 1. Duration check (3s minimum up to 15m / 900s supported by Meta Graph API)
        if duration_seconds < cls.INSTAGRAM_MIN_DURATION_SECONDS:
            errors.append(
                f"Video duration ({duration_seconds:.2f}s) is shorter than Instagram Reels minimum of 3.0 seconds."
            )
            recommendations.append("Extend video length to at least 3.0s via Stage 4 FFmpegRenderer.")
        elif duration_seconds > cls.INSTAGRAM_MAX_DURATION_SECONDS:
            errors.append(
                f"Video duration ({duration_seconds:.2f}s) exceeds the maximum Instagram Reels publishing limit of 15 minutes (900 seconds)."
            )
            recommendations.append("Trim video length to under 900.0s via Stage 4 FFmpegRenderer.")
        elif duration_seconds > cls.INSTAGRAM_RECOMMENDED_MAX_DURATION:
            warnings.append(
                f"Video duration ({duration_seconds:.1f}s) exceeds 90 seconds. While Meta Graph API supports Reels up to 15 minutes, "
                "reels longer than 90 seconds may receive reduced algorithmic distribution in the Instagram Reels recommendation feed."
            )

        # 2. Aspect Ratio: Meta supports ratios between 0.01:1 and 10:1 (for Reels feed, ratios between 4:5 [0.8] and 9:16 [0.5625] are standard)
        ratio_val = width / height if height > 0 else 0
        expected_ratio = 9 / 16  # 0.5625

        if ratio_val <= 0 or ratio_val > 10.0:
            errors.append(f"Invalid dimensions: {width}x{height}.")
        elif abs(ratio_val - expected_ratio) > 0.05:
            # Not strict 9:16, but supported by Meta
            warnings.append(
                f"Aspect ratio ({width}x{height}, ratio: {ratio_val:.4f}) is supported by Meta publishing, "
                "but 9:16 vertical (1080x1920) is strongly recommended for full-screen Reels playback without black letterboxing."
            )
            recommendations.append(
                "For optimal mobile playback, create a new Stage 4 9:16 vertical render (1080x1920) using Smart Reframe."
            )

        # 3. File size check (Max 1 GB)
        if file_size_bytes > cls.INSTAGRAM_MAX_FILE_SIZE_BYTES:
            errors.append(
                f"File size ({file_size_bytes / (1024*1024):.1f} MB) exceeds Instagram maximum of 1024 MB (1 GB)."
            )
            recommendations.append("Lower the CRF / bitrate or downscale resolution via Stage 4 FFmpegRenderer.")

        # 4. Frame rate (23.0 - 60.0 fps)
        if frame_rate < cls.INSTAGRAM_MIN_FPS or frame_rate > cls.INSTAGRAM_MAX_FPS:
            warnings.append(
                f"Frame rate ({frame_rate:.1f} fps) is outside recommended range (23-60 fps)."
            )

        # 5. Video Codecs: Meta supports H.264 and HEVC (H.265)
        v_codec = (video_codec or "").lower()
        if v_codec not in ("h264", "avc1", "libx264", "hevc", "h265", "libx265"):
            errors.append(
                f"Instagram Reels requires H.264 or HEVC video compression (detected: '{video_codec}')."
            )
            recommendations.append("Transcode video to H.264 or HEVC via Stage 4 FFmpegRenderer.")

        # 6. Audio Codec: AAC required
        a_codec = (audio_codec or "").lower()
        if a_codec and a_codec not in ("aac", "mp4a"):
            errors.append(
                f"Instagram Reels requires AAC audio encoding (detected: '{audio_codec}')."
            )
            recommendations.append("Encode audio track as AAC via Stage 4 FFmpegRenderer.")

        # 7. Audio Sample Rate (44.1 kHz or 48 kHz recommended)
        if audio_sample_rate and audio_sample_rate not in cls.INSTAGRAM_SUPPORTED_SAMPLE_RATES:
            warnings.append(
                f"Audio sample rate ({audio_sample_rate} Hz) is outside recommended sample rates (44100 Hz or 48000 Hz)."
            )

        # 8. Container Format: MP4 or MOV
        c_fmt = (container_format or "mp4").lower().lstrip(".")
        if c_fmt not in ("mp4", "mov", "quicktime"):
            warnings.append(
                f"Container format '{container_format}' may not be supported by Meta Graph API. MP4 or MOV is recommended."
            )

        is_valid = len(errors) == 0
        rec_str = " | ".join(recommendations) if recommendations else None

        return ValidationResult(
            is_valid=is_valid,
            platform="INSTAGRAM_REELS",
            errors=errors,
            warnings=warnings,
            rights_notice=None,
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
                "audio_sample_rate": audio_sample_rate,
                "container_format": container_format,
            },
        )
