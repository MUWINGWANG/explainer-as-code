"""Drawn (gpt-image-2) stand-ins for the vector doodles in cute.py, with the same call signatures.

The parts are cut from generated sheets by pipeline/images/prep_ep23.py into assets/sprites/ep23/. Sizes follow the
cute.py functions they replace, so a chapter only swaps its import. Nothing here scales over time: entrances come
from passing a `pop()` value as the size factor, which fades and rises instead (see engine.Pop).
"""

import functools
import math

from PIL import Image

from pipeline.render.cute import LEAF_DARK
from pipeline.render.engine import BLUE, ROOT, draw_image, pil_to_surface, stroke

TAU = 2 * math.pi
DIR = ROOT / "assets/sprites/ep23"
MOODS = {"calm", "happy", "wow", "sad", "dizzy"}
STICKER = {"heart": "heart", "star": "star", "tick": "tick", "spark": "sparkle"}


@functools.lru_cache(maxsize=None)
def part(name):
    return pil_to_surface(Image.open(DIR / f"{name}.png").convert("RGBA"))


def icon(ctx, name, x, y, size, alpha=1.0, rot=0.0, s=1.0, anchor=(0.5, 0.5)):
    """One icon from the sheet, `size` across."""
    if alpha <= 0:
        return
    surf = part(name)
    draw_image(ctx, surf, x, y, scale=s * (size / max(surf.get_width(), surf.get_height())), rot=rot, anchor=anchor,
               alpha=alpha)


# ---------- the mushroom (episode 2) ----------

MUSHROOM_H = 98  # height of assets/sprites/mushroom.png, which `scale` refers to


def mushroom(ctx, x, y, scale, rot=0.0, mood=None, alpha=1.0):
    """The pixel mushroom with a face for `mood`, standing at (x, y) like the world sprite (anchor 0.5, 0.97)."""
    surf = part(f"mush_{mood if mood in MOODS else 'calm'}")
    draw_image(ctx, surf, x, y, scale=scale * (MUSHROOM_H / surf.get_height()), rot=rot, anchor=(0.5, 0.97),
               alpha=alpha)


# ---------- reactions (cute.py names) ----------

def dizzy_stars(ctx, x, y, r, t, alpha=1.0):
    icon(ctx, "dizzy", x, y, 2.2 * r, alpha, rot=0.6 * math.sin(t * 3))


def sweat(ctx, x, y, size, alpha=1.0):
    """Tip at (x, y), like cute.sweat."""
    icon(ctx, "sweat", x, y, size * 1.15, alpha, anchor=(0.5, 0.0))


def sparkles(ctx, x, y, r, t, alpha=1.0, n=3, col=None):
    """A few twinkles around a point; they blink (alpha), they do not grow."""
    if alpha <= 0:
        return
    for i in range(n):
        a = i * TAU / n + 0.6
        tw = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 6 + i * 2.1))
        icon(ctx, "sparkle" if i % 2 else "twinkle", x + r * math.cos(a), y + r * math.sin(a), r * 0.62, alpha * tw)


def question(ctx, x, y, size, alpha=1.0):
    icon(ctx, "question", x, y, size * 1.1, alpha)


def exclaim(ctx, x, y, size, alpha=1.0):
    icon(ctx, "exclaim", x, y, size * 1.1, alpha)


def sticker(ctx, x, y, r, kind, s=1.0, col=None, rot=0.12):
    """cute.sticker's spot: the matching drawn icon, about the sticker's size."""
    icon(ctx, STICKER.get(kind, "sparkle"), x, y, 2.4 * r, rot=rot, s=s)


def puff(ctx, x, y, r, t, alpha=1.0):
    """A dust puff that drifts up and fades over 0.7 s; t is the time since it started."""
    if t < 0 or t > 0.7:
        return
    p = t / 0.7
    icon(ctx, "puff", x, y - 40 * p, 2.4 * r, alpha * (1 - p))


def speed_lines(ctx, x, y, ang, n, length, col=None, alpha=0.6):
    from pipeline.render.cute import speed_lines as _lines
    from pipeline.render.engine import INK
    _lines(ctx, x, y, ang, n, length, col or INK, alpha)


# ---------- the caterpillar (episode 3) ----------

def _flip_image(ctx, name, x, y, w, rot, alpha, flip, anchor=(0.5, 0.5)):
    surf = part(name)
    k = w / surf.get_width()
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    if flip:
        ctx.scale(-1, 1)
    draw_image(ctx, surf, 0, 0, scale=k, anchor=anchor, alpha=alpha)
    ctx.restore()


def caterpillar(ctx, pts, r=30, mood="calm", look=(0.0, 0.0), blink=0.0, t=0.0, alpha=1.0, antenna_lag=(0.0, 0.0),
                body=None, outline=None, springy=0.0):
    """Segments from tail (pts[0]) to head (pts[-1]), same geometry as cute.caterpillar, drawn with the image2 parts.
    Antennae are separate pieces that hinge at the head, so `antenna_lag` swings them."""
    if alpha <= 0:
        return
    n = len(pts)
    hx, hy = pts[-1]
    if n > 1:
        dx, dy = hx - pts[-2][0], hy - pts[-2][1]
        d = math.hypot(dx, dy) or 1.0
        fx, fy = dx / d, dy / d
    else:
        fx, fy = 1.0, 0.0
    flip = fx < -0.2
    ctx.push_group()
    for i, (x, y) in enumerate(pts[:-1]):
        rr = r * (0.82 + 0.18 * i / max(1, n - 2))
        _flip_image(ctx, "cat_seg", x, y + 0.1 * rr, 2.25 * rr, 0.0, 1.0, flip)
    hr = r * 1.18
    for s in (-1, 1):
        bx, by = hx - fy * s * hr * 0.45 + fx * hr * 0.1, hy + fx * s * hr * 0.45 - hr * 0.7
        tx = bx + fx * hr * 0.25 + antenna_lag[0] + s * 6
        ty = by - hr * 0.75 + antenna_lag[1]
        ax, ay = tx - bx, ty - by
        length = math.hypot(ax, ay) or 1.0
        surf = part("cat_antenna")
        k = 1.25 * length / surf.get_height()
        draw_image(ctx, surf, bx, by + 0.2 * hr, scale=k, rot=math.atan2(ax, -ay), anchor=(0.5, 1.0))
        if springy > 0:
            zz = [(bx + ax * j / 8 + (-ay / length) * (7 if j % 2 else -7) * (0 < j < 8),
                   by + ay * j / 8 + (ax / length) * (7 if j % 2 else -7) * (0 < j < 8)) for j in range(9)]
            stroke(ctx, zz, 1, BLUE, 4, alpha=springy)
    head = f"cat_head_{mood if mood in MOODS else 'calm'}"
    tilt = max(-0.5, min(0.5, math.atan2(fy, abs(fx) or 1e-6))) * (-1 if flip else 1)
    _flip_image(ctx, head, hx, hy, 2.35 * hr, tilt, 1.0, flip)
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(alpha)


def leaf(ctx, x, y, ang, size, alpha=1.0, col=None, vein=LEAF_DARK, fat=1.0):
    """The long drawn leaf from its stem end at (x, y), `size` long; its top face sits a little above y."""
    surf = part("cat_leaf")
    draw_image(ctx, surf, x, y, scale=size / surf.get_width(), rot=ang, anchor=(0.0, 0.3), alpha=alpha)
