"""Render the pilot clip: pixel world opening, CG whiteboard, explicit vs semi-implicit Euler.

Usage:
  .venv/bin/python pilot/render_pilot.py --audio build/pilot/audio_kl --out build/pilot/pilot_noteacher.mp4
  .venv/bin/python pilot/render_pilot.py --audio build/pilot/audio_kl --stills 5,30,60
"""

import argparse
import functools
import json
import math
import re
import subprocess
import wave
from pathlib import Path

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS, SR = 1920, 1080, 30, 48000

HANNOTATE = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/00bfc46ccb002b730e29def5116e0a571fb617d8.asset/AssetData/Hannotate.ttc"
FONTS = {
    "hand": (HANNOTATE, 2),
    "sub": ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2),
    "mono": ("/System/Library/Fonts/Menlo.ttc", 1),
}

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


def pop(t, dur=0.6):
    """Damped-spring scale for pop-ins: 0 before t=0, overshoots, settles to 1."""
    if t <= 0:
        return 0.0
    return 1 - math.exp(-7 * t) * math.cos(14 * t)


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
def font(key, size):
    path, idx = FONTS[key]
    return ImageFont.truetype(path, size, index=idx)


@functools.lru_cache(maxsize=None)
def text_surface(txt, key, size, color, stroke=0, stroke_color=(255, 255, 255)):
    f = font(key, size)
    asc, desc = f.getmetrics()
    l, _, r, _ = f.getbbox(txt, stroke_width=stroke)
    pad = 6 + stroke
    img = Image.new("RGBA", (r - l + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((pad - l, pad), txt, font=f, fill=color + (255,),
                             stroke_width=stroke, stroke_fill=stroke_color + (255,))
    return pil_to_surface(img)


def draw_text(ctx, txt, key, size, color, x, y, anchor="mm", reveal=1.0, alpha=1.0,
              scale=1.0, rot=0.0, stroke=0):
    if alpha <= 0 or reveal <= 0 or scale <= 0:
        return
    s = text_surface(txt, key, size, tuple(color), stroke)
    w, h = s.get_width(), s.get_height()
    ox = {"l": 0, "m": w / 2, "r": w}[anchor[0]]
    oy = {"t": 0, "m": h / 2, "b": h}[anchor[1]]
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(scale, scale)
    ctx.translate(-ox, -oy)
    ctx.rectangle(0, 0, w * clamp01(reveal), h)
    ctx.clip()
    ctx.set_source_surface(s, 0, 0)
    ctx.paint_with_alpha(alpha)
    ctx.restore()


def text_size(txt, key, size):
    s = text_surface(txt, key, size, INK)
    return s.get_width(), s.get_height()


def draw_image(ctx, surf, x, y, scale=1.0, rot=0.0, anchor=(0.5, 0.5), alpha=1.0, nearest=False):
    w, h = surf.get_width(), surf.get_height()
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(scale, scale)
    ctx.translate(-w * anchor[0], -h * anchor[1])
    ctx.set_source_surface(surf, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_NEAREST if nearest else cairo.FILTER_GOOD)
    ctx.paint_with_alpha(alpha)
    ctx.restore()


# ---------- hand-drawn strokes ----------

def jitter(pts, seed, amp=1.6):
    n = Noise1D(seed)
    m = Noise1D(seed + 99)
    out = []
    for i, (x, y) in enumerate(pts):
        out.append((x + amp * n(i * 0.15), y + amp * m(i * 0.15)))
    return out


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
    pts = []
    corners = [(x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)]
    pts += line_pts(x + r, y, x + w - r, y)[:-1]
    for i, (cx, cy, a0) in enumerate(corners):
        for k in range(7):
            a = math.radians(a0 + 90 * k / 6)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        nxt = [(x + w, y + r, x + w, y + h - r), (x + w - r, y + h, x + r, y + h),
               (x, y + h - r, x, y + r), None][i]
        if nxt:
            pts += line_pts(*nxt)[1:-1]
    pts.append((x + r + 6, y - 2))
    return pts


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


# ---------- timeline ----------

class Timeline:
    LEAD, GAP, TRANS, TAIL = 0.7, 0.45, 1.0, 2.2

    def __init__(self, audio_dir):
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


# ---------- scenes ----------

class Pilot:
    def __init__(self, tl, teacher=None):
        self.tl = tl
        self.teacher_name = teacher
        bg = Image.open(ROOT / "assets/pilot/world_bg.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
        self.world_bg = pil_to_surface(bg)
        mush = Image.open(ROOT / "assets/pilot/sprites/mushroom.png")
        self.mushroom = pil_to_surface(mush)
        self.sway = sim_mushroom_sway(tl.total)
        self.subs = tl.subtitles()
        self.fly_noise = (Noise1D(11), Noise1D(12))
        self.fish = [(Noise1D(30 + i), i * 2 * math.pi / 7, 0.55 + 0.08 * (i % 3)) for i in range(7)]
        self.spiral = euler_explicit(0.5, 0.12, 200)
        cut = next(i for i, (x, v) in enumerate(self.spiral) if math.hypot(x, v) > 1.75)
        self.spiral = self.spiral[: cut + 1]
        self.orbit = euler_semi(0.9, 0.12, 60)
        self.events = []
        self._build_cues()
        self.teacher = Presenter(tl, self.c) if teacher else None
        if self.teacher:
            self.events += self.teacher.events()
        self.stage = (20, 20, 0.8) if teacher else (0, 0, 1.0)

    def _build_cues(self):
        tl = self.tl
        c = tl.cue
        self.c = {
            "tongue": c("p01_open", "吐舌头"),
            "panel": c("p01_open", "时间轴"),
            "sweep": c("p01_open", "空空如也"),
            "zero": c("p01_open", "一个关键帧都没有"),
            "title": c("p01_open", "这就是程序化动画"),
            "cg_title": tl.start["p02_cg"],
            "cg_three": c("p02_cg", "三大块"),
            "card1": c("p02_cg", "建模"),
            "card3": c("p02_cg", "渲染"),
            "card2": c("p02_cg", "夹在中间"),
            "branch": c("p02_cg", "程序化动画，就是"),
            "eq": c("p03_euler_a", "方程列出来了"),
            "ni": c("p03_euler_a", "数值积分"),
            "code_l": c("p03_euler_a", "最直觉的写法"),
            "run": c("p03_euler_a", "真跑起来"),
            "fly": c("p03_euler_a", "直接飞出"),
            "phase": tl.start["p04_euler_b"],
            "axes_lab": c("p04_euler_b", "横轴画位置"),
            "circle": c("p04_euler_b", "封闭的圆圈"),
            "spiral_a": c("p04_euler_b", "上一拍偏旧的速度"),
            "spiral_b": c("p04_euler_b", "数值爆炸"),
            "swap_card": tl.start["p05_euler_c"],
            "swap": c("p05_euler_c", "对调"),
            "orbit": c("p05_euler_c", "轨道立刻稳住"),
            "head_l": c("p05_euler_c", "前一种叫显式欧拉"),
            "head_r": c("p05_euler_c", "后一种叫半隐式欧拉"),
            "bad": c("p05_euler_c", "越算越炸的坑"),
            "core": c("p05_euler_c", "底层核心"),
        }
        k = self.c
        ev = self.events
        for t, _, _ in tl.switch:
            ev.append((t, "whoosh", 0.55))
        ev += [
            (k["tongue"], "slurp", 0.5), (k["panel"], "pop", 0.45), (k["sweep"], "tick", 0.35),
            (k["zero"], "pop", 0.5), (k["title"], "ding", 0.45), (k["title"], "pop", 0.4),
            (k["cg_title"], "pen", 0.3), (k["card1"], "pop", 0.4), (k["card3"], "pop", 0.4),
            (k["card2"], "pop", 0.45), (k["branch"], "pen", 0.35), (k["branch"] + 0.9, "pen", 0.35),
            (k["eq"], "pop", 0.35), (k["ni"], "pop", 0.4), (k["code_l"], "pen", 0.35),
            (k["run"], "boing", 0.35), (k["fly"], "boom", 0.6),
            (k["phase"], "pen", 0.3), (k["circle"], "pen", 0.3), (k["spiral_a"], "pen", 0.3),
            (k["spiral_b"], "boom", 0.4), (k["swap_card"], "pen", 0.3), (k["swap"], "whoosh_s", 0.4),
            (k["orbit"], "ding", 0.35), (k["head_l"], "pop", 0.4), (k["head_r"], "pop", 0.4),
            (k["core"], "ding", 0.4),
        ]

    # ----- world -----
    def draw_world(self, ctx, t):
        k = self.c
        ctx.set_source_rgba(*rgb((252, 247, 232)))
        ctx.paint()
        z = 1.0 + 0.04 * clamp01(t / 20)
        ctx.save()
        ctx.translate(W / 2, H * 0.6)
        ctx.scale(z, z)
        ctx.translate(-W / 2, -H * 0.6)
        draw_image(ctx, self.world_bg, 0, 0, anchor=(0, 0))
        self._draw_fish(ctx, t)
        fi = min(int(t * FPS), len(self.sway) - 1)
        th = float(self.sway[fi])
        draw_image(ctx, self.mushroom, 560, 885, scale=2.4, rot=th * 0.5, anchor=(0.5, 0.97), nearest=True)
        self._draw_fly_tongue(ctx, t)
        ctx.restore()
        self._draw_keyframe_panel(ctx, t)
        if t >= k["title"]:
            s = pop(t - k["title"])
            draw_text(ctx, "程序化动画", "hand", 132, BLUE, 960, 330, scale=s, stroke=8)
            draw_text(ctx, "Procedural Animation", "hand", 40, INK, 960, 425,
                      alpha=ease_out((t - k["title"] - 0.3) / 0.5), stroke=4)

    def _draw_fish(self, ctx, t):
        cx, cy, rx, ry = 984, 822, 300, 78
        ctx.save()
        ctx.new_path()
        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(rx + 30, ry + 14)
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()
        ctx.clip()
        for i, (nz, ph, rr) in enumerate(self.fish):
            a = ph + 0.55 * t + 0.6 * nz(t * 0.4)
            r = rr + 0.18 * nz(t * 0.3 + 5)
            x, y = cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)
            dx, dy = -rx * math.sin(a), ry * math.cos(a)
            heading = math.atan2(dy, dx)
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(heading)
            wag = 0.35 * math.sin(t * 12 + i)
            ctx.set_source_rgba(*rgb((240, 120, 50), 0.9))
            ctx.save()
            ctx.scale(20, 9)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
            ctx.fill()
            ctx.save()
            ctx.translate(-18, 0)
            ctx.rotate(wag)
            ctx.move_to(0, 0)
            ctx.line_to(-14, -9)
            ctx.line_to(-14, 9)
            ctx.close_path()
            ctx.restore()
            ctx.fill()
            ctx.set_source_rgba(1, 1, 1, 0.9)
            ctx.arc(10, -2, 3, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
        ctx.restore()

    def _draw_fly_tongue(self, ctx, t):
        k = self.c
        nx, ny = self.fly_noise
        mouth = (1150, 518)
        fx = 1010 + 70 * nx(t * 0.8)
        fy = 380 + 45 * ny(t * 0.8)
        tt = t - k["tongue"]
        caught = 0.22 <= tt < 2.2
        reach = 0.0
        if 0 <= tt < 0.22:
            reach = ease_out(tt / 0.22)
        elif 0.22 <= tt < 0.55:
            reach = 1 - ease_io((tt - 0.22) / 0.33)
        if reach > 0 or (0.22 <= tt < 0.55):
            tx = mouth[0] + (fx - mouth[0]) * reach
            ty = mouth[1] + (fy - mouth[1]) * reach
            ctx.save()
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_source_rgba(*rgb((232, 110, 150)))
            ctx.set_line_width(12)
            ctx.move_to(*mouth)
            ctx.line_to(tx, ty)
            ctx.stroke()
            ctx.arc(tx, ty, 11, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
            if caught:
                fx, fy = tx, ty
        if caught and reach <= 0.02:
            return
        alpha = 1.0 if tt < 2.2 else ease_out((tt - 2.2) / 0.6)
        flap = abs(math.sin(t * 60))
        ctx.save()
        ctx.set_source_rgba(0.75, 0.88, 1.0, 0.8 * alpha)
        for s in (-1, 1):
            ctx.save()
            ctx.translate(fx + s * 6, fy - 7)
            ctx.scale(8, 4 + 4 * flap)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
            ctx.fill()
        ctx.set_source_rgba(0.12, 0.12, 0.14, alpha)
        ctx.arc(fx, fy, 7, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()

    def _draw_keyframe_panel(self, ctx, t):
        k = self.c
        if t < k["panel"]:
            return
        p = ease_out((t - k["panel"]) / 0.5)
        y0 = -140 + 200 * p
        x0, w, h = 430, 1060, 120
        fill_round_rect(ctx, x0 + 6, y0 + 8, w, h, 18, (0, 0, 0), 0.12)
        fill_round_rect(ctx, x0, y0, w, h, 18, (255, 255, 255), 0.96)
        draw_text(ctx, "时间轴", "hand", 34, INK, x0 + 30, y0 + 38, anchor="lm")
        ty = y0 + 84
        tx0, tx1 = x0 + 150, x0 + w - 270
        ctx.set_source_rgba(*rgb(INK, 0.8))
        ctx.set_line_width(3)
        ctx.move_to(tx0, ty)
        ctx.line_to(tx1, ty)
        ctx.stroke()
        for i in range(13):
            x = tx0 + (tx1 - tx0) * i / 12
            ctx.set_line_width(2)
            ctx.move_to(x, ty - (12 if i % 4 == 0 else 6))
            ctx.line_to(x, ty)
            ctx.stroke()
            if i % 4 == 0:
                draw_text(ctx, str(i * 10), "mono", 18, (120, 120, 130), x, ty - 30)
        sp = ease_io((t - k["sweep"]) / 1.6)
        if t >= k["sweep"]:
            px = tx0 + (tx1 - tx0) * sp
            ctx.set_source_rgba(*rgb(RED))
            ctx.set_line_width(3)
            ctx.move_to(px, ty - 40)
            ctx.line_to(px, ty + 14)
            ctx.stroke()
            ctx.move_to(px - 9, ty - 48)
            ctx.line_to(px + 9, ty - 48)
            ctx.line_to(px, ty - 36)
            ctx.close_path()
            ctx.fill()
        if t >= k["zero"]:
            draw_text(ctx, "关键帧：0", "hand", 40, RED, x0 + w - 110, y0 + h / 2, scale=pop(t - k["zero"]))

    # ----- whiteboard base -----
    def draw_board(self, ctx):
        ctx.set_source_rgba(*rgb(PAPER))
        ctx.paint()
        ctx.set_source_rgba(*rgb(GRIDC))
        ctx.set_line_width(1.2)
        for x in range(-96, int(W * 1.4), 48):
            ctx.move_to(x + 0.5, -96)
            ctx.line_to(x + 0.5, H * 1.4)
        for y in range(-96, int(H * 1.4), 48):
            ctx.move_to(-96, y + 0.5)
            ctx.line_to(W * 1.4, y + 0.5)
        ctx.stroke()

    # ----- CG three blocks -----
    def draw_cg(self, ctx, t):
        k = self.c
        self.draw_board(ctx)
        rv = ease_out((t - k["cg_title"]) / 0.9)
        draw_text(ctx, "计算机图形学", "hand", 76, INK, 960, 110, reveal=rv)
        stroke(ctx, jitter(line_pts(730, 160, 1190, 160), 3), ease_out((t - k["cg_title"] - 0.5) / 0.6), BLUE, 6)
        if t >= k["cg_three"]:
            draw_text(ctx, "三大块", "hand", 34, (120, 120, 130), 1260, 115, anchor="lm",
                      alpha=ease_out((t - k["cg_three"]) / 0.4))
        cards = [
            ("card1", 270, "建模", "长什么样", BLUE, (231, 239, 252)),
            ("card2", 790, "动画与模拟", "怎么动起来", GREEN, (229, 246, 235)),
            ("card3", 1310, "渲染", "光怎么变成像素", ORANGE, (253, 238, 226)),
        ]
        for key, x, title, sub, col, fill in cards:
            if t < k[key]:
                continue
            s = pop(t - k[key])
            cx, cy = x + 170, 345
            ctx.save()
            ctx.translate(cx, cy)
            ctx.scale(s, s)
            ctx.translate(-cx, -cy)
            if key == "card2":
                hl = ease_out((t - k[key] - 0.3) / 0.5)
                fill_round_rect(ctx, x - 14, 206, 368, 278, 26, (255, 226, 110), 0.55 * hl)
            fill_round_rect(ctx, x, 220, 340, 250, 20, fill)
            stroke(ctx, jitter(rect_pts(x, 220, 340, 250, 20), hash(key) % 97), 1, col, 5)
            draw_text(ctx, title, "hand", 54, col, cx, 300)
            draw_text(ctx, sub, "hand", 32, INK, cx, 370)
            self._card_icon(ctx, key, cx, 430, t - k[key])
            ctx.restore()
        if t >= k["branch"]:
            tb = t - k["branch"]
            boxes = [(330, "关键帧", INK), (790, "动作捕捉", INK), (1250, "程序化动画", ORANGE)]
            for i, (bx, label, col) in enumerate(boxes):
                ta = tb - 0.25 * i
                arrow(ctx, 960, 488, bx + 170, 600, ease_out(ta / 0.45), GREEN, 5, seed=40 + i)
                if ta > 0.35:
                    s = pop(ta - 0.35)
                    cx, cy = bx + 170, 660
                    ctx.save()
                    ctx.translate(cx, cy)
                    ctx.scale(s, s)
                    ctx.translate(-cx, -cy)
                    fill_round_rect(ctx, bx, 612, 340, 96, 16, (255, 255, 255))
                    stroke(ctx, jitter(rect_pts(bx, 612, 340, 96, 16), 60 + i), 1, col, 4)
                    draw_text(ctx, label, "hand", 44, col, cx, cy)
                    ctx.restore()
            circ = jitter(ellipse_pts(1420, 660, 230, 82, turns=1.12), 77, 2.5)
            stroke(ctx, circ, ease_out((tb - 1.3) / 0.7), RED, 6)
            if tb > 2.0:
                draw_text(ctx, "今天的主角", "hand", 36, RED, 1420, 790, alpha=ease_out((tb - 2.0) / 0.4))

    def _card_icon(self, ctx, key, cx, cy, tt):
        ctx.save()
        ctx.set_line_width(3)
        if key == "card1":
            ctx.set_source_rgba(*rgb(BLUE, 0.8))
            ctx.arc(cx, cy, 24, 0, 2 * math.pi)
            ctx.stroke()
            for sx in (0.35, 0.75):
                ctx.save()
                ctx.translate(cx, cy)
                ctx.scale(sx, 1)
                ctx.arc(0, 0, 24, 0, 2 * math.pi)
                ctx.restore()
                ctx.stroke()
            ctx.move_to(cx - 24, cy)
            ctx.line_to(cx + 24, cy)
            ctx.stroke()
        elif key == "card2":
            ctx.set_source_rgba(*rgb(GREEN, 0.9))
            x = cx + 40 * math.sin(tt * 3.2)
            ctx.arc(x, cy, 14, 0, 2 * math.pi)
            ctx.fill()
            for i in range(1, 4):
                ctx.set_source_rgba(*rgb(GREEN, 0.25 / i * 2))
                ctx.arc(cx + 40 * math.sin(tt * 3.2 - 0.18 * i), cy, 14, 0, 2 * math.pi)
                ctx.fill()
        else:
            ctx.set_source_rgba(*rgb(ORANGE, 0.9))
            ctx.arc(cx, cy - 4, 16, 0, 2 * math.pi)
            ctx.stroke()
            for i in range(8):
                a = i * math.pi / 4 + tt * 0.8
                ctx.move_to(cx + 22 * math.cos(a), cy - 4 + 22 * math.sin(a))
                ctx.line_to(cx + 32 * math.cos(a), cy - 4 + 32 * math.sin(a))
            ctx.stroke()
        ctx.restore()

    # ----- Euler -----
    def _code_card(self, ctx, x, y, lines, notes, t_in, t, swap_p=None, notes_alt=None):
        if t < t_in:
            return
        s = pop(t - t_in)
        w, h = 680, 150
        ctx.save()
        ctx.translate(x + w / 2, y + h / 2)
        ctx.scale(s, s)
        ctx.translate(-x - w / 2, -y - h / 2)
        fill_round_rect(ctx, x + 6, y + 8, w, h, 16, (0, 0, 0), 0.08)
        fill_round_rect(ctx, x, y, w, h, 16, (255, 255, 255))
        stroke(ctx, jitter(rect_pts(x, y, w, h, 16), int(x) % 50), 1, INK, 3)
        ys = [y + 48, y + 104]
        for i, (code, note) in enumerate(zip(lines, notes)):
            yy = ys[i]
            xo = 0
            if swap_p is not None and swap_p > 0:
                e = ease_io(swap_p)
                yy = ys[i] + (ys[1 - i] - ys[i]) * e
                xo = (60 if i == 0 else -60) * math.sin(math.pi * e)
            draw_text(ctx, code, "mono", 36, INK, x + 36 + xo, yy, anchor="lm",
                      reveal=ease_out((t - t_in) / 0.6))
            na = 1.0
            if swap_p is not None:
                na = 1 - clamp01(swap_p * 3)
            draw_text(ctx, note, "hand", 32, (110, 110, 120), x + 380 + xo, yy, anchor="lm", alpha=na)
        if swap_p is not None and swap_p >= 1 and notes_alt:
            for i, note in enumerate(notes_alt):
                draw_text(ctx, note, "hand", 32, GREEN, x + 380, ys[i], anchor="lm",
                          alpha=ease_out((t - self.c["swap"] - 1.0) / 0.4))
        ctx.restore()

    def _plot(self, ctx, cx, cy, size, t_in, t, lab_t):
        if t < t_in:
            return None
        p = ease_out((t - t_in) / 0.6)
        half = size / 2
        arrow(ctx, cx - half, cy, cx + half, cy, p, INK, 3, seed=int(cx), head=14)
        arrow(ctx, cx, cy + half, cx, cy - half, p, INK, 3, seed=int(cx) + 1, head=14)
        if t >= lab_t:
            a = ease_out((t - lab_t) / 0.4)
            draw_text(ctx, "位置 x", "hand", 30, INK, cx + half - 10, cy + 30, anchor="rm", alpha=a)
            draw_text(ctx, "速度 v", "hand", 30, INK, cx + 16, cy - half + 10, anchor="lm", alpha=a)
        sc = half / 1.85
        return lambda x, v: (cx + x * sc, cy - v * sc)

    def draw_euler(self, ctx, t):
        k = self.c
        self.draw_board(ctx)
        lx, rx = 200, 1040
        top = 120
        if t >= k["head_l"]:
            draw_text(ctx, "显式欧拉", "hand", 50, RED, lx + 340, 66, scale=pop(t - k["head_l"]))
        if t >= k["head_r"]:
            draw_text(ctx, "半隐式欧拉", "hand", 50, GREEN, rx + 340, 66, scale=pop(t - k["head_r"]))
        self._code_card(ctx, lx, top, ["x += v·Δt", "v += a·Δt"], ["① 先挪位置", "② 再改速度"], k["code_l"], t)
        if t >= k["swap_card"]:
            sp = clamp01((t - k["swap"]) / 0.9) if t >= k["swap"] else 0.0
            self._code_card(ctx, rx, top, ["x += v·Δt", "v += a·Δt"], ["① 先挪位置", "② 再改速度"],
                            k["swap_card"], t, swap_p=sp, notes_alt=["① 先改速度", "② 再挪位置"])

        fade_intro = 1 - ease_out((t - k["phase"]) / 0.5)
        if fade_intro > 0:
            if t >= k["eq"]:
                s = pop(t - k["eq"])
                fill_round_rect(ctx, lx + 60, 330, 560, 110, 18, (231, 239, 252), fade_intro)
                draw_text(ctx, "弹簧方程", "hand", 34, BLUE, lx + 100, 385, anchor="lm", alpha=fade_intro, scale=s)
                draw_text(ctx, "a = −k·x", "mono", 40, INK, lx + 290, 385, anchor="lm", alpha=fade_intro, scale=s)
            if t >= k["ni"]:
                s = pop(t - k["ni"])
                ctx.save()
                ctx.translate(lx + 340, 590)
                ctx.rotate(-0.03)
                ctx.scale(s, s)
                fill_round_rect(ctx, -270, -100, 540, 200, 10, (255, 236, 140), fade_intro)
                draw_text(ctx, "数值积分", "hand", 46, (150, 90, 20), 0, -48, alpha=fade_intro)
                draw_text(ctx, "把时间切成很细的一步", "hand", 32, INK, 0, 14, alpha=fade_intro)
                draw_text(ctx, "一帧一帧累加着算", "hand", 32, INK, 0, 60, alpha=fade_intro)
                ctx.restore()

        self._spring_demo(ctx, t)

        to_screen = self._plot(ctx, lx + 340, 560, 470, k["phase"], t, k["axes_lab"])
        if to_screen:
            if t >= k["circle"]:
                cx0, cy0 = to_screen(0, 0)
                r = to_screen(0.5, 0)[0] - cx0
                pts = ellipse_pts(cx0, cy0, r, r, a0=0, turns=1.0, n=80)
                stroke(ctx, pts, ease_out((t - k["circle"]) / 0.8), (140, 140, 150), 3, dash=[10, 8])
            if t >= k["spiral_a"]:
                p = clamp01((t - k["spiral_a"]) / max(0.5, k["spiral_b"] - k["spiral_a"]))
                pts = [to_screen(x, v) for x, v in self.spiral]
                stroke(ctx, pts, p, RED, 4)
                tip = partial(pts, p)[-1]
                ctx.set_source_rgba(*rgb(RED))
                ctx.arc(tip[0], tip[1], 9, 0, 2 * math.pi)
                ctx.fill()
            if t >= k["spiral_b"]:
                draw_text(ctx, "数值爆炸！", "hand", 56, RED, lx + 640, 380, rot=-0.15,
                          scale=pop(t - k["spiral_b"]), stroke=6)
            if t >= k["bad"]:
                draw_text(ctx, "越算越炸", "hand", 38, RED, lx + 340, 850, alpha=ease_out((t - k["bad"]) / 0.4))

        if t >= k["orbit"]:
            to_r = self._plot(ctx, rx + 340, 560, 470, k["orbit"], t, k["orbit"] + 0.2)
            cx0, cy0 = to_r(0, 0)
            r = to_r(0.5, 0)[0] - cx0
            stroke(ctx, ellipse_pts(cx0, cy0, r * 1.8, r * 1.8, a0=0, turns=1.0, n=80), 1,
                   (200, 200, 205), 2, dash=[10, 8])
            pts = [to_r(x, v) for x, v in self.orbit]
            p = ease_io((t - k["orbit"] - 0.3) / 1.6)
            stroke(ctx, pts, p, GREEN, 5)
            if p >= 1:
                n = len(self.orbit) - 1
                ph = (t - k["orbit"] - 1.9) * 12
                x, v = self.orbit[int(ph) % n]
                sx, sy = to_r(x, v)
                ctx.set_source_rgba(*rgb(GREEN))
                ctx.arc(sx, sy, 10, 0, 2 * math.pi)
                ctx.fill()
            elif p > 0:
                tip = partial(pts, p)[-1]
                ctx.set_source_rgba(*rgb(GREEN))
                ctx.arc(tip[0], tip[1], 10, 0, 2 * math.pi)
                ctx.fill()
            if t >= k["core"]:
                draw_text(ctx, "游戏物理引擎的底层核心", "hand", 38, GREEN, rx + 340, 850,
                          scale=pop(t - k["core"]))

    def _spring_demo(self, ctx, t):
        k = self.c
        if t >= k["swap_card"] - 0.2:
            return
        lx = 1060
        ground = 700
        base_x = 1440
        appear = ease_out((t - self.tl.start["p03_euler_a"]) / 0.5)
        if appear <= 0:
            return
        if t < k["run"]:
            xs = 0.2 * math.cos(2 * math.pi * 1.0 * (t - self.tl.start["p03_euler_a"]))
        else:
            n = int((min(t, k["fly"]) - k["run"]) * FPS)
            w = 2 * math.pi * 1.0
            x, v = 0.2 * math.cos(w * (k["run"] - self.tl.start["p03_euler_a"])), 0.0
            dt = 1 / FPS
            for _ in range(n):
                x, v = x + v * dt, v - w * w * x * dt
            xs = max(-2.4, min(2.4, x))
        mx = base_x + 110 * xs
        my = ground
        rot = 0.0
        flying = t >= k["fly"]
        if flying:
            ft = t - k["fly"]
            mx += 900 * ft
            my -= 1400 * ft - 900 * ft * ft
            rot = 9 * ft
        ctx.save()
        ctx.push_group()
        stroke(ctx, line_pts(lx, ground + 4, 1720, ground + 4), 1, INK, 4)
        stroke(ctx, line_pts(lx, ground - 190, lx, ground + 4), 1, INK, 6)
        for i in range(8):
            y = ground - 180 + i * 24
            stroke(ctx, line_pts(lx, y, lx - 20, y + 18, 2), 1, INK, 3)
        if not flying:
            end_x = mx - 70
        else:
            end_x = lx + 120 + 30 * math.exp(-6 * (t - k["fly"])) * math.sin(30 * (t - k["fly"]))
        coils = 14
        pts = [(lx, ground - 70)]
        for i in range(1, coils * 2):
            x = lx + (end_x - lx) * i / (coils * 2)
            pts.append((x, ground - 70 + (22 if i % 2 else -22)))
        pts.append((end_x, ground - 70))
        stroke(ctx, pts, 1, BLUE, 4)
        draw_image(ctx, self.mushroom, mx, my, scale=1.7, rot=rot, anchor=(0.5, 0.97), nearest=True)
        if flying and t - k["fly"] < 1.2:
            ft = t - k["fly"]
            draw_text(ctx, "嗖——", "hand", 60, RED, base_x + 40, ground - 300,
                      scale=pop(ft), alpha=1 - clamp01((ft - 0.8) / 0.4), stroke=5)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(appear * (1 - clamp01((t - k["phase"]) / 0.5) if t > k["phase"] else appear))
        ctx.restore()
        if k["run"] <= t < k["fly"]:
            draw_text(ctx, "越晃越大…", "hand", 40, ORANGE, base_x, ground - 280,
                      alpha=ease_out((t - k["run"] - 0.6) / 0.5))

    # ----- composition -----
    def scene_at(self, t):
        scenes = {"world": self.draw_world, "cg": self.draw_cg, "euler": self.draw_euler}
        cur = self.tl.lines[0]["scene"]
        for ts, a, b in self.tl.switch:
            if t < ts:
                return [(scenes[cur], 0.0)]
            if t < ts + 0.9:
                e = ease_io((t - ts) / 0.9)
                span = W / self.stage[2]
                return [(scenes[a], -span * e), (scenes[b], span * (1 - e))]
            cur = b
        return [(scenes[cur], 0.0)]

    def draw_subtitle(self, ctx, t):
        x0, y0, s = self.stage
        cx = x0 + s * 960 if self.teacher else 960
        cy = 1000 if self.teacher else 1010
        for a, b, txt in self.subs:
            if a <= t < b:
                tw, th = text_size(txt, "sub", 42)
                fill_round_rect(ctx, cx - tw / 2 - 18, cy - th / 2 - 4, tw + 36, th + 8, 14, (20, 20, 30), 0.6)
                draw_text(ctx, txt, "sub", 42, (255, 255, 255), cx, cy)
                return

    def frame(self, t):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(surf)
        x0, y0, s = self.stage
        for fn, dx in self.scene_at(t):
            ctx.save()
            ctx.translate(x0, y0)
            ctx.scale(s, s)
            ctx.translate(dx, 0)
            ctx.rectangle(-x0 / s, -y0 / s, W / s, H / s)
            ctx.clip()
            fn(ctx, t)
            ctx.restore()
        if self.teacher:
            self.teacher.draw(ctx, t)
        self.draw_subtitle(ctx, t)
        surf.flush()
        return surf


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

    def __init__(self, tl, cues):
        d = ROOT / "assets/pilot/presenter"
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        self.skin = tuple(meta["skin"])
        self.poses = {}
        for name, info in meta["poses"].items():
            canvas, _, _ = sticker(Image.open(d / f"{name}.png"), outline=0, pad=self.PAD)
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
        k, c, sw = cues, tl.cue, [s[0] for s in tl.switch]
        self.schedule = sorted([
            (0.0, "front"), (c("p01_open", "蘑菇在晃"), "look"), (k["panel"], "point"),
            (k["zero"], "surprised"), (c("p01_open", "这些动作"), "front"), (k["title"], "happy"),
            (sw[0], "front"), (k["card1"], "look"), (k["card2"], "point"), (k["branch"] + 1.6, "happy"),
            (sw[1], "front"), (k["eq"], "look"), (k["ni"], "think"), (k["code_l"], "point"),
            (k["run"], "look"), (k["fly"], "surprised"),
            (k["phase"], "think"), (k["axes_lab"], "point"), (k["spiral_a"], "look"),
            (k["spiral_b"], "surprised"),
            (k["swap_card"], "front"), (k["swap"], "point"), (k["orbit"], "look"),
            (k["head_l"], "front"), (k["core"], "happy"),
        ])

    def events(self):
        ev = [(self.T_IN, "pop", 0.5), (self.T_IN + 0.05, "ding", 0.25)]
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
        w = (30 + 16 * o) * k
        h = 6 + 42 * o
        top = my - 4
        ctx.new_path()
        ctx.move_to(mx - w / 2, top)
        ctx.curve_to(mx - w / 4, top - 3, mx + w / 4, top - 3, mx + w / 2, top)
        ctx.curve_to(mx + w / 2, top + h * 0.9, mx - w / 2, top + h * 0.9, mx - w / 2, top)
        ctx.close_path()
        path = ctx.copy_path()
        ctx.set_source_rgba(*rgb((128, 42, 52)))
        ctx.fill()
        if h > 14:
            ctx.append_path(path)
            ctx.clip()
            ctx.set_source_rgba(*rgb((236, 128, 138)))
            ctx.save()
            ctx.translate(mx, top + h * 0.78)
            ctx.scale(w * 0.32, h * 0.32)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
            ctx.fill()
            ctx.reset_clip()
        ctx.append_path(path)
        ctx.set_source_rgba(*rgb((70, 32, 34)))
        ctx.set_line_width(3.2)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke()
        ctx.restore()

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
        enter = pop(te * 1.15)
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
    fade = np.minimum(1, (tl.total + 1 - np.arange(n) / SR) / 2.0).clip(0, 1)
    music *= fade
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default="build/pilot/audio_kl")
    ap.add_argument("--out", default="build/pilot/pilot_noteacher.mp4")
    ap.add_argument("--stills")
    ap.add_argument("--teacher", help="sprite prefix in assets/pilot/sprites, e.g. miku")
    args = ap.parse_args()
    tl = Timeline(ROOT / args.audio)
    pilot = Pilot(tl, args.teacher)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.stills:
        for s in args.stills.split(","):
            t = float(s)
            pilot.frame(t).write_to_png(str(out.parent / f"still_{t:05.1f}.png"))
        print("cues", {k: round(v, 2) for k, v in pilot.c.items()})
        print("total", round(tl.total, 2))
        return
    wav = out.with_suffix(".wav")
    mix_audio(tl, pilot.events, wav)
    nframes = int(tl.total * FPS)
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
        stdin=subprocess.PIPE,
    )
    for i in range(nframes):
        surf = pilot.frame(i / FPS)
        proc.stdin.write(bytes(surf.get_data()))
        if i % 300 == 0:
            print(f"frame {i}/{nframes}", flush=True)
    proc.stdin.close()
    proc.wait()
    print("wrote", out, round(tl.total, 1), "s")


if __name__ == "__main__":
    main()
