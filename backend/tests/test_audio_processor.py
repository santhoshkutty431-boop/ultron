from backend.app.modules.rendering.audio import AudioProcessor


def test_audio_processor_single_track_filter():
    args, map_tag = AudioProcessor.build_audio_filter(
        clip_duration=30.0,
        volume=1.2,
        normalize=True,
        fade_in=0.5,
        fade_out=1.0,
        has_bgm=False
    )

    assert map_tag == "0:a"
    assert "-af" in args
    filter_str = args[1]
    assert "volume=1.20" in filter_str
    assert "afade=t=in:ss=0:d=0.50" in filter_str
    assert "afade=t=out:st=29.00:d=1.00" in filter_str
    assert "loudnorm=I=-16:TP=-1.5:LRA=11" in filter_str


def test_audio_processor_speech_ducking_filter():
    args, map_tag = AudioProcessor.build_audio_filter(
        clip_duration=15.0,
        volume=1.0,
        normalize=True,
        has_bgm=True,
        bgm_volume=0.20,
        ducking=True
    )

    assert map_tag == "[aout]"
    assert "-filter_complex" in args
    filter_str = args[1]
    # Check sidechain compression ducking filter
    assert "sidechaincompress" in filter_str
    assert "amix=inputs=2" in filter_str
    assert "loudnorm=I=-16" in filter_str
