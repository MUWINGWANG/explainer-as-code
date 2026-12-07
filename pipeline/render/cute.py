"""Cute-style pieces shared by episodes 3-6: faces with moods, little reactions, stickers and code-drawn critters.

Everything here is a pure drawing function in board units, like the rest of the engine: pass the time and it draws
that instant. Moods are "calm", "happy" (^ ^), "dizzy" (× ×), "wow" (big round eyes), "sad", "smug".
"""

import math

import cairo

from .engine import BLUE, GREEN, INK, ORANGE, RED, draw_text, rgb, star

TAU = 2 * math.pi
LEAF = (126, 196, 84)
LEAF_DARK = (58, 124, 52)
BLUSH = (244, 150, 160)
PINK = (232, 110, 150)
YELLOW = (255, 214, 90)
SKY = (120, 170, 220)


def _circle(ctx, x, y, r, fill, alpha=1.0, outline=None, width=0.0):
    ctx.new_path()
    ctx.arc(x, y, r, 0, TAU)
    ctx.set_source_rgba(*rgb(fill, alpha))
    if outline is not None:
        ctx.fill_preserve()
        ctx.set_source_rgba(*rgb(outline, alpha))
        ctx.set_line_width(width)
        ctx.stroke()
    else:
        ctx.fill()


def _line(ctx, pts, col, width, alpha=1.0):
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgba(*rgb(col, alpha))
    ctx.set_line_width(width)
    ctx.stroke()


def eye(ctx, x, y, r, mood="calm", look=(0.0, 0.0), blink=0.0, alpha=1.0):
    """One eye of radius r centred at (x, y); `look` shifts the pupil by up to 0.35 r."""
    if mood == "happy":
        _line(ctx, [(x - r * 0.8, y + r * 0.25), (x, y - r * 0.45), (x + r * 0.8, y + r * 0.25)], INK, r * 0.38, alpha)
        return
    if mood == "dizzy":
        d = r * 0.7
        _line(ctx, [(x - d, y - d), (x + d, y + d)], INK, r * 0.34, alpha)
        _line(ctx, [(x - d, y + d), (x + d, y - d)], INK, r * 0.34, alpha)
        return
    if mood == "sad":
        _line(ctx, [(x - r * 0.8, y - r * 0.1), (x, y + r * 0.35), (x + r * 0.8, y - r * 0.1)], INK, r * 0.34, alpha)
        return
    if blink > 0.5:
        _line(ctx, [(x - r * 0.8, y), (x + r * 0.8, y)], INK, r * 0.34, alpha)
        return
    big = 1.18 if mood == "wow" else 1.0
    _circle(ctx, x, y, r * big, (255, 255, 255), alpha, INK, r * 0.22)
    px, py = x + look[0] * r * 0.35, y + look[1] * r * 0.35
    pr = r * (0.42 if mood == "wow" else 0.55)
    if mood == "smug":
        _circle(ctx, px, py + r * 0.15, pr, INK, alpha)
        ctx.new_path()
        ctx.rectangle(x - r * 1.3, y - r * 1.3, r * 2.6, r * 1.15)
        ctx.set_source_rgba(*rgb(LEAF, alpha))
        ctx.fill()
        _line(ctx, [(x - r, y - r * 0.15), (x + r, y - r * 0.15)], INK, r * 0.22, alpha)
        return
    _circle(ctx, px, py, pr, INK, alpha)
    _circle(ctx, px - pr * 0.35, py - pr * 0.4, pr * 0.35, (255, 255, 255), alpha)


def face(ctx, x, y, size, mood="calm", look=(0.0, 0.0), blink=0.0, alpha=1.0, mouth=True):
    """Two eyes, blush and a small mouth centred at (x, y); `size` is the distance between the eyes."""
    r = size * 0.32
    for s in (-1, 1):
        eye(ctx, x + s * size / 2, y, r, mood, look, blink, alpha)
    if mood != "dizzy":
        for s in (-1, 1):
            ctx.save()
            ctx.translate(x + s * size * 0.78, y + r * 1.25)
            ctx.scale(r * 0.75, r * 0.42)
            _circle(ctx, 0, 0, 1, BLUSH, 0.65 * alpha)
            ctx.restore()
    if not mouth:
        return
    my = y + r * 1.35
    if mood in ("happy", "smug"):
        ctx.new_path()
        ctx.arc(x, my - r * 0.2, r * 0.45, 0.15 * math.pi, 0.85 * math.pi)
        ctx.set_source_rgba(*rgb(INK, alpha))
        ctx.set_line_width(r * 0.24)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()
    elif mood == "wow":
        ctx.save()
        ctx.translate(x, my + r * 0.1)
        ctx.scale(r * 0.32, r * 0.42)
        _circle(ctx, 0, 0, 1, INK, alpha)
        ctx.restore()
    elif mood == "dizzy":
        pts = [(x - r * 0.7 + i * r * 0.35, my + (r * 0.12 if i % 2 else -r * 0.12)) for i in range(5)]
        _line(ctx, pts, INK, r * 0.2, alpha)
    elif mood == "sad":
        ctx.new_path()
        ctx.arc(x, my + r * 0.45, r * 0.4, 1.15 * math.pi, 1.85 * math.pi)
        ctx.set_source_rgba(*rgb(INK, alpha))
        ctx.set_line_width(r * 0.22)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()
    else:
        _line(ctx, [(x - r * 0.3, my), (x, my + r * 0.22), (x + r * 0.3, my)], INK, r * 0.22, alpha)


# ---------- reactions ----------

def dizzy_stars(ctx, x, y, r, t, alpha=1.0):
    """Three little stars orbiting above a head."""
    for i in range(3):
        a = t * 4 + i * TAU / 3
        star(ctx, x + r * math.cos(a), y + 0.35 * r * math.sin(a), r * 0.28, YELLOW, alpha)


def sweat(ctx, x, y, size, alpha=1.0):
    """A blue sweat drop with its tip at the top."""
    if alpha <= 0:
        return
    ctx.new_path()
    ctx.move_to(x, y)
    ctx.curve_to(x + size * 0.55, y + size * 0.6, x + size * 0.55, y + size, x, y + size)
    ctx.curve_to(x - size * 0.55, y + size, x - size * 0.55, y + size * 0.6, x, y)
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.set_line_width(5)
    ctx.stroke_preserve()
    ctx.set_source_rgba(*rgb(SKY, alpha))
    ctx.fill()


def sparkles(ctx, x, y, r, t, alpha=1.0, n=3, col=YELLOW):
    """A few twinkling stars around a point; t is the time since they started."""
    if alpha <= 0:
        return
    for i in range(n):
        a = i * TAU / n + 0.6
        tw = 0.6 + 0.4 * math.sin(t * 7 + i * 2.1)
        star(ctx, x + r * math.cos(a), y + r * math.sin(a), r * 0.3 * tw, col, alpha)


def question(ctx, x, y, size, alpha=1.0):
    draw_text(ctx, "?", "hand", size, (60, 110, 200), x, y, alpha=alpha, stroke=6)


def exclaim(ctx, x, y, size, alpha=1.0):
    draw_text(ctx, "!", "hand", size, RED, x, y, alpha=alpha, stroke=6)


def heart(ctx, x, y, r, col=PINK, alpha=1.0):
    if alpha <= 0 or r <= 0:
        return
    ctx.new_path()
    ctx.move_to(x, y + r * 0.9)
    ctx.curve_to(x - r * 1.6, y - r * 0.2, x - r * 0.6, y - r * 1.3, x, y - r * 0.4)
    ctx.curve_to(x + r * 0.6, y - r * 1.3, x + r * 1.6, y - r * 0.2, x, y + r * 0.9)
    ctx.close_path()
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.set_line_width(6)
    ctx.stroke_preserve()
    ctx.set_source_rgba(*rgb(col, alpha))
    ctx.fill()


def sticker(ctx, x, y, r, kind, s=1.0, col=ORANGE, rot=0.12):
    """A round white-rimmed sticker with a small icon: "heart", "star", "tick", "spark"."""
    if s <= 0:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(s, s)
    _circle(ctx, 3, 6, r + 6, (60, 60, 90), 0.14)
    _circle(ctx, 0, 0, r + 6, (255, 255, 255))
    _circle(ctx, 0, 0, r, col)
    if kind == "heart":
        heart(ctx, 0, 0, r * 0.5, (255, 255, 255))
    elif kind == "star":
        star(ctx, 0, 0, r * 0.62, (255, 255, 255))
    elif kind == "tick":
        _line(ctx, [(-r * 0.42, 0), (-r * 0.1, r * 0.32), (r * 0.45, -r * 0.35)], (255, 255, 255), r * 0.22)
    else:
        for i in range(4):
            a = i * TAU / 4
            _line(ctx, [(r * 0.15 * math.cos(a), r * 0.15 * math.sin(a)),
                        (r * 0.55 * math.cos(a), r * 0.55 * math.sin(a))], (255, 255, 255), r * 0.16)
    ctx.restore()


def speed_lines(ctx, x, y, ang, n, length, col=INK, alpha=0.6):
    for i in range(n):
        o = (i - (n - 1) / 2) * 16
        dx, dy = math.cos(ang), math.sin(ang)
        nx, ny = -dy, dx
        x0, y0 = x + nx * o, y + ny * o
        _line(ctx, [(x0, y0), (x0 - dx * length, y0 - dy * length)], col, 4, alpha)


# ---------- critters ----------

def caterpillar(ctx, pts, r=30, mood="calm", look=(0.0, 0.0), blink=0.0, t=0.0, alpha=1.0, antenna_lag=(0.0, 0.0),
                body=LEAF, outline=LEAF_DARK, springy=0.0):
    """Round segments from tail (pts[0]) to head (pts[-1]); the head is a bit bigger and wears the face."""
    n = len(pts)
    hx, hy = pts[-1]
    if n > 1:
        dx, dy = hx - pts[-2][0], hy - pts[-2][1]
        d = math.hypot(dx, dy) or 1.0
        fx, fy = dx / d, dy / d
    else:
        fx, fy = 1.0, 0.0
    for i, (x, y) in enumerate(pts[:-1]):
        rr = r * (0.82 + 0.18 * i / max(1, n - 2))
        _circle(ctx, x + 3, y + 5, rr, (40, 60, 40), 0.12 * alpha)
        _circle(ctx, x, y, rr, body, alpha, outline, 4)
        _circle(ctx, x - rr * 0.3, y - rr * 0.35, rr * 0.25, (255, 255, 255), 0.35 * alpha)
        for s in (-0.4, 0.4):
            _line(ctx, [(x + s * rr, y + rr * 0.85), (x + s * rr, y + rr * 1.15)], outline, 5, alpha)
    hr = r * 1.18
    # antennae lean back against the direction of travel, plus whatever lag the caller simulates
    for s in (-1, 1):
        bx, by = hx - fy * s * hr * 0.45 + fx * hr * 0.1, hy + fx * s * hr * 0.45 - hr * 0.7
        tx = bx + fx * hr * 0.25 + antenna_lag[0] + s * 6
        ty = by - hr * 0.75 + antenna_lag[1]
        if springy > 0:
            ax, ay = tx - bx, ty - by
            al = math.hypot(ax, ay) or 1.0
            zz = [(bx + ax * j / 8 + (-ay / al) * (7 if j % 2 else -7) * (0 < j < 8),
                   by + ay * j / 8 + (ax / al) * (7 if j % 2 else -7) * (0 < j < 8)) for j in range(9)]
            _line(ctx, zz, BLUE, 4, alpha * springy)
            _line(ctx, [(bx, by), ((bx + tx) / 2 - fx * 6, (by + ty) / 2), (tx, ty)], outline, 5, alpha * (1 - springy))
        else:
            _line(ctx, [(bx, by), ((bx + tx) / 2 - fx * 6, (by + ty) / 2), (tx, ty)], outline, 5, alpha)
        _circle(ctx, tx, ty, 9, ORANGE, alpha, outline, 3)
    _circle(ctx, hx + 3, hy + 5, hr, (40, 60, 40), 0.12 * alpha)
    _circle(ctx, hx, hy, hr, body, alpha, outline, 4)
    face(ctx, hx + fx * hr * 0.25, hy - hr * 0.08, hr * 0.85, mood, look, blink, alpha)


def turtle(ctx, x, y, heading, size=60, alpha=1.0, mood="happy", t=0.0):
    """A little turtle seen from above with a pen in its mouth; heading in radians, 0 = facing right."""
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(heading)
    paddle = 0.25 * math.sin(t * 8)
    for sx, sy in [(0.45, -0.55), (0.45, 0.55), (-0.45, -0.55), (-0.45, 0.55)]:
        ctx.save()
        ctx.translate(sx * size, sy * size)
        ctx.rotate(paddle * (1 if sx * sy > 0 else -1))
        ctx.scale(size * 0.28, size * 0.18)
        _circle(ctx, 0, 0, 1, LEAF, alpha)
        ctx.restore()
    _circle(ctx, size * 0.85, 0, size * 0.32, LEAF, alpha, LEAF_DARK, 4)
    ctx.save()
    ctx.scale(1.0, 0.82)
    _circle(ctx, 0, 0, size * 0.72, (150, 110, 70), alpha, (95, 65, 40), 5)
    ctx.restore()
    for a in range(6):
        ang = a * TAU / 6
        _circle(ctx, size * 0.36 * math.cos(ang), size * 0.3 * math.sin(ang), size * 0.14, (185, 145, 95), alpha)
    _circle(ctx, 0, 0, size * 0.18, (185, 145, 95), alpha)
    _line(ctx, [(size * 1.1, 0), (size * 1.45, 0)], ORANGE, 8, alpha)
    _circle(ctx, size * 1.47, 0, 6, INK, alpha)
    ctx.restore()
    hx, hy = x + size * 0.85 * math.cos(heading), y + size * 0.85 * math.sin(heading)
    face(ctx, hx, hy - 2, size * 0.3, mood, alpha=alpha, mouth=False)


def leaf(ctx, x, y, ang, size, alpha=1.0, col=LEAF, vein=LEAF_DARK, fat=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    ctx.scale(1.0, fat)
    ctx.new_path()
    ctx.move_to(0, 0)
    ctx.curve_to(size * 0.3, -size * 0.45, size * 0.85, -size * 0.35, size, 0)
    ctx.curve_to(size * 0.85, size * 0.35, size * 0.3, size * 0.45, 0, 0)
    ctx.set_source_rgba(*rgb(col, alpha))
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb(vein, alpha))
    ctx.set_line_width(3)
    ctx.stroke()
    _line(ctx, [(0, 0), (size * 0.85, 0)], vein, 2.5, alpha)
    ctx.restore()


def flower(ctx, x, y, r, s=1.0, alpha=1.0, col=(244, 140, 170)):
    if s <= 0:
        return
    for i in range(5):
        a = i * TAU / 5 - math.pi / 2
        _circle(ctx, x + r * 0.62 * s * math.cos(a), y + r * 0.62 * s * math.sin(a), r * 0.48 * s, col, alpha,
                (200, 90, 120), 2.5)
    _circle(ctx, x, y, r * 0.38 * s, YELLOW, alpha, (210, 160, 40), 2.5)


def puff(ctx, x, y, r, t, alpha=1.0):
    """A little white smoke puff that grows and fades over about 0.6 s; t is the time since it started."""
    if t < 0 or t > 0.7:
        return
    p = t / 0.7
    a = alpha * (1 - p)
    for i in range(6):
        ang = i * TAU / 6 + 0.3
        rr = r * (0.4 + 0.7 * p)
        _circle(ctx, x + rr * math.cos(ang), y + rr * math.sin(ang), r * 0.45 * (1 - 0.4 * p), (255, 255, 255), a,
                (190, 190, 200), 3)


CHAM = (120, 190, 90)
CHAM_DARK = (50, 115, 60)
CHAM_BELLY = (205, 230, 140)


def chameleon(ctx, x, y, s, look_at=None, mood="calm", alpha=1.0, t=0.0, legs=True, mouth_open=0.0, blink=0.0):
    """A round chameleon facing right, centred on its body at (x, y); s is half the body length.

    Returns board points the caller may need: "mouth" (tongue root), "hip_back", "hip_front", "eye".
    """
    def P(u, v):
        return x + u * s, y + v * s

    out = {"mouth": P(1.55, 0.0), "hip_back": P(-0.55, 0.35), "hip_front": P(0.55, 0.35), "eye": P(1.02, -0.38)}
    if alpha <= 0:
        return out
    # curled tail
    pts = []
    for i in range(40):
        u = i / 39
        ang = math.pi * 0.15 + u * TAU * 1.15
        rr = 0.5 * (1 - 0.8 * u)
        pts.append(P(-1.25 + rr * math.cos(ang), 0.42 - rr * math.sin(ang)))
    pts = [P(-0.85, 0.1)] + pts
    _line(ctx, pts, CHAM_DARK, s * 0.26 + 6, alpha)
    _line(ctx, pts, CHAM, s * 0.26, alpha)
    if legs:
        for hx, hy in (out["hip_back"], out["hip_front"]):
            sway = 0.06 * s * math.sin(t * 2)
            _line(ctx, [(hx, hy), (hx + 0.12 * s + sway, hy + 0.32 * s), (hx + 0.05 * s, hy + 0.62 * s)], CHAM_DARK,
                  s * 0.2 + 6, alpha)
            _line(ctx, [(hx, hy), (hx + 0.12 * s + sway, hy + 0.32 * s), (hx + 0.05 * s, hy + 0.62 * s)], CHAM,
                  s * 0.2, alpha)
    # body
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s * 1.05, s * 0.6)
    _circle(ctx, 0, 0, 1, CHAM, alpha)
    ctx.restore()
    ctx.save()
    ctx.translate(x, y + s * 0.25)
    ctx.scale(s * 0.85, s * 0.28)
    _circle(ctx, 0, 0, 1, CHAM_BELLY, alpha)
    ctx.restore()
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s * 1.05, s * 0.6)
    ctx.new_path()
    ctx.arc(0, 0, 1, 0, TAU)
    ctx.restore()
    ctx.set_source_rgba(*rgb(CHAM_DARK, alpha))
    ctx.set_line_width(4)
    ctx.stroke()
    for u in (-0.6, -0.25, 0.1, 0.45):
        _circle(ctx, *P(u, -0.5), s * 0.09, CHAM_DARK, alpha)
    for u, v in ((-0.4, -0.1), (0.15, -0.2), (-0.1, 0.12)):
        _circle(ctx, *P(u, v), s * 0.1, (95, 165, 75), alpha)
    # head with a casque, the mouth opens by rotating the jaw down a little
    hx, hy = P(1.05, -0.08)
    ctx.new_path()
    ctx.move_to(*P(0.6, -0.45))
    ctx.line_to(*P(0.95, -0.85))
    ctx.line_to(*P(1.2, -0.45))
    ctx.close_path()
    ctx.set_source_rgba(*rgb(CHAM, alpha))
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb(CHAM_DARK, alpha))
    ctx.set_line_width(4)
    ctx.stroke()
    _circle(ctx, hx, hy, s * 0.52, CHAM, alpha, CHAM_DARK, 4)
    ctx.new_path()
    ctx.move_to(*P(1.0, 0.1))
    ctx.line_to(*P(1.55, 0.0 - 0.02))
    ctx.line_to(*P(1.5, 0.12 + 0.25 * mouth_open))
    ctx.close_path()
    ctx.set_source_rgba(*rgb(CHAM, alpha))
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb(CHAM_DARK, alpha))
    ctx.stroke()
    if mouth_open > 0.05:
        ctx.new_path()
        ctx.move_to(*P(1.05, 0.08))
        ctx.line_to(*P(1.55, 0.0))
        ctx.line_to(*P(1.5, 0.08 + 0.22 * mouth_open))
        ctx.close_path()
        ctx.set_source_rgba(*rgb((200, 70, 90), alpha))
        ctx.fill()
    else:
        _line(ctx, [P(1.08, 0.1), P(1.52, 0.02)], CHAM_DARK, 4, alpha)
    ctx.save()
    ctx.translate(*P(1.2, 0.2))
    ctx.scale(s * 0.13, s * 0.07)
    _circle(ctx, 0, 0, 1, BLUSH, 0.7 * alpha)
    ctx.restore()
    # the turret eye follows its target
    ex, ey = out["eye"]
    _circle(ctx, ex, ey, s * 0.3, CHAM, alpha, CHAM_DARK, 4)
    look = (0.0, 0.0)
    if look_at is not None:
        dx, dy = look_at[0] - ex, look_at[1] - ey
        d = math.hypot(dx, dy) or 1.0
        look = (dx / d, dy / d)
    eye(ctx, ex + look[0] * s * 0.05, ey + look[1] * s * 0.05, s * 0.19, mood, look, blink, alpha)
    return out


def person(ctx, hip, knees, feet, s=1.0, mood="happy", alpha=1.0, col=(43, 91, 168)):
    """A round little person: two legs hip → knee → foot drawn by the caller's numbers, body and head above the hip."""
    hx, hy = hip
    for k, f in zip(knees, feet):
        _line(ctx, [hip, k, f], INK, 12 * s + 5, alpha)
        _line(ctx, [hip, k, f], col, 12 * s, alpha)
        _line(ctx, [f, (f[0] + 18 * s, f[1])], INK, 10 * s, alpha)
    ctx.save()
    ctx.translate(hx, hy - 42 * s)
    ctx.scale(34 * s, 48 * s)
    _circle(ctx, 0, 0, 1, (255, 214, 90), alpha)
    ctx.restore()
    _circle(ctx, hx, hy - 128 * s, 40 * s, (255, 236, 215), alpha, INK, 4)
    face(ctx, hx + 6 * s, hy - 124 * s, 30 * s, mood, alpha=alpha)


def fish(ctx, x, y, ang, size, col=ORANGE, mood="calm", t=0.0, alpha=1.0, phase=0.0):
    """A round little fish heading along ang; its tail wags with t."""
    if alpha <= 0:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    wag = 0.35 * math.sin(t * 9 + phase)
    ctx.save()
    ctx.translate(-size * 0.75, 0)
    ctx.rotate(wag)
    ctx.new_path()
    ctx.move_to(0, 0)
    ctx.line_to(-size * 0.55, -size * 0.42)
    ctx.line_to(-size * 0.55, size * 0.42)
    ctx.close_path()
    ctx.set_source_rgba(*rgb(col, alpha))
    ctx.fill()
    ctx.restore()
    ctx.save()
    ctx.scale(size, size * 0.62)
    _circle(ctx, 0, 0, 1, col, alpha)
    ctx.restore()
    ctx.save()
    ctx.scale(size, size * 0.62)
    ctx.new_path()
    ctx.arc(0, 0, 1, 0, TAU)
    ctx.restore()
    ctx.set_source_rgba(*rgb(INK, 0.55 * alpha))
    ctx.set_line_width(max(1.5, size * 0.08))
    ctx.stroke()
    _circle(ctx, size * 0.15, size * 0.12, size * 0.28, (255, 255, 255), 0.35 * alpha)
    ctx.restore()
    ex, ey = x + math.cos(ang) * size * 0.45 + math.sin(ang) * size * 0.12, y + math.sin(ang) * size * 0.45 - math.cos(ang) * size * 0.12
    if size >= 14:
        eye(ctx, ex, ey, size * 0.2, mood, (math.cos(ang), math.sin(ang)), 0.0, alpha)
    else:
        _circle(ctx, ex, ey, max(1.5, size * 0.15), INK, alpha)


__all__ = ["BLUSH", "LEAF", "LEAF_DARK", "PINK", "SKY", "YELLOW", "caterpillar", "chameleon", "dizzy_stars", "exclaim",
           "eye", "face", "fish", "flower", "heart", "leaf", "person", "puff", "question", "sparkles", "speed_lines",
           "sticker", "sweat", "turtle", "GREEN"]
