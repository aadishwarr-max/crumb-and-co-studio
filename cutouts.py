#!/usr/bin/env python3
"""Character cutout masks for the supplied Dhurandhar poster.

No background-removal model is available here, so each character is bounded by a
hand-traced polygon (stored in cutouts.json) and the boundary is refined inside a
narrow band around that polygon with cv2.grabCut. The band keeps the refinement
local: it can snap to the drawn edge, it cannot escape into a neighbour or the
fire behind.

    python3 cutouts.py            # write layers/*.png + layers/masks.json

puppet.py imports build() and gets the same layers in memory, plus a background
plate with the characters painted out so a moving layer never leaves a ghost.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
POSTER = ROOT / "dhurandhar-cast.jpg"
POLY = ROOT / "cutouts.json"
OUT = ROOT / "layers"
DBG = ROOT / "dbg"

DEFAULT_ORDER = ["woman", "oldman", "hero", "mustache", "olive", "blue", "suit"]


def poly_mask(shape: tuple[int, int], pts: list[list[int]]) -> np.ndarray:
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32)], 255)
    return m


def refine(img: np.ndarray, pts: list[list[int]], bg: list[list[int]] | None = None) -> np.ndarray:
    """grabCut inside a band around the traced polygon."""
    h, w = img.shape[:2]
    base = poly_mask((h, w), pts)
    k_out = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    k_in = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    outer = cv2.dilate(base, k_out)          # everything outside: definite bg
    inner = cv2.erode(base, k_in)            # everything inside: definite fg

    gc = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    gc[outer == 0] = cv2.GC_BGD
    gc[inner > 0] = cv2.GC_FGD
    for (px, py) in (bg or []):
        cv2.circle(gc, (int(px), int(py)), 16, cv2.GC_BGD, -1)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(img, gc, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
    fg = np.where((gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)

    # stay inside the traced bound: no escaping into neighbours
    fg = cv2.bitwise_and(fg, cv2.dilate(base, cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (5, 5))))

    n, lab, stats, _ = cv2.connectedComponentsWithStats(fg, 8)
    keep = np.zeros_like(fg)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] > 1200:
            keep[lab == i] = 255
    ff = keep.copy()
    m2 = np.zeros((keep.shape[0] + 2, keep.shape[1] + 2), np.uint8)
    cv2.floodFill(ff, m2, (0, 0), 255)
    keep |= cv2.bitwise_not(ff)

    keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE,
                            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    keep = cv2.morphologyEx(keep, cv2.MORPH_OPEN,
                            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    return keep


def feather(binm: np.ndarray) -> np.ndarray:
    a = cv2.GaussianBlur(binm.astype(np.float32) / 255.0, (0, 0), 1.0)
    return np.clip(a * 255, 0, 255).astype(np.uint8)


def build(poster: Path = POSTER, polys_path: Path = POLY) -> dict:
    """Cut every traced character out of the poster.

    Returns {"poster": BGR plate, "w":, "h":, "layers": {name: {rgba, x, y, w, h}},
    "bg": BGR plate with every character painted out}.
    """
    img = cv2.imread(str(poster))
    h, w = img.shape[:2]
    polys = json.loads(Path(polys_path).read_text())
    order = polys.get("_order") or DEFAULT_ORDER
    front = polys.get("_front") or {}

    layers: dict[str, dict] = {}
    done: dict[str, np.ndarray] = {}
    union = np.zeros((h, w), np.uint8)
    for name in order:
        pts = polys[name]
        binm = refine(img, pts, (polys.get("bg") or {}).get(name))
        for other in front.get(name, []):
            if other in done:
                binm = cv2.bitwise_and(binm, cv2.bitwise_not(done[other]))
        done[name] = binm
        union |= binm
        ys, xs = np.where(binm > 0)
        if len(xs) == 0:
            raise SystemExit(f"empty cutout: {name}")
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
        alpha = feather(binm)[y0:y1, x0:x1]
        rgba = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2BGRA)
        rgba[:, :, 3] = alpha
        layers[name] = {"rgba": rgba, "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}

    # background plate: characters painted out, so a slide never leaves a ghost
    plate = cv2.inpaint(img, cv2.dilate(union, np.ones((7, 7), np.uint8)), 7,
                        cv2.INPAINT_TELEA)
    return {"poster": img, "bg": plate, "w": w, "h": h, "layers": layers,
            "union": union, "order": order}


def main() -> None:
    art = build()
    OUT.mkdir(exist_ok=True)
    DBG.mkdir(exist_ok=True)
    meta = {"poster": POSTER.name, "w": art["w"], "h": art["h"], "masks": {}}
    for name in art["order"]:
        L = art["layers"][name]
        cv2.imwrite(str(OUT / f"{name}.png"), L["rgba"])
        meta["masks"][name] = {"x": L["x"], "y": L["y"], "w": L["w"], "h": L["h"]}

        crop = L["rgba"].astype(np.float32)
        a = crop[:, :, 3:4] / 255.0
        bg = np.zeros_like(crop[:, :, :3]) + np.array((0, 200, 0), np.float32)
        comp = crop[:, :, :3] * a + bg * (1 - a)
        sc = min(2.0, 620 / max(1, max(comp.shape[:2])))
        comp = cv2.resize(comp, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(DBG / f"cut-{name}.png"), comp.astype(np.uint8))
        print(f"{name:9s} bbox=({L['x']},{L['y']})-({L['x'] + L['w']},{L['y'] + L['h']})")

    (OUT / "masks.json").write_text(json.dumps(meta))
    cv2.imwrite(str(DBG / "plate.jpg"), art["bg"])


if __name__ == "__main__":
    main()
