#!/usr/bin/env python3
"""Fast assembler: reuses MoneyPrinterTurbo's voice, captions and motion clips,
then encodes with ffmpeg instead of MoviePy (much faster on low-core laptops)."""
from __future__ import annotations
import json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MPT = Path(os.environ.get("MPT_DIR", ROOT.parent / "MoneyPrinterTurbo"))


def mpt(stage: str, script: str, materials: list[str], page: dict, topic: str) -> dict:
    cmd = ["uv", "run", "cli.py", "--video-subject", topic, "--video-script", script,
           "--video-source", "local", "--video-materials", ",".join(materials),
           "--video-aspect", "9:16", "--voice-name", page["voice"],
           "--video-language", page["language"],
           "--subtitle-display-mode", "word_by_word", "--font-name", page["font"],
           "--video-clip-duration", "5", "--stop-at", stage]
    p = subprocess.run(cmd, cwd=MPT, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stdout[-2000:] + p.stderr[-2000:])
        raise SystemExit(f"mpt {stage} failed")
    for line in reversed(p.stdout.strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            return json.loads(line)
    raise SystemExit(f"no json from mpt {stage}")


def dur(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
    return float(out.strip())


def main() -> None:
    script = Path(sys.argv[1]).read_text().strip()
    topic = sys.argv[2]
    out = Path(sys.argv[3])
    page = json.loads((ROOT / "page.json").read_text())
    scenes = [str(p.resolve()) for p in sorted(Path(sys.argv[4]).glob("*.jpg"))]

    clips = mpt("materials", script, scenes, page, topic)["result"]["materials"]
    task = mpt("subtitle", script, scenes, page, topic)["task_id"]
    tdir = MPT / "storage" / "tasks" / task
    audio, srt = tdir / "audio.mp3", tdir / "subtitle.srt"
    D = dur(audio)
    print(f"audio {D:.1f}s, {len(clips)} clips, srt={srt.exists()}", flush=True)

    tmp = Path(tempfile.mkdtemp())
    (tmp / "list.txt").write_text("".join(f"file '{c}'\n" for c in clips))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", str(tmp / "list.txt"), "-c", "copy", str(tmp / "base.mp4")], check=True)

    fonts = MPT / "resource" / "fonts"
    bgm = sorted((MPT / "resource" / "songs").glob("*.mp3"))[0]
    style = ("FontName=BeVietnamPro-Bold,FontSize=15,PrimaryColour=&H00FFFFFF,"
             "OutlineColour=&H00402010,BorderStyle=1,Outline=2,Shadow=0,"
             "MarginV=110,Alignment=2")
    mark = f"{page['name']}  {page['handle']}"
    vf = (
        f"[0:v]trim=duration={D:.2f},setpts=PTS-STARTPTS,fps=30,"
        f"scale=1080:1920,setsar=1,"
        f"eq=brightness=0.055:saturation=0.95:contrast=0.95,"
        f"drawtext=fontfile={fonts}/{page['font']}:text='{mark}':"
        f"fontcolor=white@0.95:fontsize=30:x=(w-text_w)/2:y=104:"
        f"borderw=2:bordercolor=black@0.45:shadowcolor=black@0.35:shadowy=2,"
        f"subtitles='{srt}':fontsdir='{fonts}':force_style='{style}'[v];"
        f"[2:a]volume=0.15[b];[1:a][b]amix=inputs=2:duration=first:dropout_transition=0[a]"
    )
    import math
    base_d = dur(tmp / "base.mp4")
    loops = max(1, math.ceil(D / base_d))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-stream_loop", str(loops), "-i", str(tmp / "base.mp4"), "-i", str(audio),
                    "-i", str(bgm), "-filter_complex", vf, "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)], check=True)
    print(f"done {out} {out.stat().st_size/1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main()
