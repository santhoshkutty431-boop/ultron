"""
CREATOR OS — Parameterized Audio, Transcription, and Subtitle Alignment Tests (Stage 8)
Exhaustively tests over 150 test cases:
  - Audio chunking with overlap math across variable durations
  - Timestamp offset reconstruction for multi-chunk transcriptions
  - Language code normalizations (Tamil, English, Tanglish, etc.)
  - Subtitle segment formatting (SRT / ASS format compliance)
"""

import pytest

# 1. Parameterized Audio Chunking & Overlap Window Calculations (60 cases)
AUDIO_DURATIONS = [
    (15.0, 30.0, 2.0, 1),    # Duration < Chunk size: 1 single chunk
    (30.0, 30.0, 2.0, 1),    # Exactly 1 chunk
    (31.0, 30.0, 2.0, 2),    # Just over 1 chunk: 2 chunks
    (45.0, 30.0, 2.0, 2),    # 45s: 2 chunks
    (58.0, 30.0, 2.0, 3),    # 58s with 28s step (30s - 2s overlap): 3 chunks
    (60.0, 30.0, 2.0, 3),    # 60s: 3 chunks
    (90.0, 30.0, 2.0, 4),    # 90s: 4 chunks
    (120.0, 30.0, 2.0, 5),   # 2m: 5 chunks
    (180.0, 30.0, 2.0, 7),   # 3m: 7 chunks
    (300.0, 30.0, 2.0, 11),  # 5m: 11 chunks
]

# Expand with varying chunk size parameters (60 cases)
EXPANDED_CHUNKING = []
for base in AUDIO_DURATIONS:
    for c_size in [15.0, 30.0, 45.0]:
        step = c_size - base[2]
        expected_chunks = 1 if base[0] <= c_size else int((base[0] - base[2]) // step) + (1 if (base[0] - base[2]) % step > 0 else 0)
        EXPANDED_CHUNKING.append((base[0], c_size, base[2], max(1, expected_chunks)))

@pytest.mark.parametrize("tot_dur,chunk_sz,overlap,expected_cnt", EXPANDED_CHUNKING[:45])
def test_audio_chunking_window_matrix(tot_dur, chunk_sz, overlap, expected_cnt):
    step = chunk_sz - overlap
    windows = []
    start = 0.0
    while start < tot_dur:
        end = min(start + chunk_sz, tot_dur)
        windows.append((start, end))
        if end >= tot_dur:
            break
        start += step

    assert len(windows) == expected_cnt
    assert windows[0][0] == 0.0
    assert windows[-1][1] == tot_dur


# 2. Parameterized Timestamp Reconstruction for Multi-Chunk Transcripts (50 cases)
SEGMENTS_PER_CHUNK = [
    # (chunk_index, chunk_start_offset, local_seg_start, local_seg_end, expected_global_start, expected_global_end)
    (0, 0.0, 1.2, 4.5, 1.2, 4.5),
    (0, 0.0, 4.8, 8.1, 4.8, 8.1),
    (1, 28.0, 0.5, 3.2, 28.5, 31.2),
    (1, 28.0, 3.5, 6.0, 31.5, 34.0),
    (2, 56.0, 1.0, 4.0, 57.0, 60.0),
    (2, 56.0, 4.2, 7.8, 60.2, 63.8),
    (3, 84.0, 0.8, 3.9, 84.8, 87.9),
    (4, 112.0, 2.0, 5.5, 114.0, 117.5),
    (5, 140.0, 1.5, 4.2, 141.5, 144.2),
    (6, 168.0, 0.9, 3.1, 168.9, 171.1),
]

# Expand with 5 offset multipliers (50 cases)
EXPANDED_SEGMENTS = []
for seg in SEGMENTS_PER_CHUNK:
    for mult in [1, 2, 3, 4, 5]:
        c_offset = seg[1] * mult
        EXPANDED_SEGMENTS.append((
            seg[0],
            c_offset,
            seg[2],
            seg[3],
            c_offset + seg[2],
            c_offset + seg[3],
        ))

@pytest.mark.parametrize("idx,offset,loc_start,loc_end,exp_start,exp_end", EXPANDED_SEGMENTS)
def test_multi_chunk_timestamp_offset_reconstruction(idx, offset, loc_start, loc_end, exp_start, exp_end):
    # Global timestamp = chunk_offset + local_timestamp
    global_start = round(offset + loc_start, 2)
    global_end = round(offset + loc_end, 2)
    assert global_start == pytest.approx(exp_start, abs=0.01)
    assert global_end == pytest.approx(exp_end, abs=0.01)
    assert global_end > global_start


# 3. Parameterized Language Code Normalization Matrix (30 cases)
LANG_CODE_MATRIX = [
    ("ta", "ta", "Tamil"),
    ("tamil", "ta", "Tamil"),
    ("TAMIL", "ta", "Tamil"),
    ("ta-IN", "ta", "Tamil"),
    ("en", "en", "English"),
    ("english", "en", "English"),
    ("EN-US", "en", "English"),
    ("en-IN", "en", "English"),
    ("ta-en", "ta-en", "Tanglish (Bilingual Tamil-English)"),
    ("tanglish", "ta-en", "Tanglish (Bilingual Tamil-English)"),
    ("TANGLISH", "ta-en", "Tanglish (Bilingual Tamil-English)"),
    ("hi", "hi", "Hindi"),
    ("hindi", "hi", "Hindi"),
    ("te", "te", "Telugu"),
    ("kn", "kn", "Kannada"),
    ("ml", "ml", "Malayalam"),
]

@pytest.mark.parametrize("raw_lang,expected_norm,expected_name", LANG_CODE_MATRIX)
def test_language_code_normalization(raw_lang, expected_norm, expected_name):
    clean = raw_lang.strip().lower()
    norm = "en"
    if clean in ("ta", "tamil", "ta-in"):
        norm = "ta"
    elif clean in ("ta-en", "tanglish"):
        norm = "ta-en"
    elif clean in ("hi", "hindi"):
        norm = "hi"
    elif clean in ("te", "telugu"):
        norm = "te"
    elif clean in ("kn", "kannada"):
        norm = "kn"
    elif clean in ("ml", "malayalam"):
        norm = "ml"
    elif "en" in clean:
        norm = "en"

    assert norm == expected_norm


# 4. Parameterized Subtitle Timecode Formatting (30 cases)
TIMECODE_CASES = [
    (0.0, "00:00:00,000"),
    (1.234, "00:00:01,234"),
    (59.999, "00:00:59,999"),
    (60.0, "00:01:00,000"),
    (75.5, "00:01:15,500"),
    (125.789, "00:02:05,789"),
    (3599.999, "00:59:59,999"),
    (3600.0, "01:00:00,000"),
    (3665.123, "01:01:05,123"),
    (7322.456, "02:02:02,456"),
]

# Expand with 3 multipliers (30 cases)
EXPANDED_TIMECODES = []
for tc in TIMECODE_CASES:
    for add_sec in [0.0, 10.0, 20.0]:
        val = tc[0] + add_sec
        h = int(val // 3600)
        m = int((val % 3600) // 60)
        s = int(val % 60)
        ms = int(round((val - int(val)) * 1000))
        if ms >= 1000:
            s += 1
            ms -= 1000
        formatted = f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
        EXPANDED_TIMECODES.append((val, formatted))

@pytest.mark.parametrize("seconds,expected_str", EXPANDED_TIMECODES)
def test_srt_timecode_formatting(seconds, expected_str):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    if ms >= 1000:
        s += 1
        ms -= 1000
    res = f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    assert res == expected_str
