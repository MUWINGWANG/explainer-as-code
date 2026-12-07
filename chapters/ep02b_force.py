"""Episode 2, category 1 · external force, with the mushroom as its example (a damped spring).

Spring and damping forces -> the two knobs (natural frequency, damping ratio) -> explicit vs semi-implicit Euler
-> Perlin noise as wind -> back in the world with sliders -> three-point recap -> teaser for category 2 and end card.

`ForcePart` is a mixin; `chapters/ep02b.py` chains it after the opening into the full episode.
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.render import engine as _engine
from pipeline.render import pix
from pipeline.render.pix import dizzy_stars, puff
from pipeline.render.pix import sticker as cute_sticker
from pipeline.render.engine import (
    BLUE, FPS, GREEN, GREY, INK, ORANGE, PURPLE, RED, arrow, card, clamp01, draw_image, ease_io,
    ease_out, ellipse_pts, euler_explicit, euler_semi, fill_round_rect, jitter, line_pts, partial, pop, rect_pts,
    rgb, rich, sprite, stroke, text_size,
)
from pipeline.render.engine import lead, pill_size, stack, stroke_round_rect
from pipeline.render.series import PAGE_TITLE_Y, end_card, page_title, recap_card
from pipeline.render.world import World, draw_cursor

TAU = 2 * math.pi
STEM = (247, 222, 170)


def draw_text(ctx, txt, key, size, *a, **kw):
    """Same as the engine's, with the series' minimum note size of 32."""
    return _engine.draw_text(ctx, txt, key, max(size, 32), *a, **kw)


def pill(ctx, x, y, txt, col, s=1.0, size=38, **kw):
    return _engine.pill(ctx, x, y, txt, col, s, max(size, 38), **kw)


def mush_face(ctx, x, y, scale, rot, mood, alpha=1.0):
    """The drawn mushroom wearing `mood`, exactly over the world sprite (anchor (0.5, 0.97) at (x, y))."""
    if alpha <= 0 or scale <= 0:
        return
    pix.mushroom(ctx, x, y, scale, rot, mood, alpha)


def simulate(total, w0, zeta, force):
    """Semi-implicit Euler for x'' = -w0² x - 2 ζ w0 x' + force; w0, zeta, force are functions of time."""
    n = int(total * FPS) + 2
    sub = 8
    dt = 1 / FPS / sub
    x = v = 0.0
    xs, vs = np.zeros(n), np.zeros(n)
    for i in range(n):
        xs[i], vs[i] = x, v
        for j in range(sub):
            t = (i * sub + j) * dt
            w = w0(t)
            v += (-w * w * x - 2 * zeta(t) * w * v + force(t)) * dt
            x += v * dt
    return xs, vs


def step_response(zeta, w, t):
    """Released from x = 1 at rest: how a spring with damping ratio zeta returns to 0."""
    if t <= 0:
        return 1.0
    if zeta < 1:
        wd = w * math.sqrt(1 - zeta * zeta)
        return math.exp(-zeta * w * t) * (math.cos(wd * t) + zeta * w / wd * math.sin(wd * t))
    if zeta == 1:
        return (1 + w * t) * math.exp(-w * t)
    r = math.sqrt(zeta * zeta - 1)
    s1, s2 = -w * (zeta - r), -w * (zeta + r)
    return (s2 * math.exp(s1 * t) - s1 * math.exp(s2 * t)) / (s2 - s1)


def fade(u):
    return u * u * u * (u * (6 * u - 15) + 10)


GRADS = [0.9, -0.6, -0.9, 0.7, 1.0, -0.8, 0.9]  # slopes at the integer lattice points; last repeats the first


def perlin(u):
    """1D gradient noise: zero at every lattice point, slope GRADS[i] there, blended with fade in between."""
    i = int(math.floor(u)) % 6
    tt = u - math.floor(u)
    f = fade(tt)
    return (1 - f) * GRADS[i] * tt + f * GRADS[i + 1] * (tt - 1)


class ForcePart:
    FORCE_SCENES = {"f_spring": "draw_f_spring", "f_knobs": "draw_f_knobs", "f_euler": "draw_f_euler",
                    "f_noise": "draw_f_noise", "f_tune": "draw_f_tune", "f_recap": "draw_f_recap",
                    "f_next": "draw_f_next"}
    MB, MS, MR, TH = (430, 800), 3.2, 215, 0.38  # big mushroom: base, scale, base-to-cap distance, radians per unit x
    SPRING_W = TAU * 0.55

    # ----- cues, simulations, sound, camera -----
    def setup_force(self):
        tl, c = self.tl, self.cue
        self.f = f = {
            "sp_in": tl.start["f1_wind"], "gust": c("f1_wind", "风吹过去"), "lean": c("f1_wind", "歪一下"),
            "reb": c("f1_wind", "弹回来"), "over": c("f1_wind", "冲过头"), "rest": c("f1_wind", "慢慢停住"),
            "coil": c("f1_wind", "背后是一根弹簧"),
            "sp2": tl.start["f1_spring"], "x": c("f1_spring", "记作 x"), "hooke": c("f1_spring", "胡克定律"),
            "far": c("f1_spring", "偏得越远"), "forever": c("f1_spring", "永远晃下去"),
            "damp": c("f1_spring", "阻尼力"), "fast": c("f1_spring", "跑得越快"),
            "newton": c("f1_spring", "牛顿第二定律"), "osc": c("f1_spring", "阻尼振子方程"),
            "tm": c("f1_spring", "m 倍加速度"), "tc": c("f1_spring", "c 倍速度"), "tk": c("f1_spring", "k 倍位移"),
            "kn_in": tl.start["f2_knobs"], "kc": c("f2_knobs", "直接拧 k 和 c"), "change": c("f2_knobs", "改一个数"),
            "both": c("f2_knobs", "快慢和弹性"), "pack": c("f2_knobs", "两个互相独立的旋钮"),
            "w0": c("f2_knobs", "固有频率"), "zeta": c("f2_knobs", "阻尼比"),
            "under": c("f2_knobs", "ζ 小于 1"), "under_use": c("f2_knobs", "Q 弹活泼"),
            "crit": c("f2_knobs", "ζ 等于 1"), "crit_fast": c("f2_knobs", "回到原位最快"),
            "crit_use": c("f2_knobs", "游戏镜头跟随"), "overd": c("f2_knobs", "ζ 大于 1"),
            "honey": c("f2_knobs", "像泡在蜂蜜里"), "two": c("f2_knobs", "拧这两个数"),
            "eq": tl.start["f3_euler_a"], "slice": c("f3_euler_a", "把时间切成"), "acc": c("f3_euler_a", "一帧一帧"),
            "ni": c("f3_euler_a", "数值积分"), "code_l": c("f3_euler_a", "最直觉的写法"),
            "run": c("f3_euler_a", "真跑起来"), "fly": c("f3_euler_a", "直接飞出"),
            "phase": tl.start["f3_euler_b"], "axes_lab": c("f3_euler_b", "横轴画位置"),
            "circle": c("f3_euler_b", "封闭的圆圈"), "spiral_a": c("f3_euler_b", "上一拍偏旧的速度"),
            "spiral_b": c("f3_euler_b", "数值爆炸"),
            "swap_card": tl.start["f3_euler_c"], "swap": c("f3_euler_c", "对调"),
            "orbit": c("f3_euler_c", "轨道立刻稳住"), "head_l": c("f3_euler_c", "前一种叫显式欧拉"),
            "head_r": c("f3_euler_c", "后一种叫半隐式欧拉"), "bad": c("f3_euler_c", "越算越炸的坑"),
            "core": c("f3_euler_c", "底层核心"),
            "no_in": tl.start["f4_noise"], "rand": c("f4_noise", "每帧直接取随机数"), "twitch": c("f4_noise", "像触电一样"),
            "need": c("f4_noise", "随机但连贯"), "perlin": c("f4_noise", "柏林噪声"), "grid": c("f4_noise", "整数格点"),
            "slope": c("f4_noise", "随机插一个斜率"), "fade": c("f4_noise", "六 t 五次方"),
            "seam": c("f4_noise", "两个接缝处"), "d1": c("f4_noise", "一阶导数"), "d2": c("f4_noise", "二阶导数"),
            "zero": c("f4_noise", "全都是零"), "smooth": c("f4_noise", "看不出任何折角"),
            "breath": c("f4_noise", "呼吸感"),
            "tu_in": tl.start["f5_tune"], "slider": c("f5_tune", "拉一下"), "kw": c("f5_tune", "晃得快还是慢"),
            "kz": c("f5_tune", "弹还是不弹"), "done": c("f5_tune", "手感就随你调了"),
            "rc_in": tl.start["f6_recap"], "rc_three": c("f6_recap", "记住三件事"),
            "r1": c("f6_recap", "第一，这一类"), "r1b": c("f6_recap", "只拧固有频率"),
            "r2": c("f6_recap", "第二"), "r2b": c("f6_recap", "半隐式欧拉"),
            "r3": c("f6_recap", "第三"), "r3b": c("f6_recap", "柏林噪声"),
            "ex": c("f6_recap", "蘑菇只是一个例子"), "ex1": c("f6_recap", "头发"), "ex2": c("f6_recap", "裙摆"),
            "ex3": c("f6_recap", "尾巴"), "same": c("f6_recap", "同一套规则"),
            "nx_in": tl.start["f7_next"], "pre": c("f7_next", "有个前提"), "up": c("f7_next", "难度升一档"),
            "cat2": c("f7_next", "节奏与约束"), "beat": c("f7_next", "自己有节拍"), "long": c("f7_next", "一长串身体"),
            "fail": c("f7_next", "兜不住了"), "bye": c("f7_next", "我们下期见"),
        }
        self.spr = getattr(self, "spr", {})
        self.spr["mushroom"] = sprite("mushroom")

        # the big mushroom of the spring scene: one gust, then small nudges so the force arrows stay alive
        w = self.SPRING_W
        kicks = [(f["x"] - 0.4, 1.0), (f["far"] - 0.2, 1.1), (f["fast"] - 0.1, -1.0), (f["osc"], 1.0), (f["tc"], -0.8)]

        def spring_force(t):
            out = 0.7 * w * w if 0 <= t - f["gust"] < 0.7 else 0.0
            for tk, sgn in kicks:
                if 0 <= t - tk < 0.12:
                    out += sgn * 1.8 * w * w
            return out

        self.xs, self.vs = simulate(tl.end("f1_spring") + 3, lambda t: w,
                                    lambda t: 0.004 if f["far"] <= t < f["damp"] else 0.13, spring_force)
        i0 = int(f["gust"] * FPS)
        seg = self.xs[i0:i0 + int(1.6 * FPS)]
        i_peak = i0 + int(np.argmax(seg))
        i_zero = next(i for i in range(i_peak, len(self.xs)) if self.xs[i] < 0)
        i_min = i_zero + int(np.argmin(self.xs[i_zero:i_zero + int(1.6 * FPS)]))
        # chart labels: (cue, time on the trace, text, dx, dy)
        self.marks = [("lean", i_peak / FPS, "歪一下", 0, -46), ("reb", i_zero / FPS, "弹回来", -84, 44),
                      ("over", i_min / FPS, "冲过头", 0, 48), ("rest", f["gust"] + 5.0, "慢慢停住", 0, -62)]

        # phase-space tracks of the two integrators
        self.spiral = euler_explicit(0.5, 0.12, 200)
        cut = next(i for i, (x, v) in enumerate(self.spiral) if math.hypot(x, v) > 1.75)
        self.spiral = self.spiral[: cut + 1]
        self.orbit = euler_semi(0.9, 0.12, 60)

        # per-step random wind for the "twitching" mushroom
        self.rand = np.random.default_rng(3).uniform(-1, 1, 4000)

        # back in the world: the sliders change the mushroom's spring live while it keeps getting nudged
        def knob_w(t):
            return 0.3 + 0.55 * ease_io((t - f["kw"]) / 1.2)

        def knob_z(t):
            return 0.2 + 0.65 * ease_io((t - f["kz"]) / 1.2)

        self.knob_w, self.knob_z = knob_w, knob_z
        pokes = [f["tu_in"] + 0.4 + 0.85 * j for j in range(12)]

        def tune_w(t):
            return TAU * (0.6 + 1.9 * knob_w(t))

        def tune_force(t):
            for j, tp in enumerate(pokes):
                if 0 <= t - tp < 0.1 and tp < f["rc_in"]:
                    return (1 if j % 2 == 0 else -1) * 6.0 * tune_w(t)  # each nudge swings it about the same angle
            return 0.0

        sway, _ = simulate(tl.total, tune_w, lambda t: 0.04 + 0.9 * (knob_z(t) - 0.2), tune_force)
        self.f_world = World(tl.total)
        self.f_world.sway = sway
        from pipeline.render.world import MUSHROOM_BASE
        self.f_world_base = MUSHROOM_BASE

        ev = self.events
        for key in ["hooke", "damp", "newton", "w0", "zeta", "under", "crit", "overd", "eq", "slice", "ni", "head_l", "head_r",
                    "need", "perlin", "beat", "long", "r1", "r2", "r3", "ex1", "ex2", "ex3", "cat2"]:
            ev.append((f[key], "pop", 0.4))
        for key in ["x", "kc", "code_l", "phase", "circle", "spiral_a", "swap_card", "grid", "fade", "d1", "d2", "rc_three",
                    "pre"]:
            ev.append((f[key], "pen", 0.3))
        ev += [(f["gust"], "whoosh", 0.45), (f["coil"], "boing", 0.3), (f["osc"], "ding", 0.4),
               (f["change"], "tick", 0.35), (f["both"], "boing", 0.25), (f["two"], "ding", 0.4),
               (f["run"], "boing", 0.35), (f["fly"], "boing", 0.6), (f["fly"] + 0.1, "pop", 0.5), (f["spiral_b"], "boing", 0.4),
               (f["swap"], "whoosh_s", 0.4), (f["orbit"], "ding", 0.35), (f["core"], "ding", 0.4),
               (f["twitch"], "boing", 0.25), (f["smooth"], "ding", 0.35), (f["kw"], "tick", 0.35),
               (f["kz"], "tick", 0.35), (f["done"], "ding", 0.4), (f["r1b"], "tick", 0.3), (f["r2b"], "tick", 0.3),
               (f["r3b"], "tick", 0.3), (f["same"], "ding", 0.35), (f["up"], "whoosh_s", 0.4),
               (f["fail"], "boing", 0.3), (f["bye"], "whoosh_s", 0.45), (f["bye"] + 0.25, "ding", 0.5)]

    def schedule_force(self):
        f = self.f
        return [
            (f["sp_in"], "look"), (f["gust"] + 0.3, "surprised"), (f["coil"], "point"), (f["sp2"], "front"),
            (f["hooke"], "point"), (f["damp"], "look"), (f["newton"], "front"), (f["osc"], "happy"),
            (f["kn_in"], "think"), (f["pack"], "front"), (f["w0"], "point"), (f["under"], "look"),
            (f["under_use"], "happy"), (f["crit"], "point"), (f["overd"], "look"), (f["two"], "front"),
            (f["eq"], "front"), (f["code_l"], "point"), (f["run"], "look"), (f["fly"], "surprised"),
            (f["phase"], "think"), (f["circle"], "point"), (f["spiral_b"], "surprised"), (f["swap_card"], "front"),
            (f["swap"], "point"), (f["orbit"], "happy"), (f["head_l"], "look"), (f["core"], "happy"),
            (f["no_in"], "think"), (f["rand"], "look"), (f["twitch"], "surprised"), (f["need"], "front"),
            (f["perlin"], "point"), (f["fade"], "look"), (f["seam"], "point"), (f["zero"], "front"),
            (f["smooth"], "happy"),
            (f["tu_in"], "look"), (f["slider"], "point"), (f["done"], "happy"),
            (f["rc_in"], "front"), (f["r1"], "point"), (f["r1b"], "look"), (f["r2"], "point"), (f["r2b"], "front"),
            (f["r3"], "point"), (f["r3b"], "look"), (f["ex"], "front"), (f["same"], "happy"),
            (f["nx_in"], "think"), (f["up"], "look"), (f["cat2"], "point"), (f["fail"], "surprised"),
            (f["bye"], "happy"),
        ]

    # ----- small shared pieces -----
    def _mush(self, ctx, x, y, scale, rot=0.0, alpha=1.0, mood=None):
        if scale <= 0:
            return
        mush_face(ctx, x, y, scale, rot, mood, alpha)

    @staticmethod
    def _slider(ctx, x0, x1, y, p, col):
        stroke(ctx, [(x0, y), (x1, y)], 1, (205, 205, 212), 10)
        kx = x0 + (x1 - x0) * p
        stroke(ctx, [(x0, y), (kx, y)], 1, col, 10)
        ctx.new_path()
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.arc(kx, y, 17, 0, TAU)
        ctx.fill_preserve()
        ctx.set_source_rgba(*rgb(col))
        ctx.set_line_width(5)
        ctx.stroke()
        return kx

    @staticmethod
    def _spring(ctx, x0, y0, x1, y1, coils=12, amp=18, alpha=1.0):
        dx, dy = x1 - x0, y1 - y0
        d = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / d, dx / d
        pts = [(x0, y0)]
        for i in range(1, coils * 2):
            s = i / (coils * 2)
            o = amp if i % 2 else -amp
            pts.append((x0 + dx * s + nx * o, y0 + dy * s + ny * o))
        pts.append((x1, y1))
        stroke(ctx, pts, 1, BLUE, 4, alpha=alpha)

    @staticmethod
    def _wall(ctx, x, y0, y1, alpha=1.0):
        stroke(ctx, line_pts(x, y0, x, y1), 1, INK, 6, alpha=alpha)
        for i in range(int((y1 - y0) // 26)):
            y = y0 + 8 + i * 26
            stroke(ctx, line_pts(x, y, x - 20, y + 18, 2), 1, INK, 3, alpha=alpha)

    @staticmethod
    def _wind(ctx, t, t0, x0, x1, ys, alpha):
        if alpha <= 0:
            return
        for i, y in enumerate(ys):
            x = x0 + ((t - t0) * 900 + i * 310) % (x1 - x0 + 260) - 260
            pts = [(x + j * 22, y + 12 * math.sin(j * 0.55 + i) + 10 * math.sin(t * 2 + i)) for j in range(12)]
            stroke(ctx, pts, 1, (255, 255, 255), 9, alpha=0.8 * alpha)
            stroke(ctx, pts, 1, (120, 170, 220), 4, alpha=0.85 * alpha)

    # ----- 2.1a the mushroom is a spring: restoring force, damping, the oscillator equation -----
    def _cap(self, t):
        i = min(int(t * FPS), len(self.xs) - 1)
        th = self.TH * float(self.xs[i])
        cx, cy = self.MB[0] + self.MR * math.sin(th), self.MB[1] - self.MR * math.cos(th)
        return th, cx, cy, self.MR * math.cos(th) * self.TH * float(self.vs[i])

    def draw_f_spring(self, ctx, t):
        f = self.f
        self.draw_board(ctx)
        bx, by = self.MB
        th, cx, cy, vx = self._cap(t)
        page_title(ctx, t, f["sp_in"], "① 外力驱动", BLUE, "例子：一朵蘑菇")
        stroke(ctx, jitter(line_pts(130, by + 6, 790, by + 6), 4), ease_out((t - f["sp_in"]) / 0.6), INK, 5)

        if t >= f["coil"]:
            a = ease_out((t - f["coil"]) / 0.5)
            self._wall(ctx, 112, by - 300, by + 6, alpha=a)
            self._spring(ctx, 112, by - self.MR, cx - 150, cy + 8, alpha=a)
        if t >= f["x"]:
            a = ease_out((t - f["x"]) / 0.5)
            stroke(ctx, line_pts(bx, by - 440, bx, by), a, GREY, 3, dash=[12, 10])
            draw_text(ctx, "静止位置", "hand", 34, GREY, bx, by - 475, alpha=a)
        squint = 0 <= t - f["gust"] < 1.6
        self._mush(ctx, bx, by, self.MS, rot=th, mood="happy" if squint else None)
        gust = ease_out((t - f["gust"]) / 0.3) * (1 - ease_out((t - f["gust"] - 0.8) / 0.6))
        self._wind(ctx, t, f["gust"], 40, 830, [500, 580, 660, 740], gust)

        if t >= f["x"]:
            a = ease_out((t - f["x"]) / 0.5)
            y = by - 350
            stroke(ctx, [(bx, y), (cx, y)], a, RED, 5)
            for xx in (bx, cx):
                stroke(ctx, [(xx, y - 12), (xx, y + 12)], a, RED, 5)
            fill_round_rect(ctx, (bx + cx) / 2 - 24, y - 62, 48, 46, 10, (255, 255, 255), 0.9 * a)
            draw_text(ctx, "x", "mono", 46, RED, (bx + cx) / 2, y - 42, alpha=a)
        if t >= f["hooke"]:
            a = ease_out((t - f["hooke"]) / 0.4)
            ln = -2.0 * (cx - bx)
            if abs(ln) > 14:
                arrow(ctx, cx, cy - 30, cx + ln, cy - 30, a, (255, 255, 255), 13, seed=2, head=20)
                arrow(ctx, cx, cy - 30, cx + ln, cy - 30, a, BLUE, 7, seed=2, head=20)
            draw_text(ctx, "蓝箭头 = 弹力", "hand", 32, BLUE, 300, by + 62, alpha=a)
        if t >= f["damp"]:
            a = ease_out((t - f["damp"]) / 0.4)
            ln = -0.6 * vx
            if abs(ln) > 14:
                arrow(ctx, cx, cy + 24, cx + ln, cy + 24, a, (255, 255, 255), 13, seed=5, head=20)
                arrow(ctx, cx, cy + 24, cx + ln, cy + 24, a, ORANGE, 7, seed=5, head=20)
            draw_text(ctx, "橙箭头 = 阻尼", "hand", 32, ORANGE, 570, by + 62, alpha=a)
        note = ease_out((t - f["forever"]) / 0.4) * (1 - ease_out((t - f["damp"] - 0.2) / 0.4))
        if note > 0:
            draw_text(ctx, "只有弹力 → 永远晃下去", "hand", 38, RED, 435, by + 128, alpha=note)

        self._sway_chart(ctx, t)
        self._derivation(ctx, t)

    def _sway_chart(self, ctx, t):
        """Live trace of how far the cap is off-centre after the gust: lean, rebound, overshoot, settle."""
        f = self.f
        a = ease_out((t - f["gust"] + 0.4) / 0.5) * (1 - ease_out((t - f["sp2"] + 0.2) / 0.5))
        if a <= 0:
            return
        x0, yc, sx, sy = 900, 590, 95, 150
        ctx.push_group()
        draw_text(ctx, "伞盖偏了多少", "hand", 42, GREY, x0, 300, anchor="lm")
        stroke(ctx, line_pts(x0, yc, x0 + 640, yc), 1, GREY, 3, dash=[12, 10])
        draw_text(ctx, "时间 →", "hand", 32, GREY, x0 + 640, yc + 36, anchor="rm")
        i0, i1 = int(f["gust"] * FPS), min(int(t * FPS), int((f["gust"] + 6.6) * FPS))
        pts = [(x0 + (i - i0) / FPS * sx, yc - sy * float(self.xs[i])) for i in range(i0, i1 + 1)]
        if len(pts) > 1:
            stroke(ctx, pts, 1, BLUE, 6)
            ctx.new_path()
            ctx.set_source_rgba(*rgb(BLUE))
            ctx.arc(pts[-1][0], pts[-1][1], 10, 0, TAU)
            ctx.fill()
        for key, tm, label, dx, dy in self.marks:
            tt = t - max(f[key], tm)
            if tt >= 0:
                px = x0 + (tm - f["gust"]) * sx
                py = yc - sy * float(self.xs[int(tm * FPS)])
                draw_text(ctx, label, "hand", 38, INK, px + dx, py + dy, scale=pop(tt))
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)

    def _derivation(self, ctx, t):
        f = self.f
        x = 880
        y_k, y_c, y_leg, y_nt, y_eq = stack(225, [62, 62, 34, 40, 56])
        if t >= f["hooke"]:
            a = ease_out((t - f["hooke"]) / 0.5)
            draw_text(ctx, "弹力", "hand", 50, BLUE, x, y_k, anchor="lm", scale=pop(t - f["hooke"]))
            draw_text(ctx, "−k·x", "mono", 62, BLUE, x + 140, y_k, anchor="lm", alpha=a)
            draw_text(ctx, "偏得越远，拽得越狠", "hand", 38, GREY, x + 350, y_k + 3, anchor="lm",
                      reveal=ease_out((t - f["far"]) / 0.7))
        if t >= f["damp"]:
            a = ease_out((t - f["damp"]) / 0.5)
            draw_text(ctx, "阻尼", "hand", 50, ORANGE, x, y_c, anchor="lm", scale=pop(t - f["damp"]))
            draw_text(ctx, "−c·ẋ", "mono", 62, ORANGE, x + 140, y_c, anchor="lm", alpha=a)
            draw_text(ctx, "跑得越快，阻力越重", "hand", 38, GREY, x + 350, y_c + 3, anchor="lm",
                      reveal=ease_out((t - f["fast"]) / 0.7))
            rich(ctx, [("ẋ", "mono", 34, GREY), ("：速度　　", "hand", 34, GREY), ("ẍ", "mono", 34, GREY),
                       ("：加速度", "hand", 34, GREY)], x + 2, y_leg, anchor="l", alpha=a)
        if t >= f["newton"]:
            a = ease_out((t - f["newton"]) / 0.5)
            draw_text(ctx, "塞进牛顿第二定律", "hand", 40, INK, x, y_nt, anchor="lm", reveal=ease_out((t - f["newton"]) / 0.7))
            rich(ctx, [("m·ẍ", "mono", 56, INK), (" = ", "mono", 56, GREY), ("−k·x", "mono", 56, BLUE),
                       (" − c·ẋ", "mono", 56, ORANGE)], x, y_eq, anchor="l", alpha=ease_out((t - f["newton"] - 0.5) / 0.5))
        if t >= f["osc"]:
            s = pop(t - f["osc"])
            cy0 = y_eq + 70
            ch = 200
            if s > 0:
                fill_round_rect(ctx, x - 24, cy0 - 12, 690, ch + 24, 30, (255, 226, 110), 0.5 * s.alpha)
            card(ctx, x - 10, cy0, 662, ch, INK, (255, 255, 255), s)
            segs = [("m ẍ", "mono", 52, INK), (" + ", "mono", 52, GREY), ("c ẋ", "mono", 52, ORANGE),
                    (" + ", "mono", 52, GREY), ("k x", "mono", 52, BLUE), (" = 0", "mono", 52, INK)]
            widths = [text_size(sg[0], sg[1], sg[2])[0] - 10 for sg in segs]
            left = x + 321 - sum(widths) / 2
            fy, ly = stack(cy0 + 64, [52, 34])
            rich(ctx, segs, x + 321, fy, alpha=ease_out((t - f["osc"] - 0.2) / 0.4))
            draw_text(ctx, "阻尼振子方程", "hand", 36, GREY, x + 321, cy0 + ch + 44,
                      alpha=ease_out((t - f["osc"] - 0.4) / 0.5))
            for key, idx, label, col in [("tm", 0, "加速度", INK), ("tc", 2, "速度", ORANGE), ("tk", 4, "位移", BLUE)]:
                if t >= f[key]:
                    mx = left + sum(widths[:idx]) + widths[idx] / 2
                    draw_text(ctx, label, "hand", 34, col, mx, ly, scale=pop(t - f[key]))

    # ----- 2.1b two knobs: natural frequency and damping ratio -----
    def draw_f_knobs(self, ctx, t):
        f = self.f
        self.draw_board(ctx)
        a_raw = ease_out((t - f["kn_in"]) / 0.5) * (1 - ease_out((t - f["pack"] + 0.4) / 0.5))
        if a_raw > 0:
            ctx.push_group()
            draw_text(ctx, "直接拧 k 和 c？", "hand", 64, INK, 110, 110, anchor="lm", reveal=ease_out((t - f["kc"]) / 0.7))
            pk = 0.35 + 0.5 * ease_io((t - f["change"]) / 1.2) - 0.65 * ease_io((t - f["both"] - 0.6) / 1.4)
            draw_text(ctx, "k", "mono", 60, BLUE, 150, 240)
            kx = self._slider(ctx, 220, 800, 240, pk, BLUE)
            draw_text(ctx, "c", "mono", 60, ORANGE, 150, 340)
            self._slider(ctx, 220, 800, 340, 0.4, ORANGE)
            if t >= f["change"] - 0.3:
                draw_cursor(ctx, kx + 2, 246, press=1.0 if f["change"] <= t < f["both"] + 2.0 else 0.0, scale=2.2)
            k_val = 6 + 70 * pk
            w, z = math.sqrt(k_val), 1.6 / (2 * math.sqrt(k_val))
            x0, yc = 150, 680
            stroke(ctx, line_pts(x0, yc, x0 + 1380, yc), 1, GREY, 3, dash=[12, 10])
            pts = [(x0 + 1380 * i / 240, yc - 190 * step_response(z, w, 4.4 * i / 240)) for i in range(241)]
            stroke(ctx, pts, ease_out((t - f["kc"]) / 0.9), BLUE, 7)
            for i, (txt, yy) in enumerate([("快慢变了", 230), ("弹性也跟着变", 350)]):
                draw_text(ctx, txt, "hand", 56, RED, 1180, yy, scale=pop(t - f["both"] - 0.5 * i), rot=-0.04)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(a_raw)

        # 版面：两张等大的旋钮卡并排 A1-A6（间隔 60）；下面三行阻尼类型 B1-D6，每行：蘑菇 | 曲线 | 名称和两行说明
        knobs = [("w0", 110, "旋钮 1 · 固有频率", "ω₀ = √(k/m)", "管它晃得多快", BLUE),
                 ("zeta", 830, "旋钮 2 · 阻尼比", "ζ = c/(2√(mk))", "管它弹不弹", ORANGE)]
        KY, KW, KH = 150, 660, 260
        hy, fy, ny = stack(KY + 50, [40, 52, 38])
        for i, (key, x, head, formula, note, col) in enumerate(knobs):
            if t < f[key]:
                g = ease_out((t - f["pack"] - 0.15 * i) / 0.4)
                if g > 0:
                    stroke_round_rect(ctx, x, KY, KW, KH, 22, GREY, 3, alpha=0.45 * g, dash=[14, 12])
                continue
            s = pop(t - f[key])
            glow = ease_out((t - f["two"]) / 0.4) * (0.75 + 0.25 * math.sin((t - f["two"]) * 5))
            if glow > 0:
                fill_round_rect(ctx, x - 14, KY - 14, KW + 28, KH + 28, 32, (255, 226, 110), 0.6 * glow)
            ctx.push_group()
            card(ctx, x, KY, KW, KH, col, (255, 255, 255))
            draw_text(ctx, head, "hand", 40, col, x + 34, hy, anchor="lm")
            draw_text(ctx, formula, "mono", 52, INK, x + 34, fy, anchor="lm")
            draw_text(ctx, note, "hand", 38, INK, x + 34, ny, anchor="lm")
            self._dial(ctx, x + KW - 110, KY + KH / 2, 62, -90 + 75 * math.sin((t - f[key]) * (1.3 if i == 0 else 0.9)), col)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(s.alpha)

        w = TAU * 0.9
        rows = [("under", "欠阻尼", "ζ < 1", BLUE, 0.18, [("冲过头，来回晃几下", "under", 0.9), ("Q 弹：蘑菇、果冻、呆毛", "under_use", 0)]),
                ("crit", "临界阻尼", "ζ = 1", GREEN, 1.0, [("刚好不冲过头，回位最快", "crit", 0.9), ("镜头跟随、弹窗 UI", "crit_use", 0)]),
                ("overd", "过阻尼", "ζ > 1", ORANGE, 2.6, [("像泡在蜂蜜里", "honey", 0), ("慢吞吞挪回去", "honey", 0.9)])]
        ry = stack(0, [46, 34, 34])
        for i, (key, name, cond, col, z, notes) in enumerate(rows):
            tr = t - f[key]
            if tr < 0:
                continue
            y0 = 465 + i * 205
            a = ease_out(tr / 0.4)
            tau = tr % 4.2
            val = step_response(z, w, tau - 0.6)
            self._mush(ctx, 190, y0 + 170, 1.15 * pop(tr), rot=0.55 * val)
            px0, yc, sx, amp = 320, y0 + 95, 132, 66
            stroke(ctx, line_pts(px0, yc, px0 + 480, yc), a, GREY, 3, dash=[12, 10])
            full = [(px0 + sx * 3.6 * j / 150, yc - amp * step_response(z, w, 3.6 * j / 150 - 0.6)) for j in range(151)]
            stroke(ctx, full, a, col, 4, alpha=0.25)
            stroke(ctx, full, clamp01(tau / 3.6), col, 6)
            hx, hy2 = partial(full, clamp01(tau / 3.6))[-1]
            ctx.new_path()
            ctx.set_source_rgba(*rgb(col, a))
            ctx.arc(hx, hy2, 9, 0, TAU)
            ctx.fill()
            rich(ctx, [(name, "hand", 46, col), ("  " + cond, "mono", 38, col)], 860, y0 + 20 + ry[0], anchor="l", alpha=a)
            for j, (txt, nkey, delay) in enumerate(notes):
                draw_text(ctx, txt, "hand", 34, INK if j == 0 else GREY, 862, y0 + 20 + ry[j + 1], anchor="lm",
                          reveal=ease_out((t - f[nkey] - delay) / 0.7))

    @staticmethod
    def _dial(ctx, x, y, r, deg, col):
        ctx.new_path()
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.arc(x, y, r, 0, TAU)
        ctx.fill()
        stroke(ctx, ellipse_pts(x, y, r, r, a0=0, turns=1.0, n=60), 1, col, 5)
        for j in range(9):
            a = math.radians(-210 + 30 * j)
            stroke(ctx, [(x + (r + 9) * math.cos(a), y + (r + 9) * math.sin(a)),
                         (x + (r + 20) * math.cos(a), y + (r + 20) * math.sin(a))], 1, GREY, 3)
        a = math.radians(deg)
        stroke(ctx, [(x, y), (x + 0.78 * r * math.cos(a), y + 0.78 * r * math.sin(a))], 1, INK, 8)
        ctx.new_path()
        ctx.set_source_rgba(*rgb(INK))
        ctx.arc(x, y, 9, 0, TAU)
        ctx.fill()

    # ----- 2.2 explicit vs semi-implicit Euler -----
    EL, ER = 90, 850  # left edges of the two code cards

    def _code_card(self, ctx, x, y, lines, notes, t_in, t, swap_p=None, notes_alt=None):
        if t < t_in:
            return
        s = pop(t - t_in)
        w, h = 680, 170
        ctx.save()
        ctx.translate(0, s.rise)
        ctx.push_group()
        card(ctx, x, y, w, h, INK, (255, 255, 255), width=3, r=16)
        ys = stack(y + 54, [36, 36])
        for i, (code, note) in enumerate(zip(lines, notes)):
            yy, xo = ys[i], 0
            if swap_p is not None and swap_p > 0:
                e = ease_io(swap_p)
                yy = ys[i] + (ys[1 - i] - ys[i]) * e
                xo = (60 if i == 0 else -60) * math.sin(math.pi * e)
            draw_text(ctx, code, "code", 36, INK, x + 36 + xo, yy, anchor="lm", reveal=ease_out((t - t_in) / 0.6))
            na = 1.0 if swap_p is None else 1 - clamp01(swap_p * 3)
            draw_text(ctx, note, "hand", 32, (110, 110, 120), x + 380 + xo, yy, anchor="lm", alpha=na)
        if swap_p is not None and swap_p >= 1 and notes_alt:
            for i, note in enumerate(notes_alt):
                draw_text(ctx, note, "hand", 32, GREEN, x + 380, ys[i], anchor="lm",
                          alpha=ease_out((t - self.f["swap"] - 1.0) / 0.4))
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(s.alpha)
        ctx.restore()

    @staticmethod
    def _plot(ctx, cx, cy, size, t_in, t, lab_t):
        if t < t_in:
            return None
        p = ease_out((t - t_in) / 0.6)
        half = size / 2
        arrow(ctx, cx - half, cy, cx + half, cy, p, INK, 3, seed=int(cx), head=14)
        arrow(ctx, cx, cy + half, cx, cy - half, p, INK, 3, seed=int(cx) + 1, head=14)
        if t >= lab_t:
            a = ease_out((t - lab_t) / 0.4)
            draw_text(ctx, "位置 x", "hand", 32, INK, cx + half - 10, cy + 30, anchor="rm", alpha=a)
            draw_text(ctx, "速度 v", "hand", 32, INK, cx + 16, cy - half + 10, anchor="lm", alpha=a)
        sc = half / 1.85
        return lambda x, v: (cx + x * sc, cy - v * sc)

    def draw_f_euler(self, ctx, t):
        f = self.f
        self.draw_board(ctx)
        lx, rx, top = self.EL, self.ER, 170
        if t >= f["head_l"]:
            draw_text(ctx, "显式欧拉", "hand", 54, RED, lx + 340, PAGE_TITLE_Y, scale=pop(t - f["head_l"]))
        if t >= f["head_r"]:
            draw_text(ctx, "半隐式欧拉", "hand", 54, GREEN, rx + 340, PAGE_TITLE_Y, scale=pop(t - f["head_r"]))
        self._code_card(ctx, lx, top, ["x += v·Δt", "v += a·Δt"], ["① 先挪位置", "② 再改速度"], f["code_l"], t)
        if t >= f["swap_card"]:
            sp = clamp01((t - f["swap"]) / 0.9) if t >= f["swap"] else 0.0
            self._code_card(ctx, rx, top, ["x += v·Δt", "v += a·Δt"], ["① 先挪位置", "② 再改速度"],
                            f["swap_card"], t, swap_p=sp, notes_alt=["① 先改速度", "② 再挪位置"])

        intro = 1 - ease_out((t - f["phase"]) / 0.5)
        if intro > 0:
            s = pop(t - f["eq"] - 0.2)
            if s > 0:
                fill_round_rect(ctx, lx + 20, 385, 640, 110, 18, (231, 239, 252), intro * s.alpha)
                draw_text(ctx, "方程有了", "hand", 36, BLUE, lx + 50, 440, anchor="lm", alpha=intro, scale=s)
                draw_text(ctx, "m ẍ + c ẋ + k x = 0", "mono", 36, INK, lx + 225, 440, anchor="lm", alpha=intro, scale=s)
            if t >= f["slice"]:
                s = pop(t - f["slice"])
                ctx.save()
                ctx.translate(lx + 340, 700 + s.rise)
                ctx.rotate(-0.03)
                ya, yb, yc_ = stack(-100, [52, 36, 36], k=1.3)
                fill_round_rect(ctx, -300, -150, 600, 300, 12, (255, 236, 140), intro * s.alpha)
                draw_text(ctx, "数值积分", "hand", 52, (150, 90, 20), 0, ya, alpha=intro * s.alpha, scale=pop(t - f["ni"]))
                draw_text(ctx, "把时间切成很细的一步 Δt", "hand", 36, INK, 0, yb, alpha=intro * s.alpha)
                draw_text(ctx, "一帧一帧累加着算", "hand", 36, INK, 0, yc_, alpha=intro * s.alpha,
                          reveal=ease_out((t - f["acc"]) / 0.7))
                ctx.restore()

        self._runaway(ctx, t)

        to_screen = self._plot(ctx, lx + 340, 610, 460, f["phase"], t, f["axes_lab"])
        if to_screen:
            if t >= f["circle"]:
                cx0, cy0 = to_screen(0, 0)
                r = to_screen(0.5, 0)[0] - cx0
                stroke(ctx, ellipse_pts(cx0, cy0, r, r, a0=0, turns=1.0, n=80), ease_out((t - f["circle"]) / 0.8),
                       (140, 140, 150), 3, dash=[10, 8])
            if t >= f["spiral_a"]:
                p = clamp01((t - f["spiral_a"]) / max(0.5, f["spiral_b"] - f["spiral_a"]))
                pts = [to_screen(x, v) for x, v in self.spiral]
                stroke(ctx, pts, p, RED, 4)
                tip = partial(pts, p)[-1]
                ctx.new_path()
                ctx.set_source_rgba(*rgb(RED))
                ctx.arc(tip[0], tip[1], 9, 0, TAU)
                ctx.fill()
            if t >= f["spiral_b"]:
                draw_text(ctx, "数值爆炸！", "hand", 56, RED, lx + 610, 440, rot=-0.15, scale=pop(t - f["spiral_b"]),
                          stroke=6)
            if t >= f["bad"]:
                draw_text(ctx, "越算越炸", "hand", 40, RED, lx + 340, 885, alpha=ease_out((t - f["bad"]) / 0.4))

        if t >= f["orbit"]:
            to_r = self._plot(ctx, rx + 340, 610, 460, f["orbit"], t, f["orbit"] + 0.2)
            cx0, cy0 = to_r(0, 0)
            r = to_r(0.5, 0)[0] - cx0
            stroke(ctx, ellipse_pts(cx0, cy0, r * 1.8, r * 1.8, a0=0, turns=1.0, n=80), 1, (200, 200, 205), 2,
                   dash=[10, 8])
            pts = [to_r(x, v) for x, v in self.orbit]
            p = ease_io((t - f["orbit"] - 0.3) / 1.6)
            stroke(ctx, pts, p, GREEN, 5)
            if p >= 1:
                x, v = self.orbit[int((t - f["orbit"] - 1.9) * 12) % (len(self.orbit) - 1)]
                tip = to_r(x, v)
            else:
                tip = partial(pts, p)[-1] if p > 0 else None
            if tip:
                ctx.new_path()
                ctx.set_source_rgba(*rgb(GREEN))
                ctx.arc(tip[0], tip[1], 10, 0, TAU)
                ctx.fill()
            if t >= f["core"]:
                draw_text(ctx, "游戏物理引擎的底层核心", "hand", 40, GREEN, rx + 340, 885, scale=pop(t - f["core"]))

    def _runaway(self, ctx, t):
        """The mushroom on a spring, integrated with explicit Euler from `run` on: it swings wider until it flies off."""
        f = self.f
        if t >= f["swap_card"] - 0.2:
            return
        t0 = f["eq"]
        appear = ease_out((t - f["run"] + 0.6) / 0.5)
        if appear <= 0:
            return
        wall, ground, base_x, w = 890, 740, 1250, TAU
        if t < f["run"]:
            xs = 0.2 * math.cos(w * (t - t0))
        else:
            x, v = 0.2 * math.cos(w * (f["run"] - t0)), 0.0
            dt = 1 / FPS
            for _ in range(int((min(t, f["fly"]) - f["run"]) * FPS)):
                x, v = x + v * dt, v - w * w * x * dt
            xs = max(-2.4, min(2.4, x))
        mx, my, rot = base_x + 110 * xs, ground, 0.0
        flying = t >= f["fly"]
        if flying:
            ft = t - f["fly"]
            mx += 900 * ft
            my -= 1400 * ft - 900 * ft * ft
            rot = 9 * ft
        ctx.push_group()
        stroke(ctx, line_pts(wall, ground + 4, 1560, ground + 4), 1, INK, 4)
        self._wall(ctx, wall, ground - 230, ground + 4)
        end_x = mx - 88 if not flying else wall + 120 + 30 * math.exp(-6 * (t - f["fly"])) * math.sin(30 * (t - f["fly"]))
        self._spring(ctx, wall, ground - 85, end_x, ground - 85, coils=14, amp=24)
        self._mush(ctx, mx, my, 2.1, rot=rot, mood="dizzy" if flying else ("wow" if t >= f["run"] + 1.5 else None))
        if flying:
            puff(ctx, base_x, ground - 90, 80, t - f["fly"])
            dizzy_stars(ctx, mx, my - 230, 60, t, alpha=1 - clamp01((t - f["fly"] - 0.8) / 0.4))
        if flying and t - f["fly"] < 1.2:
            ft = t - f["fly"]
            draw_text(ctx, "嗖——", "hand", 60, RED, base_x + 40, ground - 340, scale=pop(ft),
                      alpha=1 - clamp01((ft - 0.8) / 0.4), stroke=5)
        if f["run"] <= t < f["fly"]:
            draw_text(ctx, "越晃越大…", "hand", 44, ORANGE, base_x, ground - 320, alpha=ease_out((t - f["run"] - 0.6) / 0.5))
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(appear * (1 - clamp01((t - f["phase"]) / 0.5)))

    # ----- 2.3 where the wind comes from: raw random vs Perlin noise -----
    def draw_f_noise(self, ctx, t):
        f = self.f
        self.draw_board(ctx)
        x0, x1 = 120, 1080
        a_rand = ease_out((t - f["rand"]) / 0.4) * (1 - ease_out((t - f["fade"] + 0.7) / 0.5))
        if t < f["rand"]:
            draw_text(ctx, "风，从哪儿来？", "hand", 84, INK, 760, 420, scale=pop(t - f["no_in"] - 0.2),
                      alpha=1 - ease_out((t - f["rand"] + 0.4) / 0.4))
        if a_rand > 0:
            ctx.push_group()
            rich(ctx, [("每帧取随机数  ", "hand", 44, RED), ("F = random()", "code", 40, RED)], x0, PAGE_TITLE_Y, anchor="l")
            yc = 270
            stroke(ctx, line_pts(x0, yc, x1, yc), 1, GREY, 3, dash=[12, 10])
            n = int((t - f["rand"]) * 12)
            pts = [(x1 - 16 * (n - j), yc - 88 * float(self.rand[j])) for j in range(max(0, n - 60), n + 1)]
            if len(pts) > 1:
                stroke(ctx, pts, 1, RED, 4)
            stroke(ctx, line_pts(1150, 408, 1500, 408), 1, INK, 4)
            self._mush(ctx, 1325, 405, 1.6, rot=0.42 * float(self.rand[n]), mood="dizzy" if t >= f["twitch"] else "wow")
            draw_text(ctx, "像触电一样抽筋", "hand", 40, RED, 1325, 150, scale=pop(t - f["twitch"]), rot=-0.04)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(a_rand)
        if t >= f["need"]:
            a = 1 - ease_out((t - f["fade"] + 0.7) / 0.5)
            a *= 1 - ease_out((t - f["perlin"] + 0.3) / 0.3)
            draw_text(ctx, "要的是：随机，但连贯", "hand", 54, INK, 600, 425, scale=pop(t - f["need"]), alpha=a)
            stroke(ctx, line_pts(340, 465, 860, 465, 10), ease_out((t - f["need"] - 0.5) / 0.6), ORANGE, 6, alpha=a)

        # the fade polynomial takes over the top band once the random plot has left
        if t >= f["fade"] - 0.2:
            a = ease_out((t - f["fade"] + 0.2) / 0.5)
            draw_text(ctx, "格点之间，用这条曲线平滑接上", "hand", 40, GREY, x0, PAGE_TITLE_Y, anchor="lm", alpha=a)
            sup = lambda d: (d, "mono", 34, PURPLE, -22)  # noqa: E731
            rich(ctx, [("f(t) = 6t", "mono", 56, PURPLE), sup("5"), (" − 15t", "mono", 56, PURPLE), sup("4"),
                       (" + 10t", "mono", 56, PURPLE), sup("3")], x0, 205, anchor="l", alpha=a)
            ox, oy, pw, ph = 1010, 360, 280, 230
            arrow(ctx, ox - 20, oy, ox + pw + 40, oy, a, INK, 3, seed=31, head=12)
            arrow(ctx, ox, oy + 20, ox, oy - ph - 30, a, INK, 3, seed=32, head=12)
            curve = [(ox + pw * j / 80, oy - ph * fade(j / 80)) for j in range(81)]
            stroke(ctx, curve, ease_out((t - f["fade"] - 0.3) / 1.2), PURPLE, 6)
            draw_text(ctx, "0", "mono", 32, GREY, ox, oy + 32, alpha=a)
            draw_text(ctx, "1", "mono", 32, GREY, ox + pw, oy + 32, alpha=a)
            if t >= f["seam"]:
                g = ease_out((t - f["seam"]) / 0.4)
                for px, py in ((ox, oy), (ox + pw, oy - ph)):
                    stroke(ctx, ellipse_pts(px, py, 22, 22, a0=0, turns=1.0, n=40), g, RED, 4)
                    stroke(ctx, [(px - 46, py), (px + 46, py)], ease_out((t - f["d1"]) / 0.4), RED, 5)
            for i, (key, formula, note) in enumerate([("d1", "f′(0) = f′(1) = 0", "速度接得上"),
                                                      ("d2", "f″(0) = f″(1) = 0", "加速度也接得上")]):
                if t >= f[key]:
                    rich(ctx, [(formula, "mono", 38, INK), ("   " + note, "hand", 36, ORANGE)], x0, 298 + 68 * i,
                         anchor="l", alpha=ease_out((t - f[key]) / 0.5))

        if t >= f["perlin"]:
            a = ease_out((t - f["perlin"]) / 0.5)
            rich(ctx, [("柏林噪声", "hand", 48, GREEN), ("   Ken Perlin · 1983", "hand", 36, GREY)], x0, 515,
                 anchor="l", alpha=a)
            yc, amp = 700, 250
            stroke(ctx, line_pts(x0, yc, x1, yc), a, GREY, 3, dash=[12, 10])
            stroke(ctx, line_pts(1150, 808, 1500, 808), a, INK, 4)
            for i in range(7):
                px = x0 + 160 * i
                s = pop(t - f["grid"] - 0.08 * i)
                if s > 0:
                    ctx.new_path()
                    ctx.set_source_rgba(*rgb(INK))
                    ctx.arc(px, yc, 8, 0, TAU)
                    ctx.fill()
                    draw_text(ctx, str(i), "mono", 32, GREY, px, yc + 42, scale=s)
                g = ease_out((t - f["slope"] - 0.1 * i) / 0.35)
                if g > 0:
                    ang = math.atan2(-amp * GRADS[i], 160)
                    dx, dy = 46 * math.cos(ang), 46 * math.sin(ang)
                    arrow(ctx, px - dx, yc - dy, px + dx, yc + dy, g, ORANGE, 5, seed=40 + i, head=12)
            curve = [(x0 + 160 * 6 * j / 360, yc - amp * perlin(6 * j / 360)) for j in range(361)]
            stroke(ctx, curve, ease_io((t - f["fade"] - 0.4) / 2.2), GREEN, 6)
            u = 0.0
            if t >= f["fade"] + 2.6:
                u = ((t - f["fade"] - 2.6) * 0.9) % 6
                ctx.new_path()
                ctx.set_source_rgba(*rgb(GREEN))
                ctx.arc(x0 + 160 * u, yc - amp * perlin(u), 11, 0, TAU)
                ctx.fill()
            self._mush(ctx, 1325, 805, 1.6 * pop(t - f["perlin"] - 0.2), rot=1.7 * perlin(u),
                       mood="happy" if t >= f["breath"] - 0.6 else None)
            if t >= f["smooth"]:
                draw_text(ctx, "接缝处看不出折角", "hand", 40, GREEN, 600, 880, scale=pop(t - f["smooth"]))
            if t >= f["breath"] - 0.6:
                draw_text(ctx, "自然起伏的风", "hand", 42, GREEN, 1325, 560, reveal=ease_out((t - f["breath"] + 0.6) / 0.8))

    # ----- back in the world: drag the two sliders -----
    TUNE_VIEW = (1.6, (560, 800))  # world zoom and focus that centre the mushroom

    def draw_f_tune(self, ctx, t):
        f = self.f
        zoom, focus = self.TUNE_VIEW
        self.f_world.draw(ctx, t, zoom=zoom, focus=focus)
        panel = ease_out((t - f["tu_in"] - 0.3) / 0.5)
        if panel <= 0:
            return
        ctx.push_group()
        self.draw_board(ctx)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(0.86 * panel)
        ctx.save()
        ctx.translate(*focus)
        ctx.scale(zoom, zoom)
        ctx.translate(-focus[0], -focus[1])
        mush_face(ctx, *self.f_world_base, 2.4, self.f_world.mushroom_angle(t), "happy" if t >= f["done"] else None)
        ctx.restore()
        ctx.push_group()
        card(ctx, 880, 170, 660, 320, INK, (255, 255, 255), 1.0)
        draw_text(ctx, "调手感，只拧这两个数", "hand", 40, GREY, 915, 225, anchor="lm")
        draw_text(ctx, "ω₀", "mono", 44, BLUE, 950, 336)
        kw = self._slider(ctx, 1030, 1480, 336, self.knob_w(t), BLUE)
        draw_text(ctx, "ζ", "mono", 44, ORANGE, 950, 436)
        kz = self._slider(ctx, 1030, 1480, 436, self.knob_z(t), ORANGE)
        for key, txt, y, col in [("kw", "晃得快还是慢", 336, BLUE), ("kz", "弹还是不弹", 436, ORANGE)]:
            if t >= f[key]:
                draw_text(ctx, txt, "hand", 32, col, 1480, y - 46, anchor="rm", alpha=ease_out((t - f[key]) / 0.4))
        if t >= f["slider"]:
            if t < f["kz"] - 0.4:
                cur, press = (kw, 341), f["kw"] <= t < f["kw"] + 1.3
            elif t < f["kz"]:
                m = ease_io((t - f["kz"] + 0.4) / 0.4)
                cur, press = (kw + (kz - kw) * m, 341 + 100 * m), False
            else:
                cur, press = (kz, 441), t < f["kz"] + 1.3
            draw_cursor(ctx, cur[0] + 2, cur[1], press=1.0 if press else 0.0, scale=1.8)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(panel)
        if t >= f["done"]:
            draw_text(ctx, "手感随你调", "hand", 64, GREEN, 1210, 600, scale=pop(t - f["done"]), rot=-0.03, stroke=7)

    # ----- recap: what this category boils down to, and that the mushroom was only the example -----
    def draw_f_recap(self, ctx, t):
        f = self.f
        self.draw_board(ctx)
        tx = page_title(ctx, t, f["rc_in"] - 0.1, "① 外力驱动", BLUE, "记住三件事", x=150, size=58)
        stroke(ctx, line_pts(tx, PAGE_TITLE_Y + 48, tx + 300, PAGE_TITLE_Y + 48), ease_out((t - f["rc_three"]) / 0.6), ORANGE, 6)
        rows = [("r1", "r1b", f["r2"] - 0.3, BLUE, (234, 241, 252)),
                ("r2", "r2b", f["r3"] - 0.3, ORANGE, (253, 240, 228)),
                ("r3", "r3b", f["ex"] - 0.3, GREEN, (229, 246, 235))]
        for i, (key, key2, done, col, fill) in enumerate(rows):
            y = 176 + i * 220
            a = recap_card(ctx, t, i, f[key], done, col, fill, y, h=186)
            if a <= 0:
                continue
            if t >= done:
                sp = pop(t - done - 0.2)
                cute_sticker(ctx, 1310, y + 93, 30, ["heart", "star", "tick"][i], sp, col=col)
            a2 = ease_out((t - f[key2]) / 0.5)
            if i == 0:
                draw_text(ctx, "规则 = 一根带阻尼的弹簧", "hand", 54, col, 345, y + 60, anchor="lm", alpha=a)
                rich(ctx, [("调手感只拧两个数：", "hand", 36, INK), ("ω₀", "mono", 38, BLUE), (" 固有频率    ", "hand", 36, INK),
                           ("ζ", "mono", 38, ORANGE), (" 阻尼比", "hand", 36, INK)], 345, y + 146, anchor="l", alpha=a2)
            elif i == 1:
                draw_text(ctx, "先更新速度，再更新位置", "hand", 54, col, 345, y + 60, anchor="lm", alpha=a)
                rich(ctx, [("半隐式欧拉", "hand", 36, GREEN), ("    顺序反了 → 越算越炸", "hand", 36, INK)], 345, y + 146,
                     anchor="l", alpha=a2)
            else:
                draw_text(ctx, "外力要「随机但连贯」", "hand", 54, col, 345, y + 60, anchor="lm", alpha=a)
                draw_text(ctx, "用柏林噪声造出自然起伏的风", "hand", 36, INK, 345, y + 146, anchor="lm", alpha=a2)
        if t >= f["ex"]:
            te = t - f["ex"]
            y = 880
            self._mush(ctx, 245, y + 62, 1.5 * pop(te), rot=0.25 * math.sin(te * 4) * math.exp(-0.5 * te), mood="happy")
            draw_text(ctx, "蘑菇只是例子", "hand", 50, ORANGE, 335, y, anchor="lm", reveal=ease_out(te / 0.6))
            arrow(ctx, 660, y, 760, y, ease_out((t - f["ex1"] + 0.3) / 0.4), GREY, 6, seed=14, head=20)
            px = 800
            for j, (key, txt) in enumerate([("ex1", "头发"), ("ex2", "裙摆"), ("ex3", "尾巴")]):
                pw = pill_size(txt, 46)[0]
                pill(ctx, px + pw / 2, y, txt, BLUE, pop(t - f[key]), size=46)
                px += pw + 24
            if t >= f["same"]:
                draw_text(ctx, "同一套规则", "hand", 54, GREEN, 1275, y, anchor="lm", scale=pop(t - f["same"]), rot=-0.03)

    # ----- teaser: what this category cannot do, the next one, and the end card -----
    def draw_f_next(self, ctx, t):
        f = self.f
        zoom, focus = self.TUNE_VIEW
        self.f_world.draw(ctx, t, zoom=zoom, focus=focus)
        pre = ease_out((t - f["nx_in"]) / 0.5) * (1 - ease_out((t - f["up"] + 0.4) / 0.5))
        if pre > 0:
            ctx.push_group()
            self.draw_board(ctx)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(0.88 * pre)
            ctx.save()
            ctx.translate(*focus)
            ctx.scale(zoom, zoom)
            ctx.translate(-focus[0], -focus[1])
            mush_face(ctx, *self.f_world_base, 2.4, self.f_world.mushroom_angle(t), "happy", alpha=pre)
            ctx.restore()
            ctx.push_group()
            pill(ctx, 1040, 110, "① 外力驱动", BLUE, 1.0, size=56)
            stroke(ctx, [(1250, 106), (1272, 130), (1318, 78)], 1, GREEN, 10)
            if t >= f["pre"]:
                draw_text(ctx, "前提：物体自己不出力", "hand", 60, INK, 1150, 330, reveal=ease_out((t - f["pre"]) / 0.8),
                          stroke=6)
                stroke(ctx, line_pts(860, 378, 1440, 378, 12), ease_out((t - f["pre"] - 0.7) / 0.6), ORANGE, 6)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(pre)
        spot = ease_out((t - f["up"] - 0.9) / 0.6)
        if spot > 0:
            # clear the world away and keep only a window on the caterpillar, the next category's example
            ctx.push_group()
            self.draw_board(ctx)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(0.92 * spot)
            sx, sy, sw, sh = 370, 390, 540, 320
            zoom, focus = self.TUNE_VIEW[0] + 1.0, (639, 622)
            ctx.save()
            ctx.new_path()
            ctx.rectangle(sx, sy, sw, sh)
            ctx.clip()
            ctx.push_group()
            self.f_world.draw(ctx, t, zoom=zoom, focus=focus)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(spot)
            ctx.restore()
            stroke_round_rect(ctx, sx, sy, sw, sh, 8, GREEN, 6, alpha=spot)
            pill(ctx, sx + sw / 2, 170, "下期 · 第二类", ORANGE, pop(t - f["up"] - 0.9), size=44)
            pill(ctx, sx + sw / 2, 285, "② 节奏与约束", GREEN, pop(t - max(f["cat2"], f["up"] + 0.9)), size=62)
            draw_text(ctx, "例子：毛毛虫", "hand", 40, GREY, sx + sw + 40, sy + sh / 2, anchor="lm",
                      alpha=ease_out((t - f["long"] - 0.8) / 0.4))
        if t >= f["beat"]:
            pill(ctx, 420, 775, "自己有节拍", GREEN, pop(t - f["beat"]), size=48)
        if t >= f["long"]:
            pill(ctx, 860, 775, "一长串身体", GREEN, pop(t - f["long"]), size=48)
        if t >= f["fail"] - 0.9:
            draw_text(ctx, "光靠弹簧，兜不住了", "hand", 62, RED, 640, 905, rot=-0.03, scale=pop(t - f["fail"] + 0.9),
                      stroke=7)
        end_card(ctx, t - f["bye"], 2, cx=820)
