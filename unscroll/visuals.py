"""
Pastel scene painter.

No-key mode: every scene is drawn here with soft shapes (cairo), so the page
works for free. With a Gemini key, visuals.ai_image() asks Gemini for a
painted picture instead and falls back to this if anything fails.

Colour science: low-saturation, high-brightness pastels read as calm and safe.
Warm tones (peach, butter) for family scenes, cool tones (mint, sky, lavender)
for rain, night and travel.
"""
import math
import random

import cairocffi as cairo
import numpy as np

from . import settings

W, H = 720, 1280

PALETTES = {
    #          sky top     sky bottom   accent1     accent2     ground      ink
    "peach":    ("#FBE3D6", "#FDF3EC", "#F4B9A0", "#E9967A", "#EBC9B8", "#5B4A45"),
    "lavender": ("#D9D3EE", "#F2EEFA", "#B8AEDD", "#F6D9A8", "#C9C0E4", "#4B4560"),
    "mint":     ("#D3EDE3", "#F1F9F5", "#9FD3BE", "#7FB8A4", "#BFE0D2", "#3F5A50"),
    "sky":      ("#D4E6F5", "#F1F7FC", "#A8CBE8", "#F5C9B0", "#C3D9EC", "#3F5066"),
    "butter":   ("#FAF0C8", "#FFFBEA", "#F2D98A", "#E8B96A", "#EFE2B0", "#5C5236"),
}


def hexrgb(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def _sky(cr, pal, dusk=False):
    g = cairo.LinearGradient(0, 0, 0, H)
    top, bot = hexrgb(pal[0]), hexrgb(pal[1])
    if dusk:  # deepen the top for night scenes, still pastel
        top = tuple(c * 0.72 for c in top[:3]) + (1,)
    g.add_color_stop_rgba(0, *top)
    g.add_color_stop_rgba(1, *bot)
    cr.set_source(g)
    cr.paint()


def _glow(cr, x, y, r, col, a=0.5):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *hexrgb(col, a))
    g.add_color_stop_rgba(1, *hexrgb(col, 0))
    cr.set_source(g)
    cr.arc(x, y, r, 0, 2 * math.pi)
    cr.fill()


def _hills(cr, pal, base=820, layers=3, seed=1):
    rnd = random.Random(seed)
    cols = [pal[2], pal[4], pal[3]]
    for i in range(layers):
        y0 = base + i * 70
        cr.move_to(0, H)
        cr.line_to(0, y0)
        x = 0
        while x < W:
            nx = x + rnd.randint(180, 320)
            cr.curve_to(x + 60, y0 - rnd.randint(40, 120), nx - 60, y0 - rnd.randint(20, 90), nx, y0)
            x = nx
        cr.line_to(W, H)
        cr.close_path()
        cr.set_source_rgba(*hexrgb(cols[i % 3], 0.55 + 0.15 * i))
        cr.fill()


def _round_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


# ---------- motifs ----------

def m_sun_hills(cr, pal, seed):
    _sky(cr, pal)
    _glow(cr, W * 0.62, 470, 260, pal[3], 0.35)
    cr.set_source_rgba(*hexrgb(pal[3], 0.85))
    cr.arc(W * 0.62, 470, 90, 0, 2 * math.pi)
    cr.fill()
    _hills(cr, pal, 760, 3, seed)


def m_terrace_stars(cr, pal, seed):
    _sky(cr, pal, dusk=True)
    rnd = random.Random(seed)
    for _ in range(70):
        x, y = rnd.uniform(0, W), rnd.uniform(0, 650)
        r = rnd.uniform(1, 2.6)
        cr.set_source_rgba(1, 1, 1, rnd.uniform(0.4, 0.9))
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.fill()
    _glow(cr, 170, 300, 170, "#FFF6DA", 0.45)
    cr.set_source_rgba(*hexrgb("#FFF8E4"))
    cr.arc(170, 300, 55, 0, 2 * math.pi)
    cr.fill()
    # terrace parapet, water tank, clothesline
    cr.set_source_rgba(*hexrgb(pal[4]))
    cr.rectangle(0, 860, W, H - 860)
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[2]))
    cr.rectangle(0, 840, W, 34)
    cr.fill()
    _round_rect(cr, 480, 690, 150, 150, 18)
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[5], 0.35))
    cr.set_line_width(2)
    cr.move_to(40, 640)
    cr.curve_to(200, 700, 330, 700, 470, 650)
    cr.stroke()
    for x, c in ((130, pal[3]), (230, "#FFFFFF"), (330, pal[2])):
        cr.set_source_rgba(*hexrgb(c, 0.9))
        cr.rectangle(x, 672 + (x - 230) ** 2 / 900, 46, 60)
        cr.fill()


def m_window_rain(cr, pal, seed):
    cr.set_source_rgba(*hexrgb(pal[4]))
    cr.paint()
    x, y, w, h = 110, 230, 500, 640
    _round_rect(cr, x - 22, y - 22, w + 44, h + 44, 26)
    cr.set_source_rgba(*hexrgb("#FFFFFF", 0.85))
    cr.fill()
    cr.save()
    _round_rect(cr, x, y, w, h, 14)
    cr.clip()
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, *hexrgb(pal[0]))
    g.add_color_stop_rgba(1, *hexrgb(pal[2]))
    cr.set_source(g)
    cr.paint()
    rnd = random.Random(seed)
    for _ in range(18):  # soft trees behind glass
        tx, ty = rnd.uniform(x, x + w), rnd.uniform(y + h * 0.55, y + h)
        cr.set_source_rgba(*hexrgb(pal[3], 0.35))
        cr.arc(tx, ty, rnd.uniform(40, 90), 0, 2 * math.pi)
        cr.fill()
    cr.set_source_rgba(1, 1, 1, 0.55)
    for _ in range(60):  # droplets on the glass
        dx, dy = rnd.uniform(x, x + w), rnd.uniform(y, y + h)
        cr.arc(dx, dy, rnd.uniform(2, 5), 0, 2 * math.pi)
        cr.fill()
    cr.restore()
    cr.set_source_rgba(*hexrgb("#FFFFFF", 0.9))
    cr.rectangle(x + w / 2 - 7, y, 14, h)
    cr.rectangle(x, y + h / 2 - 7, w, 14)
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[2]))
    cr.rectangle(x - 50, y + h + 22, w + 100, 26)  # sill
    cr.fill()


def m_paper_boat(cr, pal, seed):
    _sky(cr, pal)
    cr.set_source_rgba(*hexrgb(pal[2], 0.75))
    cr.rectangle(0, 700, W, H - 700)
    cr.fill()
    rnd = random.Random(seed)
    cr.set_line_width(3)
    for i in range(14):
        yy = 740 + i * 38
        cr.set_source_rgba(1, 1, 1, 0.35)
        xx = rnd.uniform(-80, 200)
        cr.move_to(xx, yy)
        cr.curve_to(xx + 100, yy - 10, xx + 200, yy + 10, xx + 320, yy)
        cr.stroke()
    bx, by = 360, 720
    cr.set_source_rgba(1, 1, 1, 0.97)
    cr.move_to(bx - 170, by)
    cr.line_to(bx + 170, by)
    cr.line_to(bx + 115, by + 70)
    cr.line_to(bx - 115, by + 70)
    cr.close_path()
    cr.fill()
    cr.set_source_rgba(*hexrgb("#F7F2EA"))
    cr.move_to(bx - 110, by)
    cr.line_to(bx, by - 170)
    cr.line_to(bx + 110, by)
    cr.close_path()
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[5], 0.18))
    cr.set_line_width(2)
    cr.move_to(bx, by - 170)
    cr.line_to(bx, by)
    cr.stroke()


def m_candle(cr, pal, seed):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgba(0, *hexrgb(pal[2]))
    g.add_color_stop_rgba(1, *hexrgb(pal[4]))
    cr.set_source(g)
    cr.paint()
    _glow(cr, 360, 560, 420, "#FFE7B8", 0.55)
    cr.set_source_rgba(*hexrgb(pal[0]))
    cr.rectangle(0, 860, W, H - 860)  # table
    cr.fill()
    cr.set_source_rgba(*hexrgb("#FFF9EE"))
    _round_rect(cr, 320, 600, 80, 260, 10)
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[5], 0.6))
    cr.set_line_width(3)
    cr.move_to(360, 600)
    cr.line_to(360, 578)
    cr.stroke()
    _glow(cr, 360, 540, 70, "#FFD27A", 0.9)
    cr.set_source_rgba(*hexrgb("#FFE9A8"))
    cr.move_to(360, 490)
    cr.curve_to(385, 530, 380, 570, 360, 575)
    cr.curve_to(340, 570, 335, 530, 360, 490)
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[5], 0.12))  # hand-shadow dog on the wall
    cr.arc(560, 330, 60, 0, 2 * math.pi)
    cr.fill()
    cr.move_to(600, 300)
    cr.line_to(640, 250)
    cr.line_to(620, 320)
    cr.fill()
    cr.rectangle(560, 350, 110, 30)
    cr.fill()


def m_phone(cr, pal, seed):
    cr.set_source_rgba(*hexrgb(pal[1]))
    cr.paint()
    cr.set_source_rgba(*hexrgb(pal[0]))
    cr.rectangle(0, 0, W, 760)  # wall
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[4]))
    cr.rectangle(150, 700, 420, 40)  # small shelf
    cr.fill()
    # phone body
    cr.set_source_rgba(*hexrgb(pal[3]))
    cr.move_to(230, 700)
    cr.line_to(270, 560)
    cr.line_to(450, 560)
    cr.line_to(490, 700)
    cr.close_path()
    cr.fill()
    cr.set_source_rgba(*hexrgb("#FFFFFF", 0.9))
    cr.arc(360, 630, 48, 0, 2 * math.pi)
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[3]))
    for k in range(10):
        a = -math.pi * 0.2 + k * 0.52
        cr.arc(360 + 30 * math.cos(a), 630 + 30 * math.sin(a), 6, 0, 2 * math.pi)
        cr.fill()
    # handset
    _round_rect(cr, 230, 515, 260, 46, 22)
    cr.fill()
    # curly wire down to the floor
    cr.set_source_rgba(*hexrgb(pal[5], 0.45))
    cr.set_line_width(3)
    for i in range(240):
        t = i / 240
        x = 240 - 60 * t + 14 * math.cos(t * 60)
        y = 560 + 460 * t + 10 * math.sin(t * 60)
        cr.line_to(x, y)
    cr.stroke()


def m_envelope(cr, pal, seed):
    _sky(cr, pal)
    cr.save()
    cr.translate(360, 620)
    cr.rotate(-0.06)
    cr.set_source_rgba(*hexrgb("#BFD6EE"))  # classic blue inland letter
    cr.rectangle(-250, -160, 500, 320)
    cr.fill()
    cr.set_source_rgba(*hexrgb("#A9C6E6"))
    cr.move_to(-250, -160)
    cr.line_to(0, 30)
    cr.line_to(250, -160)
    cr.close_path()
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[3]))
    cr.rectangle(150, -130, 70, 84)  # stamp
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[5], 0.35))  # handwriting lines
    cr.set_line_width(3)
    for i in range(3):
        cr.move_to(-180, 70 + i * 28)
        cr.curve_to(-120, 60 + i * 28, -40, 80 + i * 28, 40 + i * 20, 70 + i * 28)
        cr.stroke()
    cr.restore()
    # pressed flower peeking out
    cr.set_source_rgba(*hexrgb(pal[2]))
    for k in range(5):
        a = k * 2 * math.pi / 5
        cr.arc(540 + 34 * math.cos(a), 430 + 34 * math.sin(a), 26, 0, 2 * math.pi)
        cr.fill()
    cr.set_source_rgba(*hexrgb("#FFFFFF"))
    cr.arc(540, 430, 16, 0, 2 * math.pi)
    cr.fill()


def m_train_window(cr, pal, seed):
    cr.set_source_rgba(*hexrgb(pal[2]))
    cr.paint()
    x, y, w, h = 90, 260, 540, 560
    cr.save()
    _round_rect(cr, x, y, w, h, 60)
    cr.clip()
    _sky(cr, pal)
    _glow(cr, x + 380, y + 170, 180, pal[3], 0.45)
    _hills(cr, pal, y + 380, 2, seed)
    cr.set_source_rgba(*hexrgb(pal[5], 0.25))
    cr.set_line_width(3)
    for px in (x + 60, x + 300):  # telegraph poles
        cr.move_to(px, y + 300)
        cr.line_to(px, y + 470)
        cr.stroke()
    cr.move_to(x, y + 320)
    cr.curve_to(x + 180, y + 345, x + 360, y + 345, x + w, y + 320)
    cr.stroke()
    cr.restore()
    cr.set_source_rgba(*hexrgb("#FFFFFF", 0.65))  # window bars
    for i in range(1, 4):
        cr.rectangle(x, y + i * h / 4 - 5, w, 10)
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[4]))
    cr.rectangle(0, 860, W, H - 860)
    cr.fill()


def m_kite(cr, pal, seed):
    _sky(cr, pal)
    _glow(cr, 200, 260, 200, "#FFFFFF", 0.5)
    cr.save()
    cr.translate(420, 420)
    cr.rotate(0.25)
    cr.set_source_rgba(*hexrgb(pal[3]))
    cr.move_to(0, -120)
    cr.line_to(95, 0)
    cr.line_to(0, 140)
    cr.line_to(-95, 0)
    cr.close_path()
    cr.fill()
    cr.set_source_rgba(1, 1, 1, 0.6)
    cr.set_line_width(3)
    cr.move_to(0, -120)
    cr.line_to(0, 140)
    cr.move_to(-95, 0)
    cr.line_to(95, 0)
    cr.stroke()
    cr.restore()
    cr.set_source_rgba(*hexrgb(pal[5], 0.4))
    cr.set_line_width(2)
    cr.move_to(400, 560)
    cr.curve_to(330, 800, 200, 900, 120, 1100)
    cr.stroke()
    _hills(cr, pal, 980, 2, seed)


def m_tea(cr, pal, seed):
    cr.set_source_rgba(*hexrgb(pal[1]))
    cr.paint()
    cr.set_source_rgba(*hexrgb(pal[0]))
    cr.rectangle(0, 0, W, 720)
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[4]))
    cr.save()
    cr.translate(360, 830)
    cr.scale(1, 0.28)
    cr.arc(0, 0, 230, 0, 2 * math.pi)  # saucer
    cr.restore()
    cr.fill()
    cr.set_source_rgba(*hexrgb("#FFFFFF"))
    cr.move_to(220, 610)
    cr.curve_to(220, 760, 260, 820, 360, 820)
    cr.curve_to(460, 820, 500, 760, 500, 610)
    cr.close_path()
    cr.fill()
    cr.set_line_width(22)
    cr.arc(510, 690, 48, -math.pi / 2, math.pi / 2)
    cr.stroke()
    cr.set_source_rgba(*hexrgb("#D9A877"))
    cr.save()
    cr.translate(360, 612)
    cr.scale(1, 0.16)
    cr.arc(0, 0, 138, 0, 2 * math.pi)  # chai
    cr.restore()
    cr.fill()
    cr.set_source_rgba(*hexrgb(pal[5], 0.18))
    cr.set_line_width(6)
    for dx in (-40, 10, 60):  # steam
        cr.move_to(360 + dx, 570)
        cr.curve_to(330 + dx, 500, 390 + dx, 450, 355 + dx, 380)
        cr.stroke()


MOTIFS = {
    "sun_hills": m_sun_hills, "terrace_stars": m_terrace_stars,
    "window_rain": m_window_rain, "paper_boat": m_paper_boat, "candle": m_candle,
    "phone": m_phone, "envelope": m_envelope, "train_window": m_train_window,
    "kite": m_kite, "tea": m_tea,
}


def paint_scene(motif, palette, seed=0):
    """Return an HxWx3 uint8 BGR image of a pastel scene."""
    pal = PALETTES.get(palette, PALETTES["peach"])
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    MOTIFS.get(motif, m_sun_hills)(cr, pal, seed)
    # soft vignette so the eye settles in the middle
    g = cairo.RadialGradient(W / 2, H * 0.45, H * 0.3, W / 2, H * 0.45, H * 0.8)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, *hexrgb(pal[5], 0.18))
    cr.set_source(g)
    cr.paint()
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    return arr[:, :, :3]  # cairo ARGB32 little-endian = BGRA


def ai_image(client, prompt, palette):
    """Ask Gemini for a painted 9:16 picture. Returns BGR uint8 or None."""
    import io
    import cv2
    from PIL import Image
    style = (f"Soft pastel gouache illustration, {palette} colour palette, gentle film grain, "
             "Studio-Ghibli-like calm, India 1990s, warm nostalgic, vertical 9:16, "
             "lots of empty space in the lower third, absolutely no text or letters. ")
    try:
        from google.genai import types
        resp = client.models.generate_content(
            model=settings.GEMINI_IMAGE_MODEL,
            contents=style + prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio="9:16"),
            ),
        )
        for part in resp.candidates[0].content.parts:
            if getattr(part, "inline_data", None) and part.inline_data.data:
                img = Image.open(io.BytesIO(part.inline_data.data)).convert("RGB")
                img = img.resize((W, H))
                return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    except Exception as e:  # never let one picture stop the video
        print(f"  (Gemini image failed, drawing it instead: {e})")
    return None
