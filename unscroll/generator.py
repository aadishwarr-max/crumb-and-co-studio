"""
Steps 01 to 05: Topic -> Script -> Voice -> Visuals -> Captions -> one MP4.
"""
import json
import math
import os
import random
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import settings, sound, visuals, voice
from .stories import SCRIPT_PROMPT, SEASON, STORY_BANK, TOPIC_IDEAS

W, H, FPS = visuals.W, visuals.H, 24
ASSETS = os.path.join(os.path.dirname(__file__), "assets", "fonts")
FONT = os.path.join(ASSETS, "CrimsonText-Regular.ttf")
FONT_I = os.path.join(ASSETS, "CrimsonText-Italic.ttf")
CROSSFADE = 0.8
BEATS = ["hook", "world", "want", "pillow", "turn", "payoff", "cliff", "nudge"]


# ---------------- 01 Topic + 02 Script ----------------

def gemini_client():
    if not settings.GEMINI_API_KEY or settings.NO_AI:
        return None
    try:
        from google import genai
        return genai.Client(api_key=settings.GEMINI_API_KEY)
    except Exception as e:
        print(f"Gemini not available ({e}); using the hand-written season.")
        return None


def _validate(story):
    beats = [s.get("beat") for s in story["scenes"]]
    assert beats == BEATS, f"beats out of order: {beats}"
    assert story["scenes"][0]["line"], "no hook"
    for s in story["scenes"]:
        s["line"] = (s.get("line") or "").strip() if s["beat"] != "pillow" else ""
        if s.get("motif") not in visuals.MOTIFS:
            s["motif"] = "sun_hills"
    if story.get("palette") not in visuals.PALETTES:
        story["palette"] = "peach"
    if story.get("sound") not in ("rain", "night", "train", "afternoon", "evening"):
        story["sound"] = "evening"
    return story


def next_episode(client, topic=None):
    """Picks the next episode. Hand-written episodes are posted first; after
    that Gemini writes a new one that continues from the last cliffhanger."""
    made = settings.made_ids()
    episodes = settings.load_feed()["episodes"]
    if not topic:
        for st in STORY_BANK:
            if st["id"] not in made:
                return st
    if client is None:
        raise SystemExit("All hand-written episodes are posted. Add GEMINI_API_KEY to write new ones.")
    from google.genai import types
    last = episodes[-1] if episodes else None
    prompt = SCRIPT_PROMPT.format(
        season=json.dumps(SEASON, indent=1),
        previous_cliff=(last or {}).get("cliff", "This is the first episode."),
        topic=topic or random.choice(TOPIC_IDEAS),
        next_no=(last["episode"] + 1) if last else 1,
        motifs=json.dumps(list(visuals.MOTIFS)),
    )
    prompt += "\n\nHere are two finished episodes. Match this quality:\n" + json.dumps(STORY_BANK[:2], indent=1)
    for attempt in range(3):
        try:
            resp = client.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.9))
            return _validate(json.loads(resp.text))
        except Exception as e:
            print(f"  script attempt {attempt + 1} failed: {e}")
    raise SystemExit("Gemini could not write a valid episode. Try again.")


# ---------------- 05 Captions (drawing) ----------------

def _wrap(draw, text, font, width):
    lines, cur = [], ""
    for w in text.split():
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= width:
            cur = test
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def caption_masks(text):
    """One mask per number of words shown, for a word-by-word reveal."""
    font = ImageFont.truetype(FONT, 60)
    tmp = ImageDraw.Draw(Image.new("L", (W, H)))
    lines = _wrap(tmp, text, font, W - 130)
    words, y = [], 1035 - (len(lines) - 1) * 37
    for ln in lines:
        x = (W - tmp.textlength(ln, font=font)) / 2
        for w in ln.split():
            words.append((x, y, w))
            x += tmp.textlength(w + " ", font=font)
        y += 74
    masks = []
    for k in range(len(words) + 1):
        m = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(m)
        for x, yy, w in words[:k]:
            d.text((x, yy), w, font=font, fill=255)
        masks.append(np.asarray(m, np.float32) / 255)
    return masks


def frame_dressing(img, pal, label, has_text):
    """Pale lower band so captions read on any picture, plus the page header."""
    if has_text:
        ys = np.arange(H, dtype=np.float32)
        band = (np.clip((ys - 880) / 130, 0, 1) * 0.70)[:, None, None]
        col = np.array(visuals.hexrgb(pal[1])[:3][::-1], np.float32) * 255
        img = (img.astype(np.float32) * (1 - band) + col * band).astype(np.uint8)
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)).convert("RGBA")
    over = Image.new("RGBA", pil.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    ink = tuple(int(c * 255) for c in visuals.hexrgb(pal[5])[:3])
    f1, f2 = ImageFont.truetype(FONT_I, 34), ImageFont.truetype(FONT, 24)
    d.text((W / 2 - d.textlength("unscroll", font=f1) / 2, 64), "unscroll", font=f1, fill=ink + (200,))
    d.text((W / 2 - d.textlength(label, font=f2) / 2, 108), label, font=f2, fill=ink + (150,))
    return cv2.cvtColor(np.asarray(Image.alpha_composite(pil, over).convert("RGB")), cv2.COLOR_RGB2BGR)


# ---------------- 03 Voice + 04 Visuals + render ----------------

def make_video(story, client=None):
    os.makedirs(settings.VIDEO_DIR, exist_ok=True)
    pal = visuals.PALETTES[story["palette"]]
    ink = np.array(visuals.hexrgb(pal[5])[:3][::-1], np.float32) * 255
    rnd = random.Random(story["id"])
    label = f"EP {story['episode']:02d}  ·  {SEASON['name'].split(': ')[1].upper()}"

    scenes, engines = [], set()
    for i, s in enumerate(story["scenes"]):
        img = None
        if client and settings.AI_IMAGES and s.get("image_prompt"):
            img = visuals.ai_image(client, s["image_prompt"], story["palette"])
        if img is None:
            img = visuals.paint_scene(s["motif"], story["palette"], seed=rnd.randint(0, 9999))
        img = frame_dressing(img, pal, label, bool(s["line"]))
        audio, engine = voice.speak(s["line"], client)
        engines.add(engine)
        lead = 0.25 if i == 0 else 0.55  # the hook is spoken on the first frame
        talk = len(audio) / sound.SR if audio is not None else 0.42 * len(s["line"].split())
        dur = 4.2 if s["beat"] == "pillow" else lead + talk + 2.1  # room to breathe
        scenes.append({"img": img, "audio": audio, "lead": lead, "talk": talk, "dur": dur,
                       "masks": caption_masks(s["line"]) if s["line"] else None,
                       "drift": (rnd.uniform(-1, 1), rnd.uniform(-1, 1))})
        print(f"    {s['beat']:<7} {s['line']}")

    starts, t = [], 0.0
    for sc in scenes:
        starts.append(t)
        t += sc["dur"] - CROSSFADE
    total = t + CROSSFADE

    # audio: music bed + voice, bed dips under the voice
    bed = sound.soundscape(story["sound"], total, seed=story["episode"])
    clips = [(starts[i] + sc["lead"], sc["audio"]) for i, sc in enumerate(scenes) if sc["audio"] is not None]
    wav = os.path.join(settings.VIDEO_DIR, story["id"] + ".wav")
    sound.save_wav(wav, sound.mix_voice(bed, clips))

    mp4 = os.path.join(settings.VIDEO_DIR, story["id"] + ".mp4")
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", mp4],
        stdin=subprocess.PIPE)

    grain = [np.random.default_rng(k).integers(0, 8, (H, W, 3), dtype=np.uint8) for k in range(4)]
    motes = [[rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(2, 5), rnd.uniform(0, 6.28)] for _ in range(24)]

    def scene_frame(i, tt):
        sc, local = scenes[i], tt - starts[i]
        p = max(0.0, min(1.0, local / sc["dur"]))
        z = 1.02 + 0.06 * p + 0.006 * math.sin(2 * math.pi * tt / 10)  # slow push-in + 10 s "breath"
        dx, dy = sc["drift"]
        M = np.float32([[z, 0, (1 - z) * W / 2 + dx * 16 * p], [0, z, (1 - z) * H / 2 + dy * 16 * p]])
        return cv2.warpAffine(sc["img"], M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def add_caption(f, i, tt, alpha):
        sc, local = scenes[i], tt - starts[i]
        if sc["masks"] and alpha > 0:
            n = len(sc["masks"]) - 1
            shown = (local - sc["lead"]) / max(sc["talk"] * 0.92, 0.1) * n + 1  # words follow the voice
            k = int(max(0, min(n, math.floor(shown))))
            frac = max(0.0, min(1.0, shown - k))
            m = sc["masks"][k] if k == n else sc["masks"][k] * (1 - frac) + sc["masks"][k + 1] * frac
            roi = slice(860, 1260)
            mm = m[roi, :, None] * 0.96 * alpha
            f[roi] = (f[roi].astype(np.float32) * (1 - mm) + ink * mm).astype(np.uint8)
        return f

    for fi in range(int(total * FPS)):
        tt = fi / FPS
        i = max(j for j in range(len(scenes)) if starts[j] <= tt)
        frame = scene_frame(i, tt)
        if i > 0 and tt - starts[i] < CROSSFADE:
            a = (tt - starts[i]) / CROSSFADE
            frame = cv2.addWeighted(scene_frame(i - 1, tt), 1 - a, frame, a, 0)
            frame = add_caption(frame, i - 1, tt, max(0.0, 1 - 2.5 * a))  # old words leave first
        frame = add_caption(frame, i, tt, 1.0)
        for mo in motes:  # rain, fireflies or floating dust
            if story["sound"] == "rain":
                mo[1] = (mo[1] + 22) % H
                cv2.line(frame, (int(mo[0]), int(mo[1])), (int(mo[0] - 3), int(mo[1] + 26)), (255, 255, 255), 1, cv2.LINE_AA)
            else:
                mo[1] = (mo[1] - 0.6) % H
                mo[0] = (mo[0] + 0.3 * math.sin(tt + mo[3])) % W
                glow = 0.5 + 0.5 * math.sin(tt * 1.3 + mo[3])
                col = (160, 245, 255) if story["sound"] == "night" else (255, 255, 255)
                cv2.circle(frame, (int(mo[0]), int(mo[1])), max(1, int(mo[2] * (0.6 + 0.4 * glow))), col, -1, cv2.LINE_AA)
        frame = cv2.add(frame, grain[fi % 4])
        ff.stdin.write(frame.tobytes())
        if fi == int(1.6 * FPS):
            cv2.imwrite(os.path.join(settings.VIDEO_DIR, story["id"] + ".jpg"), frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    ff.stdin.close()
    ff.wait()
    os.remove(wav)
    engines.discard(None)
    return {
        "id": story["id"], "episode": story["episode"], "title": story["title"],
        "video": f"videos/{story['id']}.mp4", "poster": f"videos/{story['id']}.jpg",
        "caption": story.get("caption", ""), "seconds": round(total, 1), "palette": story["palette"],
        "hook": story["scenes"][0]["line"],
        "cliff": next(s["line"] for s in story["scenes"] if s["beat"] == "cliff"),
        "voice": ", ".join(sorted(engines)) or "none",
    }
