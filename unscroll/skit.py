"""
Comedy skits: animated cartoon episodes with our own cast.

Same pipeline, one command: topic -> script (Gemini, or the hand-written
skits) -> a different voice per character -> animated cartoon characters
whose mouths move with their voice -> speaker captions -> posted.

Every skit is a genre parody ("what if our street was a spy thriller / a
haunted-house comedy / a cricket final / exam week") using ONLY our original
characters. Comedy rules used in every script:
- Rule of three: two normal beats, the third one breaks the pattern.
- Straight man vs funny man: Meera plays it straight, Chintu is the clown.
- Callback: the last joke points back to the first line.
- Button: a punchline, then a cliffhanger, then the look-up nudge.
"""
import json
import math
import os
import random
import subprocess

import cairocffi as cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import settings, sound, visuals, voice

W, H, FPS = 720, 1280, 30
FONT = os.path.join(os.path.dirname(__file__), "assets", "fonts", "CrimsonText-Regular.ttf")
FONT_I = os.path.join(os.path.dirname(__file__), "assets", "fonts", "CrimsonText-Italic.ttf")

CAST = {
    #            skin       hair       shirt      voice          speed  height
    "Chintu":   ("#E8B48F", "#2E2522", "#F2A65A", "am_puck",      1.08, 0.78),
    "Meera":    ("#D9A27C", "#2B201C", "#8FCFB5", "af_heart",     0.98, 0.92),
    "Paati":    ("#CF9A78", "#C9C3BE", "#B55D6E", "bf_isabella",  0.88, 0.86),
    "Rafi":     ("#C68E6A", "#231B18", "#7DA7D9", "bm_lewis",     1.0,  0.98),
    "Narrator": (None, None, None, "am_onyx", 0.86, 0),
}
GENRES = {
    "spy": {"palette": "lavender", "music": "spy", "bg": "night_lane"},
    "haunted": {"palette": "mint", "music": "haunted", "bg": "terrace"},
    "cricket": {"palette": "butter", "music": "cricket", "bg": "day_lane"},
    "exam": {"palette": "peach", "music": "spy", "bg": "day_lane"},
    "action": {"palette": "peach", "music": "action", "bg": "poster"},
}
STYLE = os.environ.get("SKIT_STYLE", "caricature")  # "caricature" (default) or "simple"

SKIT_PROMPT = """Write a 45-60 second animated comedy skit for "Unscroll", a page of
funny microdramas set on one street in Bengaluru in 1998, before smartphones.
Use ONLY these original characters (never real people or film characters):
Chintu (7, loud, always hungry, the clown), Meera (10, his sister, the straight
man, keeps lists), Paati (grandmother, sharp, secretly the funniest), Rafi
(11, the shy new boy next door). A "Narrator" speaks like a movie trailer.

Genre parody for this skit: {genre} (spy, haunted, cricket, exam or action movie). Previous skit ended on: "{previous}".
Rules: line 1 is the Narrator's hook, under 12 words, opening a question.
Use the rule of three, a straight man vs clown, and a callback to line 1.
End with: a punchline, then a Narrator cliffhanger, then a Narrator line
"Episode N tomorrow." + a short funny nudge to look up from the phone.
12-15 lines, each under 18 words, Indian English, family friendly, never mean.

Return ONLY JSON:
{{"id": "skit-kebab-title", "title": "2-4 words", "genre": "{genre}",
  "lines": [{{"who": "Narrator|Chintu|Meera|Paati|Rafi", "text": "...",
             "mood": "happy|sneaky|shock|angry|proud|sleepy",
             "sfx": "none|dun|boing|bonk|whoosh|rimshot|gasp|scratch|trombone|slide|pop"}}],
  "caption": "1-2 funny sentences + 'A fictional comedy microdrama.' + 3 hashtags"}}
"""

SKITS = [
    {
        "id": "skit01-operation-mango", "title": "Operation Mango", "genre": "spy",
        "lines": [
            {"who": "Narrator", "text": "Malleswaram, 1998. Someone is stealing Paati's mangoes.", "mood": "sneaky", "sfx": "dun"},
            {"who": "Paati", "text": "Twelve mangoes yesterday. Eleven today. I count everything. Even you.", "mood": "angry", "sfx": "none"},
            {"who": "Chintu", "text": "Leave it to me. Agent Chintu. Licence to eat snacks.", "mood": "proud", "sfx": "whoosh"},
            {"who": "Meera", "text": "Chintu, those are Appa's sunglasses. And it is night.", "mood": "happy", "sfx": "none"},
            {"who": "Chintu", "text": "Spies don't need to see, Meera. Spies need to look cool.", "mood": "proud", "sfx": "none"},
            {"who": "Narrator", "text": "He walked straight into the mango tree.", "mood": "sneaky", "sfx": "bonk"},
            {"who": "Chintu", "text": "That was on purpose. I was checking the tree. Tree is clean.", "mood": "shock", "sfx": "slide"},
            {"who": "Narrator", "text": "Hour one of the stakeout. The agent is already hungry.", "mood": "sleepy", "sfx": "none"},
            {"who": "Chintu", "text": "Movement by the gate! Code red! Code mango!", "mood": "shock", "sfx": "gasp"},
            {"who": "Rafi", "text": "It's just me. I came to return your ball. Why the sunglasses?", "mood": "happy", "sfx": "scratch"},
            {"who": "Meera", "text": "Then who took the mango?", "mood": "shock", "sfx": "dun"},
            {"who": "Paati", "text": "Oh. I ate one at lunch. Forgot. Good work, everyone.", "mood": "happy", "sfx": "rimshot"},
            {"who": "Meera", "text": "You solved nothing. You hugged a tree.", "mood": "happy", "sfx": "trombone"},
            {"who": "Chintu", "text": "Case closed. Agent Chintu, one hundred percent success.", "mood": "proud", "sfx": "boing"},
            {"who": "Narrator", "text": "But next morning, there were only ten mangoes.", "mood": "sneaky", "sfx": "dun"},
            {"who": "Narrator", "text": "Episode two tomorrow. Now go bother someone in real life.", "mood": "happy", "sfx": "none"},
        ],
        "caption": "Agent Chintu cracks the case. Sort of. A fictional comedy microdrama. #unscroll #comedy #90skids",
    },
    {
        "id": "skit02-the-last-samosa", "title": "The Last Samosa", "genre": "action",
        "lines": [
            {"who": "Narrator", "text": "One samosa. Four hungry people. Only one will survive.", "mood": "sneaky", "sfx": "dun"},
            {"who": "Chintu", "text": "I saw it first. Finders keepers. That is the law of this street.", "mood": "proud", "sfx": "whoosh"},
            {"who": "Meera", "text": "There is no such law. I keep the list of laws.", "mood": "angry", "sfx": "none"},
            {"who": "Rafi", "text": "I brought the green chutney. Chutney gets half.", "mood": "sneaky", "sfx": "none"},
            {"who": "Narrator", "text": "Alliances were formed. Alliances were broken. Mostly by Chintu.", "mood": "sneaky", "sfx": "slide"},
            {"who": "Chintu", "text": "Rafi, do slow motion with me. Heroes walk in slow motion.", "mood": "proud", "sfx": "none"},
            {"who": "Rafi", "text": "We are walking to a kitchen, Chintu.", "mood": "happy", "sfx": "rimshot"},
            {"who": "Paati", "text": "Who. Touched. My. Samosa.", "mood": "angry", "sfx": "scratch"},
            {"who": "Meera", "text": "Your samosa?", "mood": "shock", "sfx": "gasp"},
            {"who": "Paati", "text": "I made it. I hid it. I was saving it for the dog.", "mood": "proud", "sfx": "trombone"},
            {"who": "Chintu", "text": "The dog? The dog has been winning this whole summer!", "mood": "shock", "sfx": "boing"},
            {"who": "Narrator", "text": "And the dog was not working alone.", "mood": "sneaky", "sfx": "dun"},
            {"who": "Narrator", "text": "Episode three tomorrow. Now go share a snack with someone real.", "mood": "happy", "sfx": "pop"},
        ],
        "caption": "Four heroes. One samosa. Zero chance. A fictional comedy microdrama. #unscroll #comedy #desi",
    },
]


# ---------------- sound effects (all generated) ----------------

def sfx(kind):
    sr = sound.SR
    t = lambda s: np.arange(int(s * sr)) / sr
    if kind == "dun":  # dramatic double hit
        a = t(0.5)
        hit = (np.sin(2 * np.pi * 55 * a) + 0.5 * np.sin(2 * np.pi * 110 * a)) * np.exp(-a * 5)
        out = np.zeros(int(1.1 * sr))
        out[: len(hit)] += hit
        out[int(0.45 * sr): int(0.45 * sr) + len(hit)] += hit * 1.2
        return out * 0.5
    if kind == "boing":
        a = t(0.6)
        f = 180 + 220 * np.sin(2 * np.pi * 7 * a) * np.exp(-a * 3) + 120 * a
        return np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-a * 3.5) * 0.35
    if kind == "bonk":
        a = t(0.35)
        return (np.sin(2 * np.pi * 520 * a) * 0.6 + np.random.default_rng(1).standard_normal(len(a)) * 0.3) * np.exp(-a * 18) * 0.6
    if kind == "whoosh":
        a = t(0.6)
        n = np.random.default_rng(2).standard_normal(len(a))
        n = np.convolve(n, np.ones(12) / 12, mode="same")
        return n * np.sin(np.pi * a / a[-1]) * 0.5
    if kind == "rimshot":  # ba-dum-tss
        out = np.zeros(int(1.0 * sr))
        for k, (f, at) in enumerate(((200, 0.0), (140, 0.18))):
            a = t(0.2)
            out[int(at * sr): int(at * sr) + len(a)] += np.sin(2 * np.pi * f * a) * np.exp(-a * 20) * 0.6
        a = t(0.6)
        cym = np.random.default_rng(3).standard_normal(len(a))
        cym = cym - np.convolve(cym, np.ones(4) / 4, mode="same")
        out[int(0.36 * sr): int(0.36 * sr) + len(a)] += cym * np.exp(-a * 6) * 0.4
        return out
    if kind == "scratch":  # record scratch
        a = t(0.45)
        f = 300 + 900 * np.abs(np.sin(2 * np.pi * 4.5 * a))
        n = np.random.default_rng(5).standard_normal(len(a)) * 0.5
        return (np.sin(2 * np.pi * np.cumsum(f) / sr) * 0.4 + n * 0.3) * np.exp(-a * 3) * 0.6
    if kind == "trombone":  # sad wah-wah-wah-waaah, four falling notes
        out = []
        for f0, d in ((311, .32), (294, .32), (277, .32), (262, .9)):
            a = t(d)
            f = f0 * (1 + 0.012 * np.sin(2 * np.pi * 6 * a)) * (1 - (0.04 * a if d > .5 else 0))
            ph = 2 * np.pi * np.cumsum(f) / sr
            tone = np.sin(ph) + .5 * np.sin(2 * ph) + .3 * np.sin(3 * ph)
            out.append(tone * np.minimum(1, a * 30) * np.minimum(1, (d - a) * 10) * 0.18)
        return np.concatenate(out)
    if kind == "slide":  # cartoon slide whistle going up
        a = t(0.7)
        f = 500 + 1400 * (a / a[-1]) ** 1.5
        return np.sin(2 * np.pi * np.cumsum(f) / sr) * np.sin(np.pi * a / a[-1]) * 0.25
    if kind == "pop":
        a = t(0.12)
        return np.sin(2 * np.pi * (900 - 4000 * a) * a) * np.exp(-a * 40) * 0.5
    if kind == "gasp":
        a = t(0.4)
        n = np.random.default_rng(4).standard_normal(len(a))
        return np.convolve(n, np.ones(6) / 6, mode="same") * np.sin(np.pi * a / a[-1]) ** 2 * 0.35
    return None


def music(kind, seconds):
    """Genre music made from scratch: plucky spy bass, eerie bells, or a cricket drum build."""
    sr = sound.SR
    n = int(seconds * sr)
    out = np.zeros(n)
    rng = np.random.default_rng(7)
    beat = 60 / 112

    def pluck(f, dur=0.22, amp=0.12):
        a = np.arange(int(dur * sr)) / sr
        return (np.sin(2 * np.pi * f * a) + 0.3 * np.sin(4 * np.pi * f * a)) * np.exp(-a * 14) * amp

    if kind == "spy":
        line = [98, 98, 116.5, 98, 130.8, 123.5, 98, 87.3]  # sneaky minor walk
        i = 0
        for s in np.arange(0, seconds, beat / 2):
            p = pluck(line[i % 8])
            k = int(s * sr)
            out[k:k + len(p)] += p[: n - k]
            i += 1
        for s in np.arange(0, seconds, beat):  # soft brush on the off-beat
            k = int((s + beat / 2) * sr)
            L = int(0.05 * sr)
            if k + L < n:
                out[k:k + L] += rng.standard_normal(L) * np.exp(-np.arange(L) / 300) * 0.03
    elif kind == "haunted":
        for s in np.arange(0, seconds, 2.5):
            a = np.arange(int(2.4 * sr)) / sr
            f = rng.choice([392, 466.2, 349.2])
            b = np.sin(2 * np.pi * f * a) * np.exp(-a * 1.5) * 0.08
            k = int(s * sr)
            out[k:k + len(b)] += b[: n - k]
    elif kind == "action":  # big drums + low brass stabs
        for s in np.arange(0, seconds, beat):
            k = int(s * sr)
            a = np.arange(int(0.4 * sr)) / sr
            d = np.sin(2 * np.pi * 55 * a * (1 - .3 * a)) * np.exp(-a * 7) * 0.32
            out[k:k + len(d)] += d[: n - k]
        for s in np.arange(0, seconds, beat * 4):
            k = int(s * sr)
            a = np.arange(int(0.6 * sr)) / sr
            br = sum(np.sin(2 * np.pi * f * a) for f in (73.4, 110, 146.8)) * np.exp(-a * 4) * 0.07
            out[k:k + len(br)] += br[: n - k]
    else:  # cricket: dhol-like drum pattern
        for s in np.arange(0, seconds, beat / 2):
            k = int(s * sr)
            a = np.arange(int(0.25 * sr)) / sr
            d = np.sin(2 * np.pi * (90 if int(s / beat * 2) % 3 == 0 else 160) * a) * np.exp(-a * 12) * 0.18
            out[k:k + len(d)] += d[: n - k]
    fade = int(1.5 * sr)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


# ---------------- drawing ----------------

def _c(h, a=1.0):
    return visuals.hexrgb(h, a)


def background(kind, palette):
    pal = visuals.PALETTES[palette]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    if kind == "terrace":
        visuals.m_terrace_stars(cr, pal, 3)
    else:
        night = kind == "night_lane"
        visuals._sky(cr, pal, dusk=night)
        if night:
            rnd = random.Random(5)
            for _ in range(50):
                cr.set_source_rgba(1, 1, 1, rnd.uniform(.3, .8))
                cr.arc(rnd.uniform(0, W), rnd.uniform(0, 500), rnd.uniform(1, 2.2), 0, 6.3)
                cr.fill()
            visuals._glow(cr, 560, 230, 130, "#FFF6DA", .5)
            cr.set_source_rgba(*_c("#FFF8E4"))
            cr.arc(560, 230, 44, 0, 6.3)
            cr.fill()
        else:
            visuals._glow(cr, 560, 260, 200, pal[3], .4)
        # houses
        for x, w_, h_, col in ((-20, 260, 420, pal[2]), (230, 230, 360, pal[4]), (450, 300, 450, pal[2])):
            cr.set_source_rgba(*_c(col, .9))
            cr.rectangle(x, 960 - h_, w_, h_)
            cr.fill()
            cr.set_source_rgba(*_c("#FFF4D6" if night else "#FFFFFF", .8))
            for wy in range(960 - h_ + 50, 900, 110):
                cr.rectangle(x + 40, wy, 50, 60)
                cr.rectangle(x + w_ - 90, wy, 50, 60)
            cr.fill()
        # mango tree
        cr.set_source_rgba(*_c("#8B6B5A"))
        cr.rectangle(560, 640, 34, 330)
        cr.fill()
        cr.set_source_rgba(*_c(pal[3] if night else "#9CC9A0", .95))
        for dx, dy, r in ((-60, -10, 90), (40, -50, 100), (110, 10, 80), (20, 40, 95)):
            cr.arc(577 + dx, 620 + dy, r, 0, 6.3)
            cr.fill()
        cr.set_source_rgba(*_c("#F2C14E"))
        for mx, my in ((520, 640), (600, 600), (650, 660), (560, 690), (480, 600)):
            cr.save()
            cr.translate(mx, my)
            cr.scale(1, 1.3)
            cr.arc(0, 0, 13, 0, 6.3)
            cr.restore()
            cr.fill()
        cr.set_source_rgba(*_c(pal[4]))
        cr.rectangle(0, 960, W, H - 960)
        cr.fill()
    surf.flush()
    return np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()


def draw_character(cr, name, x, ground, scale, talk, mood, t, blink, spy):
    skin, hair, shirt = CAST[name][0], CAST[name][1], CAST[name][2]
    s = CAST[name][5] * scale * 0.86
    bounce = (abs(math.sin(t * 9)) * 10 if talk > 0.05 else math.sin(t * 2 + x) * 3) * s
    cr.save()
    cr.translate(x, ground - bounce)
    cr.scale(s, s)
    # shadow
    cr.set_source_rgba(0, 0, 0, .12)
    cr.save()
    cr.scale(1, .22)
    cr.arc(0, bounce / s / .22, 85, 0, 6.3)
    cr.restore()
    cr.fill()
    # legs
    cr.set_source_rgba(*_c("#5B4A45"))
    cr.rectangle(-34, -70, 24, 70)
    cr.rectangle(10, -70, 24, 70)
    cr.fill()
    # body
    cr.set_source_rgba(*_c(shirt))
    visuals._round_rect(cr, -70, -250, 140, 190, 50)
    cr.fill()
    if name == "Chintu":  # stripes
        cr.set_source_rgba(1, 1, 1, .35)
        for yy in (-210, -170, -130):
            cr.rectangle(-70, yy, 140, 14)
        cr.fill()
    if name == "Paati":  # saree drape
        cr.set_source_rgba(*_c("#E9C46A", .9))
        cr.move_to(-70, -230)
        cr.line_to(-30, -250)
        cr.line_to(70, -90)
        cr.line_to(40, -70)
        cr.close_path()
        cr.fill()
    # arms (wave while talking)
    wave = math.sin(t * 8) * 0.5 if talk > 0.05 else 0.1
    cr.set_source_rgba(*_c(skin))
    cr.set_line_width(22)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.move_to(-62, -220)
    cr.line_to(-100, -150 + 10 * math.sin(t * 3))
    cr.stroke()
    cr.move_to(62, -220)
    cr.line_to(62 + 50 * math.cos(-0.6 - wave), -220 + 70 * math.sin(-0.6 - wave) + 60)
    cr.stroke()
    # head
    hy = -330
    if name in ("Meera", "Paati"):  # hair behind head
        cr.set_source_rgba(*_c(hair))
        if name == "Meera":
            for side in (-1, 1):
                visuals._round_rect(cr, side * 78 - 14, hy - 10, 28, 120, 14)
                cr.fill()
                cr.set_source_rgba(*_c("#F28F8F"))
                cr.arc(side * 78, hy + 112, 12, 0, 6.3)
                cr.fill()
                cr.set_source_rgba(*_c(hair))
        else:
            cr.arc(0, hy - 92, 36, 0, 6.3)  # bun
            cr.fill()
    cr.set_source_rgba(*_c(skin))
    cr.arc(0, hy, 92, 0, 6.3)
    cr.fill()
    # hair on top
    cr.set_source_rgba(*_c(hair))
    if name == "Chintu":
        for k in range(7):
            a = math.pi + k * math.pi / 6
            cr.move_to(70 * math.cos(a), hy + 70 * math.sin(a))
            cr.line_to(112 * math.cos(a + .1), hy + 112 * math.sin(a + .1))
            cr.line_to(70 * math.cos(a + .35), hy + 70 * math.sin(a + .35))
            cr.fill()
        cr.arc(0, hy, 92, math.pi * 1.05, math.pi * 1.95)
        cr.fill()
    elif name == "Rafi":
        for k in range(9):
            a = math.pi * 1.0 + k * math.pi / 8
            cr.arc(80 * math.cos(a), hy + 75 * math.sin(a), 30, 0, 6.3)
            cr.fill()
    else:
        cr.arc(0, hy, 94, math.pi * 1.02, math.pi * 1.98)
        cr.fill()
    # face
    ey = hy + 5
    shock = mood in ("shock",)
    if spy:
        cr.set_source_rgba(*_c("#1F1A1A"))
        visuals._round_rect(cr, -72, ey - 24, 62, 40, 14)
        visuals._round_rect(cr, 10, ey - 24, 62, 40, 14)
        cr.fill()
        cr.rectangle(-12, ey - 12, 24, 8)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, .5)
        cr.rectangle(-60, ey - 18, 14, 6)
        cr.fill()
    else:
        cr.set_source_rgba(*_c("#2A2220"))
        for side in (-1, 1):
            if blink:
                cr.set_line_width(5)
                cr.move_to(side * 34 - 12, ey)
                cr.line_to(side * 34 + 12, ey)
                cr.stroke()
            else:
                r = 15 if shock else (6 if mood == "sleepy" else 11)
                cr.save()
                cr.translate(side * 34, ey)
                cr.scale(1, .5 if mood == "sleepy" else 1.2)
                cr.arc(0, 0, r, 0, 6.3)
                cr.restore()
                cr.fill()
        if name == "Paati":  # round glasses
            cr.set_source_rgba(*_c("#5B4A45"))
            cr.set_line_width(4)
            for side in (-1, 1):
                cr.arc(side * 34, ey, 26, 0, 6.3)
                cr.stroke()
        # eyebrows by mood
        tilt = {"angry": 10, "sneaky": 6, "shock": -10, "proud": -4}.get(mood, 0)
        cr.set_source_rgba(*_c(hair if name != "Paati" else "#9A918C"))
        cr.set_line_width(6)
        for side in (-1, 1):
            cr.move_to(side * 20, ey - 30 + (tilt if side == -1 else -tilt) * 0 + tilt * 0.5)
            cr.line_to(side * 50, ey - 34 - tilt * side * 0.6 * side)
            cr.stroke()
    # cheeks
    cr.set_source_rgba(*_c("#F2A0A0", .45))
    for side in (-1, 1):
        cr.arc(side * 55, hy + 38, 14, 0, 6.3)
        cr.fill()
    # mouth: opens with the voice
    my = hy + 50
    cr.set_source_rgba(*_c("#7A3B3B"))
    if talk > 0.05 or shock:
        o = max(talk, .6 if shock else 0)
        cr.save()
        cr.translate(0, my)
        cr.scale(1, .3 + 1.2 * o)
        cr.arc(0, 0, 18, 0, 6.3)
        cr.restore()
        cr.fill()
    else:
        cr.set_line_width(6)
        if mood == "angry":
            cr.move_to(-16, my + 6)
            cr.line_to(16, my + 6)
        else:
            cr.arc(0, my - 10, 20, .3, math.pi - .3)
        cr.stroke()
    cr.restore()


def caption_layer(who, text, pal):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, 50)
    fn = ImageFont.truetype(FONT_I, 34)
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if d.textlength(test, font=f) <= W - 120:
            cur = test
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    box_h = 70 + 62 * len(lines)
    top = min(1030, H - 40 - box_h)  # never runs off the bottom
    d.rounded_rectangle((36, top, W - 36, top + box_h), radius=28, fill=(255, 251, 245, 235))
    ink = tuple(int(c * 255) for c in visuals.hexrgb(pal[5])[:3])
    tag = who if who != "Narrator" else "narrator"
    d.text((70, top + 14), tag, font=fn, fill=ink + (170,))
    for i, ln in enumerate(lines):
        d.text((70, top + 58 + i * 62), ln, font=f, fill=ink + (255,))
    return np.asarray(img)


def header(img, title, pal):
    pil = Image.fromarray(img[:, :, :3][:, :, ::-1].copy())
    d = ImageDraw.Draw(pil)
    ink = tuple(int(c * 255) for c in visuals.hexrgb(pal[5])[:3])
    f1, f2 = ImageFont.truetype(FONT_I, 34), ImageFont.truetype(FONT, 24)
    d.text((W / 2 - d.textlength("unscroll", font=f1) / 2, 60), "unscroll", font=f1, fill=(255, 255, 255))
    sub = f"COMEDY  ·  {title.upper()}"
    d.text((W / 2 - d.textlength(sub, font=f2) / 2, 104), sub, font=f2, fill=(255, 255, 255))
    return np.asarray(pil)[:, :, ::-1]


# ---------------- script ----------------

def next_skit(client, genre=None):
    made = settings.made_ids()
    if not genre:
        for s in SKITS:
            if s["id"] not in made:
                return s
    if client is None:
        raise SystemExit("All hand-written skits are posted. Add GEMINI_API_KEY to write new ones.")
    from google.genai import types
    feed = settings.load_feed()["episodes"]
    prev = next((e["cliff"] for e in reversed(feed) if e.get("format") == "skit"), "This is the first skit.")
    genre = genre or random.choice(list(GENRES))
    for attempt in range(3):
        try:
            r = client.models.generate_content(
                model=settings.GEMINI_TEXT_MODEL,
                contents=SKIT_PROMPT.format(genre=genre, previous=prev) + "\n\nExample:\n" + json.dumps(SKITS[0]),
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=1.0))
            s = json.loads(r.text)
            s["genre"] = s.get("genre") if s.get("genre") in GENRES else genre
            s["lines"] = [l for l in s["lines"] if l.get("who") in CAST and l.get("text")]
            assert len(s["lines"]) >= 8 and s["lines"][0]["who"] == "Narrator"
            return s
        except Exception as e:
            print(f"  skit attempt {attempt + 1} failed: {e}")
    raise SystemExit("Gemini could not write a valid skit.")


# ---------------- render ----------------

def make_skit(skit, client=None):
    os.makedirs(settings.VIDEO_DIR, exist_ok=True)
    g = GENRES[skit["genre"]]
    pal = visuals.PALETTES[g["palette"]]
    bg = poster_background(g["palette"], skit["genre"]) if g["bg"] == "poster" else background(g["bg"], g["palette"])
    bg = header(bg, skit["title"], pal)
    draw = draw_caricature if STYLE == "caricature" else draw_character
    bg = np.dstack([bg, np.full((H, W), 255, np.uint8)])
    cast = []
    for l in skit["lines"]:
        if l["who"] != "Narrator" and l["who"] not in cast:
            cast.append(l["who"])
    slots = {name: 100 + i * (520 / max(1, len(cast) - 1)) for i, name in enumerate(cast)} if len(cast) > 1 else {cast[0]: 360}

    # voices
    beats, t = [], 0.4
    for l in skit["lines"]:
        who = l["who"]
        v_name, spd = CAST[who][3], CAST[who][4]
        audio = None
        if client is not None:  # a different Gemini voice per character
            gv = {"Chintu": "Puck", "Meera": "Leda", "Paati": "Gacrux", "Rafi": "Achird", "Narrator": "Charon"}[who]
            audio, _ = voice.speak(l["text"], client, gv)
        if audio is None and os.path.exists(settings.KOKORO_MODEL):
            if voice._kokoro is None:
                voice._local("warm up")
            a, _sr = voice._kokoro.create(l["text"], voice=v_name, speed=spd, lang="en-us")
            audio = a.astype(np.float32)
        dur = len(audio) / sound.SR if audio is not None else 0.4 * len(l["text"].split())
        beats.append({"line": l, "start": t, "dur": dur, "audio": audio,
                      "cap": caption_layer(who, l["text"], pal)})
        print(f"    {who:<9} {l['text']}")
        fx_len = len(sfx(l.get("sfx", "none")) if sfx(l.get("sfx", "none")) is not None else []) / sound.SR
        t += dur + 0.5 + (fx_len * 0.8 if fx_len else 0)  # let each joke land
    total = t + 1.0

    # audio mix: music + voices + sfx
    bed = music(g["music"], total) * 0.9
    voice_track = np.zeros_like(bed)
    duck = np.ones_like(bed)
    fx = np.zeros_like(bed)
    for b in beats:
        k = int(b["start"] * sound.SR)
        if b["audio"] is not None:
            a = b["audio"][: len(bed) - k]
            voice_track[k:k + len(a)] += a * 0.95
            duck[k:k + len(a)] = 0.45
        s = sfx(b["line"].get("sfx", "none"))
        if s is not None:
            kk = int((b["start"] + b["dur"] + 0.05) * sound.SR)
            s = s[: len(bed) - kk]
            fx[kk:kk + len(s)] += s
    duck = np.convolve(duck, np.ones(2400) / 2400, mode="same")
    wav = os.path.join(settings.VIDEO_DIR, skit["id"] + ".wav")
    sound.save_wav(wav, bed * duck + voice_track + fx)

    # per-frame mouth openness from the voice loudness
    hop = sound.SR // FPS
    env = np.zeros(int(total * FPS) + 1)
    owner = [None] * len(env)
    for b in beats:
        if b["audio"] is None:
            continue
        a = np.abs(b["audio"])
        f0 = int(b["start"] * FPS)
        for i in range(len(a) // hop):
            if f0 + i < len(env):
                env[f0 + i] = min(1.0, a[i * hop:(i + 1) * hop].mean() * 9)
                owner[f0 + i] = b["line"]["who"]

    mp4 = os.path.join(settings.VIDEO_DIR, skit["id"] + ".mp4")
    tmp = mp4[:-4] + ".tmp.mp4"
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", tmp],
        stdin=subprocess.PIPE)
    rnd = random.Random(1)
    blinks = {n: sorted(rnd.uniform(0, total) for _ in range(int(total / 3))) for n in cast}
    ink = tuple(int(c * 255) for c in visuals.hexrgb(pal[5])[:3])

    for fi in range(int(total * FPS)):
        tt = fi / FPS
        cur = max([b for b in beats if b["start"] - 0.15 <= tt] or [beats[0]], key=lambda b: b["start"])
        who = cur["line"]["who"]
        mood = cur["line"].get("mood", "happy")
        buf = bytearray(bg.tobytes())
        surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, W, H)
        cr = cairo.Context(surf)
        for name in cast:
            talk = env[fi] if owner[fi] == name else 0.0
            blink = any(0 <= tt - b < 0.12 for b in blinks[name])
            m = mood if (name == who or who == "Narrator") else "happy"
            spy = name == "Chintu" and skit["genre"] == "spy"
            big = 1.12 if name == who else 1.0
            draw(cr, name, slots[name], 1000, big, talk, m, tt, blink, spy)
        surf.flush()
        frame = np.ndarray((H, W, 4), np.uint8, buf)[:, :, :3].copy()
        # camera: punch in on the speaker, shake on a bonk
        z = 1.0
        cx = W / 2
        if who != "Narrator":
            z = 1.06
            cx = slots[who]
        if who == "Narrator" and cur["line"].get("sfx") == "dun":
            z = 1.0 + 0.04 * min(1, (tt - cur["start"]) / 2)
        shake = 0
        if cur["line"].get("sfx") == "bonk":
            since = tt - (cur["start"] + cur["dur"])
            if 0 < since < 0.4:
                shake = math.sin(since * 80) * 12 * (1 - since / 0.4)
        M = np.float32([[z, 0, (1 - z) * cx + shake], [0, z, (1 - z) * 760]])
        frame = cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        # caption box (fades in fast)
        cap = cur["cap"]
        a = min(1.0, max(0.0, (tt - cur["start"] + 0.15) / 0.2))
        alpha = cap[:, :, 3:4].astype(np.float32) / 255 * a
        roi = slice(900, H)
        frame[roi] = (frame[roi] * (1 - alpha[roi]) + cap[roi, :, 2::-1] * alpha[roi]).astype(np.uint8)
        if fi < 10 or fi > int(total * FPS) - 15:  # soft in/out
            k = min(fi / 10, (int(total * FPS) - fi) / 15)
            frame = (frame * max(0, min(1, k))).astype(np.uint8)
        ff.stdin.write(frame.tobytes())
        if fi == int(1.5 * FPS):
            cv2.imwrite(os.path.join(settings.VIDEO_DIR, skit["id"] + ".jpg"), frame, [cv2.IMWRITE_JPEG_QUALITY, 88])
    ff.stdin.close()
    if ff.wait() == 0:
        os.replace(tmp, mp4)
    os.remove(wav)
    feed = settings.load_feed()["episodes"]
    return {
        "id": skit["id"], "format": "skit", "episode": max([e["episode"] for e in feed] + [0]) + 1,
        "title": skit["title"], "video": f"videos/{skit['id']}.mp4", "poster": f"videos/{skit['id']}.jpg",
        "caption": skit.get("caption", ""), "seconds": round(total, 1), "palette": g["palette"],
        "hook": skit["lines"][0]["text"],
        "cliff": skit["lines"][-2]["text"], "voice": "gemini" if client else "kokoro (5 voices)",
    }


# ---------------- caricature style (poster-like, big heads, painted shading) ----------------

def _darker(h, k=0.72):
    r, g, b, _ = _c(h)
    return (r * k, g * k, b * k, 1)


def draw_caricature(cr, name, x, ground, scale, talk, mood, t, blink, spy, walk=None):
    skin, hair, shirt = CAST[name][0], CAST[name][1], CAST[name][2]
    s = CAST[name][5] * scale * 0.8
    lanky = 1.18 if name == "Rafi" else 1.0
    bounce = (abs(math.sin(t * 9)) * 12 if talk > 0.05 else math.sin(t * 2 + x) * 3) * s
    tilt = (math.sin(t * 6) * 0.05 if talk > 0.05 else math.sin(t * 1.3 + x) * 0.02)
    if walk is not None:  # walk cycle: body bobs, head leans into the step
        bounce = abs(math.sin(walk)) * 16 * s
        tilt = 0.06
    cr.save()
    cr.translate(x, ground - bounce)
    cr.scale(s, s)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    ol = (0.17, 0.12, 0.11, 1)  # outline ink

    def fill_ol(col, lw=6):
        cr.set_source_rgba(*col)
        cr.fill_preserve()
        cr.set_source_rgba(*ol)
        cr.set_line_width(lw)
        cr.stroke()

    # ground shadow
    cr.set_source_rgba(0, 0, 0, .18)
    cr.save(); cr.scale(1, .2); cr.arc(0, bounce / s / .2, 80, 0, 6.3); cr.restore(); cr.fill()
    # tiny legs + big shoes
    for side in (-1, 1):
        step = math.sin(walk + (0 if side < 0 else math.pi)) * 26 if walk is not None else 0
        lift = max(0, math.cos(walk + (0 if side < 0 else math.pi))) * 14 if walk is not None else 0
        cr.save(); cr.translate(step, -lift)
        cr.rectangle(side * 22 - 11, -80 * lanky, 22, 80 * lanky)
        fill_ol(_c("#4A3F3B"), 5)
        cr.save(); cr.translate(side * 26 + 8, -6); cr.scale(1.6, 1); cr.arc(0, 0, 16, math.pi, 0); cr.restore()
        fill_ol(_c("#3B2F2C"), 5)
        cr.restore()
    # small body
    by = -80 * lanky
    visuals._round_rect(cr, -58, by - 150 * lanky, 116, 155 * lanky, 40)
    g = cairo.LinearGradient(-58, 0, 58, 0)
    g.add_color_stop_rgba(0, *_c(shirt)); g.add_color_stop_rgba(1, *_darker(shirt, .8))
    cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(*ol); cr.set_line_width(6); cr.stroke()
    if name == "Paati":
        cr.move_to(-56, by - 140); cr.line_to(-20, by - 150); cr.line_to(58, by - 20); cr.line_to(30, by)
        cr.close_path(); fill_ol(_c("#E9C46A"), 4)
    if name == "Meera":  # notebook
        cr.rectangle(-95, by - 95, 46, 58); fill_ol(_c("#FFF6E6"), 4)
    # arms
    wave = math.sin(t * 8) * 0.6 if talk > 0.05 else 0.15
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for side, ang in ((-1, 0.2), (1, -0.6 - wave)):
        x0, y0 = side * 50, by - 125 * lanky
        x1 = x0 + side * 45 * math.cos(ang); y1 = y0 + 75 + 45 * math.sin(ang)
        if side == 1:
            x1, y1 = x0 + 55 * math.cos(ang), y0 + 70 * math.sin(ang) + 40
        cr.move_to(x0, y0); cr.line_to(x1, y1)
        cr.set_source_rgba(*ol); cr.set_line_width(26); cr.stroke()
        cr.move_to(x0, y0); cr.line_to(x1, y1)
        cr.set_source_rgba(*_c(skin)); cr.set_line_width(16); cr.stroke()
    # BIG head
    hy = by - 150 * lanky - 105
    cr.save(); cr.translate(0, hy); cr.rotate(tilt)
    hr = 118
    if name == "Meera":  # thick braids behind
        for side in (-1, 1):
            visuals._round_rect(cr, side * 100 - 18, -20, 36, 170, 18); fill_ol(_c(hair), 5)
            cr.arc(side * 100, 155, 16, 0, 6.3); fill_ol(_c("#E86A6A"), 4)
    if name == "Paati":
        cr.arc(0, -hr - 18, 44, 0, 6.3); fill_ol(_c(hair), 5)
    for side in (-1, 1):  # ears
        cr.arc(side * hr * .93, 10, 24, 0, 6.3); fill_ol(_c(skin), 5)
    cr.save(); cr.scale(1, 1.06); cr.arc(0, 0, hr, 0, 6.3); cr.restore()
    rg = cairo.RadialGradient(-40, -50, 10, 0, 0, hr * 1.1)
    rg.add_color_stop_rgba(0, *visuals.hexrgb("#FFFFFF", .0)); rg.add_color_stop_rgba(0, *_c(skin))
    rg.add_color_stop_rgba(1, *_darker(skin, .78))
    cr.set_source(rg); cr.fill_preserve(); cr.set_source_rgba(*ol); cr.set_line_width(7); cr.stroke()
    # hair
    if name == "Chintu":
        for k in range(9):
            a = math.pi * 1.0 + k * math.pi / 8
            cr.move_to(90 * math.cos(a - .12), 90 * math.sin(a - .12))
            cr.line_to(150 * math.cos(a), 150 * math.sin(a) - 10)
            cr.line_to(90 * math.cos(a + .2), 90 * math.sin(a + .2))
            cr.close_path(); fill_ol(_c(hair), 4)
        cr.arc(0, 0, hr, math.pi * 1.05, math.pi * 1.95); cr.close_path(); fill_ol(_c(hair), 5)
    elif name == "Rafi":
        for k in range(12):
            a = math.pi * .92 + k * math.pi / 9.5
            cr.arc(108 * math.cos(a), 100 * math.sin(a) - 15, 40, 0, 6.3); fill_ol(_c(hair), 4)
    else:
        cr.arc(0, 0, hr + 3, math.pi * 1.0, math.pi * 2.0)
        cr.curve_to(hr, -40, 30, -70, 0, -60); cr.curve_to(-30, -70, -hr, -40, -hr - 3, 0)
        cr.close_path(); fill_ol(_c(hair), 5)
    # eyes: big whites, pupils, heavy brows
    ey = -5
    shock = mood == "shock"
    if spy:
        for side in (-1, 1):
            visuals._round_rect(cr, side * 48 - 40, ey - 30, 80, 52, 18); fill_ol(_c("#1C1717"), 5)
        cr.rectangle(-10, ey - 16, 20, 8); fill_ol(_c("#1C1717"), 3)
        cr.set_source_rgba(1, 1, 1, .55); cr.rectangle(-70, ey - 22, 18, 7); cr.rectangle(26, ey - 22, 18, 7); cr.fill()
    else:
        for side in (-1, 1):
            ex = side * 44
            ew, eh = (30, 36) if shock else (26, 6 if mood == "sleepy" else 28)
            if blink:
                cr.move_to(ex - 22, ey); cr.line_to(ex + 22, ey); cr.set_source_rgba(*ol); cr.set_line_width(6); cr.stroke()
            else:
                cr.save(); cr.translate(ex, ey); cr.scale(ew / 26, eh / 26); cr.arc(0, 0, 26, 0, 6.3); cr.restore()
                fill_ol(_c("#FFFFFF"), 5)
                look = 6 * math.sin(t * 0.7)
                cr.set_source_rgba(*ol); cr.arc(ex + look, ey + 3, 9 if shock else 11, 0, 6.3); cr.fill()
                cr.set_source_rgba(1, 1, 1, 1); cr.arc(ex + look + 4, ey - 2, 3.5, 0, 6.3); cr.fill()
        if name == "Paati":
            for side in (-1, 1):
                cr.arc(side * 44, ey, 38, 0, 6.3); cr.set_source_rgba(*ol); cr.set_line_width(6); cr.stroke()
            cr.move_to(-8, ey); cr.line_to(8, ey); cr.stroke()
        brow = {"angry": 14, "sneaky": 8, "shock": -14, "proud": -6, "sleepy": 4}.get(mood, 0)
        cr.set_source_rgba(*(_c(hair) if name != "Paati" else _c("#8E8681")))
        cr.set_line_width(13 if name == "Chintu" else 10)
        for side in (-1, 1):
            cr.move_to(side * 18, ey - 42 + brow * .3); cr.line_to(side * 70, ey - 48 - brow); cr.stroke()
    # big nose
    cr.save(); cr.translate(4, ey + 42); cr.scale(1, 1.25)
    cr.arc(0, 0, 22 if name != "Rafi" else 18, 0, 6.3); cr.restore(); fill_ol(_darker(skin, .9), 5)
    cr.set_source_rgba(1, 1, 1, .35); cr.arc(-4, ey + 34, 6, 0, 6.3); cr.fill()
    # cheeks
    cr.set_source_rgba(*_c("#E77F7F", .35))
    for side in (-1, 1):
        cr.arc(side * 70, ey + 50, 18, 0, 6.3); cr.fill()
    if name == "Paati":  # beauty mole
        cr.set_source_rgba(*ol); cr.arc(52, ey + 72, 5, 0, 6.3); cr.fill()
    # wide mouth: teeth when talking
    my = ey + 92
    if talk > 0.05 or shock:
        o = max(talk, .7 if shock else 0)
        cr.save(); cr.translate(0, my); cr.scale(1, .35 + .9 * o)
        cr.arc(0, 0, 42, 0, 6.3); cr.restore(); fill_ol(_c("#6B2B2B"), 5)
        cr.save(); cr.translate(0, my); cr.scale(1, .35 + .9 * o); cr.arc(0, 0, 42, 0, 6.3); cr.restore(); cr.clip()
        cr.set_source_rgba(1, 1, 1, 1); cr.rectangle(-40, my - 60, 80, 60 - 14 * (1 - o)); cr.fill()
        if name == "Chintu":  # gap tooth
            cr.set_source_rgba(*_c("#6B2B2B")); cr.rectangle(-4, my - 40, 8, 40); cr.fill()
        cr.reset_clip()
    else:
        cr.set_source_rgba(*ol); cr.set_line_width(7)
        if mood == "angry":
            cr.move_to(-30, my + 8); cr.curve_to(-10, my, 10, my, 30, my + 8)
        else:
            cr.arc(0, my - 30, 42, .45, math.pi - .45)
        cr.stroke()
    cr.restore()  # head
    cr.restore()


def poster_background(palette, genre):
    """Warm painted poster sky (action) or the regular lane, with a dramatic glow."""
    pal = visuals.PALETTES[palette]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgba(0, *_c("#E2574C")); g.add_color_stop_rgba(.55, *_c("#F2A05A")); g.add_color_stop_rgba(1, *_c("#F7D08A"))
    cr.set_source(g); cr.paint()
    visuals._glow(cr, W / 2, 620, 420, "#FFE7A8", .6)
    rnd = random.Random(9)
    for _ in range(90):  # floating embers / dust
        cr.set_source_rgba(1, .9, .6, rnd.uniform(.2, .7))
        cr.arc(rnd.uniform(0, W), rnd.uniform(0, 1000), rnd.uniform(1.5, 4), 0, 6.3); cr.fill()
    for x, w_, h_ in ((-30, 250, 380), (220, 260, 300), (470, 290, 420)):  # rooftops in silhouette
        cr.set_source_rgba(*_c("#8E3B36", .55)); cr.rectangle(x, 960 - h_, w_, h_); cr.fill()
    cr.set_source_rgba(*_c("#C76A4A")); cr.rectangle(0, 960, W, H - 960); cr.fill()
    surf.flush()
    return np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
