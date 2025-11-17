import re
from typing import Optional
from moviepy.editor import VideoFileClip

def _parse_time(s: Optional[str]) -> Optional[float]:
    if not s:
        return None
    s = s.strip()
    if s.isdigit():
        return float(s)
    parts = s.split(":")
    parts = [p.strip() for p in parts]
    parts = [float(p) for p in parts]
    if len(parts) == 3:
        h, m, sec = parts
        return h*3600 + m*60 + sec
    if len(parts) == 2:
        m, sec = parts
        return m*60 + sec
    return float(parts[0])

def edit_video_aspect_and_trim(src_path: str, out_path: str, *, aspect: str = "9:16", start: Optional[str] = None, end: Optional[str] = None, target_height: int = 1920, fps: int = 30):
    t_start = _parse_time(start)
    t_end = _parse_time(end)
    with VideoFileClip(src_path) as clip:
        if t_start is not None or t_end is not None:
            t0 = t_start or 0
            t1 = t_end if t_end is not None else clip.duration
            t0 = max(0, min(t0, clip.duration))
            t1 = max(0, min(t1, clip.duration))
            if t1 <= t0:
                t1 = min(clip.duration, t0 + 1.0)
            clip = clip.subclip(t0, t1)

        def ratio(a):
            w, h = a.split(":")
            return float(w) / float(h)
        target = ratio(aspect)
        cur = clip.w / clip.h
        if abs(cur - target) > 1e-3:
            if cur > target:
                new_w = int(clip.h * target)
                x1 = (clip.w - new_w) // 2
                clip = clip.crop(x1=x1, y1=0, x2=x1+new_w, y2=clip.h)
            else:
                new_h = int(clip.w / target)
                y1 = (clip.h - new_h) // 2
                clip = clip.crop(x1=0, y1=y1, x2=clip.w, y2=y1+new_h)

        if aspect == "9:16":
            clip = clip.resize(height=target_height)
        elif aspect == "1:1":
            clip = clip.resize(height=1080)
        else:
            clip = clip.resize(width=1920)

        clip = clip.set_fps(fps)
        clip.write_videofile(out_path, codec="libx264", audio_codec="aac", fps=fps, preset="medium", threads=2, verbose=False, logger=None)
