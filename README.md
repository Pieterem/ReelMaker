# AI Shorts Generator — v4 (YouTube Downloader + Editor)

New: **/yt** page to paste a YouTube/Shorts link, preview, download to server, trim and re-aspect (9:16, 1:1, 16:9).

## Install
```
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip wheel setuptools
pip install -r requirements.txt
python app.py
```

## Notes
- Requires FFmpeg on PATH and yt-dlp.
- Downloads saved in `static/videos/downloads/`.
- Edited outputs saved in `static/videos/edits/`.
- Main AI page unchanged. Select **Sora2-style** to use the OpenAI Videos API as visual background.
