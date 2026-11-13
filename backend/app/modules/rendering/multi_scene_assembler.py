import asyncio
import logging
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.modules.media.ffprobe import FFprobeExtractor
from backend.app.modules.rendering.aspect_ratio import AspectRatioCalculator
from backend.app.modules.rendering.audio import AudioProcessor
from backend.app.modules.rendering.ffmpeg_renderer import FFmpegRenderer, FFmpegRenderError, RenderQAError
from backend.app.modules.rendering.qa_verifier import QAReport, RenderQAVerifier
from backend.app.modules.rendering.subtitles import SubtitleGenerator
from backend.app.modules.rendering.version_manager import VersionManager
from backend.app.modules.transcription.schemas import TranscriptSegmentSchema

logger = logging.getLogger("creator_os.rendering.multi_scene")


class SceneClipSpec(BaseModel):
    scene_number: int = Field(..., ge=1)
    clip_path: str
    title: str = ""
    start_offset: float = 0.0
    duration: Optional[float] = None
    dialogue_text: str = ""
    voiceover_path: Optional[str] = None
    sfx_path: Optional[str] = None
    transition: str = "cut"  # cut | crossfade
    transition_duration: float = 0.35
    language: str = "ta"


class MultiSceneAssembler:
    """
    Production multi-scene video assembly engine built on CREATOR OS FFmpeg primitives.
    Normalizes heterogenous scene clips, stitches timelines with cut/crossfade transitions,
    mixes dialogue voiceover + SFX + BGM with ducking, burns HarfBuzz Tamil/English subtitles,
    extracts thumbnails, runs strict RenderQA, and publishes immutable RenderVersion packages.
    """

    def __init__(self, version_manager: Optional[VersionManager] = None):
        self.ffprobe = FFprobeExtractor()
        self.qa_verifier = RenderQAVerifier()
        self.version_manager = version_manager or VersionManager()
        self.ffmpeg_binary = FFmpegRenderer._resolve_ffmpeg()
        self.fonts_dir = FFmpegRenderer._resolve_fonts_dir()

    @staticmethod
    def _escape_filter_path(path: Path | str) -> str:
        return str(path).replace("\\", "/").replace(":", "\\:")

    @staticmethod
    def _default_edge_voice(language: str) -> str:
        lang = (language or "en").lower()
        if lang.startswith("ta"):
            return "ta-IN-PallaviNeural"
        if lang.startswith("hi"):
            return "hi-IN-SwaraNeural"
        return "en-US-AriaNeural"

    def _try_edge_tts(self, text: str, language: str, output_mp3: Path) -> bool:
        """Attempt free neural voiceover synthesis via edge_tts if available; fail cleanly if offline."""
        cleaned = (text or "").strip()
        if not cleaned:
            return False
        try:
            import edge_tts  # type: ignore

            voice = self._default_edge_voice(language)

            async def _synth():
                comm = edge_tts.Communicate(cleaned, voice)
                await comm.save(str(output_mp3))

            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop and loop.is_running():
                import threading

                err_holder: List[BaseException] = []

                def _runner():
                    try:
                        asyncio.run(_synth())
                    except BaseException as exc:
                        err_holder.append(exc)

                t = threading.Thread(target=_runner, daemon=True)
                t.start()
                t.join(timeout=30)
                if err_holder:
                    return False
            else:
                asyncio.run(_synth())
            return output_mp3.is_file() and output_mp3.stat().st_size > 256
        except Exception as exc:
            logger.info("edge_tts synthesis unavailable or offline (%s); falling back to gTTS", exc)
            try:
                from gtts import gTTS  # type: ignore

                lang_code = "ta" if (language or "").lower().startswith("ta") else ("hi" if (language or "").lower().startswith("hi") else "en")
                tts = gTTS(text=cleaned, lang=lang_code)
                tts.save(str(output_mp3))
                return output_mp3.is_file() and output_mp3.stat().st_size > 256
            except Exception as gtts_exc:
                logger.warning("gTTS fallback also unavailable (%s); proceeding without synthetic TTS", gtts_exc)
                return False

    def assemble_story(
        self,
        scenes: List[SceneClipSpec],
        project_id: str,
        edl_id: str,
        version_number: Optional[int] = None,
        target_aspect_ratio: str = "9:16",
        resolution_preset: str = "720p",
        bgm_path: Optional[Path] = None,
        bgm_volume: float = 0.16,
        audio_ducking: bool = True,
        burn_subtitles: bool = True,
        subtitle_font: str = "Noto Sans Tamil",
        auto_tts_dialogue: bool = False,
        verify_genuine_motion: bool = True,
        require_non_silent_audio: bool = False,
        edl_snapshot: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not scenes:
            raise ValueError("Cannot assemble multi-scene story: scene list is empty.")

        ordered_scenes = sorted(scenes, key=lambda s: s.scene_number)
        res_map = AspectRatioCalculator.RESOLUTIONS.get(
            target_aspect_ratio, AspectRatioCalculator.RESOLUTIONS["9:16"]
        )
        target_w, target_h = res_map.get(resolution_preset, res_map["720p"])
        next_version = version_number or self.version_manager.get_next_version_number(project_id, edl_id)

        with tempfile.TemporaryDirectory() as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)
            normalized_files: List[Path] = []
            scene_timings: List[Dict[str, Any]] = []
            subtitle_segments: List[TranscriptSegmentSchema] = []
            voiceover_tracks: List[Dict[str, Any]] = []
            sfx_tracks: List[Dict[str, Any]] = []
            voiceover_modes: List[str] = []

            cumulative_offset = 0.0
            for idx, scene in enumerate(ordered_scenes):
                src_path = Path(scene.clip_path).resolve()
                if not src_path.is_file():
                    raise FileNotFoundError(f"Scene {scene.scene_number} video clip not found: {src_path}")

                if verify_genuine_motion:
                    motion_report = self.qa_verifier.verify_genuine_scene_video(src_path)
                    if not motion_report.passed:
                        raise RenderQAError(
                            f"Scene {scene.scene_number} rejected by genuine-video QA: "
                            + "; ".join(motion_report.issues)
                        )

                meta = self.ffprobe.extract(src_path)
                v_stream = meta.video_stream
                if not v_stream:
                    raise RenderQAError(f"Scene {scene.scene_number} has no video stream: {src_path}")

                avail_dur = max(0.2, meta.duration_seconds - max(0.0, scene.start_offset))
                pad_needed = round(max(0.0, scene.duration - avail_dur), 3) if scene.duration and scene.duration > avail_dur else 0.0
                pad_needed = min(pad_needed, 2.0)
                clip_dur = round(avail_dur + pad_needed, 3)
                crop_box = AspectRatioCalculator.calculate_crop(
                    source_width=v_stream.width,
                    source_height=v_stream.height,
                    target_aspect_ratio=target_aspect_ratio,
                    preset=resolution_preset,
                )

                norm_path = tmp_dir / f"scene_{scene.scene_number:03d}_norm.mp4"
                vf_chain = (
                    f"crop={crop_box.crop_width}:{crop_box.crop_height}:{crop_box.crop_x}:{crop_box.crop_y},"
                    f"scale={target_w}:{target_h},fps=30,setsar=1,format=yuv420p"
                )
                if pad_needed > 0.02:
                    vf_chain += f",tpad=stop_mode=clone:stop_duration={pad_needed}"

                norm_cmd = [
                    self.ffmpeg_binary,
                    "-y",
                    "-ss",
                    str(max(0.0, round(scene.start_offset, 3))),
                    "-t",
                    str(avail_dur),
                    "-i",
                    str(src_path),
                ]
                has_native_audio = meta.audio_stream is not None
                af_chain = "aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo"
                if pad_needed > 0.02:
                    af_chain += f",apad=pad_dur={pad_needed}"

                if has_native_audio:
                    norm_cmd.extend([
                        "-vf",
                        vf_chain,
                        "-af",
                        af_chain,
                    ])
                else:
                    norm_cmd.extend([
                        "-f",
                        "lavfi",
                        "-t",
                        str(clip_dur),
                        "-i",
                        "anullsrc=channel_layout=stereo:sample_rate=44100",
                        "-vf",
                        vf_chain,
                        "-map",
                        "0:v:0",
                        "-map",
                        "1:a:0",
                    ])

                norm_cmd.extend([
                    "-t",
                    str(clip_dur),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "fast",
                    "-crf",
                    "21",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "160k",
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    "-shortest",
                    str(norm_path),
                ])

                norm_res = subprocess.run(norm_cmd, capture_output=True, text=True, check=False, timeout=240)
                if norm_res.returncode != 0 or not norm_path.is_file():
                    raise FFmpegRenderError(
                        f"Scene {scene.scene_number} normalization failed: {norm_res.stderr[:350]}"
                    )

                normalized_files.append(norm_path)
                actual_meta = self.ffprobe.extract(norm_path)
                actual_dur = actual_meta.duration_seconds or clip_dur

                # Track timing offsets accounting for crossfade overlap with previous clip
                if idx > 0 and scene.transition == "crossfade" and scene.transition_duration > 0.1:
                    fade_len = min(scene.transition_duration, actual_dur * 0.4)
                    scene_start_on_timeline = max(0.0, cumulative_offset - fade_len)
                else:
                    fade_len = 0.0
                    scene_start_on_timeline = cumulative_offset

                scene_end_on_timeline = scene_start_on_timeline + actual_dur
                cumulative_offset = scene_end_on_timeline

                scene_timings.append(
                    {
                        "scene_number": scene.scene_number,
                        "start_time": round(scene_start_on_timeline, 3),
                        "end_time": round(scene_end_on_timeline, 3),
                        "duration": round(actual_dur, 3),
                        "transition": scene.transition,
                        "fade_overlap": round(fade_len, 3),
                    }
                )

                # Resolve dialogue subtitle segment
                if scene.dialogue_text.strip():
                    subtitle_segments.append(
                        TranscriptSegmentSchema(
                            id=f"scene-{scene.scene_number}",
                            segment_index=idx,
                            start_time=round(scene_start_on_timeline + 0.1, 3),
                            end_time=round(max(scene_start_on_timeline + 0.5, scene_end_on_timeline - 0.15), 3),
                            text=scene.dialogue_text.strip(),
                            language=scene.language,
                            words=[],
                        )
                    )

                # Resolve dialogue voiceover track
                vo_path: Optional[Path] = None
                if scene.voiceover_path and Path(scene.voiceover_path).is_file():
                    vo_path = Path(scene.voiceover_path).resolve()
                    voiceover_modes.append("supplied")
                elif auto_tts_dialogue and scene.dialogue_text.strip():
                    tts_file = tmp_dir / f"scene_{scene.scene_number:03d}_tts.mp3"
                    if self._try_edge_tts(scene.dialogue_text, scene.language, tts_file):
                        vo_path = tts_file
                        voiceover_modes.append("edge_tts")
                    else:
                        voiceover_modes.append("tts_unavailable_subtitles_only")

                if vo_path is not None:
                    voiceover_tracks.append(
                        {"path": vo_path, "offset_ms": int(scene_start_on_timeline * 1000)}
                    )

                if scene.sfx_path and Path(scene.sfx_path).is_file():
                    sfx_tracks.append(
                        {"path": Path(scene.sfx_path).resolve(), "offset_ms": int(scene_start_on_timeline * 1000)}
                    )

            # Stitch normalized scenes
            stitched_path = tmp_dir / "stitched_raw.mp4"
            if len(normalized_files) == 1:
                shutil.copyfile(normalized_files[0], stitched_path)
            else:
                has_crossfade = any(
                    st["transition"] == "crossfade" and st["fade_overlap"] > 0.05
                    for st in scene_timings[1:]
                )
                if not has_crossfade:
                    concat_list = tmp_dir / "concat.txt"
                    concat_list.write_text(
                        "\n".join(f"file '{p.as_posix()}'" for p in normalized_files),
                        encoding="utf-8",
                    )
                    concat_cmd = [
                        self.ffmpeg_binary,
                        "-y",
                        "-f",
                        "concat",
                        "-safe",
                        "0",
                        "-i",
                        str(concat_list),
                        "-c:v",
                        "libx264",
                        "-preset",
                        "fast",
                        "-crf",
                        "21",
                        "-pix_fmt",
                        "yuv420p",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "192k",
                        "-ar",
                        "44100",
                        str(stitched_path),
                    ]
                else:
                    concat_cmd = [self.ffmpeg_binary, "-y"]
                    for p in normalized_files:
                        concat_cmd.extend(["-i", str(p)])
                    v_filters: List[str] = []
                    a_filters: List[str] = []
                    v_prev = "0:v"
                    a_prev = "0:a"
                    running_end = scene_timings[0]["duration"]
                    for i in range(1, len(normalized_files)):
                        fade_d = scene_timings[i]["fade_overlap"] or 0.3
                        offset = max(0.05, round(running_end - fade_d, 3))
                        v_out = f"v{i}"
                        a_out = f"a{i}"
                        if fade_d > 0.05:
                            v_filters.append(
                                f"[{v_prev}][{i}:v]xfade=transition=fade:duration={fade_d:.3f}:offset={offset:.3f}[{v_out}]"
                            )
                            a_filters.append(
                                f"[{a_prev}][{i}:a]acrossfade=d={fade_d:.3f}[{a_out}]"
                            )
                            running_end = offset + scene_timings[i]["duration"]
                        else:
                            v_filters.append(f"[{v_prev}][{i}:v]concat=n=2:v=1:a=0[{v_out}]")
                            a_filters.append(f"[{a_prev}][{i}:a]concat=n=2:v=0:a=1[{a_out}]")
                            running_end += scene_timings[i]["duration"]
                        v_prev = v_out
                        a_prev = a_out

                    filter_complex = ";".join(v_filters + a_filters)
                    concat_cmd.extend([
                        "-filter_complex",
                        filter_complex,
                        "-map",
                        f"[{v_prev}]",
                        "-map",
                        f"[{a_prev}]",
                        "-c:v",
                        "libx264",
                        "-preset",
                        "fast",
                        "-crf",
                        "21",
                        "-pix_fmt",
                        "yuv420p",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "192k",
                        "-ar",
                        "44100",
                        str(stitched_path),
                    ])

                stitch_res = subprocess.run(concat_cmd, capture_output=True, text=True, check=False, timeout=420)
                if stitch_res.returncode != 0 or not stitched_path.is_file():
                    raise FFmpegRenderError(
                        f"Multi-scene stitch failed: {stitch_res.stderr[:400]}"
                    )

            stitched_meta = self.ffprobe.extract(stitched_path)
            total_duration = round(stitched_meta.duration_seconds, 3)

            # Build mixed speech/voiceover/SFX intermediate audio if additional tracks exist
            has_bgm = bool(bgm_path and Path(bgm_path).is_file())
            assembled_temp = tmp_dir / f"story_v{next_version}_final.mp4"
            ass_path: Optional[Path] = None
            if burn_subtitles and subtitle_segments:
                ass_path = tmp_dir / "story_subtitles.ass"
                SubtitleGenerator.generate_ass(
                    segments=subtitle_segments,
                    output_ass_path=ass_path,
                    clip_start_offset=0.0,
                    play_res_x=target_w,
                    play_res_y=target_h,
                    font_name=subtitle_font,
                    font_size=26 if target_w <= 720 else 36,
                    margin_v=96,
                    word_highlight=False,
                )

            master_cmd = [self.ffmpeg_binary, "-y", "-i", str(stitched_path)]
            extra_input_idx = 1
            audio_mix_inputs: List[str] = ["[0:a]volume=0.85[base_a]"]
            mix_labels: List[str] = ["[base_a]"]
            extra_filter_steps: List[str] = []

            for vo in voiceover_tracks:
                master_cmd.extend(["-i", str(vo["path"])])
                delay = vo["offset_ms"]
                lbl = f"vo{extra_input_idx}"
                extra_filter_steps.append(
                    f"[{extra_input_idx}:a]aresample=44100,adelay={delay}|{delay},volume=1.15[{lbl}]"
                )
                mix_labels.append(f"[{lbl}]")
                extra_input_idx += 1

            for sfx in sfx_tracks:
                master_cmd.extend(["-i", str(sfx["path"])])
                delay = sfx["offset_ms"]
                lbl = f"sfx{extra_input_idx}"
                extra_filter_steps.append(
                    f"[{extra_input_idx}:a]aresample=44100,adelay={delay}|{delay},volume=0.65[{lbl}]"
                )
                mix_labels.append(f"[{lbl}]")
                extra_input_idx += 1

            bgm_input_idx: Optional[int] = None
            if has_bgm:
                master_cmd.extend(["-stream_loop", "-1", "-i", str(Path(bgm_path).resolve())])
                bgm_input_idx = extra_input_idx
                extra_input_idx += 1

            vf_master: List[str] = []
            if ass_path and ass_path.is_file():
                escaped_ass = self._escape_filter_path(ass_path)
                escaped_fonts = self._escape_filter_path(self.fonts_dir)
                vf_master.append(f"subtitles=filename='{escaped_ass}':fontsdir='{escaped_fonts}'")

            if len(mix_labels) == 1 and not has_bgm:
                if vf_master:
                    master_cmd.extend(["-vf", ",".join(vf_master)])
                audio_args, _audio_map = AudioProcessor.build_audio_filter(
                    clip_duration=total_duration,
                    volume=1.0,
                    normalize=True,
                    fade_in=0.15,
                    fade_out=0.35,
                    has_bgm=False,
                )
                master_cmd.extend(audio_args)
                master_cmd.extend(["-map", "0:v:0", "-map", "0:a:0"])
            else:
                all_filters: List[str] = []
                video_map = "0:v:0"
                if vf_master:
                    all_filters.append(f"[0:v]{','.join(vf_master)}[vout]")
                    video_map = "[vout]"

                all_a_filters = list(audio_mix_inputs) + extra_filter_steps
                if len(mix_labels) > 1:
                    all_a_filters.append(
                        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[fg_audio]"
                    )
                else:
                    all_a_filters.append(f"{mix_labels[0]}acopy[fg_audio]")

                if bgm_input_idx is not None:
                    fade_out_st = max(0.1, round(total_duration - 1.0, 2))
                    all_a_filters.append(
                        f"[{bgm_input_idx}:a]aresample=44100,atrim=0:{total_duration:.3f},"
                        f"volume={bgm_volume:.2f},afade=t=in:ss=0:d=0.8,afade=t=out:st={fade_out_st:.2f}:d=1.0[bgm_a]"
                    )
                    if audio_ducking:
                        all_a_filters.append(
                            "[bgm_a][fg_audio]sidechaincompress=threshold=0.06:ratio=4:attack=20:release=350[duck_bgm]"
                        )
                        all_a_filters.append(
                            "[fg_audio][duck_bgm]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
                        )
                    else:
                        all_a_filters.append(
                            "[fg_audio][bgm_a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
                        )
                else:
                    all_a_filters.append("[fg_audio]loudnorm=I=-16:TP=-1.5:LRA=11[aout]")

                all_filters.extend(all_a_filters)
                master_cmd.extend(["-filter_complex", ";".join(all_filters), "-map", video_map, "-map", "[aout]"])

            master_cmd.extend([
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "21",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "44100",
                "-movflags",
                "+faststart",
                str(assembled_temp),
            ])

            master_res = subprocess.run(master_cmd, capture_output=True, text=True, check=False, timeout=600)
            if master_res.returncode != 0 or not assembled_temp.is_file():
                raise FFmpegRenderError(f"Final multi-scene master render failed: {master_res.stderr[:400]}")

            qa_report: QAReport = self.qa_verifier.verify_render(
                video_path=assembled_temp,
                expected_duration=total_duration,
                expected_width=target_w,
                expected_height=target_h,
                expected_aspect_ratio=target_aspect_ratio,
                require_audio=True,
                require_non_silent_audio=require_non_silent_audio,
                require_motion_frames=verify_genuine_motion,
                duration_tolerance_seconds=0.8,
            )
            if not qa_report.passed:
                raise RenderQAError("Multi-scene render QA failed: " + "; ".join(qa_report.issues))

            snapshot = dict(edl_snapshot or {})
            snapshot.update(
                {
                    "scene_count": len(ordered_scenes),
                    "scene_timings": scene_timings,
                    "voiceover_modes": sorted(set(voiceover_modes)) if voiceover_modes else ["none"],
                    "subtitles_burned": bool(ass_path and ass_path.is_file()),
                    "has_bgm": has_bgm,
                    "verify_genuine_motion": verify_genuine_motion,
                }
            )
            published = self.version_manager.publish_version(
                project_id=project_id,
                edl_id=edl_id,
                version_number=next_version,
                temp_mp4_path=assembled_temp,
                qa_report=qa_report,
                edl_metadata=snapshot,
            )

            # Extract poster thumbnail into the immutable version directory
            final_mp4_path = self.version_manager.storage._resolve_safe_path(published["storage_path"])
            thumb_path = final_mp4_path.parent / "thumbnail.png"
            thumb_time = min(max(0.2, total_duration * 0.25), max(0.2, total_duration - 0.1))
            thumb_cmd = [
                self.ffmpeg_binary,
                "-y",
                "-ss",
                f"{thumb_time:.2f}",
                "-i",
                str(final_mp4_path),
                "-frames:v",
                "1",
                str(thumb_path),
            ]
            subprocess.run(thumb_cmd, capture_output=True, text=True, check=False, timeout=60)
            published["mp4_path"] = str(final_mp4_path)
            published["qa_report"] = qa_report.model_dump(mode="json")
            published["thumbnail_path"] = str(thumb_path) if thumb_path.is_file() else None
            published["scene_timings"] = scene_timings
            published["voiceover_modes"] = snapshot["voiceover_modes"]
            published["subtitles_burned"] = snapshot["subtitles_burned"]
            return published
