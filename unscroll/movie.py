"""
Movie mode: skits staged like a short film.

Every line of the script is a SHOT with a location, character blocking
(walk / sneak / run / jump), a camera move and VFX. The renderer handles:
- walk cycles, entrances and exits, jumps, props that change hands
- camera push-ins, pans and close-ups with easing
- VFX: light rays, slow motion with motion trails, widescreen bars,
  freeze-frame name cards, impact flash + camera shake, red flash entrance,
  whip-pan blur between locations, speed lines, glowing eyes
- a film finish on every frame: teal-and-orange grade, vignette, grain
"""
import math
import os
import random
import subprocess

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import settings, sound, visuals, voice
from .skit import (CAST, FONT, FONT_I, _c, background, caption_layer, draw_caricature,
                   music, sfx)

W, H, FPS = 720, 1280, 30
GROUND = 1010
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
if not os.path.exists(FONT_BOLD):
    FONT_BOLD = FONT

# ---------------- the film: The Last Samosa ----------------
# cast: name -> (x_start, x_end, mode)   mode: stand | walk | sneak | run
FILMS = [{
    "id": "film01-the-last-samosa", "title": "The Last Samosa", "genre": "action",
    "caption": "Four heroes. One samosa. Zero chance. A fictional comedy microdrama. #unscroll #comedy #desi",
    "shots": [
        {"who": "Narrator", "text": "One samosa. Four hungry people. Only one will survive.", "sfx": "dun",
         "loc": "kitchen", "cam": [(1.0, 360, 700), (1.55, 430, 760)], "props": {"samosa": "counter"}},
        {"who": "Chintu", "text": "I saw it first. Finders keepers. That is the law of this street.", "sfx": "whoosh", "mood": "proud",
         "loc": "street", "cast": {"Chintu": (-120, 200, "walk")}, "cam": [(1.25, 260, 800), (1.2, 230, 800)],
         "title": ("CHINTU", "THE STOMACH")},
        {"who": "Meera", "text": "There is no such law. I keep the list of laws.", "sfx": "none", "mood": "angry",
         "loc": "street", "cast": {"Chintu": (200, 200, "stand"), "Meera": (860, 390, "walk")},
         "cam": [(1.15, 400, 800), (1.2, 380, 800)], "title": ("MEERA", "THE RULEBOOK")},
        {"who": "Rafi", "text": "I brought the green chutney. Chutney gets half.", "sfx": "none", "mood": "sneaky",
         "loc": "street", "cast": {"Chintu": (200, 200, "stand"), "Meera": (390, 390, "stand"), "Rafi": (900, 590, "walk")},
         "cam": [(1.15, 520, 800), (1.1, 470, 800)], "title": ("RAFI", "THE CHUTNEY GUY")},
        {"who": "Narrator", "text": "Alliances were formed. Alliances were broken. Mostly by Chintu.", "sfx": "slide",
         "loc": "street", "cast": {"Chintu": (200, 200, "stand"), "Meera": (390, 390, "stand"), "Rafi": (590, 590, "stand")},
         "cam": [(1.0, 360, 760), (1.08, 360, 780)], "mood": "sneaky"},
        {"who": "Chintu", "text": "Rafi, do slow motion with me. Heroes walk in slow motion.", "sfx": "none", "mood": "proud",
         "loc": "street", "cast": {"Chintu": (60, 250, "walk"), "Meera": (250, 430, "walk"), "Rafi": (440, 620, "walk")},
         "cam": [(1.05, 330, 860), (1.2, 380, 900)], "slowmo": True, "letterbox": True},
        {"who": "Rafi", "text": "We are walking to a kitchen, Chintu.", "sfx": "rimshot", "mood": "happy",
         "loc": "street", "cast": {"Chintu": (250, 330, "walk"), "Meera": (430, 510, "walk"), "Rafi": (620, 700, "walk")},
         "cam": [(1.3, 640, 800), (1.3, 660, 800)], "slowmo": True, "letterbox": True},
        {"who": "Narrator", "text": "Operation Samosa. Phase one. Total silence.", "sfx": "none", "mood": "sneaky",
         "loc": "kitchen", "cast": {"Rafi": (-380, 60, "sneak"), "Meera": (-250, 200, "sneak"), "Chintu": (-120, 340, "sneak")},
         "cam": [(1.0, 360, 760), (1.0, 360, 760)], "props": {"samosa": "counter"}},
        {"who": "Chintu", "text": "Got it! Hero moment!", "sfx": "boing", "mood": "proud", "impact": 0.25,
         "loc": "kitchen", "cast": {"Rafi": (60, 60, "stand"), "Meera": (200, 200, "stand"), "Chintu": (340, 400, "jump")},
         "cam": [(1.25, 400, 760), (1.35, 400, 760)], "props": {"samosa": "counter>Chintu"}, "flash": True, "letterbox": True},
        {"who": "Paati", "text": "Who. Touched. My. Samosa.", "sfx": "scratch", "mood": "angry", "impact": 0.02,
         "loc": "kitchen", "cast": {"Rafi": (60, 60, "stand"), "Meera": (200, 200, "stand"), "Chintu": (400, 400, "stand"),
                                    "Paati": (880, 600, "walk")},
         "cam": [(1.1, 560, 760), (1.5, 600, 700)], "props": {"samosa": "Chintu"}, "redflash": True},
        {"who": "Meera", "text": "Your samosa?", "sfx": "gasp", "mood": "shock",
         "loc": "kitchen", "cast": {"Rafi": (60, 60, "stand"), "Meera": (200, 200, "stand"), "Chintu": (400, 400, "stand"),
                                    "Paati": (600, 600, "stand")},
         "cam": [(1.6, 200, 720), (1.65, 200, 720)], "props": {"samosa": "Chintu"}},
        {"who": "Paati", "text": "I made it. I hid it. I was saving it for the dog.", "sfx": "trombone", "mood": "proud",
         "loc": "kitchen", "cast": {"Rafi": (60, 60, "stand"), "Meera": (200, 200, "stand"), "Chintu": (400, 400, "stand"),
                                    "Paati": (600, 600, "stand")},
         "cam": [(1.0, 360, 760), (1.08, 420, 760)], "props": {"samosa": "Chintu"}},
        {"who": "Chintu", "text": "The dog? The dog has been winning this whole summer!", "sfx": "boing", "mood": "shock",
         "impact": 0.3, "dog": True,
         "loc": "kitchen", "cast": {"Rafi": (60, 60, "stand"), "Meera": (200, 200, "stand"), "Chintu": (400, 400, "stand"),
                                    "Paati": (600, 600, "stand")},
         "cam": [(1.0, 360, 760), (1.0, 360, 760)], "props": {"samosa": "Chintu>dog"}, "flash": True},
        {"who": "Narrator", "text": "And the dog was not working alone.", "sfx": "dun", "mood": "sneaky",
         "loc": "kitchen", "cast": {"Rafi": (60, 60, "stand"), "Meera": (200, 200, "stand"), "Chintu": (400, 400, "stand"),
                                    "Paati": (600, 600, "stand")},
         "cam": [(1.0, 360, 700), (2.3, 180, 430)], "cat": True},
        {"who": "Narrator", "text": "Episode three tomorrow. Now go share a snack with someone real.", "sfx": "pop", "mood": "happy",
         "loc": "kitchen", "cast": {"Rafi": (60, 60, "stand"), "Meera": (200, 200, "stand"), "Chintu": (400, 400, "stand"),
                                    "Paati": (600, 600, "stand")},
         "cam": [(1.0, 360, 740), (1.0, 360, 740)], "end": True},
    ],
}]


# ---------------- sets ----------------

def kitchen_bg():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgba(0, *_c("#F3D9B8")); g.add_color_stop_rgba(1, *_c("#E9C49B"))
    cr.set_source(g); cr.paint()
    # window with evening light
    cr.set_source_rgba(*_c("#FBE7C2")); cr.rectangle(60, 300, 240, 260); cr.fill()
    g2 = cairo.LinearGradient(0, 300, 0, 560)
    g2.add_color_stop_rgba(0, *_c("#F59E6B")); g2.add_color_stop_rgba(1, *_c("#FFD79A"))
    cr.set_source(g2); cr.rectangle(76, 316, 208, 228); cr.fill()
    cr.set_source_rgba(*_c("#7A4B3A")); cr.set_line_width(10)
    cr.rectangle(60, 300, 240, 260); cr.stroke()
    cr.move_to(180, 300); cr.line_to(180, 560); cr.move_to(60, 430); cr.line_to(300, 430); cr.stroke()
    # tiles
    cr.set_source_rgba(1, 1, 1, .25); cr.set_line_width(2)
    for y in range(600, 830, 40):
        cr.move_to(0, y); cr.line_to(W, y)
    for x in range(0, W, 40):
        cr.move_to(x, 600); cr.line_to(x, 830)
    cr.stroke()
    # shelves with steel dabbas
    cr.set_source_rgba(*_c("#8A5A44")); cr.rectangle(360, 360, 330, 16); cr.rectangle(360, 500, 330, 16); cr.fill()
    rnd = random.Random(4)
    for sy in (360, 500):
        x = 380
        while x < 660:
            w_ = rnd.randint(40, 60); h_ = rnd.randint(50, 80)
            cr.set_source_rgba(*_c("#C9CDD2")); cr.rectangle(x, sy - h_, w_, h_); cr.fill()
            cr.set_source_rgba(1, 1, 1, .5); cr.rectangle(x + 6, sy - h_ + 6, 6, h_ - 12); cr.fill()
            x += w_ + 12
    # door on the right
    cr.set_source_rgba(*_c("#9B6A4E")); cr.rectangle(600, 560, 120, 450); cr.fill()
    # counter
    cr.set_source_rgba(*_c("#7E9E8A")); cr.rectangle(0, 830, 600, 180); cr.fill()
    cr.set_source_rgba(*_c("#5F7D6A")); cr.rectangle(0, 815, 610, 22); cr.fill()
    # stove + pot
    cr.set_source_rgba(*_c("#3E3A39")); cr.rectangle(70, 790, 150, 26); cr.fill()
    cr.set_source_rgba(*_c("#B7BCC2")); visuals._round_rect(cr, 95, 720, 100, 72, 12); cr.fill()
    # plate
    cr.set_source_rgba(1, 1, 1, 1); cr.save(); cr.translate(430, 812); cr.scale(1, .25); cr.arc(0, 0, 60, 0, 6.3); cr.restore(); cr.fill()
    cr.set_source_rgba(*_c("#8F6A50")); cr.rectangle(0, 1010, W, H - 1010); cr.fill()
    surf.flush()
    img = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    # volumetric light rays from the window
    rays = np.zeros((H, W), np.float32)
    pts = np.array([[80, 320], [290, 320], [560, 1010], [140, 1010]], np.int32)
    cv2.fillPoly(rays, [pts], 1.0)
    rays = cv2.GaussianBlur(cv2.resize(rays, (W // 4, H // 4)), (0, 0), 8)
    rays = cv2.resize(rays, (W, H))[..., None] * 0.28
    warm = np.array([150, 220, 255], np.float32)
    img[:, :, :3] = np.clip(img[:, :, :3] * (1 - rays) + warm * rays + 10 * rays, 0, 255).astype(np.uint8)
    return img


def street_bg():
    return background("day_lane", "butter")


# ---------------- props and extras ----------------

def draw_samosa(cr, x, y, s=1.0, t=0.0):
    cr.save(); cr.translate(x, y); cr.scale(s, s)
    cr.move_to(-34, 18); cr.line_to(0, -36); cr.line_to(34, 18); cr.close_path()
    g = cairo.LinearGradient(0, -36, 0, 18)
    g.add_color_stop_rgba(0, *_c("#F6C66B")); g.add_color_stop_rgba(1, *_c("#D9893A"))
    cr.set_source(g); cr.fill_preserve()
    cr.set_source_rgba(.35, .2, .1, 1); cr.set_line_width(4); cr.stroke()
    cr.set_source_rgba(1, 1, 1, .35); cr.set_line_width(3)
    for k in (-14, 0, 14):  # steam
        cr.move_to(k, -44); cr.curve_to(k - 8, -58 - 6 * math.sin(t * 4 + k), k + 8, -70, k, -84); cr.stroke()
    cr.restore()


def draw_dog(cr, x, y, t):
    cr.save(); cr.translate(x, y)
    ol = (.17, .12, .11, 1)
    for i, ph in enumerate((0, math.pi, math.pi / 2, 3 * math.pi / 2)):  # legs galloping
        lx = -55 + i * 34
        a = math.sin(t * 22 + ph) * 0.7
        cr.move_to(lx, -40); cr.line_to(lx + 34 * math.sin(a), -40 + 40 * math.cos(a))
        cr.set_source_rgba(*ol); cr.set_line_width(16); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.stroke()
    cr.save(); cr.translate(0, -70); cr.scale(1, .5); cr.arc(0, 0, 80, 0, 6.3); cr.restore()
    cr.set_source_rgba(*_c("#B07A4F")); cr.fill_preserve(); cr.set_source_rgba(*ol); cr.set_line_width(5); cr.stroke()
    cr.move_to(-78, -78); cr.line_to(-120, -110 + 15 * math.sin(t * 30)); cr.set_line_width(10); cr.stroke()  # tail
    cr.arc(85, -110, 40, 0, 6.3); cr.set_source_rgba(*_c("#B07A4F")); cr.fill_preserve()
    cr.set_source_rgba(*ol); cr.stroke()
    cr.save(); cr.translate(72, -140); cr.rotate(-.6); cr.scale(.5, 1); cr.arc(0, 0, 26, 0, 6.3); cr.restore()
    cr.set_source_rgba(*_c("#6E4A30")); cr.fill()
    cr.set_source_rgba(*ol); cr.arc(98, -118, 6, 0, 6.3); cr.fill(); cr.arc(124, -104, 8, 0, 6.3); cr.fill()
    cr.restore()


def name_card(name, sub):
    img = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 40, W, 220), fill=(20, 14, 12, 200))
    f1 = ImageFont.truetype(FONT_BOLD, 92)
    f2 = ImageFont.truetype(FONT_I, 40)
    d.text((48, 52), name, font=f1, fill=(255, 214, 120, 255))
    d.text((52, 160), sub, font=f2, fill=(255, 255, 255, 235))
    d.rectangle((48, 150, 48 + d.textlength(name, font=f1), 154), fill=(255, 214, 120, 255))
    return np.asarray(img)


# ---------------- film finish ----------------

def make_grade():
    x = np.arange(256, dtype=np.float32) / 255
    b = np.clip(x + 0.06 * (1 - x) ** 2 - 0.05 * x ** 2, 0, 1)   # teal shadows, less blue highlights
    g = np.clip(x + 0.01 * np.sin(np.pi * x), 0, 1)
    r = np.clip(x + 0.07 * x ** 2 * (1 - x) * 3, 0, 1)            # warm highlights
    s = lambda c: (np.clip((c - .5) * 1.08 + .5, 0, 1) * 255).astype(np.uint8)  # a touch more contrast
    return [s(b), s(g), s(r)]


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


# ---------------- render ----------------

def make_film(film, client=None):
    os.makedirs(settings.VIDEO_DIR, exist_ok=True)
    sets = {"kitchen": kitchen_bg(), "street": street_bg()}
    grade = make_grade()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = (1 - 0.45 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2)).clip(0.45, 1)
    vig = (vig * 255).astype(np.uint8)
    vig3 = cv2.merge([vig, vig, vig])
    grain = [np.random.default_rng(k).integers(0, 10, (H, W, 3), dtype=np.uint8) for k in range(4)]
    pal = visuals.PALETTES["butter"]

    # voices + timing
    shots, t = [], 0.3
    for sh in film["shots"]:
        who = sh["who"]
        audio = None
        if client is not None:
            gv = {"Chintu": "Puck", "Meera": "Leda", "Paati": "Gacrux", "Rafi": "Achird", "Narrator": "Charon"}[who]
            audio, _ = voice.speak(sh["text"], client, gv)
        if audio is None and os.path.exists(settings.KOKORO_MODEL):
            if voice._kokoro is None:
                voice._local("warm up")
            a, _sr = voice._kokoro.create(sh["text"], voice=CAST[who][3], speed=CAST[who][4], lang="en-us")
            audio = a.astype(np.float32)
        vdur = len(audio) / sound.SR if audio is not None else 0.4 * len(sh["text"].split())
        fx = sfx(sh.get("sfx", "none"))
        fxl = len(fx) / sound.SR if fx is not None else 0
        lead = 0.35 if not sh.get("title") else 0.9
        dur = lead + vdur + 0.45 + fxl * 0.7
        if sh.get("slowmo"):
            dur += 0.6
        shots.append({**sh, "start": t, "dur": dur, "lead": lead, "vdur": vdur, "audio": audio, "fx": fx,
                      "cap": caption_layer(who, sh["text"], pal),
                      "card": name_card(*sh["title"]) if sh.get("title") else None})
        print(f"    {who:<9} {sh['text']}")
        t += dur
    total = t + 0.6

    # audio: music + voices + sfx (sfx on the impact, or after the line)
    bed = music("action", total) * 0.85
    vt, fxt, duck = np.zeros_like(bed), np.zeros_like(bed), np.ones_like(bed)
    for sh in shots:
        k = int((sh["start"] + sh["lead"]) * sound.SR)
        if sh["audio"] is not None:
            a = sh["audio"][: len(bed) - k]
            vt[k:k + len(a)] += a
            duck[k:k + len(a)] = 0.4
        if sh["fx"] is not None:
            at = sh["start"] + sh["dur"] * sh["impact"] if "impact" in sh else sh["start"] + sh["lead"] + sh["vdur"] + 0.08
            kk = int(at * sound.SR)
            f = sh["fx"][: len(bed) - kk]
            fxt[kk:kk + len(f)] += f
    duck = np.convolve(duck, np.ones(2400) / 2400, mode="same")
    wav = os.path.join(settings.VIDEO_DIR, film["id"] + ".wav")
    sound.save_wav(wav, bed * duck + vt + fxt * 1.1)

    hop = sound.SR // FPS
    env = np.zeros(int(total * FPS) + 2)
    owner = [None] * len(env)
    for sh in shots:
        if sh["audio"] is None:
            continue
        a = np.abs(sh["audio"])
        f0 = int((sh["start"] + sh["lead"]) * FPS)
        for i in range(len(a) // hop):
            if f0 + i < len(env):
                env[f0 + i] = min(1.0, a[i * hop:(i + 1) * hop].mean() * 9)
                owner[f0 + i] = sh["who"]

    mp4 = os.path.join(settings.VIDEO_DIR, film["id"] + ".mp4")
    tmp = mp4[:-4] + ".tmp.mp4"
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", tmp],
        stdin=subprocess.PIPE)
    rnd = random.Random(2)
    blinks = {n: sorted(rnd.uniform(0, total) for _ in range(int(total / 3))) for n in CAST}
    prev = None
    n_frames = int(total * FPS)
    for fi in range(n_frames):
        tt = fi / FPS
        si = max(i for i, s in enumerate(shots) if s["start"] <= tt) if tt >= shots[0]["start"] else 0
        sh = shots[si]
        u = (tt - sh["start"]) / sh["dur"]
        imp = sh.get("impact")
        after_imp = imp is not None and u >= imp
        bg = sets[sh["loc"]]
        buf = bytearray(bg.tobytes())
        surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, W, H)
        cr = cairo.Context(surf)

        # props on the set
        holder = (sh.get("props") or {}).get("samosa")
        if holder and ">" in holder:
            a, b = holder.split(">")
            holder = b if after_imp else a
        if holder == "counter":
            draw_samosa(cr, 430, 795, 1.0, tt)

        # characters with blocking
        move_u = ease(u / 0.7) if not sh.get("slowmo") else ease(u)
        positions = {}
        for name, (x0, x1, mode) in (sh.get("cast") or {}).items():
            x = x0 + (x1 - x0) * move_u
            moving = mode in ("walk", "sneak", "run") and abs(x1 - x0) > 1 and move_u < 0.999
            speed = 3.2 if sh.get("slowmo") else (6 if mode == "sneak" else 9)
            walk = tt * speed + hash(name) % 7 if moving else None
            ground = GROUND
            if mode == "jump":
                ground -= max(0, math.sin(math.pi * min(1, u / 0.4))) * 150
            if mode == "sneak":
                ground += 0
            talk = env[fi] if owner[fi] == name else 0.0
            mood = sh.get("mood", "happy") if name == sh["who"] else ("shock" if sh.get("dog") and after_imp else "happy")
            blink = any(0 <= tt - b < 0.12 for b in blinks[name])
            cr.save()
            if x1 < x0 and moving:  # face the way they walk
                cr.translate(x, 0); cr.scale(-1, 1); cr.translate(-x, 0)
            if mode == "sneak" and moving:  # tiptoe crouch
                cr.translate(x, ground); cr.scale(1, 0.9); cr.translate(-x, -ground)
            draw_caricature(cr, name, x, ground, 1.0, talk, mood, tt, blink, False, walk=walk)
            cr.restore()
            positions[name] = (x, ground)
        if holder in positions:
            hx, hy = positions[holder]
            draw_samosa(cr, hx + 78, hy - 175, 0.85, tt)  # in his hand

        # the dog sprint
        if sh.get("dog"):
            du = (u - 0.1) / 0.55
            if 0 <= du <= 1:
                dx = -220 + 1150 * du
                draw_dog(cr, dx, GROUND + 5, tt)
                if after_imp:
                    draw_samosa(cr, dx + 150, GROUND - 120, 0.8, tt)
                cr.set_source_rgba(1, 1, 1, .7); cr.set_line_width(4)  # speed lines
                for k in range(6):
                    ly = GROUND - 40 - k * 25
                    cr.move_to(dx - 140 - k * 20, ly); cr.line_to(dx - 320 - k * 30, ly); cr.stroke()
        # glowing eyes in the window
        if sh.get("cat"):
            glow = 0.6 + 0.4 * math.sin(tt * 3)
            for ex in (160, 205):
                visuals._glow(cr, ex, 470, 40, "#FFF27A", 0.5 * glow)
                cr.set_source_rgba(1, .95, .4, glow); cr.save(); cr.translate(ex, 470); cr.scale(1, .55)
                cr.arc(0, 0, 14, 0, 6.3); cr.restore(); cr.fill()
                cr.set_source_rgba(0, 0, 0, 1); cr.rectangle(ex - 2, 463, 4, 14); cr.fill()
        surf.flush()
        frame = np.ndarray((H, W, 4), np.uint8, buf)[:, :, :3].copy()

        # camera move (+ shake on impact)
        (z0, cx0, cy0), (z1, cx1, cy1) = sh["cam"]
        cu = ease(u)
        z, cx, cy = z0 + (z1 - z0) * cu, cx0 + (cx1 - cx0) * cu, cy0 + (cy1 - cy0) * cu
        shake = 0.0
        if imp is not None and 0 <= u - imp < 0.12:
            k = (u - imp) / 0.12
            shake = math.sin(k * 40) * 16 * (1 - k)
        if sh.get("redflash") and u < 0.15:
            z *= 1 + 0.15 * (1 - u / 0.15)
        M = np.float32([[z, 0, W / 2 - cx * z + shake], [0, z, H / 2 - cy * z + shake * .5]])
        frame = cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        # VFX
        if sh.get("slowmo") and prev is not None:
            frame = cv2.addWeighted(frame, 0.55, prev, 0.45, 0)  # motion trails
        if si > 0 and shots[si - 1]["loc"] != sh["loc"] and tt - sh["start"] < 0.2:
            frame = cv2.blur(frame, (71, 1))  # whip pan between locations
        if sh.get("card") is not None and 0.05 < u < 0.75:
            gray = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            frame = cv2.addWeighted(frame, 0.45, gray, 0.55, 0)  # freeze-frame look
            slide = ease((u - 0.05) / 0.12)
            card = sh["card"]
            off = int((1 - slide) * -W)
            y0 = 180
            src = card[:, max(0, -off):W - max(0, off)]
            dst_x = max(0, off)
            region = frame[y0:y0 + card.shape[0], dst_x:dst_x + src.shape[1]]
            al = src[:, :, 3:4].astype(np.float32) / 255
            region[:] = (region * (1 - al) + src[:, :, 2::-1] * al).astype(np.uint8)
        if (sh.get("flash") and imp is not None and 0 <= u - imp < 0.08):
            frame = cv2.addWeighted(frame, 0.3, np.full_like(frame, 255), 0.7, 0)
        if sh.get("redflash") and u < 0.12:
            red = np.zeros_like(frame); red[:, :, 2] = 230; red[:, :, 1] = 40
            frame = cv2.addWeighted(frame, 0.55, red, 0.45, 0)
        prev = frame.copy()

        # film finish
        frame = cv2.merge([cv2.LUT(c, lut) for c, lut in zip(cv2.split(frame), grade)])
        frame = cv2.multiply(frame, vig3, scale=1 / 255)
        frame = cv2.add(frame, grain[fi % 4])
        if sh.get("letterbox"):
            frame[:120] = 0
            frame[H - 120:] = 0

        # captions (after the voice starts)
        a = min(1.0, max(0.0, (tt - sh["start"] - sh["lead"] + 0.2) / 0.2))
        if a > 0:
            cap = sh["cap"]
            roi = slice(900, H)
            al = cap[roi, :, 3:4].astype(np.float32) / 255 * a
            frame[roi] = (frame[roi] * (1 - al) + cap[roi, :, 2::-1] * al).astype(np.uint8)
        # brand mark
        if fi == 0:
            pass
        cv2.putText(frame, "unscroll", (W // 2 - 62, 70 if not sh.get("letterbox") else 100),
                    cv2.FONT_HERSHEY_COMPLEX_SMALL, 1.3, (255, 255, 255), 1, cv2.LINE_AA)
        if fi < 8 or fi > n_frames - 15:
            k = min(fi / 8, (n_frames - fi) / 15)
            frame = (frame * max(0, min(1, k))).astype(np.uint8)
        ff.stdin.write(frame.tobytes())
        if fi == int(shots[1]["start"] * FPS + 1.4 * FPS):
            cv2.imwrite(os.path.join(settings.VIDEO_DIR, film["id"] + ".jpg"), frame, [cv2.IMWRITE_JPEG_QUALITY, 88])
    ff.stdin.close()
    if ff.wait() == 0:
        os.replace(tmp, mp4)
    os.remove(wav)
    feed = settings.load_feed()["episodes"]
    return {"id": film["id"], "format": "film", "episode": max([e["episode"] for e in feed] + [0]) + 1,
            "title": film["title"], "video": f"videos/{film['id']}.mp4", "poster": f"videos/{film['id']}.jpg",
            "caption": film["caption"], "seconds": round(total, 1), "palette": "butter",
            "hook": film["shots"][0]["text"], "cliff": film["shots"][-2]["text"], "voice": "per-character"}


FILM_PROMPT = """You are the writer-director of "Unscroll", animated comedy short films about
growing up in Bengaluru in 1998, before smartphones. Original characters only:
Chintu (7, the clown, always hungry), Meera (10, the straight man), Paati
(grandmother, secretly the funniest), Rafi (11, shy new boy), plus a "Narrator"
who sounds like a Hollywood trailer.

Write the next film as a parody of a {genre} movie. It continues from: "{previous}".
Structure: trailer-voice hook in 2 seconds -> each hero gets a name-card entrance
-> a plan -> a set piece with movement -> a twist -> punchline -> cliffhanger ->
"Episode N tomorrow." with a funny nudge to look up from the phone.
Use the rule of three and one callback. 12-15 shots, lines under 16 words.

Each shot is one line. Stage it. Sets: "kitchen" (counter at x 0-600, door at x 600+,
window top-left) or "street". Screen is 720 wide, characters stand at x 40-680.
Return ONLY JSON:
{{"id": "filmNN-kebab-title", "title": "...", "genre": "{genre}",
 "caption": "1-2 funny sentences + 'A fictional comedy microdrama.' + 3 hashtags",
 "shots": [{{"who": "Narrator|Chintu|Meera|Paati|Rafi", "text": "...",
   "mood": "happy|sneaky|shock|angry|proud|sleepy",
   "sfx": "none|dun|boing|bonk|whoosh|rimshot|gasp|scratch|trombone|slide|pop",
   "loc": "kitchen|street",
   "cast": {{"Name": [x_start, x_end, "stand|walk|sneak|jump"]}},
   "cam": [[zoom_start, center_x, center_y], [zoom_end, center_x, center_y]],
   "title": ["NAME", "NICKNAME"] (optional, for entrances),
   "slowmo": false, "letterbox": false, "flash": false, "impact": 0.25 (optional),
   "props": {{"samosa": "counter|Name|counter>Name"}} (optional, any snack)}}]}}
Zoom 1.0-2.0, center_y 650-850.
"""


def write_film(client, genre, previous):
    """Gemini writes and stages a new film in the same shot format."""
    import json as _json
    from google.genai import types
    for attempt in range(3):
        try:
            r = client.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL,
                contents=FILM_PROMPT.format(genre=genre, previous=previous)
                + "\n\nExample of a finished film:\n" + _json.dumps(FILMS[0]),
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=1.0))
            f = _json.loads(r.text)
            for sh in f["shots"]:
                assert sh["who"] in CAST and sh["text"]
                sh["loc"] = sh.get("loc") if sh.get("loc") in ("kitchen", "street") else "kitchen"
                sh["cast"] = {n: tuple(v) for n, v in (sh.get("cast") or {}).items() if n in CAST and n != "Narrator"}
                sh["cam"] = [tuple(c) for c in sh.get("cam") or [(1.0, 360, 760), (1.05, 360, 760)]]
                if sh.get("title"):
                    sh["title"] = tuple(sh["title"])
            return f
        except Exception as e:
            print(f"  film attempt {attempt + 1} failed: {e}")
    raise SystemExit("Gemini could not write a valid film.")
