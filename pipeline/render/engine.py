"""Shared rendering engine: drawing helpers, timeline, presenter, audio mix and the chapter runner."""

import argparse
import functools
import glob
import json
import math
import re
import subprocess
import wave
from pathlib import Path

import cairo
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
W, H, FPS, SR = 1920, 1080, 30, 48000


def _find_font(name):
    """DengXian ships with Microsoft Office rather than macOS, so look in the places it can live."""
    for pat in ("/Applications/Microsoft*.app/Contents/Resources/DFonts/", "/Library/Fonts/", str(Path.home() / "Library/Fonts") + "/"):
        hits = sorted(glob.glob(pat + name))
        if hits:
            return hits[0]
    raise FileNotFoundError(f"{name} not found; install DengXian (it comes with Microsoft Office)")


TIMES = ("/System/Library/Fonts/Supplemental/Times New Roman.ttf", 0)
DENGXIAN = (_find_font("Deng.ttf"), 0)
MENLO = ("/System/Library/Fonts/Menlo.ttc", 0)
MENLO_BOLD = ("/System/Library/Fonts/Menlo.ttc", 1)
HIRAGINO = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0)
SYMBOLS = ("/System/Library/Fonts/Apple Symbols.ttf", 0)
# Latin, digits, Greek and math are set in Times New Roman, Chinese in DengXian; each character takes the first face
# in its stack that has the glyph. The keys are historical: "hand" = headings and body, "mono" = formulas,
# "sub" = subtitles all share the text stack; only "code" stays monospaced.
TEXT_STACK = (TIMES, DENGXIAN, MENLO, HIRAGINO, SYMBOLS)
CN_STACK = (DENGXIAN, HIRAGINO, TIMES, MENLO, SYMBOLS)
FONTS = {"hand": TEXT_STACK, "sub": TEXT_STACK, "mono": TEXT_STACK, "code": (MENLO_BOLD, DENGXIAN, HIRAGINO, SYMBOLS)}
CN_PUNCT = "…—“”‘’"  # shared punctuation that should match the Chinese around it
# Both families only come in regular and bold; the weight in between is made by thickening the regular outlines
# by a fraction of the font size. Times New Roman has heavier stems to begin with, so it gets less than the Chinese.
TEXT_WEIGHT = 0.015
LATIN_WEIGHT = 0.008
# Line box around the baseline, in font sizes: its middle is the visual middle of both Chinese glyphs and Latin capitals,
# so text anchored by its middle sits centred in cards and pills.
TEXT_ASC, TEXT_DESC = 0.88, 0.24

INK = (45, 45, 52)
BLUE = (43, 91, 168)
ORANGE = (232, 131, 58)
GREEN = (58, 157, 93)
RED = (217, 72, 59)
PAPER = (250, 248, 242)
GRIDC = (226, 231, 238)


def rgb(c, a=1.0):
    return (c[0] / 255, c[1] / 255, c[2] / 255, a)


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def spring_pop(t):
    """Damped-spring scale: 0 before t=0, overshoots, settles to 1. Only the presenter still bounces like this."""
    if t <= 0:
        return 0.0
    return 1 - math.exp(-7 * t) * math.cos(14 * t)


ENTER_DUR, ENTER_RISE = 0.35, 14.0   # entrances fade in over this many seconds while rising this many board units


class Pop(float):
    """An entrance. Elements never change size on screen: as a number this is the element's full scale (0 before it
    appears), and the drawing helpers read `.t` to fade it in and lift it into place instead of growing it."""

    def __new__(cls, base, t):
        obj = super().__new__(cls, base if t > 0 else 0.0)
        obj.base, obj.t = base, t
        return obj

    def __mul__(self, k):
        return Pop(self.base * k, self.t) if isinstance(k, (int, float)) and not isinstance(k, Pop) else float(self) * k

    __rmul__ = __mul__

    @property
    def alpha(self):
        return ease_out(self.t / ENTER_DUR) if self.t > 0 else 0.0

    @property
    def rise(self):
        return ENTER_RISE * (1 - self.alpha)


def entrance(s):
    """(scale, alpha, dy) for a scale argument that may be an entrance."""
    if isinstance(s, Pop):
        return s.base, s.alpha, s.rise
    return float(s), 1.0, 0.0


def pop(t, dur=0.6):
    """Entrance at time t (see Pop): fades in and settles into place, without any scaling."""
    return Pop(1.0, t)


def pop_soft(t):
    return Pop(1.0, t)


class Noise1D:
    def __init__(self, seed):
        self.g = np.random.default_rng(seed).uniform(-1, 1, 1024)

    def __call__(self, x):
        i = math.floor(x)
        f = x - i
        u = f * f * (3 - 2 * f)
        a = self.g[i % 1024] * f
        b = self.g[(i + 1) % 1024] * (f - 1)
        return 2 * (a + (b - a) * u)


# ---------- images and text ----------

def pil_to_surface(img):
    img = img.convert("RGBA")
    a = np.asarray(img).astype(np.float32)
    al = a[..., 3:4] / 255
    rgbp = a[..., :3] * al
    h, w = a.shape[:2]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    surf.flush()
    d = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
    d[:, :w, 0] = rgbp[..., 2]
    d[:, :w, 1] = rgbp[..., 1]
    d[:, :w, 2] = rgbp[..., 0]
    d[:, :w, 3] = a[..., 3]
    surf.mark_dirty()
    return surf


@functools.lru_cache(maxsize=None)
def _face(face, px):
    return ImageFont.truetype(face[0], px, index=face[1])


@functools.lru_cache(maxsize=None)
def _cmap(face):
    return frozenset(TTFont(face[0], fontNumber=face[1], lazy=True).getBestCmap())


@functools.lru_cache(maxsize=None)
def face_for(ch, key):
    """The face a character is drawn in: the first one in its stack that has the glyph."""
    stack = FONTS[key]
    if key != "code" and (ord(ch) >= 0x2E80 or ch in CN_PUNCT):
        stack = CN_STACK
    for face in stack:
        if ord(ch) in _cmap(face):
            return face
    return stack[0]


SUBSCRIPTS = dict(zip("₀₁₂₃₄₅₆₇₈₉", "0123456789"))  # Times New Roman has no subscript digits, so they are set as small lowered digits


def text_runs(txt, key):
    """Split a string into [run, face, subscript] pieces so mixed Chinese and Latin text can be set in two families."""
    runs = []
    for ch in txt:
        sub = ch in SUBSCRIPTS and key != "code"
        ch = SUBSCRIPTS[ch] if sub else ch
        face = runs[-1][1] if ch == " " and runs else face_for(ch, key)
        if runs and runs[-1][1] == face and runs[-1][2] == sub:
            runs[-1][0] += ch
        else:
            runs.append([ch, face, sub])
    return runs


TEXT_SS = 2.0  # text is rasterised larger than nominal so camera push-ins stay sharp
_RASTER = 2    # ...and drawn at twice that again before being scaled down, so the added weight is not stuck on whole pixels


# Per-chapter text enlargement (Chapter.TEXT_SCALE) and line-spacing factor (Chapter.LEAD_K). Every size written in a
# chapter file is multiplied by TEXT_SCALE where it is rasterised, so layout helpers (text_size, pill_size, stack)
# see the enlarged size too. Subtitles and the category tag are drawn with unscaled().
TEXT_SCALE = 1.0
LEAD_K = 0.85
MIN_TEXT = (26, 32)   # lint: error below the first, warning below the second (effective size)


class unscaled:
    def __enter__(self):
        global TEXT_SCALE
        self.old, TEXT_SCALE = TEXT_SCALE, 1.0

    def __exit__(self, *a):
        global TEXT_SCALE
        TEXT_SCALE = self.old


def text_surface(txt, key, size, color, stroke=0, stroke_color=(255, 255, 255)):
    return _text_surface(txt, key, round(size * TEXT_SCALE, 2), color, stroke, stroke_color)


@functools.lru_cache(maxsize=None)
def _text_surface(txt, key, size, color, stroke=0, stroke_color=(255, 255, 255)):
    k = TEXT_SS * _RASTER
    px = round(size * k)
    outline = round(stroke * k)
    pad = round((6 + stroke) * k)
    runs = []
    for run, face, sub in text_runs(txt, key):
        weight = 0 if key == "code" else TEXT_WEIGHT if face in (DENGXIAN, HIRAGINO) else LATIN_WEIGHT
        runs.append((run, _face(face, round(px * 0.62) if sub else px), round(px * 0.2) if sub else 0, round(px * weight)))
    width = sum(r[1].getlength(r[0]) for r in runs)
    img = Image.new("RGBA", (math.ceil(width) + 2 * pad, round((TEXT_ASC + TEXT_DESC) * px) + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = pad + round(TEXT_ASC * px)
    passes = [(outline, stroke_color)] if outline else []
    for extra, col in passes + [(0, color)]:
        x = pad
        for run, f, drop, bold in runs:
            d.text((x, base + drop), run, font=f, fill=col + (255,), anchor="ls", stroke_width=extra + bold,
                   stroke_fill=col + (255,))
            x += f.getlength(run)
    return pil_to_surface(img.resize((round(img.width / _RASTER), round(img.height / _RASTER)), Image.LANCZOS))


class _Probe:
    """Lets pipeline/render/lint.py see where text lands on screen. Does nothing unless lint.py sets `active`."""
    active = False   # set by lint.py
    on = False       # set by Chapter.frame() only while a board page is drawn (not the presenter, subtitles or tag)
    boxes = []       # one dict per text drawn: text, size, screen-space box, group
    shapes = []      # one dict per card or pill drawn: kind, screen-space box
    group = None     # draw_text calls made inside one rich() share a group and are never compared with each other
    sub = False      # the current rich() segment is a sub/superscript, so its small size is intended


PROBE = _Probe()


def _probe_text(ctx, txt, size, w, h, stroke):
    """Record the ink box of the text just placed on ctx, in screen pixels (the CTM already holds position and scale)."""
    size = size * TEXT_SCALE
    pad = (6 + stroke) * TEXT_SS               # padding text_surface() puts around the glyphs, in surface pixels
    base = pad + TEXT_ASC * size * TEXT_SS     # baseline
    box = [(pad, base - 0.80 * size * TEXT_SS), (w - pad, base - 0.80 * size * TEXT_SS),
           (w - pad, base + 0.10 * size * TEXT_SS), (pad, base + 0.10 * size * TEXT_SS)]
    pts = [ctx.user_to_device(x, y) for x, y in box]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    PROBE.boxes.append(dict(text=txt, size=size, box=(min(xs), min(ys), max(xs), max(ys)), group=PROBE.group,
                            sub=PROBE.sub))


def _probe_shape(ctx, x, y, w, h, kind):
    """Record a card's or pill's screen-space box for lint.py."""
    pts = [ctx.user_to_device(px, py) for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    PROBE.shapes.append(dict(kind=kind, box=(min(xs), min(ys), max(xs), max(ys))))


def probe_cover(alpha):
    """Call right after painting an (almost) opaque layer over the whole board: text drawn before it is hidden,
    so lint.py should stop counting it."""
    if PROBE.active and alpha >= 0.85:
        PROBE.boxes.clear()
        PROBE.shapes.clear()


def draw_text(ctx, txt, key, size, color, x, y, anchor="mm", reveal=1.0, alpha=1.0,
              scale=1.0, rot=0.0, stroke=0):
    if alpha <= 0 or reveal <= 0 or scale <= 0:
        return
    scale, ea, dy = entrance(scale)
    alpha *= ea
    if alpha <= 0:
        return
    s = text_surface(txt, key, size, tuple(color), stroke)
    w, h = s.get_width(), s.get_height()
    ox = {"l": 0, "m": w / 2, "r": w}[anchor[0]]
    oy = {"t": 0, "m": h / 2, "b": h}[anchor[1]]
    ctx.save()
    ctx.translate(x, y + dy)
    ctx.rotate(rot)
    ctx.scale(scale / TEXT_SS, scale / TEXT_SS)
    ctx.translate(-ox, -oy)
    if PROBE.active and PROBE.on and alpha >= 0.5 and reveal >= 0.99 and scale >= 0.9:
        _probe_text(ctx, txt, size, w, h, stroke)   # skipped while the element is still fading, writing or popping in
    ctx.rectangle(0, 0, w * clamp01(reveal), h)
    ctx.clip()
    ctx.set_source_surface(s, 0, 0)
    ctx.paint_with_alpha(alpha)
    ctx.restore()


def lead(upper, lower, k=None):
    """Centre-to-centre distance between two stacked lines of sizes `upper` and `lower` (board units): half of each
    ink height plus a clear gap of k times the larger size. lint.py requires at least 0.8 of the taller ink box."""
    k = LEAD_K if k is None else k
    upper, lower = upper * TEXT_SCALE, lower * TEXT_SCALE
    return 0.45 * (upper + lower) + k * max(upper, lower)


def stack(y, sizes, k=None):
    """Centre y of each line in a column that starts with its first line centred at y."""
    out = [y]
    for a, b in zip(sizes, sizes[1:]):
        out.append(out[-1] + lead(a, b, k))
    return out


def text_size(txt, key, size):
    s = text_surface(txt, key, size, INK)
    return s.get_width() / TEXT_SS, s.get_height() / TEXT_SS


_PIXEL_CACHE = {}
PIXEL_UP = 4


def _pixel_surface(surf):
    """Pixel art pre-enlarged with hard edges, so it can then be drawn smoothly at any camera scale without crawl."""
    key = id(surf)
    if key not in _PIXEL_CACHE:
        w, h = surf.get_width(), surf.get_height()
        big = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * PIXEL_UP, h * PIXEL_UP)
        c = cairo.Context(big)
        c.scale(PIXEL_UP, PIXEL_UP)
        c.set_source_surface(surf, 0, 0)
        c.get_source().set_filter(cairo.FILTER_NEAREST)
        c.paint()
        _PIXEL_CACHE[key] = (surf, big)
    return _PIXEL_CACHE[key][1]


def draw_image(ctx, surf, x, y, scale=1.0, rot=0.0, anchor=(0.5, 0.5), alpha=1.0, nearest=False):
    scale, ea, dy = entrance(scale)
    alpha *= ea
    if alpha <= 0 or scale <= 0:
        return
    if nearest:
        surf, scale = _pixel_surface(surf), scale / PIXEL_UP
    w, h = surf.get_width(), surf.get_height()
    ctx.save()
    ctx.translate(x, y + dy)
    ctx.rotate(rot)
    ctx.scale(scale, scale)
    ctx.translate(-w * anchor[0], -h * anchor[1])
    ctx.set_source_surface(surf, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_BILINEAR if nearest else cairo.FILTER_GOOD)
    ctx.paint_with_alpha(alpha)
    ctx.restore()


@functools.lru_cache(maxsize=None)
def illustration(name, height=None):
    """A generated illustration from assets/illustrations, optionally resized to a pixel height."""
    img = Image.open(ROOT / f"assets/illustrations/{name}.png").convert("RGBA")
    if height:
        img = img.resize((round(img.width * height / img.height), height), Image.LANCZOS)
    return pil_to_surface(img)


def grid_mesh(nx, ny, w, h):
    """Source points (row-major, (nx+1)*(ny+1) of them) and triangles for a regular grid over a w×h image."""
    pts = [(w * i / nx, h * j / ny) for j in range(ny + 1) for i in range(nx + 1)]
    tris = []
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            b, c, d = a + 1, a + nx + 1, a + nx + 2
            tris += [(a, b, c), (b, d, c)]
    return pts, tris


def draw_mesh(ctx, surf, src, dst, tris, alpha=1.0, grow=1.0):
    """Texture-map `surf` through a deformed triangle mesh: one affine per triangle, clipped to that triangle.

    Triangles are grown slightly about their centroid so neighbours overlap and no seams show.
    """
    if alpha <= 0:
        return
    if alpha < 1:
        ctx.push_group()
    for tri in tris:
        (u0, v0), (u1, v1), (u2, v2) = (src[i] for i in tri)
        (x0, y0), (x1, y1), (x2, y2) = (dst[i] for i in tri)
        det = (u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0)
        if abs(det) < 1e-9:
            continue
        xx = ((x1 - x0) * (v2 - v0) - (x2 - x0) * (v1 - v0)) / det
        xy = ((x2 - x0) * (u1 - u0) - (x1 - x0) * (u2 - u0)) / det
        yx = ((y1 - y0) * (v2 - v0) - (y2 - y0) * (v1 - v0)) / det
        yy = ((y2 - y0) * (u1 - u0) - (y1 - y0) * (u2 - u0)) / det
        if abs(xx * yy - xy * yx) < 1e-9:
            continue
        cx, cy = (x0 + x1 + x2) / 3, (y0 + y1 + y2) / 3
        ctx.save()
        for n, (x, y) in enumerate(((x0, y0), (x1, y1), (x2, y2))):
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) or 1.0
            (ctx.line_to if n else ctx.move_to)(x + dx / d * grow, y + dy / d * grow)
        ctx.close_path()
        ctx.clip()
        ctx.transform(cairo.Matrix(xx, yx, xy, yy, x0 - xx * u0 - xy * v0, y0 - yx * u0 - yy * v0))
        ctx.set_source_surface(surf, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
        ctx.paint()
        ctx.restore()
    if alpha < 1:
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(alpha)


# ---------- hand-drawn strokes ----------

def jitter(pts, seed, amp=1.6):
    """Kept for old call sites: lines are drawn clean now, frames and boxes must be true rectangles."""
    return list(pts)


def partial(pts, p):
    if p >= 1:
        return pts
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seg)
    target = total * clamp01(p)
    out = [pts[0]]
    acc = 0.0
    for i, s in enumerate(seg):
        if acc + s >= target:
            f = (target - acc) / s if s else 0
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
            return out
        out.append(pts[i + 1])
        acc += s
    return out


def stroke(ctx, pts, p, color, width=5, alpha=1.0, dash=None):
    if p <= 0:
        return
    q = partial(pts, p)
    if len(q) < 2:
        return
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_width(width)
    ctx.set_source_rgba(*rgb(color, alpha))
    if dash:
        ctx.set_dash(dash)
    ctx.move_to(*q[0])
    for pt in q[1:]:
        ctx.line_to(*pt)
    ctx.stroke()
    ctx.restore()


def line_pts(x0, y0, x1, y1, n=24):
    return [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]


def rect_pts(x, y, w, h, r=18):
    """A closed rounded rectangle as a polyline (smooth corners), starting at the top edge after the first corner."""
    pts = []
    corners = [(x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)]
    pts += line_pts(x + r, y, x + w - r, y)[:-1]
    for i, (cx, cy, a0) in enumerate(corners):
        for k in range(17):
            a = math.radians(a0 + 90 * k / 16)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        nxt = [(x + w, y + r, x + w, y + h - r), (x + w - r, y + h, x + r, y + h),
               (x, y + h - r, x, y + r), None][i]
        if nxt:
            pts += line_pts(*nxt)[1:-1]
    pts.append((x + r, y))
    return pts


def round_rect_path(ctx, x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def stroke_round_rect(ctx, x, y, w, h, r, color, width=4, alpha=1.0, dash=None):
    """A crisp rounded-rectangle outline (true arcs and straight edges)."""
    ctx.save()
    ctx.new_path()
    round_rect_path(ctx, x, y, w, h, r)
    ctx.set_line_width(width)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgba(*rgb(color, alpha))
    if dash:
        ctx.set_dash(dash)
    ctx.stroke()
    ctx.restore()


def ellipse_pts(cx, cy, rx, ry, a0=-100, turns=1.08, n=90):
    return [(cx + rx * math.cos(math.radians(a0 + 360 * turns * i / n)),
             cy + ry * math.sin(math.radians(a0 + 360 * turns * i / n))) for i in range(n + 1)]


def arrow(ctx, x0, y0, x1, y1, p, color, width=5, seed=0, head=18):
    pts = jitter(line_pts(x0, y0, x1, y1), seed, 1.2)
    stroke(ctx, pts, p, color, width)
    if p > 0.85:
        hp = clamp01((p - 0.85) / 0.15)
        a = math.atan2(y1 - y0, x1 - x0)
        for da in (2.6, -2.6):
            ex, ey = x1 + head * math.cos(a + da), y1 + head * math.sin(a + da)
            stroke(ctx, line_pts(x1, y1, ex, ey, 4), hp, color, width)


def fill_round_rect(ctx, x, y, w, h, r, color, alpha=1.0):
    ctx.save()
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()
    ctx.set_source_rgba(*rgb(color, alpha))
    ctx.fill()
    ctx.restore()


# ---------- whiteboard widgets shared by chapters ----------

GREY = (120, 120, 130)
PURPLE = (140, 90, 190)


def sprite(name):
    return pil_to_surface(Image.open(ROOT / f"assets/sprites/{name}.png"))


def rich(ctx, segs, x, y, anchor="m", alpha=1.0, scale=1.0):
    """Lay out (text, font, size, color[, dy]) segments on one baseline; used for subscripts and mixed fonts."""
    widths = [text_size(s[0], s[1], s[2])[0] - 10 for s in segs]
    total = sum(widths)
    x0 = {"l": 0, "m": -total / 2, "r": -total}[anchor]
    scale, ea, dy = entrance(scale)
    alpha *= ea
    if alpha <= 0 or scale <= 0:
        return
    ctx.save()
    ctx.translate(x, y + dy)
    ctx.scale(scale, scale)
    cx = x0
    PROBE.group = object()
    for s, w in zip(segs, widths):
        dy = s[4] if len(s) > 4 else 0
        PROBE.sub = dy != 0
        draw_text(ctx, s[0], s[1], s[2], s[3], cx - 5, dy, anchor="lm", alpha=alpha)
        cx += w
    PROBE.group, PROBE.sub = None, False
    ctx.restore()


PILL_PAD_X = 0.55   # pill side padding, in font sizes


def pill_size(txt, size):
    tw, th = text_size(txt, "hand", size)
    size = size * TEXT_SCALE
    return tw - 12 + 2 * PILL_PAD_X * size, size * 1.5


def pill(ctx, x, y, txt, col, s=1.0, size=30, fill=(255, 255, 255)):
    """Capsule label centred at (x, y); its height is 1.5x the font size, text centred inside."""
    if s <= 0:
        return
    s, a, dy = entrance(s)
    if a <= 0:
        return
    w, h = pill_size(txt, size)
    ctx.save()
    ctx.translate(x, y + dy)
    ctx.scale(s, s)
    ctx.push_group()
    fill_round_rect(ctx, -w / 2, -h / 2, w, h, h / 2, fill)
    stroke_round_rect(ctx, -w / 2, -h / 2, w, h, h / 2, col, max(3.0, size * TEXT_SCALE * 0.075))
    draw_text(ctx, txt, "hand", size, col, 0, 0)
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(a)
    ctx.restore()
    if PROBE.active and PROBE.on and a >= 0.5:
        _probe_shape(ctx, x - w / 2 * s, y - h / 2 * s, w * s, h * s, "pill")


def card(ctx, x, y, w, h, col, fill, s=1.0, seed=0, width=4, shadow=True, r=22):
    """Rounded card with a clean outline and a soft offset shadow so it lifts off the paper."""
    if s <= 0:
        return
    _, a, dy = entrance(s)
    if a <= 0:
        return
    ctx.save()
    ctx.translate(0, dy)
    ctx.push_group()
    if shadow:
        fill_round_rect(ctx, x + 5, y + 8, w, h, r, (60, 60, 90), 0.10)
    fill_round_rect(ctx, x, y, w, h, r, fill)
    stroke_round_rect(ctx, x, y, w, h, r, col, width)
    ctx.pop_group_to_source()
    ctx.paint_with_alpha(a)
    ctx.restore()
    if PROBE.active and PROBE.on and a >= 0.5:
        _probe_shape(ctx, x, y, w, h, "card")


# ---------- timeline ----------

class Timeline:
    LEAD, GAP, TRANS, TAIL = 0.7, 0.45, 1.0, 2.2

    def __init__(self, audio_dir, tail=None):
        if tail is not None:
            self.TAIL = tail
        self.lines = json.loads((Path(audio_dir) / "timeline.json").read_text(encoding="utf-8"))
        t = self.LEAD
        self.start = {}
        self.switch = []
        for i, ln in enumerate(self.lines):
            self.start[ln["id"]] = t
            t += ln["duration"] + self.GAP
            nxt = self.lines[i + 1] if i + 1 < len(self.lines) else None
            if nxt and nxt["scene"] != ln["scene"]:
                self.switch.append((t - self.GAP + 0.15, ln["scene"], nxt["scene"]))
                t += self.TRANS
        self.total = t + self.TAIL
        self.by_id = {ln["id"]: ln for ln in self.lines}

    def cue(self, lid, key, frac=0.0):
        ln = self.by_id[lid]
        text = ln["text"]
        idx = text.index(key) + frac * len(key)
        return self.start[lid] + ln["duration"] * idx / len(text)

    def end(self, lid):
        return self.start[lid] + self.by_id[lid]["duration"]

    def subtitles(self):
        out = []
        for ln in self.lines:
            text = ln["text"]
            parts = [p for p in re.split(r"(?<=[。！？；])", text) if p]
            chunks = []
            for p in parts:
                if len(p) > 24:
                    sub = [s for s in re.split(r"(?<=，)", p) if s]
                    buf = ""
                    for s in sub:
                        if buf and len(buf) + len(s) > 24:
                            chunks.append(buf)
                            buf = s
                        else:
                            buf += s
                    if buf:
                        chunks.append(buf)
                else:
                    chunks.append(p)
            pos = 0
            for c in chunks:
                a = self.start[ln["id"]] + ln["duration"] * pos / len(text)
                pos += len(c)
                b = self.start[ln["id"]] + ln["duration"] * pos / len(text)
                out.append((a, b, c.strip("，。；")))
        return out


# ---------- simulations ----------

def sim_mushroom_sway(total):
    n = int(total * FPS) + 2
    wind = Noise1D(7)
    w0, zeta = 2 * math.pi * 1.1, 0.14
    th, om = 0.0, 0.0
    out = np.zeros(n)
    sub = 8
    dt = 1 / FPS / sub
    for i in range(n):
        for k in range(sub):
            t = (i * sub + k) * dt
            torque = 22 * (wind(t * 0.6) + 0.35)
            acc = -w0 * w0 * th - 2 * zeta * w0 * om + torque
            om += acc * dt
            th += om * dt
        out[i] = th
    return out


def euler_explicit(r0, dt, steps):
    x, v = r0, 0.0
    pts = [(x, v)]
    for _ in range(steps):
        x, v = x + v * dt, v - x * dt
        pts.append((x, v))
    return pts


def euler_semi(r0, dt, steps):
    x, v = r0, 0.0
    pts = [(x, v)]
    for _ in range(steps):
        v = v - x * dt
        x = x + v * dt
        pts.append((x, v))
    return pts



# ---------- teacher ----------

def sticker(img, outline=7, pad=24):
    img = img.convert("RGBA")
    w, h = img.size
    canvas = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    a = Image.new("L", canvas.size, 0)
    a.paste(img.getchannel("A"), (pad, pad))
    grown = a.filter(ImageFilter.MaxFilter(2 * outline + 1)).filter(ImageFilter.GaussianBlur(1))
    shadow = grown.filter(ImageFilter.GaussianBlur(8)).point(lambda v: v * 0.22)
    sh = Image.new("RGBA", canvas.size, (30, 40, 60, 0))
    sh.putalpha(shadow)
    canvas = Image.alpha_composite(canvas, sh.transform(canvas.size, Image.AFFINE, (1, 0, -5, 0, 1, -8)))
    white = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    white.putalpha(grown)
    canvas = Image.alpha_composite(canvas, white)
    canvas.alpha_composite(img, (pad, pad))
    arr = np.asarray(img.getchannel("A"))
    xs = np.nonzero(arr[-8:].max(axis=0) > 128)[0]
    body_x = (xs.min() + xs.max()) / 2 if len(xs) else w / 2
    return canvas, ((pad + body_x) / canvas.width, (pad + h) / canvas.height), h


def star(ctx, x, y, r, color, alpha=1.0):
    if r <= 0 or alpha <= 0:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.move_to(0, -r)
    for i in range(1, 8):
        a = -math.pi / 2 + i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.32
        ctx.line_to(rr * math.cos(a), rr * math.sin(a))
    ctx.close_path()
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.set_line_width(5)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke_preserve()
    ctx.set_source_rgba(*rgb(color, alpha))
    ctx.fill()
    ctx.restore()


class Presenter:
    """Fixed bottom-right presenter: pose follows the action, lips follow the voice."""

    X, SCALE, PAD = 1662, 0.66, 24
    T_IN = 0.35
    FADE = 0.16

    def __init__(self, tl, schedule, entrance=True):
        d = ROOT / "assets/pilot/presenter"
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        self.skin = tuple(meta["skin"])
        self.poses = {}
        self.mouths = [pil_to_surface(Image.open(d / f"mouth_{i}.png").convert("RGBA")) for i in range(5)]
        for name, info in meta["poses"].items():
            canvas, _, _ = sticker(Image.open(d / info.get("rest", f"{name}.png")), outline=0, pad=self.PAD)
            blink = None
            if info.get("blink"):
                b = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
                b.alpha_composite(Image.open(d / f"{name}_blink.png"), (self.PAD, self.PAD))
                blink = pil_to_surface(b)
            self.poses[name] = dict(surf=pil_to_surface(canvas), blink=blink, bottom=info["bottom"],
                                    mouth=info.get("mouth"), mouth_w=info.get("mouth_w", 48))
        self.open = self._envelope(tl)
        rng = np.random.default_rng(5)
        self.blinks = []
        t = 2.0
        while t < tl.total:
            self.blinks.append(t)
            t += rng.uniform(2.5, 5.0)
        self.schedule = sorted([(0.0, "front")] + list(schedule))
        self.entrance = entrance
        if not entrance:
            self.T_IN = -10.0

    def events(self):
        ev = [(self.T_IN, "pop", 0.5), (self.T_IN + 0.05, "ding", 0.25)] if self.entrance else []
        for t, pose in self.schedule:
            if pose == "surprised":
                ev.append((t, "boing", 0.3))
            elif pose == "happy":
                ev.append((t, "ding", 0.2))
        return ev

    @staticmethod
    def _envelope(tl):
        n = int(tl.total * FPS) + 2
        raw = np.zeros(n)
        hop = SR // FPS
        for ln in tl.lines:
            with wave.open(ln["wav"]) as w:
                data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
            frames = len(data) // hop
            rms = np.sqrt(np.mean(data[: frames * hop].reshape(frames, hop) ** 2, axis=1))
            ref = np.percentile(rms[rms > 0.005], 90) if np.any(rms > 0.005) else 1.0
            level = np.clip((rms / ref - 0.12) / 0.8, 0, 1) ** 0.75
            s = int(round(tl.start[ln["id"]] * FPS))
            e = min(n, s + frames)
            raw[s:e] = level[: e - s]
        out = np.zeros(n)
        v = 0.0
        for i, x in enumerate(raw):
            v += (x - v) * (0.75 if x > v else 0.45)
            out[i] = v
        return out

    def _to_screen(self, pose, px, py, s):
        return self.X + (px - 432) * s, H + (py - self.poses[pose]["bottom"]) * s

    def _draw_mouth(self, ctx, pose, o):
        p = self.poses[pose]
        mx, my = p["mouth"]
        mx += self.PAD
        my += self.PAD
        k = max(0.55, min(1.0, p["mouth_w"] / 48))
        ctx.save()
        ctx.set_source_rgba(*rgb(self.skin))
        ctx.save()
        ctx.translate(mx, my + 1)
        ctx.scale(36 * k + 2, 15)
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()
        ctx.fill()
        ctx.restore()
        # image2 mouth shapes 1-4 (0 is the closed one baked into the rest pose), picked by how loud the voice is
        surf = self.mouths[1 + min(3, int(o / 0.26))]
        w = (34 + 16 * o) * k
        draw_image(ctx, surf, mx, my - 5, scale=w / surf.get_width(), anchor=(0.5, 0.0))

    def _draw_pose(self, ctx, t, pose, s, alpha, live):
        p = self.poses[pose]
        ctx.save()
        ctx.translate(self.X, H)
        ctx.scale(s, s)
        ctx.translate(-(432 + self.PAD), -(p["bottom"] + self.PAD))
        ctx.push_group()
        ctx.set_source_surface(p["surf"], 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_BEST)
        ctx.paint()
        if live and p["blink"] is not None and any(0 <= t - b < 0.13 for b in self.blinks):
            ctx.set_source_surface(p["blink"], 0, 0)
            ctx.get_source().set_filter(cairo.FILTER_BEST)
            ctx.paint()
        if live and p["mouth"] is not None:
            o = float(self.open[min(int(t * FPS), len(self.open) - 1)])
            if o > 0.06:
                self._draw_mouth(ctx, pose, o)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(alpha)
        ctx.restore()

    def _entrance_fx(self, ctx, te):
        cx, cy = self.X, H - 330
        if te < 0.6:
            r = 60 + 420 * ease_out(te / 0.6)
            ctx.save()
            ctx.set_source_rgba(1, 1, 1, 0.9 * (1 - te / 0.6))
            ctx.set_line_width(18 * (1 - te / 0.6) + 2)
            ctx.arc(cx, cy, r, 0, 2 * math.pi)
            ctx.stroke()
            ctx.restore()
        if te < 0.9:
            for i in range(10):
                a = i * 2 * math.pi / 10 + 0.3
                d = 230 + 260 * ease_out(te / 0.9)
                x, y = cx + d * math.cos(a), cy + d * math.sin(a) * 0.8
                col = [BLUE, ORANGE, GREEN, (240, 120, 170)][i % 4]
                star(ctx, x, y, 22 * (1 - 0.5 * te), col, 1 - te / 0.9)

    def _decor(self, ctx, pose, dt, s):
        if pose == "surprised" and dt < 1.6:
            x, y = self._to_screen(pose, 20, 120, s)
            draw_text(ctx, "!", "hand", 110, RED, x, y, rot=-0.2, scale=pop(dt), stroke=7)
        elif pose == "think":
            x, y = self._to_screen(pose, 20, 130, s)
            draw_text(ctx, "?", "hand", 100, BLUE, x, y - 8 * math.sin(dt * 3), rot=-0.15, scale=pop(dt), stroke=7)
        elif pose == "happy" and dt < 1.8:
            for i, (px, py) in enumerate([(90, 330), (150, 130), (790, 300)]):
                x, y = self._to_screen(pose, px, py, s)
                tw = 0.7 + 0.3 * math.sin(dt * 9 + i * 2)
                star(ctx, x, y, 26 * pop(dt - 0.1 * i) * tw, (255, 190, 50), 1 - clamp01((dt - 1.3) / 0.5))

    def draw(self, ctx, t):
        te = t - self.T_IN
        if te < 0:
            return
        enter = spring_pop(te * 1.15)
        idx = max(i for i, (t0, _) in enumerate(self.schedule) if t0 <= t)
        t0, pose = self.schedule[idx]
        dt = t - t0
        prev = self.schedule[idx - 1][1] if idx > 0 else pose
        bump = 1 + 0.045 * math.exp(-9 * dt) * math.sin(16 * dt) if prev != pose else 1.0
        s = self.SCALE * enter * bump
        self._entrance_fx(ctx, te)
        if prev != pose and dt < self.FADE:
            f = dt / self.FADE
            self._draw_pose(ctx, t, prev, s, 1 - f, False)
            self._draw_pose(ctx, t, pose, s, f, False)
        else:
            self._draw_pose(ctx, t, pose, s, min(1.0, te / 0.08), True)
        self._decor(ctx, pose, dt, s)


# ---------- audio ----------

def sfx(name):
    rng = np.random.default_rng(abs(hash(name)) % 2**32)
    def env(n, attack, decay):
        t = np.arange(n) / SR
        return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t * decay)
    if name in ("whoosh", "whoosh_s"):
        d = 0.75 if name == "whoosh" else 0.45
        n = int(d * SR)
        noise = rng.normal(0, 1, n)
        t = np.arange(n) / SR
        out = np.zeros(n)
        y = 0.0
        for i in range(n):
            a = 0.02 + 0.25 * math.sin(math.pi * t[i] / d) ** 2
            y += a * (noise[i] - y)
            out[i] = y
        return out * np.sin(np.pi * t / d) ** 2 * 2.5
    if name == "pop":
        n = int(0.09 * SR)
        t = np.arange(n) / SR
        f = 500 + 900 * t / 0.09
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.003, 40)
    if name == "tick":
        n = int(0.05 * SR)
        return rng.normal(0, 1, n) * env(n, 0.001, 120) * 0.6
    if name == "pen":
        n = int(0.45 * SR)
        x = rng.normal(0, 1, n)
        x = np.diff(x, prepend=0)
        t = np.arange(n) / SR
        bumps = 0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 7 * t))
        return x * bumps * np.sin(np.pi * t / 0.45) * 0.25
    if name == "boing":
        n = int(0.6 * SR)
        t = np.arange(n) / SR
        f = 220 + 60 * np.sin(2 * np.pi * 9 * t) * np.exp(-3 * t)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.005, 5)
    if name == "boom":
        n = int(1.0 * SR)
        t = np.arange(n) / SR
        noise = rng.normal(0, 1, n)
        k = np.ones(40) / 40
        low = np.convolve(noise, k, mode="same") * 4
        return (low * env(n, 0.002, 6) + np.sin(2 * np.pi * 55 * t) * env(n, 0.002, 4)) * 0.9
    if name == "slurp":
        n = int(0.22 * SR)
        t = np.arange(n) / SR
        f = 250 + 1300 * (t / 0.22) ** 1.5
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.22) * 0.8
    if name == "ding":
        n = int(1.4 * SR)
        t = np.arange(n) / SR
        return (np.sin(2 * np.pi * 1318 * t) + 0.5 * np.sin(2 * np.pi * 1976 * t)) * env(n, 0.002, 3.5) * 0.6
    raise KeyError(name)


def bgm(total):
    n = int(total * SR)
    out = np.zeros(n)
    beat = 60 / 100
    chords = [[261.6, 329.6, 392.0], [220.0, 261.6, 329.6], [174.6, 220.0, 261.6], [196.0, 246.9, 293.7]]
    note_n = int(beat / 2 * SR * 1.8)
    tt = np.arange(note_n) / SR
    i = 0
    t = 0.0
    while t < total:
        ch = chords[int(t / (beat * 8)) % 4]
        f = ch[i % 3] * (2 if (i // 3) % 2 else 1)
        tone = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 6)
        s = int(t * SR)
        e = min(n, s + note_n)
        out[s:e] += tone[: e - s] * 0.5
        i += 1
        t += beat / 2
    return out


def mix_audio(tl, events, path):
    n = int(tl.total * SR) + SR
    voice = np.zeros(n)
    speaking = np.zeros(n)
    for ln in tl.lines:
        with wave.open(ln["wav"]) as w:
            data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
        rms = np.sqrt(np.mean(data ** 2)) + 1e-9
        data *= 0.12 / rms
        s = int(tl.start[ln["id"]] * SR)
        voice[s:s + len(data)] += data
        speaking[s:s + len(data)] = 1
    duck = np.convolve(speaking, np.ones(SR // 5) / (SR // 5), mode="same")
    music = bgm(tl.total + 1)[:n] * 0.06 * (1 - 0.55 * duck)
    ts = np.arange(n) / SR
    music *= np.clip((tl.total - 0.15 - ts) / 2.5, 0, 1) * np.clip(ts / 0.6, 0, 1)
    fx = np.zeros(n)
    cache = {}
    for t, name, g in events:
        if name not in cache:
            s = sfx(name)
            cache[name] = s / (np.max(np.abs(s)) + 1e-9)
        s = cache[name]
        i = int(t * SR)
        e = min(n, i + len(s))
        if 0 <= i < n:
            fx[i:e] += s[: e - i] * g * 0.35
    mixed = voice + music + fx
    peak = np.max(np.abs(mixed))
    if peak > 0.98:
        mixed *= 0.98 / peak
    pcm = (mixed * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())



# ---------- chapter base and runner ----------

class Chapter:
    """Subclasses set SCENES (scene name -> method name) and fill cues, events, camera moves and presenter schedule.

    The board is drawn in 1920x1080 "board" units and placed on screen by a camera (S, tx, ty):
    screen = S * board + (tx, ty). The presenter and subtitles sit on top in screen space and never move.
    """

    SCENES: dict = {}
    STAGE = (0.88, -20.0, -6.0)   # default camera for whiteboard scenes
    SCENE_CAM: dict = {}          # per-scene default camera overrides
    FOCUS = (690.0, 478.0)        # centre of the screen area left of the presenter
    FREE = (1300.0, 900.0)        # size of that area; look() fits a board rect into it
    ZMAX = 1.3                    # largest push-in relative to STAGE (unused while FIXED_CAM)
    BREATH = (0.0, 9.0)           # no in-out drift: the page scale never changes
    FIXED_CAM = True              # every whiteboard page uses STAGE; fit() returns it and look()/back() do nothing
    TAIL = None                   # seconds held after the last line; None keeps the timeline default
    FADE_IN, FADE_OUT = 0.35, 0.0
    TEXT_SCALE = 1.0              # enlarges every text size written in the chapter (see engine.TEXT_SCALE)
    LEAD_K = 0.85                 # clear gap between stacked lines, in heights of the larger one
    MIN_TEXT = (26, 32)           # lint: smallest effective text size (error, warning)

    def __init__(self, tl):
        global TEXT_SCALE, LEAD_K, MIN_TEXT
        TEXT_SCALE, LEAD_K, MIN_TEXT = self.TEXT_SCALE, self.LEAD_K, self.MIN_TEXT
        self.tl = tl
        self.subs = tl.subtitles()
        self.events = []
        self._cams = []
        for t, _, _ in tl.switch:
            self.events.append((t, "whoosh", 0.55))
        self.setup()
        for t, _, b in tl.switch:
            self._cams.append((t, 0.0, self.SCENE_CAM.get(b, self.STAGE)))
        self._cams.sort(key=lambda c: c[0])
        self._cam0 = self.SCENE_CAM.get(tl.lines[0]["scene"], self.STAGE)
        self.teacher = Presenter(tl, self.schedule(), entrance=self.entrance())
        self.events += self.teacher.events()

    def setup(self):
        pass

    def schedule(self):
        return []

    def entrance(self):
        return True

    def cue(self, lid, key, frac=0.0):
        return self.tl.cue(lid, key, frac)

    # ----- camera -----
    def scene_name(self, t):
        cur = self.tl.lines[0]["scene"]
        for ts, _, b in self.tl.switch:
            if t >= ts:
                cur = b
        return cur

    def fit(self, x0, y0, x1, y1, zmax=None):
        """The camera that centres the board rect (x0, y0)-(x1, y1) in the free area, as large as it fits."""
        if self.FIXED_CAM:
            return self.STAGE
        s = min(self.FREE[0] / (x1 - x0), self.FREE[1] / (y1 - y0), self.STAGE[0] * (zmax or self.ZMAX))
        return s, self.FOCUS[0] - s * (x0 + x1) / 2, self.FOCUS[1] - s * (y0 + y1) / 2

    def area(self, a, b=None, scene=None):
        """Board-unit rectangle covered by anchor cells a..b (e.g. "A1", "C3"; see layout.py) under the scene's
        starting camera (the default camera when no scene is given)."""
        from . import layout
        cam = self.SCENE_CAM.get(scene, self.STAGE) if scene else self.STAGE
        return layout.board_rect(cam, layout.screen_rect(a, b))

    def look(self, t, x0, y0, x1, y1, dur=1.5, zmax=None):
        """From time t, ease the camera so the board rect (x0, y0)-(x1, y1) fills the free area."""
        if self.FIXED_CAM:
            return
        self._cams.append((t, dur, self.fit(x0, y0, x1, y1, zmax)))

    def back(self, t, dur=1.5):
        """From time t, ease the camera back to the scene's default framing."""
        if self.FIXED_CAM:
            return
        self._cams.append((t, dur, self.SCENE_CAM.get(self.scene_name(t), self.STAGE)))

    def camera(self, t):
        state = self._cam0
        for t0, dur, target in self._cams:
            if t < t0:
                break
            f = 1.0 if dur <= 0 else ease_io((t - t0) / dur)
            state = tuple(a + (b - a) * f for a, b in zip(state, target))
        return state

    def draw_board(self, ctx):
        ctx.set_source_rgba(*rgb(PAPER))
        ctx.paint()
        x0, y0, x1, y1 = ctx.clip_extents()
        ctx.set_source_rgba(*rgb(GRIDC))
        ctx.set_line_width(1.2)
        for x in range(int(x0 // 48) * 48, int(x1) + 48, 48):
            ctx.move_to(x + 0.5, y0)
            ctx.line_to(x + 0.5, y1)
        for y in range(int(y0 // 48) * 48, int(y1) + 48, 48):
            ctx.move_to(x0, y + 0.5)
            ctx.line_to(x1, y + 0.5)
        ctx.stroke()

    def scene_at(self, t):
        """Scenes on screen at t as (draw fn, screen-space x offset, time used to evaluate the camera)."""
        scenes = {k: getattr(self, v) for k, v in self.SCENES.items()}
        cur = self.tl.lines[0]["scene"]
        for ts, a, b in self.tl.switch:
            if t < ts:
                return [(scenes[cur], 0.0, t)]
            if t < ts + 0.9:
                e = ease_io((t - ts) / 0.9)
                return [(scenes[a], -W * e, ts - 1e-3), (scenes[b], W * (1 - e), t)]
            cur = b
        return [(scenes[cur], 0.0, t)]

    def draw_overlay(self, ctx, t):
        """Screen-space extras drawn above the board and presenter (e.g. the category tag); nothing by default."""

    def draw_subtitle(self, ctx, t):
        cx, cy = self.FOCUS[0] + 10, 1000
        for a, b, txt in self.subs:
            if a <= t < b:
                tw, th = text_size(txt, "sub", 42)
                fill_round_rect(ctx, cx - tw / 2 - 18, cy - th / 2 - 4, tw + 36, th + 8, 14, (20, 20, 30), 0.6)
                draw_text(ctx, txt, "sub", 42, (255, 255, 255), cx, cy)
                return

    def frame(self, t):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(surf)
        amp, period = self.BREATH
        breath = 1 + amp * math.sin(2 * math.pi * t / period)
        fx, fy = self.FOCUS
        for fn, dx, tc in self.scene_at(t):
            s, tx, ty = self.camera(tc)
            s, tx, ty = s * breath, fx - (fx - tx) * breath, fy - (fy - ty) * breath
            ctx.save()
            ctx.rectangle(dx, 0, W, H)
            ctx.clip()
            ctx.translate(dx + tx, ty)
            ctx.scale(s, s)
            PROBE.on = True
            fn(ctx, t)
            PROBE.on = False
            ctx.restore()
        self.teacher.draw(ctx, t)
        with unscaled():
            self.draw_overlay(ctx, t)
            self.draw_subtitle(ctx, t)
        veil = 0.0
        if self.FADE_IN and t < self.FADE_IN:
            veil = 1 - t / self.FADE_IN
        if self.FADE_OUT and t > self.tl.total - self.FADE_OUT:
            veil = max(veil, clamp01((t - (self.tl.total - self.FADE_OUT)) / (self.FADE_OUT - 0.1)))
        if veil > 0:
            ctx.set_source_rgba(*rgb(PAPER, veil))
            ctx.paint()
        surf.flush()
        return surf


def write_srt(tl, path):
    """The burnt-in subtitles as an .srt file, with the same text and timing as on screen."""
    def stamp(t):
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    blocks = [f"{i}\n{stamp(a)} --> {stamp(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(tl.subtitles(), 1)]
    Path(path).write_text("\n".join(blocks), encoding="utf-8")


def run(chapter_cls, name):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills")
    ap.add_argument("--out", default=f"build/{name}/{name}.mp4")
    args = ap.parse_args()
    tl = Timeline(ROOT / f"build/{name}/audio", tail=chapter_cls.TAIL)
    ch = chapter_cls(tl)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.stills:
        sdir = out.parent / "stills"
        sdir.mkdir(exist_ok=True)
        for f in sdir.glob("*.png"):
            f.unlink()
        for s in args.stills.split(","):
            t = float(s)
            ch.frame(t).write_to_png(str(sdir / f"{t:06.1f}.png"))
        print("total", round(tl.total, 2))
        return
    wav = out.with_suffix(".wav")
    mix_audio(tl, ch.events, wav)
    write_srt(tl, out.with_suffix(".srt"))
    nframes = int(tl.total * FPS)
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
        stdin=subprocess.PIPE,
    )
    for i in range(nframes):
        proc.stdin.write(bytes(ch.frame(i / FPS).get_data()))
        if i % 600 == 0:
            print(f"frame {i}/{nframes}", flush=True)
    proc.stdin.close()
    proc.wait()
    print("wrote", out, round(tl.total, 1), "s")
