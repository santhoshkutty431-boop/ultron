from pathlib import Path
from typing import List, Optional, Tuple


class AudioProcessor:
    """Constructs FFmpeg filtergraphs for audio normalization, fades, and speech ducking."""

    @classmethod
    def build_audio_filter(
        cls,
        clip_duration: float,
        volume: float = 1.0,
        normalize: bool = True,
        fade_in: float = 0.2,
        fade_out: float = 0.4,
        has_bgm: bool = False,
        bgm_volume: float = 0.15,
        ducking: bool = False,
    ) -> Tuple[List[str], str]:
        """
        Builds audio filtergraph string and input options.
        Returns (additional_inputs_or_args, audio_map_tag).
        """
        filters: List[str] = []

        if not has_bgm:
            # Single audio track processing
            if volume != 1.0:
                filters.append(f"volume={volume:.2f}")

            if fade_in > 0:
                filters.append(f"afade=t=in:ss=0:d={fade_in:.2f}")

            if fade_out > 0 and clip_duration > fade_out:
                fade_start = round(clip_duration - fade_out, 2)
                filters.append(f"afade=t=out:st={fade_start:.2f}:d={fade_out:.2f}")

            if normalize:
                filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")

            filter_str = ",".join(filters) if filters else "anull"
            return ["-af", filter_str], "0:a"

        else:
            # Speech + Background Music with speech-aware ducking
            speech_chain = []
            if volume != 1.0:
                speech_chain.append(f"volume={volume:.2f}")
            speech_chain.append(f"afade=t=in:ss=0:d={fade_in:.2f}")
            if clip_duration > fade_out:
                speech_chain.append(f"afade=t=out:st={round(clip_duration - fade_out, 2)}:d={fade_out:.2f}")
            speech_filter = ",".join(speech_chain) if speech_chain else "anull"

            bgm_filter = f"volume={bgm_volume:.2f},afade=t=in:ss=0:d=1.0,afade=t=out:st={round(clip_duration - 1.0, 2)}:d=1.0"

            if ducking:
                # Ducking using sidechaincompress: music ducks when speech crosses threshold
                complex_filter = (
                    f"[0:a]{speech_filter}[speech];"
                    f"[1:a]{bgm_filter}[music];"
                    f"[music][speech]sidechaincompress=threshold=0.08:ratio=4:attack=20:release=350[ducked_music];"
                    f"[speech][ducked_music]amix=inputs=2:duration=first:dropout_transition=2"
                )
            else:
                # Simple mix
                complex_filter = (
                    f"[0:a]{speech_filter}[speech];"
                    f"[1:a]{bgm_filter}[music];"
                    f"[speech][music]amix=inputs=2:duration=first:dropout_transition=2"
                )

            if normalize:
                complex_filter += ",loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
            else:
                complex_filter += "[aout]"

            return ["-filter_complex", complex_filter], "[aout]"
