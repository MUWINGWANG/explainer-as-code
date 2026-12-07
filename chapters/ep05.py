"""Episode 5 · category 4, emergent crowds (example: a school of fish).

Cold open and recap of episode 4 -> what the category is -> follow-the-leader piles up into a fish cake -> Boids:
separation, alignment, cohesion -> steering force with a cap -> three thousand fish and O(n²) -> the spatial grid
and its nine cells -> a pike, one extra rule, and emergence -> recap -> teaser for category 5 and the end card.

Usage:
  .venv/bin/python chapters/ep05.py --stills 5,40,80
  .venv/bin/python chapters/ep05.py --out build/ep05/ep05.mp4
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chapters.kit import KitPart
from pipeline.render.cute import LEAF, LEAF_DARK, dizzy_stars, fish, leaf, sparkles, sticker, sweat
from pipeline.render.engine import (
    BLUE, FPS, GREEN, GREY, INK, ORANGE, RED, Chapter, stack, arrow, card, clamp01, draw_text, ease_io, ease_out,
    fill_round_rect, line_pts, pill, pop, rgb, rich, run, stroke,
)
from pipeline.render.series import category_tag, page_title

TAU = 2 * math.pi
PURPLE = (140, 90, 190)
VINE = (60, 140, 80)
WATER = (214, 234, 246)
WATER_EDGE = (150, 190, 220)
PIKE = (110, 130, 150)
FISH_COLS = [ORANGE, ORANGE, BLUE, (240, 170, 60)]


def boids(n, seconds, center, radii, seed, speed=130.0, perc=95.0, sep_r=42.0, w=(1.6, 1.0, 0.9), fmax=260.0,
          pred=None, flee_r=190.0, swirl=0.0):
    """A plain Boids school inside an ellipse; returns positions and velocities per frame (frames, n, 2)."""
    rng = np.random.default_rng(seed)
    c = np.array(center, float)
    R = np.array(radii, float)
    ang = rng.uniform(0, TAU, n)
    rad = np.sqrt(rng.uniform(0, 1, n)) * 0.6
    p = c + np.stack([np.cos(ang), np.sin(ang)], 1) * rad[:, None] * R
    h = rng.uniform(0, TAU, n)
    v = np.stack([np.cos(h), np.sin(h)], 1) * speed
    dt = 1 / FPS
    frames = int(seconds * FPS) + 2
    P, V = np.zeros((frames, n, 2)), np.zeros((frames, n, 2))
    for f in range(frames):
        d = p[:, None, :] - p[None, :, :]
        dist = np.linalg.norm(d, axis=2) + np.eye(n) * 1e9
        near = dist < perc
        cnt = near.sum(1, keepdims=True)
        has = cnt[:, 0] > 0
        close = dist < sep_r
        sep = (d / (dist[:, :, None] ** 2) * close[:, :, None]).sum(1) * sep_r
        ali = np.where(has[:, None], (near[:, :, None] * v[None]).sum(1) / np.maximum(cnt, 1) - v, 0) / speed
        coh = np.where(has[:, None], (near[:, :, None] * p[None]).sum(1) / np.maximum(cnt, 1) - p, 0) / perc
        q = (p - c) / R
        out = np.linalg.norm(q, axis=1)
        bound = -(q / np.maximum(out, 1e-6)[:, None]) * np.clip(out - 0.75, 0, None)[:, None] * 6
        want = w[0] * sep + w[1] * ali + w[2] * coh + bound
        if swirl:
            want += swirl * np.stack([-q[:, 1], q[:, 0]], 1)
        if pred is not None:
            pp = np.array(pred(f * dt))
            away = p - pp
            da = np.linalg.norm(away, axis=1) + 1e-6
            want += (away / da[:, None]) * np.clip((flee_r - da) / flee_r, 0, None)[:, None] * 6
        wn = np.linalg.norm(want, axis=1, keepdims=True)
        desired = np.where(wn > 1e-6, want / np.maximum(wn, 1e-6), v / speed) * speed
        steer = desired - v
        sn = np.linalg.norm(steer, axis=1, keepdims=True)
        steer = steer * np.minimum(1.0, fmax * dt / np.maximum(sn, 1e-6))
        v = v + steer
        vn = np.linalg.norm(v, axis=1, keepdims=True)
        v = v / np.maximum(vn, 1e-6) * np.clip(vn, speed * 0.6, speed * 1.4)
        p = p + v * dt
        P[f], V[f] = p, v
    return P, V


def water(ctx, cx, cy, rx, ry, alpha=1.0):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.new_path()
    ctx.arc(0, 0, 1, 0, TAU)
    ctx.restore()
    ctx.set_source_rgba(*rgb(WATER, alpha))
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb(WATER_EDGE, alpha))
    ctx.set_line_width(6)
    ctx.stroke()


def crown(ctx, x, y, s, alpha=1.0):
    ctx.new_path()
    ctx.move_to(x - s, y)
    for i, (dx, dy) in enumerate([(-s, -s * 1.1), (-s * 0.5, -s * 0.4), (0, -s * 1.3), (s * 0.5, -s * 0.4), (s, -s * 1.1), (s, 0)]):
        ctx.line_to(x + dx, y + dy)
    ctx.close_path()
    ctx.set_source_rgba(*rgb((255, 200, 60), alpha))
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb((190, 130, 30), alpha))
    ctx.set_line_width(3)
    ctx.stroke()


def vine_sprout(ctx, x, y, g, t, depth=0, ang=-math.pi / 2, L=70.0):
    """A small growing sprout for the teaser window; g in [0, 1] is how far it has grown."""
    if g <= 0 or depth > 3:
        return
    seg = min(1.0, g * (depth + 1.3))
    ex, ey = x + L * seg * math.cos(ang), y + L * seg * math.sin(ang)
    stroke(ctx, [(x, y), (ex, ey)], 1, VINE, 9 - depth * 2)
    if seg >= 1.0:
        for s in (-1, 1):
            vine_sprout(ctx, ex, ey, g - 0.25, t, depth + 1, ang + s * 0.5 + 0.05 * math.sin(t + depth), L * 0.78)
    else:
        leaf(ctx, ex, ey, ang - 0.6, 26, fat=0.8)


class Ep05(KitPart, Chapter):
    SCENES = {**KitPart.KIT_SCENES, "leader": "draw_leader", "rules": "draw_rules", "grid": "draw_grid",
              "pike": "draw_pike"}
    SCENE_CAM = {}
    TAIL = 4.2
    FADE_OUT = 0.9
    TEXT_SCALE, LEAD_K, MIN_TEXT = 1.15, 1.0, (29, 34)   # bigger text, roomier lines (user request)

    def setup(self):
        tl, c = self.tl, self.cue
        self.SCENE_CAM = {}
        self.k = k = {
            "last": c("e5_open", "上一期"), "rl1": c("e5_open", "先定终点"), "rl2": c("e5_open", "余弦定理"),
            "rl3": c("e5_open", "FABRIK"), "hero": c("e5_open", "池塘里这群小鱼"),
            "num": c("e5_def", "第四类"), "cat": c("e5_def", "群体涌现"), "same": c("e5_def", "天上的鸟群"),
            "s1": c("e5_def", "天上的鸟群"), "s2": c("e5_def", "羊群"), "s3": c("e5_def", "过马路的人群"),
            "s4": c("e5_def", "小兵"), "example": c("e5_def", "今天的例子"),
            "ring": c("e5_def", "身边一小圈邻居"), "nochief": c("e5_def", "没有谁在指挥全局"),
            "emerge_def": c("e5_def", "自己成了群"),
            "three": c("r1_recap", "记住三件事"), "r1": c("r1_recap", "第一，"), "r1b": c("r1_recap", "守分离"),
            "r2": c("r1_recap", "第二，"), "r2b": c("r1_recap", "再给它封顶"), "r3": c("r1_recap", "第三，"),
            "r3b": c("r1_recap", "只看九个格子"), "ex": c("r1_recap", "鱼群只是一个例子"),
            "ex1": c("r1_recap", "鸟群"), "ex2": c("r1_recap", "人群"), "ex3": c("r1_recap", "小兵"),
            "sameset": c("r1_recap", "用的还是这一套"),
            "pre": c("n1_next", "从蘑菇到鱼群"), "up": c("n1_next", "下一期讲第五类"), "nextcat": c("n1_next", "结构生长"),
            "bye": c("n1_next", "我们下期见"),
            # leader
            "ld_in": tl.start["l1_leader"], "crown": c("l1_leader", "选一条领头鱼"), "turn": c("l1_leader", "领头鱼一转弯"),
            "cake": c("l1_leader", "鱼饼"), "pike0": c("l1_leader", "来了捕食者"), "nododge": c("l1_leader", "也不会躲"),
            "global": c("l1_leader", "规则是全局的"), "only": c("l1_leader", "眼里只有领头鱼"),
            # rules
            "ru_in": tl.start["b1_rules"], "year": c("b1_rules", "1987 年"), "boids": c("b1_rules", "Boids 模型"),
            "noleader": c("b1_rules", "不要领头鱼"), "radius": c("b1_rules", "感知范围"),
            "sep": c("b1_rules", "第一条分离"), "sq": c("b1_rules", "距离的平方"), "ali": c("b1_rules", "第二条对齐"),
            "coh": c("b1_rules", "第三条聚合"), "wsum": c("b1_rules", "各乘一个权重"), "want": c("b1_rules", "想去的方向"),
            "st_in": tl.start["b2_steer"], "snap": c("b2_steer", "直接把速度换成"), "spin": c("b2_steer", "一百八十度掉头"),
            "twitch": c("b2_steer", "抽筋"), "force": c("b2_steer", "得到一个转向力"), "cap": c("b2_steer", "定个上限"),
            "bit": c("b2_steer", "掰过去一点点"), "arc": c("b2_steer", "弧度和惯性"),
            # grid
            "gs_in": tl.start["g1_slow"], "k3000": c("g1_slow", "三千条"), "slide": c("g1_slow", "幻灯片"),
            "pair": c("g1_slow", "挨个算一遍距离"), "ninem": c("g1_slow", "九百万次"), "bigo": c("g1_slow", "大 O"),
            "n2": c("g1_slow", "O n 平方"), "four": c("g1_slow", "翻四倍"),
            "gg_in": tl.start["g2_grid"], "grid": c("g2_grid", "空间网格"), "cell": c("g2_grid", "格子边长"),
            "register": c("g2_grid", "登记"), "nine": c("g2_grid", "九个格子"), "far": c("g2_grid", "隔着半个池塘"),
            "unless": c("g2_grid", "只要鱼没有全挤进"), "linear": c("g2_grid", "成正比"), "full": c("g2_grid", "满帧跑"),
            # pike
            "pk_in": tl.start["p1_pike"], "pike": c("p1_pike", "大梭鱼"), "rule": c("p1_pike", "只多加一条规则"),
            "split": c("p1_pike", "劈成两股"), "merge": c("p1_pike", "又在它身后合拢"), "nobody": c("p1_pike", "从来没人写过"),
            "emerge": c("p1_pike", "这就叫涌现"), "bat": c("p1_pike", "1992 年"),
        }
        self.kit = dict(
            ep=5, num="第四类", cat="群体涌现", tag="④ 群体涌现", col=PURPLE, fill=(243, 236, 250), example="一群小鱼",
            recap_last=[("FK 顺推，IK 反推", BLUE), ("两根骨头 → 余弦定理", ORANGE), ("多节 → FABRIK", GREEN)],
            def_same=["鸟群", "羊群", "过马路的人群", "RTS 小兵"],
            recap=[("别给全局指挥，每条只看邻居", "分离、对齐、聚合，三条规则"),
                   ("转向力 = 期望速度 − 当前速度", "再给它封顶，转弯才有弧度"),
                   ("邻居别两两全查，用空间网格", "只看九个格子，计算量从 n² 降到 n")],
            recap_more=["鸟群", "人群", "小兵"],
            next_num="第五类", next_cat="⑤ 结构生长", next_col=VINE, next_example="一根藤蔓",
            next_pre="点和骨头，开场前就定死了",
        )
        self.setup_kit()
        total = self.tl.total
        # one school for the cold open, the definition page and the recap (it just keeps swimming)
        self.hero_P, self.hero_V = boids(48, total + 1, (820, 610), (470, 220), 5, swirl=0.6)
        # the grid page school
        g0 = self.tl.start["g1_slow"] - 1.5
        self.grid_t0 = g0
        self.grid_P, self.grid_V = boids(110, self.tl.start["p1_pike"] - g0, (600, 560), (430, 300), 11, swirl=0.4)
        # the pike crossing
        p0 = self.tl.start["p1_pike"] - 1.5
        self.pike_t0 = p0
        tp, tm = k["pike"] - p0, k["merge"] + 3 - p0
        self.pike_path = lambda s: (-200 + (1500 * clamp01((s - tp) / (tm - tp))), 600 + 30 * math.sin(s * 0.8))
        self.pk_P, self.pk_V = boids(90, self.tl.start["r1_recap"] - p0, (700, 600), (500, 250), 7,
                                     pred=self.pike_path, swirl=0.2)
        self._plan_leader()
        self._plan_steer()

        ev = self.events
        for key in ["sq", "force", "cap", "n2", "linear", "rule", "year"]:
            ev.append((k[key], "pen", 0.3))
        for key in ["crown", "boids", "noleader", "sep", "ali", "coh", "wsum", "grid", "register", "nine", "bat",
                    "ring", "nochief"]:
            ev.append((k[key], "pop", 0.4))
        ev += [(k["cake"], "boing", 0.5), (k["cake"] + 0.3, "pop", 0.4), (k["nododge"], "boing", 0.35),
               (k["spin"], "boing", 0.35), (k["twitch"], "boing", 0.3), (k["arc"], "ding", 0.4),
               (k["slide"], "boing", 0.4), (k["ninem"], "tick", 0.4), (k["four"], "boing", 0.3),
               (k["full"], "ding", 0.45), (k["split"], "whoosh_s", 0.4), (k["merge"], "whoosh_s", 0.35),
               (k["emerge"], "ding", 0.5), (k["emerge_def"], "ding", 0.4)]

        self.SCENE_CAM.update({
            "leader": self.fit(110, 30, 1510, 960),
            "rules": self.fit(110, 30, 1510, 960),
            "grid": self.fit(110, 30, 1510, 960),
        })

    def schedule(self):
        k = self.k
        return sorted(self.schedule_kit() + [
            (k["ld_in"] + 0.2, "think"), (k["crown"], "point"), (k["turn"], "look"), (k["cake"], "surprised"),
            (k["global"], "think"), (k["only"], "point"),
            (k["ru_in"] + 0.2, "front"), (k["boids"], "point"), (k["radius"], "look"), (k["sep"], "point"),
            (k["ali"], "point"), (k["coh"], "point"), (k["want"], "happy"),
            (k["st_in"], "think"), (k["twitch"], "surprised"), (k["force"], "point"), (k["arc"], "happy"),
            (k["gs_in"] + 0.2, "front"), (k["slide"], "surprised"), (k["ninem"], "point"), (k["four"], "think"),
            (k["gg_in"], "front"), (k["grid"], "point"), (k["nine"], "look"), (k["linear"], "point"),
            (k["full"], "happy"),
            (k["pk_in"] + 0.2, "look"), (k["split"], "surprised"), (k["nobody"], "think"), (k["emerge"], "happy"),
            (k["bat"], "point"),
        ], key=lambda p: p[0])

    def draw_overlay(self, ctx, t):
        k = self.k
        a = ease_out((t - k["cat"] - 0.6) / 0.5) * (1 - ease_out((t - k["up"]) / 0.4))
        category_tag(ctx, a, "④ 群体涌现", "例子：鱼群", PURPLE)

    def _title(self, ctx, t, t0, text):
        page_title(ctx, t, t0, "④ 群体涌现", PURPLE, text)

    def _school(self, ctx, P, V, t, t0, size=18, alpha=1.0, mood="calm", step=None, dx=0.0, dy=0.0, scale=1.0):
        f = (t - t0) if step is None else math.floor((t - t0) * step) / step
        i = int(np.clip(f * FPS, 0, len(P) - 1))
        for j in range(P.shape[1]):
            x, y = P[i, j]
            vx, vy = V[i, j]
            fish(ctx, dx + x * scale, dy + y * scale, math.atan2(vy, vx), size, col=FISH_COLS[j % 4], mood=mood,
                 t=t, alpha=alpha, phase=j * 1.3)
        return i

    # ----- kit callbacks -----
    def hero_spot(self, ctx, t, a):
        water(ctx, 820, 610, 560, 280, alpha=a)
        ctx.push_group()
        self._school(ctx, self.hero_P, self.hero_V, t, 0.0, size=22)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)

    def draw_def_body(self, ctx, t):
        k = self.k
        L = self.def_layout()
        y0, h = L["top"], L["h"]
        if t >= k["ring"]:
            s = pop(t - k["ring"])
            card(ctx, 150, y0, 450, h, PURPLE, (243, 236, 250), s, seed=41)
            cx, cy = 375, y0 + 118
            ctx.new_path()
            ctx.arc(cx, cy, 95 * s, 0, TAU)
            ctx.set_source_rgba(*rgb(PURPLE, 0.8))
            ctx.set_line_width(4)
            ctx.set_dash([12, 9])
            ctx.stroke()
            ctx.set_dash([])
            fish(ctx, cx, cy, 0.2, 28 * s, col=ORANGE, t=t)
            for j, (ang, r) in enumerate([(0.8, 70), (2.4, 80), (3.9, 66), (5.3, 76)]):
                fish(ctx, cx + r * math.cos(ang) * s, cy + r * math.sin(ang) * s, 0.2 + 0.15 * math.sin(j), 18 * s,
                     col=BLUE, t=t, phase=j)
            draw_text(ctx, "只看身边几条", "hand", 40, INK, 375, y0 + h - 40, scale=s)
        if t >= k["nochief"]:
            s = pop(t - k["nochief"])
            pill(ctx, 810, y0 + 45, "没有总指挥", RED, s, size=44)
            crown(ctx, 810, y0 + 135, 26 * min(1.0, s))
            stroke(ctx, line_pts(770, y0 + 95, 850, y0 + 175), min(1.0, s), RED, 7)
        if t >= k["emerge_def"]:
            s = pop(t - k["emerge_def"])
            arrow(ctx, 650, y0 + 205, 970, y0 + 205, ease_out((t - k["emerge_def"]) / 0.5), PURPLE, 7, seed=7, head=22)
            draw_text(ctx, "涌现", "hand", 48, PURPLE, 810, y0 + h - 38, scale=s)
            card(ctx, 1020, y0, 450, h, PURPLE, (243, 236, 250), s, seed=43)
            ctx.save()
            ctx.rectangle(1020, y0, 450, h)
            ctx.clip()
            for j in range(40):
                u = t * 0.8 + j * 0.16
                r = 60 + 45 * math.sin(j * 2.3)
                fish(ctx, 1245 + r * math.cos(u) * 1.4 * s, y0 + 118 + r * math.sin(u) * 0.8 * s, u + math.pi / 2, 12 * s,
                     col=FISH_COLS[j % 4], t=t, phase=j)
            ctx.restore()
            draw_text(ctx, "整体成了群", "hand", 40, INK, 1245, y0 + h - 40, scale=s)

    def hero_define(self, ctx, t):
        te = t - self.k["example"]
        s = pop(te)
        for j in range(5):
            fish(ctx, 300 + j * 50 + 8 * math.sin(t * 2 + j), 885 + 14 * math.sin(t * 3 + j * 1.4), 0.0, 20 * s,
                 col=FISH_COLS[j % 4], t=t, phase=j)

    def hero_recap(self, ctx, t, x, y):
        for j in range(3):
            fish(ctx, x - 20 + j * 30, y + 6 * math.sin(t * 3 + j), 0.0, 12, col=FISH_COLS[j], t=t, phase=j)

    def next_critter(self, ctx, t, cx, cy):
        g = clamp01((t - self.k["up"]) / 3.5)
        stroke(ctx, [(cx - 200, cy + 150), (cx + 200, cy + 150)], 1, (150, 105, 70), 14)
        fill_round_rect(ctx, cx - 18, cy - 40, 36, 190, 8, (170, 125, 80))
        vine_sprout(ctx, cx + 30, cy + 150, 0.3 + 0.7 * g, t)

    # ----- 5.2 follow the leader piles up into a fish cake -----
    def _plan_leader(self):
        k = self.k
        t0 = self.tl.start["l1_leader"] - 1.5
        t1 = self.tl.start["b1_rules"]
        n = 14
        rng = np.random.default_rng(3)
        p = np.stack([rng.uniform(250, 900, n), rng.uniform(300, 820, n)], 1)
        home = p.copy()
        v = np.zeros((n, 2))
        # loose trail behind the leader before the turn, a stacked pancake after it
        trail = np.stack([-110 - 70 * (np.arange(n) // 3), 90 * ((np.arange(n) % 3) - 1)], 1).astype(float)
        stack = np.stack([7 * np.arange(n) - 45, -8 * np.arange(n) + 55], 1).astype(float)
        self.ld_t0 = t0
        self.ld_P, self.ld_L = [], []
        dt = 1 / FPS
        for f in range(int((t1 - t0) * FPS) + 2):
            t = t0 + f * dt
            # the leader swims right, turns at the cue, then stops in the middle
            if t < k["turn"]:
                lp = (700 + 120 * math.sin(0.5 * (t - t0)), 520)
            else:
                u = clamp01((t - k["turn"]) / 2.0)
                lp = (700 + 120 * math.sin(0.5 * (k["turn"] - t0)) - 120 * ease_io(u), 520 + 60 * math.sin(math.pi * u))
            lp = np.array(lp)
            if t < k["crown"]:
                goal = home + 20 * np.stack([np.sin(t + np.arange(n)), np.cos(1.3 * t + np.arange(n))], 1)
            else:
                pile = ease_io((t - k["turn"]) / 2.2)
                goal = lp + trail * (1 - pile) + stack * pile
            d = goal - p
            dist = np.linalg.norm(d, axis=1, keepdims=True) + 1e-6
            desired = d / dist * np.minimum(220.0, dist * 2.5)
            v += np.clip(desired - v, -400 * dt, 400 * dt)
            p = p + v * dt
            self.ld_P.append(p.copy())
            self.ld_L.append(lp.copy())

    def draw_leader(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["ld_in"], "第一次写：跟着领头鱼？")
        i = int(np.clip((t - self.ld_t0) * FPS, 0, len(self.ld_P) - 1))
        P, L = self.ld_P[i], self.ld_L[i]
        P0 = self.ld_P[max(0, i - 3)]
        cake = t >= k["cake"]
        water(ctx, 640, 560, 560, 330)
        for j, ((x, y), (x0, y0)) in enumerate(zip(P, P0)):
            ang = math.atan2(y - y0, x - x0) if math.hypot(x - x0, y - y0) > 0.5 else 0.0
            fish(ctx, x, y, ang, 36, col=FISH_COLS[j % 4], mood="dizzy" if cake else "calm", t=t, phase=j)
        lx, ly = L
        fish(ctx, lx, ly, 0.0 if t < k["turn"] else math.pi, 46, col=(240, 170, 60), mood="happy", t=t)
        crown(ctx, lx, ly - 40, 26, alpha=ease_out((t - k["crown"]) / 0.4))
        if t >= k["crown"]:
            for j, (x, y) in enumerate(P):
                if j % 3 == 0:
                    stroke(ctx, [(x, y), (lx, ly)], 1, GREY, 2, alpha=0.35 * ease_out((t - k["crown"] - 0.5) / 0.5),
                           dash=[6, 8])
        if cake:
            draw_text(ctx, "鱼饼！", "hand", 72, RED, lx, ly - 140, scale=pop(t - k["cake"]), rot=-0.06, stroke=7)
            dizzy_stars(ctx, lx, ly - 70, 70, t, alpha=ease_out((t - k["cake"]) / 0.3))
        if t >= k["pike0"]:
            u = clamp01((t - k["pike0"]) / 4.0)
            px = 1300 - 700 * ease_io(u)
            fish(ctx, px, 360, math.pi, 80, col=PIKE, mood="smug", t=t)
            if t >= k["nododge"]:
                draw_text(ctx, "也不躲…", "hand", 48, GREY, px + 40, 225, alpha=ease_out((t - k["nododge"]) / 0.4))
        if t >= k["global"]:
            pill(ctx, 1170, 820, "全局规则：眼里只有领头鱼", RED, pop(t - k["global"]), size=42)
        if t >= k["only"]:
            draw_text(ctx, "看不见身边的同伴", "hand", 42, INK, 1170, 910, alpha=ease_out((t - k["only"]) / 0.4))

    # ----- 5.3 / 5.4 the three rules, then the steering force -----
    CENTER = (520, 560)
    NEIGH = [((420, 470), 0.3), ((470, 640), 0.5), ((640, 480), 0.1), ((690, 650), 0.4), ((580, 720), 0.6),
             ((360, 580), 0.2)]

    def _rule_vectors(self):
        cx, cy = self.CENTER
        v = (math.cos(-0.4), math.sin(-0.4))
        sep = [0.0, 0.0]
        for (x, y), _ in self.NEIGH:
            dx, dy = cx - x, cy - y
            d2 = dx * dx + dy * dy
            sep[0] += dx / d2
            sep[1] += dy / d2
        ali = [sum(math.cos(a) for _, a in self.NEIGH) / 6 - v[0], sum(math.sin(a) for _, a in self.NEIGH) / 6 - v[1]]
        coh = [sum(x for (x, _), _ in self.NEIGH) / 6 - cx, sum(y for (_, y), _ in self.NEIGH) / 6 - cy]
        return v, sep, ali, coh

    def _plan_steer(self):
        k = self.k
        t0, t1 = self.tl.start["b2_steer"] - 1.5, self.tl.start["g1_slow"]
        dt = 1 / FPS
        speed, fmax = 220.0, 420.0
        targets = [(1280, 420), (830, 300), (1280, 260), (830, 420)]
        pa, pb = np.array([900.0, 340.0]), np.array([900.0, 720.0])
        va, vb = np.array([speed, 0.0]), np.array([speed, 0.0])
        self.sa, self.sb, self.sva, self.svb = [], [], [], []
        self.steer_t0 = t0
        for f in range(int((t1 - t0) * FPS) + 2):
            t = t0 + f * dt
            tg = np.array(targets[int((t - t0) / 2.2) % 4], float)
            ta, tb = tg, tg + np.array([0.0, 380.0])
            da = ta - pa
            va = da / (np.linalg.norm(da) + 1e-6) * speed
            pa = pa + va * dt
            db = tb - pb
            desired = db / (np.linalg.norm(db) + 1e-6) * speed
            st = desired - vb
            sn = np.linalg.norm(st)
            if sn > fmax * dt:
                st = st / sn * fmax * dt
            vb = vb + st
            vb = vb / (np.linalg.norm(vb) + 1e-6) * speed
            pb = pb + vb * dt
            self.sa.append(pa.copy())
            self.sb.append(pb.copy())
            self.sva.append(va.copy())
            self.svb.append(vb.copy())

    def draw_rules(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["ru_in"], "Boids：三条规则")
        if t >= k["year"]:
            pill(ctx, 1360, 112, "1987 · Reynolds · SIGGRAPH", INK, pop(t - k["year"]), size=30)
        fade = 1 - ease_out((t - k["st_in"] + 0.3) / 0.6)
        if fade > 0:
            ctx.push_group()
            self._rules_body(ctx, t)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(fade)
        if t >= k["st_in"] - 0.3:
            ctx.push_group()
            self._steer_body(ctx, t)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(ease_out((t - k["st_in"] + 0.3) / 0.6))

    def _rules_body(self, ctx, t):
        k = self.k
        cx, cy = self.CENTER
        v, sep, ali, coh = self._rule_vectors()
        if t >= k["noleader"]:
            s = pop(t - k["noleader"])
            crown(ctx, 1000, 200, 24 * min(1.0, s))
            stroke(ctx, line_pts(965, 165, 1035, 215), min(1.0, s), RED, 6)
            draw_text(ctx, "不要领头鱼", "hand", 42, RED, 1180, 195, scale=s)
        ra = ease_out((t - k["radius"]) / 0.5)
        if ra > 0:
            ctx.new_path()
            ctx.arc(cx, cy, 250 * ra, 0, TAU)
            ctx.set_source_rgba(*rgb(PURPLE, 0.08))
            ctx.fill_preserve()
            ctx.set_source_rgba(*rgb(PURPLE, 0.8))
            ctx.set_line_width(4)
            ctx.set_dash([12, 9])
            ctx.stroke()
            ctx.set_dash([])
            draw_text(ctx, "感知范围", "hand", 38, PURPLE, cx, cy - 280, alpha=ra)
        for j, ((x, y), a) in enumerate(self.NEIGH):
            fish(ctx, x + 4 * math.sin(t * 1.5 + j), y + 4 * math.cos(t * 1.3 + j), a, 26, col=BLUE, t=t, phase=j)
        for x, y in [(200, 250), (900, 860), (180, 880), (960, 300)]:
            fish(ctx, x, y, 1.0, 22, col=GREY, t=t, alpha=0.6)
        fish(ctx, cx, cy, math.atan2(v[1], v[0]), 36, col=ORANGE, t=t, mood="happy" if t >= k["want"] else "calm")
        # the three pulls, scaled for display
        sc_sep, sc_ali, sc_coh = 9000.0, 150.0, 2.2
        rows = [
            ("sep", RED, (sep[0] * sc_sep, sep[1] * sc_sep), "分离",
             [("s = Σ (p − p", "mono", 42, RED), ("j", "mono", 26, RED, 11), (") / |p − p", "mono", 42, RED),
              ("j", "mono", 26, RED, 11), ("|²", "mono", 42, RED)]),
            ("ali", BLUE, (ali[0] * sc_ali, ali[1] * sc_ali), "对齐",
             [("a = 平均(v", "mono", 42, BLUE), ("j", "mono", 26, BLUE, 11), (") − v", "mono", 42, BLUE)]),
            ("coh", GREEN, (coh[0] * sc_coh, coh[1] * sc_coh), "聚合",
             [("c = 平均(p", "mono", 42, GREEN), ("j", "mono", 26, GREEN, 11), (") − p", "mono", 42, GREEN)]),
        ]
        total = [0.0, 0.0]
        wts = (1.0, 1.0, 1.0)
        for i, (key, col, (vx, vy), name, segs) in enumerate(rows):
            total[0] += wts[i] * vx
            total[1] += wts[i] * vy
            if t < k[key]:
                continue
            a = ease_out((t - k[key]) / 0.5)
            arrow(ctx, cx, cy, cx + vx, cy + vy, a, col, 7, seed=20 + i, head=20)
            y = 285 + i * 140
            pill(ctx, 940, y, name, col, pop(t - k[key]), size=44)
            rich(ctx, segs, 1030, y, anchor="l", alpha=a)
        if t >= k["sq"]:
            draw_text(ctx, "越近推得越狠", "hand", 34, RED, 520, 885, alpha=ease_out((t - k["sq"]) / 0.4))
        if t >= k["wsum"]:
            a = ease_out((t - k["wsum"]) / 0.6)
            arrow(ctx, cx, cy, cx + total[0], cy + total[1], a, ORANGE, 11, seed=31, head=28)
            fill_round_rect(ctx, 880, 655, 640, 92, 18, (253, 240, 228), a)
            rich(ctx, [("期望 = w", "mono", 42, ORANGE), ("1", "mono", 26, ORANGE, 11), ("·s + w", "mono", 42, ORANGE),
                       ("2", "mono", 26, ORANGE, 11), ("·a + w", "mono", 42, ORANGE), ("3", "mono", 26, ORANGE, 11),
                       ("·c", "mono", 42, ORANGE)], 1200, 701, alpha=a)
        if t >= k["want"]:
            draw_text(ctx, "这条鱼想去的方向", "hand", 40, ORANGE, 1200, 810, alpha=ease_out((t - k["want"]) / 0.4))

    def _steer_body(self, ctx, t):
        k = self.k
        i = int(np.clip((t - self.steer_t0) * FPS, 0, len(self.sa) - 1))
        for lane, (P, Vv, y, title, col) in enumerate([
            (self.sa, self.sva, 215, "直接把速度换成期望方向", RED),
            (self.sb, self.svb, 600, "转向力封顶，每帧掰一点", GREEN),
        ]):
            if lane == 1 and t < k["force"]:
                continue
            la = 1.0 if lane == 0 else ease_out((t - k["force"]) / 0.5)
            fill_round_rect(ctx, 730, y - 30, 730, 330, 24, WATER, la)
            draw_text(ctx, title, "hand", 40, col, 1095, y + 10, alpha=la)
            trail = [tuple(P[max(0, i - j * 2)]) for j in range(30)]
            stroke(ctx, trail, 1, col, 4, alpha=0.5 * la)
            vx, vy = Vv[i]
            twitch = lane == 0 and t >= k["twitch"]
            fish(ctx, *P[i], math.atan2(vy, vx), 34, col=ORANGE, t=t, alpha=la,
                 mood="dizzy" if twitch and (t * 2) % 2 < 1 else ("happy" if lane == 1 and t >= k["arc"] else "calm"))
            if lane == 0 and t >= k["spin"]:
                sweat(ctx, P[i][0] + 40, P[i][1] - 70, 30, ease_out((t - k["spin"]) / 0.3))
        if t >= k["force"]:
            a = ease_out((t - k["force"]) / 0.5)
            fill_round_rect(ctx, 90, 260, 610, 90, 18, (238, 248, 240), a)
            draw_text(ctx, "转向力 = 期望速度 − 当前速度", "hand", 36, GREEN, 395, 305, alpha=a)
        if t >= k["cap"]:
            rich(ctx, [("|转向力| ≤ F", "mono", 46, INK), ("max", "mono", 28, INK, 12)], 395, 425,
                 scale=pop(t - k["cap"]))
        if t >= k["bit"]:
            draw_text(ctx, "每帧只掰过去一点点", "hand", 40, INK, 395, 545, alpha=ease_out((t - k["bit"]) / 0.4))
        if t >= k["arc"]:
            pill(ctx, 395, 685, "转弯有弧度，也有惯性", GREEN, pop(t - k["arc"]), size=42)
            sticker(ctx, 660, 600, 26, "heart", pop(t - k["arc"] - 0.3), col=(232, 110, 150))

    # ----- 5.5 / 5.6 three thousand fish, then the spatial grid -----
    GRID = (180, 250, 95)

    def draw_grid(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["gs_in"], "鱼一多就卡")
        x0, y0, cs = self.GRID
        cols, rows = 9, 7
        fill_round_rect(ctx, x0 - 10, y0 - 10, cols * cs + 20, rows * cs + 20, 20, WATER)
        slow = k["slide"] <= t < k["linear"]
        step = 3.0 if slow else None
        i = int(np.clip(((math.floor((t - self.grid_t0) * 3) / 3) if slow else (t - self.grid_t0)) * FPS, 0,
                        len(self.grid_P) - 1))
        P, V = self.grid_P[i], self.grid_V[i]
        # all pairs among a subset
        if k["pair"] <= t < k["grid"]:
            a = ease_out((t - k["pair"]) / 0.6) * (1 - ease_out((t - k["grid"] + 0.4) / 0.4))
            sub = P[:30]
            ctx.set_source_rgba(*rgb(GREY, 0.25 * a))
            ctx.set_line_width(1.5)
            for p_ in range(30):
                for q in range(p_ + 1, 30):
                    ctx.move_to(*sub[p_])
                    ctx.line_to(*sub[q])
            ctx.stroke()
        # the grid itself
        ga = ease_out((t - k["grid"]) / 0.6)
        hi = None
        if ga > 0:
            ctx.set_source_rgba(*rgb(PURPLE, 0.5 * ga))
            ctx.set_line_width(2.5)
            for c_ in range(cols + 1):
                ctx.move_to(x0 + c_ * cs, y0)
                ctx.line_to(x0 + c_ * cs, y0 + rows * cs)
            for r_ in range(rows + 1):
                ctx.move_to(x0, y0 + r_ * cs)
                ctx.line_to(x0 + cols * cs, y0 + r_ * cs)
            ctx.stroke()
            cell = lambda p: (int((p[0] - x0) // cs), int((p[1] - y0) // cs))
            if t >= k["nine"]:
                hc = cell(P[0])
                hi = hc
                na = ease_out((t - k["nine"]) / 0.5)
                for c_ in range(cols):
                    for r_ in range(rows):
                        inside = abs(c_ - hc[0]) <= 1 and abs(r_ - hc[1]) <= 1
                        fill_round_rect(ctx, x0 + c_ * cs + 3, y0 + r_ * cs + 3, cs - 6, cs - 6, 8,
                                        (255, 236, 160) if inside else (200, 200, 208), (0.55 if inside else 0.35) * na)
            if t >= k["register"]:
                counts = {}
                for p in P:
                    counts[cell(p)] = counts.get(cell(p), 0) + 1
                ra = ease_out((t - k["register"]) / 0.5)
                for (c_, r_), n in counts.items():
                    if 0 <= c_ < cols and 0 <= r_ < rows:
                        draw_text(ctx, str(n), "mono", 28, PURPLE, x0 + c_ * cs + 16, y0 + r_ * cs + 18, alpha=ra)
            if t >= k["cell"]:
                ca = ease_out((t - k["cell"]) / 0.4)
                stroke(ctx, [(x0, y0 - 28), (x0 + cs, y0 - 28)], 1, PURPLE, 4, alpha=ca)
                draw_text(ctx, "边长 = 感知半径", "hand", 34, PURPLE, x0 + cs + 25, y0 - 30, anchor="lm", alpha=ca)
        for j in range(P.shape[0]):
            x, y = P[j]
            vx, vy = V[j]
            mood = "sad" if slow else "calm"
            if j == 0 and hi is not None:
                fish(ctx, x, y, math.atan2(vy, vx), 26, col=RED, mood="happy", t=t)
                continue
            fish(ctx, x, y, math.atan2(vy, vx), 16, col=FISH_COLS[j % 4], mood=mood, t=t, phase=j)
        # right column: counts, fps, big O
        xr = 1290
        if t >= k["k3000"]:
            pill(ctx, xr, 245, "鱼 × 3000", INK, pop(t - k["k3000"]), size=48)
        if t >= k["slide"]:
            fps = 4 if slow else 60
            col = RED if slow else GREEN
            draw_text(ctx, f"{fps} 帧/秒", "hand", 60, col, xr, 375, scale=pop(t - (k["slide"] if slow else k["full"])),
                      stroke=6)
            draw_text(ctx, "示意", "hand", 30, GREY, xr + 208, 375)
        if t >= k["ninem"] and t < k["grid"]:
            rich(ctx, [("3000 × 3000 ≈ 900 万", "mono", 42, INK)], xr, 490, scale=pop(t - k["ninem"]))
            draw_text(ctx, "次距离检测 / 帧", "hand", 36, GREY, xr, 593, alpha=ease_out((t - k["ninem"]) / 0.4))
        if t >= k["n2"]:
            big = t < k["linear"]
            txt = "O(n²)" if big else "≈ O(n)"
            draw_text(ctx, txt, "mono", 72, RED if big else GREEN, xr, 758,
                      scale=pop(t - (k["n2"] if big else k["linear"])), stroke=6)
        if k["four"] <= t < k["grid"]:
            draw_text(ctx, "鱼 × 2 → 计算 × 4", "hand", 42, RED, xr, 927, scale=pop(t - k["four"]))
        if t >= k["nine"]:
            pill(ctx, xr, 480 if t >= k["grid"] else 820, "只查九宫格", ORANGE, pop(t - k["nine"]), size=44)
        if t >= k["far"]:
            draw_text(ctx, "远处的鱼：看都不看", "hand", 38, GREY, xr, 585, alpha=ease_out((t - k["far"]) / 0.4))
        if t >= k["unless"]:
            s = pop(t - k["unless"])
            fill_round_rect(ctx, xr - 240, 860, 480, 140, 16, (255, 246, 200), min(1.0, s))
            ya, yb = stack(895, [34, 34], 0.85)
            draw_text(ctx, "前提：鱼没有全挤进", "hand", 34, INK, xr, ya, scale=s)
            draw_text(ctx, "同一个格子", "hand", 34, INK, xr, yb, scale=s)

    # ----- 5.7 back in the world: a pike, one extra rule, emergence -----
    def draw_pike(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0)
        self.veil(ctx, 0.8)
        water(ctx, 700, 600, 600, 300)
        s = t - self.pike_t0
        i = self._school(ctx, self.pk_P, self.pk_V, t, self.pike_t0, size=20)
        px, py = self.pike_path(s)
        miss = t >= k["merge"] + 1.0
        if -200 < px < 1500:
            fish(ctx, px, py, 0.0, 90, col=PIKE, mood="sad" if miss else "smug", t=t)
        if t >= k["rule"]:
            s_ = pop(t - k["rule"])
            fill_round_rect(ctx, 260, 170, 820, 80, 16, (40, 44, 60), 0.92 * min(1.0, s_))
            draw_text(ctx, "if 看到捕食者:  往反方向逃", "code", 40, (255, 255, 255), 670, 210, scale=s_)
        if t >= k["split"] and t < k["nobody"]:
            draw_text(ctx, "劈成两股", "hand", 50, PURPLE, 960, 900, scale=pop(t - k["split"]), stroke=5)
        if t >= k["merge"] and t < k["nobody"]:
            draw_text(ctx, "又合拢", "hand", 50, PURPLE, 520, 900, scale=pop(t - k["merge"]), stroke=5)
        if t >= k["nobody"]:
            draw_text(ctx, "代码里从来没写过「分两股再合拢」", "hand", 42, INK, 700, 900,
                      alpha=ease_out((t - k["nobody"]) / 0.5))
        if t >= k["emerge"]:
            s_ = pop(t - k["emerge"])
            draw_text(ctx, "涌现", "hand", 110, PURPLE, 1180, 285, scale=s_, rot=-0.05, stroke=9)
            sparkles(ctx, 1180, 285, 120, t - k["emerge"], alpha=min(1.0, s_), n=5)
        if t >= k["bat"]:
            pill(ctx, 1125, 490, "1992《蝙蝠侠归来》蝙蝠群 · 企鹅大军", INK, pop(t - k["bat"]), size=38)


if __name__ == "__main__":
    run(Ep05, "ep05")
