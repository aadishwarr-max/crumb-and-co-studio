#!/usr/bin/env python3
"""Comic-skit renderer: panels cut on the beat, kinetic captions, comic SFX.

    python3 skit.py skits/dhurandhar-tea.json

Built for the case where the operator supplies character art but there is no
character animation available: instead of slow push-ins on stills, the art is
cut into panels that punch in, shake and whip on the beat, with captions and
comic SFX landing on the punchline. Voice is Edge TTS, music is a royalty-free
bed ducked under the voice (or a track the operator supplies).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
MPTPY = Path("/home/sandbox/MoneyPrinterTurbo/.venv/bin/python")
FONTS = Path("/home/sandbox/MoneyPrinterTurbo/resource/fonts")
BED = Path("/home/sandbox/MoneyPrinterTurbo/resource/songs/output000.mp3")
W, H, FPS = 1080, 1920, 30
ACCENT = "#FFD447"
SFX_COLOR = "#FF5A3C"


def log(stage: str, msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {stage:10s} {msg}", flush=True)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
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


def tts(text: str, dest: Path, voice: str) -> None:
    run([MPTPY, "-m", "edge_tts", "--voice", voice, "--text", text,
         "--write-media", dest])


# ---------------------------------------------------------------- graphics
def caption_png(text: str, dest: Path) -> None:
    """Caption card: uppercase, heavy stroke, last word in the accent colour."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(FONTS / "BeVietnamPro-Bold.ttf"), 82)
    words = text.upper().split()
    lines: list[str] = []
    cur = ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) > 930 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    y0 = 1400 - 104 * (len(lines) - 1)
    for li, line in enumerate(lines):
        y = y0 + li * 104
        last_line = li == len(lines) - 1
        parts = line.split()
        widths = [d.textlength(p + " ", font=font) for p in parts]
        x = (W - sum(widths)) / 2
        for pi, part in enumerate(parts):
            colour = ACCENT if (last_line and pi == len(parts) - 1) else "white"
            d.text((x, y), part, font=font, fill=colour,
                   stroke_width=9, stroke_fill=(18, 14, 12, 255))
            x += widths[pi]
    img.save(dest)


def sfx_png(text: str, dest: Path) -> None:
    """Comic SFX word, tilted, stuck over the art."""
    f = ImageFont.truetype(str(FONTS / "BeVietnamPro-Bold.ttf"), 165)
    tmp = Image.new("RGBA", (1400, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    d.text((60, 70), text.upper(), font=f, fill=SFX_COLOR,
           stroke_width=16, stroke_fill="white")
    box = tmp.getbbox()
    tmp = tmp.crop(box).rotate(-9, expand=True, resample=Image.BICUBIC)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(tmp, (60, 300))
    canvas.save(dest)


def panel_base(art: Path, dest: Path, zoom: float, fx: float, fy: float) -> None:
    """Crop the art to a 9:16 panel around a character, before any motion."""
    with Image.open(art) as im:
        im = im.convert("RGB")
        iw, ih = im.size
        ch = ih / zoom
        cw = ch * 9 / 16
        if cw > iw:
            cw = iw
            ch = cw * 16 / 9
        cx = min(max(fx * iw - cw / 2, 0), iw - cw)
        cy = min(max(fy * ih - ch / 2, 0), ih - ch)
        im.crop((int(cx), int(cy), int(cx + cw), int(cy + ch))).resize(
            (1620, 2880), Image.LANCZOS).save(dest, "JPEG", quality=92)


def panel_clip(art: Path, dest: Path, seconds: float, zoom: float, fx: float,
               fy: float, motion: str, work: Path, tag: str) -> None:
    """One panel: a hard cut to a framing that moves for as long as the line lasts."""
    base = work / f"base-{tag}.jpg"
    panel_base(art, base, zoom, fx, fy)
    frames = max(3, int(round(seconds * FPS)))
    cx = "iw/2-(iw/zoom/2)"
    cy = "ih/2-(ih/zoom/2)"
    if motion == "shake":
        z = f"1.03+0.06*on/{frames}"
        x = "max(0,min(iw-iw/zoom,iw/2-(iw/zoom/2)+12*sin(on*2.1)))"
        y = "max(0,min(ih-ih/zoom,ih/2-(ih/zoom/2)+10*cos(on*2.6)))"
    elif motion == "whip":
        z = "1.02"
        x = "max(0,min(iw-iw/zoom,iw/2-(iw/zoom/2)+110*max(0,1-on/6)))"
        y = cy
    else:  # punch: already tight on the cut, then a small drift
        z = f"1.0+0.07*on/{frames}"
        x, y = cx, cy
    vf = (f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}"
          f":s={W}x{H}:fps={FPS},format=yuv420p")
    run(["ffmpeg", "-y", "-i", base, "-vf", vf, "-frames:v", frames,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", dest])


# ---------------------------------------------------------------- build
def build(spec_path: Path, out_dir: Path, music: Path | None) -> Path:
    spec = json.loads(spec_path.read_text())
    page = json.loads((ROOT / "page.json").read_text())
    slug = spec["slug"]
    work = ROOT / "work" / slug
    work.mkdir(parents=True, exist_ok=True)
    voice = spec.get("voice") or page["voice"]
    pad = float(spec.get("pad", 0.30))

    log("voice", f"{len(spec['lines'])} lines, {voice}")
    segs = []
    for i, line in enumerate(spec["lines"], 1):
        mp3 = work / f"v{i}.mp3"
        if not mp3.exists():
            tts(line["say"], mp3, voice)
        segs.append((mp3, dur(mp3)))

    timeline, t = [], 0.0
    for _, d in segs:
        timeline.append((t, t + d + pad))
        t += d + pad
    total = round(t, 3)
    log("timeline", f"{total:.1f}s across {len(timeline)} panels")

    clips = []
    for i, line in enumerate(spec["lines"], 1):
        p = spec["panels"][line.get("panel", i - 1) % len(spec["panels"])]
        start, end = timeline[i - 1]
        dest = work / f"c{i:02d}.mp4"
        if dest.exists():
            clips.append(dest)
            continue
        panel_clip(ROOT / p["art"], dest, end - start, float(p.get("zoom", 1.0)),
                   float(p.get("fx", 0.5)), float(p.get("fy", 0.5)),
                   p.get("motion", "punch"), work, f"{i:02d}")
        clips.append(dest)
    lst = work / "clips.txt"
    lst.write_text("".join(f"file '{c}'\n" for c in clips))
    silent = work / "silent.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
         "-c", "copy", silent])

    # captions and comic SFX, cut in and out on the beat
    overlays = []  # (png, t0, t1)
    for i, line in enumerate(spec["lines"]):
        start, end = timeline[i]
        if line.get("caption"):
            png = work / f"cap{i + 1}.png"
            caption_png(line["caption"], png)
            overlays.append((png, start, min(end, start + 2.6)))
        if line.get("sfx"):
            png = work / f"sfx{i + 1}.png"
            sfx_png(line["sfx"], png)
            overlays.append((png, start + 0.05, start + 1.15))

    cmd = ["ffmpeg", "-y", "-i", silent]
    for png, _, _ in overlays:
        cmd += ["-loop", "1", "-i", png]
    fc = []
    prev = "0:v"
    for idx, (_, t0, t1) in enumerate(overlays, start=1):
        out = f"v{idx}"
        fc.append(f"[{prev}][{idx}:v]overlay=0:0:eof_action=pass:"
                  f"enable='between(t,{t0:.3f},{t1:.3f})'[{out}]")
        prev = out
    video_map = prev

    # voice track, padded so each line owns its panel
    vcmd = ["ffmpeg", "-y"]
    for mp3, _ in segs:
        vcmd += ["-i", mp3]
    parts = []
    for i, (_, d) in enumerate(segs):
        start, end = timeline[i]
        parts.append(f"[{i}:a]apad=whole_dur={end - start:.3f}[a{i}]")
    chain = "".join(f"[a{i}]" for i in range(len(segs)))
    parts.append(f"{chain}concat=n={len(segs)}:v=0:a=1[voice]")
    vcmd += ["-filter_complex", ";".join(parts), "-map", "[voice]",
             "-c:a", "pcm_s16le", work / "voice.wav"]
    run(vcmd)

    bed = music if (music and Path(music).is_file()) else BED
    log("mix", f"music: {'operator track ' + Path(bed).name if music else 'royalty-free bed'}")
    mixed = work / "mixed.wav"
    run(["ffmpeg", "-y", "-i", work / "voice.wav", "-stream_loop", "-1", "-i", bed,
         "-filter_complex",
         "[0:a]asplit[vo][sc];[1:a]volume=0.22[b];"
         "[b][sc]sidechaincompress=threshold=0.05:ratio=8:attack=5:release=280[duck];"
         "[vo][duck]amix=inputs=2:duration=first:normalize=0[a]",
         "-map", "[a]", "-t", total, "-c:a", "pcm_s16le", mixed])

    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / f"{slug}.mp4"
    cmd += ["-i", mixed, "-filter_complex", ";".join(fc),
            "-map", f"[{video_map}]", "-map", f"{len(overlays) + 1}:a",
            "-t", total, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", final]
    log("encode", "cutting panels together")
    run(cmd)
    log("done", f"{final}  ({final.stat().st_size / 1e6:.1f} MB, {total:.1f}s)")
    return final


def main() -> None:
    ap = argparse.ArgumentParser(description="Render a comic skit from panels.")
    ap.add_argument("spec")
    ap.add_argument("--out", default=str(ROOT / "out"))
    ap.add_argument("--music", default="",
                    help="optional licensed music track; falls back to the royalty-free bed")
    args = ap.parse_args()
    page = json.loads((ROOT / "page.json").read_text())
    track = Path(args.music) if args.music else None
    if track is None:
        named = ((page.get("music") or {}).get("track") or "").strip()
        track = (ROOT / named) if named else None
    print(build(Path(args.spec), Path(args.out), track))


if __name__ == "__main__":
    main()
