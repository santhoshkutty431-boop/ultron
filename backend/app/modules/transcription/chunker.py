import logging
import shutil
import subprocess
from pathlib import Path
from typing import List, Tuple
from backend.app.modules.transcription.schemas import (
    TranscriptResult,
    TranscriptSegmentSchema,
    TranscriptWordSchema,
)

logger = logging.getLogger("creator_os.transcription.chunker")


class AudioChunker:
    """
    Safely partitions long audio files into overlapping segments and reconstructs
    monotonically accurate timestamps when processing long videos.
    """

    def __init__(self, chunk_duration_seconds: float = 300.0, overlap_seconds: float = 2.0):
        self.chunk_duration = chunk_duration_seconds
        self.overlap = overlap_seconds
        self.ffmpeg_binary = self._resolve_ffmpeg()

    @staticmethod
    def _resolve_ffmpeg() -> str:
        resolved = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
        if not resolved:
            candidates = [
                r"C:\Users\Admin\AppData\Roaming\npm\ffmpeg.exe",
                r"C:\Users\Admin\tools\ffmpeg\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe",
            ]
            for c in candidates:
                if Path(c).is_file():
                    return c
        return resolved or "ffmpeg"

    def split_audio(self, audio_path: Path, output_dir: Path, total_duration: float) -> List[Tuple[Path, float]]:
        """
        Splits audio into overlapping chunks. Returns list of (chunk_file_path, start_offset_seconds).
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        chunks: List[Tuple[Path, float]] = []

        start = 0.0
        idx = 0
        while start < total_duration:
            duration = min(self.chunk_duration, total_duration - start)
            chunk_file = output_dir / f"chunk_{idx:04d}.wav"

            cmd = [
                self.ffmpeg_binary,
                "-y",
                "-ss", str(round(start, 3)),
                "-t", str(round(duration, 3)),
                "-i", str(audio_path),
                "-ac", "1",
                "-ar", "16000",
                str(chunk_file)
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode == 0 and chunk_file.is_file():
                chunks.append((chunk_file, start))
            else:
                logger.error(f"Failed to extract chunk {idx}: {res.stderr[:200]}")
                break

            idx += 1
            start += (self.chunk_duration - self.overlap)

        return chunks

    @staticmethod
    def merge_chunk_transcripts(chunk_results: List[Tuple[TranscriptResult, float]]) -> TranscriptResult:
        """
        Merges chunk transcripts with offset compensation, deduplicating words in overlap windows.
        """
        if not chunk_results:
            return TranscriptResult(
                language="ta-en",
                detected_language="ta-en",
                duration_seconds=0.0,
                full_text="",
                segments=[],
                provider_name="AudioChunker"
            )

        merged_segments: List[TranscriptSegmentSchema] = []
        seg_idx = 0
        overall_lang = chunk_results[0][0].language
        provider_name = chunk_results[0][0].provider_name
        model_id = chunk_results[0][0].model_id
        last_added_end = 0.0

        for t_res, offset in chunk_results:
            for s in t_res.segments:
                adj_start = round(s.start_time + offset, 3)
                adj_end = round(s.end_time + offset, 3)

                # Skip segment if it falls entirely within already processed overlap region
                if adj_end <= last_added_end:
                    continue

                adj_words = []
                for w in s.words:
                    w_start = round(w.start_time + offset, 3)
                    w_end = round(w.end_time + offset, 3)
                    if w_end > last_added_end:
                        adj_words.append(
                            TranscriptWordSchema(
                                word=w.word,
                                start_time=w_start,
                                end_time=w_end,
                                confidence=w.confidence
                            )
                        )

                merged_segments.append(
                    TranscriptSegmentSchema(
                        segment_index=seg_idx,
                        start_time=adj_start,
                        end_time=adj_end,
                        text=s.text,
                        language=s.language,
                        confidence=s.confidence,
                        speaker_id=s.speaker_id,
                        words=adj_words
                    )
                )
                seg_idx += 1
                last_added_end = max(last_added_end, adj_end)

        full_text = " ".join(seg.text for seg in merged_segments).strip()
        total_duration = merged_segments[-1].end_time if merged_segments else 0.0

        return TranscriptResult(
            language=overall_lang,
            detected_language=overall_lang,
            duration_seconds=total_duration,
            full_text=full_text,
            segments=merged_segments,
            provider_name=provider_name,
            model_id=model_id
        )
