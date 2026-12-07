"""Episode 6 · category 5, structural growth (example: the vine), and the series finale.

Cold open and recap of episode 5 -> what the category is -> pure dice rolls grow a tangle -> L-systems and parallel
rewriting -> the turtle and its stack of sticky notes -> cloned plants and stochastic rules -> popping generations
and growth by age -> recap -> the map beyond the five categories -> back to the opening world, "全集完！".

Usage:
  .venv/bin/python chapters/ep06.py --stills 5,40,80
  .venv/bin/python chapters/ep06.py --out build/ep06/ep06.mp4
"""

import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chapters.kit import KitPart
from pipeline.render.cute import face, flower, leaf, person, sparkles, sticker, turtle
from pipeline.render.engine import (
    BLUE, FPS, GREEN, GREY, INK, ORANGE, RED, Chapter, stack, arrow, card, clamp01, draw_image, draw_text, ease_io,
    ease_out, fill_round_rect, line_pts, pil_to_surface, pill, pop, rgb, rich, run, stroke, text_size,
)
from pipeline.render.series import category_tag, end_card, page_title
from pipeline.render.world import MOUTH, MUSHROOM_BASE, POND, WORLD_CAM

TAU = 2 * math.pi
PURPLE = (140, 90, 190)
VINE = (60, 140, 80)
STAKE = (170, 125, 80)
NOTE = (255, 232, 130)
RULE = "F[+F]F[-F]F"
ANG = 25.7


def expand(axiom, n, rules, rng=None):
    s = axiom
    for _ in range(n):
        out = []
        for ch in s:
            opts = rules.get(ch)
            if not opts:
                out.append(ch)
            elif len(opts) == 1:
                out.append(opts[0][1])
            else:
                r, acc = rng.random(), 0.0
                for p, rep in opts:
                    acc += p
                    if r <= acc:
                        out.append(rep)
                        break
                else:
                    out.append(opts[-1][1])
        s = "".join(out)
    return s


def walk(s, x, y, step, ang=ANG, heading=-90.0):
    """Turtle interpretation; returns segments (x0, y0, x1, y1, path depth, char index, branch level) and per-char
    turtle states (x, y, heading in degrees, stack depth) after reading each char."""
    st, segs, states = [], [], []
    h, cnt, lvl = heading, 0, 0
    for i, ch in enumerate(s):
        if ch == "F":
            r = math.radians(h)
            nx, ny = x + step * math.cos(r), y + step * math.sin(r)
            segs.append((x, y, nx, ny, cnt, i, lvl))
            x, y, cnt = nx, ny, cnt + 1
        elif ch == "+":
            h -= ang
        elif ch == "-":
            h += ang
        elif ch == "[":
            st.append((x, y, h, cnt, lvl))
            lvl += 1
        elif ch == "]":
            x, y, h, cnt, lvl = st.pop()
        states.append((x, y, h, len(st)))
    return segs, states


def tips(segs):
    starts = {(round(a), round(b)) for a, b, *_ in segs}
    return [sg for sg in segs if (round(sg[2]), round(sg[3])) not in starts]


def plant(ctx, segs, grow=None, alpha=1.0, width=7.0, leaf_size=26, mood=None, t=0.0, seed=0, flowers=False):
    """Draw a turtle plant; grow(seg) gives how much of each segment exists (0..1)."""
    if alpha <= 0:
        return
    tipset = {id(sg) for sg in tips(segs)}
    for sg in segs:
        x0, y0, x1, y1, cnt, i, lvl = sg
        f = 1.0 if grow is None else grow(sg)
        if f <= 0:
            continue
        ex, ey = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
        w = max(2.5, width - 1.6 * lvl - 0.08 * cnt)
        stroke(ctx, [(x0, y0), (ex, ey)], 1, VINE, w, alpha=alpha)
        if id(sg) in tipset and f > 0.3:
            ang = math.atan2(y1 - y0, x1 - x0)
            ls = leaf_size * min(1.0, (f - 0.3) / 0.7)
            leaf(ctx, ex, ey, ang - 0.5 + 0.2 * math.sin(t * 1.5 + i), ls, alpha=alpha, fat=0.8)
            if flowers and (i * 7 + seed) % 5 == 0:
                flower(ctx, ex, ey, ls * 0.45, alpha=alpha)
    if mood:
        main = [sg for sg in segs if sg[6] == 0]
        if main:
            top = min(main, key=lambda sg: sg[3])
            f = 1.0 if grow is None else grow(top)
            if f > 0.5:
                bx, by = top[2], top[3]
                ctx.new_path()
                ctx.arc(bx, by - 18, 24, 0, TAU)
                ctx.set_source_rgba(*rgb((150, 210, 110), alpha))
                ctx.fill_preserve()
                ctx.set_source_rgba(*rgb((60, 120, 60), alpha))
                ctx.set_line_width(4)
                ctx.stroke()
                face(ctx, bx, by - 18, 20, mood, alpha=alpha)


def tangle(seed, x, y, n=70):
    rng = random.Random(seed)
    segs = []

    def grow(x, y, h, depth, k):
        for _ in range(k):
            if len(segs) >= n:
                return
            h += rng.uniform(-1.3, 1.3)
            nx, ny = x + 26 * math.cos(h), y + 26 * math.sin(h)
            segs.append((x, y, nx, ny, len(segs), 0, depth))
            if rng.random() < 0.3 and depth < 3:
                grow(nx, ny, h + rng.choice([-1, 1]) * rng.uniform(0.6, 1.8), depth + 1, rng.randint(3, 8))
            x, y = nx, ny

    grow(x, y, -math.pi / 2, 0, 40)
    return segs


def stake(ctx, x, y, h=200, alpha=1.0):
    fill_round_rect(ctx, x - 14, y - h, 28, h, 6, STAKE, alpha)
    stroke(ctx, [(x - 14, y - h), (x - 14, y)], 1, (110, 80, 50), 3, alpha=alpha)


def ground(ctx, x0, x1, y, alpha=1.0):
    stroke(ctx, line_pts(x0, y, x1, y), 1, (150, 105, 70), 10, alpha=alpha)


def gray_scott(n=72, steps=5200, snaps=40, F=0.035, k=0.065, seed=2):
    rng = np.random.default_rng(seed)
    U, V = np.ones((n, n)), np.zeros((n, n))
    for _ in range(9):
        cx, cy = rng.integers(10, n - 10, 2)
        V[cy - 3:cy + 3, cx - 3:cx + 3] = 0.5
        U[cy - 3:cy + 3, cx - 3:cx + 3] = 0.5
    out = []
    every = steps // snaps
    for s in range(steps):
        lu = np.roll(U, 1, 0) + np.roll(U, -1, 0) + np.roll(U, 1, 1) + np.roll(U, -1, 1) - 4 * U
        lv = np.roll(V, 1, 0) + np.roll(V, -1, 0) + np.roll(V, 1, 1) + np.roll(V, -1, 1) - 4 * V
        uvv = U * V * V
        U += 0.16 * lu - uvv + F * (1 - U)
        V += 0.08 * lv + uvv - (F + k) * V
        if s % every == 0:
            v = np.clip(V / 0.35, 0, 1)
            base, spot = np.array([126, 196, 84]), np.array([40, 100, 50])
            img = (base[None, None] * (1 - v[..., None]) + spot[None, None] * v[..., None]).astype(np.uint8)
            out.append(pil_to_surface(Image.fromarray(img, "RGB")))
    return out


class Ep06(KitPart, Chapter):
    SCENES = {**KitPart.KIT_SCENES, "random": "draw_random", "lsys": "draw_lsys", "turtle": "draw_turtle",
              "stoch": "draw_stoch", "beyond": "draw_beyond", "finale": "draw_finale"}
    SCENE_CAM = {}
    TAIL = 5.5
    FADE_OUT = 0.9
    TEXT_SCALE, LEAD_K, MIN_TEXT = 1.15, 1.0, (29, 34)   # bigger text, roomier lines (user request)

    def setup(self):
        tl, c = self.tl, self.cue
        self.SCENE_CAM = {}
        self.k = k = {
            "last": c("e6_open", "上一期"), "rl1": c("e6_open", "只看邻居"), "rl2": c("e6_open", "空间网格"),
            "rl3": c("e6_open", "转弯散开"), "hero": c("e6_open", "木桩边这颗小嫩芽"),
            "num": c("e6_def", "第五类"), "cat": c("e6_def", "结构生长"), "same": c("e6_def", "游戏里的树和草"),
            "s1": c("e6_def", "游戏里的树和草"), "s2": c("e6_def", "闪电分叉"), "s3": c("e6_def", "雪花"),
            "s4": c("e6_def", "珊瑚"), "s5": c("e6_def", "道路网"), "example": c("e6_def", "今天的例子"),
            "before": c("e6_def", "前四类"), "change": c("e6_def", "连结构本身都在变"), "nodes": c("e6_def", "新的节点"),
            "links": c("e6_def", "新的连接"),
            "three": c("r1_recap", "记住三件事"), "r1": c("r1_recap", "第一，"), "r1b": c("r1_recap", "每一代所有字母同时替换"),
            "r2": c("r1_recap", "第二，"), "r2b": c("r1_recap", "方括号靠栈"), "r3": c("r1_recap", "第三，"),
            "r3b": c("r1_recap", "再按年龄平滑地长"), "ex": c("r1_recap", "藤蔓只是一个例子"),
            "ex1": c("r1_recap", "树"), "ex2": c("r1_recap", "闪电"), "ex3": c("r1_recap", "道路网"),
            "sameset": c("r1_recap", "用的还是这一套"),
            # random
            "rd_in": tl.start["x1_random"], "dice": c("x1_random", "掷个骰子"), "mess": c("x1_random", "一团乱麻"),
            "again": c("x1_random", "重来三次"), "norule": c("x1_random", "纯随机给不了规律"),
            "orderly": c("x1_random", "有章法的生长"),
            # lsys
            "ls_in": tl.start["l1_lsys"], "year": c("l1_lsys", "1968 年"), "lsys": c("l1_lsys", "发明了 L-system"),
            "parts": c("l1_lsys", "三样东西"), "alpha": c("l1_lsys", "一套字母表"), "axiom": c("l1_lsys", "一个初始字符串"),
            "rules": c("l1_lsys", "一组替换规则"), "rule": c("l1_lsys", "比如这条规则"), "sync": c("l1_lsys", "都同时替换"),
            "parallel": c("l1_lsys", "并行重写"), "times5": c("l1_lsys", "每一代乘五"), "bush": c("l1_lsys", "一整丛"),
            # turtle
            "tu_in": tl.start["l2_turtle"], "read": c("l2_turtle", "一个一个去读"), "F": c("l2_turtle", "读到 F"),
            "plus": c("l2_turtle", "读到加号"), "minus": c("l2_turtle", "减号就右转"), "brk": c("l2_turtle", "这对方括号"),
            "stack": c("l2_turtle", "叫栈的东西"), "notes": c("l2_turtle", "一摞便利贴"),
            "lifo": c("l2_turtle", "最后贴上去的最先撕下来"), "lb": c("l2_turtle", "读到左括号"),
            "side": c("l2_turtle", "先拐去画侧枝"), "rb": c("l2_turtle", "碰到右括号"), "jump": c("l2_turtle", "瞬移回分叉口"),
            "nest": c("l2_turtle", "分叉里再套分叉"),
            # stoch
            "so_in": tl.start["s1_stoch"], "clone": c("s1_stoch", "复制粘贴"), "leaves": c("s1_stoch", "连叶子的位置都一样"),
            "cands": c("s1_stoch", "多准备几条候选规则"), "prob": c("s1_stoch", "各带一个概率"),
            "dice2": c("s1_stoch", "掷一次骰子"), "diff": c("s1_stoch", "每一棵都不一样"),
            "kind": c("s1_stoch", "同一种植物"),
            "ag_in": tl.start["s2_age"], "popgen": c("s2_age", "啪地蹦出来"), "age": c("s2_age", "出生以来的年龄"),
            "smooth": c("s2_age", "从零平滑地长到满"), "tip": c("s2_age", "最尖端慢慢抽出来"),
            "openw": c("s2_age", "开放世界"), "few": c("s2_age", "几行规则"),
            # beyond
            "by_in": tl.start["m1_beyond"], "rag": c("m1_beyond", "布娃娃物理"), "ragv": c("m1_beyond", "Verlet 和关节约束"),
            "mm": c("m1_beyond", "动作匹配"), "mocap": c("m1_beyond", "动作捕捉库"), "rl": c("m1_beyond", "强化学习"),
            "mil": c("m1_beyond", "几百万次"), "rdiff": c("m1_beyond", "反应扩散"),
            # finale
            "fn_in": tl.start["m2_finale"], "clear": c("m2_finale", "通透多了"), "f_mush": c("m2_finale", "蘑菇在跑"),
            "f_cat": c("m2_finale", "毛毛虫靠"), "f_leg": c("m2_finale", "变色龙的腿"), "f_tongue": c("m2_finale", "舌头在来回拉直线"),
            "f_fish": c("m2_finale", "鱼群在九宫格"), "f_vine": c("m2_finale", "藤蔓在一摞便利贴"),
            "nohand": c("m2_finale", "没有一帧是手画的"), "notrep": c("m2_finale", "从来不是要替代动画师"),
            "anim": c("m2_finale", "动画师给角色性格"), "catch": c("m2_finale", "规则负责接住"),
            "key1": c("m2_finale", "关键帧记住的是"), "key2": c("m2_finale", "程序化动画记住的"),
            "thanks": c("m2_finale", "谢谢你陪它们"), "bye": c("m2_finale", "我们下个合集见"),
        }
        self.kit = dict(
            ep=6, num="第五类", cat="结构生长", tag="⑤ 结构生长", col=VINE, fill=(238, 248, 240), example="一根小藤蔓",
            recap_last=[("只看邻居，三条规则", PURPLE), ("空间网格", GREEN), ("自己就会转弯散开", BLUE)],
            def_same=["树和草", "闪电分叉", "雪花", "珊瑚", "道路网"],
            recap=[("L-system 写生长规则", "每一代所有字母同时替换"),
                   ("海龟把字符串画出来", "方括号靠栈记住分叉口"),
                   ("带概率的规则 + 按年龄生长", "每棵都不一样，枝条不会一帧蹦出来")],
            recap_more=["树", "闪电", "道路网"],
            next_num="", next_cat="", next_col=VINE, next_example="", next_pre="",
        )
        self.SCENE_CAM["finale"] = WORLD_CAM
        self.setup_kit(tongue_times=[k["f_tongue"] + 0.4, k["thanks"] + 1.0], pokes=[(k["f_mush"], 1.6)])
        # plants
        self.gen = [expand("F", n, {"F": [(1.0, RULE)]}) for n in range(4)]
        self.stoch_rules = {"F": [(0.4, RULE), (0.3, "F[+F]F"), (0.3, "F[-F]F")]}
        self.tangles = [tangle(s, 0, 0) for s in (3, 8, 21)]
        self.turtle_str = self.gen[1]
        tsegs, tstates = walk(self.turtle_str, 470, 900, 150)
        self.tw_segs, self.tw_states = tsegs, tstates
        L, R = k["lb"], k["rb"]
        J = k["jump"] + 0.35
        gap = max(0.25, min(0.4, (k["nest"] - 0.4 - J) / 6))
        self.tw_times = [k["F"] + 0.5, L, L + 0.7, k["side"] + 0.4, R] + [J + gap * j for j in range(6)]
        self.rd = gray_scott()
        self.rd_t0, self.rd_t1 = k["rdiff"], tl.start["m2_finale"]

        ev = self.events
        for key in ["year", "rule", "times5", "age", "smooth", "prob"]:
            ev.append((k[key], "pen", 0.3))
        for key in ["dice", "lsys", "alpha", "axiom", "rules", "stack", "cands", "rag", "mm", "rl", "rdiff",
                    "before", "change"]:
            ev.append((k[key], "pop", 0.4))
        ev += [(k["mess"], "boing", 0.4), (k["norule"], "boing", 0.3), (k["sync"], "ding", 0.4),
               (k["clone"], "boing", 0.35), (k["diff"], "ding", 0.45), (k["kind"], "pop", 0.35),
               (k["few"], "ding", 0.45), (k["clear"], "ding", 0.4), (k["key2"], "ding", 0.45)]
        for i, tt in enumerate(self.tw_times):
            ch = self.turtle_str[i]
            ev.append((tt, {"[": "tick", "]": "whoosh_s", "F": "pen"}.get(ch, "tick"), 0.35))
        for key in ["f_mush", "f_cat", "f_leg", "f_tongue", "f_fish", "f_vine"]:
            ev.append((k[key], "pop", 0.35))
        g0 = k["ag_in"] + 0.6
        self.pop_times = [g0 + 1.3 * j for j in range(1, 4)]
        for tt in self.pop_times:
            ev.append((tt, "boing", 0.35))
            ev.append((tt, "pop", 0.4))

        self.SCENE_CAM.update({
            "random": self.fit(110, 30, 1510, 960),
            "lsys": self.fit(110, 30, 1510, 960),
            "turtle": self.fit(110, 30, 1510, 960),
            "stoch": self.fit(110, 30, 1510, 960),
            "beyond": self.fit(110, 30, 1510, 960),
        })

    def schedule(self):
        k = self.k
        return sorted(self.schedule_kit() + [
            (k["rd_in"] + 0.2, "front"), (k["dice"], "point"), (k["mess"], "surprised"), (k["norule"], "think"),
            (k["ls_in"] + 0.2, "front"), (k["year"], "point"), (k["parts"], "look"), (k["rule"], "point"),
            (k["sync"], "surprised"), (k["times5"], "point"), (k["bush"], "happy"),
            (k["tu_in"] + 0.2, "front"), (k["F"], "point"), (k["brk"], "think"), (k["notes"], "point"),
            (k["lb"], "look"), (k["jump"], "surprised"), (k["nest"], "happy"),
            (k["so_in"] + 0.2, "think"), (k["clone"], "surprised"), (k["cands"], "point"), (k["diff"], "happy"),
            (k["ag_in"], "front"), (k["popgen"], "surprised"), (k["age"], "point"), (k["openw"], "happy"),
            (k["by_in"] + 0.2, "front"), (k["rag"], "point"), (k["mm"], "look"), (k["rl"], "point"),
            (k["rdiff"], "surprised"),
            (k["fn_in"] + 0.3, "look"), (k["clear"], "happy"), (k["f_mush"], "point"), (k["nohand"], "front"),
            (k["anim"], "point"), (k["key1"], "front"), (k["thanks"], "happy"),
        ], key=lambda p: p[0])

    def draw_overlay(self, ctx, t):
        k = self.k
        a = ease_out((t - k["cat"] - 0.6) / 0.5) * (1 - ease_out((t - k["by_in"] + 1.2) / 0.4))
        category_tag(ctx, a, "⑤ 结构生长", "例子：藤蔓", VINE)

    def _title(self, ctx, t, t0, text, tag="⑤ 结构生长", col=VINE):
        page_title(ctx, t, t0, tag, col, text)

    def _age_grow(self, t0, per=0.22, dur=0.7):
        return lambda sg: ease_io((t0 - sg[4] * per - (0.25 * sg[6])) / dur)

    # ----- kit callbacks -----
    def hero_spot(self, ctx, t, a):
        ctx.push_group()
        ground(ctx, 450, 1250, 820)
        stake(ctx, 820, 820, 330)
        segs, _ = walk(self.gen[2], 870, 820, 50)
        tt = t - self.k["hero"]
        plant(ctx, segs, grow=lambda sg: ease_io((tt * 1.0 - sg[4] * 0.35 - 0.3 * sg[6]) / 0.8), mood="happy", t=t,
              leaf_size=30)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)
        sparkles(ctx, 960, 500, 80, t, alpha=0.8 * a)

    def draw_def_body(self, ctx, t):
        k = self.k
        L = self.def_layout()
        y0, h = L["top"], L["h"]
        if t >= k["before"]:
            s = pop(t - k["before"])
            card(ctx, 110, y0, 640, h, GREY, (244, 244, 246), s, seed=41)
            draw_text(ctx, "前四类：零件不变，只改位置", "hand", 38, INK, 430, y0 + 48, scale=s)
            for j in range(5):
                x = 215 + j * 100 + 18 * math.sin(t * 1.5 + j)
                y = y0 + 138 + 22 * math.cos(t * 1.2 + j * 0.8)
                ctx.new_path()
                ctx.arc(x, y, 18 * s, 0, TAU)
                ctx.set_source_rgba(*rgb(BLUE))
                ctx.fill()
            draw_text(ctx, "5 个点还是 5 个点", "hand", 34, GREY, 430, y0 + h - 42, scale=s)
        if t >= k["change"]:
            s = pop(t - k["change"])
            card(ctx, 850, y0, 640, h, VINE, (238, 248, 240), s, seed=43)
            draw_text(ctx, "这一类：结构本身在长", "hand", 40, VINE, 1170, y0 + 48, scale=s)
            segs, _ = walk(self.gen[2], 1010, y0 + h - 22, 11)
            tt = t - k["nodes"]
            plant(ctx, segs, grow=lambda sg: ease_io((tt * 1.4 - sg[4] * 0.3) / 0.6), leaf_size=12, width=4, t=t)
            if t >= k["links"]:
                draw_text(ctx, "新节点 · 新连接", "hand", 34, VINE, 1300, y0 + 150, alpha=ease_out((t - k["links"]) / 0.4))
        if t >= k["change"]:
            ay = y0 + h / 2
            arrow(ctx, 775, ay, 825, ay, ease_out((t - k["change"]) / 0.4), GREY, 6, seed=9, head=18)

    def hero_define(self, ctx, t):
        te = t - self.k["example"]
        segs, _ = walk(self.gen[1], 420, 950, 28)
        plant(ctx, segs, grow=lambda sg: ease_io((te * 1.5 - sg[4] * 0.3) / 0.5), leaf_size=18, width=5, mood="happy",
              t=t)

    def hero_recap(self, ctx, t, x, y):
        segs, _ = walk(self.gen[1], x, y + 30, 16)
        plant(ctx, segs, leaf_size=12, width=4, t=t)

    def next_critter(self, ctx, t, cx, cy):
        pass

    # ----- 6.2 dice rolls grow a tangle -----
    def draw_random(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["rd_in"], "直觉写法：每节掷骰子")
        bases = [(380, 830), (810, 830), (1240, 830)]
        starts = [k["dice"], k["again"] + 0.4, k["again"] + 1.4]
        for j, ((bx, by), st, segs) in enumerate(zip(bases, starts, self.tangles)):
            if t < st:
                continue
            ground(ctx, bx - 180, bx + 180, by)
            n = int(clamp01((t - st) / (2.6 if j == 0 else 1.6)) * len(segs))
            for sg in segs[:n]:
                x0, y0, x1, y1, _, _, lvl = sg
                stroke(ctx, [(bx + x0, by + y0), (bx + x1, by + y1)], 1, VINE, max(3, 7 - 1.5 * lvl))
            draw_text(ctx, f"第 {j + 1} 次", "hand", 40, GREY, bx, by + 50, alpha=ease_out((t - st) / 0.4))
        if t >= k["dice"]:
            s = pop(t - k["dice"])
            fill_round_rect(ctx, 1290, 190, 90, 90, 16, (255, 255, 255), min(1.0, s))
            stroke(ctx, [(1290, 190), (1380, 190), (1380, 280), (1290, 280), (1290, 190)], 1, INK, 4, alpha=min(1.0, s))
            face_n = int(t * 6) % 6 + 1
            pips = {1: [(0, 0)], 2: [(-1, -1), (1, 1)], 3: [(-1, -1), (0, 0), (1, 1)], 4: [(-1, -1), (1, -1), (-1, 1), (1, 1)],
                    5: [(-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)], 6: [(-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1)]}
            for px, py in pips[face_n]:
                ctx.new_path()
                ctx.arc(1335 + px * 24, 235 + py * 24, 9, 0, TAU)
                ctx.set_source_rgba(*rgb(INK, min(1.0, s)))
                ctx.fill()
        if t >= k["mess"]:
            draw_text(ctx, "一团乱麻！", "hand", 64, RED, 640, 262, scale=pop(t - k["mess"]), rot=-0.05, stroke=6)
        if t >= k["norule"]:
            pill(ctx, 450, 420, "纯随机 → 没有规律", RED, pop(t - k["norule"]), size=46)
        if t >= k["orderly"]:
            pill(ctx, 1150, 420, "要的是有章法的生长", VINE, pop(t - k["orderly"]), size=46)

    # ----- 6.3 L-systems -----
    def draw_lsys(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["ls_in"], "L-system")
        if t >= k["year"]:
            pill(ctx, 1190, 112, "1968 · Lindenmayer · 研究藻类", INK, pop(t - k["year"]), size=38)
        if t >= k["parts"]:
            s = pop(t - k["parts"])
            rich(ctx, [("G = (V, ", "mono", 64, INK), ("ω", "mono", 64, BLUE), (", P)", "mono", 64, INK)], 330, 262,
                 scale=s)
            for key, x, lab in [("alpha", 190, "字母表 V"), ("axiom", 420, "初始字符串 ω"), ("rules", 660, "替换规则 P")]:
                if t >= k[key]:
                    draw_text(ctx, lab, "hand", 32, (BLUE if key == "axiom" else GREY), x, 395, scale=pop(t - k[key]))
        if t >= k["rule"]:
            s = pop(t - k["rule"])
            fill_round_rect(ctx, 790, 207, 680, 110, 20, (238, 248, 240), min(1.0, s))
            draw_text(ctx, "F → F[+F]F[−F]F", "mono", 58, VINE, 1130, 262, scale=s)
        # generations
        rows = [("第 0 代", "F", 1), ("第 1 代", "F[+F]F[−F]F", 5), ("第 2 代", self.gen[2].replace("-", "−"), 25)]
        gt = [k["sync"] - 0.4, k["sync"] + 0.8, k["parallel"]]
        for j, ((lab, s_, nF), tt) in enumerate(zip(rows, gt)):
            if t < tt:
                continue
            a = ease_out((t - tt) / 0.4)
            y = 500 + j * 98
            draw_text(ctx, lab, "hand", 38, GREY, 200, y, alpha=a)
            size = 44 if j < 2 else 32
            if j == 2:
                draw_text(ctx, s_, "mono", size, INK, 340, y, anchor="lm", alpha=a)
            else:
                rich(ctx, [(ch, "mono", size, ORANGE if ch == "F" else INK) for ch in s_], 340, y, anchor="l", alpha=a)
            flash = 1 - ease_out((t - tt) / 0.5)
            if flash > 0:
                fill_round_rect(ctx, 330, y - 34, 1170, 68, 12, (255, 236, 160), 0.6 * flash)
        if t >= k["parallel"]:
            pill(ctx, 1000, 500, "所有 F 同时替换 · 并行重写", VINE, pop(t - k["parallel"]), size=40)
        if t >= k["times5"]:
            nums = ["1", "5", "25", "125"]
            n = 1 + min(3, int((t - k["times5"]) / 0.6))
            txt = " → ".join(nums[:n])
            draw_text(ctx, f"F 的个数  {txt}", "hand", 48, ORANGE, 810, 790, scale=pop(t - k["times5"]))
        # little plants per generation
        if t >= k["times5"] + 0.3:
            for j, (x, step) in enumerate([(330, 46), (700, 26), (1150, 12)]):
                tt = k["times5"] + 0.3 + 0.7 * j
                if t < tt:
                    continue
                segs, _ = walk(self.gen[j + 1], x, 950, step)
                plant(ctx, segs, grow=lambda sg, tt=tt: ease_io(((t - tt) * 2.2 - sg[4] * 0.25) / 0.5), leaf_size=16,
                      width=6 - j, t=t, mood="happy" if (j == 2 and t >= k["bush"]) else None)
                draw_text(ctx, f"{j + 1} 代", "hand", 34, GREY, x, 985, alpha=ease_out((t - tt) / 0.4))

    # ----- 6.4 the turtle and its stack -----
    def draw_turtle(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["tu_in"], "小海龟 + 一摞便利贴")
        s_ = self.turtle_str
        times = self.tw_times
        cur = sum(1 for tt in times if t >= tt) - 1
        # the string with the char being read highlighted
        if t >= k["read"]:
            a = ease_out((t - k["read"]) / 0.4)
            xs = 260
            for i, ch in enumerate(s_):
                x = xs + i * 58
                on = i == cur
                if on:
                    fill_round_rect(ctx, x - 26, 202, 52, 66, 12, (255, 226, 110), a)
                draw_text(ctx, ch.replace("-", "−"), "mono", 56, ORANGE if ch == "F" else INK, x, 235, alpha=a)
        # legend
        legends = [("F", "F  往前画一节", VINE), ("plus", "+  左转 25.7°", BLUE), ("minus", "−  右转 25.7°", RED)]
        for j, (key, txt, col) in enumerate(legends):
            if t >= k[key]:
                pill(ctx, 1150, 310 + j * 92, txt, col, pop(t - k[key]), size=42)
        if t >= k["brk"]:
            pill(ctx, 1150, 310 + 3 * 92, "[ 压一张    ] 撕一张", PURPLE, pop(t - k["brk"]), size=42)
        # the gen-1 walk
        nest = t >= k["nest"] + 0.3
        fade = 1 - ease_out((t - k["nest"]) / 0.6)
        if fade > 0:
            ctx.push_group()
            self._turtle_walk(ctx, t, cur)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(fade)
        if t >= k["nest"]:
            self._turtle_nest(ctx, t)
        # the stack of sticky notes
        if t >= k["stack"]:
            a = ease_out((t - k["stack"]) / 0.4)
            draw_text(ctx, "栈", "hand", 52, PURPLE, 1340, 800, alpha=a)
            fill_round_rect(ctx, 1040, 910, 220, 14, 6, (150, 105, 70), a)
            if nest:
                depth = self._nest_depth(t)
            elif t >= k["lb"]:
                depth = self.tw_states[cur][3] if cur >= 0 else 0
            else:
                depth = 2 if k["lifo"] <= t < k["lb"] else 0
            for d in range(depth):
                y = 842 - d * 72
                fill_round_rect(ctx, 1040 + 6 * (d % 2), y, 220, 62, 6, NOTE, a)
                draw_text(ctx, "位置 + 朝向", "hand", 32, INK, 1150 + 6 * (d % 2), y + 31, alpha=a)
        if t >= k["lifo"]:
            draw_text(ctx, "后贴的先撕", "hand", 38, GREY, 1150, 975, alpha=ease_out((t - k["lifo"]) / 0.4))

    def _turtle_walk(self, ctx, t, cur):
        k = self.k
        segs, states, times = self.tw_segs, self.tw_states, self.tw_times
        ground(ctx, 260, 700, 900)
        if t < k["read"]:
            turtle(ctx, 470, 900, -math.pi / 2, size=46, t=t)
            return
        drawn = 0
        for sg in segs:
            i = sg[5]
            if t < times[i]:
                continue
            f = ease_io((t - times[i]) / 0.5)
            x0, y0, x1, y1 = sg[:4]
            stroke(ctx, [(x0, y0), (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)], 1, VINE, 9)
            drawn += 1
        # turtle position: animate along the current F, jump on ']'
        if cur < 0:
            x, y, h = 470, 900, -90.0
        else:
            x, y, h, _ = states[cur]
            ch = self.turtle_str[cur]
            f = ease_io((t - times[cur]) / 0.5)
            if ch == "F":
                px, py = states[cur - 1][:2] if cur > 0 else (470, 900)
                x, y = px + (x - px) * f, py + (y - py) * f
            elif ch in "+-":
                ph = states[cur - 1][2]
                h = ph + (h - ph) * f
            elif ch == "]":
                px, py = states[cur - 1][:2]
                if f < 0.5:
                    x, y = px, py
        turtle(ctx, x, y, math.radians(h), size=46, t=t)
        if cur >= 0 and self.turtle_str[cur] == "[":
            draw_text(ctx, "压一张！", "hand", 44, PURPLE, x + 110, y, scale=pop(t - times[cur]), stroke=5)
        if cur >= 0 and self.turtle_str[cur] == "]":
            draw_text(ctx, "撕一张，瞬移回来", "hand", 44, PURPLE, x + 170, y + 40, scale=pop(t - times[cur]), stroke=5)

    def _nest_walk(self):
        if not hasattr(self, "_nw"):
            self._nw = walk(self.gen[2], 470, 920, 52)
        return self._nw

    def _nest_depth(self, t):
        segs, states = self._nest_walk()
        n = len(self.gen[2])
        i = int(clamp01((t - self.k["nest"] - 0.3) / 2.4) * (n - 1))
        return states[i][3]

    def _turtle_nest(self, ctx, t):
        segs, states = self._nest_walk()
        n = len(self.gen[2])
        a = ease_out((t - self.k["nest"] - 0.3) / 0.5)
        p = clamp01((t - self.k["nest"] - 0.3) / 2.4)
        i = int(p * (n - 1))
        ctx.push_group()
        ground(ctx, 240, 720, 920)
        for sg in segs:
            if sg[5] <= i:
                stroke(ctx, [sg[:2], sg[2:4]], 1, VINE, max(3, 7 - 1.5 * sg[6]))
        x, y, h, _ = states[i]
        turtle(ctx, x, y, math.radians(h), size=34, t=t)
        if p >= 1:
            sticker(ctx, 720, 400, 30, "tick", pop(t - self.k["nest"] - 2.8), col=VINE)
            draw_text(ctx, "也乱不了", "hand", 48, VINE, 720, 470, scale=pop(t - self.k["nest"] - 2.8))
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)

    # ----- 6.5 / 6.6 stochastic rules, then growth by age -----
    def draw_stoch(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["so_in"], "每棵都一样？")
        xs = [250, 520, 790, 1060, 1330]
        f1 = 1 - ease_out((t - k["ag_in"] + 0.4) / 0.5)
        if f1 > 0:
            ctx.push_group()
            ground(ctx, 140, 1440, 900)
            diff = t >= k["diff"]
            for j, x in enumerate(xs):
                if diff:
                    s_ = expand("F", 3, self.stoch_rules, random.Random(40 + j))
                    segs, _ = walk(s_, x, 900, 11 + (j % 3))
                    tt = k["diff"] + 0.2 * j
                    grow = lambda sg, tt=tt: ease_io(((t - tt) * 3 - sg[4] * 0.15) / 0.5)
                    mood = ["happy", "calm", "smug", "happy", "wow"][j]
                else:
                    segs, _ = walk(self.gen[3], x, 900, 9)
                    tt = k["so_in"] + 0.5
                    grow = lambda sg, tt=tt: ease_io(((t - tt) * 3 - sg[4] * 0.15) / 0.5)
                    mood = "calm"
                plant(ctx, segs, grow=grow, leaf_size=14, width=5, mood=mood, t=0.0 if not diff else t, seed=j,
                      flowers=diff)
            yc1, yc2 = stack(425, [60, 42], 1.1)
            if k["clone"] <= t < k["diff"]:
                draw_text(ctx, "复制粘贴！", "hand", 60, RED, 400, yc1, scale=pop(t - k["clone"]), rot=-0.05, stroke=6)
            if k["leaves"] <= t < k["diff"]:
                draw_text(ctx, "连叶子都一样", "hand", 42, GREY, 400, yc2, alpha=ease_out((t - k["leaves"]) / 0.4))
            if t >= k["cands"]:
                s = pop(t - k["cands"])
                fill_round_rect(ctx, 760, 190, 720, 290, 20, (238, 248, 240), min(1.0, s))
                for j, (p, rep) in enumerate(self.stoch_rules["F"]):
                    rich(ctx, [("F →", "mono", 42, VINE), (f"({p})", "mono", 28, ORANGE, 12),
                               (" " + rep.replace("-", "−"), "mono", 42, VINE)], 800, 250 + j * 90, anchor="l",
                         alpha=ease_out((t - (k["prob"] if j else k["cands"])) / 0.4))
            if k["dice2"] <= t:
                sticker(ctx, 1440, 215, 30, "spark", pop(t - k["dice2"]), col=ORANGE)
            if t >= k["kind"]:
                pill(ctx, 400, 330, "不一样，又是同一种", VINE, pop(t - k["kind"]), size=44)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(f1)
        if t < k["ag_in"] - 0.4:
            return
        a2 = ease_out((t - k["ag_in"] + 0.4) / 0.5)
        ctx.push_group()
        # left: switching generation by generation pops
        ground(ctx, 160, 700, 900)
        g = sum(1 for tt in self.pop_times if t >= tt)
        segs, _ = walk(self.gen[g], 430, 900, [90, 46, 22, 11][g])
        plant(ctx, segs, leaf_size=18, width=6, mood="wow" if any(0 <= t - tt < 0.8 for tt in self.pop_times) else "calm",
              t=t)
        draw_text(ctx, "按代数直接切", "hand", 44, RED, 430, 240)
        for tt in self.pop_times:
            if 0 <= t - tt < 0.6:
                draw_text(ctx, "啪！", "hand", 72, RED, 600, 420, scale=pop(t - tt), rot=0.1, stroke=6)
        # right: growth by age
        if t >= k["age"]:
            ground(ctx, 820, 1400, 900)
            segs, _ = walk(self.gen[3], 1110, 900, 11)
            plant(ctx, segs, grow=self._age_grow((t - k["age"]) * 1.0, per=0.2, dur=0.9), leaf_size=14, width=5,
                  mood="happy", t=t)
            draw_text(ctx, "按年龄平滑地长", "hand", 44, VINE, 1110, 240)
        if t >= k["smooth"]:
            s = pop(t - k["smooth"])
            fill_round_rect(ctx, 790, 300, 640, 90, 18, (238, 248, 240), min(1.0, s))
            rich(ctx, [("长度 = L", "mono", 42, VINE), ("max", "mono", 26, VINE, 11), (" · smooth(a)", "mono", 42, VINE)],
                 1110, 345, scale=s)
            draw_text(ctx, "a = 这一节出生以来的年龄", "hand", 34, GREY, 1110, 455, alpha=ease_out((t - k["smooth"]) / 0.5))
        if t >= k["openw"]:
            s = pop(t - k["openw"])
            fill_round_rect(ctx, 300, 940, 1000, 70, 18, (255, 246, 200), min(1.0, s))
            draw_text(ctx, "漫山遍野的树林，存的常常是几行规则", "hand", 40, INK, 800, 975, scale=s)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a2)

    # ----- 6.8 the map beyond -----
    def draw_beyond(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        pill(ctx, 810, 105, "延伸地图", ORANGE, pop(t - k["by_in"] - 0.2), size=60)
        cats = [("① 外力驱动", BLUE), ("② 节奏与约束", GREEN), ("③ 目标驱动", ORANGE), ("④ 群体涌现", PURPLE),
                ("⑤ 结构生长", VINE)]
        pos = [(810, 300), (1005, 430), (930, 620), (690, 620), (615, 430)]
        for j, (name, col) in enumerate(cats):
            pill(ctx, pos[j][0], pos[j][1], name, col, pop(t - k["by_in"] - 0.4 - 0.15 * j), size=30)
        CW, CH = 380, 350
        cards = [("rag", 68, 170, "布娃娃物理", ["Verlet + 关节约束"], 1), ("mm", 1165, 170, "动作匹配", ["按速度和朝向", "挑一段动捕"], 2),
                 ("rl", 68, 590, "强化学习", ["摔几百万次，", "自己学会走"], 0), ("rdiff", 1165, 590, "反应扩散", ["方程算出皮肤花纹"], 4)]
        for key, x, y, title, sub, src in cards:
            if t < k[key]:
                continue
            s = pop(t - k[key])
            stroke(ctx, [pos[src], (x + CW / 2, y + CH / 2)], ease_out((t - k[key]) / 0.5), GREY, 3, dash=[10, 8])
            card(ctx, x, y, CW, CH, cats[src][1], (255, 255, 255), s, seed=70 + src)
            draw_text(ctx, title, "hand", 46, cats[src][1], x + CW / 2, y + 42, scale=s)
            ys = [y + CH - 38] if len(sub) == 1 else list(stack(y + CH - 98, [30, 30], 0.85))
            for ln, yy in zip(sub, ys):
                draw_text(ctx, ln, "hand", 30, GREY, x + CW / 2, yy, scale=s)
            if s >= 0.95:
                getattr(self, f"_mini_{key}")(ctx, t - k[key], x + CW / 2, y + 135)

    def _mini_rag(self, ctx, tt, cx, cy):
        u = (tt % 3.0) / 3.0
        for i in range(4):
            stroke(ctx, [(cx - 120 + i * 60, cy - 50 + i * 28), (cx - 60 + i * 60, cy - 50 + i * 28),
                         (cx - 60 + i * 60, cy - 22 + i * 28)], 1, (150, 105, 70), 4)
        x, y = cx - 100 + 200 * u, cy - 70 + 110 * u
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(u * 7)
        ctx.scale(0.4, 0.4)
        person(ctx, (0, 0), [(-20, 50), (25, 45)], [(-35, 105), (40, 95)], s=1.0, mood="dizzy", col=BLUE)
        ctx.restore()

    def _mini_mm(self, ctx, tt, cx, cy):
        hi = int(tt * 1.5) % 5
        for i in range(5):
            x = cx - 140 + i * 70
            fill_round_rect(ctx, x - 28, cy - 70, 56, 70, 8, (255, 236, 160) if i == hi else (235, 235, 240))
            ph = i * 0.9
            stroke(ctx, [(x, cy - 55), (x, cy - 30), (x - 12 * math.sin(ph), cy - 10)], 1, INK, 3)
            stroke(ctx, [(x, cy - 30), (x + 12 * math.sin(ph), cy - 10)], 1, INK, 3)
        arrow(ctx, cx - 140 + hi * 70, cy + 5, cx, cy + 50, 1, ORANGE, 4, seed=3, head=14)
        draw_text(ctx, "动捕库", "hand", 30, GREY, cx + 120, cy + 45)

    def _mini_rl(self, ctx, tt, cx, cy):
        n = int(10 ** min(6.3, 1 + tt * 0.9))
        draw_text(ctx, f"第 {n:,} 次", "mono", 32, INK, cx + 90, cy + 5)
        fall = (tt % 1.2) < 0.6 and tt < 5
        ctx.save()
        ctx.translate(cx - 70, cy + 70)
        if fall:
            ctx.rotate(1.2)
        ctx.scale(0.45, 0.45)
        ph = tt * 8
        person(ctx, (0, -110), [(-15 + 15 * math.sin(ph), -55), (15 - 15 * math.sin(ph), -55)],
               [(-20 + 30 * math.sin(ph), 0), (20 - 30 * math.sin(ph), 0)], s=1.0, mood="dizzy" if fall else "happy",
               col=BLUE)
        ctx.restore()

    def _mini_rdiff(self, ctx, tt, cx, cy):
        i = int(clamp01(tt / max(1.0, self.rd_t1 - self.rd_t0 - 1.0)) * (len(self.rd) - 1))
        ctx.save()
        ctx.new_path()
        ctx.rectangle(cx - 110, cy - 75, 220, 150)
        ctx.clip()
        draw_image(ctx, self.rd[i], cx, cy, scale=3.2, nearest=False)
        ctx.restore()

    # ----- 6.9 back to the opening world -----
    def draw_finale(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0)
        quiet = ease_out((t - k["key1"] + 0.3) / 0.6) * (1 - ease_out((t - k["thanks"]) / 0.6))
        items = [
            ("f_mush", (330, 980), "蘑菇：半隐式欧拉", BLUE),
            ("f_cat", (625, 455), "毛毛虫：相位波 + 约束", GREEN),
            ("f_leg", (1330, 690), "变色龙的腿：三角形", ORANGE),
            ("f_tongue", (960, 270), "舌头：来回拉直线", ORANGE),
            ("f_fish", (990, 975), "鱼群：九宫格 + 转向力", PURPLE),
            ("f_vine", (1420, 250), "藤蔓：一摞便利贴", VINE),
        ]
        ov = 1 - 0.7 * quiet
        for key, (x, y), txt, col in items:
            if t < k[key]:
                continue
            a = ease_out((t - k[key]) / 0.5) * ov
            self._finale_fx(ctx, key, t, a)
            if quiet < 0.2:
                pill(ctx, x, y, txt, col, pop(t - k[key]), size=36)
        if quiet > 0:
            self.veil(ctx, 0.75 * quiet)
            yk1, yk2 = stack(395, [64, 70], 0.9)
            draw_text(ctx, "关键帧记住的是：动作长什么样", "hand", 64, INK, 800, yk1, alpha=ease_out((t - k["key1"]) / 0.6) * quiet)
            draw_text(ctx, "程序化动画记住的是：它为什么这么动", "hand", 70, BLUE, 800, yk2,
                      scale=pop(t - k["key2"]), alpha=quiet, stroke=6)
        if k["anim"] <= t < k["key1"]:
            pill(ctx, 500, 170, "动画师：性格和表演", ORANGE, pop(t - k["anim"]), size=44)
        if k["catch"] <= t < k["key1"]:
            pill(ctx, 1130, 170, "规则：接住意外", BLUE, pop(t - k["catch"]), size=44)
        if t >= k["thanks"]:
            sparkles(ctx, 1010, 380, 90, t - k["thanks"], alpha=ease_out((t - k["thanks"] - 1.0) / 0.3), n=5)
        end_card(ctx, t - k["bye"], 6, cx=820)

    def _finale_fx(self, ctx, key, t, a):
        if a <= 0:
            return
        if key == "f_mush":
            mx, my = MUSHROOM_BASE
            pts = [(mx - 110 + 12 * (1 if i % 2 else -1) * (0 < i < 12), my - 10 - i * 17) for i in range(13)]
            stroke(ctx, pts, 1, BLUE, 5, alpha=a)
        elif key == "f_cat":
            pts = [(545 + i * 26, 610 - 12 * max(0.0, math.sin(t * 5 - i * 0.8))) for i in range(7)]
            stroke(ctx, pts, 1, GREEN, 4, alpha=a, dash=[8, 6])
            for x, y in pts:
                ctx.new_path()
                ctx.arc(x, y, 7, 0, TAU)
                ctx.set_source_rgba(*rgb(GREEN, a))
                ctx.fill()
        elif key == "f_leg":
            tri = [(1290, 548), (1335, 590), (1300, 625), (1290, 548)]
            fill_round_rect(ctx, 0, 0, 0, 0, 0, ORANGE, 0)
            stroke(ctx, tri, 1, ORANGE, 5, alpha=a)
        elif key == "f_tongue":
            fx, fy = 1010, 380
            pts = [(MOUTH[0] + (fx - MOUTH[0]) * i / 6, MOUTH[1] + (fy - MOUTH[1]) * i / 6 + 14 * math.sin(i * 1.3 + t * 3))
                   for i in range(7)]
            stroke(ctx, pts, 1, ORANGE, 4, alpha=a, dash=[10, 6])
        elif key == "f_fish":
            cx, cy, rx, ry = POND
            ctx.save()
            ctx.new_path()
            ctx.save()
            ctx.translate(cx, cy)
            ctx.scale(rx + 30, ry + 14)
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.clip()
            ctx.set_source_rgba(*rgb(PURPLE, 0.6 * a))
            ctx.set_line_width(2.5)
            for x in range(cx - rx - 40, cx + rx + 60, 55):
                ctx.move_to(x, cy - ry - 20)
                ctx.line_to(x, cy + ry + 20)
            for y in range(cy - ry - 20, cy + ry + 30, 55):
                ctx.move_to(cx - rx - 40, y)
                ctx.line_to(cx + rx + 40, y)
            ctx.stroke()
            ctx.restore()
        elif key == "f_vine":
            for d in range(3):
                fill_round_rect(ctx, 1380 + 4 * (d % 2), 330 - d * 26, 90, 24, 4, NOTE, a)


if __name__ == "__main__":
    run(Ep06, "ep06")
