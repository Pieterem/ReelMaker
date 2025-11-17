import os
from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Pillow API compat (Pillow 10+)
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.Resampling.LANCZOS

from moviepy.editor import (
    VideoFileClip,
    AudioFileClip,
    ColorClip,
    ImageClip,
    CompositeVideoClip,
)

# Voeg deze imports toe aan het begin van je video_editor.py
from improved_subtitles import create_word_by_word_subtitles, add_animated_subtitles

# Vervang de oude burn_subtitles_ffmpeg functie met deze nieuwe versie:


# ---------------------------------------------------------------------------
# Background helpers
# ---------------------------------------------------------------------------


def ensure_background_clip(background_type: str, backgrounds_dir: str) -> str:
    """
    Map a logical background type to a file in the backgrounds_dir.
    The actual .mp4 files (subway.mp4, minecraft.mp4, etc.) should be present
    in that directory.
    """
    os.makedirs(backgrounds_dir, exist_ok=True)

    map_name = {
        "Subway Surfers": "subway.mp4",
        "Minecraft parkour": "minecraft.mp4",
        "GTA gameplay": "gta.mp4",
        "Abstract": "abstract.mp4",
        "Solid": "solid.mp4",
    }

    filename = map_name.get(background_type, "abstract.mp4")
    return os.path.join(backgrounds_dir, filename)


def get_or_create_solid_background(
    path: str,
    resolution: Tuple[int, int] = (1080, 1920),
    color=(15, 23, 42),
) -> str:
    """
    Create a simple solid color background video if it does not exist yet.
    Used when you select "Solid" as background.
    """
    if os.path.exists(path):
        return path

    from moviepy.editor import ColorClip

    w, h = resolution
    duration = 60  # seconds

    clip = ColorClip(size=(w, h), color=color, duration=duration)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    clip.write_videofile(
        path,
        codec="libx264",
        fps=30,
        audio=False,
        preset="medium",
        threads=2,
        verbose=False,
        logger=None,
    )
    clip.close()
    return path


# ---------------------------------------------------------------------------
# Core video composition
# ---------------------------------------------------------------------------


def compose_video(
    bg_video_path: str,
    audio_path: str,
    out_path: str,
    target_resolution: Tuple[int, int] = (1080, 1920),
):
    """
    Compose the background vertical video + audio into a final 9:16 clip.

    - Loops / trims background to match audio length
    - Scales background to fill 9:16
    - Center-crops if needed
    - Sets audio from the TTS track
    """
    W, H = target_resolution

    bg_clip = VideoFileClip(bg_video_path)
    audio_clip = AudioFileClip(audio_path)

    # Match duration to audio
    duration = audio_clip.duration
    bg_clip = bg_clip.loop(duration=duration)

    # Resize background to fill the 9:16 frame
    bw, bh = bg_clip.size
    scale = max(W / bw, H / bh)
    new_w = int(bw * scale)
    new_h = int(bh * scale)
    bg_resized = bg_clip.resize((new_w, new_h))

    # Center crop
    x1 = (new_w - W) // 2
    y1 = (new_h - H) // 2
    x2 = x1 + W
    y2 = y1 + H
    bg_cropped = bg_resized.crop(x1=x1, y1=y1, x2=x2, y2=y2)

    final_clip = bg_cropped.set_audio(audio_clip)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    final_clip.write_videofile(
        out_path,
        codec="libx264",
        audio_codec="aac",
        fps=30,
        preset="medium",
        threads=2,
        verbose=False,
        logger=None,
    )

    bg_clip.close()
    bg_resized.close()
    bg_cropped.close()
    audio_clip.close()
    final_clip.close()


# ---------------------------------------------------------------------------
# Subtitle helpers
# ---------------------------------------------------------------------------


def save_srt_from_script(script_text: str, srt_path: str):
    """
    Zeer simpele SRT: één blok van 0 tot 30s met de volledige tekst.
    Dit kun je later uitbreiden naar zin-per-zin als je wilt.
    """
    lines = script_text.strip().splitlines()
    text = " ".join(line.strip() for line in lines if line.strip())

    srt_content = "1\n00:00:00,000 --> 00:00:30,000\n" + text + "\n"

    os.makedirs(os.path.dirname(srt_path), exist_ok=True)
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(srt_content)


def burn_subtitles_ffmpeg(input_mp4: str, srt_path: str, output_mp4: str):
    """
    Brand SRT-subtitles in een mp4 met ffmpeg op een manier die goed werkt op Windows.
    
    - gebruikt absolute paden met forward slashes en proper escaping
    - valideert SRT bestand voor ffmpeg
    - als er geen SRT of ffmpeg faalt: kopieert gewoon de originele video
    """
    import subprocess
    import shutil

    # Als er geen SRT is: gewoon de video kopiëren
    if not os.path.exists(srt_path):
        print(f"[WARN] SRT file not found: {srt_path}")
        os.makedirs(os.path.dirname(output_mp4), exist_ok=True)
        shutil.copy(input_mp4, output_mp4)
        return

    os.makedirs(os.path.dirname(output_mp4), exist_ok=True)

    # Absoluut pad + forward slashes voor ffmpeg/libass
    srt_abs = os.path.abspath(srt_path)
    # Escape special characters for ffmpeg filter
    # Replace backslashes with forward slashes and escape colons and special chars
    srt_filter_path = srt_abs.replace("\\", "/").replace(":", "\\:")
    
    # Alternative: use ass filter with force_style for better compatibility
    subtitles_filter = f"subtitles='{srt_filter_path}':force_style='Fontsize=24,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2'"

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        input_mp4,
        "-vf",
        subtitles_filter,
        "-c:v",
        "libx264",
        "-c:a",
        "copy",  # Changed from aac to copy to avoid re-encoding audio
        "-r",
        "30",
        "-movflags",
        "+faststart",
        output_mp4,
    ]

    try:
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
        )
        print("[INFO] Subtitles burned successfully")
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] ffmpeg subtitles failed with exit code: {e.returncode}")
        print(f"[ERROR] stdout: {e.stdout}")
        print(f"[ERROR] stderr: {e.stderr}")
        print("[WARN] Returning video without burned subs")
        shutil.copy(input_mp4, output_mp4)
    except Exception as e:
        print(f"[WARN] ffmpeg subtitles failed, returning video without burned subs: {e}")
        shutil.copy(input_mp4, output_mp4)


def save_srt_from_script(script_text: str, srt_path: str):
    """
    Verbeterde SRT generator met correcte formatting en encoding.
    Maakt één blok van 0 tot 30s met de volledige tekst.
    """
    lines = script_text.strip().splitlines()
    text = " ".join(line.strip() for line in lines if line.strip())
    
    # Ensure proper SRT format with proper line endings
    srt_content = "1\n00:00:00,000 --> 00:00:30,000\n" + text + "\n\n"

    os.makedirs(os.path.dirname(srt_path), exist_ok=True)
    
    # Write with UTF-8 BOM for better Windows compatibility
    with open(srt_path, "w", encoding="utf-8-sig") as f:
        f.write(srt_content)
    
    print(f"[INFO] SRT file saved to: {srt_path}")
    
    # Verify the file was created
    if os.path.exists(srt_path):
        file_size = os.path.getsize(srt_path)
        print(f"[INFO] SRT file size: {file_size} bytes")
    else:
        print("[ERROR] Failed to create SRT file!")


# Alternative approach using ASS format (more reliable on Windows)
def burn_subtitles_ffmpeg_ass(input_mp4: str, script_text: str, output_mp4: str):
    """
    Alternative method: Create ASS subtitle file and burn it.
    ASS format is more reliable than SRT with ffmpeg on Windows.
    """
    import subprocess
    import shutil
    from uuid import uuid4
    
    os.makedirs(os.path.dirname(output_mp4), exist_ok=True)
    
    # Create temporary ASS file
    temp_folder, _ = _load_preview_config()
    ass_path = os.path.join(temp_folder, f"subtitle_{uuid4().hex}.ass")
    
    # ASS file format
    ass_content = """[Script Info]
Title: Subtitles
ScriptType: v4.00+
WrapStyle: 0
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,10,10,80,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:30.00,Default,,0,0,0,,""" + script_text.replace("\n", " ")
    
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_content)
    
    # Use ass filter instead of subtitles
    ass_abs = os.path.abspath(ass_path).replace("\\", "/").replace(":", "\\:")
    
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        input_mp4,
        "-vf",
        f"ass='{ass_abs}'",
        "-c:v",
        "libx264",
        "-c:a",
        "copy",
        "-r",
        "30",
        "-preset",
        "fast",
        "-movflags",
        "+faststart",
        output_mp4,
    ]
    
    try:
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
        )
        print("[INFO] Subtitles burned successfully with ASS format")
        # Clean up temp ASS file
        try:
            os.remove(ass_path)
        except:
            pass
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] ffmpeg ASS subtitles failed: {e.returncode}")
        print(f"[ERROR] stderr: {e.stderr}")
        shutil.copy(input_mp4, output_mp4)
        try:
            os.remove(ass_path)
        except:
            pass
    except Exception as e:
        print(f"[WARN] ffmpeg subtitles failed: {e}")
        shutil.copy(input_mp4, output_mp4)
        try:
            os.remove(ass_path)
        except:
            pass
# ---------------------------------------------------------------------------
# Reddit HTML -> image helpers (preview.html)
# ---------------------------------------------------------------------------


def _human_format(num: int) -> str:
    """
    Convert an integer into a more readable format like 12.3k.
    """
    try:
        n = int(num)
    except (TypeError, ValueError):
        return str(num)
    if n >= 1000:
        n = int(n / 100)
        s = str(n)
        return f"{s[:-1]}.{s[-1]}k"
    return str(num)


try:
    import yaml
except Exception:
    yaml = None


def _load_preview_config():
    """
    Lees TEMP_FOLDER en PREVIEW_PATH uit config.yaml als die bestaat.
    Valt terug op 'tmp' en 'previews/preview.html' als defaults.
    """
    temp_folder = "tmp"
    preview_path = os.path.join("previews", "preview.html")

    if yaml is None:
        return temp_folder, preview_path

    try:
        with open("config.yaml", "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        temp_folder = cfg.get("TEMP_FOLDER") or temp_folder
        preview_path = cfg.get("PREVIEW_PATH") or preview_path
    except Exception:
        pass

    return temp_folder, preview_path


def _generate_reddit_card_image(
    title: str,
    username: str,
    upvotes: int,
    comments: int,
) -> str:
    """
    Gebruik previews/preview.html + html2image om een Reddit post-kaart
    te renderen naar een PNG. Geeft het pad van de PNG terug.
    """
    try:
        from html2image import Html2Image
    except Exception as e:
        raise RuntimeError(
            "html2image is nodig voor de Reddit overlay. "
            "Installeer met: pip install html2image"
        ) from e

    temp_folder, preview_path = _load_preview_config()
    os.makedirs(temp_folder, exist_ok=True)

    try:
        with open(preview_path, "r", encoding="utf-8") as f:
            template_html = f.read()
    except FileNotFoundError as e:
        raise RuntimeError(
            f"Reddit preview template niet gevonden op '{preview_path}'"
        ) from e

    replacements = {
        "{username}": username or "u/anonymous",
        "{time_posted}": "3 hours ago",
        "{title}": title or "",
        "{upvotes}": _human_format(upvotes),
        "{comments_count}": _human_format(comments),
    }

    html_content = template_html
    for key, value in replacements.items():
        html_content = html_content.replace(key, str(value))

    from uuid import uuid4

    filename = f"reddit_{uuid4().hex}.png"
    hti = Html2Image(output_path=temp_folder)
    hti.screenshot(html_str=html_content, save_as=filename)

    img_path = os.path.join(temp_folder, filename)

    # Croppen naar content
    try:
        img = Image.open(img_path)
        bbox = img.getbbox()
        if bbox:
            img = img.crop(bbox)
        img.save(img_path)
    except Exception:
        pass

    return img_path


# ---------------------------------------------------------------------------
# Reddit overlay op video
# ---------------------------------------------------------------------------

def add_word_by_word_subtitles(
    input_mp4: str,
    audio_path: str,
    script_text: str,
    output_mp4: str,
    words_per_group: int = 3,
    style: str = "modern"  # "modern" of "tiktok"
):
    """
    Voeg word-by-word subtitles toe aan de video zoals in populaire TikTok/YouTube Shorts.
    
    Args:
        input_mp4: Input video pad
        audio_path: Audio bestand pad (om timing te berekenen)
        script_text: De volledige script tekst
        output_mp4: Output video pad
        words_per_group: Aantal woorden per subtitle (standaard 3)
        style: "modern" voor witte tekst met zwarte outline, "tiktok" voor gele achtergrond
    """
    import os
    from uuid import uuid4
    
    os.makedirs(os.path.dirname(output_mp4), exist_ok=True)
    
    # Genereer subtitle timings
    srt_path = output_mp4.replace(".mp4", ".srt")
    segments = create_word_by_word_subtitles(
        script_text=script_text,
        audio_path=audio_path,
        output_srt_path=srt_path,
        words_per_group=words_per_group
    )
    
    # Voeg subtitles toe
    if style == "tiktok":
        from improved_subtitles import add_tiktok_style_subtitles
        add_tiktok_style_subtitles(
            input_video_path=input_mp4,
            output_video_path=output_mp4,
            subtitle_segments=segments,
            fontsize=70
        )
    else:
        add_animated_subtitles(
            input_video_path=input_mp4,
            output_video_path=output_mp4,
            subtitle_segments=segments,
            fontsize=65,
            color="white",
            stroke_color="black",
            stroke_width=3,
            position=("center", 0.75)
        )
    
    print(f"[INFO] Word-by-word subtitles toegevoegd aan {output_mp4}")
    
def add_reddit_overlay(
    input_video_path: str,
    output_video_path: str,
    title: str,
    subreddit: str = "r/AskReddit",
    username: str = "u/anonymous",
    upvotes: int = 99_000,
    comments: int = 999,
):
    """
    Maak een Reddit-style overlay met preview.html (via html2image) en
    plak die bovenin de verticale video.
    """
    clip = VideoFileClip(input_video_path)
    width, height = clip.size

    # 1) Genereer kaart-image
    card_path = _generate_reddit_card_image(
        title=title,
        username=username,
        upvotes=upvotes,
        comments=comments,
    )

    # 2) Image -> ImageClip
    card_img = Image.open(card_path).convert("RGBA")
    card_w, card_h = card_img.size

    max_card_width = int(width * 0.9)
    if card_w > max_card_width:
        scale = max_card_width / float(card_w)
        new_size = (int(card_w * scale), int(card_h * scale))
        card_img = card_img.resize(new_size, Image.ANTIALIAS)
        card_w, card_h = new_size

    card_array = np.array(card_img)
    card_clip = ImageClip(card_array).set_duration(clip.duration)

    top_margin = int(height * 0.12)
    card_clip = card_clip.set_position(("center", top_margin))

    composite = CompositeVideoClip([clip, card_clip])
    fps = clip.fps or 30

    os.makedirs(os.path.dirname(output_video_path), exist_ok=True)
    composite.write_videofile(
        output_video_path,
        codec="libx264",
        audio_codec="aac",
        fps=fps,
        preset="medium",
        threads=2,
        verbose=False,
        logger=None,
    )

    composite.close()
    clip.close()
