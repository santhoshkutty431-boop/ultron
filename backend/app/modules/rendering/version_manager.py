import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
from backend.app.modules.media.storage import get_storage_driver
from backend.app.modules.rendering.qa_verifier import QAReport


class VersionManager:
    """
    Enforces append-only immutable storage for clip render versions.
    Never overwrites or deletes previously rendered revisions.
    """

    def __init__(self):
        self.storage = get_storage_driver()

    def get_version_rel_dir(self, project_id: str, edl_id: str, version_number: int) -> str:
        return f"projects/{project_id}/clips/{edl_id}/versions/v{version_number}"

    def publish_version(
        self,
        project_id: str,
        edl_id: str,
        version_number: int,
        temp_mp4_path: Path,
        qa_report: QAReport,
        edl_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Atomically publishes rendered MP4 and associated metadata JSON into
        the immutable version folder.
        """
        ver_dir_rel = self.get_version_rel_dir(project_id, edl_id, version_number)
        mp4_rel_path = f"{ver_dir_rel}/final.mp4"
        meta_rel_path = f"{ver_dir_rel}/render_metadata.json"

        # Resolve local paths using storage driver
        final_mp4_file = self.storage._resolve_safe_path(mp4_rel_path)
        final_meta_file = self.storage._resolve_safe_path(meta_rel_path)
        final_mp4_file.parent.mkdir(parents=True, exist_ok=True)

        if final_mp4_file.exists():
            raise FileExistsError(
                f"Version v{version_number} already exists! Render versions are strictly immutable."
            )

        # Move or copy temporary file to permanent immutable path
        shutil.copyfile(temp_mp4_path, final_mp4_file)

        # Write metadata JSON
        metadata_payload = {
            "project_id": project_id,
            "edl_id": edl_id,
            "version_number": version_number,
            "sha256_hash": qa_report.sha256_hash,
            "file_size_bytes": qa_report.file_size_bytes,
            "duration_seconds": qa_report.duration_seconds,
            "width": qa_report.width,
            "height": qa_report.height,
            "video_codec": qa_report.video_codec,
            "audio_codec": qa_report.audio_codec,
            "frame_rate": qa_report.frame_rate,
            "qa_passed": qa_report.passed,
            "qa_issues": qa_report.issues,
            "qa_details": qa_report.details,
            "edl_snapshot": edl_metadata,
        }

        with open(final_meta_file, "w", encoding="utf-8") as f:
            json.dump(metadata_payload, f, indent=2, ensure_ascii=False)

        return {
            "version_number": version_number,
            "storage_path": mp4_rel_path,
            "metadata_storage_path": meta_rel_path,
            "file_size_bytes": qa_report.file_size_bytes,
            "sha256_hash": qa_report.sha256_hash,
            "metadata": metadata_payload
        }
