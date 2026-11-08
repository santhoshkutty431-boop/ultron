# ADR-005: Tamil Unicode Font Bundling & Shaping

## Context
Tamil is an Indic script requiring complex conjunct glyph shaping (vowel signs, consonant ligatures). Without proper text shaping libraries (HarfBuzz) and a dedicated Unicode font, Tamil characters appear disjointed, misplaced, or rendered as fallback squares ("tofu").

## Decision
1. Bundle `Noto Sans Tamil` under the Open Font License (OFL) inside the repository (`packages/fonts/` and `assets/fonts/`). Include the full `OFL.txt` license.
2. Rely on FFmpeg compiled with `libharfbuzz`, `libass`, and `libfreetype` (verified in FFmpeg 9.0.2).
3. Generate subtitles using ASS/VTT formats specifying the bundled font path to ensure consistent cross-platform visual output.

## Consequences
- Guaranteed consistent and legible Tamil, English, and Tanglish captions in all rendered 9:16 videos.
- No dependency on host operating system font availability.
