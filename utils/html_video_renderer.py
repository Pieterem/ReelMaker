
import os
import json
import math
import shutil
import subprocess
from typing import List, Dict, Any

from moviepy.editor import AudioFileClip
from improved_subtitles import create_word_by_word_subtitles


def _build_subtitles_structure(
    script_text: str,
    audio_path: str,
    words_per_group: int = 3,
    avg_words_per_second: float = 2.5,
) -> List[Dict[str, Any]]:
    # Build a per-word timing structure usable by the HTML renderer.
    segments = create_word_by_word_subtitles(
        script_text=script_text,
        audio_path=audio_path,
        output_srt_path=None,
        words_per_group=words_per_group,
        avg_words_per_second=avg_words_per_second,
    )

    structured: List[Dict[str, Any]] = []

    for start, end, text in segments:
        text = text.strip()
        if not text:
            continue
        words = text.split()
        if not words:
            continue

        total = max(end - start, 0.001)
        dt = total / len(words)

        word_entries = []
        for i, w in enumerate(words):
            w_start = start + i * dt
            w_end = start + (i + 1) * dt
            word_entries.append(
                {
                    "text": w,
                    "start": round(w_start, 3),
                    "end": round(w_end, 3),
                }
            )

        structured.append(
            {
                "start": round(start, 3),
                "end": round(end, 3),
                "text": text,
                "words": word_entries,
            }
        )

    return structured


def _background_style_for_type(background_type: str) -> str:
    # Map the logical background to a Tailwind gradient.
    bg_type = (background_type or "").lower()

    if "subway" in bg_type:
        return "bg-gradient-to-b from-sky-900 via-slate-900 to-purple-900"
    if "minecraft" in bg_type:
        return "bg-gradient-to-b from-emerald-900 via-slate-900 to-lime-900"
    if "gta" in bg_type:
        return "bg-gradient-to-b from-orange-900 via-slate-950 to-rose-900"
    if "solid" in bg_type:
        return "bg-black"
    return "bg-gradient-to-b from-slate-900 via-black to-slate-950"


HTML_TEMPLATE = '''<!doctype html>
<html lang="en" class="h-full">
  <head>
    <meta charset="utf-8" />
    <title>AI Short Render</title>
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <!-- Tailwind via CDN -->
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
      html, body {
        margin: 0;
        padding: 0;
        width: 100%;
        height: 100%;
        overflow: hidden;
        background: #000;
      }
    </style>
  </head>
  <body class="h-full w-full overflow-hidden text-white">
    <div
      id="video-root"
      class="relative w-full h-full flex items-center justify-center {background_class}
    ">
      {background_video_tag}

      <!-- Username / watermark -->
      <div class="absolute top-5 left-4 flex items-center gap-2">
        <div class="w-9 h-9 rounded-full bg-white/10 border border-white/20 flex items-center justify-center text-xs font-semibold">
          AI
        </div>
        <div class="flex flex-col">
          <span class="text-xs font-semibold tracking-tight">@ai_short_creator</span>
          <span class="text-[10px] text-white/60">Generated with your Flask app</span>
        </div>
      </div>

      <!-- Tag on the right -->
      <div class="absolute top-5 right-4 flex items-center gap-2 text-[10px] text-white/60">
        <span class="uppercase tracking-[0.15em] text-white/40">Powered by</span>
        <span class="px-2 py-1 rounded-full bg-white/10 border border-white/10 text-[10px]">HTML Engine</span>
      </div>

      <!-- Captions bubble -->
      <div class="absolute inset-x-4 bottom-28 flex justify-center">
        <div
          class="inline-flex max-w-[90%] items-center gap-2 px-4 py-3 rounded-3xl bg-black/65 backdrop-blur border border-white/10 shadow-[0_0_40px_rgba(0,0,0,0.9)]"
        >
          <p
            id="subtitle-line"
            class="text-2xl sm:text-3xl md:text-4xl font-semibold leading-tight tracking-tight text-white drop-shadow-[0_0_12px_rgba(0,0,0,1)]"
          ></p>
        </div>
      </div>

      <!-- Progress bar -->
      <div class="absolute bottom-6 left-4 right-4 h-1.5 rounded-full bg-white/10 overflow-hidden">
        <div
          id="progress-bar"
          class="h-full w-0 rounded-full bg-gradient-to-r from-emerald-400 via-sky-400 to-fuchsia-500"
        ></div>
      </div>
    </div>

    <!-- Audio only for interactive preview -->
    <audio id="voiceover" src="audio.mp3"></audio>

    <script>
      const SUBTITLES = __SUBTITLES_JSON__;
      const DURATION = __DURATION__;

      function clamp(v, min, max) {
        return Math.max(min, Math.min(max, v));
      }

      function updateFromTime(tSeconds) {
        const t = clamp(tSeconds, 0, DURATION || 1);

        const bar = document.getElementById("progress-bar");
        if (bar && DURATION > 0) {
          const ratio = t / DURATION;
          bar.style.width = (ratio * 100).toFixed(2) + "%";
        }

        const el = document.getElementById("subtitle-line");
        if (!el) return;

        let active = null;
        for (let i = 0; i < SUBTITLES.length; i++) {
          const s = SUBTITLES[i];
          if (t >= s.start && t <= s.end) {
            active = s;
            break;
          }
        }

        if (!active) {
          el.innerHTML = "";
          return;
        }

        var inner = "";
        for (var j = 0; j < active.words.length; j++) {
          var w = active.words[j];
          var isActive = t >= w.start && t < w.end;
          var cls = isActive
            ? "text-yellow-300 drop-shadow-[0_0_18px_rgba(250,204,21,0.9)] mr-1 inline-block"
            : "text-white/90 mr-1 inline-block";
          inner += '<span class="' + cls + '">' + w.text + "</span>";
        }
        el.innerHTML = inner;
      }

      // Interactive mode: follow <audio>
      (function setupInteractiveAudio() {
        var audio = document.getElementById("voiceover");
        if (!audio) return;

        audio.addEventListener("timeupdate", function () {
          updateFromTime(audio.currentTime || 0);
        });

        audio.addEventListener("play", function () {
          function raf() {
            if (!audio.paused && !audio.ended) {
              updateFromTime(audio.currentTime || 0);
              requestAnimationFrame(raf);
            }
          }
          requestAnimationFrame(raf);
        });
      })();

      // Offline render mode: Playwright / Puppeteer calls this
      window.setTimeForRender = function (tSeconds) {
        updateFromTime(tSeconds || 0);
      };
    </script>
  </body>
</html>
'''


def _write_html_page(
    dst_html_path: str,
    subtitles_data: List[dict],
    duration: float,
    background_type: str,
    has_background_video: bool,
) -> None:
    background_class = _background_style_for_type(background_type)

    if has_background_video:
        background_video_tag = (
            '<video src="bg.mp4" '
            'class="absolute inset-0 w-full h-full object-cover opacity-40" '
            'autoplay muted loop playsinline></video>'
        )
    else:
        background_video_tag = ""

    html = HTML_TEMPLATE.format(
        background_class=background_class,
        background_video_tag=background_video_tag,
    )

    html = html.replace(
        "__SUBTITLES_JSON__", json.dumps(subtitles_data, ensure_ascii=False)
    ).replace(
        "__DURATION__", str(round(duration, 3))
    )

    os.makedirs(os.path.dirname(dst_html_path), exist_ok=True)
    with open(dst_html_path, "w", encoding="utf-8") as f:
        f.write(html)


def _render_frames_with_playwright(
    html_path: str,
    frames_dir: str,
    duration: float,
    fps: int = 30,
) -> None:
    # Use Playwright (headless Chromium) to step through time and capture frames.
    from playwright.sync_api import sync_playwright  # lazy import

    os.makedirs(frames_dir, exist_ok=True)
    total_frames = max(int(math.ceil(duration * fps)), 1)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1080, "height": 1920, "device_scale_factor": 1},
        )
        page.goto(f"file://{os.path.abspath(html_path)}")
        page.wait_for_timeout(1000)

        for i in range(total_frames):
            t = i / fps
            page.evaluate(
                "window.setTimeForRender && window.setTimeForRender(arguments[0]);",
                t,
            )
            page.wait_for_timeout(10)
            frame_path = os.path.join(frames_dir, f"frame_{i:05d}.png")
            page.screenshot(path=frame_path)

        browser.close()


def _encode_video_with_ffmpeg(
    frames_pattern: str,
    audio_path: str,
    output_video_path: str,
    fps: int = 30,
) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-r",
        str(fps),
        "-f",
        "image2",
        "-i",
        frames_pattern,
        "-i",
        audio_path,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        output_video_path,
    ]
    subprocess.run(cmd, check=True)


def render_html_short(
    short_id: str,
    script_text: str,
    audio_path: str,
    background_type: str = "Abstract",
    output_dir: str = "static/videos",
    fps: int = 30,
    subtitles_enabled: bool = True,
) -> str:
    # End-to-end HTML-based renderer used from app.py
    os.makedirs(output_dir, exist_ok=True)

    # Audio duration
    with AudioFileClip(audio_path) as ac:
        duration = float(ac.duration or 1.0)

    temp_root = os.path.join("tmp", f"render_{short_id}")
    os.makedirs(temp_root, exist_ok=True)

    # Copy audio as audio.mp3 for the HTML preview
    local_audio_path = os.path.join(temp_root, "audio.mp3")
    shutil.copy2(audio_path, local_audio_path)

    # Optional background video: reuse existing backgrounds if present
    bg_src_path = None
    backgrounds_dir = os.path.join("static", "videos", "backgrounds")
    try:
        from utils import video_editor as _video_editor  # type: ignore

        bg_src_path = _video_editor.ensure_background_clip(
            background_type=background_type,
            backgrounds_dir=backgrounds_dir,
        )
    except Exception:
        bg_src_path = None

    has_bg_video = False
    if bg_src_path and os.path.exists(bg_src_path):
        local_bg_path = os.path.join(temp_root, "bg.mp4")
        try:
            shutil.copy2(bg_src_path, local_bg_path)
            has_bg_video = True
        except Exception:
            has_bg_video = False

    html_path = os.path.join(temp_root, "index.html")

    if subtitles_enabled:
        subtitles_data = _build_subtitles_structure(
            script_text=script_text,
            audio_path=audio_path,
            words_per_group=3,
            avg_words_per_second=2.5,
        )
    else:
        subtitles_data = []

    _write_html_page(
        dst_html_path=html_path,
        subtitles_data=subtitles_data,
        duration=duration,
        background_type=background_type,
        has_background_video=has_bg_video,
    )

    # Render frames via Playwright
    frames_dir = os.path.join(temp_root, "frames")
    _render_frames_with_playwright(
        html_path=html_path,
        frames_dir=frames_dir,
        duration=duration,
        fps=fps,
    )

    # Encode final video with ffmpeg
    output_video_filename = f"{short_id}_html.mp4"
    output_video_path = os.path.join(output_dir, output_video_filename)
    frames_pattern = os.path.join(frames_dir, "frame_%05d.png")
    _encode_video_with_ffmpeg(
        frames_pattern=frames_pattern,
        audio_path=audio_path,
        output_video_path=output_video_path,
        fps=fps,
    )

    return output_video_path
