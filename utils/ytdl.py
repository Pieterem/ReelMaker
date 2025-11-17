import os
from yt_dlp import YoutubeDL

def download_youtube(url: str, out_path: str) -> str:
    out_dir = os.path.dirname(out_path)
    os.makedirs(out_dir, exist_ok=True)
    ydl_opts = {
        "outtmpl": out_path,
        "merge_output_format": "mp4",
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "noplaylist": True,
        "quiet": True,
    }
    with YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
    if not os.path.exists(out_path):
        base = os.path.splitext(out_path)[0]
        for ext in (".mp4", ".mkv", ".webm"):
            p = base + ext
            if os.path.exists(p):
                return p
        raise FileNotFoundError("Download finished but file not found.")
    return out_path
