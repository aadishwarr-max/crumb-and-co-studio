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


BEAT_ORDER = ("hook", "turn", "glimpse", "cliffhanger")
HOOK_WORD_LIMIT = 12


def build_script(topic: str, page: dict, notes: list[str]) -> tuple[str, str]:
    """Assemble the script from an enforced beat sheet.

    The four beats are the compulsory structure taken from the microdrama
    attention thesis (vertical, ends on a cliffhanger) and the vignette
    definition (a glimpse, character over plot). A run with a missing or
    malformed beat fails loudly instead of shipping a shapeless script.
    """
    beats = dict(page.get("beats") or {})
    if notes:
        if len(notes) != len(BEAT_ORDER):
            raise SystemExit(
                f"--notes needs exactly {len(BEAT_ORDER)} lines, one per beat "
                f"({', '.join(BEAT_ORDER)}); got {len(notes)}"
            )
        beats = dict(zip(BEAT_ORDER, notes))

    missing = [b for b in BEAT_ORDER if not (beats.get(b) or "").strip()]
    if missing:
        raise SystemExit(f"beat sheet incomplete, missing: {', '.join(missing)}")

    hook_words = len(beats["hook"].split())
    if hook_words > HOOK_WORD_LIMIT:
        raise SystemExit(
            f"hook is {hook_words} words; the format requires it under "
            f"{HOOK_WORD_LIMIT} so it lands inside 2 seconds"
        )

    def _end(text: str) -> str:
        t = text.strip()
        return t if t.endswith(("?", "!", ".")) else t + "."

    lines = [_end(beats[b]) for b in BEAT_ORDER]
    sign_off = (page.get("sign_off") or "").strip()
    if sign_off:
        lines.append(_end(sign_off))
    return re.sub(r"\s+", " ", " ".join(lines)).strip(), "beat-sheet"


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


def _grade(im):
    """Mild pastel grade: less saturation, lifted shadows, warm wash."""
    from PIL import Image, ImageEnhance
    im = ImageEnhance.Color(im).enhance(0.85)
    im = ImageEnhance.Brightness(im).enhance(1.05)
    warm = Image.new("RGB", im.size, (255, 243, 226))
    return Image.blend(im, warm, 0.09)


def _art_frame(src: Path, dest: Path, zoom: float, focus_y: float) -> bool:
    """Set supplied art on a pastel 9:16 card, zoomed to one focal band.

    Supplied art is rarely 9:16, so instead of cropping it to ribbons we keep
    the whole frame for the wide shot and zoom into a band for the close ones.
    """
    try:
        from PIL import Image
        with Image.open(src) as im:
            im = im.convert("RGB")
            w = max(1, int(1080 * zoom))
            art = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
            card = Image.new("RGB", (1080, 1920), (243, 233, 220))
            if art.width > 1080:
                left = (art.width - 1080) // 2
                art = art.crop((left, 0, left + 1080, art.height))
            if art.height > 1920:
                top = int((art.height - 1920) * focus_y)
                art = art.crop((0, top, art.width, top + 1920))
                card.paste(art, (0, 0))
            else:
                card.paste(art, (0, int((1920 - art.height) * focus_y)))
            _grade(card).save(dest, "JPEG", quality=92)
        return True
    except Exception:  # noqa: BLE001
        return False


def art_visuals(art: list[Path], page: dict, workdir: Path, count: int) -> list[str]:
    """Scenes cut from art the operator supplies, one framing per scene."""
    workdir.mkdir(parents=True, exist_ok=True)
    cached = sorted(workdir.glob("scene-*.jpg"))
    if len(cached) >= count:
        return [str(p) for p in cached[:count]]
    framings = (page.get("art") or {}).get("framings") or [{"zoom": 1.0, "focus_y": 0.5}]
    picked: list[str] = []
    for i in range(count):
        src = art[i % len(art)]
        fr = framings[i % len(framings)]
        dest = workdir / f"scene-{i + 1:02d}.jpg"
        if _art_frame(src, dest, float(fr.get("zoom", 1.0)), float(fr.get("focus_y", 0.5))):
            picked.append(str(dest))
        else:
            log("visuals", f"could not frame {src.name}")
    return picked


def fetch_visuals(page: dict, topic: str, workdir: Path, count: int,
                  art: list[Path] | None = None) -> list[str]:
    workdir.mkdir(parents=True, exist_ok=True)
    if art:
        return art_visuals(art, page, workdir, count)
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
def bgm_args(track: Path | None) -> list[str]:
    """Royalty-free bed by default; a track the operator supplies takes over.

    Film soundtracks are copyrighted: the pipeline never fetches music. If the
    operator drops a licensed track in place and names it here, it is used and
    the rights for it are the operator's responsibility.
    """
    if track and track.is_file():
        log("video", f"music: operator-supplied {track.name}")
        return ["--bgm-type", "custom", "--bgm-file", str(track)]
    return ["--bgm-type", "random"]


def render(script: str, materials: list[str], page: dict, topic: str, stop_at: str,
           track: Path | None = None) -> Path:
    bgm_args_ = bgm_args(track)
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
        *bgm_args_,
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
    ap.add_argument("--art", default="",
                    help="image file, comma-separated files, or a directory: used as the "
                         "scenes instead of stock visuals")
    ap.add_argument("--music", default="",
                    help="optional licensed music track; falls back to the royalty-free bed")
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

    art: list[Path] = []
    for raw in [a for a in args.art.split(",") if a.strip()]:
        p = Path(raw.strip())
        if not p.is_absolute():
            p = ROOT / p
        if p.is_dir():
            art += sorted(q for q in p.iterdir()
                          if q.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"})
        elif p.is_file():
            art.append(p)
        else:
            raise SystemExit(f"--art path not found: {p}")
    materials = fetch_visuals(page, args.topic, run_dir / "scenes", args.scenes, art)
    log("visuals", f"{len(materials)} stills")
    if args.stop_at == "materials":
        print("\n".join(materials))
        return

    track = Path(args.music) if args.music else None
    if track is None:
        named = ((page.get("music") or {}).get("track") or "").strip()
        track = (ROOT / named) if named else None
    if track and not track.is_file():
        log("video", f"music track missing at {track}, using royalty-free bed")
        track = None

    final = render(script, materials, page, args.topic, args.stop_at, track)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{slug}.mp4"
    target.write_bytes(final.read_bytes())
    log("done", f"{target}  ({target.stat().st_size / 1e6:.1f} MB)")
    print(str(target))


if __name__ == "__main__":
    main()
