#!/usr/bin/env python3
"""Puppet + cinematic pass over the supplied Dhurandhar poster.

    python3 cutouts.py            # cut the characters out (writes layers/)
    python3 puppet.py skits/dhurandhar-puppet.json

What this is, precisely: a trailer-style motion cut. cutouts.py cuts each
character out of the poster as an RGBA layer; this module lays those layers back
over a cleaned background plate and moves each one a few pixels on the beat -
slides, bobs, scale pops, hit-timed shake, one character reacting per beat - then
grades the result: speed-ramped camera on every cut, one-frame white flashes on
the hits, grain, vignette and a slow push on the last beat. It is not character
animation and there is no generated VFX; the motion is a 2D puppet rig over the
operator's own art. Voice is Edge TTS; the music bed and the hit sounds are
synthesised here, so no film audio is ever used.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import cutouts  # noqa: E402

W, H, FPS = 1080, 1920, 30
K = 1.6                      # canvas scale over poster pixels
PAD = 250                    # transparent margin around each layer, canvas px
ACCENT = "#FFD447"
SFX_COLOR = "#FF5A3C"
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDisplay-ExtraCondensedBold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
]


def log(stage: str, msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {stage:10s} {msg}", flush=True)


def font_path() -> str:
    for p in FONT_CANDIDATES:
        if Path(p).is_file():
            return p
    raise SystemExit("no usable bold font found")


def run(cmd: list) -> subprocess.CompletedProcess:
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if p.returncode != 0:
        print(p.stdout[-1200:])
        print(p.stderr[-2500:])
        raise SystemExit(f"failed: {Path(str(cmd[0])).name}")
    return p


def dur(path: Path) -> float:
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path])
    return float(p.stdout.strip())


# ---------------------------------------------------------------- stage
def stage(spec: dict) -> dict:
    """Cut the poster into layers and scale everything to canvas pixels."""
    art = cutouts.build(ROOT / spec.get("poster", "dhurandhar-cast.jpg"),
                        ROOT / spec.get("polys", "cutouts.json"))
    pw, ph = art["w"], art["h"]
    plate = cv2.resize(art["bg"], (int(pw * K), int(ph * K)), interpolation=cv2.INTER_CUBIC)
    layers = {}
    for name, L in art["layers"].items():
        big = cv2.resize(L["rgba"], (int(L["w"] * K), int(L["h"] * K)),
                         interpolation=cv2.INTER_CUBIC)
        padded = np.zeros((big.shape[0] + 2 * PAD, big.shape[1] + 2 * PAD, 4), np.uint8)
        padded[PAD:PAD + big.shape[0], PAD:PAD + big.shape[1]] = big
        layers[name] = {"rgba": padded, "x": int(L["x"] * K) - PAD, "y": int(L["y"] * K) - PAD,
                        "w": padded.shape[1], "h": padded.shape[0]}
    rng = np.random.default_rng(11)
    phase = {n: float(rng.uniform(0, 6.28)) for n in layers}
    order = spec.get("order") or art["order"]
    return {"plate": plate, "layers": layers, "order": order, "phase": phase,
            "pw": pw, "ph": ph}


# ---------------------------------------------------------------- motion
def motion_at(m: dict | None, t: float, ph: float, idle: float) -> tuple[float, float, float, float]:
    """Puppet pose at beat-local time t: dx, dy (poster px), scale, angle (deg)."""
    dx = 0.45 * idle * np.sin(2 * np.pi * 0.31 * t + ph * 1.7)
    dy = idle * np.sin(2 * np.pi * 0.55 * t + ph)
    sc, ang = 1.0, 0.0
    if not m:
        return dx, dy, sc, ang
    t0 = float(m.get("at", 0.0))
    u = t - t0
    kind = m.get("type", "pop")
    if u < 0:
        if kind == "slide":                      # held off its mark, waiting
            return dx + float(m.get("dx", 0)), dy + float(m.get("dy", 0)), sc, ang
        return dx, dy, sc, ang
    if kind == "slide":
        p = min(1.0, u / max(0.06, float(m.get("dur", 0.45))))
        e = p * p                                # accelerates into the cut
        dx += float(m.get("dx", 0)) * (1 - e)
        dy += float(m.get("dy", 0)) * (1 - e)
    elif kind == "pop":
        amp = float(m.get("amp", 0.06))
        sc = 1.0 + amp * min(1.0, u / 0.08) * float(np.exp(-6.0 * u))
    elif kind == "shake":
        amp, f = float(m.get("amp", 8.0)), float(m.get("freq", 15.0))
        dec = float(m.get("decay", 7.0))
        dx += amp * np.sin(2 * np.pi * f * u) * np.exp(-dec * u)
        dy += 0.7 * amp * np.cos(2 * np.pi * f * 1.27 * u) * np.exp(-dec * u)
    elif kind == "rot":
        amp, f = float(m.get("deg", 2.4)), float(m.get("freq", 3.2))
        dec = float(m.get("decay", 4.5))
        ang += amp * np.sin(2 * np.pi * f * u) * np.exp(-dec * u)
    elif kind == "bob":
        dy += float(m.get("amp", 9.0)) * np.sin(2 * np.pi * float(m.get("freq", 1.1)) * u) \
            * min(1.0, u / 0.3)
    return dx, dy, sc, ang


def camera_at(cam: dict, t: float, span: float, hits: list[float]) -> tuple[float, float, float]:
    """Camera in poster px: centre + zoom. Speed ramp into the cut, whip-settle out."""
    z0 = float(cam.get("z", 1.0))
    z1 = float(cam.get("z1", z0))
    p = t / max(span, 1e-6)
    z = z0 + (z1 - z0) * (p ** float(cam.get("ramp", 1.4)))
    z += float(cam.get("whip", 0.09)) * float(np.exp(-7.0 * t))
    cx = float(cam.get("cx", 600.0)) + (float(cam.get("cx1", cam.get("cx", 600.0))) -
                                        float(cam.get("cx", 600.0))) * p
    cy = float(cam.get("cy", 900.0)) + (float(cam.get("cy1", cam.get("cy", 900.0))) -
                                        float(cam.get("cy", 900.0))) * p
    amp = float(cam.get("hit_shake", 10.0))
    for h in hits:
        u = t - h
        if 0.0 <= u < 0.5:
            cx += amp * np.sin(2 * np.pi * 17 * u) * float(np.exp(-11 * u))
            cy += amp * 0.8 * np.cos(2 * np.pi * 21 * u) * float(np.exp(-11 * u))
            z += 0.018 * float(np.exp(-14 * u))
    return cx, cy, max(1.0, z)


def paste(canvas: np.ndarray, w: np.ndarray, x: int, y: int) -> None:
    ch, cw = canvas.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(cw, x + w.shape[1]), min(ch, y + w.shape[0])
    if x1 <= x0 or y1 <= y0:
        return
    sub = w[y0 - y:y1 - y, x0 - x:x1 - x]
    a = sub[:, :, 3:4].astype(np.float32) / 255.0
    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    canvas[y0:y1, x0:x1] = (roi * (1 - a) + sub[:, :, :3] * a).astype(np.uint8)


# ---------------------------------------------------------------- graphics
def _text_png(text: str, dest: Path, size: int, colour: str, stroke: int,
              tilt: float, box_w: int, y: int) -> None:
    f = ImageFont.truetype(font_path(), size)
    tmp = Image.new("RGBA", (box_w, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    words = text.upper().split()
    lines, cur = [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if d.textlength(t, font=f) > box_w - 120 and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = t
    if cur:
        lines.append(cur)
    y0 = 40
    for line in lines:
        parts = line.split()
        widths = [d.textlength(p + " ", font=f) for p in parts]
        x = (box_w - sum(widths)) / 2
        for pi, part in enumerate(parts):
            col = ACCENT if pi == len(parts) - 1 and len(lines) == 1 else colour
            d.text((x, y0), part, font=f, fill=col, stroke_width=stroke,
                   stroke_fill=(18, 14, 12, 255))
            x += widths[pi]
        y0 += int(size * 1.16)
    box = tmp.getbbox()
    if box is None:
        return
    tmp = tmp.crop(box)
    if tilt:
        tmp = tmp.rotate(tilt, expand=True, resample=Image.BICUBIC)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(tmp, ((W - tmp.width) // 2, y))
    canvas.save(dest)


def caption_png(text: str, dest: Path) -> None:
    _text_png(text, dest, 78, "white", 8, 0.0, W, 1330)


def sfx_png(text: str, dest: Path) -> None:
    _text_png(text, dest, 150, SFX_COLOR, 14, -8.0, W, 300)


def load_png(path: Path) -> np.ndarray:
    a = np.array(Image.open(path).convert("RGBA"))
    return cv2.cvtColor(a, cv2.COLOR_RGBA2BGRA)


# ---------------------------------------------------------------- frames
def frame_at(ctx: dict, beat: dict, fi: int, span: float,
             overlays: list[tuple[np.ndarray, float, float]]) -> np.ndarray:
    canvas = ctx["plate"].copy()
    t = fi / FPS
    hits = beat.get("hits") or []
    cast = beat.get("cast") or {}
    idle = float(beat.get("idle", 3.0))
    for name in ctx["order"]:
        L = ctx["layers"][name]
        dx, dy, sc, ang = motion_at(cast.get(name), t, ctx["phase"][name], idle)
        M = cv2.getRotationMatrix2D((L["w"] / 2.0, L["h"] / 2.0), ang, sc)
        M[0, 2] += dx * K
        M[1, 2] += dy * K
        w = cv2.warpAffine(L["rgba"], M, (L["w"], L["h"]), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        paste(canvas, w, L["x"], L["y"])

    cx, cy, z = camera_at(beat.get("camera") or {}, t, span, hits)
    vh, vw = ctx["ph"] / z, (ctx["ph"] / z) * 9 / 16
    cx = min(max(cx, vw / 2), ctx["pw"] - vw / 2)
    cy = min(max(cy, vh / 2), ctx["ph"] - vh / 2)
    wi, hi = int(round(vw * K)), int(round(vh * K))
    xi = max(0, min(int(round((cx - vw / 2) * K)), canvas.shape[1] - wi))
    yi = max(0, min(int(round((cy - vh / 2) * K)), canvas.shape[0] - hi))
    frame = cv2.resize(canvas[yi:yi + hi, xi:xi + wi], (W, H), interpolation=cv2.INTER_AREA)

    for png, t0, t1 in overlays:
        if t0 <= t < t1:
            a = png[:, :, 3:4].astype(np.float32) / 255.0
            frame = (frame.astype(np.float32) * (1 - a) + png[:, :, :3] * a).astype(np.uint8)

    for h in hits:                        # one-frame white flash, then a half
        hf = int(round(h * FPS))
        if fi == hf:
            frame = np.full_like(frame, 255)
        elif fi == hf + 1:
            frame = (frame.astype(np.float32) * 0.45 + 255 * 0.55).astype(np.uint8)
    return frame


def render_video(spec: dict, ctx: dict, timeline: list[tuple[float, float]],
                 overlays_by_beat: list[list], dest: Path) -> None:
    total = timeline[-1][1]
    nframes = int(round(total * FPS))
    vf = (f"vignette=angle=PI/4.7,"
          f"eq=contrast=1.07:saturation=1.07:brightness=-0.012,"
          f"noise=alls=8:allf=t+u,"
          f"fade=t=out:st={max(0.0, total - 0.5):.3f}:d=0.5")
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
           "-pix_fmt", "yuv420p", dest]
    proc = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    done = 0
    for bi, beat in enumerate(spec["beats"]):
        t0, t1 = timeline[bi]
        span = t1 - t0
        for fi in range(int(round(span * FPS))):
            if done >= nframes:
                break
            frame = frame_at(ctx, beat, fi, span, overlays_by_beat[bi])
            proc.stdin.write(frame.tobytes())
            done += 1
    while done < nframes:                  # hold the last frame through the tail
        proc.stdin.write(frame.tobytes())
        done += 1
    proc.stdin.close()
    err = proc.stderr.read().decode()[-1500:]
    if proc.wait() != 0:
        print(err)
        raise SystemExit("ffmpeg encode failed")
    log("video", f"{nframes} frames -> {dest.name}")


# ---------------------------------------------------------------- audio
def tts(text: str, dest: Path, voice: str) -> None:
    run([sys.executable, "-m", "edge_tts", "--voice", voice, "--text", text,
         "--write-media", dest])


def load_audio(path: Path, sr: int) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le",
                        "-ac", "1", "-ar", str(sr), "-"], capture_output=True)
    if p.returncode != 0:
        print(p.stderr.decode()[-800:])
        raise SystemExit(f"could not decode {path}")
    return np.frombuffer(p.stdout, np.float32)


def build_mix(spec: dict, timeline: list[tuple[float, float]], hit_times: list[float],
              work: Path, dest: Path, voice: str) -> float:
    """Voice + a synthesised bed (drone, pulse on the cut, riser, hit thump).

    Everything here is generated in this file: no film audio, no library track.
    If the operator names a licensed track in page.json it is used instead.
    """
    sr = 48000
    total = timeline[-1][1] + float(spec.get("tail", 0.5))
    n = int(total * sr) + 1
    t = np.arange(n, dtype=np.float32) / sr

    voicetrack = np.zeros(n, np.float32)
    for i, (t0, _) in enumerate(timeline):
        a = load_audio(work / f"v{i + 1}.mp3", sr)
        s = int(t0 * sr)
        e = min(n, s + len(a))
        voicetrack[s:e] += a[:e - s]

    rng = np.random.default_rng(5)
    bed = np.zeros(n, np.float32)
    for f, g in ((55.0, 0.30), (82.5, 0.16), (110.0, 0.10), (164.8, 0.05)):
        bed += g * np.sin(2 * np.pi * f * t + 0.6 * np.sin(2 * np.pi * 0.07 * t + f))
    bed *= 0.55 + 0.45 * np.sin(2 * np.pi * 0.045 * t + 1.0)

    def add(at: float, seg: np.ndarray) -> None:
        i0 = int(at * sr)
        if i0 >= n or i0 < 0:
            return
        e = min(n, i0 + len(seg))
        bed[i0:e] += seg[:e - i0]

    for (t0, _t1) in timeline:                       # pulse on every cut
        seg = np.arange(int(0.32 * sr)) / sr
        add(t0, (0.55 * np.sin(2 * np.pi * 62 * seg) * np.exp(-7 * seg)).astype(np.float32))
    for (_t0, t1) in timeline:                       # riser into the next cut
        r0 = max(0.0, t1 - 0.6)
        L = int((t1 - r0) * sr)
        if L > 0:
            ramp = (np.linspace(0, 1, L, dtype=np.float32) ** 2)
            add(r0, rng.standard_normal(L).astype(np.float32) * ramp * 0.13)
    for h in hit_times:                              # hit: noise slap + low thump
        seg = np.arange(int(0.45 * sr)) / sr
        add(h, (rng.standard_normal(len(seg)) * np.exp(-11 * seg) * 0.30
                + np.sin(2 * np.pi * 74 * seg) * np.exp(-6 * seg) * 0.45).astype(np.float32))

    env = np.convolve(np.abs(voicetrack), np.ones(int(0.05 * sr)) / int(0.05 * sr),
                      mode="same").astype(np.float32)
    duck = 1.0 - 0.72 * np.clip(env / 0.03, 0, 1)
    mix = voicetrack + bed * 0.5 * duck
    peak = float(np.max(np.abs(mix))) or 1.0
    mix = np.tanh(mix / peak * 1.15) * 0.92
    stereo = np.repeat(mix[:, None], 2, axis=1)
    pcm = np.clip(stereo * 32767, -32768, 32767).astype(np.int16)
    import wave
    with wave.open(str(dest), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    log("audio", f"voice {len(timeline)} lines, bed synthesised, {total:.1f}s")
    return total


# ---------------------------------------------------------------- build
def build(spec_path: Path, out_dir: Path, music: Path | None) -> Path:
    spec = json.loads(spec_path.read_text())
    page = json.loads((ROOT / "page.json").read_text()) if (ROOT / "page.json").is_file() else {}
    slug = spec["slug"]
    work = ROOT / "work" / slug
    work.mkdir(parents=True, exist_ok=True)
    voice = spec.get("voice") or page.get("voice") or "en-IN-NeerjaNeural"
    pad = float(spec.get("pad", 0.32))

    log("voice", f"{len(spec['beats'])} beats, {voice}")
    durs = []
    for i, beat in enumerate(spec["beats"], 1):
        mp3 = work / f"v{i}.mp3"
        if not mp3.exists():
            tts(beat["say"], mp3, voice)
        durs.append(dur(mp3))

    timeline, t = [], 0.0
    for beat, d in zip(spec["beats"], durs):
        span = max(float(beat.get("min", 2.2)), d + pad)
        timeline.append((t, t + span))
        t += span
    log("timeline", f"{t:.1f}s across {len(timeline)} beats")

    ctx = stage(spec)
    log("stage", f"{len(ctx['layers'])} puppet layers over a cleaned plate")

    overlays_by_beat, hit_times = [], []
    for bi, beat in enumerate(spec["beats"]):
        t0, t1 = timeline[bi]
        ov = []
        if beat.get("caption"):
            png = work / f"cap{bi + 1}.png"
            caption_png(beat["caption"], png)
            ov.append((load_png(png), t0 + 0.06, min(t1, t0 + 2.7)))
        if beat.get("sfx"):
            png = work / f"sfx{bi + 1}.png"
            sfx_png(beat["sfx"], png)
            at = t0 + float(beat.get("sfx_at", 0.25))
            ov.append((load_png(png), at, at + 1.05))
        overlays_by_beat.append(ov)
        for h in (beat.get("hits") or []):
            hit_times.append(t0 + float(h))

    silent = work / "silent.mp4"
    render_video(spec, ctx, timeline, overlays_by_beat, silent)

    mixed = work / "mix.wav"
    total = build_mix(spec, timeline, hit_times, work, mixed, voice)

    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / f"{slug}.mp4"
    if music and Path(music).is_file():
        run(["ffmpeg", "-y", "-i", silent, "-stream_loop", "-1", "-i", music,
             "-filter_complex", "[1:a]volume=0.22[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
             "-map", "0:v", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "160k", final])
    else:
        run(["ffmpeg", "-y", "-i", silent, "-i", mixed, "-map", "0:v", "-map", "1:a",
             "-t", f"{total:.3f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", final])
    log("done", f"{final}  ({final.stat().st_size / 1e6:.1f} MB, {total:.1f}s)")
    return final


def main() -> None:
    ap = argparse.ArgumentParser(description="Render a puppet + cinematic cut.")
    ap.add_argument("spec")
    ap.add_argument("--out", default=str(ROOT / "out"))
    ap.add_argument("--music", default="", help="optional licensed track; otherwise the synthesised bed")
    args = ap.parse_args()
    page = json.loads((ROOT / "page.json").read_text()) if (ROOT / "page.json").is_file() else {}
    track = Path(args.music) if args.music else None
    if track is None:
        named = ((page.get("music") or {}).get("track") or "").strip()
        track = (ROOT / named) if named else None
    print(build(Path(args.spec), Path(args.out), track))


if __name__ == "__main__":
    main()
