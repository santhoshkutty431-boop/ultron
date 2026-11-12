"""
CREATOR OS — Shared Edit Decision List (EDL) Domain Service
Unifies EDL creation, update, highlight-candidate linking, and project listing across
FastAPI REST endpoints and the unified 'creator-os-operator' MCP server.
"""

from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.db.models import EditDecisionList, HighlightCandidate, Project, SourceMedia, utc_now


DEFAULT_RESOLUTIONS = {
    "9:16": "720x1280",
    "16:9": "1280x720",
    "1:1": "720x720",
    "4:5": "720x900",
}


class EDLService:
    """Shared domain service for creating and managing EditDecisionList timelines."""

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def serialize(edl: EditDecisionList) -> Dict[str, Any]:
        return {
            "id": edl.id,
            "project_id": edl.project_id,
            "source_media_id": edl.source_media_id,
            "highlight_candidate_id": edl.highlight_candidate_id,
            "title": edl.title,
            "start_time": edl.start_time,
            "end_time": edl.end_time,
            "duration_seconds": edl.duration_seconds,
            "target_aspect_ratio": edl.target_aspect_ratio,
            "target_resolution": edl.target_resolution,
            "crop_x": edl.crop_x,
            "crop_y": edl.crop_y,
            "crop_width": edl.crop_width,
            "crop_height": edl.crop_height,
            "subtitle_enabled": edl.subtitle_enabled,
            "subtitle_font_name": edl.subtitle_font_name,
            "subtitle_font_size": edl.subtitle_font_size,
            "subtitle_primary_color": edl.subtitle_primary_color,
            "subtitle_outline_color": edl.subtitle_outline_color,
            "subtitle_word_highlight": edl.subtitle_word_highlight,
            "subtitle_margin_v": edl.subtitle_margin_v,
            "audio_volume": edl.audio_volume,
            "audio_normalize": edl.audio_normalize,
            "audio_ducking": edl.audio_ducking,
            "audio_fade_in": edl.audio_fade_in,
            "audio_fade_out": edl.audio_fade_out,
            "background_music_asset_id": edl.background_music_asset_id,
            "background_music_volume": edl.background_music_volume,
            "current_version": edl.current_version,
            "created_at": edl.created_at.isoformat() if edl.created_at else None,
            "updated_at": edl.updated_at.isoformat() if edl.updated_at else None,
        }

    def create_edl(
        self,
        project_id: str,
        source_media_id: str,
        highlight_candidate_id: Optional[str] = None,
        title: Optional[str] = None,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        target_aspect_ratio: str = "9:16",
        target_resolution: Optional[str] = None,
        crop_x: Optional[int] = None,
        crop_y: Optional[int] = None,
        crop_width: Optional[int] = None,
        crop_height: Optional[int] = None,
        subtitle_enabled: bool = True,
        subtitle_font_name: str = "Noto Sans Tamil",
        subtitle_font_size: int = 24,
        subtitle_primary_color: str = "&H00FFFFFF",
        subtitle_outline_color: str = "&H00000000",
        subtitle_word_highlight: bool = True,
        subtitle_margin_v: int = 120,
        audio_volume: float = 1.0,
        audio_normalize: bool = True,
        audio_ducking: bool = False,
        audio_fade_in: float = 0.2,
        audio_fade_out: float = 0.4,
        background_music_asset_id: Optional[str] = None,
        background_music_volume: float = 0.15,
        owner_id: Optional[str] = None,
    ) -> EditDecisionList:
        project = self.db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project '{project_id}' not found.")
        if owner_id and project.owner_id != owner_id:
            raise PermissionError("Forbidden: You do not own this project.")

        media = self.db.query(SourceMedia).filter(SourceMedia.id == source_media_id).first()
        if not media or media.project_id != project.id:
            raise ValueError("Source media does not belong to the specified project.")

        cand = None
        if highlight_candidate_id:
            cand = (
                self.db.query(HighlightCandidate)
                .filter(HighlightCandidate.id == highlight_candidate_id)
                .first()
            )
            if not cand or cand.project_id != project.id:
                raise ValueError("Highlight candidate does not belong to the specified project.")

        eff_start = float(start_time) if start_time is not None else (cand.start_time if cand else 0.0)
        eff_end = (
            float(end_time)
            if end_time is not None
            else (cand.end_time if cand else min(float(media.duration_seconds or 15.0), 60.0))
        )
        if eff_start < 0 or eff_end <= eff_start:
            raise ValueError("Invalid trim timestamps: start_time must be >= 0 and strictly less than end_time.")

        eff_ratio = (target_aspect_ratio or "9:16").strip()
        if eff_ratio not in {"9:16", "16:9", "1:1", "4:5"}:
            raise ValueError("target_aspect_ratio must be one of 9:16, 16:9, 1:1, 4:5.")
        eff_resolution = target_resolution or DEFAULT_RESOLUTIONS.get(eff_ratio, "720x1280")
        eff_title = (title or (cand.title if cand else "Untitled Short")).strip()

        edl = EditDecisionList(
            project_id=project.id,
            source_media_id=media.id,
            highlight_candidate_id=highlight_candidate_id,
            title=eff_title,
            start_time=eff_start,
            end_time=eff_end,
            duration_seconds=round(eff_end - eff_start, 2),
            target_aspect_ratio=eff_ratio,
            target_resolution=eff_resolution,
            crop_x=crop_x,
            crop_y=crop_y,
            crop_width=crop_width,
            crop_height=crop_height,
            subtitle_enabled=bool(subtitle_enabled),
            subtitle_font_name=subtitle_font_name,
            subtitle_font_size=int(subtitle_font_size),
            subtitle_primary_color=subtitle_primary_color,
            subtitle_outline_color=subtitle_outline_color,
            subtitle_word_highlight=bool(subtitle_word_highlight),
            subtitle_margin_v=int(subtitle_margin_v),
            audio_volume=float(audio_volume),
            audio_normalize=bool(audio_normalize),
            audio_ducking=bool(audio_ducking),
            audio_fade_in=float(audio_fade_in),
            audio_fade_out=float(audio_fade_out),
            background_music_asset_id=background_music_asset_id,
            background_music_volume=float(background_music_volume),
            current_version=0,
        )
        self.db.add(edl)
        self.db.commit()
        self.db.refresh(edl)
        return edl

    def list_project_edls(self, project_id: str) -> List[Dict[str, Any]]:
        edls = (
            self.db.query(EditDecisionList)
            .filter(EditDecisionList.project_id == project_id)
            .order_by(EditDecisionList.created_at.desc())
            .all()
        )
        return [self.serialize(e) for e in edls]
