"""
Step 03: Voice.

1st choice: Gemini TTS (natural, warm voice) when GEMINI_API_KEY is set.
2nd choice: Kokoro, a free open-source voice model that runs on your own
computer. Its files are downloaded once from GitHub by scripts/get_voice.py.
If neither works, the video still renders with captions and music.
"""
import os

import numpy as np

from . import settings

SR = 24000
_kokoro = None


def _gemini(client, line, voice_name=None):
    from google.genai import types
    resp = client.models.generate_content(
        model=settings.GEMINI_TTS_MODEL,
        contents=("Read this like the narrator of a warm, slightly playful short film, "
                  f"unhurried, with a small smile in the voice: {line}"),
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name or settings.GEMINI_VOICE)
                )
            ),
        ),
    )
    pcm = resp.candidates[0].content.parts[0].inline_data.data  # 24 kHz 16-bit mono
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768


def _local(line):
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(settings.KOKORO_MODEL, settings.KOKORO_VOICES)
    audio, sr = _kokoro.create(line, voice=settings.LOCAL_VOICE, speed=0.88, lang="en-us")
    assert sr == SR
    return audio.astype(np.float32)


def speak(line, client=None, gemini_voice=None):
    """Returns (float32 audio at 24 kHz, engine name) or (None, None)."""
    if not line:
        return None, None
    if client is not None:
        try:
            return _gemini(client, line, gemini_voice), "gemini"
        except Exception as e:
            print(f"    Gemini voice failed ({e}); using the local voice.")
    if os.path.exists(settings.KOKORO_MODEL):
        try:
            return _local(line), "kokoro"
        except Exception as e:
            print(f"    Local voice failed ({e}); captions only.")
    return None, None
