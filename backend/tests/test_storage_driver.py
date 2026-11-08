import os
import shutil
import tempfile
from pathlib import Path
import pytest
from backend.app.modules.media.storage import (
    LocalStorageDriver,
    S3StorageDriver,
    StorageFileNotFoundError,
    StorageSecurityError,
    get_storage_driver,
)


@pytest.fixture
def temp_storage():
    tmp_dir = tempfile.mkdtemp(prefix="creator_storage_test_")
    driver = LocalStorageDriver(base_dir=tmp_dir)
    yield driver, Path(tmp_dir)
    shutil.rmtree(tmp_dir, ignore_errors=True)


def test_local_storage_driver_save_and_retrieve(temp_storage):
    driver, base_path = temp_storage
    test_bytes = b"Hello Creator OS Media Storage Engine"

    # Save bytes
    key = "projects/proj_123/original.txt"
    saved_path_str = driver.save_bytes(test_bytes, key)

    assert driver.file_exists(key) is True
    assert driver.get_file_size(key) == len(test_bytes)

    # Check path
    file_path = driver.get_file_path(key)
    assert file_path.is_file()
    assert file_path.read_bytes() == test_bytes

    # Delete
    deleted = driver.delete_file(key)
    assert deleted is True
    assert driver.file_exists(key) is False


def test_local_storage_driver_stream_offset(temp_storage):
    driver, _ = temp_storage
    data = b"0123456789ABCDEF"
    key = "stream_test.bin"
    driver.save_bytes(data, key)

    with driver.get_stream(key, offset=10) as stream:
        read_data = stream.read()
        assert read_data == b"ABCDEF"


def test_local_storage_driver_path_traversal_protection(temp_storage):
    driver, _ = temp_storage

    malicious_keys = [
        "../../etc/passwd",
        "..\\..\\windows\\system32\\calc.exe",
        "sub/../../../../secret.key",
    ]

    for key in malicious_keys:
        with pytest.raises(StorageSecurityError):
            driver.save_bytes(b"attack", key)

        with pytest.raises(StorageSecurityError):
            driver.file_exists(key)


def test_s3_storage_driver_truthful_unconfigured_state():
    driver = S3StorageDriver(access_key=None, secret_key=None)
    assert driver.is_configured() is False
    assert driver.file_exists("test.mp4") is False
    assert driver.get_file_size("test.mp4") == 0
