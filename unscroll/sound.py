"""
Soundscapes, made from scratch (no stock audio, no copyright issues).

Why these sounds:
- A soft pad that swells every 10 seconds = 6 breaths a minute. That is the
  "resonance breathing" pace that slows heart rate; viewers tend to breathe
  along without noticing.
- Brown noise (rain, wind) masks distractions and is widely used for calm focus.
- Small natural details (crickets, birds, train clacks) give a tiny,
  predictable reward, the gentle side of dopamine, not the slot-machine side.
"""
import wave

import numpy as np

SR = 24000  # matches Gemini TTS output


def _brown(n, rng):
    b = np.cumsum(rng.standard_normal(n))
    b -= np.convolve(b, np.ones(2400) / 2400, mode="same")  # remove drift
    return b / (np.abs(b).max() + 1e-9)


def _lowpass(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same")


def soundscape(kind, seconds, seed=0):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    breath = 0.55 + 0.45 * np.sin(2 * np.pi * t / 10 - np.pi / 2)  # 10 s cycle

    chords = {
        "evening": [146.8, 220.0, 293.7, 329.6],
        "night": [130.8, 196.0, 246.9, 329.6],
        "rain": [164.8, 246.9, 329.6, 370.0],
        "train": [146.8, 220.0, 277.2, 370.0],
        "afternoon": [174.6, 261.6, 329.6, 392.0],
    }
    pad = sum(np.sin(2 * np.pi * f * t + i) * (0.9 ** i) for i, f in enumerate(chords.get(kind, chords["evening"])))
    pad = pad / 4 * breath * 0.22

    bed = _lowpass(_brown(n, rng), 6) * 0.12
    extra = np.zeros(n)

    if kind == "rain":
        hiss = _lowpass(rng.standard_normal(n), 3) * 0.05
        drops = np.zeros(n)
        for i in rng.integers(0, n - 200, int(seconds * 25)):
            drops[i:i + 120] += np.exp(-np.arange(120) / 18) * rng.uniform(0.02, 0.07)
        extra = hiss + drops
        bed *= 1.6
    elif kind == "night":
        for start in np.arange(0, seconds, 1.7):
            for k in range(3):
                s = int((start + k * 0.07 + rng.uniform(0, 0.3)) * SR)
                L = int(0.04 * SR)
                if s + L < n:
                    tt = np.arange(L) / SR
                    extra[s:s + L] += np.sin(2 * np.pi * 4300 * tt) * np.hanning(L) * 0.018
    elif kind == "train":
        for start in np.arange(0.3, seconds, 1.15):
            for off in (0.0, 0.16):
                s = int((start + off) * SR)
                L = int(0.09 * SR)
                if s + L < n:
                    extra[s:s + L] += _lowpass(rng.standard_normal(L), 10) * np.exp(-np.arange(L) / 500) * 0.25
        bed *= 1.4
    elif kind == "afternoon":
        for start in rng.uniform(1, seconds - 1, int(seconds / 4)):
            s = int(start * SR)
            L = int(0.18 * SR)
            if s + L < n:
                tt = np.arange(L) / SR
                f = 3200 + 1400 * np.sin(2 * np.pi * 9 * tt)
                extra[s:s + L] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.hanning(L) * 0.02
    else:  # evening: distant wind chime every few seconds
        for start in np.arange(2, seconds, 5.0):
            s = int(start * SR)
            L = int(2.5 * SR)
            if s + L < n:
                tt = np.arange(L) / SR
                f = rng.choice([880, 987.8, 1174.7])
                extra[s:s + L] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.2) * 0.03

    mix = pad + bed + extra
    fade = int(2.0 * SR)
    env = np.ones(n)
    env[:fade] = np.linspace(0, 1, fade)
    env[-fade:] = np.linspace(1, 0, fade)
    return mix * env


def mix_voice(bed, voice_clips):
    """voice_clips: list of (start_seconds, np.array float -1..1 at SR).
    The bed dips gently under the voice so words stay clear."""
    voice = np.zeros_like(bed)
    duck = np.ones_like(bed)
    for start, clip in voice_clips:
        s = int(start * SR)
        e = min(len(bed), s + len(clip))
        voice[s:e] += clip[: e - s] * 0.9
        duck[max(0, s - 2400):e + 2400] = 0.55
    duck = _lowpass(duck, 4800)
    return bed * duck + voice


def save_wav(path, x):
    x = x / max(1.0, np.abs(x).max() * 1.05)
    data = (x * 32767 * 0.9).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
