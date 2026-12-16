#!/usr/bin/env python3
"""ShortFactory: one command in, one short vertical video out.

    ./make.sh "zero maida sourdough baked before sunrise"

Stages: Topic -> Script -> Voice -> Visuals -> Captions -> Video -> Posted

The heavy lifting (voice, caption timing, motion, 9:16 encode) is
MoneyPrinterTurbo (MIT, github.com/harry0703/MoneyPrinterTurbo). This wrapper
supplies free, key-less defaults so the pipeline runs on a laptop with no
paid API keys: Edge TTS for the voice, Openverse for visuals.

Optional paid upgrades (env vars, never committed):
    PEXELS_API_KEY   real stock footage instead of stills
    OPENAI_API_KEY + OPENAI_BASE_URL (+ OPENAI_MODEL)  AI-written script
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MPT = Path(os.environ.get("MPT_DIR", ROOT.parent / "MoneyPrinterTurbo"))
UA = {"User-Agent": "shortfactory/1.0 (build-a-thon demo)"}


def log(stage: str, msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {stage:9s} {msg}", flush=True)


# ---------------------------------------------------------------- topic -> script
def _llm_script(topic: str, page: dict, notes: list[str]) -> str | None:
    """Optional AI-written script via any OpenAI-compatible endpoint."""
    key = os.environ.get("OPENAI_API_KEY")
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    if not key:
        return None
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    prompt = (
        f"You write 20-second vertical shorts for the page {page['name']} "
        f"({page['niche']}). Topic: {topic}. "
        + (f"Facts to use: {'; '.join(notes)}. " if notes else "")
        + "Rules: 45-60 words, plain spoken English, first sentence is a hook under 10 words, "
        "one idea only, last sentence is the call to action: " + page["cta"]
    )
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.8}).encode()
    req = urllib.request.Request(
        base + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            data = json.load(r)
        text = data["choices"][0]["message"]["content"].strip()
        return text or None
    except Exception as exc:  # noqa: BLE001 - fall back, never fail the run
        log("script", f"LLM unavailable ({exc.__class__.__name__}), using template")
        return None


def build_script(topic: str, page: dict, notes: list[str]) -> tuple[str, str]:
    """Return (script, provider). Deterministic template so a bare topic still works."""
    ai = _llm_script(topic, page, notes)
    if ai:
        return ai, "llm"

    hook = notes[0] if notes else topic.rstrip(".").capitalize() + "."
    body = notes[1:] if len(notes) > 1 else [
        f"This is {topic}.",
        "Made the slow way, with nothing artificial in it.",
    ]
    script = " ".join([hook] + [b.rstrip(".") + "." for b in body] + [page["cta"]])
    return re.sub(r"\s+", " ", script).strip(), "template"


# ---------------------------------------------------------------- visuals
def _openverse(query: str, want: int) -> list[str]:
    q = urllib.parse.urlencode({
        "q": query, "page_size": 20, "license_type": "all",
        "size": "large", "mature": "false",
    })
    try:
        req = urllib.request.Request(f"https://api.openverse.org/v1/images/?{q}", headers=UA)
        with urllib.request.urlopen(req, timeout=25) as r:
            results = json.load(r).get("results", [])
    except Exception as exc:  # noqa: BLE001
        log("visuals", f"Openverse failed for '{query}': {exc.__class__.__name__}")
        return []
    words = {w.lower() for w in query.split() if len(w) > 3}
    urls, loose = [], []
    for item in results:
        w, h = item.get("width") or 0, item.get("height") or 0
        url = item.get("url")
        if not url or w < 1080 or h < 1080:
            continue
        tags = item.get("tags") or []
        tagtext = " ".join(t.get("name", "") if isinstance(t, dict) else str(t) for t in tags)
        text = f"{item.get('title') or ''} {tagtext}".lower()
        (urls if any(word in text for word in words) else loose).append(url)
        if len(urls) >= want:
            break
    return urls or loose[:want]


def _download(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=45) as r:
            data = r.read()
        if len(data) < 20_000:
            return False
        dest.write_bytes(data)
        return True
    except Exception:  # noqa: BLE001
        return False


def _normalize(path: Path) -> bool:
    """Center-crop to 9:16 and re-encode, so no frame is a wrong size or format."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGB")
            w, h = im.size
            target = 9 / 16
            if w / h > target:
                nw = int(h * target)
                left = (w - nw) // 2
                im = im.crop((left, 0, left + nw, h))
            else:
                nh = int(w / target)
                top = (h - nh) // 2
                im = im.crop((0, top, w, top + nh))
            im = im.resize((1080, 1920), Image.LANCZOS)
            im.save(path, "JPEG", quality=90)
        return True
    except Exception:  # noqa: BLE001
        return False


def fetch_visuals(page: dict, topic: str, workdir: Path, count: int) -> list[str]:
    workdir.mkdir(parents=True, exist_ok=True)
    cached = sorted(workdir.glob("scene-*.jpg"))
    if len(cached) >= count:  # keep a run's visuals stable between re-renders
        return [str(p) for p in cached[:count]]
    queries = [topic] + list(page.get("scene_queries", []))
    picked: list[str] = []
    seen: set[str] = set()
    for query in queries:
        for url in _openverse(query, count):
            if url in seen:
                continue
            seen.add(url)
            dest = workdir / f"scene-{len(picked) + 1:02d}.jpg"
            if _download(url, dest) and _normalize(dest):
                picked.append(str(dest))
                if len(picked) >= count:
                    return picked
    # last resort: never leave the pipeline without visuals
    for i in range(len(picked), count):
        dest = workdir / f"scene-{i + 1:02d}.jpg"
        fallback = f"https://picsum.photos/seed/{urllib.parse.quote(topic[:12])}{i}/1080/1920"
        if _download(fallback, dest) and _normalize(dest):
            picked.append(str(dest))
    return picked


# ---------------------------------------------------------------- video
def render(script: str, materials: list[str], page: dict, topic: str, stop_at: str) -> Path:
    cmd = [
        "uv", "run", "cli.py",
        "--video-subject", topic,
        "--video-script", script,
        "--video-source", "local",
        "--video-materials", ",".join(materials),
        "--video-aspect", "9:16",
        "--voice-name", page["voice"],
        "--video-language", page["language"],
        "--subtitle-display-mode", "word_by_word",
        "--subtitle-position", "bottom",
        "--font-name", page["font"],
        "--bgm-type", "random",
        "--bgm-volume", "0.15",
        "--video-clip-duration", "5",
        "--n-threads", "2",
        "--stop-at", stop_at,
    ]
    started = time.time()
    proc = subprocess.run(cmd, cwd=MPT, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout[-3000:], file=sys.stderr)
        print(proc.stderr[-3000:], file=sys.stderr)
        raise SystemExit(f"MoneyPrinterTurbo failed (exit {proc.returncode})")
    log("video", f"render finished in {time.time() - started:.0f}s")
    if stop_at != "video":
        return Path("")
    finals = sorted((MPT / "storage" / "tasks").glob("*/final-*.mp4"), key=lambda p: p.stat().st_mtime)
    if not finals:
        raise SystemExit("no final video produced")
    return finals[-1]


def main() -> None:
    ap = argparse.ArgumentParser(description="One command in, one short vertical video out.")
    ap.add_argument("topic")
    ap.add_argument("--notes", default="", help="pipe-separated lines the script should say")
    ap.add_argument("--scenes", type=int, default=3)
    ap.add_argument("--stop-at", default="video",
                    choices=["script", "terms", "audio", "subtitle", "materials", "video"])
    ap.add_argument("--out", default=str(ROOT / "out"))
    args = ap.parse_args()

    page = json.loads((ROOT / "page.json").read_text())
    notes = [n.strip() for n in args.notes.split("|") if n.strip()]
    slug = re.sub(r"[^a-z0-9]+", "-", args.topic.lower()).strip("-")[:40] or "video"
    run_dir = ROOT / "work" / slug

    script, provider = build_script(args.topic, page, notes)
    (run_dir).mkdir(parents=True, exist_ok=True)
    (run_dir / "script.txt").write_text(script + "\n")
    log("script", f"{provider}, {len(script.split())} words")
    if args.stop_at == "script":
        print(script)
        return

    materials = fetch_visuals(page, args.topic, run_dir / "scenes", args.scenes)
    log("visuals", f"{len(materials)} stills")
    if args.stop_at == "materials":
        print("\n".join(materials))
        return

    final = render(script, materials, page, args.topic, args.stop_at)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{slug}.mp4"
    target.write_bytes(final.read_bytes())
    log("done", f"{target}  ({target.stat().st_size / 1e6:.1f} MB)")
    print(str(target))


if __name__ == "__main__":
    main()
