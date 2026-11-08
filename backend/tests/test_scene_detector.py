import subprocess
from pathlib import Path
import pytest
from backend.app.modules.analysis.scene_detector import SceneDetector, SceneCut


def test_scene_detector_on_existing_fixture():
    fixture_path = Path("tests/fixtures/media/synthetic_test_short.mp4")
    assert fixture_path.is_file(), "Fixture synthetic_test_short.mp4 must exist"

    detector = SceneDetector(threshold=0.30)
    cuts = detector.detect_scenes(fixture_path)

    assert isinstance(cuts, list)
    assert len(cuts) >= 1
    # Check that timestamp 0.0 is always present as baseline
    assert cuts[0].timestamp_seconds == 0.0
    assert cuts[0].scene_score >= 0.0


def test_scene_detector_identifies_synthetic_scene_transition(tmp_path):
    # Generate a 3-second video with an abrupt scene cut at 1.5s:
    # 0s to 1.5s: pure red
    # 1.5s to 3.0s: pure blue
    out_video = tmp_path / "scene_cut_test.mp4"
    cmd = [
        SceneDetector._resolve_ffmpeg(),
        "-y",
        "-f", "lavfi", "-i", "color=c=red:s=320x240:d=1.5",
        "-f", "lavfi", "-i", "color=c=blue:s=320x240:d=1.5",
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[outv]",
        "-map", "[outv]",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        str(out_video)
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode == 0 and out_video.is_file():
        detector = SceneDetector(threshold=0.30)
        cuts = detector.detect_scenes(out_video)

        # There should be at least initial cut (0.0) and the transition cut near 1.5s
        timestamps = [c.timestamp_seconds for c in cuts]
        assert 0.0 in timestamps
        has_transition = any(1.3 <= t <= 1.7 for t in timestamps)
        assert has_transition, f"Expected scene cut near 1.5s, detected cuts: {timestamps}"


def test_scene_detector_missing_file_raises():
    detector = SceneDetector()
    with pytest.raises(FileNotFoundError):
        detector.detect_scenes(Path("non_existent_video_path.mp4"))
