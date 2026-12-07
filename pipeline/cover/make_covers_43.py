"""4:3 covers in two looks, built around a gpt-image-2 scene sticker per episode.

  cute     pastel paper, candy-coloured rounded title, cloud bubble, keyword card
  classic  the series look: grid paper, blue hand-lettered title, marker topic, category strip, blueprint disc

Usage:
  .venv/bin/python pipeline/cover/make_covers_43.py                 # episodes 2-6, both looks
  .venv/bin/python pipeline/cover/make_covers_43.py --only 4 --look cute

Scene art comes from build/cover_art/epNN_raw.png (generated on white, see build/cover_art/gen_all.sh); the white
backdrop is removed here by flood-filling from the borders. All lettering is drawn here, never by the image model.
Layout numbers are in 1440x1080 units, drawn at 2x.
"""

import argparse
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_covers as mc  # noqa: E402
from make_covers import (BLUE, GREEN, HANNOTATE, INK, MARKER, NAVY, ORANGE, PURPLE, ROOT, SS, TEAL, VINE,  # noqa: E402
                         YUANTI, paste, px, rounded, shadow_of, text_layer)

W, H = 1440, 1080
CREAM = (255, 250, 241)
PINK = (247, 140, 170)
LAVENDER = (176, 146, 228)
MINT = (96, 198, 170)
SKY = (150, 200, 240)
BUTTER = (255, 214, 120)
CANDY = [PINK, LAVENDER, MINT, MINT, PINK]

EPISODES = {
    2: dict(n="一", topic="外力驱动", hook="弹簧、阻尼、噪声，以一朵蘑菇为例", keys="弹簧 · 阻尼 · 噪声", col=GREEN,
            pastel=(255, 196, 140), art=dict(w=800, x=1040, bottom=1050)),
    3: dict(n="二", topic="节奏与约束", hook="行波、Verlet、距离约束，以一只毛毛虫为例", keys="行波 · Verlet · 约束",
            col=GREEN, pastel=(170, 222, 150), art=dict(w=800, x=1050, bottom=1088)),
    4: dict(n="三", topic="目标驱动", hook="IK、余弦定理、FABRIK，以一只变色龙为例", keys="IK · 余弦定理 · FABRIK",
            col=ORANGE, pastel=(255, 200, 150), art=dict(w=820, x=1018, bottom=1000)),
    5: dict(n="四", topic="群体涌现", hook="三条本地规则加空间网格，以一群小鱼为例", keys="三条规则 · 空间网格",
            col=PURPLE, pastel=(200, 180, 240), art=dict(w=780, x=1050, bottom=1010), disc=False),
    6: dict(n="五", topic="结构生长", hook="L-system 语法和海龟栈，以一根藤蔓为例", keys="L-system · 海龟栈",
            col=VINE, pastel=(180, 225, 160), art=dict(w=800, x=1050, bottom=1040)),
    # specials ("番外") reuse the same layouts; key 7 is only a slot, files are named by "name"
    7: dict(name="sp01", raw="sp01", badge="合集 · 番外篇", n="番外", topic="数据驱动", label=("番外：数据驱动", "番外 · 数据驱动"),
            hook="规则写不出来，就让数据来学", keys="动作匹配 · 强化学习", col=ORANGE, pastel=(214, 196, 245),
            art=dict(w=800, x=1050, bottom=1020), disc=True,
            chips=[("动作匹配", BLUE), ("强化学习", ORANGE), ("扩散模型", PURPLE)]),
}


def stem(ep):
    return EPISODES[ep].get("name", f"ep{ep:02d}")


def badge_of(ep):
    return EPISODES[ep].get("badge", f"合集 · 第 {ep} 集")


def title_line(cfg, classic):
    if "label" in cfg:
        return cfg["label"][0 if classic else 1]
    return f"第{cfg['n']}类：{cfg['topic']}" if classic else f"第{cfg['n']}类 · {cfg['topic']}"


def canvas_of(color):
    return Image.new("RGBA", (px(W), px(H)), color + (255,))


# ---------- scene sticker ----------

def cutout(ep):
    """Scene art with the white backdrop removed and a fresh white sticker rim; cropped to its box."""
    img = Image.open(ROOT / f"build/cover_art/{EPISODES[ep].get('raw', f'ep{ep:02d}')}_raw.png").convert("RGB")
    a = np.asarray(img).astype(np.int16)
    white = np.pad(a.min(axis=2) >= 232, 1, constant_values=True)
    m = Image.fromarray(np.where(white, 255, 0).astype(np.uint8)).copy()  # floodfill is a no-op on the array view
    ImageDraw.floodfill(m, (0, 0), 128)
    bg = (np.array(m) == 128)[1:-1, 1:-1]
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    rgba = img.convert("RGBA")
    rgba.putalpha(alpha)
    return rgba.crop(alpha.getbbox()), alpha.getbbox(), img.size


def sticker_layer(ep, look, spec=None):
    art, box, size = cutout(ep)
    spec = spec or EPISODES[ep]["art"]
    k = px(spec["w"]) / art.width
    art = art.resize((px(spec["w"]), round(art.height * k)), Image.LANCZOS)
    pad = px(30)
    lay = Image.new("RGBA", (art.width + 2 * pad, art.height + 2 * pad), (0, 0, 0, 0))
    lay.alpha_composite(art, (pad, pad))
    rim_a = lay.getchannel("A").filter(ImageFilter.MaxFilter(px(7) * 2 + 1)).filter(ImageFilter.GaussianBlur(px(1)))
    rim = Image.new("RGBA", lay.size, (255, 255, 255, 0))
    rim.putalpha(rim_a)
    out = Image.alpha_composite(rim, lay)
    # art that was cut by the source frame should stay flush with the cover edge instead of growing a rim there
    if box[3] >= size[1] - 2:
        out = out.crop((0, 0, out.width, out.height - pad - px(7)))
    if box[1] <= 2:
        out = out.crop((0, pad + px(7), out.width, out.height))
    return out, rim


def place_sticker(canvas, ep, look):
    lay, rim = sticker_layer(ep, look)
    spec = EPISODES[ep]["art"]
    x = spec["x"] - lay.width / SS / 2
    if "top" in spec:
        y = spec["top"]
    else:
        y = spec["bottom"] - lay.height / SS
    sh = shadow_of(lay, 12, 0.32 if look == "classic" else 0.22, (60, 50, 90) if look == "cute" else (30, 40, 70))
    paste(canvas, sh, x + 8, y + 12)
    paste(canvas, lay, x, y)


# ---------- cute look ----------

def cute_background(ep):
    c = canvas_of(CREAM)
    d = ImageDraw.Draw(c)
    for yy in range(18, H, 34):
        for xx in range(18 + (17 if (yy // 34) % 2 else 0), W, 34):
            r = px(2.6)
            d.ellipse((px(xx) - r, px(yy) - r, px(xx) + r, px(yy) + r), fill=(246, 222, 214, 255))
    # soft pastel halo behind the scene
    halo = Image.new("RGBA", (px(1100), px(1100)), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((px(100), px(100), px(1000), px(1000)), fill=EPISODES[ep]["pastel"] + (110,))
    halo = halo.filter(ImageFilter.GaussianBlur(px(30)))
    paste(c, halo, 1050, 560, anchor="mm")
    # pastel clouds in the bottom-left corner
    cl = Image.new("RGBA", c.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(cl)
    for cx, cy, r, col in [(60, 1060, 150, (205, 232, 246)), (230, 1090, 130, (205, 232, 246)),
                           (380, 1110, 110, (205, 232, 246)), (-20, 960, 110, (222, 240, 250))]:
        dc.ellipse((px(cx - r), px(cy - r), px(cx + r), px(cy + r)), fill=col + (255,))
    c.alpha_composite(cl)
    return c


def star_shape(cx, cy, r, inner=0.48, n=5, rot=-90):
    pts = []
    for i in range(2 * n):
        rr = r if i % 2 == 0 else r * inner
        a = math.radians(rot + i * 180 / n)
        pts.append((px(cx + rr * math.cos(a)), px(cy + rr * math.sin(a))))
    return pts


def sparkle_shape(cx, cy, r):
    return star_shape(cx, cy, r, inner=0.28, n=4, rot=-90)


def cute_decor(c, seed):
    d = ImageDraw.Draw(c)
    rnd = random.Random(seed)
    spots = [(470, 70, 26, "star", BUTTER), (585, 130, 18, "spark", MINT), (40, 330, 22, "spark", BUTTER),
             (610, 520, 24, "star", BUTTER), (555, 610, 16, "spark", SKY), (60, 600, 20, "star", PINK),
             (690, 60, 16, "spark", PINK), (1380, 120, 22, "star", (170, 220, 240)), (1300, 50, 18, "spark", BUTTER),
             (640, 860, 20, "spark", MINT), (590, 980, 24, "star", PINK), (1395, 690, 16, "spark", BUTTER)]
    for x, y, r, kind, col in spots:
        x += rnd.uniform(-6, 6)
        pts = star_shape(x, y, r) if kind == "star" else sparkle_shape(x, y, r)
        d.polygon(pts, fill=col + (255,), outline=(255, 255, 255, 255), width=px(3))
    for x, y in [(75, 900), (620, 760)]:
        for i in range(5):
            a = math.radians(i * 72 - 90)
            r = 15
            d.ellipse((px(x + 16 * math.cos(a) - r), px(y + 16 * math.sin(a) - r),
                       px(x + 16 * math.cos(a) + r), px(y + 16 * math.sin(a) + r)), fill=(250, 190, 205, 255))
        d.ellipse((px(x - 8), px(y - 8), px(x + 8), px(y + 8)), fill=BUTTER + (255,))


def candy_title(c, x, y, size):
    """'程序化' over '动画', one pastel per character, white outline and a blush outer outline."""
    rows = [("程序化", 0), ("动画", 3)]
    for r, (txt, off) in enumerate(rows):
        cx = x
        for i, ch in enumerate(txt):
            col = CANDY[off + i]
            outer, pad = text_layer(ch, YUANTI, size, (248, 196, 212), stroke=22, stroke_fill=(248, 196, 212), bold=2)
            face, _ = text_layer(ch, YUANTI, size, col, stroke=11, bold=2)
            yy = y + r * (size * 1.12) + (6 if i % 2 else -4)
            paste(c, shadow_of(outer, 8, 0.25, (200, 120, 150)), cx - pad / SS + 5, yy - pad / SS + 10)
            paste(c, outer, cx - pad / SS, yy - pad / SS)
            paste(c, face, cx - pad / SS, yy - pad / SS)
            cx += size * 1.02


def cute_badge(c, txt, col):
    t, pad = text_layer(txt, YUANTI, 34, (110, 80, 60))
    tw, th = t.width / SS - 2 * pad / SS, t.height / SS - 2 * pad / SS
    pill = rounded((tw + 60, th + 26), (th + 26) / 2, col + (255,), outline=(255, 255, 255, 255), width=4)
    paste(c, shadow_of(pill, 6, 0.2, (200, 140, 100)), 52 + 3, 46 + 6)
    paste(c, pill, 52, 46)
    paste(c, t, 52 + 30 - pad / SS, 46 + 13 - pad / SS - 2)


def cloud_bubble(c, txt, x, y):
    t, pad = text_layer(txt, YUANTI, 54, (80, 70, 90), bold=1.2)
    tw, th = t.width / SS - 2 * pad / SS, t.height / SS - 2 * pad / SS
    w, h = tw + 110, th + 70
    lay = Image.new("RGBA", (px(w + 60), px(h + 60)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)

    def blob(grow, col):
        o = 30
        d.rounded_rectangle((px(o + 14 - grow), px(o + 8 - grow), px(o + w - 14 + grow), px(o + h - 8 + grow)),
                            px(h / 2), fill=col)
        n = int(w / 46)
        for i in range(n + 1):
            bx = o + 22 + (w - 44) * i / n
            for by in (o + 8, o + h - 8):
                r = 22 + grow
                d.ellipse((px(bx - r), px(by - r), px(bx + r), px(by + r)), fill=col)

    blob(9, (247, 196, 212, 255))
    blob(4, (255, 255, 255, 255))
    blob(0, (255, 248, 238, 255))
    paste(c, shadow_of(lay, 8, 0.2, (200, 130, 160)), x - 30 + 4, y - 30 + 9)
    paste(c, lay, x - 30, y - 30)
    paste(c, t, x + 55 - pad / SS, y + 35 - pad / SS - 3)


def keyword_card(c, txt, x, y):
    t, pad = text_layer(txt, YUANTI, 38, (196, 80, 110))
    tw, th = t.width / SS - 2 * pad / SS, t.height / SS - 2 * pad / SS
    w, h = max(330, tw + 90), th + 70
    outer = rounded((w, h), 26, (255, 255, 255, 255), outline=(170, 196, 228, 255), width=4)
    inner = rounded((w - 28, h - 28), 18, (255, 246, 246, 255), outline=(246, 186, 200, 255), width=3)
    outer.alpha_composite(inner, (px(14), px(14)))
    paste(c, shadow_of(outer, 8, 0.2, (120, 140, 190)), x + 4, y + 9)
    paste(c, outer, x, y)
    paste(c, t, x + w / 2 - tw / 2 - pad / SS, y + 35 - pad / SS - 3)
    d = ImageDraw.Draw(c)
    hx, hy, r = x + w - 22, y + 18, 16
    heart = [(px(hx + r * 1.0 * math.sin(a) ** 3), px(hy - r * (0.8125 * math.cos(a) - 0.3125 * math.cos(2 * a)
              - 0.125 * math.cos(3 * a) - 0.0625 * math.cos(4 * a)) * 1.1)) for a in np.linspace(0, 2 * math.pi, 60)]
    d.polygon(heart, fill=(240, 120, 150, 255), outline=(255, 255, 255, 255), width=px(3))


def make_cute(ep):
    cfg = EPISODES[ep]
    c = cute_background(ep)
    cute_decor(c, ep)
    place_sticker(c, ep, "cute")
    cute_badge(c, badge_of(ep), BUTTER)
    candy_title(c, 46, 140, 182)
    cloud_bubble(c, title_line(cfg, False), 64, 600)
    keyword_card(c, cfg["keys"], 92, 790)
    return c


# ---------- relaxed cute look: the generated scene is the whole backdrop ----------

RELAXED = {2: dict(s=1.0, dx=60, align="bottom"), 3: dict(s=0.85, dx=216, align="bottom"),
           4: dict(s=0.9, dx=150, align="bottom"), 5: dict(s=0.93, dx=100, align="bottom"),
           6: dict(s=0.92, dx=130, align="top")}


def ramp(n, length):
    k = np.clip(np.arange(n) / max(1, length), 0, 1)
    return k * k * (3 - 2 * k)


def relaxed_backdrop(ep):
    """The full-bleed scene shifted right; whatever it leaves uncovered is the same cream with the same dots, and
    every exposed edge of the scene fades out softly so there is no seam."""
    spec = RELAXED[ep]
    art = Image.open(ROOT / f"build/cover_art/ep{ep:02d}_relaxed_raw.png").convert("RGB")
    w = px(W * spec["s"])
    art = art.resize((w, round(art.height * w / art.width)), Image.LANCZOS)
    a = np.asarray(art)
    base = tuple(int(v) for v in np.median(a[:, : px(20)].reshape(-1, 3), axis=0))
    c = canvas_of(base)
    d = ImageDraw.Draw(c)
    dot = tuple(int(v) for v in np.clip(np.array(base) - np.array([6, 24, 22]), 0, 255))
    for yy in range(18, H, 34):
        for xx in range(18 + (17 if (yy // 34) % 2 else 0), W, 34):
            r = px(2.4)
            d.ellipse((px(xx) - r, px(yy) - r, px(xx) + r, px(yy) + r), fill=dot + (255,))
    x0 = px(spec["dx"])
    y0 = 0 if spec["align"] == "top" else px(H) - art.height
    alpha = np.ones((art.height, art.width))
    fade = px(200)
    if x0 > 0:
        alpha *= ramp(art.width, fade)[None, :]
    if y0 > 0:
        alpha *= ramp(art.height, fade * 0.7)[:, None]
    if y0 + art.height < px(H) - 1:
        alpha *= ramp(art.height, fade * 0.7)[::-1][:, None]
    rgba = art.convert("RGBA")
    rgba.putalpha(Image.fromarray((alpha * 255).astype(np.uint8)))
    c.alpha_composite(rgba, (x0, y0))
    return c


def make_relaxed(ep):
    cfg = EPISODES[ep]
    c = relaxed_backdrop(ep)
    cute_badge(c, badge_of(ep), BUTTER)
    candy_title(c, 46, 140, 182)
    cloud_bubble(c, title_line(cfg, False), 64, 600)
    keyword_card(c, cfg["keys"], 92, 790)
    return c


# ---------- classic look ----------

def classic_background():
    c = canvas_of(mc.PAPER)
    d = ImageDraw.Draw(c)
    for x in range(0, W, 48):
        d.line((px(x), 0, px(x), px(H)), fill=mc.GRID, width=px(1.4))
    for y in range(0, H, 48):
        d.line((0, px(y), px(W), px(y)), fill=mc.GRID, width=px(1.4))
    return c


def blue_title(c, x, y, size):
    for r, txt in enumerate(["程序化", "动画"]):
        yy = y + r * size * 1.18
        face, _ = text_layer(txt, HANNOTATE, size, BLUE, stroke=16, spacing=2, bold=4)
        depth, _ = text_layer(txt, HANNOTATE, size, NAVY, stroke=16, stroke_fill=NAVY, spacing=2)
        paste(c, shadow_of(depth, 9, 0.3), x + 10, yy + 18, angle=1.5)
        paste(c, depth, x + 7, yy + 9, angle=1.5)
        paste(c, face, x, yy, angle=1.5)
        if r == 0:
            sw = Image.new("RGBA", (px(560), px(50)), (0, 0, 0, 0))
            d = ImageDraw.Draw(sw)
            pts = [(px(8 + 540 * i / 50), px(28 - 10 * math.sin(math.pi * i / 50) + 4 * math.sin(i * 0.6)))
                   for i in range(51)]
            for i in range(50):
                d.line((pts[i], pts[i + 1]), fill=ORANGE + (255,), width=px(6 + 7 * math.sin(math.pi * i / 50)))
            paste(c, sw, x + 20, yy + size * 1.42, angle=1.5)


def classic_badge(c, txt, col):
    t, pad = text_layer(txt, YUANTI, 36, (255, 255, 255))
    tw, th = t.width / SS - 2 * pad / SS, t.height / SS - 2 * pad / SS
    pill = rounded((tw + 56, th + 26), (th + 26) / 2, col + (255,))
    paste(c, shadow_of(pill, 6, 0.25), 56 + 3, 44 + 6)
    paste(c, pill, 56, 44)
    paste(c, t, 56 + 28 - pad / SS, 44 + 13 - pad / SS - 2)


def classic_topic(c, cfg):
    t, pad = text_layer(title_line(cfg, True), YUANTI, 70, INK, spacing=1)
    tw, th = t.width / SS - 2 * pad / SS, t.height / SS - 2 * pad / SS
    mark = rounded((tw + 40, th * 0.62), 14, MARKER + (255,))
    paste(c, mark, 56 - 20, 572 + th * 0.36, angle=0.8)
    paste(c, t, 56 - pad / SS, 572 - pad / SS)
    h, pad = text_layer(cfg["hook"], YUANTI, 30, (88, 92, 108))
    paste(c, h, 60 - pad / SS, 682 - pad / SS)


def classic_chips(c, current):
    items = [("外力驱动", BLUE, [("mushroom", 50, 0, 0)]),
             ("节奏与约束", GREEN, [("cat_seg", 26, -28, 5), ("cat_seg", 26, -11, -1), ("cat_seg", 26, 6, 5),
                               ("cat_head", 30, 26, -3)]),
             ("目标驱动", ORANGE, [("chameleon", 40, 0, 2)]),
             ("群体涌现", PURPLE, [("fish_orange", 24, -18, -12), ("fish_blue", 24, 16, 1), ("fish_orange", 24, -12, 16)]),
             ("结构生长", VINE, [("twig", 48, -4, 3), ("bud", 28, 17, -12)])]
    cw, ch, gap, x0, y0 = 112, 146, 10, 56, 790
    for i, (name, col, sprites) in enumerate(items):
        x = x0 + i * (cw + gap)
        on = i == current
        y = y0 - (10 if on else 0)
        if on:
            glow = rounded((cw + 20, ch + 20), 28, (255, 214, 90, 255))
            paste(c, shadow_of(glow, 10, 0.3), x - 10 + 3, y - 10 + 8)
            paste(c, glow, x - 10, y - 10)
        card = rounded((cw, ch), 20, (255, 255, 255, 255), outline=col + (255,), width=5)
        for nm, hgt, dx, dy in sprites:
            sp = mc.sprite(nm, hgt)
            card.alpha_composite(sp, (px(cw / 2 + dx) - sp.width // 2, px(58 + dy) - sp.height // 2))
        txt, pad = text_layer(name, YUANTI, 20, col)
        card.alpha_composite(txt, (card.width // 2 - txt.width // 2, px(106) - pad))
        if not on:
            card.putalpha(card.split()[3].point(lambda v: int(v * 0.5)))
        paste(c, card, x, y)


def special_chips(c, chips):
    """Specials: three plain chips instead of the five-category strip."""
    cw, ch, gap, x0, y0 = 176, 120, 16, 56, 790
    for i, (name, col) in enumerate(chips):
        x = x0 + i * (cw + gap)
        card = rounded((cw, ch), 22, (255, 255, 255, 255), outline=col + (255,), width=5)
        txt, pad = text_layer(name, YUANTI, 34, col)
        card.alpha_composite(txt, (card.width // 2 - txt.width // 2, card.height // 2 - txt.height // 2))
        paste(c, shadow_of(card, 8, 0.22), x + 3, y0 + 8)
        paste(c, card, x, y0)


def classic_disc(c, cx, cy, r):
    n = px(2 * r)
    disc_bg = Image.new("RGB", (n, n))
    g = ImageDraw.Draw(disc_bg)
    top, bot = (58, 112, 196), (26, 54, 120)
    for yy in range(n):
        k = yy / (n - 1)
        g.line((0, yy, n, yy), fill=tuple(round(a + (b - a) * k) for a, b in zip(top, bot)))
    lines = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(lines)
    for i in range(0, 2 * r, 44):
        d.line((px(i), 0, px(i), n), fill=(255, 255, 255, 30), width=px(1.5))
        d.line((0, px(i), n, px(i)), fill=(255, 255, 255, 30), width=px(1.5))
    disc_bg = Image.alpha_composite(disc_bg.convert("RGBA"), lines)
    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, n - 1, n - 1), fill=255)
    disc = Image.new("RGBA", (px(2 * r + 60), px(2 * r + 60)), (0, 0, 0, 0))
    d = ImageDraw.Draw(disc)
    d.ellipse((px(30 - 20), px(30 - 20), px(2 * r + 30 + 20), px(2 * r + 30 + 20)), fill=TEAL + (255,))
    d.ellipse((px(30 - 9), px(30 - 9), px(2 * r + 30 + 9), px(2 * r + 30 + 9)), fill=(255, 255, 255, 255))
    disc.paste(disc_bg, (px(30), px(30)), mask)
    paste(c, shadow_of(disc, 14, 0.32), cx + 8, cy + 12, anchor="mm")
    paste(c, disc, cx, cy, anchor="mm")


def make_classic(ep):
    cfg = EPISODES[ep]
    c = classic_background()
    if cfg.get("disc", True):
        classic_disc(c, 1065, 530, 370)
    place_sticker(c, ep, "classic")
    classic_badge(c, badge_of(ep), cfg["col"])
    blue_title(c, 40, 100, 150)
    classic_topic(c, cfg)
    if "chips" in cfg:
        special_chips(c, cfg["chips"])
    else:
        classic_chips(c, ep - 2)
    return c


def make(ep, look):
    c = {"cute": make_cute, "classic": make_classic, "relaxed": make_relaxed}[look](ep)
    out = c.convert("RGB").resize((W, H), Image.LANCZOS)
    d = ROOT / "build/covers_43" / look
    d.mkdir(parents=True, exist_ok=True)
    out.save(d / f"{stem(ep)}_cover.png")
    out.save(d / f"{stem(ep)}_cover.jpg", quality=93)
    print("wrote", d / f"{stem(ep)}_cover.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", type=int)
    ap.add_argument("--look", choices=["cute", "classic", "relaxed"])
    args = ap.parse_args()
    for n in ([args.only] if args.only else sorted(EPISODES)):
        for look in ([args.look] if args.look else ["cute", "classic"]):
            make(n, look)
