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
    UniqueConstraint,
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
    social_accounts = relationship("SocialAccount", back_populates="user", cascade="all, delete-orphan")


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
    edit_decision_lists = relationship("EditDecisionList", back_populates="project", cascade="all, delete-orphan")
    story_universes = relationship("StoryUniverse", back_populates="project", cascade="all, delete-orphan")
    content_concepts = relationship("ContentConcept", back_populates="project", cascade="all, delete-orphan")
    animation_assets = relationship("AnimationAsset", back_populates="project", cascade="all, delete-orphan")
    production_jobs = relationship("ProductionJob", back_populates="project", cascade="all, delete-orphan")
    cost_records = relationship("CostRecord", back_populates="project", cascade="all, delete-orphan")
    approval_requests = relationship("ApprovalRequest", back_populates="project", cascade="all, delete-orphan")
    publishing_jobs = relationship("PublishingJob", back_populates="project", cascade="all, delete-orphan")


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
    source_origin_path = Column(String(1024), nullable=True)
    ingest_mode = Column(String(50), default="UPLOAD", nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="source_media")
    assets = relationship("MediaAsset", back_populates="source_media", cascade="all, delete-orphan")
    transcripts = relationship("Transcript", back_populates="source_media", cascade="all, delete-orphan")
    highlight_candidates = relationship("HighlightCandidate", back_populates="source_media", cascade="all, delete-orphan")
    edit_decision_lists = relationship("EditDecisionList", back_populates="source_media", cascade="all, delete-orphan")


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


class EditDecisionList(Base):
    """
    Persistent Edit Decision List (EDL) defining parameters for clip extraction,
    framing, subtitles, audio processing, and rendering.
    """
    __tablename__ = "edit_decision_lists"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    source_media_id = Column(String(36), ForeignKey("source_media.id", ondelete="CASCADE"), nullable=False, index=True)
    highlight_candidate_id = Column(String(36), ForeignKey("highlight_candidates.id", ondelete="SET NULL"), nullable=True)

    title = Column(String(255), default="Untitled Short", nullable=False)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    duration_seconds = Column(Float, nullable=False)

    # Framing / Crop
    target_aspect_ratio = Column(String(20), default="9:16", nullable=False)  # 9:16, 16:9, 1:1
    target_resolution = Column(String(20), default="720x1280", nullable=False)  # 720x1280, 1080x1920
    crop_x = Column(Integer, nullable=True)  # Null indicates automatic center crop
    crop_y = Column(Integer, nullable=True)
    crop_width = Column(Integer, nullable=True)
    crop_height = Column(Integer, nullable=True)

    # Subtitles
    subtitle_enabled = Column(Boolean, default=True, nullable=False)
    subtitle_font_name = Column(String(100), default="Noto Sans Tamil", nullable=False)
    subtitle_font_size = Column(Integer, default=24, nullable=False)
    subtitle_primary_color = Column(String(20), default="&H00FFFFFF", nullable=False)  # White ASS
    subtitle_outline_color = Column(String(20), default="&H00000000", nullable=False)  # Black outline
    subtitle_word_highlight = Column(Boolean, default=True, nullable=False)
    subtitle_margin_v = Column(Integer, default=120, nullable=False)

    # Professional Audio
    audio_volume = Column(Float, default=1.0, nullable=False)
    audio_normalize = Column(Boolean, default=True, nullable=False)
    audio_ducking = Column(Boolean, default=False, nullable=False)
    audio_fade_in = Column(Float, default=0.2, nullable=False)
    audio_fade_out = Column(Float, default=0.4, nullable=False)
    background_music_asset_id = Column(String(36), ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True)
    background_music_volume = Column(Float, default=0.15, nullable=False)

    # Effects & Transitions
    transition_type = Column(String(50), default="NONE", nullable=False)
    effects_json = Column(JSON, nullable=True)

    current_version = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="edit_decision_lists")
    source_media = relationship("SourceMedia", back_populates="edit_decision_lists")
    render_jobs = relationship("RenderJob", back_populates="edl", cascade="all, delete-orphan")
    render_versions = relationship("RenderVersion", back_populates="edl", cascade="all, delete-orphan")


class RenderJob(Base):
    """Execution tracking for a rendering task."""
    __tablename__ = "render_jobs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    edl_id = Column(String(36), ForeignKey("edit_decision_lists.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False)
    status = Column(String(50), default="QUEUED", nullable=False)  # QUEUED, RENDERING, COMPLETED, FAILED, CANCELLED
    stage = Column(String(50), default="INIT", nullable=False)  # INIT, PREPARE_AUDIO, GEN_SUBTITLES, RENDER_FFMPEG, QA_VERIFY, COMPLETED
    progress_percent = Column(Integer, default=0, nullable=False)

    output_path = Column(String(1024), nullable=True)
    output_sha256 = Column(String(64), nullable=True)
    output_file_size = Column(BigInteger, nullable=True)
    error_message = Column(Text, nullable=True)
    qa_metadata_json = Column(JSON, nullable=True)
    temporal_workflow_id = Column(String(255), nullable=True, index=True)
    temporal_run_id = Column(String(128), nullable=True)
    task_queue = Column(String(128), nullable=True)
    heartbeat_at = Column(DateTime(timezone=True), nullable=True)
    heartbeat_detail = Column(String(512), nullable=True)
    attempt_count = Column(Integer, default=0, nullable=False)
    error_code = Column(String(100), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    edl = relationship("EditDecisionList", back_populates="render_jobs")


class RenderVersion(Base):
    """Immutable rendered video asset version."""
    __tablename__ = "render_versions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    edl_id = Column(String(36), ForeignKey("edit_decision_lists.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False)
    storage_path = Column(String(1024), nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    file_size_bytes = Column(BigInteger, nullable=False)
    duration_seconds = Column(Float, nullable=False)

    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    aspect_ratio = Column(String(20), nullable=False)
    frame_rate = Column(Float, nullable=False)
    video_codec = Column(String(50), nullable=False)
    audio_codec = Column(String(50), nullable=False)
    qa_report = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    edl = relationship("EditDecisionList", back_populates="render_versions")
    approval_requests = relationship("ApprovalRequest", back_populates="render_version", cascade="all, delete-orphan")


class StoryUniverse(Base):
    """Persistent Story Universe containing world rules, lore, and character relationships."""
    __tablename__ = "story_universes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    genre = Column(String(100), default="Comedy Animation", nullable=False)
    description = Column(Text, nullable=False)
    world_rules_json = Column(JSON, nullable=True)
    lore_timeline_json = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="story_universes")
    characters = relationship("CharacterBible", back_populates="universe", cascade="all, delete-orphan")
    episodes = relationship("Episode", back_populates="universe", cascade="all, delete-orphan")


class CharacterBible(Base):
    """Persistent Character Bible defining identity, appearance, personality, and voice profiles."""
    __tablename__ = "character_bibles"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    universe_id = Column(String(36), ForeignKey("story_universes.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    archetype = Column(String(100), default="Protagonist", nullable=False)
    species_or_type = Column(String(100), default="HUMAN", nullable=False)
    appearance_description = Column(Text, nullable=False)
    clothing_and_accessories = Column(Text, nullable=True)
    personality_traits = Column(JSON, nullable=True)
    voice_profile_json = Column(JSON, nullable=True)
    movement_style = Column(String(255), nullable=True)
    expressions_json = Column(JSON, nullable=True)
    relationships_json = Column(JSON, nullable=True)
    visual_seed = Column(Integer, default=42, nullable=False)
    reference_asset_id = Column(String(36), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    universe = relationship("StoryUniverse", back_populates="characters")


class Episode(Base):
    """Episode continuity within a story universe."""
    __tablename__ = "episodes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    universe_id = Column(String(36), ForeignKey("story_universes.id", ondelete="CASCADE"), nullable=False, index=True)
    episode_number = Column(Integer, nullable=False)
    title = Column(String(255), nullable=False)
    synopsis = Column(Text, nullable=False)
    status = Column(String(50), default="PLANNED", nullable=False)
    continuity_notes = Column(Text, nullable=True)
    next_episode_hook = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    universe = relationship("StoryUniverse", back_populates="episodes")
    clues = relationship("ClueTracker", back_populates="introduced_episode")


class ClueTracker(Base):
    """Mystery, clue, and reveal tracker across episodic entertainment."""
    __tablename__ = "clue_trackers"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    universe_id = Column(String(36), ForeignKey("story_universes.id", ondelete="CASCADE"), nullable=False, index=True)
    mystery_name = Column(String(255), nullable=False)
    clue_description = Column(Text, nullable=False)
    introduced_episode_id = Column(String(36), ForeignKey("episodes.id", ondelete="SET NULL"), nullable=True)
    resolved_episode_id = Column(String(36), nullable=True)
    status = Column(String(50), default="UNRESOLVED", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    introduced_episode = relationship("Episode", back_populates="clues")


class ContentConcept(Base):
    """Discovered or planned content idea with emotional targets and category profiles."""
    __tablename__ = "content_concepts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    premise = Column(Text, nullable=False)
    category = Column(String(50), default="ANIMATION", nullable=False)
    primary_emotion = Column(String(50), default="CURIOSITY", nullable=False)
    secondary_emotion = Column(String(50), nullable=True)
    target_audience = Column(String(100), default="General Entertainment", nullable=False)
    estimated_duration_seconds = Column(Integer, default=60, nullable=False)
    alternatives_json = Column(JSON, nullable=True)
    selection_rationale = Column(Text, nullable=True)
    status = Column(String(50), default="CONCEPT", nullable=False)
    trend_source_id = Column(String(36), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    project = relationship("Project", back_populates="content_concepts")
    scripts = relationship("Script", back_populates="concept", cascade="all, delete-orphan")


class Script(Base):
    """Full dialogue and scene script with bilingual emotion directions."""
    __tablename__ = "scripts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    concept_id = Column(String(36), ForeignKey("content_concepts.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    language = Column(String(20), default="ta-en", nullable=False)
    logline = Column(Text, nullable=False)
    synopsis = Column(Text, nullable=False)
    dialogue_json = Column(JSON, nullable=False)
    scene_count = Column(Integer, default=1, nullable=False)
    status = Column(String(50), default="DRAFT", nullable=False)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    concept = relationship("ContentConcept", back_populates="scripts")
    storyboards = relationship("Storyboard", back_populates="script", cascade="all, delete-orphan")


class Storyboard(Base):
    """Visual scene breakdown, camera angles, emotional cues, and visual prompts."""
    __tablename__ = "storyboards"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    script_id = Column(String(36), ForeignKey("scripts.id", ondelete="CASCADE"), nullable=False, index=True)
    scene_number = Column(Integer, nullable=False)
    scene_heading = Column(String(255), nullable=False)
    visual_description = Column(Text, nullable=False)
    camera_direction = Column(String(100), default="MEDIUM_SHOT", nullable=False)
    emotion_target = Column(String(50), default="NEUTRAL", nullable=False)
    character_ids = Column(JSON, nullable=True)
    dialogue_line = Column(Text, nullable=True)
    duration_seconds = Column(Float, default=5.0, nullable=False)
    visual_prompt = Column(Text, nullable=True)
    generated_asset_id = Column(String(36), nullable=True)
    audio_cue = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    script = relationship("Script", back_populates="storyboards")


class AnimationAsset(Base):
    """Persistent animation asset (character rig, background, talking object, frame)."""
    __tablename__ = "animation_assets"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_name = Column(String(255), nullable=False)
    asset_type = Column(String(50), nullable=False)
    style_preset = Column(String(50), default="2D_CARTOON", nullable=False)
    storage_path = Column(String(1024), nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    metadata_json = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    project = relationship("Project", back_populates="animation_assets")


class CriticReview(Base):
    """Independent multi-point quality evaluation and revision recommendations."""
    __tablename__ = "critic_reviews"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    target_type = Column(String(50), nullable=False)
    target_id = Column(String(36), nullable=False, index=True)
    overall_score = Column(Float, nullable=False)
    originality_score = Column(Float, nullable=False)
    hook_strength_score = Column(Float, nullable=False)
    pacing_score = Column(Float, nullable=False)
    emotional_progression_score = Column(Float, nullable=False)
    character_consistency_score = Column(Float, nullable=False)
    visual_quality_score = Column(Float, nullable=False)
    audio_balance_score = Column(Float, nullable=False)
    subtitle_accuracy_score = Column(Float, nullable=False)
    strengths = Column(JSON, nullable=False)
    weaknesses = Column(JSON, nullable=False)
    revision_instructions = Column(JSON, nullable=False)
    verdict = Column(String(50), default="APPROVED_FOR_REVIEW", nullable=False)
    iteration_number = Column(Integer, default=1, nullable=False)

    approval_requests = relationship("ApprovalRequest", back_populates="critic_review")

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class CreativeGenome(Base):
    """Persistent creative identity, brand voice, aesthetic rules, and spend limits."""
    __tablename__ = "creative_genomes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    channel_name = Column(String(255), nullable=True)
    brand_voice_description = Column(Text, nullable=True)
    favorite_genres = Column(JSON, nullable=True)
    humor_style = Column(String(100), default="WITTY_RELATABLE", nullable=False)
    visual_aesthetic_preset = Column(String(100), default="MODERN_VIBRANT", nullable=False)
    preferred_editing_pace = Column(String(50), default="DYNAMIC", nullable=False)
    approved_tropes = Column(JSON, nullable=True)
    prohibited_tropes = Column(JSON, nullable=True)
    spending_limits_json = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class CreativeExperiment(Base):
    """Creative experiment tracking alternative treatments for a concept."""
    __tablename__ = "creative_experiments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    hypothesis = Column(Text, nullable=False)
    treatments_json = Column(JSON, nullable=False)
    winning_treatment = Column(String(100), nullable=True)
    owner_feedback = Column(Text, nullable=True)
    observed_metrics_json = Column(JSON, nullable=True)
    status = Column(String(50), default="ACTIVE", nullable=False)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class TrendItem(Base):
    """Permitted trend intelligence topic to inspire original content creation."""
    __tablename__ = "trend_items"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    source_service = Column(String(100), nullable=False)
    topic_title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), default="ENTERTAINMENT", nullable=False)
    region = Column(String(10), default="IN", nullable=False)
    detected_language = Column(String(20), default="ta-en", nullable=False)
    raw_evidence_json = Column(JSON, nullable=True)

    discovered_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class ProductionJob(Base):
    """Durable autonomous production manager orchestrating end-to-end pipelines."""
    __tablename__ = "production_jobs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    pipeline_type = Column(String(50), default="ORIGINAL_ANIMATION", nullable=False)
    current_step = Column(String(50), default="IDEA_DISCOVERY", nullable=False)
    status = Column(String(50), default="QUEUED", nullable=False)
    progress_percent = Column(Integer, default=0, nullable=False)
    budget_limit_usd = Column(Float, default=5.0, nullable=False)
    cost_spent_usd = Column(Float, default=0.0, nullable=False)
    state_data_json = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    temporal_workflow_id = Column(String(255), nullable=True, index=True)
    temporal_run_id = Column(String(128), nullable=True)
    task_queue = Column(String(128), nullable=True)
    heartbeat_at = Column(DateTime(timezone=True), nullable=True)
    heartbeat_detail = Column(String(512), nullable=True)
    attempt_count = Column(Integer, default=0, nullable=False)
    error_code = Column(String(100), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="production_jobs")


class CostRecord(Base):
    """Transparent cost and token usage tracking per task, model, and project."""
    __tablename__ = "cost_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    task_type = Column(String(50), nullable=False)
    provider_name = Column(String(100), nullable=False)
    model_name = Column(String(100), nullable=False)
    tokens_or_units = Column(Integer, default=0, nullable=False)
    cost_usd = Column(Float, default=0.0, nullable=False)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    project = relationship("Project", back_populates="cost_records")





class ApprovalRequest(Base):
    """
    Owner cryptographic approval gateway and review record.
    Binds directly to an immutable RenderVersion, its bitstream SHA-256,
    metadata version, target language, destination platforms, and owner identity.
    """
    __tablename__ = "approval_requests"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    render_version_id = Column(String(36), ForeignKey("render_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    edl_id = Column(String(36), ForeignKey("edit_decision_lists.id", ondelete="SET NULL"), nullable=True, index=True)
    critic_review_id = Column(String(36), ForeignKey("critic_reviews.id", ondelete="SET NULL"), nullable=True, index=True)

    media_sha256 = Column(String(64), nullable=False)
    metadata_version = Column(Integer, default=1, nullable=False)

    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    hashtags = Column(JSON, nullable=True)  # List of strings e.g. ["#Shorts", "#TamilCinema"]
    language = Column(String(20), default="ta-en", nullable=False)
    category = Column(String(50), default="ENTERTAINMENT", nullable=False)
    destination_platforms = Column(JSON, nullable=False)  # List e.g. ["YOUTUBE_SHORTS", "INSTAGRAM_REELS"]
    social_account_id = Column(String(36), nullable=True)
    publishing_mode = Column(String(50), default="MANUAL_EXPORT", nullable=False)  # MANUAL_EXPORT, SCHEDULED_API, DIRECT_API

    status = Column(String(50), default="AWAITING_REVIEW", nullable=False, index=True)
    # Statuses: DRAFT, AWAITING_REVIEW, NEEDS_REVISION, APPROVED, SCHEDULED, EXPORT_READY, PUBLISHED_MANUALLY, PUBLISHED_VIA_API, REJECTED, CANCELLED

    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    scheduled_timezone = Column(String(50), default="Asia/Kolkata", nullable=False)

    approved_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    approval_token = Column(String(128), nullable=True)

    is_invalidated = Column(Boolean, default=False, nullable=False)
    invalidation_reason = Column(Text, nullable=True)
    rejection_feedback = Column(Text, nullable=True)

    # Strengthened Stage 6 & 7 fields
    visibility = Column(String(20), default="PUBLIC", nullable=False)  # PUBLIC, UNLISTED, PRIVATE
    approval_nonce = Column(String(64), nullable=True)
    approval_expires_at = Column(DateTime(timezone=True), nullable=True)
    publication_verification_status = Column(String(50), default="NONE", nullable=False)  # NONE, OWNER_CONFIRMED_MANUAL, PLATFORM_VERIFIED, TEST_FIXTURE

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="approval_requests")
    render_version = relationship("RenderVersion", back_populates="approval_requests")
    edl = relationship("EditDecisionList")
    critic_review = relationship("CriticReview", back_populates="approval_requests")
    approved_by = relationship("User")
    publishing_packages = relationship("PublishingPackage", back_populates="approval", cascade="all, delete-orphan")
    audit_logs = relationship("ApprovalAuditLog", back_populates="approval", cascade="all, delete-orphan")
    publishing_jobs = relationship("PublishingJob", back_populates="approval", cascade="all, delete-orphan")


class PublishingPackage(Base):
    """
    Authentic manual publishing export package containing final MP4, thumbnail,
    subtitles, metadata manifest, and platform checklist.
    """
    __tablename__ = "publishing_packages"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    approval_id = Column(String(36), ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    package_zip_path = Column(String(1024), nullable=False)
    package_file_size = Column(BigInteger, nullable=False)
    package_sha256 = Column(String(64), nullable=False)
    manifest_json = Column(JSON, nullable=False)
    video_path = Column(String(1024), nullable=False)
    thumbnail_path = Column(String(1024), nullable=True)
    subtitle_path = Column(String(1024), nullable=True)
    manual_published_url = Column(String(1024), nullable=True)
    manual_published_at = Column(DateTime(timezone=True), nullable=True)
    publication_verification_source = Column(String(50), default="NONE", nullable=False)  # NONE, OWNER_ATTESTATION, PLATFORM_API, TEST_FIXTURE
    platform_media_id = Column(String(100), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    approval = relationship("ApprovalRequest", back_populates="publishing_packages")


class ApprovalAuditLog(Base):
    """Immutable audit trail for all approval gateway actions."""
    __tablename__ = "approval_audit_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    approval_id = Column(String(36), ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String(50), nullable=False)  # CREATED, METADATA_UPDATED, APPROVED, INVALIDATED, REJECTED, SCHEDULED, PACKAGE_EXPORTED, MANUALLY_PUBLISHED, REVOKED
    actor_id = Column(String(36), nullable=True)
    actor_role = Column(String(50), nullable=False)  # OWNER, AI_AGENT, SYSTEM, CRITIC
    details_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    approval = relationship("ApprovalRequest", back_populates="audit_logs")


class SocialAccount(Base):
    """
    Connected authentic social media account (YouTube channel, Instagram Creator/Business).
    Credentials are encrypted at rest using AES-256-GCM.
    """
    __tablename__ = "social_accounts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    platform = Column(String(50), nullable=False, index=True)  # YOUTUBE, INSTAGRAM
    account_type = Column(String(50), nullable=False)  # YOUTUBE_CHANNEL, INSTAGRAM_BUSINESS, INSTAGRAM_CREATOR
    account_id = Column(String(100), nullable=False, index=True)  # YouTube channel ID or IG user ID
    account_handle = Column(String(100), nullable=False)
    account_name = Column(String(255), nullable=False)
    profile_image_url = Column(String(1024), nullable=True)

    # Encrypted Credentials (AES-256-GCM HKDF)
    encrypted_access_token = Column(Text, nullable=True)
    encrypted_refresh_token = Column(Text, nullable=True)
    token_expires_at = Column(DateTime(timezone=True), nullable=True)
    scopes = Column(JSON, nullable=True)  # Authorized OAuth scopes

    status = Column(String(50), default="CONNECTED", nullable=False, index=True)
    # CONNECTED, EXPIRED, REQUIRES_REAUTH, REVOKED, DISCONNECTED

    connection_health = Column(String(50), default="HEALTHY", nullable=False)  # HEALTHY, DEGRADED, EXPIRED, ERROR
    connection_error = Column(Text, nullable=True)
    eligibility_json = Column(JSON, nullable=True)
    last_verified_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="social_accounts")
    publishing_jobs = relationship("PublishingJob", back_populates="social_account")
    analytics_records = relationship("SocialAnalyticsRecord", back_populates="social_account", cascade="all, delete-orphan")


class PublishingJob(Base):
    """
    Durable execution record for a video publishing dispatch (YouTube Shorts or Instagram Reels).
    Guarantees idempotency and safe remote status reconciliation without duplicate posts.
    """
    __tablename__ = "publishing_jobs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    approval_id = Column(String(36), ForeignKey("approval_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    render_version_id = Column(String(36), ForeignKey("render_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    social_account_id = Column(String(36), ForeignKey("social_accounts.id", ondelete="SET NULL"), nullable=True, index=True)

    platform = Column(String(50), nullable=False, index=True)  # YOUTUBE_SHORTS, INSTAGRAM_REELS
    publishing_mode = Column(String(50), default="AUTO_API", nullable=False)  # AUTO_API, MANUAL_EXPORT, HYBRID
    idempotency_key = Column(String(128), unique=True, nullable=False, index=True)

    status = Column(String(50), default="DRAFT", nullable=False, index=True)
    # DRAFT, AWAITING_APPROVAL, APPROVED, SCHEDULED, UPLOAD_PENDING, UPLOADING,
    # PROCESSING, PUBLISHED, FAILED, RETRY_PENDING, REQUIRES_REAUTH, REQUIRES_MANUAL_ACTION, CANCELLED

    progress_percent = Column(Integer, default=0, nullable=False)
    upload_progress_bytes = Column(BigInteger, default=0, nullable=False)
    total_bytes = Column(BigInteger, default=0, nullable=False)

    # Platform References
    remote_container_id = Column(String(128), nullable=True)  # Instagram container ID or YouTube upload URI
    remote_media_id = Column(String(128), nullable=True)      # YouTube videoId or Instagram mediaId
    published_url = Column(String(1024), nullable=True)
    visibility = Column(String(20), default="PUBLIC", nullable=False)  # PUBLIC, UNLISTED, PRIVATE

    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    scheduled_timezone = Column(String(50), default="Asia/Kolkata", nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)
    reconciliation_attempts = Column(Integer, default=0, nullable=False)

    metadata_snapshot = Column(JSON, nullable=True)
    execution_log = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project", back_populates="publishing_jobs")
    approval = relationship("ApprovalRequest", back_populates="publishing_jobs")
    render_version = relationship("RenderVersion")
    social_account = relationship("SocialAccount", back_populates="publishing_jobs")
    analytics_records = relationship("SocialAnalyticsRecord", back_populates="publishing_job")


class SocialAnalyticsRecord(Base):
    """
    Authorized read metrics retrieved through official platform analytics APIs.
    Stores platform-specific metrics with verified retrieval timestamp.
    """
    __tablename__ = "social_analytics_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    social_account_id = Column(String(36), ForeignKey("social_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    publishing_job_id = Column(String(36), ForeignKey("publishing_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    platform = Column(String(50), nullable=False, index=True)  # YOUTUBE, INSTAGRAM
    remote_media_id = Column(String(128), nullable=True, index=True)

    metric_date = Column(DateTime(timezone=True), nullable=False, index=True)
    views_count = Column(BigInteger, default=0, nullable=False)
    likes_count = Column(BigInteger, default=0, nullable=False)
    comments_count = Column(BigInteger, default=0, nullable=False)
    shares_count = Column(BigInteger, default=0, nullable=False)
    watch_time_seconds = Column(Float, default=0.0, nullable=False)
    average_view_duration_seconds = Column(Float, default=0.0, nullable=False)
    retention_rate_percent = Column(Float, default=0.0, nullable=False)

    raw_metrics_json = Column(JSON, nullable=True)
    retrieval_status = Column(String(50), default="VERIFIED_API", nullable=False)  # VERIFIED_API, NOT_CONFIGURED, INELIGIBLE

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    social_account = relationship("SocialAccount", back_populates="analytics_records")
    publishing_job = relationship("PublishingJob", back_populates="analytics_records")


class OAuthState(Base):
    """Secure OAuth 2.0 state verification table for CSRF protection and PKCE."""
    __tablename__ = "oauth_states"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    state_token = Column(String(128), unique=True, nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    platform = Column(String(50), nullable=False)  # YOUTUBE, INSTAGRAM
    redirect_uri = Column(String(1024), nullable=False)
    code_verifier = Column(String(128), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_used = Column(Boolean, default=False, nullable=False)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class AudienceInteraction(Base):
    """
    Authorized read comments, direct messages, and contextual replies across platforms.
    Maintains conversational classification, language detection, and escalation audit.
    """
    __tablename__ = "audience_interactions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    social_account_id = Column(String(36), ForeignKey("social_accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    publishing_job_id = Column(String(36), ForeignKey("publishing_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    platform = Column(String(50), default="INSTAGRAM", nullable=False, index=True)  # INSTAGRAM, YOUTUBE
    interaction_type = Column(String(50), default="COMMENT", nullable=False)  # COMMENT, DIRECT_MESSAGE, MENTION
    remote_item_id = Column(String(128), nullable=True, index=True)
    remote_parent_id = Column(String(128), nullable=True)
    author_username = Column(String(128), nullable=False)
    author_id = Column(String(128), nullable=True)
    content_text = Column(Text, nullable=False)
    language = Column(String(20), default="ta-en", nullable=False)  # ta, en, ta-en
    category = Column(String(50), default="QUESTION", nullable=False, index=True)  # QUESTION, COMPLIMENT, FEEDBACK, CRITICISM, BUSINESS, SPAM, SENSITIVE
    sentiment = Column(String(50), default="NEUTRAL", nullable=False)  # POSITIVE, NEUTRAL, NEGATIVE
    requires_escalation = Column(Boolean, default=False, nullable=False, index=True)
    escalation_reason = Column(Text, nullable=True)
    suggested_reply = Column(Text, nullable=True)
    sent_reply = Column(Text, nullable=True)
    sent_reply_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(50), default="PENDING_REVIEW", nullable=False, index=True)  # PENDING_REVIEW, AUTO_REPLIED, ESCALATED, RESOLVED

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User")
    social_account = relationship("SocialAccount")
    publishing_job = relationship("PublishingJob")


# ==============================================================================
# THREE-WAY INTELLIGENCE BRIDGE (ChatGPT x Creator OS x Antigravity)
# ==============================================================================

class BridgeClient(Base):
    __tablename__ = "bridge_clients"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    client_name = Column(String(100), unique=True, nullable=False, index=True)
    client_role = Column(String(50), nullable=False, index=True)  # STRATEGIC_REVIEWER, IMPLEMENTER, OWNER
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    rate_limit_per_minute = Column(Integer, default=60, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    tokens = relationship("BridgeClientToken", back_populates="client", cascade="all, delete-orphan")
    created_tasks = relationship("BridgeTask", foreign_keys="BridgeTask.created_by_client_id", back_populates="created_by_client")
    assigned_tasks = relationship("BridgeTask", foreign_keys="BridgeTask.assigned_to_client_id", back_populates="assigned_to_client")
    claimed_tasks = relationship("BridgeTask", foreign_keys="BridgeTask.claimed_by_client_id", back_populates="claimed_by_client")
    reviews = relationship("BridgeTaskReview", back_populates="reviewer_client")
    audit_logs = relationship("BridgeAuditLog", back_populates="client")


class BridgeClientToken(Base):
    __tablename__ = "bridge_client_tokens"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    client_id = Column(String(36), ForeignKey("bridge_clients.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(255), unique=True, nullable=False, index=True)
    token_prefix = Column(String(16), nullable=False, index=True)
    token_name = Column(String(100), nullable=False)
    scopes = Column(JSON, nullable=False)  # list of authorized scopes
    is_revoked = Column(Boolean, default=False, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    client = relationship("BridgeClient", back_populates="tokens")


class BridgeTask(Base):
    __tablename__ = "bridge_tasks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_number = Column(String(50), unique=True, nullable=False, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    phase = Column(String(50), default="DEVELOPMENT", nullable=False, index=True)
    status = Column(String(50), default="PROPOSED", nullable=False, index=True)
    priority = Column(String(20), default="MEDIUM", nullable=False, index=True)
    created_by_client_id = Column(String(36), ForeignKey("bridge_clients.id"), nullable=False, index=True)
    assigned_to_client_id = Column(String(36), ForeignKey("bridge_clients.id"), nullable=True, index=True)
    claimed_by_client_id = Column(String(36), ForeignKey("bridge_clients.id"), nullable=True, index=True)
    claimed_at = Column(DateTime(timezone=True), nullable=True)
    lease_expires_at = Column(DateTime(timezone=True), nullable=True)
    last_heartbeat_at = Column(DateTime(timezone=True), nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)
    requirements = Column(JSON, nullable=True)
    target_files = Column(JSON, nullable=True)
    idempotency_key = Column(String(128), unique=True, nullable=True, index=True)
    payload_hash = Column(String(64), nullable=False)
    version = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    project = relationship("Project")
    created_by_client = relationship("BridgeClient", foreign_keys=[created_by_client_id], back_populates="created_tasks")
    assigned_to_client = relationship("BridgeClient", foreign_keys=[assigned_to_client_id], back_populates="assigned_tasks")
    claimed_by_client = relationship("BridgeClient", foreign_keys=[claimed_by_client_id], back_populates="claimed_tasks")
    evidence = relationship("BridgeTaskEvidence", back_populates="task", cascade="all, delete-orphan")
    reviews = relationship("BridgeTaskReview", back_populates="task", cascade="all, delete-orphan")
    events = relationship("BridgeTaskEvent", back_populates="task", cascade="all, delete-orphan", order_by="BridgeTaskEvent.created_at")
    dependencies = relationship("BridgeTaskDependency", foreign_keys="BridgeTaskDependency.task_id", back_populates="task", cascade="all, delete-orphan")
    dependents = relationship("BridgeTaskDependency", foreign_keys="BridgeTaskDependency.depends_on_task_id", back_populates="depends_on_task", cascade="all, delete-orphan")


class BridgeTaskDependency(Base):
    __tablename__ = "bridge_task_dependencies"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(36), ForeignKey("bridge_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    depends_on_task_id = Column(String(36), ForeignKey("bridge_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    dependency_type = Column(String(50), default="BLOCKS", nullable=False)  # BLOCKS, RELATES_TO
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("task_id", "depends_on_task_id", name="uq_bridge_task_dependencies"),
    )

    task = relationship("BridgeTask", foreign_keys=[task_id], back_populates="dependencies")
    depends_on_task = relationship("BridgeTask", foreign_keys=[depends_on_task_id], back_populates="dependents")


class BridgeTaskEvidence(Base):
    __tablename__ = "bridge_task_evidence"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(36), ForeignKey("bridge_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    submitted_by_client_id = Column(String(36), ForeignKey("bridge_clients.id"), nullable=False, index=True)
    commit_hash = Column(String(64), nullable=False, index=True)
    branch_name = Column(String(100), default="main", nullable=False)
    modified_files = Column(JSON, nullable=False)
    tests_passed = Column(Integer, default=0, nullable=False)
    tests_failed = Column(Integer, default=0, nullable=False)
    tests_skipped = Column(Integer, default=0, nullable=False)
    execution_duration_sec = Column(Float, default=0.0, nullable=False)
    test_output_summary = Column(Text, nullable=True)
    verification_status = Column(String(50), default="VERIFIED", nullable=False)
    submitted_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    task = relationship("BridgeTask", back_populates="evidence")
    submitted_by_client = relationship("BridgeClient")


class BridgeTaskReview(Base):
    __tablename__ = "bridge_task_reviews"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(36), ForeignKey("bridge_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_client_id = Column(String(36), ForeignKey("bridge_clients.id"), nullable=False, index=True)
    verdict = Column(String(50), nullable=False)  # APPROVE, REQUEST_CHANGES, COMMENT, REJECT
    review_comments = Column(Text, nullable=False)
    suggested_improvements = Column(JSON, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    task = relationship("BridgeTask", back_populates="reviews")
    reviewer_client = relationship("BridgeClient", back_populates="reviews")


class BridgeTaskEvent(Base):
    __tablename__ = "bridge_task_events"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    task_id = Column(String(36), ForeignKey("bridge_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_client_id = Column(String(36), ForeignKey("bridge_clients.id"), nullable=True, index=True)
    event_type = Column(String(50), nullable=False, index=True)  # TASK_CREATED, STATUS_CHANGED, TASK_CLAIMED, LEASE_RENEWED, EVIDENCE_SUBMITTED, REVIEW_SUBMITTED, BLOCKER_REPORTED, RETRY_ATTEMPTED
    from_status = Column(String(50), nullable=True)
    to_status = Column(String(50), nullable=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    task = relationship("BridgeTask", back_populates="events")
    actor_client = relationship("BridgeClient")


class BridgeAuditLog(Base):
    __tablename__ = "bridge_audit_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    client_id = Column(String(36), ForeignKey("bridge_clients.id"), nullable=True, index=True)
    client_role = Column(String(50), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(100), nullable=False)
    resource_id = Column(String(100), nullable=True)
    ip_address = Column(String(45), nullable=True)
    status_code = Column(Integer, default=200, nullable=False)
    latency_ms = Column(Integer, default=0, nullable=False)
    details = Column(JSON, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    client = relationship("BridgeClient", back_populates="audit_logs")


class ProductionMission(Base):
    """Autonomous multi-scene production mission coordinating Creator Brain, Flow, Temporal, FFmpeg & QA."""
    __tablename__ = "production_missions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    production_job_id = Column(String(36), ForeignKey("production_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    universe_id = Column(String(36), ForeignKey("story_universes.id", ondelete="SET NULL"), nullable=True, index=True)
    concept_id = Column(String(36), ForeignKey("content_concepts.id", ondelete="SET NULL"), nullable=True, index=True)
    script_id = Column(String(36), ForeignKey("scripts.id", ondelete="SET NULL"), nullable=True, index=True)
    edl_id = Column(String(36), ForeignKey("edit_decision_lists.id", ondelete="SET NULL"), nullable=True, index=True)
    final_render_version_id = Column(String(36), ForeignKey("render_versions.id", ondelete="SET NULL"), nullable=True)
    approval_request_id = Column(String(36), ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True)

    user_instruction = Column(Text, nullable=False)
    creative_brief_json = Column(JSON, nullable=True)
    audio_plan_json = Column(JSON, nullable=True)
    editing_plan_json = Column(JSON, nullable=True)
    export_requirements_json = Column(JSON, nullable=True)
    character_refs_json = Column(JSON, nullable=True)

    content_category = Column(String(64), default="ORIGINAL_STORYTELLING", nullable=False)
    target_duration_seconds = Column(Float, default=60.0, nullable=False)
    aspect_ratio = Column(String(20), default="9:16", nullable=False)
    language = Column(String(20), default="ta-en", nullable=False)

    # Full mission lifecycle state machine
    status = Column(String(50), default="QUEUED", nullable=False, index=True)
    current_step = Column(String(64), default="QUEUED", nullable=False)
    progress_percent = Column(Integer, default=0, nullable=False)
    pause_reason = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)

    # Google Flow browser session & observable credit accounting (no cookie storage!)
    browser_conversation_id = Column(String(128), nullable=True)
    browser_status = Column(String(64), default="NOT_STARTED", nullable=False)
    flow_project_url = Column(String(1024), nullable=True)
    flow_account_status = Column(String(64), default="UNVERIFIED", nullable=False)

    credit_allowance = Column(Float, nullable=True)
    credits_estimated = Column(Float, default=0.0, nullable=False)
    credits_used = Column(Float, default=0.0, nullable=False)
    max_credits_authorized = Column(Float, default=100.0, nullable=False)

    revision_count = Column(Integer, default=0, nullable=False)
    max_revisions = Column(Integer, default=3, nullable=False)
    qa_report_json = Column(JSON, nullable=True)
    creative_review_json = Column(JSON, nullable=True)
    final_export_path = Column(String(1024), nullable=True)
    completion_report_json = Column(JSON, nullable=True)

    temporal_workflow_id = Column(String(255), nullable=True, index=True)
    temporal_run_id = Column(String(128), nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    project = relationship("Project")
    scenes = relationship(
        "MissionScene",
        back_populates="mission",
        cascade="all, delete-orphan",
        order_by="MissionScene.scene_number",
    )
    audit_events = relationship(
        "MissionAuditEvent",
        back_populates="mission",
        cascade="all, delete-orphan",
        order_by="MissionAuditEvent.created_at",
    )


class MissionScene(Base):
    """Individual scene checkpoint inside an autonomous ProductionMission."""
    __tablename__ = "mission_scenes"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    mission_id = Column(String(36), ForeignKey("production_missions.id", ondelete="CASCADE"), nullable=False, index=True)
    storyboard_id = Column(String(36), ForeignKey("storyboards.id", ondelete="SET NULL"), nullable=True)
    scene_number = Column(Integer, nullable=False)
    title = Column(String(255), nullable=False)

    visual_description = Column(Text, nullable=False)
    generation_prompt = Column(Text, nullable=False)
    generation_method = Column(String(50), default="TEXT_TO_VIDEO", nullable=False)
    selected_model = Column(String(100), nullable=True)

    character_ref_ids_json = Column(JSON, nullable=True)
    env_ref_ids_json = Column(JSON, nullable=True)
    start_frame_path = Column(String(1024), nullable=True)
    end_frame_path = Column(String(1024), nullable=True)
    dependencies_json = Column(JSON, nullable=True)

    status = Column(String(50), default="PENDING", nullable=False, index=True)
    flow_generation_label = Column(String(255), nullable=True)
    downloaded_path = Column(String(1024), nullable=True)
    imported_source_media_id = Column(String(36), ForeignKey("source_media.id", ondelete="SET NULL"), nullable=True)
    imported_sha256 = Column(String(64), nullable=True)

    duration_seconds = Column(Float, default=5.0, nullable=False)
    credit_cost = Column(Float, default=0.0, nullable=False)
    attempt_count = Column(Integer, default=0, nullable=False)
    max_attempts = Column(Integer, default=3, nullable=False)

    version_history_json = Column(JSON, nullable=True)
    qa_report_json = Column(JSON, nullable=True)
    error_code = Column(String(100), nullable=True)
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("mission_id", "scene_number", name="uq_mission_scene_number"),
    )

    mission = relationship("ProductionMission", back_populates="scenes")
    storyboard = relationship("Storyboard")
    imported_source_media = relationship("SourceMedia")


class MissionAuditEvent(Base):
    """Durable state transition, Flow operation, credit & error audit log for a mission."""
    __tablename__ = "mission_audit_events"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    mission_id = Column(String(36), ForeignKey("production_missions.id", ondelete="CASCADE"), nullable=False, index=True)
    scene_id = Column(String(36), ForeignKey("mission_scenes.id", ondelete="SET NULL"), nullable=True, index=True)
    event_type = Column(String(80), nullable=False, index=True)
    from_status = Column(String(50), nullable=True)
    to_status = Column(String(50), nullable=True)
    actor = Column(String(100), default="SYSTEM", nullable=False)
    details_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    mission = relationship("ProductionMission", back_populates="audit_events")


# Universal Connectors Hub models
from backend.app.modules.connectors.models import (
    Connector,
    ConnectorCredential,
    ConnectorCapability,
    ConnectorPermission,
    ConnectorExecution,
    ConnectorActionApproval,
    WebhookSubscription,
    WebhookDelivery,
    ConnectorAuditEvent,
)

# ULTRON Skills models
from backend.app.modules.skills.models import (
    SkillRecord,
    SkillAuditRecord,
)

# ULTRON AI Intelligence & Model Provider Layer models
from backend.app.modules.ai_intelligence.models import (
    ModelProviderRecord,
    ModelRegistrationRecord,
    ModelRoutingProfileRecord,
    ModelUsageAuditRecord,
)

# ULTRON Core models
from backend.app.modules.ultron_core.db_models import (
    UltronTask,
    UltronObjective,
    UltronTaskCheckpoint,
    UltronBuildStage,
    UltronBuildComponent,
    UltronBuildDependency,
    UltronBuildEvent,
)

# ULTRON Stage 7 LangGraph Super Agent Runtime models
from backend.app.modules.agent_runtime.db_models import (
    UltronMissionRecord,
    UltronProgressRecord,
    UltronSpecialistRecord,
    UltronQualityVerificationRecord,
    UltronWatchdogAlertRecord,
)

# ULTRON Stage 8 Advanced Memory & Knowledge models
from backend.app.modules.memory.db_models import (
    UltronMemoryRecord,
    UltronMemoryRelationshipRecord,
    UltronDocumentChunkRecord,
    UltronMemoryAuditRecord,
)

# ULTRON Stage 9 Kingdom Management & Parallel Execution models
from backend.app.modules.kingdom.db_models import (
    UltronDepartmentRecord,
    UltronKingdomAgentRecord,
    UltronWorkerRecord,
    UltronObservationRecord,
    UltronEvaluationRecord,
    UltronIncidentRecord,
    UltronResourceRecord,
    UltronOperationalReportRecord,
)

# ULTRON Stage 10 Universal Device & Service Access models
from backend.app.modules.universal_access.db_models import (
    UltronDeviceRecord,
    UltronServiceRecord,
    UltronAccessCredentialRecord,
    UltronAccessSessionRecord,
    UltronAccessAuditRecord,
)

# ULTRON Stage 11 & Stage 12 Full Skill Kingdom & Evolution models
from backend.app.modules.skill_kingdom.db_models import (
    UltronSkillRecord,
    UltronSkillVersionRecord,
    UltronSkillCompositionRecord,
    UltronSkillActivationRecord,
    UltronSkillEvaluationRecord,
    UltronSkillGapRecord,
    UltronSkillEvolutionRunRecord,
    UltronSkillCandidateRecord,
    UltronSkillBenchmarkRecord,
    UltronSkillRegressionRecord,
    SkillLifecycleState,
    SkillRiskLevel,
    SkillExecutionMode,
    SkillPackageType,
    SkillCandidateTrustState,
    SkillEvolutionRunStatus,
)

# ULTRON Stage 13 Command Centre models
from backend.app.modules.command_centre.db_models import (
    UltronCommandAuditRecord,
    UltronCommandSessionRecord,
    OperationalMode,
    AlertLevel,
)

# ULTRON Stage 14 Production Hardening models
from backend.app.modules.production_hardening.db_models import (
    UltronHardeningAuditRecord,
    UltronScenarioExecutionRecord,
    AuditVerdict,
)
