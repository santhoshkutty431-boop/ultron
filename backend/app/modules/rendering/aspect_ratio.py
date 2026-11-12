from typing import Optional, Tuple
from pydantic import BaseModel


class CropBox(BaseModel):
    crop_x: int
    crop_y: int
    crop_width: int
    crop_height: int
    target_width: int
    target_height: int
    aspect_ratio: str


class AspectRatioCalculator:
    """Calculates crop windows and scaling dimensions for vertical, horizontal, and square video."""

    RESOLUTIONS = {
        "9:16": {"720p": (720, 1280), "1080p": (1080, 1920)},
        "16:9": {"720p": (1280, 720), "1080p": (1920, 1080)},
        "1:1": {"720p": (720, 720), "1080p": (1080, 1080)},
        "4:5": {"720p": (720, 900), "1080p": (1080, 1350)},
    }

    @classmethod
    def calculate_crop(
        cls,
        source_width: int,
        source_height: int,
        target_aspect_ratio: str = "9:16",
        preset: str = "720p",
        manual_crop_x: Optional[int] = None,
        manual_crop_y: Optional[int] = None,
        manual_crop_w: Optional[int] = None,
        manual_crop_h: Optional[int] = None,
    ) -> CropBox:
        # Determine target resolution
        res_map = cls.RESOLUTIONS.get(target_aspect_ratio, cls.RESOLUTIONS["9:16"])
        target_w, target_h = res_map.get(preset, (720, 1280))

        # Target aspect ratio as float
        target_ar = target_w / target_h
        source_ar = source_width / source_height

        # If manual crop is fully specified, validate and clamp
        if manual_crop_w and manual_crop_h:
            cw = min(manual_crop_w, source_width)
            ch = min(manual_crop_h, source_height)
            cx = max(0, min(manual_crop_x or 0, source_width - cw))
            cy = max(0, min(manual_crop_y or 0, source_height - ch))
            return CropBox(
                crop_x=cls._make_even(cx),
                crop_y=cls._make_even(cy),
                crop_width=cls._make_even(cw),
                crop_height=cls._make_even(ch),
                target_width=target_w,
                target_height=target_h,
                aspect_ratio=target_aspect_ratio
            )

        # Automatic Center Crop Fallback
        if source_ar > target_ar:
            # Source is wider than target (e.g. 16:9 source to 9:16 target)
            # Crop width, keep full height
            crop_h = source_height
            crop_w = int(crop_h * target_ar)
            crop_x = int((source_width - crop_w) / 2)
            crop_y = 0
        else:
            # Source is taller than target
            # Crop height, keep full width
            crop_w = source_width
            crop_h = int(crop_w / target_ar)
            crop_x = 0
            crop_y = int((source_height - crop_h) / 2)

        return CropBox(
            crop_x=cls._make_even(crop_x),
            crop_y=cls._make_even(crop_y),
            crop_width=cls._make_even(crop_w),
            crop_height=cls._make_even(crop_h),
            target_width=target_w,
            target_height=target_h,
            aspect_ratio=target_aspect_ratio
        )

    @staticmethod
    def _make_even(val: int) -> int:
        """H.264 macroblocks require even dimensions."""
        val = int(val)
        return val if val % 2 == 0 else val - 1
