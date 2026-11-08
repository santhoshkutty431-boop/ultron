import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional
from backend.app.modules.media.ffprobe import FFprobeExtractor
from backend.app.modules.rendering.aspect_ratio import AspectRatioCalculator
from backend.app.modules.rendering.audio import AudioProcessor
from backend.app.modules.rendering.qa_verifier import QAReport, RenderQAVerifier
from backend.app.modules.rendering.subtitles import SubtitleGenerator
from backend.app.modules.rendering.version_manager import VersionManager

logger = logging.getLogger("creator_os.rendering.engine")


class FFmpegRenderError(Exception):
    """Raised when the FFmpeg rendering process returns a non-zero exit code."""
    pass


class RenderQAError(Exception):
    """Raised when post-render QA verification fails."""
    pass


class FFmpegRenderer:
    """
    Production video rendering engine executing multi-filter vertical reframe,
    libass HarfBuzz subtitle burn-in, audio ducking, and QA verification.
    """

    def __init__(self):
        self.ffprobe = FFprobeExtractor()
        self.qa_verifier = RenderQAVerifier()
        self.version_manager = VersionManager()
        self.ffmpeg_binary = self._resolve_ffmpeg()
        self.fonts_dir = self._resolve_fonts_dir()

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

    @staticmethod
    def _resolve_fonts_dir() -> str:
        candidates = [
            Path(__file__).resolve().parents[4] / "packages" / "fonts",
            Path("packages/fonts").resolve(),
            Path("C:/Windows/Fonts").resolve(),
        ]
        for c in candidates:
            if c.is_dir():
                return str(c)
        return str(Path.cwd())

    def render_clip(
        self,
        source_video_path: Path,
        start_time: float,
        end_time: float,
        project_id: str,
        edl_id: str,
        version_number: int,
        target_aspect_ratio: str = "9:16",
        resolution_preset: str = "720p",
        manual_crop_x: Optional[int] = None,
        manual_crop_y: Optional[int] = None,
        manual_crop_w: Optional[int] = None,
        manual_crop_h: Optional[int] = None,
        subtitle_ass_path: Optional[Path] = None,
        audio_volume: float = 1.0,
        audio_normalize: bool = True,
        audio_ducking: bool = False,
        audio_fade_in: float = 0.2,
        audio_fade_out: float = 0.4,
        bgm_path: Optional[Path] = None,
        bgm_volume: float = 0.15,
        edl_snapshot: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        source_target = Path(source_video_path).resolve()
        if not source_target.is_file():
            raise FileNotFoundError(f"Source video not found: {source_target}")

        duration = round(end_time - start_time, 2)
        if duration <= 0:
            raise ValueError(f"Invalid duration: {duration}s (start: {start_time}, end: {end_time})")

        # Extract source metadata to calculate accurate crop dimensions
        meta = self.ffprobe.extract(source_target)
        src_w = meta.video_stream.width if meta.video_stream else 1920
        src_h = meta.video_stream.height if meta.video_stream else 1080

        crop_box = AspectRatioCalculator.calculate_crop(
            source_width=src_w,
            source_height=src_h,
            target_aspect_ratio=target_aspect_ratio,
            preset=resolution_preset,
            manual_crop_x=manual_crop_x,
            manual_crop_y=manual_crop_y,
            manual_crop_w=manual_crop_w,
            manual_crop_h=manual_crop_h,
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_output = Path(tmp_dir) / f"render_v{version_number}_temp.mp4"

            # Construct video filter chain
            vf_filters = [
                f"crop={crop_box.crop_width}:{crop_box.crop_height}:{crop_box.crop_x}:{crop_box.crop_y}",
                f"scale={crop_box.target_width}:{crop_box.target_height}",
            ]

            # Subtitles filter if ASS file is provided
            if subtitle_ass_path and Path(subtitle_ass_path).is_file():
                # Escape path for FFmpeg filter syntax
                escaped_ass = str(subtitle_ass_path).replace("\\", "/").replace(":", "\\:")
                escaped_fonts = self.fonts_dir.replace("\\", "/").replace(":", "\\:")
                vf_filters.append(f"subtitles=filename='{escaped_ass}':fontsdir='{escaped_fonts}'")

            # Video filter string
            vf_str = ",".join(vf_filters)

            # Audio filter chain
            audio_args, audio_map = AudioProcessor.build_audio_filter(
                clip_duration=duration,
                volume=audio_volume,
                normalize=audio_normalize,
                fade_in=audio_fade_in,
                fade_out=audio_fade_out,
                has_bgm=bool(bgm_path and Path(bgm_path).is_file()),
                bgm_volume=bgm_volume,
                ducking=audio_ducking,
            )

            # Build safe command array (never construct shell string)
            cmd = [
                self.ffmpeg_binary,
                "-y",
                "-ss", str(round(start_time, 3)),
                "-t", str(round(duration, 3)),
                "-i", str(source_target),
            ]

            if bgm_path and Path(bgm_path).is_file():
                cmd.extend(["-i", str(bgm_path)])

            cmd.extend([
                "-vf", vf_str,
            ])
            cmd.extend(audio_args)

            cmd.extend([
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "22",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-ar", "44100",
                "-movflags", "+faststart",
                str(temp_output),
            ])

            logger.info(f"Executing FFmpeg render: {' '.join(cmd[:10])}...")
            res = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=600)

            if res.returncode != 0:
                logger.error(f"FFmpeg render failed: {res.stderr[:400]}")
                raise FFmpegRenderError(f"FFmpeg render process failed with exit code {res.returncode}: {res.stderr[:300]}")

            # Post-render Quality Assurance Verification
            qa_report = self.qa_verifier.verify_render(
                video_path=temp_output,
                expected_duration=duration,
                expected_width=crop_box.target_width,
                expected_height=crop_box.target_height,
                expected_aspect_ratio=target_aspect_ratio,
                require_audio=bool(meta.audio_stream)
            )

            if not qa_report.passed:
                err_summary = "; ".join(qa_report.issues)
                logger.error(f"Render QA failed: {err_summary}")
                raise RenderQAError(f"Render QA check failed: {err_summary}")

            # Atomically publish to immutable version directory
            published = self.version_manager.publish_version(
                project_id=project_id,
                edl_id=edl_id,
                version_number=version_number,
                temp_mp4_path=temp_output,
                qa_report=qa_report,
                edl_metadata=edl_snapshot or {}
            )

            return published
