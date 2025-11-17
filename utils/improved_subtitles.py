import os
import json
from typing import List, Tuple
from moviepy.editor import VideoFileClip, TextClip, CompositeVideoClip
from moviepy.video.fx.resize import resize


def create_word_by_word_subtitles(
    script_text: str,
    audio_path: str,
    output_srt_path: str = None,
    words_per_group: int = 3,
    avg_words_per_second: float = 2.5
) -> List[Tuple[float, float, str]]:
    """
    Creëer word-by-word subtitle timings gebaseerd op script en audio lengte.
    
    Args:
        script_text: De volledige script tekst
        audio_path: Pad naar het audio bestand om de totale duur te krijgen
        output_srt_path: Optioneel pad om SRT bestand op te slaan
        words_per_group: Aantal woorden per subtitle groep (standaard 3)
        avg_words_per_second: Gemiddelde woorden per seconde (standaard 2.5)
    
    Returns:
        List van (start_time, end_time, text) tuples
    """
    from moviepy.editor import AudioFileClip
    
    # Haal audio duur op
    with AudioFileClip(audio_path) as audio:
        total_duration = audio.duration
    
    # Split script in woorden
    words = script_text.split()
    total_words = len(words)
    
    # Bereken timing per woord
    time_per_word = total_duration / total_words if total_words > 0 else 0
    
    # Groepeer woorden
    subtitle_segments = []
    current_time = 0.0
    
    for i in range(0, len(words), words_per_group):
        word_group = words[i:i + words_per_group]
        text = " ".join(word_group)
        
        start_time = current_time
        end_time = current_time + (len(word_group) * time_per_word)
        
        subtitle_segments.append((start_time, end_time, text))
        current_time = end_time
    
    # Optioneel: genereer SRT bestand
    if output_srt_path:
        _write_srt_file(subtitle_segments, output_srt_path)
    
    return subtitle_segments


def _write_srt_file(segments: List[Tuple[float, float, str]], output_path: str):
    """Schrijf subtitle segments naar een SRT bestand."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    def format_time(seconds: float) -> str:
        """Converteer seconden naar SRT tijd formaat (00:00:00,000)."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    
    with open(output_path, "w", encoding="utf-8-sig") as f:
        for idx, (start, end, text) in enumerate(segments, 1):
            f.write(f"{idx}\n")
            f.write(f"{format_time(start)} --> {format_time(end)}\n")
            f.write(f"{text}\n\n")
    
    print(f"[INFO] SRT bestand opgeslagen: {output_path}")


def add_animated_subtitles(
    input_video_path: str,
    output_video_path: str,
    subtitle_segments: List[Tuple[float, float, str]],
    font: str = "Arial-Bold",
    fontsize: int = 60,
    color: str = "white",
    stroke_color: str = "black",
    stroke_width: int = 3,
    position: Tuple[str, float] = ("center", 0.75)
):
    """
    Voeg geanimeerde word-by-word subtitles toe aan een video.
    
    Args:
        input_video_path: Pad naar input video
        output_video_path: Pad voor output video
        subtitle_segments: List van (start_time, end_time, text) tuples
        font: Font naam
        fontsize: Font grootte
        color: Tekst kleur
        stroke_color: Outline kleur
        stroke_width: Outline dikte
        position: (horizontal, vertical) positie - vertical is fractie van hoogte (0-1)
    """
    video = VideoFileClip(input_video_path)
    video_width, video_height = video.size
    
    # Bereken absolute Y positie
    if isinstance(position[1], float) and 0 <= position[1] <= 1:
        y_position = int(video_height * position[1])
    else:
        y_position = position[1]
    
    subtitle_clips = []
    
    for start_time, end_time, text in subtitle_segments:
        # Creëer tekstclip
        txt_clip = TextClip(
            text,
            fontsize=fontsize,
            color=color,
            font=font,
            stroke_color=stroke_color,
            stroke_width=stroke_width,
            method='caption',
            size=(video_width * 0.9, None),
            align='center'
        )
        
        # Stel timing en positie in
        txt_clip = txt_clip.set_start(start_time).set_duration(end_time - start_time)
        txt_clip = txt_clip.set_position((position[0], y_position))
        
        subtitle_clips.append(txt_clip)
    
    # Combineer video met subtitles
    final_video = CompositeVideoClip([video] + subtitle_clips)
    
    # Schrijf output
    os.makedirs(os.path.dirname(output_video_path), exist_ok=True)
    final_video.write_videofile(
        output_video_path,
        codec="libx264",
        audio_codec="aac",
        fps=video.fps or 30,
        preset="medium",
        threads=4,
        verbose=False,
        logger=None
    )
    
    # Cleanup
    video.close()
    final_video.close()
    for clip in subtitle_clips:
        clip.close()


def add_tiktok_style_subtitles(
    input_video_path: str,
    output_video_path: str,
    subtitle_segments: List[Tuple[float, float, str]],
    fontsize: int = 70,
):
    """
    TikTok-style subtitles met gele achtergrond en zwarte tekst.
    Woorden verschijnen één voor één met een highlight effect.
    """
    video = VideoFileClip(input_video_path)
    video_width, video_height = video.size
    
    subtitle_clips = []
    
    for start_time, end_time, text in subtitle_segments:
        # Creëer tekstclip met TikTok stijl
        txt_clip = TextClip(
            text,
            fontsize=fontsize,
            color="black",
            font="Impact",
            bg_color="yellow",
            method='caption',
            size=(video_width * 0.85, None),
            align='center'
        )
        
        # Positioneer in het midden/onderste deel
        txt_clip = txt_clip.set_start(start_time).set_duration(end_time - start_time)
        txt_clip = txt_clip.set_position(("center", video_height * 0.65))
        
        subtitle_clips.append(txt_clip)
    
    # Combineer
    final_video = CompositeVideoClip([video] + subtitle_clips)
    
    os.makedirs(os.path.dirname(output_video_path), exist_ok=True)
    final_video.write_videofile(
        output_video_path,
        codec="libx264",
        audio_codec="aac",
        fps=video.fps or 30,
        preset="medium",
        threads=4,
        verbose=False,
        logger=None
    )
    
    video.close()
    final_video.close()
    for clip in subtitle_clips:
        clip.close()


# Voorbeeld gebruik:
if __name__ == "__main__":
    script = "This is an amazing story. You won't believe what happened next. It was truly incredible."
    audio_path = "audio.mp3"
    video_path = "input.mp4"
    output_path = "output_with_subs.mp4"
    srt_path = "subtitles.srt"
    
    # Stap 1: Genereer subtitle timings
    segments = create_word_by_word_subtitles(
        script_text=script,
        audio_path=audio_path,
        output_srt_path=srt_path,
        words_per_group=3  # 3 woorden per keer
    )
    
    # Stap 2: Voeg subtitles toe aan video
    add_animated_subtitles(
        input_video_path=video_path,
        output_video_path=output_path,
        subtitle_segments=segments,
        fontsize=65,
        position=("center", 0.75)  # 75% van de hoogte
    )