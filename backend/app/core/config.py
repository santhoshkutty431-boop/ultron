import os
from pathlib import Path
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[3] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "ULTRON"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    ULTRON_LOCAL_TRUSTED_MODE: bool = True

    API_PREFIX: str = "/api/v1"
    APP_BASE_URL: str = "http://localhost:3000"
    API_BASE_URL: str = "http://localhost:8001"

    # Database: Supports SQLite for zero-dependency local dev and PostgreSQL for staging/prod
    DATABASE_URL: str = "sqlite:///./creator_os.db"

    # Redis Cache / Rate Limiting
    REDIS_URL: str = "redis://localhost:6379/0"

    # Temporal Durable Workflows
    TEMPORAL_ADDRESS: str = "localhost:7233"
    TEMPORAL_NAMESPACE: str = "default"

    # Storage: S3 / MinIO / Local storage
    S3_ENDPOINT: Optional[str] = "http://localhost:9000"
    S3_BUCKET: str = "creator-os-media"
    S3_ACCESS_KEY_ID: Optional[str] = None
    S3_SECRET_ACCESS_KEY: Optional[str] = None
    S3_REGION: str = "us-east-1"
    LOCAL_STORAGE_DIR: str = str(Path(__file__).resolve().parents[3] / "storage")

    @property
    def STORAGE_LOCAL_ROOT(self) -> str:
        """Backward-compatible alias for LOCAL_STORAGE_DIR."""
        return self.LOCAL_STORAGE_DIR

    # Local Whisper / Faster-Whisper configuration (CPU-safe defaults)
    LOCAL_WHISPER_MODEL: str = "base"
    LOCAL_WHISPER_DEVICE: str = "cpu"
    LOCAL_WHISPER_COMPUTE_TYPE: str = "int8"
    LOCAL_WHISPER_CPU_THREADS: int = 4

    # Security & Keys
    SESSION_SECRET: str = "creator_os_default_insecure_dev_session_secret_change_me_32b"
    SECRET_ENCRYPTION_KEY: str = "creator_os_encryption_key_32bytes_sample_dev!"

    # Meta Graph API Version (Centralized configuration)
    META_GRAPH_API_VERSION: str = "v27.0"

    # ULTRON Skills System
    SKILLS_DIR: str = str(Path(__file__).resolve().parents[3] / "packages" / "skills")
    SKILLS_MAX_TOKEN_BUDGET: int = 8000
    SKILLS_MAX_COUNT: int = 5

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8001",
        "http://127.0.0.1:8001",
    ]

    # InstaBox 5-Node SuperCluster Distributed Intelligence Configuration
    INSTABOX_ENABLED: bool = True
    INSTABOX_GATEWAY_URL: str = "http://127.0.0.1:8000"
    INSTABOX_OPENAI_BASE_URL: str = "http://127.0.0.1:8000/v1"
    INSTABOX_STATUS_URL: str = "http://127.0.0.1:8000/api/status"
    INSTABOX_ENDPOINTS_PATH: str = "C:/Users/Admin/Music/instabox.sh/llm_endpoints.json"
    INSTABOX_TIMEOUT: float = 120.0
    INSTABOX_MAX_CONCURRENT_PER_NODE: int = 4
    INSTABOX_NODE_RECOVERY_COOLDOWN_SECONDS: float = 60.0

    # Optional AI Providers (Default empty: truthful NOT_CONFIGURED state)
    TEXT_MODEL_PROVIDER: Optional[str] = None
    TEXT_MODEL_API_KEY: Optional[str] = None
    TRANSCRIPTION_PROVIDER: Optional[str] = None
    TRANSCRIPTION_API_KEY: Optional[str] = None
    IMAGE_PROVIDER: Optional[str] = None
    IMAGE_PROVIDER_API_KEY: Optional[str] = None
    VIDEO_PROVIDER: Optional[str] = None
    VIDEO_PROVIDER_API_KEY: Optional[str] = None
    SPEECH_PROVIDER: Optional[str] = None
    SPEECH_PROVIDER_API_KEY: Optional[str] = None

    # Social OAuth
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    META_APP_ID: Optional[str] = None
    META_APP_SECRET: Optional[str] = None
    OAUTH_REDIRECT_BASE_URL: str = "http://localhost:8001"


settings = Settings()
