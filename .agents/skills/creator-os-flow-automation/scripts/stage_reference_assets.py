"""
Stage CREATOR OS character or frame reference images safely into the
Antigravity browser_sandbox/uploads or references directory (never workspace root).
"""

import argparse
import shutil
from pathlib import Path


def stage_file(source_path: Path, artifact_dir: Path, role: str) -> Path:
    if not source_path.is_file():
        raise FileNotFoundError(f"Reference file not found: {source_path}")
    target_subdir = "uploads" if role == "upload" else "references"
    dest_dir = artifact_dir / "browser_sandbox" / target_subdir
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / source_path.name
    shutil.copy2(source_path, dest)
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage reference asset for Antigravity browser subagent.")
    parser.add_argument("source", type=Path, help="Absolute path to source image/video asset")
    parser.add_argument("artifact_dir", type=Path, help="Conversation artifact directory path")
    parser.add_argument("--role", choices=["upload", "reference"], default="upload")
    args = parser.parse_args()
    staged = stage_file(args.source.resolve(), args.artifact_dir.resolve(), args.role)
    print(str(staged))


if __name__ == "__main__":
    main()
