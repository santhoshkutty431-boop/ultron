import datetime
import uuid
from typing import Any, Dict
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from backend.app.db.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=True, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), default="OWNER", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="owner")
    devices = relationship("Device", back_populates="user", cascade="all, delete-orphan")


class Session(Base):
    __tablename__ = "sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_token = Column(String(128), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    user_agent = Column(String(255), nullable=True)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    user = relationship("User", back_populates="sessions")


class Device(Base):
    __tablename__ = "devices"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    device_name = Column(String(100), nullable=False)
    device_type = Column(String(50), default="WINDOWS_PC", nullable=False)
    device_token_hash = Column(String(128), nullable=True, index=True)
    client_version = Column(String(50), default="1.0.0", nullable=False)
    public_key = Column(Text, nullable=True)
    ip_address = Column(String(45), nullable=True)
    capabilities = Column(JSON, nullable=True)
    is_revoked = Column(Boolean, default=False, nullable=False)
    last_heartbeat = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    user = relationship("User", back_populates="devices")


class Project(Base):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    owner_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    project_type = Column(String(50), nullable=False, index=True)  # ORIGINAL_CREATION or LONG_TO_SHORTS
    status = Column(String(50), default="DRAFT", nullable=False, index=True)
    language = Column(String(20), default="ta-en", nullable=False)  # Tamil, English, Tanglish
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    owner = relationship("User", back_populates="projects")
    settings = relationship("ProjectSettings", uselist=False, back_populates="project", cascade="all, delete-orphan")
    source_media = relationship("SourceMedia", back_populates="project", cascade="all, delete-orphan")
    media_assets = relationship("MediaAsset", back_populates="project", cascade="all, delete-orphan")
    upload_sessions = relationship("UploadSession", back_populates="project", cascade="all, delete-orphan")
    transcripts = relationship("Transcript", back_populates="project", cascade="all, delete-orphan")
    highlight_candidates = relationship("HighlightCandidate", back_populates="project", cascade="all, delete-orphan")


class ProjectSettings(Base):
    __tablename__ = "project_settings"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False)
    target_duration_seconds = Column(Integer, default=45, nullable=False)
    target_aspect_ratio = Column(String(20), default="9:16", nullable=False)
    caption_style = Column(String(50), default="MODERN_HIGHLIGHT", nullable=False)
    burned_captions = Column(Boolean, default=True, nullable=False)
    auto_render_candidates = Column(Boolean, default=False, nullable=False)
    custom_instructions = Column(Text, nullable=True)

    project = relationship("Project", back_populates="settings")


class SourceMedia(Base):
    __tablename__ = "source_media"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    file_name = Column(String(255), nullable=False)
    file_size_bytes = Column(BigInteger, nullable=False)
    storage_path = Column(String(512), nullable=False)
    sha256_hash = Column(String(64), nullable=False, index=True)
    mime_type = Column(String(100), default="video/mp4", nullable=False)
    duration_seconds = Column(Float, default=0.0, nullable=False)
    width = Column(Integer, default=0, nullable=False)
    height = Column(Integer, default=0, nullable=False)
    aspect_ratio = Column(String(20), default="16:9", nullable=False)
    frame_rate = Column(Float, default=0.0, nullable=False)
    video_codec = Column(String(50), nullable=True)
    audio_codec = Column(String(50), nullable=True)
    audio_channels = Column(Integer, default=2, nullable=False)
    audio_sample_rate = Column(Integer, default=44100, nullable=False)
    overall_bitrate = Column(Integer, nullable=True)
    rotation = Column(Integer, default=0, nullable=False)
    status = Column(String(50), default="READY", nullable=False)  # READY, PROCESSING, FAILED
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="source_media")
    assets = relationship("MediaAsset", back_populates="source_media", cascade="all, delete-orphan")
    transcripts = relationship("Transcript", back_populates="source_media", cascade="all, delete-orphan")
    highlight_candidates = relationship("HighlightCandidate", back_populates="source_media", cascade="all, delete-orphan")


class UploadSession(Base):
    __tablename__ = "upload_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_size_bytes = Column(BigInteger, nullable=False)
    chunk_size_bytes = Column(Integer, nullable=False)
    total_chunks = Column(Integer, nullable=False)
    expected_sha256 = Column(String(64), nullable=False)
    temp_dir = Column(String(512), nullable=False)
    status = Column(String(50), default="INITIALIZED", nullable=False)  # INITIALIZED, UPLOADING, COMPLETED, FAILED, CANCELLED
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)

    project = relationship("Project", back_populates="upload_sessions")
    chunks = relationship("UploadChunk", back_populates="upload_session", cascade="all, delete-orphan")


class UploadChunk(Base):
    __tablename__ = "upload_chunks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    upload_session_id = Column(String(36), ForeignKey("upload_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    offset_bytes = Column(BigInteger, nullable=False)
    chunk_size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    temp_chunk_path = Column(String(512), nullable=False)
    is_verified = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    upload_session = relationship("UploadSession", back_populates="chunks")


class MediaAsset(Base):
    __tablename__ = "media_assets"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    source_media_id = Column(String(36), ForeignKey("source_media.id", ondelete="CASCADE"), nullable=True, index=True)
    asset_type = Column(String(50), nullable=False)  # ORIGINAL_VIDEO, AUDIO_TRACK, PROXY_720P, PROXY_480P, WAVEFORM_JSON, THUMBNAIL
    storage_path = Column(String(512), nullable=False)
    file_size_bytes = Column(BigInteger, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    mime_type = Column(String(100), nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    project = relationship("Project", back_populates="media_assets")
    source_media = relationship("SourceMedia", back_populates="assets")


class CreatorMemory(Base):
    __tablename__ = "creator_memories"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    category = Column(String(50), nullable=False, index=True)  # BRAND_VOICE, CHARACTER, STYLE, AUDIENCE
    key = Column(String(100), nullable=False, index=True)
    content = Column(Text, nullable=False)
    confidence = Column(Float, default=1.0, nullable=False)
    is_owner_approved = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class CreatorPlan(Base):
    __tablename__ = "creator_plans"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=True, index=True)
    intent_type = Column(String(100), nullable=False)
    original_prompt = Column(Text, nullable=False)
    language = Column(String(20), default="ta-en", nullable=False)
    status = Column(String(50), default="PENDING", nullable=False)  # PENDING, IN_PROGRESS, COMPLETED, BLOCKED
    steps = Column(JSON, nullable=False)  # Task DAG steps
    estimated_cost = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class ExecutionTrace(Base):
    __tablename__ = "execution_traces"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    trace_id = Column(String(64), nullable=False, index=True)
    task_name = Column(String(100), nullable=False)
    provider_name = Column(String(100), nullable=True)
    model_version = Column(String(100), nullable=True)
    status = Column(String(50), nullable=False)  # SUCCESS, FAILED, NOT_CONFIGURED, REJECTED_BY_POLICY
    latency_ms = Column(Integer, default=0, nullable=False)
    estimated_cost = Column(Float, default=0.0, nullable=False)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    actor_id = Column(String(36), nullable=False, index=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(100), nullable=False)
    resource_id = Column(String(100), nullable=True)
    details = Column(JSON, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class ProviderConfig(Base):
    __tablename__ = "provider_configs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    provider_name = Column(String(100), unique=True, nullable=False)
    capability = Column(String(100), nullable=False)  # TEXT, SPEECH, IMAGE, VIDEO, ASR
    is_active = Column(Boolean, default=False, nullable=False)
    model_id = Column(String(100), nullable=True)
    last_health_check = Column(DateTime(timezone=True), nullable=True)
    health_status = Column(String(50), default="UNVERIFIED", nullable=False)


class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    source_media_id = Column(String(36), ForeignKey("source_media.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    language = Column(String(20), default="ta-en", nullable=False)  # ta, en, ta-en
    detected_language = Column(String(20), default="ta-en", nullable=False)
    duration_seconds = Column(Float, default=0.0, nullable=False)
    full_text = Column(Text, nullable=False)
    status = Column(String(50), default="COMPLETED", nullable=False)  # PENDING, COMPLETED, FAILED
    provider_name = Column(String(100), default="WhisperAdapter", nullable=False)
    model_id = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="transcripts")
    source_media = relationship("SourceMedia", back_populates="transcripts")
    segments = relationship("TranscriptSegment", back_populates="transcript", cascade="all, delete-orphan", order_by="TranscriptSegment.segment_index")


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    transcript_id = Column(String(36), ForeignKey("transcripts.id", ondelete="CASCADE"), nullable=False, index=True)
    segment_index = Column(Integer, nullable=False)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    text = Column(Text, nullable=False)
    language = Column(String(20), default="ta-en", nullable=False)
    confidence = Column(Float, default=1.0, nullable=False)
    speaker_id = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    transcript = relationship("Transcript", back_populates="segments")
    words = relationship("TranscriptWord", back_populates="segment", cascade="all, delete-orphan", order_by="TranscriptWord.start_time")


class TranscriptWord(Base):
    __tablename__ = "transcript_words"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    segment_id = Column(String(36), ForeignKey("transcript_segments.id", ondelete="CASCADE"), nullable=False, index=True)
    word = Column(String(255), nullable=False)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    confidence = Column(Float, default=1.0, nullable=False)

    segment = relationship("TranscriptSegment", back_populates="words")


class HighlightCandidate(Base):
    __tablename__ = "highlight_candidates"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    source_media_id = Column(String(36), ForeignKey("source_media.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    duration_seconds = Column(Float, nullable=False)
    category = Column(String(50), default="HOOK", nullable=False)  # HOOK, STORY, INSIGHT, PUNCHLINE
    overall_score = Column(Float, default=80.0, nullable=False)  # Heuristic score (0 - 100)
    hook_score = Column(Float, default=80.0, nullable=False)
    retention_score = Column(Float, default=80.0, nullable=False)
    flow_score = Column(Float, default=80.0, nullable=False)
    explanation = Column(Text, nullable=False)
    transcript_excerpt = Column(Text, nullable=False)
    status = Column(String(50), default="CANDIDATE", nullable=False)  # CANDIDATE, ACCEPTED, REJECTED, EDITED
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="highlight_candidates")
    source_media = relationship("SourceMedia", back_populates="highlight_candidates")

