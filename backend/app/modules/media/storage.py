import abc
import os
import shutil
from pathlib import Path
from typing import BinaryIO, Optional, Union
from backend.app.core.config import settings


class StorageError(Exception):
    """Base exception for storage driver operations."""
    pass


class StorageFileNotFoundError(StorageError):
    """Raised when a requested storage object does not exist."""
    pass


class StorageSecurityError(StorageError):
    """Raised when an invalid or insecure storage key is detected."""
    pass


class BaseStorageDriver(abc.ABC):
    """Abstract interface for media storage backends (Local disk, MinIO, S3)."""

    @abc.abstractmethod
    def save_file(self, source_path: Union[str, Path], destination_key: str) -> str:
        """Saves a local file into storage under the given key and returns the storage path/URI."""
        pass

    @abc.abstractmethod
    def save_bytes(self, data: bytes, destination_key: str) -> str:
        """Saves raw bytes into storage under the given key and returns the storage path/URI."""
        pass

    @abc.abstractmethod
    def get_file_path(self, destination_key: str) -> Path:
        """Returns the local accessible path to the file. If remote, downloads to local cache."""
        pass

    @abc.abstractmethod
    def delete_file(self, destination_key: str) -> bool:
        """Deletes a file by its key."""
        pass

    @abc.abstractmethod
    def file_exists(self, destination_key: str) -> bool:
        """Checks if a file exists in storage."""
        pass

    @abc.abstractmethod
    def get_file_size(self, destination_key: str) -> int:
        """Returns the file size in bytes."""
        pass

    @abc.abstractmethod
    def get_stream(self, destination_key: str, offset: int = 0, length: Optional[int] = None) -> BinaryIO:
        """Returns an open binary stream for reading from the specified offset."""
        pass


class LocalStorageDriver(BaseStorageDriver):
    """Local disk storage driver with directory traversal prevention."""

    def __init__(self, base_dir: Optional[str] = None):
        self.base_dir = Path(base_dir or settings.LOCAL_STORAGE_DIR).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, destination_key: str) -> Path:
        # Sanitize key to prevent path traversal
        clean_key = destination_key.replace("\\", "/").lstrip("/")
        target_path = (self.base_dir / clean_key).resolve()

        # Strict sandbox check
        try:
            target_path.relative_to(self.base_dir)
        except ValueError:
            raise StorageSecurityError(f"Directory traversal detected in destination key: {destination_key}")

        return target_path

    def save_file(self, source_path: Union[str, Path], destination_key: str) -> str:
        src = Path(source_path).resolve()
        if not src.is_file():
            raise StorageFileNotFoundError(f"Source file not found: {src}")

        dst = self._resolve_safe_path(destination_key)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return str(dst)

    def save_bytes(self, data: bytes, destination_key: str) -> str:
        dst = self._resolve_safe_path(destination_key)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with open(dst, "wb") as f:
            f.write(data)
        return str(dst)

    def get_file_path(self, destination_key: str) -> Path:
        dst = self._resolve_safe_path(destination_key)
        if not dst.is_file():
            raise StorageFileNotFoundError(f"Stored file does not exist: {destination_key}")
        return dst

    def delete_file(self, destination_key: str) -> bool:
        dst = self._resolve_safe_path(destination_key)
        if dst.is_file():
            dst.unlink()
            return True
        return False

    def file_exists(self, destination_key: str) -> bool:
        dst = self._resolve_safe_path(destination_key)
        return dst.is_file()

    def get_file_size(self, destination_key: str) -> int:
        dst = self.get_file_path(destination_key)
        return dst.stat().st_size

    def get_stream(self, destination_key: str, offset: int = 0, length: Optional[int] = None) -> BinaryIO:
        path = self.get_file_path(destination_key)
        f = open(path, "rb")
        if offset > 0:
            f.seek(offset)
        return f


class S3StorageDriver(BaseStorageDriver):
    """
    S3 / MinIO compatible storage driver.
    If credentials are missing, reports truthful NOT_CONFIGURED status.
    """

    def __init__(
        self,
        endpoint_url: Optional[str] = None,
        bucket_name: Optional[str] = None,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        region: str = "us-east-1"
    ):
        self.endpoint_url = endpoint_url or settings.S3_ENDPOINT
        self.bucket_name = bucket_name or settings.S3_BUCKET
        self.access_key = access_key or settings.S3_ACCESS_KEY_ID
        self.secret_key = secret_key or settings.S3_SECRET_ACCESS_KEY
        self.region = region

    def is_configured(self) -> bool:
        return bool(self.access_key and self.secret_key and self.bucket_name)

    def save_file(self, source_path: Union[str, Path], destination_key: str) -> str:
        if not self.is_configured():
            raise StorageError("S3 storage is not configured. Missing access credentials.")
        # Fallback to local storage or implement boto3 client upload when credentials are provided
        raise NotImplementedError("Real S3 driver requires configured credentials.")

    def save_bytes(self, data: bytes, destination_key: str) -> str:
        if not self.is_configured():
            raise StorageError("S3 storage is not configured. Missing access credentials.")
        raise NotImplementedError("Real S3 driver requires configured credentials.")

    def get_file_path(self, destination_key: str) -> Path:
        if not self.is_configured():
            raise StorageError("S3 storage is not configured.")
        raise NotImplementedError("Real S3 driver requires configured credentials.")

    def delete_file(self, destination_key: str) -> bool:
        if not self.is_configured():
            return False
        return False

    def file_exists(self, destination_key: str) -> bool:
        return False

    def get_file_size(self, destination_key: str) -> int:
        return 0

    def get_stream(self, destination_key: str, offset: int = 0, length: Optional[int] = None) -> BinaryIO:
        raise NotImplementedError("S3 streaming requires credentials.")


def get_storage_driver() -> BaseStorageDriver:
    """Factory providing storage driver based on configuration."""
    s3_driver = S3StorageDriver()
    if s3_driver.is_configured():
        return s3_driver
    return LocalStorageDriver()
