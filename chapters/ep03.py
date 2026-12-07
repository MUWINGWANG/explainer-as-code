"""Episode 3 · category 2, rhythm and constraints (example: the caterpillar).

Cold open and recap of episode 2 -> what the category is -> one sine for every segment hops like a plank -> a phase
lag per segment makes a travelling wave -> springs between segments: soft noodle, stiff blow-up, and the stability
line ω₀·Δt < 2 -> Verlet from two Taylor expansions -> distance constraints (a real position-based chain) ->
antennae on springs as secondary motion -> recap -> teaser for category 3 and the end card.

Usage:
  .venv/bin/python chapters/ep03.py --stills 5,40,80
  .venv/bin/python chapters/ep03.py --out build/ep03/ep03.mp4
"""

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chapters.kit import KitPart
from pipeline.render.cute import LEAF, LEAF_DARK
from pipeline.render.pix import caterpillar, dizzy_stars, leaf, question, sparkles, speed_lines, sticker, sweat
from pipeline.render.engine import (
    BLUE, FPS, GREEN, GREY, INK, ORANGE, RED, Chapter, arrow, card, clamp01, draw_image, draw_text, ease_io,
    ease_out, fill_round_rect, line_pts, pill, pill_size, pop, rgb, rich, run, sprite, stack, stroke, text_size,
)
from pipeline.render.series import PAGE_TITLE_Y, category_tag, page_title
from pipeline.render.world import draw_cursor

TAU = 2 * math.pi
W_CRAWL, K_CRAWL, A_CRAWL = TAU * 0.8, 0.8, 44.0


def crawl_pts(hx, y, n, spacing, phase, k, amp, scroll=0.0):
    """Segments from tail to head on a flat ground; each one lifts by amp·max(0, sin(phase − k·i))."""
    pts = []
    for i in range(n):
        lift = amp * max(0.0, math.sin(phase - k * i))
        squeeze = 0.18 * spacing * max(0.0, math.sin(phase - k * i))
        pts.append((hx - (n - 1 - i) * spacing + squeeze, y - lift))
    return pts


def spring_line(ctx, a, b, coils=6, amp=10, col=BLUE, width=4, alpha=1.0):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / d, dx / d
    pts = [a]
    for i in range(1, coils * 2):
        s = i / (coils * 2)
        o = amp if i % 2 else -amp
        pts.append((a[0] + dx * s + nx * o, a[1] + dy * s + ny * o))
    pts.append(b)
    stroke(ctx, pts, 1, col, width, alpha=alpha)


def slider(ctx, x0, x1, y, p, col):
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


class Ep03(KitPart, Chapter):
    SCENES = {**KitPart.KIT_SCENES, "wave": "draw_wave", "stiff": "draw_stiff", "verlet": "draw_verlet",
              "tune": "draw_tune"}
    SCENE_CAM = {}
    TAIL = 4.2
    FADE_OUT = 0.9

    def setup(self):
        tl, c = self.tl, self.cue
        self.SCENE_CAM = {}
        self.k = k = {
            # kit: cold open, definition, recap, teaser
            "last": c("e3_open", "上一期"), "rl1": c("e3_open", "弹簧手感"), "rl2": c("e3_open", "先更新速度"),
            "rl3": c("e3_open", "风用柏林噪声"), "hero": c("e3_open", "那如果一个角色"),
            "num": c("e3_def", "第二类"), "cat": c("e3_def", "节奏与约束"), "same": c("e3_def", "鱼摆尾巴"),
            "s1": c("e3_def", "鱼摆尾巴"), "s2": c("e3_def", "蛇在地上游"), "s3": c("e3_def", "小鸟扇翅膀"),
            "s4": c("e3_def", "呼吸起伏"), "s5": c("e3_def", "辫子和披风"), "example": c("e3_def", "今天挑的例子"),
            "rhythm": c("e3_def", "一半是节奏"), "rhythm2": c("e3_def", "身体按固定的节拍"),
            "cons": c("e3_def", "另一半是约束"), "cons2": c("e3_def", "节和节之间得互相拉住"),
            "three": c("r1_recap", "记住三件事"), "r1": c("r1_recap", "第一"), "r1b": c("r1_recap", "原地上下就拼成"),
            "r2": c("r1_recap", "第二，"), "r2b": c("r1_recap", "改用 Verlet"), "r3": c("r1_recap", "第三，"),
            "r3b": c("r1_recap", "再挂一点弹簧余波"), "ex": c("r1_recap", "毛毛虫只是一个例子"),
            "ex1": c("r1_recap", "蛇"), "ex2": c("r1_recap", "鱼尾巴"), "ex3": c("r1_recap", "辫子"),
            "sameset": c("r1_recap", "用的还是这一套"),
            "pre": c("n1_next", "它们不在乎终点在哪"), "up": c("n1_next", "下一期讲第三类"),
            "nextcat": c("n1_next", "目标驱动"), "bye": c("n1_next", "我们下期见"),
            # wave
            "wv_in": tl.start["w1_same"], "sine": c("w1_same", "正弦函数"), "amp": c("w1_same", "A 管拱得多高"),
            "omega": c("w1_same", "管多快拱一次"), "same8": c("w1_same", "原封不动"),
            "plank": c("w1_same", "齐刷刷"), "noway": c("w1_same", "一步都没往前走"), "confused": c("w1_same", "挺懵的"),
            "ph_in": tl.start["w2_phase"], "phase": c("w2_phase", "错开一点相位"), "count": c("w2_phase", "从尾巴数起"),
            "minus": c("w2_phase", "减去一个 k 乘 i"), "late": c("w2_phase", "晚了一点点"),
            "wave": c("w2_phase", "从尾巴走向脑袋的波"), "grip": c("w2_phase", "贴着叶子的那几节"),
            "speed": c("w2_phase", "除以 k 节每秒"), "faster": c("w2_phase", "加大 ω"), "relax": c("w2_phase", "把 k 调小"),
            # stiff
            "st_in": tl.start["s1_spring"], "drag": c("s1_spring", "头一拐弯"), "springs": c("s1_spring", "弹簧把它们串起来"),
            "soft": c("s1_spring", "弹簧一软"), "noodle": c("s1_spring", "面条"), "kbig": c("s1_spring", "把 k 调大"),
            "shake": c("s1_spring", "抖着抖着"), "boom": c("s1_spring", "弹飞了"),
            "why": tl.start["s2_why"], "w0": c("s2_why", "固有频率吗"), "kup": c("s2_why", "k 越大"),
            "cond": c("s2_why", "稳定条件"), "fps": c("s2_why", "一秒算六十帧"), "need_k": c("s2_why", "k 就得很大"),
            "cross": c("s2_why", "越过这条线"), "blow": c("s2_why", "最后炸掉"), "both": c("s2_why", "软了像面条"),
            "neither": c("s2_why", "两头都不讨好"),
            # verlet
            "vl_in": tl.start["v1_verlet"], "move": c("v1_verlet", "直接动手挪位置"), "trouble": c("v1_verlet", "硬挪位置"),
            "verlet": c("v1_verlet", "请出 Verlet"), "taylor": c("v1_verlet", "泰勒展开"),
            "add": c("v1_verlet", "两式一加"), "cancel": c("v1_verlet", "正好抵消"), "left": c("v1_verlet", "剩下的是"),
            "novel": c("v1_verlet", "根本没有速度"), "hide": c("v1_verlet", "速度就藏在"),
            "ds_in": tl.start["v2_dist"], "stretch": c("v2_dist", "被拉长成 d"), "push": c("v2_dist", "各推回一半"),
            "self": c("v2_dist", "速度就自己跟着对了"), "iters": c("v2_dist", "三五遍"), "more": c("v2_dist", "捋得越多"),
            "ground": c("v2_dist", "钻进叶子里的点"), "hitman": c("v2_dist", "2000 年"), "pbd": c("v2_dist", "基于位置的动力学"),
            "cost": c("v2_dist", "小代价"), "soft_ok": c("v2_dist", "正合适"),
            # tune
            "tu_in": tl.start["t1_tune"], "ant": c("t1_tune", "两根触角"), "brake": c("t1_tune", "刹住车"),
            "swing": c("t1_tune", "多甩两下"), "secondary": c("t1_tune", "次级运动"), "alive": c("t1_tune", "活蹦乱跳"),
        }
        self.kit = dict(
            ep=3, num="第二类", cat="节奏与约束", tag="② 节奏与约束", col=GREEN, fill=(238, 248, 240), example="毛毛虫",
            recap_last=[("弹簧 + 两个旋钮", BLUE), ("先更新速度，再更新位置", ORANGE), ("柏林噪声造风", GREEN)],
            def_same=["鱼摆尾", "蛇游动", "鸟扇翅膀", "呼吸起伏", "辫子披风"],
            recap=[("节拍用正弦，每节错开一点相位", "原地上下，拼成往前走的行波"),
                   ("节和节之间用 Verlet + 距离约束", "直接挪位置，速度自己跟上，别用硬弹簧"),
                   ("节奏 + 约束 + 一点余波", "触角挂根小弹簧，角色就活了")],
            recap_more=["蛇", "鱼尾巴", "辫子"],
            next_num="第三类", next_cat="③ 目标驱动", next_col=ORANGE, next_example="变色龙",
            next_pre="它们都不在乎终点在哪",
        )
        self.spr = {n: sprite(n) for n in ["chameleon", "fly", "mushroom"]}
        self.setup_kit()
        self._sim_chain()
        self._sim_antennae()

        ev = self.events
        for key in ["sine", "phase", "minus", "w0", "cond", "fps", "verlet", "left", "stretch", "secondary"]:
            ev.append((k[key], "pen", 0.3))
        for key in ["rhythm", "cons", "count", "faster", "relax", "springs", "hitman", "pbd", "cost"]:
            ev.append((k[key], "pop", 0.4))
        ev += [(k["plank"], "boing", 0.35), (k["plank"] + 0.9, "boing", 0.3), (k["confused"], "pop", 0.35),
               (k["wave"], "ding", 0.4), (k["speed"], "pen", 0.3), (k["noodle"], "boing", 0.3),
               (k["kbig"], "tick", 0.35), (k["shake"], "boing", 0.3), (k["boom"], "boing", 0.6),
               (k["boom"] + 0.15, "pop", 0.5), (k["cross"], "boing", 0.4), (k["blow"], "pop", 0.45),
               (k["cancel"], "whoosh_s", 0.4), (k["hide"], "ding", 0.4), (k["push"], "tick", 0.4),
               (k["iters"], "tick", 0.35), (k["more"], "tick", 0.35), (k["ground"], "pop", 0.4),
               (k["soft_ok"], "ding", 0.35), (k["ant"], "boing", 0.3), (k["brake"], "boing", 0.45),
               (k["alive"], "ding", 0.45)]
        for j in range(8):
            ev.append((k["count"] + 0.12 * j, "tick", 0.25))

        self.SCENE_CAM.update({
            "wave": self.fit(110, 30, 1510, 960),
            "stiff": self.fit(110, 30, 1510, 960),
            "verlet": self.fit(110, 60, 1510, 540),
        })

    def schedule(self):
        k = self.k
        return sorted(self.schedule_kit() + [
            (k["wv_in"] + 0.2, "front"), (k["sine"], "point"), (k["same8"], "look"), (k["plank"], "surprised"),
            (k["confused"], "think"),
            (k["ph_in"], "front"), (k["phase"], "point"), (k["count"], "look"), (k["wave"], "happy"),
            (k["speed"], "point"), (k["faster"], "look"),
            (k["st_in"] + 0.2, "front"), (k["drag"], "look"), (k["noodle"], "think"), (k["kbig"], "point"),
            (k["boom"], "surprised"),
            (k["why"], "think"), (k["w0"], "point"), (k["cond"], "look"), (k["fps"], "point"), (k["blow"], "surprised"),
            (k["both"] + 0.6, "front"),
            (k["vl_in"] + 0.2, "front"), (k["trouble"], "think"), (k["verlet"], "point"), (k["taylor"], "look"),
            (k["cancel"], "surprised"), (k["left"], "point"), (k["hide"], "happy"),
            (k["ds_in"], "front"), (k["stretch"], "look"), (k["push"], "point"), (k["iters"], "look"),
            (k["hitman"], "point"), (k["cost"], "think"), (k["soft_ok"], "happy"),
            (k["tu_in"] + 0.2, "look"), (k["brake"], "surprised"), (k["secondary"], "point"), (k["alive"], "happy"),
        ], key=lambda p: p[0])

    def draw_overlay(self, ctx, t):
        k = self.k
        a = ease_out((t - k["cat"] - 0.6) / 0.5) * (1 - ease_out((t - k["up"]) / 0.4))
        category_tag(ctx, a, "② 节奏与约束", "例子：毛毛虫", GREEN)

    # ----- simulations -----
    def _sim_chain(self):
        """A real Verlet chain with distance constraints; iterations per frame go 1 → 3 → 5, the leaf joins later."""
        k = self.k
        t0, t1 = self.tl.start["v2_dist"] - 1.5, self.tl.start["t1_tune"]
        n, rest, g = 9, 62.0, 900.0
        dt = 1 / FPS
        p = np.array([[900.0 + i * rest, 760.0] for i in range(n)])
        prev = p.copy()
        self.chain_t0 = t0
        self.chain, self.chain_stretch, self.chain_iters = [], [], []
        for f in range(int((t1 - t0) * FPS) + 2):
            t = t0 + f / FPS
            iters = 1 if t < k["iters"] else (3 if t < k["more"] else 6)
            u = max(0.0, t - k["stretch"] + 0.5)
            head = np.array([1130 + 230 * math.sin(0.9 * u), 690 + 70 * math.sin(1.7 * u)])
            vel = (p - prev) * 0.995
            prev = p.copy()
            p = p + vel
            p[:, 1] += g * dt * dt
            for _ in range(iters):
                p[-1] = head
                for i in range(n - 2, -1, -1):
                    d = p[i + 1] - p[i]
                    L = np.linalg.norm(d) + 1e-9
                    corr = (L - rest) / L * d
                    if i == n - 2:
                        p[i] += corr
                    else:
                        p[i] += 0.5 * corr
                        p[i + 1] -= 0.5 * corr
                if t >= k["ground"]:
                    p[:, 1] = np.minimum(p[:, 1], 872.0)
            p[-1] = head
            seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
            self.chain.append(p.copy())
            self.chain_stretch.append(float(seg.sum() / (rest * (n - 1)) - 1))
            self.chain_iters.append(iters)

    def _chain_at(self, t):
        i = int(np.clip((t - self.chain_t0) * FPS, 0, len(self.chain) - 1))
        return self.chain[i], self.chain_stretch[i], self.chain_iters[i]

    def _tune_head(self, t):
        k = self.k
        t0, tb, x0 = k["tu_in"] + 0.3, k["brake"], 560.0
        v = 420.0 / max(1.0, tb - t0)
        if t < t0:
            return x0, 0.0
        if t < tb:
            return x0 + v * (t - t0), v
        # a short brake: decelerate over 0.25 s
        d = min(t - tb, 0.25)
        x = x0 + v * (tb - t0) + v * d - 0.5 * (v / 0.25) * d * d
        return x, max(0.0, v - v / 0.25 * d)

    def _sim_antennae(self):
        """Antenna tips on a damped spring, kicked by the head's acceleration (the brake)."""
        t0, t1 = self.k["tu_in"] - 0.5, self.tl.start["r1_recap"]
        w, z = TAU * 1.6, 0.12
        o = ov = 0.0
        prev_v = 0.0
        sub = 6
        dt = 1 / FPS / sub
        self.ant_t0, self.ant = t0, []
        for f in range(int((t1 - t0) * FPS) + 2):
            for s in range(sub):
                t = t0 + (f * sub + s) * dt
                _, v = self._tune_head(t)
                acc = (v - prev_v) / dt
                prev_v = v
                ov += (-w * w * o - 2 * z * w * ov - 0.05 * acc) * dt
                o += ov * dt
            self.ant.append(o)

    def _ant_at(self, t):
        i = int(np.clip((t - self.ant_t0) * FPS, 0, len(self.ant) - 1))
        return float(self.ant[i])

    # ----- kit callbacks -----
    def hero_spot(self, ctx, t, a):
        leaf(ctx, 260, 760, -0.03, 1000, alpha=a, fat=0.5)
        ph = W_CRAWL * t
        pts = crawl_pts(980, 700, 7, 84, ph, K_CRAWL, 44)
        ctx.push_group()
        caterpillar(ctx, pts, r=46, mood="happy" if (t * 0.7) % 3 > 2.2 else "calm", look=(1, 0), t=t)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)
        sparkles(ctx, 1090, 540, 80, t, alpha=a * 0.9)

    def draw_def_body(self, ctx, t):
        k = self.k
        for key, key2, x, col, fill, title, sub, seed in [
            ("rhythm", "rhythm2", 170 - 10, GREEN, (238, 248, 240), "节奏", "按节拍自己发力", 41),
            ("cons", "cons2", 840, BLUE, (234, 241, 252), "约束", "各节互相拉住", 43),
        ]:
            if t < k[key]:
                continue
            s = pop(t - k[key])
            cy0, ch = 385, 220
            card(ctx, x, cy0, 620, ch, col, fill, s)
            yt, ys = stack(cy0 + 64, [62, 42])
            draw_text(ctx, title, "hand", 62, col, x + 44, yt, anchor="lm", scale=s)
            draw_text(ctx, sub, "hand", 42, INK, x + 44, ys, anchor="lm", scale=s, alpha=ease_out((t - k[key2]) / 0.5))
            tt = t - k[key]
            mid = cy0 + ch / 2
            if key == "rhythm":
                pts = [(x + 370 + j * 3.6, mid - 46 * math.sin(j * 0.13 - tt * 4)) for j in range(65)]
                stroke(ctx, pts, ease_out(tt / 0.6), col, 6)
            else:
                xs = [x + 400 + j * 82 for j in range(3)]
                y = mid + 6 * math.sin(tt * 3)
                stroke(ctx, [(xs[0], y), (xs[2], y)], ease_out(tt / 0.5), col, 5)
                for j, xx in enumerate(xs):
                    ctx.new_path()
                    ctx.arc(xx, y + 10 * math.sin(tt * 3 + j), 24, 0, TAU)
                    ctx.set_source_rgba(*rgb(LEAF))
                    ctx.fill_preserve()
                    ctx.set_source_rgba(*rgb(LEAF_DARK))
                    ctx.set_line_width(4)
                    ctx.stroke()

    def hero_define(self, ctx, t):
        te = t - self.k["example"]
        pts = crawl_pts(560, 900, 6, 50, W_CRAWL * t, K_CRAWL, 24)
        s = pop(te)
        ctx.save()
        ctx.translate(0, s.rise)
        ctx.push_group()
        caterpillar(ctx, pts, r=26, mood="happy", look=(1, 0), t=t)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(s.alpha)
        ctx.restore()

    def hero_recap(self, ctx, t, x, y):
        pts = crawl_pts(x + 40, y + 20, 4, 26, W_CRAWL * t, K_CRAWL, 12)
        caterpillar(ctx, pts, r=15, mood="happy", t=t)

    def next_critter(self, ctx, t, cx, cy):
        draw_image(ctx, self.spr["chameleon"], cx + 110, cy + 40, scale=1.9, nearest=True)
        fx, fy = cx - 170 + 50 * math.sin(t * 1.3), cy - 80 + 40 * math.sin(t * 2.1)
        draw_image(ctx, self.spr["fly"], fx, fy, scale=0.9, rot=0.2 * math.sin(t * 9), nearest=True)
        stroke(ctx, line_pts(cx + 20, cy - 30, fx + 30, fy + 10, 10), 1, ORANGE, 3, alpha=0.6, dash=[10, 10])

    # ----- 3.2 / 3.3 one sine for all segments, then a phase lag per segment -----
    def _k_now(self, t):
        return K_CRAWL * ease_io((t - self.k["phase"]) / 1.4)

    def draw_wave(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        page_title(ctx, t, k["wv_in"], "② 节奏与约束", GREEN, "例子：一条毛毛虫")
        kk = self._k_now(t)
        ph = W_CRAWL * (t - k["wv_in"])
        # the sine on a small chart: one dot per segment, all on top of each other until the phase lag spreads them
        if t >= k["sine"]:
            a = ease_out((t - k["sine"]) / 0.5)
            x0, x1, yc, A = 180, 760, 335, 80
            stroke(ctx, line_pts(x0, yc, x1, yc), a, GREY, 3)
            stroke(ctx, line_pts(x0, yc + A + 20, x0, yc - A - 30), a, GREY, 3)
            draw_text(ctx, "t", "mono", 40, GREY, x1 + 26, yc, alpha=a)
            pts = [(x0 + j * 6, yc - A * math.sin(TAU * j * 6 / 300)) for j in range((x1 - x0) // 6 + 1)]
            stroke(ctx, pts, ease_out((t - k["sine"]) / 0.9), GREEN, 5)
            if t >= k["amp"]:
                aa = ease_out((t - k["amp"]) / 0.4)
                arrow(ctx, x0 + 75, yc, x0 + 75, yc - A + 4, aa, ORANGE, 4, seed=3, head=14)
                draw_text(ctx, "A", "mono", 46, ORANGE, x0 + 105, yc - A / 2, alpha=aa)
            if t >= k["omega"]:
                aa = ease_out((t - k["omega"]) / 0.4)
                stroke(ctx, line_pts(x0, yc + A + 34, x0 + 300, yc + A + 34), aa, BLUE, 4)
                draw_text(ctx, "一个周期", "hand", 36, BLUE, x0 + 150, yc + A + 74, alpha=aa)
            for i in range(8):
                u = (ph - kk * i) % TAU
                dx = x0 + 300 * u / TAU
                ctx.new_path()
                ctx.arc(dx, yc - A * math.sin(u), 12, 0, TAU)
                ctx.set_source_rgba(*rgb(LEAF_DARK if i < 7 else ORANGE, a))
                ctx.fill()
        # the formula on the right
        if t >= k["sine"]:
            a = ease_out((t - k["sine"] - 0.3) / 0.5)
            if t < k["minus"]:
                rich(ctx, [("y = A·sin(", "mono", 60, INK), ("ω", "mono", 60, BLUE), ("t)", "mono", 60, INK)],
                     1150, 265, alpha=a)
            else:
                rich(ctx, [("y", "mono", 60, INK), ("i", "mono", 36, INK, 15), (" = A·sin(", "mono", 60, INK),
                           ("ω", "mono", 60, BLUE), ("t", "mono", 60, INK), (" − k·i", "mono", 60, ORANGE),
                           (")", "mono", 60, INK)], 1150, 265, scale=pop(t - k["minus"]))
                fill_round_rect(ctx, 1238, 295, 190, 10, 5, ORANGE, 0.6 * ease_out((t - k["minus"]) / 0.4))
        if t >= k["speed"]:
            s = pop(t - k["speed"])
            rich(ctx, [("波速 v = ", "hand", 52, INK), ("ω", "mono", 56, BLUE), (" / ", "mono", 56, INK),
                       ("k", "mono", 56, ORANGE)], 1150, 375, scale=s)
            draw_text(ctx, "单位：节 / 秒", "hand", 36, GREY, 1150, 468, alpha=ease_out((t - k["speed"] - 0.4) / 0.4))
        # the caterpillar on a scrolling leaf
        ground = 760
        moving = ease_out((t - k["phase"] - 0.8) / 1.0)
        scroll = 85 * moving * max(0.0, t - k["phase"] - 0.8)
        stroke(ctx, line_pts(160, ground + 36, 1440, ground + 36), 1, LEAF_DARK, 6)
        ctx.save()
        ctx.new_path()
        ctx.rectangle(160, ground + 30, 1280, 40)
        ctx.clip()
        for j in range(30):
            x = 160 + ((j * 60 - scroll) % 1320)
            stroke(ctx, [(x, ground + 46), (x - 14, ground + 58)], 1, LEAF_DARK, 4, alpha=0.6)
        ctx.restore()
        if t >= k["wv_in"]:
            pts = crawl_pts(1090, ground - 6, 8, 84, ph, kk if t >= k["phase"] else 0.0, A_CRAWL * 1.2)
            confused = k["confused"] <= t < k["phase"]
            mood = "wow" if k["plank"] <= t < k["confused"] else ("calm" if confused else "calm")
            if t >= k["wave"]:
                mood = "happy"
            caterpillar(ctx, pts, r=40, mood=mood, look=(1, 0), t=t)
            hx, hy = pts[-1]
            if confused:
                question(ctx, hx + 30, hy - 120, 72, ease_out((t - k["confused"]) / 0.3))
            if k["noway"] <= t < k["phase"]:
                draw_text(ctx, "原地蹦，没往前走", "hand", 44, RED, 760, 610, scale=pop(t - k["noway"]), stroke=5)
            if t >= k["count"]:
                for i, (x, _) in enumerate(pts):
                    draw_text(ctx, str(i), "mono", 38, GREY, x, ground + 100, alpha=ease_out((t - k["count"] - 0.12 * i) / 0.3))
                draw_text(ctx, "尾", "hand", 40, GREY, pts[0][0] - 70, ground + 100,
                          alpha=ease_out((t - k["count"]) / 0.3))
            if t >= k["wave"]:
                aa = ease_out((t - k["wave"]) / 0.5)
                arrow(ctx, pts[0][0], ground - 200, pts[-1][0], ground - 200, aa, ORANGE, 6, seed=8, head=22)
                draw_text(ctx, "波从尾巴走向头", "hand", 44, ORANGE, (pts[0][0] + pts[-1][0]) / 2, ground - 245,
                          alpha=aa, stroke=5)
            if t >= k["grip"]:
                draw_text(ctx, "拱起的往前挪，贴地的抓住不动", "hand", 40, INK, 760, ground + 170,
                          alpha=ease_out((t - k["grip"]) / 0.5))
        if t >= k["faster"]:
            pill(ctx, 1170, 565, "ω 调大 → 爬得急", BLUE, pop(t - k["faster"]), size=42)
        if t >= k["relax"]:
            pill(ctx, 1170, 655, "k 调小 → 更舒展", ORANGE, pop(t - k["relax"]), size=42)

    # ----- 3.4 / 3.5 springs between segments: noodle, blow-up, and why -----
    def _drag_head(self, t):
        u = max(0.0, t - self.k["drag"]) * 0.9
        return 520 + 230 * math.cos(u), 640 - 150 * math.sin(u)

    def draw_stiff(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        page_title(ctx, t, k["st_in"], "② 节奏与约束", GREEN, "约束：用弹簧串起来？")
        # k slider
        if t >= k["springs"]:
            a = ease_out((t - k["springs"]) / 0.4)
            ctx.push_group()
            draw_text(ctx, "k", "mono", 52, BLUE, 200, 240)
            p = 0.12 + 0.8 * ease_io((t - k["kbig"]) / 1.0)
            slider(ctx, 250, 690, 240, p, BLUE)
            draw_text(ctx, "软", "hand", 38, GREY, 250, 295)
            draw_text(ctx, "硬", "hand", 38, GREY, 690, 295)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(a)
        n, gap = 7, 70
        boom = t - k["boom"]
        if boom < 1.4:
            hx, hy = self._drag_head(t)
            stiff = ease_out((t - k["kbig"]) / 0.6)
            lag = 0.42 * (1 - stiff) + 0.11 * stiff
            pts = []
            for i in range(n):
                j = n - 1 - i
                x, y = self._drag_head(t - lag * j)
                if t < k["drag"]:
                    x, y = hx - gap * j, hy
                pts.append((x, y))
            if t >= k["shake"]:
                g = min(60.0, 3 * math.exp(2.6 * (t - k["shake"])))
                pts = [(x + g * math.sin(41 * t + i * 2.3), y + g * math.cos(37 * t + i * 1.7)) for i, (x, y) in enumerate(pts)]
            fly = ease_io(clamp01(boom / 1.2)) if boom > 0 else 0.0
            ctx.save()
            if fly > 0:
                cx, cy = pts[n // 2]
                ctx.translate(cx + 900 * fly, cy - 700 * fly)
                ctx.rotate(9 * fly)
                ctx.translate(-cx, -cy)
            if t >= k["springs"]:
                for a_, b_ in zip(pts[:-1], pts[1:]):
                    spring_line(ctx, a_, b_, alpha=ease_out((t - k["springs"]) / 0.4))
            mood = "sad" if k["noodle"] <= t < k["kbig"] else ("wow" if t >= k["shake"] else "calm")
            if fly > 0:
                mood = "dizzy"
            caterpillar(ctx, pts, r=30, mood=mood, look=(1, -0.3), t=t)
            ctx.restore()
            if t >= k["drag"] and boom < 0:
                draw_cursor(ctx, hx + 18, hy + 10, scale=2.2)
            if k["noodle"] <= t < k["kbig"] + 0.5:
                draw_text(ctx, "软 → 拽成面条", "hand", 48, ORANGE, 520, 880, scale=pop(t - k["noodle"]), stroke=5)
            if 0 <= boom < 1.4:
                speed_lines(ctx, 560, 520, -0.65, 4, 120, alpha=1 - boom / 1.4)
                draw_text(ctx, "弹飞了！", "hand", 72, RED, 720, 470, scale=pop(boom), rot=-0.08, stroke=7)
        else:
            # it drops back in, dizzy, and sits there while the reason is explained
            d = clamp01((boom - 1.4) / 0.7)
            y = 720 - 500 * (1 - d) ** 2 + 40 * math.sin(math.pi * d) * (1 - d)
            pts = [(330 + i * 62, y) for i in range(n)]
            caterpillar(ctx, pts, r=30, mood="dizzy", t=t)
            dizzy_stars(ctx, pts[-1][0], y - 75, 50, t, alpha=d)
            if t >= k["both"]:
                pill(ctx, 300, 880, "软了 → 面条", ORANGE, pop(t - k["both"]), size=44)
                pill(ctx, 640, 880, "硬了 → 爆炸", RED, pop(t - k["both"] - 0.6), size=44)
        if t < k["why"]:
            return
        # right column: the stability line
        x0 = 900
        a = ease_out((t - k["w0"]) / 0.5)
        if t >= k["w0"]:
            rich(ctx, [("ω", "mono", 60, BLUE), ("0", "mono", 36, BLUE, 15), (" = √( k / m )", "mono", 60, INK)],
                 1180, 225, alpha=a)
            sticker(ctx, 1420, 190, 24, "spark", pop(t - k["w0"] - 0.3), col=BLUE)
        _, y_k, y_c, y_s = stack(225, [60, 42, 56, 38])
        if t >= k["kup"]:
            draw_text(ctx, "k 越大，拉扯越快", "hand", 42, GREY, 1180, y_k, alpha=ease_out((t - k["kup"]) / 0.4))
        if t >= k["cond"]:
            s = pop(t - k["cond"])
            fill_round_rect(ctx, 960, y_c - 46, 440, 92, 20, (255, 226, 110), 0.55 * s.alpha)
            rich(ctx, [("ω", "mono", 56, BLUE), ("0", "mono", 34, BLUE, 15), (" · Δt  <  2", "mono", 56, INK)],
                 1180, y_c, scale=s)
            draw_text(ctx, "半隐式欧拉的稳定线", "hand", 38, GREY, 1180, y_s, alpha=ease_out((t - k["cond"] - 0.4) / 0.4))
            # number line of ω₀·Δt from 0 to 3
            lx0, lx1, ly = 950, 1430, 640
            stroke(ctx, line_pts(lx0, ly, lx1, ly), ease_out((t - k["cond"]) / 0.6), INK, 4)
            for v in range(4):
                x = lx0 + (lx1 - lx0) * v / 3
                stroke(ctx, [(x, ly - 12), (x, ly + 12)], 1, INK, 4, alpha=a)
                draw_text(ctx, str(v), "mono", 40, RED if v == 2 else INK, x, ly + 46, alpha=a)
            x2 = lx0 + (lx1 - lx0) * 2 / 3
            stroke(ctx, line_pts(x2, ly - 60, x2, ly + 20), 1, RED, 5, dash=[10, 8], alpha=a)
            fill_round_rect(ctx, x2, ly - 60, lx1 - x2, 50, 8, RED, 0.12 * a)
            draw_text(ctx, "炸", "hand", 38, RED, (x2 + lx1) / 2, ly - 35, alpha=a)
            v = 0.6 + 2.0 * ease_io((t - k["need_k"]) / 2.2)
            mx = lx0 + (lx1 - lx0) * v / 3
            hot = t >= k["cross"]
            ctx.new_path()
            ctx.arc(mx, ly, 18, 0, TAU)
            ctx.set_source_rgba(*rgb(RED if hot else GREEN))
            ctx.fill()
            if hot:
                sweat(ctx, mx + 22, ly - 70, 30, ease_out((t - k["cross"]) / 0.3))
        if t >= k["fps"]:
            s = pop(t - k["fps"])
            rich(ctx, [("Δt = 1/60 s  →  ", "mono", 46, INK), ("ω", "mono", 48, BLUE), ("0", "mono", 30, BLUE, 13),
                       (" < 120", "mono", 48, RED)], 1180, 775, scale=s)
        if t >= k["neither"]:
            draw_text(ctx, "两头都不讨好", "hand", 56, RED, 1180, 880, scale=pop(t - k["neither"]), rot=-0.03, stroke=6)

    # ----- 3.6 / 3.7 Verlet, then distance constraints on a real chain -----
    def draw_verlet(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        page_title(ctx, t, k["vl_in"], "② 节奏与约束", GREEN, "直接挪位置")
        if k["trouble"] <= t < k["taylor"] + 0.4:
            a = ease_out((t - k["trouble"]) / 0.4) * (1 - ease_out((t - k["taylor"]) / 0.4))
            pill(ctx, 800, 420, "挪了位置，速度没跟上 → 下一帧乱飞", RED, a, size=46)
            sweat(ctx, 1340, 350, 34, a)
        top = 1 - ease_out((t - k["stretch"] + 0.6) / 0.6)
        if top > 0:
            ctx.push_group()
            self._verlet_top(ctx, t)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(top)
        if t >= k["ds_in"] - 0.5:
            self._verlet_bottom(ctx, t)

    def _verlet_top(self, ctx, t):
        k = self.k
        if t >= k["verlet"]:
            pill(ctx, 1300, PAGE_TITLE_Y, "Verlet 积分", BLUE, pop(t - k["verlet"]), size=52)
        y1, y2, y3, x0, fs = 300, 400, 545, 170, 50
        rows = [("x(t+Δt) = x(t) ", "+ v·Δt", " + ½a·Δt² + …"), ("x(t−Δt) = x(t) ", "− v·Δt", " + ½a·Δt² − …")]
        for j, (pre, mid, post) in enumerate(rows):
            if t < k["taylor"] + 0.5 * j:
                continue
            y = (y1, y2)[j]
            a = ease_out((t - k["taylor"] - 0.5 * j) / 0.5)
            w0 = text_size(pre, "mono", fs)[0] - 10
            w1 = text_size(mid, "mono", fs)[0] - 10
            rich(ctx, [(pre, "mono", fs, INK), (mid, "mono", fs, ORANGE), (post, "mono", fs, INK)], x0, y, anchor="l",
                 alpha=a)
            if t >= k["cancel"]:
                stroke(ctx, line_pts(x0 + w0 - 4, y + 4, x0 + w0 + w1, y - 6), ease_out((t - k["cancel"]) / 0.35), RED, 7)
        if t >= k["add"]:
            stroke(ctx, line_pts(x0, 462, x0 + 820, 462), ease_out((t - k["add"]) / 0.5), INK, 4)
            draw_text(ctx, "两式相加", "hand", 40, GREY, x0 + 910, 462, alpha=ease_out((t - k["add"]) / 0.4))
        if t >= k["left"]:
            s = pop(t - k["left"])
            fill_round_rect(ctx, x0 - 20, y3 - 46, 940, 92, 20, (238, 248, 240), min(1.0, s))
            rich(ctx, [("x(t+Δt) = ", "mono", 56, INK), ("2x(t)", "mono", 56, GREEN), (" − ", "mono", 56, INK),
                       ("x(t−Δt)", "mono", 56, BLUE), (" + a·Δt²", "mono", 56, INK)], x0, y3, anchor="l", scale=1.0,
                 alpha=min(1.0, s))
        if t >= k["novel"]:
            pill(ctx, 1300, 400, "没有 v！", RED, pop(t - k["novel"]), size=50)
        if t >= k["hide"]:
            s = pop(t - k["hide"])
            pw = pill_size("速度 ≈ (现在 − 过去) / Δt", 44)[0]
            pill(ctx, x0 + 450, y3 + 130, "速度 ≈ (现在 − 过去) / Δt", GREEN, s, size=44)
            sticker(ctx, x0 + 450 + pw / 2 + 40, y3 + 130, 26, "heart", pop(t - k["hide"] - 0.3), col=(232, 110, 150))

    def _verlet_bottom(self, ctx, t):
        k = self.k
        # bottom left: two segments pushed back by half the error each
        a = ease_out((t - k["stretch"]) / 0.5)
        if a > 0:
            pull = ease_io((t - k["push"]) / 0.8)
            L, d = 280, 380
            cur = d - (d - L) * pull
            cx, y = 420, 430
            p1, p2 = cx - cur / 2, cx + cur / 2
            stroke(ctx, line_pts(p1, y, p2, y), a, LEAF_DARK, 6)
            for x, lab in [(p1, "p₁"), (p2, "p₂")]:
                ctx.new_path()
                ctx.arc(x, y, 28, 0, TAU)
                ctx.set_source_rgba(*rgb(LEAF, a))
                ctx.fill_preserve()
                ctx.set_source_rgba(*rgb(LEAF_DARK, a))
                ctx.set_line_width(4)
                ctx.stroke()
                draw_text(ctx, lab, "mono", 44, INK, x, y + 64, alpha=a)
            stroke(ctx, line_pts(cx - L / 2, 330, cx + L / 2, 330), a, BLUE, 4)
            for x in (cx - L / 2, cx + L / 2):
                stroke(ctx, [(x, 316), (x, 344)], 1, BLUE, 4, alpha=a)
            draw_text(ctx, "原长 L", "hand", 40, BLUE, cx, 280, alpha=a)
            draw_text(ctx, "现在 d", "hand", 40, RED, cx, 580, alpha=a * (1 - pull))
            if t >= k["push"]:
                aa = ease_out((t - k["push"]) / 0.3) * (1 - pull)
                arrow(ctx, p1 - 90, y - 50, p1 - 20, y - 50, aa, ORANGE, 5, seed=4, head=16)
                arrow(ctx, p2 + 90, y - 50, p2 + 20, y - 50, aa, ORANGE, 5, seed=5, head=16)
                rich(ctx, [("各推回 ", "hand", 44, ORANGE), ("(d − L) / 2", "mono", 46, ORANGE)], cx, 660,
                     alpha=ease_out((t - k["push"]) / 0.4))
        # bottom right: the real chain, iterations 1 → 3 → 6, then the leaf
        if t >= k["stretch"]:
            p, st, it = self._chain_at(t)
            ca = ease_out((t - k["stretch"]) / 0.5)
            if t >= k["ground"]:
                ga = ease_out((t - k["ground"]) / 0.4)
                leaf(ctx, 760, 925, 0.0, 740, alpha=ga, fat=0.22)
                draw_text(ctx, "叶面", "hand", 38, LEAF_DARK, 1440, 880, alpha=ga)
            ctx.push_group()
            for a_, b_ in zip(p[:-1], p[1:]):
                stroke(ctx, [tuple(a_), tuple(b_)], 1, LEAF_DARK, 4)
            pts = [tuple(q) for q in p]
            caterpillar(ctx, pts, r=22, mood="happy" if t >= k["soft_ok"] else "calm", look=(1, 0), t=t)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(ca)
            draw_cursor(ctx, pts[-1][0] + 14, pts[-1][1] + 6, scale=2.0)
            label = f"每帧捋 {it} 遍" if t >= k["iters"] else "每帧捋 1 遍"
            yl, ys, yc_ = stack(260, [66, 44, 40])
            pill(ctx, 1130, yl, label, BLUE, ca, size=44)
            col = RED if st > 0.06 else (ORANGE if st > 0.02 else GREEN)
            draw_text(ctx, f"拉长了 {max(0.0, st) * 100:.0f}%", "hand", 44, col, 1130, ys, alpha=ca)
        if t >= k["hitman"]:
            pill(ctx, 420, 780, "《杀手 代号 47》2000 · 角色倒地", INK, pop(t - k["hitman"]), size=40)
        if t >= k["pbd"]:
            pill(ctx, 420, 870, "后来 → 基于位置的动力学", BLUE, pop(t - k["pbd"]), size=40)
        if t >= k["cost"]:
            draw_text(ctx, "代价：悄悄吃掉一点能量，稍微软一点", "hand", 40, GREY, 1130, stack(260, [66, 44, 40])[2],
                      alpha=ease_out((t - k["cost"]) / 0.5))

    # ----- 3.8 back in the world: antennae on springs (secondary motion) -----
    def draw_tune(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t)
        self.veil(ctx, 0.8)
        leaf(ctx, 120, 780, -0.02, 1150, fat=0.5)
        hx, v = self._tune_head(t)
        moving = v > 1
        ph = W_CRAWL * t if moving else W_CRAWL * k["brake"]
        pts = crawl_pts(hx, 715, 7, 84, ph, K_CRAWL, 44 if moving else 0.0)
        o = self._ant_at(t)
        mood = "wow" if k["brake"] <= t < k["brake"] + 1.2 else ("happy" if t >= k["alive"] else "calm")
        caterpillar(ctx, pts, r=46, mood=mood, look=(1, 0), t=t, antenna_lag=(o * 120, -abs(o) * 25),
                    springy=ease_out((t - k["ant"]) / 0.4))
        hxx, hyy = pts[-1]
        if k["brake"] <= t < k["brake"] + 0.8:
            speed_lines(ctx, hxx - 140, hyy, 0.0, 3, 90, alpha=1 - (t - k["brake"]) / 0.8)
        if t >= k["secondary"]:
            s = pop(t - k["secondary"])
            card(ctx, 830, 200, 620, 220, GREEN, (238, 248, 240), s)
            yt, ys = stack(264, [62, 42])
            draw_text(ctx, "次级运动", "hand", 62, GREEN, 1140, yt, scale=s)
            draw_text(ctx, "主动作后面跟着的余波", "hand", 42, INK, 1140, ys, scale=s)
        if t >= k["alive"]:
            sparkles(ctx, hxx, hyy - 40, 110, t - k["alive"], alpha=ease_out((t - k["alive"]) / 0.3), n=5)


if __name__ == "__main__":
    run(Ep03, "ep03")
