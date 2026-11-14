#!/usr/bin/env python3
"""Build the ULTRON native shell as a Windows executable with PyInstaller."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DIST_DIR = HERE / "dist"
BUILD_DIR = HERE / "build"


def main() -> None:
    pyinstaller = shutil.which("pyinstaller") or shutil.which("pyinstaller.exe")
    if not pyinstaller:
        raise SystemExit("PyInstaller is not installed in this Python environment. Install it with: python -m pip install pyinstaller")
    command = [
        pyinstaller,
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", "ULTRON",
        "--distpath", str(DIST_DIR),
        "--workpath", str(BUILD_DIR),
        "--specpath", str(HERE),
        str(HERE / "ultron_desktop.py"),
    ]
    result = subprocess.run(command, cwd=str(ROOT))
    if result.returncode:
        raise SystemExit(result.returncode)
    output = DIST_DIR / "ULTRON.exe"
    print(f"Built desktop launcher: {output}")
    print("Run it from this workspace, or set ULTRON_WORKSPACE to the workspace path before launching it elsewhere.")


if __name__ == "__main__":
    main()
