import os
from typing import List

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

def _openai_client():
    if not OPENAI_API_KEY:
        raise RuntimeError("Missing OPENAI_API_KEY environment variable.")
    from openai import OpenAI
    return OpenAI(api_key=OPENAI_API_KEY)

def generate_script(topic: str, video_type: str = "Reddit story", language: str = "English") -> str:
    client = _openai_client()
    system = f"You are a top-tier scriptwriter for viral {language} YouTube Shorts. Write snappy, punchy lines with hooks, cliffhangers, vivid imagery, and short sentences for on-screen captions."
    user = (
        f"Topic: {topic}\n"
        f"Video Type: {video_type}\n"
        f"Language: {language}\n"
        "Rules: 7-12 sentences, each <= 12 words, suitable for on-screen captions. Output ONLY the final script text."
    )
    resp = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[{"role":"system","content":system},{"role":"user","content":user}],
        temperature=0.9,
        max_tokens=500,
    )
    return resp.choices[0].message.content.strip()

def suggest_trending_styles(seed: str) -> List[str]:
    try:
        client = _openai_client()
    except Exception:
        return [
            "Reddit AITA + Subway Surfers",
            "Weird facts with Minecraft parkour",
            "Motivation + cinematic B-roll",
            "Did-you-know science hooks",
            "Mini true-crime summaries",
        ]
    system = "You help creators choose trending short-form styles."
    user = f"Seed '{seed}'. List 5 trending YouTube Shorts formats as short bullets."
    resp = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[{"role":"system","content":system},{"role":"user","content":user}],
        temperature=0.8,
        max_tokens=200,
    )
    text = resp.choices[0].message.content.strip()
    lines = [l.strip("-• ").strip() for l in text.splitlines() if l.strip()]
    return [l for l in lines if l]
