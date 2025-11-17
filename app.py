from flask import Flask, render_template, request, redirect, url_for, flash
import os
import json
import datetime
from uuid import uuid4

from utils import ai, voice_generator, video_editor, html_video_renderer

app = Flask(__name__)
app.secret_key = "dev-secret-key"  # replace in production


@app.route("/", methods=["GET", "POST"])
def index():
    """Home page with the 'Generate short' prompt form."""
    video_url = None
    srt_url = None

    if request.method == "POST":
        topic = (request.form.get("topic") or "").strip()
        video_type = request.form.get("video_type") or "Reddit story"
        language = request.form.get("language") or "English"
        voice_style = request.form.get("voice_style") or "AI narrator"
        background_type = request.form.get("background_type") or "Abstract"
        subtitles_flag = bool(request.form.get("subtitles"))

        if not topic:
            flash("Please enter a topic / idea for your short.", "error")
        else:
            try:
                # 1) Script via AI
                script_text = ai.generate_script(
                    topic=topic,
                    video_type=video_type,
                    language=language,
                )

                # 2) Prepare paths
                os.makedirs(os.path.join("static", "audio"), exist_ok=True)
                os.makedirs(os.path.join("static", "videos"), exist_ok=True)

                short_id = f"short_{uuid4().hex}"
                audio_path = os.path.join("static", "audio", f"{short_id}.mp3")
                raw_video_filename = f"{short_id}.mp4"
                raw_video_path = os.path.join("static", "videos", raw_video_filename)

                # 3) TTS audio
                voice_generator.synthesize_voice(
                    script_text,
                    voice_style=voice_style,
                    language=language,
                    out_path=audio_path,
                )

                # 4) Try the new HTML + Tailwind video engine first
                used_html_pipeline = False
                final_video_path = None

                try:
                    final_video_path = html_video_renderer.render_html_short(
                        short_id=short_id,
                        script_text=script_text,
                        audio_path=audio_path,
                        background_type=background_type,
                        output_dir=os.path.join("static", "videos"),
                        fps=30,
                        subtitles_enabled=subtitles_flag,
                    )
                    used_html_pipeline = True
                except Exception as html_err:
                    # If HTML engine fails (e.g. Playwright not installed), fall back to MoviePy
                    print("[WARN] HTML video renderer failed, falling back to MoviePy:", html_err)

                    # Background clip
                    backgrounds_dir = os.path.join("static", "videos", "backgrounds")
                    bg_path = video_editor.ensure_background_clip(
                        background_type=background_type,
                        backgrounds_dir=backgrounds_dir,
                    )

                    # Compose the base short
                    video_editor.compose_video(
                        bg_video_path=bg_path,
                        audio_path=audio_path,
                        out_path=raw_video_path,
                    )

                    final_video_path = raw_video_path

                    # Optional subtitles only for the MoviePy-based fallback
                    if subtitles_flag:
                        subtitled_filename = f"{short_id}_subtitled.mp4"
                        subtitled_path = os.path.join("static", "videos", subtitled_filename)

                        video_editor.add_word_by_word_subtitles(
                            input_mp4=final_video_path,
                            audio_path=audio_path,
                            script_text=script_text,
                            output_mp4=subtitled_path,
                            words_per_group=3,
                            style="modern",
                        )

                        final_video_path = subtitled_path

                        # SRT URL (only meaningful in this fallback path)
                        srt_filename = f"{short_id}.srt"
                        srt_url = url_for("static", filename=f"videos/{srt_filename}")

                # 5) Reddit-style overlay only for the MoviePy pipeline
                if video_type == "Reddit story" and not used_html_pipeline:
                    reddit_video_path = os.path.join(
                        "static", "videos", f"{short_id}_reddit.mp4"
                    )
                    try:
                        reddit_title = (topic or script_text.split("\n")[0]).strip()
                        video_editor.add_reddit_overlay(
                            input_video_path=final_video_path,
                            output_video_path=reddit_video_path,
                            title=reddit_title,
                        )
                        final_video_path = reddit_video_path
                    except Exception as e:
                        print("[WARN] Reddit overlay failed:", e)

                # 6) Expose final video URL to the template
                if final_video_path:
                    video_url = url_for(
                        "static",
                        filename=f"videos/{os.path.basename(final_video_path)}",
                    )

                # 7) Logging (best-effort)
                try:
                    os.makedirs("logs", exist_ok=True)
                    log_path = os.path.join("logs", "generated_videos.jsonl")
                    meta = {
                        "id": os.path.basename(raw_video_filename),
                        "topic": topic,
                        "video_type": video_type,
                        "background_type": background_type,
                        "language": language,
                        "voice_style": voice_style,
                        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
                    }
                    with open(log_path, "a", encoding="utf-8") as f:
                        f.write(json.dumps(meta) + "\n")
                except Exception:
                    # Failed logging should not break the request
                    pass

                flash("Short generated successfully!", "success")
            except Exception as e:
                print("Error while generating short:", e)
                flash("Something went wrong while generating the short.", "error")

    return render_template(
        "index.html",
        video_url=video_url,
        srt_url=srt_url,
    )
@app.route("/yt", methods=["GET"])
def yt_page():
    url = request.args.get("url", "")
    return render_template("yt.html", yt_url=url)


@app.route("/yt/download", methods=["POST"])
def yt_download():
    yt_url = request.form.get("yt_url", "")
    flash("Download endpoint hit (wire this up to yt-dlp / your logic).", "success")
    return redirect(url_for("yt_page", url=yt_url))


@app.route("/yt/edit", methods=["POST"])
def yt_edit():
    yt_url = request.form.get("yt_url", "")
    flash("Edit endpoint hit (wire this up to ffmpeg / your logic).", "success")
    return redirect(url_for("yt_page", url=yt_url))


if __name__ == "__main__":
    app.run(debug=True)
