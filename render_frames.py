#!/usr/bin/env python3
"""Render a slice of the puppet cut to JPEG frames (resumable, <120 s per call).

    python3 render_frames.py skits/dhurandhar-puppet.json 0 300
"""
import json
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
import puppet as P  # noqa: E402

spec = json.loads(Path(sys.argv[1]).read_text())
a, b = int(sys.argv[2]), int(sys.argv[3])
work = P.ROOT / "work" / spec["slug"]
voice = spec.get("voice") or "en-IN-NeerjaNeural"
pad = float(spec.get("pad", 0.32))

durs = [P.dur(work / f"v{i}.mp3") for i in range(1, len(spec["beats"]) + 1)]
timeline, t = [], 0.0
for beat, d in zip(spec["beats"], durs):
    span = max(float(beat.get("min", 2.2)), d + pad)
    timeline.append((t, t + span))
    t += span
total = t

overlays = []
for bi, beat in enumerate(spec["beats"]):
    t0, t1 = timeline[bi]
    ov = []
    if beat.get("caption"):
        png = work / f"cap{bi + 1}.png"
        if not png.exists():
            P.caption_png(beat["caption"], png)
        ov.append((P.load_png(png), t0 + 0.06, min(t1, t0 + 2.7)))
    if beat.get("sfx"):
        png = work / f"sfx{bi + 1}.png"
        if not png.exists():
            P.sfx_png(beat["sfx"], png)
        at = t0 + float(beat.get("sfx_at", 0.25))
        ov.append((P.load_png(png), at, at + 1.05))
    overlays.append(ov)

ctx = P.stage(spec)
fdir = work / "frames"
fdir.mkdir(exist_ok=True)
nframes = int(round(total * P.FPS))
b = min(b, nframes)
starts = [tl[0] for tl in timeline]
for fi in range(a, b):
    tt = fi / P.FPS
    bi = max(i for i, s in enumerate(starts) if tt >= s)
    t0, t1 = timeline[bi]
    local = int(round((tt - t0) * P.FPS))
    fr = P.frame_at(ctx, spec["beats"][bi], local, t1 - t0, overlays[bi])
    cv2.imwrite(str(fdir / f"f{fi:05d}.jpg"), fr, [cv2.IMWRITE_JPEG_QUALITY, 94])
print(f"frames {a}-{b} of {nframes} (total {total:.2f}s) beat {bi}")
