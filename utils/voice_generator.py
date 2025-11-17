import os

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ELEVEN_API_KEY = os.getenv("ELEVENLABS_API_KEY")
OPENAI_TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "tts-1")
OPENAI_TTS_VOICE = os.getenv("OPENAI_TTS_VOICE", "alloy")
ELEVEN_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")

def synthesize_voice(text: str, voice_style: str = "AI narrator", language: str = "English", out_path: str = "output.mp3"):
    if OPENAI_API_KEY:
        try:
            _openai_tts(text, out_path)
            return out_path
        except Exception:
            pass
    if ELEVEN_API_KEY:
        try:
            _elevenlabs_tts(text, out_path)
            return out_path
        except Exception:
            pass
    _beep_fallback(out_path)
    return out_path

def _openai_tts(text: str, out_path: str):
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)
    with client.audio.speech.with_streaming_response.create(
        model=OPENAI_TTS_MODEL,
        voice=os.getenv("OPENAI_TTS_VOICE", "alloy"),
        input=text
    ) as response:
        response.stream_to_file(out_path)

def _elevenlabs_tts(text: str, out_path: str):
    import requests
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE_ID}"
    headers = {
        "xi-api-key": ELEVEN_API_KEY,
        "accept": "audio/mpeg",
        "content-type": "application/json"
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.4, "similarity_boost": 0.6}
    }
    r = requests.post(url, headers=headers, json=payload, timeout=60)
    r.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(r.content)

def _beep_fallback(out_path: str, seconds: int = 6, freq: int = 440):
    import math, wave, struct
    framerate = 44100
    amplitude = 8000
    nframes = int(seconds * framerate)
    wav_path = out_path.replace(".mp3", ".wav")
    with wave.open(wav_path, 'w') as wav_file:
        wav_file.setparams((1, 2, framerate, nframes, 'NONE', 'not compressed'))
        for i in range(nframes):
            value = int(amplitude * math.sin(2 * math.pi * freq * (i / framerate)))
            wav_file.writeframesraw(struct.pack('<h', value))
    try:
        from pydub import AudioSegment
        AudioSegment.from_wav(wav_path).export(out_path, format="mp3")
        os.remove(wav_path)
    except Exception:
        if not out_path.endswith(".wav"):
            os.rename(wav_path, out_path)
