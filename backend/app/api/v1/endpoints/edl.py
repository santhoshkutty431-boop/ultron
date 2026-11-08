from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.db.models import EditDecisionList, HighlightCandidate, Project, SourceMedia, User, utc_now
from backend.app.db.session import get_db

router = APIRouter()


class CreateEDLRequest(BaseModel):
    project_id: str
    source_media_id: str
    highlight_candidate_id: Optional[str] = None
    title: str = "Untitled Short"
    start_time: float
    end_time: float
    target_aspect_ratio: str = "9:16"
    target_resolution: str = "720x1280"
    crop_x: Optional[int] = None
    crop_y: Optional[int] = None
    crop_width: Optional[int] = None
    crop_height: Optional[int] = None
    subtitle_enabled: bool = True
    subtitle_font_name: str = "Noto Sans Tamil"
    subtitle_font_size: int = 24
    subtitle_primary_color: str = "&H00FFFFFF"
    subtitle_outline_color: str = "&H00000000"
    subtitle_word_highlight: bool = True
    subtitle_margin_v: int = 120
    audio_volume: float = 1.0
    audio_normalize: bool = True
    audio_ducking: bool = False
    audio_fade_in: float = 0.2
    audio_fade_out: float = 0.4
    background_music_asset_id: Optional[str] = None
    background_music_volume: float = 0.15


class UpdateEDLRequest(BaseModel):
    title: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    target_aspect_ratio: Optional[str] = None
    target_resolution: Optional[str] = None
    crop_x: Optional[int] = None
    crop_y: Optional[int] = None
    crop_width: Optional[int] = None
    crop_height: Optional[int] = None
    subtitle_enabled: Optional[bool] = None
    subtitle_font_size: Optional[int] = None
    subtitle_word_highlight: Optional[bool] = None
    subtitle_margin_v: Optional[int] = None
    audio_volume: Optional[float] = None
    audio_normalize: Optional[bool] = None
    audio_ducking: Optional[bool] = None
    background_music_asset_id: Optional[str] = None
    background_music_volume: Optional[float] = None


class EDLResponse(BaseModel):
    id: str
    project_id: str
    source_media_id: str
    highlight_candidate_id: Optional[str]
    title: str
    start_time: float
    end_time: float
    duration_seconds: float
    target_aspect_ratio: str
    target_resolution: str
    crop_x: Optional[int]
    crop_y: Optional[int]
    crop_width: Optional[int]
    crop_height: Optional[int]
    subtitle_enabled: bool
    subtitle_font_name: str
    subtitle_font_size: int
    subtitle_primary_color: str
    subtitle_outline_color: str
    subtitle_word_highlight: bool
    subtitle_margin_v: int
    audio_volume: float
    audio_normalize: bool
    audio_ducking: bool
    audio_fade_in: float
    audio_fade_out: float
    background_music_asset_id: Optional[str]
    background_music_volume: float
    current_version: int
    created_at: str
    updated_at: str


@router.post("", response_model=EDLResponse, status_code=status.HTTP_201_CREATED)
def create_edl(
    payload: CreateEDLRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this project.")

    media = db.query(SourceMedia).filter(SourceMedia.id == payload.source_media_id).first()
    if not media or media.project_id != project.id:
        raise HTTPException(status_code=404, detail="Source media not found in this project.")

    if payload.start_time >= payload.end_time:
        raise HTTPException(status_code=400, detail="start_time must be strictly less than end_time.")

    duration = round(payload.end_time - payload.start_time, 2)

    edl = EditDecisionList(
        project_id=project.id,
        source_media_id=media.id,
        highlight_candidate_id=payload.highlight_candidate_id,
        title=payload.title,
        start_time=payload.start_time,
        end_time=payload.end_time,
        duration_seconds=duration,
        target_aspect_ratio=payload.target_aspect_ratio,
        target_resolution=payload.target_resolution,
        crop_x=payload.crop_x,
        crop_y=payload.crop_y,
        crop_width=payload.crop_width,
        crop_height=payload.crop_height,
        subtitle_enabled=payload.subtitle_enabled,
        subtitle_font_name=payload.subtitle_font_name,
        subtitle_font_size=payload.subtitle_font_size,
        subtitle_primary_color=payload.subtitle_primary_color,
        subtitle_outline_color=payload.subtitle_outline_color,
        subtitle_word_highlight=payload.subtitle_word_highlight,
        subtitle_margin_v=payload.subtitle_margin_v,
        audio_volume=payload.audio_volume,
        audio_normalize=payload.audio_normalize,
        audio_ducking=payload.audio_ducking,
        audio_fade_in=payload.audio_fade_in,
        audio_fade_out=payload.audio_fade_out,
        background_music_asset_id=payload.background_music_asset_id,
        background_music_volume=payload.background_music_volume,
        current_version=0
    )
    db.add(edl)
    db.commit()
    db.refresh(edl)

    return _to_edl_response(edl)


@router.get("/{edl_id}", response_model=EDLResponse)
def get_edl(
    edl_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    edl = db.query(EditDecisionList).filter(EditDecisionList.id == edl_id).first()
    if not edl:
        raise HTTPException(status_code=404, detail="EDL not found.")

    project = db.query(Project).filter(Project.id == edl.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this EDL.")

    return _to_edl_response(edl)


@router.patch("/{edl_id}", response_model=EDLResponse)
def update_edl(
    edl_id: str,
    payload: UpdateEDLRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    edl = db.query(EditDecisionList).filter(EditDecisionList.id == edl_id).first()
    if not edl:
        raise HTTPException(status_code=404, detail="EDL not found.")

    project = db.query(Project).filter(Project.id == edl.project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this EDL.")

    if payload.title is not None:
        edl.title = payload.title
    if payload.start_time is not None:
        edl.start_time = payload.start_time
    if payload.end_time is not None:
        edl.end_time = payload.end_time

    if payload.start_time is not None or payload.end_time is not None:
        if edl.start_time >= edl.end_time:
            raise HTTPException(status_code=400, detail="start_time must be strictly less than end_time.")
        edl.duration_seconds = round(edl.end_time - edl.start_time, 2)

    if payload.target_aspect_ratio is not None:
        edl.target_aspect_ratio = payload.target_aspect_ratio
    if payload.target_resolution is not None:
        edl.target_resolution = payload.target_resolution
    if payload.crop_x is not None:
        edl.crop_x = payload.crop_x
    if payload.crop_y is not None:
        edl.crop_y = payload.crop_y
    if payload.crop_width is not None:
        edl.crop_width = payload.crop_width
    if payload.crop_height is not None:
        edl.crop_height = payload.crop_height

    if payload.subtitle_enabled is not None:
        edl.subtitle_enabled = payload.subtitle_enabled
    if payload.subtitle_font_size is not None:
        edl.subtitle_font_size = payload.subtitle_font_size
    if payload.subtitle_word_highlight is not None:
        edl.subtitle_word_highlight = payload.subtitle_word_highlight
    if payload.subtitle_margin_v is not None:
        edl.subtitle_margin_v = payload.subtitle_margin_v

    if payload.audio_volume is not None:
        edl.audio_volume = payload.audio_volume
    if payload.audio_normalize is not None:
        edl.audio_normalize = payload.audio_normalize
    if payload.audio_ducking is not None:
        edl.audio_ducking = payload.audio_ducking
    if payload.background_music_asset_id is not None:
        edl.background_music_asset_id = payload.background_music_asset_id
    if payload.background_music_volume is not None:
        edl.background_music_volume = payload.background_music_volume

    edl.updated_at = utc_now()
    db.commit()
    db.refresh(edl)
    return _to_edl_response(edl)


@router.get("/project/{project_id}", response_model=List[EDLResponse])
def list_project_edls(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this project.")

    edls = (
        db.query(EditDecisionList)
        .filter(EditDecisionList.project_id == project_id)
        .order_by(EditDecisionList.created_at.desc())
        .all()
    )
    return [_to_edl_response(e) for e in edls]


def _to_edl_response(e: EditDecisionList) -> EDLResponse:
    return EDLResponse(
        id=e.id,
        project_id=e.project_id,
        source_media_id=e.source_media_id,
        highlight_candidate_id=e.highlight_candidate_id,
        title=e.title,
        start_time=e.start_time,
        end_time=e.end_time,
        duration_seconds=e.duration_seconds,
        target_aspect_ratio=e.target_aspect_ratio,
        target_resolution=e.target_resolution,
        crop_x=e.crop_x,
        crop_y=e.crop_y,
        crop_width=e.crop_width,
        crop_height=e.crop_height,
        subtitle_enabled=e.subtitle_enabled,
        subtitle_font_name=e.subtitle_font_name,
        subtitle_font_size=e.subtitle_font_size,
        subtitle_primary_color=e.subtitle_primary_color,
        subtitle_outline_color=e.subtitle_outline_color,
        subtitle_word_highlight=e.subtitle_word_highlight,
        subtitle_margin_v=e.subtitle_margin_v,
        audio_volume=e.audio_volume,
        audio_normalize=e.audio_normalize,
        audio_ducking=e.audio_ducking,
        audio_fade_in=e.audio_fade_in,
        audio_fade_out=e.audio_fade_out,
        background_music_asset_id=e.background_music_asset_id,
        background_music_volume=e.background_music_volume,
        current_version=e.current_version,
        created_at=e.created_at.isoformat(),
        updated_at=e.updated_at.isoformat(),
    )
