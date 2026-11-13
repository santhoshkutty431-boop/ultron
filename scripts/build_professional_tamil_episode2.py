"""
CREATOR OS — Professional Tamil Audio & Video Engine for Episode 02
Episode 02: The Scent of Jasmine & Bergamot (வாசனை சொன்ன உண்மை)
"""

import os
import subprocess
from pathlib import Path
from gtts import gTTS

AUDIO_DIR = Path("storage/audio_scratch")
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

def generate_tts_clip(text, filename, char_type="male"):
    raw_mp3 = AUDIO_DIR / f"raw_{filename}.mp3"
    proc_wav = AUDIO_DIR / f"{filename}.wav"

    tts = gTTS(text=text, lang="ta")
    tts.save(str(raw_mp3))

    if char_type == "male_karthik":
        pitch_filter = "asetrate=24000*0.90,aresample=48000,atempo=1.11,volume=1.3"
    elif char_type == "female_meera":
        pitch_filter = "asetrate=24000*1.10,aresample=48000,atempo=0.909,volume=1.3"
    elif char_type == "female_ananya":
        pitch_filter = "asetrate=24000*1.18,aresample=48000,atempo=0.847,volume=1.3"
    else:
        pitch_filter = "aresample=48000,volume=1.2"

    cmd = [
        "ffmpeg", "-y", "-i", str(raw_mp3),
        "-af", pitch_filter,
        "-ac", "2", "-ar", "48000",
        str(proc_wav)
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return str(proc_wav)

def build_episode_2():
    print("Synthesizing Episode 02 Tamil Dialogue...")

    # Scene 1: Meera discovery in sedan
    d1 = generate_tts_clip("இது என்னோட நகை இல்லையே. கார்த்திக் காரில் இந்த வெள்ளி கம்மல் எப்படி வந்தது?", "ep2_meera_1", "female_meera")

    # Scene 2: Ananya provocation at breakfast
    d2 = generate_tts_clip("காலை வணக்கம் மீரா... காரைக்குடி காபி அருமை. நேத்து நைட்டே ஒரு கம்மல் தொலைஞ்சிடுச்சு.", "ep2_ananya_1", "female_ananya")

    # Scene 3: Meera confrontation & Karthik stammer
    d3 = generate_tts_clip("உன் சீட் அடியில கிடந்தது கார்த்திக். அனன்யாவுக்கு நீயே குடுத்துடு.", "ep2_meera_2", "female_meera")
    d4 = generate_tts_clip("மீரா... நான் சொல்றத கேளு... அது...", "ep2_karthik_1", "male_karthik")

    mixed_dialogue = AUDIO_DIR / "ep2_dialogue_mix.wav"

    filter_complex = (
        "[0]adelay=1500|1500[a1];"
        "[1]adelay=11500|11500[a2];"
        "[2]adelay=21000|21000[a3];"
        "[3]adelay=26000|26000[a4];"
        "[a1][a2][a3][a4]amix=inputs=4:duration=longest:dropout_transition=0[dialogue_out]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", d1,
        "-i", d2,
        "-i", d3,
        "-i", d4,
        "-filter_complex", filter_complex,
        "-map", "[dialogue_out]",
        "-t", "30.0",
        "-ac", "2", "-ar", "48000",
        str(mixed_dialogue)
    ]
    subprocess.run(cmd, check=True, capture_output=True)

    # Master audio track with subtle suspense drone and glass/brass impact
    final_audio = AUDIO_DIR / "ep2_master_audio_30s.wav"
    master_filter = (
        "anoisesrc=d=30:c=pink:r=48000:a=0.015,lowpass=f=300[bgm];"
        # Tumbler crash stinger at 25s
        "anoisesrc=d=2:c=white:r=48000:a=0.07,bandpass=f=2200:w=800,adelay=25000|25000[crash];"
        "[0:a]volume=1.8[dia];"
        "[dia][bgm][crash]amix=inputs=3:duration=first:dropout_transition=2,loudnorm=I=-16:LRA=11:TP=-1.5[out]"
    )

    cmd_master = [
        "ffmpeg", "-y",
        "-i", str(mixed_dialogue),
        "-filter_complex", master_filter,
        "-map", "[out]",
        "-t", "30.0",
        "-ac", "2", "-ar", "48000",
        str(final_audio)
    ]
    subprocess.run(cmd_master, check=True, capture_output=True)

    # Subtitles file for Episode 02
    srt_content = '''1
00:00:01,500 --> 00:00:08,000
மீரா: இது என்னோட நகை இல்லையே... கார்த்திக் காரில் இந்த கம்மல் எப்படி வந்தது?
[Meera: This isn't my jewellery... how did this earring end up in his car?]

2
00:00:11,500 --> 00:00:18,500
அனன்யா: காலை வணக்கம் மீரா... நேத்து நைட்டே என் ஒரு கம்மல் தொலைஞ்சிடுச்சு.
[Ananya: Good morning Meera... I lost one of my earrings last night.]

3
00:00:21,000 --> 00:00:25,500
மீரா: உன் சீட் அடியில கிடந்தது கார்த்திக். அனன்யாவுக்கு நீயே குடுத்துடு.
[Meera: Found it under your seat, Karthik. Hand it to Ananya yourself.]

4
00:00:26,000 --> 00:00:29,500
கார்த்திக்: மீரா... நான் சொல்றத கேளு... அது...
[Karthik: Meera... listen to me... that's not...]
'''
    srt_path = AUDIO_DIR / "ep2_subtitles.srt"
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(srt_content)

    # Step A: Multiplex video + audio
    inter_video = "storage/episodes/family_affair_ep02/inter_tamil_audio.mp4"
    cmd_mux = [
        "ffmpeg", "-y",
        "-i", "storage/episodes/family_affair_ep02/final_30s.mp4",
        "-i", str(final_audio),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-t", "30.0",
        inter_video
    ]
    subprocess.run(cmd_mux, check=True, capture_output=True)

    # Step B: Burn subtitles
    final_output = "storage/episodes/family_affair_ep02/final_30s_tamil_master.mp4"
    escaped_srt = srt_path.resolve().as_posix().replace(":", r"\:")
    style = "Fontname=Arial,Fontsize=17,PrimaryColour=&H00FFFFFF,BackColour=&H80000000,BorderStyle=3,Outline=1,Shadow=0,MarginV=50"
    vf = f"subtitles='{escaped_srt}':force_style='{style}'"

    cmd_burn = [
        "ffmpeg", "-y",
        "-i", inter_video,
        "-vf", vf,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-b:v", "3500k",
        "-c:a", "copy",
        "-t", "30.0",
        final_output
    ]
    subprocess.run(cmd_burn, check=True, capture_output=True)
    print("Master Episode 02 Video Created:", final_output, "Size:", os.path.getsize(final_output))

if __name__ == "__main__":
    build_episode_2()
