"""Series covers: the presenter, the series title, and one clear topic per episode.

Usage:
  .venv/bin/python pipeline/cover/make_covers.py            # all episodes -> build/covers/epNN_cover.{png,jpg}
  .venv/bin/python pipeline/cover/make_covers.py --only 2

Everything is drawn at 2x and downsampled. Layout numbers are in 1920x1080 units.
"""

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
W, H, SS = 1920, 1080, 2

HANNOTATE = ("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/"
             "00bfc46ccb002b730e29def5116e0a571fb617d8.asset/AssetData/Hannotate.ttc", 2)
YUANTI = ("/System/Library/Fonts/Supplemental/Yuanti.ttc", 2)
YUANTI_ALT = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8"

INK = (45, 45, 52)
BLUE = (43, 91, 168)
NAVY = (22, 44, 96)
ORANGE = (232, 131, 58)
GREEN = (58, 157, 93)
RED = (217, 72, 59)
PURPLE = (140, 90, 190)
VINE = (60, 140, 80)
TEAL = (57, 197, 187)
PAPER = (250, 248, 242)
GRID = (226, 231, 238)
MARKER = (255, 222, 96)


def px(v):
    return int(round(v * SS))


def font(spec, size):
    path, idx = spec
    if not Path(path).exists() and spec is YUANTI:
        path = next(str(p) for p in Path(YUANTI_ALT).glob("*/AssetData/Yuanti.ttc"))
    return ImageFont.truetype(path, px(size), index=idx)


def text_layer(txt, spec, size, fill, stroke=0, stroke_fill=(255, 255, 255), spacing=0, bold=0):
    """Tight RGBA layer with the text; returns (layer, padding) so callers can align on the glyph box.

    `bold` thickens the glyphs themselves by that many units; `stroke` is the outline measured from the plain glyph.
    """
    f = font(spec, size)
    sw = px(stroke)
    pad = sw + px(8)
    widths = [f.getlength(ch) + px(spacing) for ch in txt]
    asc, desc = f.getmetrics()
    img = Image.new("RGBA", (int(sum(widths)) + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = pad
    if sw:  # strokes first so neighbouring glyph outlines never cover a fill
        for ch, w in zip(txt, widths):
            d.text((x, pad), ch, font=f, fill=stroke_fill + (255,), stroke_width=sw, stroke_fill=stroke_fill + (255,))
            x += w
    x = pad
    for ch, w in zip(txt, widths):
        d.text((x, pad), ch, font=f, fill=fill + (255,), stroke_width=px(bold), stroke_fill=fill + (255,))
        x += w
    return img, pad


def shadow_of(layer, blur, opacity, color=(30, 40, 70)):
    a = layer.getchannel("A").filter(ImageFilter.GaussianBlur(px(blur))).point(lambda v: int(v * opacity))
    out = Image.new("RGBA", layer.size, color + (0,))
    out.putalpha(a)
    return out


def paste(canvas, layer, x, y, angle=0.0, anchor="lt"):
    """Composite `layer` with its anchor point at (x, y) in layout units, optionally rotated about its centre."""
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
    ox = {"l": 0, "m": layer.width / 2, "r": layer.width}[anchor[0]]
    oy = {"t": 0, "m": layer.height / 2, "b": layer.height}[anchor[1]]
    canvas.alpha_composite(layer, (int(px(x) - ox), int(px(y) - oy)))


def rounded(size, radius, fill, outline=None, width=0):
    img = Image.new("RGBA", (px(size[0]), px(size[1])), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, img.width - 1, img.height - 1), px(radius), fill=fill,
                                          outline=outline, width=px(width))
    return img


def sprite(name, height):
    img = Image.open(ROOT / f"assets/sprites/{name}.png").convert("RGBA")
    k = px(height) / img.height
    return img.resize((max(1, round(img.width * k)), px(height)), Image.NEAREST)


def background():
    bg = Image.new("RGBA", (W * SS, H * SS), PAPER + (255,))
    d = ImageDraw.Draw(bg)
    for x in range(0, W, 48):
        d.line((px(x), 0, px(x), H * SS), fill=GRID, width=px(1.4))
    for y in range(0, H, 48):
        d.line((0, px(y), W * SS, px(y)), fill=GRID, width=px(1.4))
    return bg


def portal(canvas, cx, cy, r, ring):
    """A deep-blue blueprint disc behind the presenter: her teal reads against it and it echoes the title colour."""
    n = px(2 * r)
    disc_bg = Image.new("RGB", (n, n))
    top, bot = (58, 112, 196), (26, 54, 120)
    grad = ImageDraw.Draw(disc_bg)
    for y in range(n):
        k = y / (n - 1)
        grad.line((0, y, n, y), fill=tuple(round(a + (b - a) * k) for a, b in zip(top, bot)))
    lines = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(lines)
    for i in range(0, 2 * r, 48):
        d.line((px(i), 0, px(i), n), fill=(255, 255, 255, 30), width=px(1.6))
        d.line((0, px(i), n, px(i)), fill=(255, 255, 255, 30), width=px(1.6))
    for row, (y0, amp, wl, alpha) in enumerate([(92, 26, 150, 120), (150, 16, 96, 70)]):
        pts = [(px(x), px(y0 + amp * math.sin(x / wl * 2 * math.pi + row))) for x in range(0, 2 * r, 6)]
        d.line(pts, fill=(255, 255, 255, alpha), width=px(5), joint="curve")
    disc_bg = Image.alpha_composite(disc_bg.convert("RGBA"), lines)
    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, n - 1, n - 1), fill=255)
    disc = Image.new("RGBA", (px(2 * r + 80), px(2 * r + 80)), (0, 0, 0, 0))
    d = ImageDraw.Draw(disc)
    d.ellipse((px(40 - 24), px(40 - 24), px(2 * r + 40 + 24), px(2 * r + 40 + 24)), fill=ring + (255,))
    d.ellipse((px(40 - 11), px(40 - 11), px(2 * r + 40 + 11), px(2 * r + 40 + 11)), fill=(255, 255, 255, 255))
    disc.paste(disc_bg, (px(40), px(40)), mask)
    paste(canvas, shadow_of(disc, 16, 0.35), cx + 8, cy + 14, anchor="mm")
    paste(canvas, disc, cx, cy, anchor="mm")


def presenter(canvas, pose, cx, scale):
    """Presenter bust as a white-rimmed sticker standing on the bottom edge."""
    img = Image.open(ROOT / f"assets/pilot/presenter/{pose}.png").convert("RGBA")
    box = img.getchannel("A").getbbox()
    img = img.crop(box)
    img = img.resize((px(img.width * scale), px(img.height * scale)), Image.LANCZOS)
    pad = px(40)
    layer = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
    layer.alpha_composite(img, (pad, pad))
    a = layer.getchannel("A")
    rim = a.filter(ImageFilter.MaxFilter(px(9) * 2 + 1)).filter(ImageFilter.GaussianBlur(px(1)))
    white = Image.new("RGBA", layer.size, (255, 255, 255, 0))
    white.putalpha(rim)
    sticker = Image.alpha_composite(white, layer)
    y = H + 12 + pad / SS  # the bust's flat cut sits just below the frame
    paste(canvas, shadow_of(white, 14, 0.45), cx + 10, y + 12, anchor="mb")
    paste(canvas, sticker, cx, y, anchor="mb")


def title_block(canvas, badge, badge_col, topic, hook):
    # series badge
    txt, pad = text_layer(badge, YUANTI, 44, (255, 255, 255))
    tw, th = txt.width / SS - 2 * pad / SS, txt.height / SS - 2 * pad / SS
    pill = rounded((tw + 68, th + 30), (th + 30) / 2, badge_col + (255,))
    paste(canvas, shadow_of(pill, 6, 0.25), 90 + 3, 62 + 6)
    paste(canvas, pill, 90, 62)
    paste(canvas, txt, 90 + 34 - pad / SS, 62 + 15 - pad / SS - 2)

    # series title: the biggest thing on the cover
    size, ang = 196, 2.2
    face, _ = text_layer("程序化动画", HANNOTATE, size, BLUE, stroke=19, spacing=2, bold=4.5)
    depth, _ = text_layer("程序化动画", HANNOTATE, size, NAVY, stroke=19, stroke_fill=NAVY, spacing=2)
    paste(canvas, shadow_of(depth, 10, 0.3), 60 + 12, 138 + 22, angle=ang)
    paste(canvas, depth, 60 + 9, 138 + 11, angle=ang)
    paste(canvas, face, 60, 138, angle=ang)
    swoosh = Image.new("RGBA", (px(900), px(60)), (0, 0, 0, 0))
    d = ImageDraw.Draw(swoosh)
    pts = [(px(10 + 880 * i / 60), px(34 - 14 * math.sin(math.pi * i / 60) + 5 * math.sin(i * 0.5))) for i in range(61)]
    for i in range(60):
        d.line((pts[i], pts[i + 1]), fill=ORANGE + (255,), width=px(7 + 9 * math.sin(math.pi * i / 60)))
    for p in pts:
        d.ellipse((p[0] - px(3.5), p[1] - px(3.5), p[0] + px(3.5), p[1] + px(3.5)), fill=ORANGE + (255,))
    paste(canvas, swoosh, 96, 430, angle=ang)

    # episode topic on a marker stroke
    txt, pad = text_layer(topic, YUANTI, 104, INK, spacing=2)
    tw, th = txt.width / SS - 2 * pad / SS, txt.height / SS - 2 * pad / SS
    mark = rounded((tw + 56, th * 0.62), 18, MARKER + (255,))
    paste(canvas, mark, 92 - 28, 522 + th * 0.36, angle=1.0)
    paste(canvas, txt, 92 - pad / SS, 522 - pad / SS)

    txt, pad = text_layer(hook, YUANTI, 44, (88, 92, 108))
    paste(canvas, txt, 96 - pad / SS, 680 - pad / SS)


def timeline_card(canvas):
    """Episode 1: an editor timeline with nothing on it, stamped 'keyframes: 0'."""
    x, y, w, h = 90, 770, 840, 250
    card = rounded((w, h), 26, (255, 255, 255, 255), outline=INK + (255,), width=5)
    d = ImageDraw.Draw(card)
    f = font(YUANTI, 30)
    d.text((px(30), px(20)), "时间轴", font=f, fill=INK + (255,))
    for i in range(25):
        tx = px(190 + i * 25.5)
        d.line((tx, px(30 if i % 5 else 22), tx, px(52)), fill=(150, 150, 160, 255), width=px(3))
    d.line((px(24), px(68), px(w - 24), px(68)), fill=(205, 208, 216, 255), width=px(3))
    for row, name in enumerate(["mushroom", "cat_head", "fish_orange"]):
        cy = 108 + row * 52
        icon = sprite(name, 40)
        card.alpha_composite(icon, (px(62) - icon.width // 2, px(cy) - icon.height // 2))
        d.rounded_rectangle((px(190), px(cy - 14), px(w - 34), px(cy + 14)), px(14), fill=(238, 240, 245, 255))
    paste(canvas, shadow_of(card, 12, 0.28), x + 6, y + 12)
    paste(canvas, card, x, y)

    txt, pad = text_layer("关键帧：0", HANNOTATE, 92, RED)
    tw, th = txt.width / SS - 2 * pad / SS, txt.height / SS - 2 * pad / SS
    stamp = Image.new("RGBA", (px(tw + 70), px(th + 30)), (0, 0, 0, 0))
    ImageDraw.Draw(stamp).rounded_rectangle((px(4), px(4), stamp.width - px(4), stamp.height - px(4)), px(20),
                                            fill=(255, 255, 255, 235), outline=RED + (255,), width=px(8))
    stamp.alpha_composite(txt, (px(35) - pad, px(15) - pad - px(4)))
    paste(canvas, shadow_of(stamp, 8, 0.3), x + 560 + 5, y + 150 + 9, angle=9, anchor="mm")
    paste(canvas, stamp, x + 560, y + 150, angle=9, anchor="mm")


def branch_chips(canvas, current):
    """Episodes 2-6: the five categories with their example creatures; this episode's one is lit, the rest sit back."""
    items = [("外力驱动", BLUE, [("mushroom", 86, 0, 0)]),
             ("节奏与约束", GREEN, [("cat_seg", 44, -46, 8), ("cat_seg", 44, -18, -2), ("cat_seg", 44, 10, 8),
                               ("cat_head", 50, 42, -4)]),
             ("目标驱动", ORANGE, [("chameleon", 68, 0, 2)]),
             ("群体涌现", PURPLE, [("fish_orange", 40, -30, -20), ("fish_blue", 40, 26, 2), ("fish_orange", 40, -22, 26)]),
             ("结构生长", VINE, [("twig", 80, -6, 4), ("bud", 46, 28, -20)])]
    cw, ch, gap, x0, y0 = 172, 232, 14, 84, 780
    for i, (label, col, sprites) in enumerate(items):
        x = x0 + i * (cw + gap)
        on = i == current
        y = y0 - (8 if on else 0)
        if on:
            glow = rounded((cw + 30, ch + 30), 36, (255, 214, 90, 255))
            paste(canvas, shadow_of(glow, 12, 0.3), x - 15 + 4, y - 15 + 10)
            paste(canvas, glow, x - 15, y - 15)
        card = rounded((cw, ch), 24, (255, 255, 255, 255), outline=col + (255,), width=6)
        for name, hgt, dx, dy in sprites:
            sp = sprite(name, hgt)
            card.alpha_composite(sp, (px(cw / 2 + dx) - sp.width // 2, px(98 + dy) - sp.height // 2))
        txt, pad = text_layer(label, YUANTI, 30, col)
        card.alpha_composite(txt, (card.width // 2 - txt.width // 2, px(176) - pad))
        if not on:
            card.putalpha(card.split()[3].point(lambda v: int(v * 0.5)))
        else:
            paste(canvas, shadow_of(card, 10, 0.26), x + 5, y + 10)
        paste(canvas, card, x, y)
        if not on:
            continue
        num, pad = text_layer(str(i + 1), YUANTI, 34, (255, 255, 255))
        dot = Image.new("RGBA", (px(56), px(56)), (0, 0, 0, 0))
        ImageDraw.Draw(dot).ellipse((0, 0, dot.width - 1, dot.height - 1), fill=col + (255,),
                                    outline=(255, 255, 255, 255), width=px(5))
        dot.alpha_composite(num, (dot.width // 2 - num.width // 2, dot.height // 2 - num.height // 2 - px(2)))
        paste(canvas, dot, x - 16, y - 20)


EPISODES = {
    1: dict(badge="合集 · 第 1 集", badge_col=ORANGE, topic="它到底是什么？", hook="不存姿势，只存规则，每一帧现场算",
            pose="surprised", extra=timeline_card),
    2: dict(badge="合集 · 第 2 集", badge_col=GREEN, topic="第一类：外力驱动", hook="弹簧、阻尼、噪声，以一朵蘑菇为例",
            pose="point", extra=lambda canvas: branch_chips(canvas, 0)),
    3: dict(badge="合集 · 第 3 集", badge_col=GREEN, topic="第二类：节奏与约束", hook="行波、Verlet、距离约束，以一只毛毛虫为例",
            pose="happy", extra=lambda canvas: branch_chips(canvas, 1)),
    4: dict(badge="合集 · 第 4 集", badge_col=ORANGE, topic="第三类：目标驱动", hook="IK、余弦定理、FABRIK，以一只变色龙为例",
            pose="think", extra=lambda canvas: branch_chips(canvas, 2)),
    5: dict(badge="合集 · 第 5 集", badge_col=PURPLE, topic="第四类：群体涌现", hook="三条本地规则加空间网格，以一群小鱼为例",
            pose="look", extra=lambda canvas: branch_chips(canvas, 3)),
    6: dict(badge="合集 · 第 6 集", badge_col=VINE, topic="第五类：结构生长", hook="L-system 语法和海龟栈，以一根藤蔓为例",
            pose="happy", extra=lambda canvas: branch_chips(canvas, 4)),
}


def make(ep):
    cfg = EPISODES[ep]
    canvas = background()
    portal(canvas, 1516, 560, 466, TEAL)
    presenter(canvas, cfg["pose"], 1502, 1.06)
    title_block(canvas, cfg["badge"], cfg["badge_col"], cfg["topic"], cfg["hook"])
    cfg["extra"](canvas)
    out = canvas.convert("RGB").resize((W, H), Image.LANCZOS)
    d = ROOT / "build/covers"
    d.mkdir(parents=True, exist_ok=True)
    out.save(d / f"ep{ep:02d}_cover.png")
    out.save(d / f"ep{ep:02d}_cover.jpg", quality=93)
    print("wrote", d / f"ep{ep:02d}_cover.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", type=int)
    args = ap.parse_args()
    for n in ([args.only] if args.only else sorted(EPISODES)):
        make(n)
