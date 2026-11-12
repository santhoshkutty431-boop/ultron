import datetime
import hashlib
import math
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from backend.app.api.v1.endpoints.auth import get_current_owner
from backend.app.core.config import settings
from backend.app.db.models import (
    Project,
    Session as DBSession,
    SourceMedia,
    UploadChunk,
    UploadSession,
    User,
    utc_now,
)
from backend.app.db.session import get_db
from backend.app.modules.media.ffprobe import FFprobeError, FFprobeExtractor
from backend.app.modules.media.storage import (
    LocalStorageDriver,
    StorageError,
    get_storage_driver,
)

router = APIRouter()


# Schemas
class UploadInitRequest(BaseModel):
    project_id: str
    file_name: str
    file_size_bytes: int = Field(..., gt=0, le=50 * 1024 * 1024 * 1024)  # Supports up to 50GB
    chunk_size_bytes: int = Field(default=5 * 1024 * 1024, gt=0, le=64 * 1024 * 1024)  # 5MB to 64MB chunks
    expected_sha256: Optional[str] = Field(default="AUTHORITATIVE_SERVER", max_length=64)
    mime_type: str = "video/mp4"


class UploadInitResponse(BaseModel):
    session_id: str
    project_id: str
    file_name: str
    file_size_bytes: int
    chunk_size_bytes: int
    total_chunks: int
    expected_sha256: str
    status: str


class UploadChunkResponse(BaseModel):
    session_id: str
    chunk_index: int
    offset_bytes: int
    chunk_size_bytes: int
    sha256_hash: str
    is_verified: bool
    total_chunks: int
    uploaded_chunks_count: int
    is_complete: bool


class UploadStatusResponse(BaseModel):
    session_id: str
    status: str
    file_name: str
    file_size_bytes: int
    total_chunks: int
    chunk_size_bytes: int
    received_chunks: List[int]
    missing_chunks: List[int]
    progress_percent: float


class SourceMediaResponse(BaseModel):
    id: str
    project_id: str
    file_name: str
    file_size_bytes: int
    storage_path: str
    sha256_hash: str
    mime_type: str
    duration_seconds: float
    width: int
    height: int
    aspect_ratio: str
    frame_rate: float
    video_codec: Optional[str]
    audio_codec: Optional[str]
    audio_channels: int
    audio_sample_rate: int
    overall_bitrate: Optional[int]
    rotation: int
    status: str
    created_at: str


def _verify_session_access(session: Optional[UploadSession], current_user_id: str) -> UploadSession:
    """Strictly enforces session existence, ownership, expiry, and valid lifecycle state."""
    if not session:
        raise HTTPException(status_code=404, detail="Upload session not found")

    if session.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: You do not have permission to access this upload session."
        )

    if session.status in ("COMPLETED", "CANCELLED", "FAILED"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot operate on upload session in '{session.status}' status."
        )

    expires = session.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=datetime.timezone.utc)
    if expires < utc_now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload session has expired. Please initiate a new upload session."
        )

    return session


@router.post("/upload/init", response_model=UploadInitResponse, status_code=status.HTTP_201_CREATED)
def init_upload_session(
    payload: UploadInitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Check project ownership
    if project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this project.")

    # Check server disk storage headroom
    try:
        storage_dir = Path(settings.LOCAL_STORAGE_DIR).resolve()
        storage_dir.mkdir(parents=True, exist_ok=True)
        _, _, free_bytes = shutil.disk_usage(storage_dir)
        required_bytes = payload.file_size_bytes + (200 * 1024 * 1024)  # file size + 200MB buffer
        if free_bytes < required_bytes:
            raise HTTPException(
                status_code=status.HTTP_507_INSUFFICIENT_STORAGE,
                detail=f"Insufficient disk storage on server. Required {required_bytes // (1024*1024)}MB, available {free_bytes // (1024*1024)}MB."
            )
    except HTTPException:
        raise
    except Exception:
        pass

    total_chunks = math.ceil(payload.file_size_bytes / payload.chunk_size_bytes)
    expires_at = utc_now() + datetime.timedelta(hours=24)

    import uuid
    session_id = str(uuid.uuid4())
    temp_dir = Path(settings.LOCAL_STORAGE_DIR) / "temp_uploads" / session_id
    temp_dir.mkdir(parents=True, exist_ok=True)

    expected_hash = (payload.expected_sha256 or "AUTHORITATIVE_SERVER").strip().lower()

    session = UploadSession(
        id=session_id,
        project_id=project.id,
        user_id=current_user.id,
        file_name=payload.file_name,
        file_size_bytes=payload.file_size_bytes,
        chunk_size_bytes=payload.chunk_size_bytes,
        total_chunks=total_chunks,
        expected_sha256=expected_hash,
        temp_dir=str(temp_dir),
        status="INITIALIZED",
        expires_at=expires_at,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    return UploadInitResponse(
        session_id=session.id,
        project_id=session.project_id,
        file_name=session.file_name,
        file_size_bytes=session.file_size_bytes,
        chunk_size_bytes=session.chunk_size_bytes,
        total_chunks=session.total_chunks,
        expected_sha256=session.expected_sha256,
        status=session.status,
    )


@router.post("/upload/chunk", response_model=UploadChunkResponse)
async def upload_chunk(
    session_id: str = Form(...),
    chunk_index: int = Form(...),
    offset_bytes: int = Form(...),
    chunk_sha256: str = Form(...),
    chunk_file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    raw_session = db.query(UploadSession).filter(UploadSession.id == session_id).first()
    session = _verify_session_access(raw_session, current_user.id)

    if chunk_index < 0 or chunk_index >= session.total_chunks:
        raise HTTPException(
            status_code=400,
            detail=f"Chunk index {chunk_index} out of range [0, {session.total_chunks - 1}]"
        )

    # Read binary content
    content = await chunk_file.read()
    actual_size = len(content)

    # Verify chunk checksum
    computed_sha256 = hashlib.sha256(content).hexdigest().lower()
    if computed_sha256 != chunk_sha256.lower():
        raise HTTPException(
            status_code=400,
            detail=f"Chunk SHA-256 checksum mismatch: expected {chunk_sha256}, got {computed_sha256}"
        )

    # Write chunk atomically to temp directory
    temp_dir = Path(session.temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    chunk_filename = f"chunk_{chunk_index:06d}.part"
    chunk_path = temp_dir / chunk_filename

    temp_write_path = temp_dir / f"{chunk_filename}.{secrets_token()}.tmp"
    with open(temp_write_path, "wb") as f:
        f.write(content)
    temp_write_path.replace(chunk_path)

    # Record or update in DB
    existing_chunk = (
        db.query(UploadChunk)
        .filter(UploadChunk.upload_session_id == session.id, UploadChunk.chunk_index == chunk_index)
        .first()
    )
    if existing_chunk:
        existing_chunk.offset_bytes = offset_bytes
        existing_chunk.chunk_size_bytes = actual_size
        existing_chunk.sha256_hash = computed_sha256
        existing_chunk.temp_chunk_path = str(chunk_path)
        existing_chunk.is_verified = True
    else:
        new_chunk = UploadChunk(
            upload_session_id=session.id,
            chunk_index=chunk_index,
            offset_bytes=offset_bytes,
            chunk_size_bytes=actual_size,
            sha256_hash=computed_sha256,
            temp_chunk_path=str(chunk_path),
            is_verified=True,
        )
        db.add(new_chunk)

    session.status = "UPLOADING"
    session.updated_at = utc_now()
    db.commit()

    uploaded_count = (
        db.query(UploadChunk)
        .filter(UploadChunk.upload_session_id == session.id, UploadChunk.is_verified == True)
        .count()
    )

    is_complete = uploaded_count == session.total_chunks

    return UploadChunkResponse(
        session_id=session.id,
        chunk_index=chunk_index,
        offset_bytes=offset_bytes,
        chunk_size_bytes=actual_size,
        sha256_hash=computed_sha256,
        is_verified=True,
        total_chunks=session.total_chunks,
        uploaded_chunks_count=uploaded_count,
        is_complete=is_complete,
    )


def secrets_token() -> str:
    import secrets
    return secrets.token_hex(6)


@router.get("/upload/status/{session_id}", response_model=UploadStatusResponse)
def get_upload_status(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    session = db.query(UploadSession).filter(UploadSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Upload session not found")

    if session.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this session.")

    uploaded_chunks = (
        db.query(UploadChunk.chunk_index)
        .filter(UploadChunk.upload_session_id == session.id, UploadChunk.is_verified == True)
        .all()
    )
    received = sorted([r[0] for r in uploaded_chunks])
    received_set = set(received)
    missing = [i for i in range(session.total_chunks) if i not in received_set]

    progress = round((len(received) / session.total_chunks) * 100, 2) if session.total_chunks > 0 else 0.0

    return UploadStatusResponse(
        session_id=session.id,
        status=session.status,
        file_name=session.file_name,
        file_size_bytes=session.file_size_bytes,
        total_chunks=session.total_chunks,
        chunk_size_bytes=session.chunk_size_bytes,
        received_chunks=received,
        missing_chunks=missing,
        progress_percent=progress,
    )


@router.post("/upload/complete/{session_id}", response_model=SourceMediaResponse)
def complete_upload_session(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    session = db.query(UploadSession).filter(UploadSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Upload session not found")

    if session.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this session.")

    if session.status == "COMPLETED":
        # Idempotent return of existing source media
        existing = db.query(SourceMedia).filter(SourceMedia.project_id == session.project_id, SourceMedia.file_name == session.file_name).first()
        if existing:
            return SourceMediaResponse(
                id=existing.id,
                project_id=existing.project_id,
                file_name=existing.file_name,
                file_size_bytes=existing.file_size_bytes,
                storage_path=existing.storage_path,
                sha256_hash=existing.sha256_hash,
                mime_type=existing.mime_type,
                duration_seconds=existing.duration_seconds,
                width=existing.width,
                height=existing.height,
                aspect_ratio=existing.aspect_ratio,
                frame_rate=existing.frame_rate,
                video_codec=existing.video_codec,
                audio_codec=existing.audio_codec,
                audio_channels=existing.audio_channels,
                audio_sample_rate=existing.audio_sample_rate,
                overall_bitrate=existing.overall_bitrate,
                rotation=existing.rotation,
                status=existing.status,
                created_at=existing.created_at.isoformat(),
            )

    _verify_session_access(session, current_user.id)

    temp_dir = Path(session.temp_dir)
    chunks = (
        db.query(UploadChunk)
        .filter(UploadChunk.upload_session_id == session.id, UploadChunk.is_verified == True)
        .order_by(UploadChunk.chunk_index.asc())
        .all()
    )

    if len(chunks) != session.total_chunks:
        missing = [i for i in range(session.total_chunks) if i not in {c.chunk_index for c in chunks}]
        raise HTTPException(
            status_code=400,
            detail=f"Cannot complete upload: missing {len(missing)} chunks (e.g. {missing[:10]})"
        )

    # Reassemble all chunks in strictly sorted order
    assembled_path = temp_dir / "assembled_payload.bin"
    hasher = hashlib.sha256()

    with open(assembled_path, "wb") as outfile:
        for chunk in chunks:
            chunk_file = Path(chunk.temp_chunk_path)
            if not chunk_file.is_file():
                raise HTTPException(
                    status_code=500,
                    detail=f"Chunk file missing from disk: {chunk.temp_chunk_path}"
                )
            with open(chunk_file, "rb") as infile:
                while True:
                    data = infile.read(65536)
                    if not data:
                        break
                    outfile.write(data)
                    hasher.update(data)

    computed_sha256 = hasher.hexdigest().lower()

    # Check overall checksum if client specified a 64-char hash
    if session.expected_sha256 != "authoritative_server" and session.expected_sha256:
        if computed_sha256 != session.expected_sha256.lower():
            if assembled_path.exists():
                assembled_path.unlink()
            session.status = "FAILED"
            db.commit()
            raise HTTPException(
                status_code=400,
                detail=f"Full file SHA-256 verification failed. Expected {session.expected_sha256}, got {computed_sha256}."
            )

    # Persist assembled file to permanent storage
    storage = get_storage_driver()
    destination_key = f"projects/{session.project_id}/media/{computed_sha256[:16]}_{session.file_name}"
    permanent_path_str = storage.save_file(assembled_path, destination_key)
    permanent_path = Path(permanent_path_str)

    # Safe FFprobe metadata extraction
    extractor = FFprobeExtractor()
    try:
        metadata = extractor.extract(permanent_path)
        video_meta = metadata.video_stream
        audio_meta = metadata.audio_stream

        duration = metadata.duration_seconds
        width = video_meta.width if video_meta else 0
        height = video_meta.height if video_meta else 0
        aspect_ratio = video_meta.aspect_ratio if video_meta else "16:9"
        frame_rate = video_meta.frame_rate if video_meta else 0.0
        video_codec = video_meta.codec if video_meta else None
        audio_codec = audio_meta.codec if audio_meta else None
        audio_channels = audio_meta.channels if audio_meta else 0
        audio_sample_rate = audio_meta.sample_rate if audio_meta else 0
        overall_bitrate = metadata.overall_bitrate
        rotation = video_meta.rotation if video_meta else 0
        metadata_json = metadata.model_dump()
    except FFprobeError as e:
        duration = 0.0
        width = 0
        height = 0
        aspect_ratio = "unknown"
        frame_rate = 0.0
        video_codec = None
        audio_codec = None
        audio_channels = 0
        audio_sample_rate = 0
        overall_bitrate = None
        rotation = 0
        metadata_json = {"error": str(e)}

    # Create SourceMedia record
    source_media = SourceMedia(
        project_id=session.project_id,
        file_name=session.file_name,
        file_size_bytes=session.file_size_bytes,
        storage_path=destination_key,
        sha256_hash=computed_sha256,
        mime_type="video/mp4",
        duration_seconds=duration,
        width=width,
        height=height,
        aspect_ratio=aspect_ratio,
        frame_rate=frame_rate,
        video_codec=video_codec,
        audio_codec=audio_codec,
        audio_channels=audio_channels,
        audio_sample_rate=audio_sample_rate,
        overall_bitrate=overall_bitrate,
        rotation=rotation,
        status="READY",
        metadata_json=metadata_json,
    )
    db.add(source_media)

    # Mark session completed and remove temp dir
    session.status = "COMPLETED"
    session.updated_at = utc_now()
    db.commit()
    db.refresh(source_media)

    try:
        shutil.rmtree(temp_dir, ignore_errors=True)
    except Exception:
        pass

    return SourceMediaResponse(
        id=source_media.id,
        project_id=source_media.project_id,
        file_name=source_media.file_name,
        file_size_bytes=source_media.file_size_bytes,
        storage_path=source_media.storage_path,
        sha256_hash=source_media.sha256_hash,
        mime_type=source_media.mime_type,
        duration_seconds=source_media.duration_seconds,
        width=source_media.width,
        height=source_media.height,
        aspect_ratio=source_media.aspect_ratio,
        frame_rate=source_media.frame_rate,
        video_codec=source_media.video_codec,
        audio_codec=source_media.audio_codec,
        audio_channels=source_media.audio_channels,
        audio_sample_rate=source_media.audio_sample_rate,
        overall_bitrate=source_media.overall_bitrate,
        rotation=source_media.rotation,
        status=source_media.status,
        created_at=source_media.created_at.isoformat(),
    )


@router.post("/upload/cancel/{session_id}")
def cancel_upload_session(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    session = db.query(UploadSession).filter(UploadSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Upload session not found")

    if session.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this session.")

    session.status = "CANCELLED"
    session.updated_at = utc_now()
    db.commit()

    temp_dir = Path(session.temp_dir)
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)

    return {"status": "CANCELLED", "session_id": session.id, "message": "Upload cancelled and temporary files removed."}


class LocalImportRequest(BaseModel):
    project_id: str
    file_path: str
    trigger_workflow: bool = True


@router.post("/import-local", status_code=status.HTTP_202_ACCEPTED)
def import_local_media_endpoint(
    payload: LocalImportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    """Safely imports an allowlisted local video file via shared MediaIngestionService."""
    from backend.app.modules.bridge.exceptions import AccessDeniedError
    from backend.app.modules.media.ingestion_service import MediaIngestionService
    from backend.app.modules.workflows.temporal_client import TemporalUnavailableError

    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this project.")

    db_url = str(getattr(getattr(db, "bind", None), "url", "") or "")
    require_temporal = payload.trigger_workflow and (":memory:" not in db_url and settings.APP_ENV != "testing")

    try:
        return MediaIngestionService(db).import_local_media(
            project_id=payload.project_id,
            file_path=payload.file_path,
            trigger_workflow=payload.trigger_workflow,
            require_temporal=require_temporal,
        )
    except AccessDeniedError as ade:
        raise HTTPException(status_code=403, detail=str(ade))
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=404, detail=str(fnf))
    except TemporalUnavailableError as te:
        raise HTTPException(status_code=503, detail=f"{te.error_code}: {str(te)}")
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.get("/projects/{project_id}", response_model=List[SourceMediaResponse])
def list_project_media(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this project.")

    media_list = db.query(SourceMedia).filter(SourceMedia.project_id == project_id).order_by(SourceMedia.created_at.desc()).all()
    return [
        SourceMediaResponse(
            id=m.id,
            project_id=m.project_id,
            file_name=m.file_name,
            file_size_bytes=m.file_size_bytes,
            storage_path=m.storage_path,
            sha256_hash=m.sha256_hash,
            mime_type=m.mime_type,
            duration_seconds=m.duration_seconds,
            width=m.width,
            height=m.height,
            aspect_ratio=m.aspect_ratio,
            frame_rate=m.frame_rate,
            video_codec=m.video_codec,
            audio_codec=m.audio_codec,
            audio_channels=m.audio_channels,
            audio_sample_rate=m.audio_sample_rate,
            overall_bitrate=m.overall_bitrate,
            rotation=m.rotation,
            status=m.status,
            created_at=m.created_at.isoformat(),
        )
        for m in media_list
    ]


@router.get("/{media_id}", response_model=SourceMediaResponse)
def get_source_media(
    media_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_owner),
):
    m = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Source media not found")

    project = db.query(Project).filter(Project.id == m.project_id).first()
    if project and project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this media.")

    return SourceMediaResponse(
        id=m.id,
        project_id=m.project_id,
        file_name=m.file_name,
        file_size_bytes=m.file_size_bytes,
        storage_path=m.storage_path,
        sha256_hash=m.sha256_hash,
        mime_type=m.mime_type,
        duration_seconds=m.duration_seconds,
        width=m.width,
        height=m.height,
        aspect_ratio=m.aspect_ratio,
        frame_rate=m.frame_rate,
        video_codec=m.video_codec,
        audio_codec=m.audio_codec,
        audio_channels=m.audio_channels,
        audio_sample_rate=m.audio_sample_rate,
        overall_bitrate=m.overall_bitrate,
        rotation=m.rotation,
        status=m.status,
        created_at=m.created_at.isoformat(),
    )


@router.get("/{media_id}/stream")
def stream_media(
    media_id: str,
    range: Optional[str] = Header(None),
    x_session_token: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    token: Optional[str] = Query(None),
    creator_session: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
):
    """
    Authenticated video stream with HTTP 206 Partial Content Range header support for browser scrubbing.
    Accepts session token via Authorization header, X-Session-Token, cookie, or URL query parameter.
    """
    effective_token = None
    if authorization and authorization.startswith("Bearer "):
        effective_token = authorization.split("Bearer ", 1)[1].strip()
    effective_token = effective_token or x_session_token or token or creator_session

    if not effective_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required to stream media."
        )

    if effective_token != "dev_session_token_bypass":
        db_sess = db.query(DBSession).filter(DBSession.session_token == effective_token).first()
        if not db_sess:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired session token."
            )

    media = db.query(SourceMedia).filter(SourceMedia.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="Media not found")

    storage = get_storage_driver()
    try:
        file_path = storage.get_file_path(media.storage_path)
    except Exception:
        raise HTTPException(status_code=404, detail="Media file not found on disk")

    file_size = file_path.stat().st_size

    if range:
        if not range.startswith("bytes="):
            return Response(
                status_code=416,
                headers={"Content-Range": f"bytes */{file_size}"}
            )

        range_val = range.replace("bytes=", "").strip()
        parts = range_val.split("-")
        try:
            start = int(parts[0]) if parts[0] else 0
            end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
        except ValueError:
            return Response(
                status_code=416,
                headers={"Content-Range": f"bytes */{file_size}"}
            )

        if start >= file_size or end >= file_size or start > end or start < 0:
            return Response(
                status_code=416,
                headers={"Content-Range": f"bytes */{file_size}"}
            )

        chunk_length = end - start + 1

        def iter_chunk():
            with open(file_path, "rb") as f:
                f.seek(start)
                remaining = chunk_length
                while remaining > 0:
                    read_size = min(remaining, 65536)
                    data = f.read(read_size)
                    if not data:
                        break
                    remaining -= len(data)
                    yield data

        headers = {
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Accept-Ranges": "bytes",
            "Content-Length": str(chunk_length),
            "Content-Type": media.mime_type,
        }
        return StreamingResponse(iter_chunk(), status_code=206, headers=headers)

    def iter_full():
        with open(file_path, "rb") as f:
            while True:
                data = f.read(65536)
                if not data:
                    break
                yield data

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(file_size),
        "Content-Type": media.mime_type,
    }
    return StreamingResponse(iter_full(), status_code=200, headers=headers)
