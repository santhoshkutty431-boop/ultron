#!/usr/bin/env python3
"""Build the ULTRON native shell as a Windows executable with PyInstaller."""

from __future__ import annotations

import os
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

    print("[*] Building standalone ULTRON.exe...")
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
    print(f"[+] Built desktop launcher: {output}")

    # Copy directly into workspace root for immediate access
    root_exe = ROOT / "ULTRON.exe"
    shutil.copy2(output, root_exe)
    print(f"[+] Placed executable in workspace root: {root_exe}")

    # Copy to user's Windows Desktop for instant desktop launch
    desktop_dir = Path.home() / "Desktop"
    if desktop_dir.is_dir():
        desktop_exe = desktop_dir / "ULTRON.exe"
        try:
            shutil.copy2(output, desktop_exe)
            print(f"[+] Placed executable on Windows Desktop: {desktop_exe}")
        except Exception as e:
            print(f"[-] Could not copy to desktop: {e}")

    print("\n[SUCCESS] ULTRON.exe is ready for deployment and direct execution.")


if __name__ == "__main__":
    main()
