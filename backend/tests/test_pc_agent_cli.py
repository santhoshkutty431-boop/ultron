import hashlib
import json
import subprocess
import sys
from pathlib import Path
import pytest
from backend.app.modules.media.ffprobe import FFprobeExtractor


def test_pc_agent_script_syntax_and_help():
    agent_script = Path("packages/pc-agent/creator_pc_agent.py")
    assert agent_script.is_file()

    res = subprocess.run(
        [sys.executable, str(agent_script), "--help"],
        capture_output=True,
        text=True,
        check=False
    )
    assert res.returncode == 0
    assert "CREATOR OS PC Companion Agent" in res.stdout
    assert "register" in res.stdout
    assert "upload" in res.stdout
    assert "heartbeat" in res.stdout


def test_pc_agent_checksum_computation():
    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    assert fixture_path.is_file()

    # Import pc agent module
    sys.path.insert(0, str(Path("packages/pc-agent").resolve()))
    import creator_pc_agent

    computed = creator_pc_agent.compute_sha256(fixture_path)
    expected = hashlib.sha256(fixture_path.read_bytes()).hexdigest().lower()
    assert computed == expected
