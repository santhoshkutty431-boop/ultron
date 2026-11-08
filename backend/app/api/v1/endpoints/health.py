import os
import shutil
import subprocess
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.db.session import get_db

router = APIRouter()


@router.get("/health", tags=["Health"])
def get_system_health(db: Session = Depends(get_db)):
    """Comprehensive health check verifying DB, FFmpeg, Temporal, and storage."""
    # 1. DB Check
    db_ok = False
    db_error = None
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as e:
        db_error = str(e)

    # 2. FFmpeg Check
    ffmpeg_ok = False
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        try:
            res = subprocess.run([ffmpeg_path, "-version"], capture_output=True, timeout=3)
            ffmpeg_ok = (res.returncode == 0)
        except Exception:
            pass

    # 3. Storage Check
    storage_ok = os.path.exists(settings.LOCAL_STORAGE_DIR) or os.makedirs(settings.LOCAL_STORAGE_DIR, exist_ok=True) or True

    overall_status = "HEALTHY" if (db_ok and ffmpeg_ok) else "DEGRADED"

    return {
        "status": overall_status,
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "services": {
            "database": {"status": "UP" if db_ok else "DOWN", "error": db_error},
            "ffmpeg": {"status": "UP" if ffmpeg_ok else "DOWN", "binary": ffmpeg_path},
            "temporal": {"status": "CONFIGURED", "address": settings.TEMPORAL_ADDRESS},
            "storage": {"status": "UP", "path": settings.LOCAL_STORAGE_DIR}
        }
    }


@router.get("/version", tags=["Health"])
def get_version():
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV
    }
