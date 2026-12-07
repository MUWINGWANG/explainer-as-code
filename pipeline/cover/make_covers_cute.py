"""Cute covers: same title block as make_covers.py, but the episode's critter plays with the presenter.

Usage:
  .venv/bin/python pipeline/cover/make_covers_cute.py            # all -> build/covers_cute/epNN_cover.{png,jpg}
  .venv/bin/python pipeline/cover/make_covers_cute.py --only 4

Critters are drawn with the video's cairo pieces (pipeline/render/cute.py) on two full-frame layers, one behind the
presenter and one in front, so they can go around her. Layout numbers are in 1920x1080 units.
"""

import argparse
import math
import random
import sys
from pathlib import Path

import cairo
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import make_covers as mc  # noqa: E402
from make_covers import BLUE, GREEN, H, INK, ORANGE, PURPLE, ROOT, SS, VINE, W, YUANTI, px  # noqa: E402
from pipeline.render import cute  # noqa: E402
from pipeline.render.engine import draw_image, draw_text, fill_round_rect, rgb, sprite, star, stroke  # noqa: E402

TAU = 2 * math.pi
STEM = (247, 222, 170)
BRANCH, BRANCH_DARK = (150, 105, 70), (100, 70, 45)
FISH_COLS = [ORANGE, (90, 150, 220), (255, 196, 70), ORANGE, (240, 120, 120)]


def layer(draw):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W * SS, H * SS)
    ctx = cairo.Context(surf)
    ctx.scale(SS, SS)
    draw(ctx)
    surf.flush()
    return Image.frombuffer("RGBA", (W * SS, H * SS), bytes(surf.get_data()), "raw", "BGRa", 0, 1)


def line(ctx, pts, col, width, alpha=1.0, dash=None):
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_dash(dash or [])
    ctx.set_source_rgba(*rgb(col, alpha))
    ctx.set_line_width(width)
    ctx.stroke()
    ctx.set_dash([])


def outlined(ctx, pts, col, dark, width, rim=6):
    line(ctx, pts, (255, 255, 255), width + rim + 8)
    line(ctx, pts, dark, width + rim)
    line(ctx, pts, col, width)


def bezier(p0, p1, p2, p3, n=60):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def mushroom(ctx, x, y, scale, rot=0.0, mood="happy", alpha=1.0):
    """The pixel mushroom standing at (x, y) with a cute face painted over its own."""
    draw_image(ctx, sprite("mushroom"), x, y, scale, rot, (0.5, 0.97), alpha, nearest=True)
    if mood is None:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(scale, scale)
    ctx.translate(-51.5, -95.06)
    fill_round_rect(ctx, 35, 54, 34, 23, 4, STEM, alpha)
    cute.face(ctx, 51.5, 62.5, 15, mood, alpha=alpha)
    ctx.restore()


def label(ctx, txt, x, y, size, col, rot=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    draw_text(ctx, txt, "hand", size, col, 0, 0, stroke=8)
    ctx.restore()


def mini_chips(canvas, current):
    """The five categories as a compact strip; this episode's one is lit."""
    items = [("外力驱动", BLUE, [("mushroom", 54, 0, 0)]),
             ("节奏与约束", GREEN, [("cat_seg", 28, -30, 5), ("cat_seg", 28, -12, -1), ("cat_seg", 28, 6, 5),
                               ("cat_head", 32, 27, -3)]),
             ("目标驱动", ORANGE, [("chameleon", 44, 0, 2)]),
             ("群体涌现", PURPLE, [("fish_orange", 26, -20, -13), ("fish_blue", 26, 17, 1), ("fish_orange", 26, -14, 17)]),
             ("结构生长", VINE, [("twig", 52, -4, 3), ("bud", 30, 18, -13)])]
    cw, ch, gap, x0, y0 = 124, 152, 12, 84, 870
    for i, (name, col, sprites) in enumerate(items):
        x = x0 + i * (cw + gap)
        on = i == current
        y = y0 - (10 if on else 0)
        if on:
            glow = mc.rounded((cw + 22, ch + 22), 30, (255, 214, 90, 255))
            mc.paste(canvas, mc.shadow_of(glow, 10, 0.3), x - 11 + 3, y - 11 + 8)
            mc.paste(canvas, glow, x - 11, y - 11)
        card = mc.rounded((cw, ch), 20, (255, 255, 255, 255), outline=col + (255,), width=5)
        for nm, hgt, dx, dy in sprites:
            sp = mc.sprite(nm, hgt)
            card.alpha_composite(sp, (px(cw / 2 + dx) - sp.width // 2, px(62 + dy) - sp.height // 2))
        txt, pad = mc.text_layer(name, YUANTI, 22, col)
        card.alpha_composite(txt, (card.width // 2 - txt.width // 2, px(112) - pad))
        if not on:
            card.putalpha(card.split()[3].point(lambda v: int(v * 0.5)))
        mc.paste(canvas, card, x, y)


# ---------- episode scenes: (behind, front) drawing functions ----------

def ep1_front(ctx):
    # the timeline card is empty, yet its critters have jumped out and are heading for the presenter
    trail = bezier((560, 860), (640, 560), (900, 420), (1080, 470))
    line(ctx, trail, (120, 170, 220), 5, 0.8, dash=[2, 16])
    cute.fish(ctx, 1095, 480, 0.35, 34, ORANGE, "happy", t=0.4)
    cute.speed_lines(ctx, 1048, 462, 0.35, 3, 40, (120, 170, 220), 0.7)
    trail = bezier((420, 860), (560, 700), (820, 660), (960, 760))
    line(ctx, trail, (120, 170, 220), 5, 0.8, dash=[2, 16])
    mushroom(ctx, 1000, 820, 0.95, 0.22, "wow")
    cute.sparkles(ctx, 1000, 720, 70, 0.3)
    # a caterpillar has already climbed onto her sleeve and is waving hello
    pts = [(1250 + i * 22, 862 - 22 * math.sin(i * 0.9)) for i in range(5)]
    cute.caterpillar(ctx, pts, r=19, mood="happy", t=0.2)
    cute.heart(ctx, 1380, 790, 16)
    cute.exclaim(ctx, 1220, 360, 92)


def ep2_front(ctx):
    # she poked the mushroom and it is boinging on a spring
    base, top = (960, 1095), (960, 912)
    n = 11
    coil = [(base[0] + (30 if i % 2 else -30) * (0 < i < n), base[1] + (top[1] - base[1]) * i / n) for i in range(n + 1)]
    line(ctx, coil, (255, 255, 255), 16)
    line(ctx, coil, BLUE, 8)
    mushroom(ctx, 960, 852, 1.5, 0.05, None, 0.22)
    mushroom(ctx, 960, 918, 1.6, -0.2, "wow")
    # damped wiggle from her fingertip down to the cap: the spring's own signal
    (fx, fy), (ex, ey) = (1062, 676), (1000, 790)
    L = math.hypot(ex - fx, ey - fy)
    ux, uy = (ex - fx) / L, (ey - fy) / L
    pts = [(fx + ux * s + -uy * 26 * math.exp(-s / 70) * math.sin(s / 11),
            fy + uy * s + ux * 26 * math.exp(-s / 70) * math.sin(s / 11)) for s in [L * i / 60 for i in range(61)]]
    line(ctx, pts, (255, 255, 255), 13)
    line(ctx, pts, ORANGE, 6)
    cute.sparkles(ctx, 1072, 668, 34, 0.5, n=4)
    label(ctx, "boing!", 850, 790, 56, ORANGE, -0.16)
    cute.sweat(ctx, 1046, 770, 28)


def ep3_back(ctx):
    pass


def ep3_front(ctx):
    # a caterpillar does its travelling wave right across the top of her head, leaving the wave behind it
    def contour(x):
        return 560 - math.sqrt(max(0.0, 382 ** 2 - (x - 1500) ** 2))

    seg = []
    for i in range(9):
        x = 1330 + i * 38
        seg.append((x, contour(x) - 22 - 20 * max(0.0, math.sin(i * 0.95 - 0.6))))
    trail = []
    for i in range(26):
        x = 1330 - i * 6
        trail.append((x, contour(x) - 22 - 20 * max(0.0, math.sin(-i * 6 / 38 * 0.95 - 0.6))))
    line(ctx, trail, (255, 255, 255), 12, 0.9)
    line(ctx, trail, GREEN, 5, 0.9, dash=[10, 12])
    cute.caterpillar(ctx, seg, r=24, mood="happy", t=0.3, antenna_lag=(-6, 0))
    cute.leaf(ctx, 1488, 216, -0.5, 60, fat=0.9)
    cute.sparkles(ctx, 1700, 160, 46, 0.2)
    # a second little one rides her thumbs-up
    cute.caterpillar(ctx, [(1258, 706), (1280, 696), (1302, 690), (1324, 692)], r=14, mood="calm", look=(1, -0.5))
    cute.heart(ctx, 1350, 640, 13)


def ep4_back(ctx):
    pass


def ep4_front(ctx):
    # chameleon on a branch aims its jointed tongue at the fly that landed in her hair
    outlined(ctx, bezier((790, 980), (900, 950), (1060, 985), (1180, 940)), BRANCH, BRANCH_DARK, 24)
    cute.leaf(ctx, 1140, 945, -0.7, 58)
    cute.leaf(ctx, 830, 972, 2.6, 50)
    fly = (1262, 430)
    head = cute.chameleon(ctx, 975, 862, 88, look_at=fly, mood="calm", mouth_open=0.9)
    mx, my = head["mouth"]
    pts = bezier((mx, my), (1170, 800), (1120, 540), (fly[0] - 30, fly[1] + 34), 5)
    line(ctx, pts, (255, 255, 255), 30)
    stroke(ctx, pts, 1, (150, 40, 60), 22)
    stroke(ctx, pts, 1, (226, 92, 110), 16)
    for x, y in pts[1:-1]:
        ctx.new_path()
        ctx.arc(x, y, 10, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.fill_preserve()
        ctx.set_source_rgba(*rgb(INK))
        ctx.set_line_width(4)
        ctx.stroke()
    for r, a in ((56, 0.9), (40, 0.9)):
        ctx.new_path()
        ctx.arc(*fly, r, 0, TAU)
        ctx.set_source_rgba(*rgb((217, 72, 59), a))
        ctx.set_line_width(5)
        ctx.set_dash([10, 9])
        ctx.stroke()
        ctx.set_dash([])
    draw_image(ctx, sprite("fly"), fly[0], fly[1], 1.25, 0.2, (0.5, 0.5), nearest=True)
    cute.sweat(ctx, fly[0] + 44, fly[1] - 56, 26)
    cute.question(ctx, 1640, 300, 96)


def school():
    """Fish on a tilted ring around her head, as (depth, x, y, ang, size, col, mood) sorted back to front."""
    rnd = random.Random(5)
    out = []
    cx, cy, rx, ry, tilt = 1575, 255, 430, 115, -0.08
    for i in range(30):
        a = i / 30 * TAU + rnd.uniform(-0.08, 0.08)
        r = 1 + rnd.uniform(-0.12, 0.12)
        ex, ey = rx * r * math.cos(a), ry * r * math.sin(a)
        x = cx + ex * math.cos(tilt) - ey * math.sin(tilt)
        y = cy + ex * math.sin(tilt) + ey * math.cos(tilt) + rnd.uniform(-14, 14)
        # swimming counter-clockwise on screen: tangent of the ellipse
        tx, ty = -rx * math.sin(a), ry * math.cos(a)
        tx, ty = tx * math.cos(tilt) - ty * math.sin(tilt), tx * math.sin(tilt) + ty * math.cos(tilt)
        depth = math.sin(a)
        size = 26 + 10 * (depth + 1) / 2 + rnd.uniform(-3, 3)
        out.append((depth, x, y, math.atan2(-ty, -tx), size, FISH_COLS[i % len(FISH_COLS)], rnd.choice(["calm", "happy"])))
    # latecomers in the lower left, hurrying towards the ring
    for i, (x, y) in enumerate([(830, 990), (900, 960), (875, 1040), (960, 1010), (1010, 950), (945, 900)]):
        out.append((0.5, x, y, -0.75 + rnd.uniform(-0.15, 0.15), 30 + rnd.uniform(-3, 3), FISH_COLS[i % 5], "happy"))
    return sorted(out)


def ep5_back(ctx):
    for d, x, y, ang, size, col, mood in school():
        if d < 0:
            cute.fish(ctx, x, y, ang, size, col, mood, t=x * 0.01, alpha=0.85)


def ep5_front(ctx):
    for d, x, y, ang, size, col, mood in school():
        if d >= 0:
            cute.fish(ctx, x, y, ang, size, col, mood, t=x * 0.01)
    line(ctx, bezier((1040, 900), (1110, 780), (1110, 560), (1150, 380)), PURPLE, 5, 0.7, dash=[2, 16])
    # one fish breaks formation to boop her cheek
    cute.fish(ctx, 1222, 712, 0.1, 40, (240, 120, 120), "happy", t=0.2)
    cute.heart(ctx, 1215, 650, 18)
    cute.sparkles(ctx, 1225, 712, 62, 0.4)
    label(ctx, "等等我！", 880, 830, 50, PURPLE, -0.12)


def vine_path():
    a0, a1 = math.radians(150), math.radians(265)
    ring = [(1516 + 500 * math.cos(a), 560 + 500 * math.sin(a)) for a in [a0 + (a1 - a0) * i / 60 for i in range(61)]]
    up = bezier((780, 1090), (860, 960), (1000, 900), ring[0], 30)
    return up + ring[1:]


def ep6_back(ctx):
    pts = vine_path()
    outlined(ctx, pts, VINE, (40, 100, 55), 14, rim=5)


def ep6_front(ctx):
    pts = vine_path()
    # leaves and side shoots along the vine, alternating sides, flowers at the shoot tips
    for k, i in enumerate(range(8, len(pts) - 4, 7)):
        (x0, y0), (x1, y1) = pts[i - 1], pts[i + 1]
        ang = math.atan2(y1 - y0, x1 - x0)
        side = 1 if k % 2 else -1
        x, y = pts[i]
        if k % 3 == 2:
            sx, sy = x + 60 * math.cos(ang + side * 1.0), y + 60 * math.sin(ang + side * 1.0)
            line(ctx, [(x, y), ((x + sx) / 2 + 8 * side, (y + sy) / 2), (sx, sy)], (40, 100, 55), 9)
            line(ctx, [(x, y), ((x + sx) / 2 + 8 * side, (y + sy) / 2), (sx, sy)], VINE, 5)
            cute.flower(ctx, sx, sy, 22)
        else:
            cute.leaf(ctx, x, y, ang + side * 1.1, 52)
    # the tip has curled over and crowned her with flowers
    tx, ty = pts[-1]
    tendril = [(tx + 70 * i / 30 + 14 * math.sin(i / 4), ty + 30 * i / 30 + 70 * (i / 30) ** 2) for i in range(31)]
    line(ctx, tendril, (40, 100, 55), 9)
    line(ctx, tendril, VINE, 5)
    for x, y, r in ((1410, 205, 26), (1500, 186, 30), (1592, 204, 26)):
        cute.flower(ctx, x, y, r)
    for x, y, a in ((1455, 196, -0.4), (1548, 194, 3.5)):
        cute.leaf(ctx, x, y, a, 36)
    # a tendril curls around her thumb
    spiral = [(1300 + (34 - i * 0.8) * math.cos(i * 0.42), 735 + (14 - i * 0.3) * math.sin(i * 0.42)) for i in range(36)]
    line(ctx, spiral, (40, 100, 55), 8)
    line(ctx, spiral, VINE, 4)
    cute.leaf(ctx, 1336, 742, 0.5, 34)
    cute.sparkles(ctx, 1500, 150, 70, 0.6, n=4)


EPISODES = {
    1: dict(base=1, front=ep1_front),
    2: dict(base=2, front=ep2_front),
    3: dict(base=3, back=ep3_back, front=ep3_front),
    4: dict(base=4, back=ep4_back, front=ep4_front),
    5: dict(base=5, back=ep5_back, front=ep5_front),
    6: dict(base=6, back=ep6_back, front=ep6_front),
}


def make(ep):
    cfg, base = EPISODES[ep], mc.EPISODES[EPISODES[ep]["base"]]
    canvas = mc.background()
    mc.portal(canvas, 1516, 560, 466, mc.TEAL)
    if "back" in cfg:
        canvas.alpha_composite(layer(cfg["back"]))
    mc.presenter(canvas, base["pose"], 1502, 1.06)
    mc.title_block(canvas, base["badge"], base["badge_col"], base["topic"], base["hook"])
    if ep == 1:
        mc.timeline_card(canvas)
    else:
        mini_chips(canvas, ep - 2)
    front = layer(cfg["front"])
    canvas.alpha_composite(mc.shadow_of(front, 6, 0.25), (px(4), px(8)))
    canvas.alpha_composite(front)
    out = canvas.convert("RGB").resize((W, H), Image.LANCZOS)
    d = ROOT / "build/covers_cute"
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
