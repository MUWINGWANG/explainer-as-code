"""Episode 4 · category 3, goal-driven motion (example: the chameleon).

Cold open and recap of episode 3 -> what the category is -> forward kinematics on a three-bone arm -> inverse
kinematics: guessing jitters, no solution, many solutions -> two bones by the law of cosines -> its two pits (NaN
and the flipped knee) -> FABRIK on the six-segment tongue, pass by pass -> joint limits and out of reach -> blending
with keyframes and feet on stairs -> recap -> teaser for category 4 and the end card.

Usage:
  .venv/bin/python chapters/ep04.py --stills 5,40,80
  .venv/bin/python chapters/ep04.py --out build/ep04/ep04.mp4
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chapters.kit import KitPart
from pipeline.render.cute import chameleon, fish, person, puff, sparkles, sticker, sweat
from pipeline.render.engine import (
    stack, lead, BLUE, GREEN, GREY, INK, ORANGE, RED, Chapter, arrow, card, clamp01, draw_image, draw_text, ease_io, ease_out,
    fill_round_rect, line_pts, pill, pop, rgb, rich, run, sprite, stroke,
)
from pipeline.render.series import category_tag, page_title

TAU = 2 * math.pi
PURPLE = (140, 90, 190)
BRANCH = (150, 105, 70)
BRANCH_DARK = (100, 70, 45)


def two_bone(h, tgt, L1, L2, bend=1.0):
    """Knee and foot for a two-bone limb from hip h toward tgt; the distance is clamped to what the bones can reach."""
    dx, dy = tgt[0] - h[0], tgt[1] - h[1]
    d = math.hypot(dx, dy) or 1e-6
    dc = min(max(d, abs(L1 - L2) + 1e-3), L1 + L2 - 1e-3)
    a = math.acos(max(-1.0, min(1.0, (L1 * L1 + dc * dc - L2 * L2) / (2 * L1 * dc))))
    base = math.atan2(dy, dx)
    th = base + bend * a
    knee = (h[0] + L1 * math.cos(th), h[1] + L1 * math.sin(th))
    foot = (h[0] + dx / d * dc, h[1] + dy / d * dc)
    return knee, foot


def arm_pts(base, angles, lens):
    """Forward kinematics with maths angles (counter-clockwise, y up on screen)."""
    pts, th = [base], 0.0
    for a, L in zip(angles, lens):
        th += a
        x, y = pts[-1]
        pts.append((x + L * math.cos(th), y - L * math.sin(th)))
    return pts


def _toward(a, b, L):
    dx, dy = a[0] - b[0], a[1] - b[1]
    d = math.hypot(dx, dy) or 1e-6
    return (b[0] + dx / d * L, b[1] + dy / d * L)


def fabrik_steps(pts, target, L):
    """One FABRIK iteration recorded joint by joint: backward (tip pinned on the target), then forward (root pinned)."""
    p = list(pts)
    root = p[0]
    back, fwd = [], []
    p[-1] = target
    back.append(list(p))
    for i in range(len(p) - 2, -1, -1):
        p[i] = _toward(p[i], p[i + 1], L)
        back.append(list(p))
    p[0] = root
    fwd.append(list(p))
    for i in range(1, len(p)):
        p[i] = _toward(p[i], p[i - 1], L)
        fwd.append(list(p))
    return back, fwd


def lerp_pts(a, b, f):
    return [(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f) for (x0, y0), (x1, y1) in zip(a, b)]


def bones(ctx, pts, col=BLUE, width=18, alpha=1.0, joint=12):
    stroke(ctx, pts, 1, INK, width + 6, alpha=alpha)
    stroke(ctx, pts, 1, col, width, alpha=alpha)
    for x, y in pts:
        ctx.new_path()
        ctx.arc(x, y, joint, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, alpha)
        ctx.fill_preserve()
        ctx.set_source_rgba(*rgb(INK, alpha))
        ctx.set_line_width(4)
        ctx.stroke()


def target_mark(ctx, x, y, r, alpha=1.0):
    for rr, col in ((r, RED), (r * 0.66, (255, 255, 255)), (r * 0.33, RED)):
        ctx.new_path()
        ctx.arc(x, y, rr, 0, TAU)
        ctx.set_source_rgba(*rgb(col, alpha))
        ctx.fill()


def tongue(ctx, pts, alpha=1.0, w=16):
    stroke(ctx, pts, 1, (150, 40, 60), w + 6, alpha=alpha)
    stroke(ctx, pts, 1, (226, 92, 110), w, alpha=alpha)
    ctx.new_path()
    ctx.arc(*pts[-1], w * 0.9, 0, TAU)
    ctx.set_source_rgba(*rgb((226, 92, 110), alpha))
    ctx.fill()


def branch(ctx, x0, x1, y, alpha=1.0, w=22):
    stroke(ctx, line_pts(x0, y, x1, y), 1, BRANCH_DARK, w + 6, alpha=alpha)
    stroke(ctx, line_pts(x0, y, x1, y), 1, BRANCH, w, alpha=alpha)


def leg(ctx, hip, knee, foot, alpha=1.0, w=26):
    from pipeline.render.cute import CHAM, CHAM_DARK
    stroke(ctx, [hip, knee, foot], 1, CHAM_DARK, w + 7, alpha=alpha)
    stroke(ctx, [hip, knee, foot], 1, CHAM, w, alpha=alpha)
    for s in (-1, 1):
        stroke(ctx, [foot, (foot[0] + s * 18, foot[1] + 8)], 1, CHAM_DARK, 9, alpha=alpha)


class Ep04(KitPart, Chapter):
    SCENES = {**KitPart.KIT_SCENES, "fk": "draw_fk", "twobone": "draw_twobone", "fabrik": "draw_fabrik",
              "stairs": "draw_stairs"}
    SCENE_CAM = {}
    TAIL = 4.2
    FADE_OUT = 0.9
    TEXT_SCALE, LEAD_K, MIN_TEXT = 1.15, 1.0, (29, 34)   # bigger text, roomier lines (user request)

    def setup(self):
        tl, c = self.tl, self.cue
        self.SCENE_CAM = {}
        self.k = k = {
            "last": c("e4_open", "上一期"), "rl1": c("e4_open", "给每一节错开相位"), "rl2": c("e4_open", "Verlet 加距离约束"),
            "rl3": c("e4_open", "弹簧余波"), "hero": c("e4_open", "树枝上这只变色龙"),
            "num": c("e4_def", "第三类"), "cat": c("e4_def", "目标驱动"), "same": c("e4_def", "游戏角色转头看你"),
            "s1": c("e4_def", "游戏角色转头看你"), "s2": c("e4_def", "伸手去拿"), "s3": c("e4_def", "脚踩在高低不平"),
            "s4": c("e4_def", "机械臂"), "example": c("e4_def", "今天的例子"),
            "before": c("e4_def", "前两类"), "flip": c("e4_def", "这一类反过来"), "goal": c("e4_def", "先定终点"),
            "backw": c("e4_def", "再反推"),
            "three": c("r1_recap", "记住三件事"), "r1": c("r1_recap", "第一，"), "r1b": c("r1_recap", "反向运动学是反问题"),
            "r2": c("r1_recap", "第二，"), "r2b": c("r1_recap", "记得把距离夹在"), "r3": c("r1_recap", "第三，"),
            "r3b": c("r1_recap", "来回拉直线"), "ex": c("r1_recap", "变色龙只是一个例子"),
            "ex1": c("r1_recap", "手臂"), "ex2": c("r1_recap", "脑袋"), "ex3": c("r1_recap", "机械臂"),
            "sameset": c("r1_recap", "用的还是这一套"),
            "pre": c("n1_next", "一个角色怎么动"), "up": c("n1_next", "下一期讲第四类"), "nextcat": c("n1_next", "群体涌现"),
            "bye": c("n1_next", "我们下期见"),
            # fk
            "fk_in": tl.start["k1_fk"], "known": c("k1_fk", "已知肩膀"), "tip": c("k1_fk", "求指尖在哪"),
            "sum": c("k1_fk", "前面所有关节角加起来"), "chain": c("k1_fk", "首尾接上"), "fkname": c("k1_fk", "正向运动学"),
            "easy": c("k1_fk", "顺着往下加"),
            "ik_in": tl.start["k2_ik"], "red": c("k2_ik", "红点"), "unknown": c("k2_ik", "反推每个关节"),
            "ikname": c("k2_ik", "反向运动学"), "guess": c("k2_ik", "直觉做法"), "jitter": c("k2_ik", "抖来抖去"),
            "hard": c("k2_ik", "难在哪儿"), "trig": c("k2_ik", "一层层正弦余弦"), "nomove": c("k2_ik", "直接移项"),
            "far": c("k2_ik", "目标太远"), "nosol": c("k2_ik", "压根无解"), "reach": c("k2_ik", "够得着的时候"),
            "many": c("k2_ik", "无数套解"),
            # two bones
            "tb_in": tl.start["b1_cos"], "pts3": c("b1_cos", "三个点"), "sides": c("b1_cos", "三条边"),
            "law": c("b1_cos", "余弦定理"), "knee": c("b1_cos", "膝盖弯几度"), "thigh": c("b1_cos", "大腿往哪偏"),
            "onestep": c("b1_cos", "一步到位"), "noguess": c("b1_cos", "不用猜"),
            "pit_in": tl.start["b2_pits"], "pit1": c("b2_pits", "第一个"), "toofar": c("b2_pits", "长度之和"),
            "over1": c("b2_pits", "超出正负一"), "nan": c("b2_pits", "NaN"), "vanish": c("b2_pits", "当场消失"),
            "clamp": c("b2_pits", "夹在能够到的范围"), "straight": c("b2_pits", "伸直了指过去"),
            "pit2": c("b2_pits", "第二个"), "mantis": c("b2_pits", "螳螂腿"), "pole": c("b2_pits", "极向量"),
            "bendway": c("b2_pits", "往哪边弯"),
            # fabrik
            "fb_in": tl.start["f1_fabrik"], "six": c("f1_fabrik", "六节"), "year": c("f1_fabrik", "2011 年"),
            "fabrik": c("f1_fabrik", "FABRIK"), "lines": c("f1_fabrik", "沿着直线摆点"),
            "pass1": c("f1_fabrik", "第一趟"), "pin_tip": c("f1_fabrik", "先把舌尖"), "back": c("f1_fabrik", "一节一节往回"),
            "pulled": c("f1_fabrik", "拉完一看"), "pass2": c("f1_fabrik", "第二趟"), "pin_root": c("f1_fabrik", "把舌根按回嘴里"),
            "fwd": c("f1_fabrik", "一节一节往外推"), "closer": c("f1_fabrik", "近了一大截"),
            "more": c("f1_fabrik", "三五趟"), "tiny": c("f1_fabrik", "误差小到"),
            "lim_in": tl.start["f2_limit"], "fan": c("f2_limit", "扇形"), "compare": c("f2_limit", "比一比"),
            "longer": c("f2_limit", "整条舌头还长"), "line": c("f2_limit", "直接伸成一条直线"),
            "wait": c("f2_limit", "等它飞近一点"),
            # stairs
            "st_in": tl.start["g1_stairs"], "w": c("g1_stairs", "混合权重 w"), "idle": c("g1_stairs", "待机动作"),
            "w01": c("g1_stairs", "w 从零推到一"), "takeover": c("g1_stairs", "平滑地接管"),
            "stairs": c("g1_stairs", "走台阶"), "keys": c("g1_stairs", "平地走路的关键帧"), "ray": c("g1_stairs", "射线"),
            "hit": c("g1_stairs", "台阶的哪个高度"), "twoik": c("g1_stairs", "两骨骼 IK"), "only": c("g1_stairs", "只改两条腿"),
            "rhythm": c("g1_stairs", "保住走路的韵律"), "terrain": c("g1_stairs", "兜住地形"),
        }
        self.kit = dict(
            ep=4, num="第三类", cat="目标驱动", tag="③ 目标驱动", col=ORANGE, fill=(253, 240, 228), example="变色龙",
            recap_last=[("相位差 → 行波", GREEN), ("Verlet + 距离约束", BLUE), ("弹簧余波", ORANGE)],
            def_same=["转头看你", "伸手拿杯子", "脚踩台阶", "机械臂"],
            recap=[("FK 顺着加，IK 是反问题", "可能没解，也可能有好多解"),
                   ("两根骨头：余弦定理一步解", "距离先夹到够得着，极向量定膝盖朝向"),
                   ("骨头多了：FABRIK", "来回拉直线，三五趟就准")],
            recap_more=["手臂", "脑袋", "机械臂"],
            next_num="第四类", next_cat="④ 群体涌现", next_col=PURPLE, next_example="一群小鱼",
            next_pre="一个角色，已经算明白了",
        )
        self.spr = {"fly": sprite("fly")}
        self.setup_kit()
        self._plan_fabrik()

        ev = self.events
        for key in ["sum", "chain", "trig", "law", "knee", "thigh", "clamp", "year"]:
            ev.append((k[key], "pen", 0.3))
        for key in ["fkname", "ikname", "red", "far", "reach", "noguess", "fabrik", "fan", "w", "keys", "twoik"]:
            ev.append((k[key], "pop", 0.4))
        ev += [(k["unknown"], "boing", 0.3), (k["jitter"], "boing", 0.3), (k["nomove"], "tick", 0.3),
               (k["nosol"], "boing", 0.35), (k["onestep"], "ding", 0.45), (k["nan"], "boing", 0.4),
               (k["vanish"], "pop", 0.6), (k["straight"], "ding", 0.35), (k["mantis"], "boing", 0.45),
               (k["pole"], "ding", 0.45), (k["pin_tip"], "slurp", 0.5), (k["pin_root"], "slurp", 0.4),
               (k["pulled"], "boing", 0.35), (k["closer"], "ding", 0.4), (k["tiny"], "ding", 0.45),
               (k["line"], "whoosh_s", 0.35), (k["wait"], "boing", 0.3), (k["w01"], "whoosh_s", 0.35),
               (k["hit"], "tick", 0.4), (k["terrain"], "ding", 0.45)]
        for j in range(6):
            ev.append((self.t_back[j], "tick", 0.25))
            ev.append((self.t_fwd[j], "tick", 0.25))

        self.SCENE_CAM.update({
            "fk": self.fit(110, 30, 1510, 960),
            "twobone": self.fit(110, 30, 1510, 960),
            "fabrik": self.fit(110, 30, 1510, 960),
        })

    def schedule(self):
        k = self.k
        return sorted(self.schedule_kit() + [
            (k["fk_in"] + 0.2, "front"), (k["known"], "point"), (k["sum"], "look"), (k["fkname"], "point"),
            (k["easy"], "happy"),
            (k["ik_in"], "think"), (k["red"], "point"), (k["guess"], "look"), (k["jitter"], "surprised"),
            (k["hard"], "think"), (k["far"], "point"), (k["many"], "surprised"),
            (k["tb_in"] + 0.2, "front"), (k["pts3"], "point"), (k["law"], "look"), (k["onestep"], "happy"),
            (k["pit_in"], "think"), (k["toofar"], "point"), (k["vanish"], "surprised"), (k["clamp"], "point"),
            (k["mantis"], "surprised"), (k["pole"], "point"), (k["bendway"], "happy"),
            (k["fb_in"] + 0.2, "front"), (k["fabrik"], "point"), (k["pass1"], "look"), (k["pulled"], "surprised"),
            (k["pass2"], "point"), (k["closer"], "happy"),
            (k["lim_in"], "think"), (k["fan"], "point"), (k["compare"], "look"), (k["wait"], "think"),
            (k["st_in"] + 0.2, "look"), (k["w01"], "point"), (k["stairs"], "front"), (k["ray"], "point"),
            (k["terrain"], "happy"),
        ], key=lambda p: p[0])

    def draw_overlay(self, ctx, t):
        k = self.k
        a = ease_out((t - k["cat"] - 0.6) / 0.5) * (1 - ease_out((t - k["up"]) / 0.4))
        category_tag(ctx, a, "③ 目标驱动", "例子：变色龙", ORANGE)

    def _title(self, ctx, t, t0, text):
        page_title(ctx, t, t0, "③ 目标驱动", ORANGE, text)

    def _fly(self, ctx, x, y, t, s=1.0, alpha=1.0):
        draw_image(ctx, self.spr["fly"], x, y, scale=s, rot=0.15 * math.sin(t * 11), alpha=alpha, nearest=True)

    # ----- kit callbacks -----
    def hero_spot(self, ctx, t, a):
        branch(ctx, 250, 1250, 720, alpha=a)
        fx, fy = 1080 + 120 * math.cos(t * 1.4), 420 + 70 * math.sin(t * 2.3)
        ctx.push_group()
        chameleon(ctx, 640, 600, 150, look_at=(fx, fy), t=t, mood="calm")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)
        self._fly(ctx, fx, fy, t, 1.3, a)
        sparkles(ctx, 820, 410, 70, t, alpha=0.8 * a)

    def draw_def_body(self, ctx, t):
        k = self.k
        L = self.def_layout()
        y0, h = L["top"], L["h"]
        y1, y2, y3 = stack(y0 + 48, [52, 40, 36])
        if t >= k["before"]:
            s = pop(t - k["before"])
            card(ctx, 170, y0, 620, h, GREY, (244, 244, 246), s, seed=41)
            draw_text(ctx, "前两类", "hand", 52, GREY, 480, y1, scale=s)
            draw_text(ctx, "先有力和节拍 → 停哪算哪", "hand", 40, INK, 480, y2, scale=s)
            draw_text(ctx, "蘑菇 · 毛毛虫", "hand", 36, GREY, 480, y3, scale=s)
        if t >= k["flip"]:
            s = pop(t - k["flip"])
            card(ctx, 870, y0, 620, h, ORANGE, (253, 240, 228), s, seed=43)
            draw_text(ctx, "这一类", "hand", 52, ORANGE, 1180, y1, scale=s)
            draw_text(ctx, "先定终点 → 反推姿势", "hand", 40, INK, 1180, y2, scale=s,
                      alpha=ease_out((t - k["goal"]) / 0.4))
            if t >= k["goal"]:
                my = y3
                target_mark(ctx, 1370, my, 30 * pop(t - k["goal"]))
                stroke(ctx, line_pts(1330, my, 1050, my), ease_out((t - k["backw"]) / 0.6), RED, 5, dash=[12, 10])
                bones(ctx, arm_pts((1000, my + 20), [0.9, -0.9], [60, 60]), ORANGE, 10, alpha=ease_out((t - k["backw"]) / 0.5),
                      joint=7)
        if t >= k["flip"]:
            ay = y0 + h / 2
            arrow(ctx, 805, ay, 855, ay, ease_out((t - k["flip"]) / 0.4), GREY, 6, seed=9, head=18)

    def hero_define(self, ctx, t):
        te = t - self.k["example"]
        s = pop(te)
        if s <= 0:
            return
        ctx.push_group()
        chameleon(ctx, 400, 890, 60, look_at=(620, 840), t=t, mood="happy")
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(clamp01(s))

    def hero_recap(self, ctx, t, x, y):
        chameleon(ctx, x + 10, y + 8, 30, look_at=(x + 200, y), t=t, mood="happy", legs=False)

    def next_critter(self, ctx, t, cx, cy):
        ctx.new_path()
        ctx.rectangle(cx - 320, cy - 200, 640, 400)
        ctx.set_source_rgba(*rgb((205, 230, 245)))
        ctx.fill()
        for i in range(36):
            u = t * 0.6 + i * 0.17
            r = 110 + 40 * math.sin(i * 1.7)
            x, y = cx + r * math.cos(u), cy + 0.55 * r * math.sin(u)
            col = ORANGE if i % 3 else BLUE
            fish(ctx, x, y, u + math.pi / 2, 16, col=col, t=t, phase=i)

    # ----- 4.2 / 4.3 forward kinematics, then the inverse problem -----
    LENS = (210, 170, 120)
    SHOULDER = (330, 720)

    def _fk_angles(self, t):
        u = t - self.k["fk_in"]
        return [1.0 + 0.25 * math.sin(0.7 * u), -0.7 + 0.35 * math.sin(0.9 * u + 1), -0.6 + 0.35 * math.sin(1.3 * u + 2)]

    def _ik_solve(self, tgt, th1):
        e = arm_pts(self.SHOULDER, [th1], self.LENS[:1])[1]
        # two-bone in maths orientation: flip y, solve, then read angles back
        knee, foot = two_bone((e[0], -e[1]), (tgt[0], -tgt[1]), self.LENS[1], self.LENS[2], bend=-1.0)
        a2 = math.atan2(knee[1] + e[1], knee[0] - e[0]) - th1
        a3 = math.atan2(foot[1] - knee[1], foot[0] - knee[0]) - th1 - a2
        return [th1, a2, a3]

    def draw_fk(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["fk_in"], "正着算，反着算")
        tgt = (700, 400)
        if t < k["guess"]:
            ang = self._fk_angles(t)
        elif t < k["far"]:
            # the naive guess-and-nudge loop never settles
            sol = self._ik_solve(tgt, 1.05)
            amp = 0.10 * (1 - 0.3 * ease_out((t - k["hard"]) / 2))
            ang = [a + amp * math.sin(13 * t + i * 2.1) * math.sin(5.3 * t + i) for i, a in enumerate(sol)]
        elif t < k["reach"]:
            far = (1010, 330)
            d = math.atan2(-(far[1] - self.SHOULDER[1]), far[0] - self.SHOULDER[0])
            ang = [d, 0.0, 0.0]
        else:
            ang = self._ik_solve(tgt, 0.95)
        stroke(ctx, [(250, 760), (410, 760)], 1, INK, 10)
        fill_round_rect(ctx, 290, 720, 80, 40, 10, (205, 205, 212))
        # ghosts: other solutions for the same tip
        if t >= k["many"]:
            for j, th1 in enumerate([0.55, 0.75, 1.25, 1.45]):
                ga = 0.35 * ease_out((t - k["many"] - 0.25 * j) / 0.4)
                bones(ctx, arm_pts(self.SHOULDER, self._ik_solve(tgt, th1), self.LENS), ORANGE, 12, alpha=ga, joint=9)
        pts = arm_pts(self.SHOULDER, ang, self.LENS)
        if t < k["guess"] and t >= k["tip"]:
            trail = [arm_pts(self.SHOULDER, self._fk_angles(t - j * 0.05), self.LENS)[-1] for j in range(40)]
            stroke(ctx, trail, 1, ORANGE, 4, alpha=0.5)
        bones(ctx, pts)
        tx, ty = pts[-1]
        ctx.new_path()
        ctx.arc(tx, ty, 16, 0, TAU)
        ctx.set_source_rgba(*rgb(ORANGE))
        ctx.fill()
        # joint labels θ₁ θ₂ θ₃, which turn into question marks for the inverse problem
        if t >= k["known"]:
            q = t >= k["unknown"]
            for i in range(3):
                x, y = pts[i]
                a = ease_out((t - k["known"] - 0.3 * i) / 0.4)
                if q:
                    draw_text(ctx, "?", "hand", 52, RED, x - 46, y - 44, scale=pop(t - k["unknown"] - 0.15 * i), stroke=5)
                else:
                    rich(ctx, [("θ", "mono", 46, BLUE), (str(i + 1), "mono", 30, BLUE, 12)], x - 50, y - 42, alpha=a)
        if k["red"] <= t:
            far = k["far"] <= t < k["reach"]
            target_mark(ctx, *((1010, 330) if far else tgt), 34 * pop(t - (k["far"] if far else k["red"])))
        if k["jitter"] <= t < k["far"]:
            sweat(ctx, tx + 40, ty - 90, 36, ease_out((t - k["jitter"]) / 0.3))
            draw_text(ctx, "停不准！", "hand", 48, RED, 640, 230, scale=pop(t - k["jitter"]), rot=-0.05, stroke=5)
        if k["nosol"] <= t < k["reach"]:
            draw_text(ctx, "够不着：无解", "hand", 52, RED, 700, 220, scale=pop(t - k["nosol"]), stroke=5)
        if t >= k["many"]:
            draw_text(ctx, "够得着：好多套解", "hand", 52, ORANGE, 640, 220, scale=pop(t - k["many"]), stroke=5)
        # right column
        x0 = 1150
        r1, r1c, r2, r2c = stack(215, [52, 36, 52, 36], 0.85)
        y_fk, y_ik, y_trig = 600, 700, 800
        y_nomove = y_trig + lead(40, 42, 0.85)
        if t >= k["sum"]:
            rich(ctx, [("Θ", "mono", 52, INK), ("i", "mono", 32, INK, 14), (" = θ", "mono", 52, INK), ("1", "mono", 32, INK, 14),
                       (" + … + θ", "mono", 52, INK), ("i", "mono", 32, INK, 14)], x0, r1, scale=pop(t - k["sum"]))
            draw_text(ctx, "朝向 = 前面关节角加起来", "hand", 36, GREY, x0, r1c, alpha=ease_out((t - k["sum"] - 0.4) / 0.4))
        if t >= k["chain"]:
            rich(ctx, [("p = Σ L", "mono", 52, INK), ("i", "mono", 32, INK, 14), ("·(cos Θ", "mono", 52, INK),
                       ("i", "mono", 32, INK, 14), (", sin Θ", "mono", 52, INK), ("i", "mono", 32, INK, 14), (")", "mono", 52, INK)],
                 x0, r2, scale=pop(t - k["chain"]))
            draw_text(ctx, "每节长度沿朝向首尾接上", "hand", 36, GREY, x0, r2c, alpha=ease_out((t - k["chain"] - 0.4) / 0.4))
        if t >= k["fkname"]:
            pill(ctx, x0 - 120, y_fk, "FK 正向运动学", BLUE, pop(t - k["fkname"]), size=46)
        if t >= k["easy"]:
            sticker(ctx, x0 + 130, y_fk, 28, "tick", pop(t - k["easy"]), col=GREEN)
        if t >= k["ikname"]:
            pill(ctx, x0 - 120, y_ik, "IK 反向运动学", RED, pop(t - k["ikname"]), size=46)
        if t >= k["trig"]:
            rich(ctx, [("x = L", "mono", 40, INK), ("1", "mono", 26, INK, 11), ("cos θ", "mono", 40, INK), ("1", "mono", 26, INK, 11),
                       (" + L", "mono", 40, INK), ("2", "mono", 26, INK, 11), ("cos(θ", "mono", 40, INK), ("1", "mono", 26, INK, 11),
                       ("+θ", "mono", 40, INK), ("2", "mono", 26, INK, 11), (") + …", "mono", 40, INK)], x0, y_trig,
                 alpha=ease_out((t - k["trig"]) / 0.5))
        if t >= k["nomove"]:
            draw_text(ctx, "θ 没法直接移项求出来", "hand", 42, RED, x0, y_nomove, scale=pop(t - k["nomove"]))

    # ----- 4.4 / 4.5 two bones by the law of cosines, and its two pits -----
    L1, L2 = 175.0, 160.0
    CHAM_AT = (330, 320, 140)

    def _foot_target(self, t):
        k = self.k
        cx, cy, s = self.CHAM_AT
        hip = (cx + 0.55 * s, cy + 0.35 * s)
        base = (hip[0] + 90, hip[1] + 285)
        if t < k["noguess"]:
            return base
        if t < k["pit1"]:
            u = t - k["noguess"]
            return (base[0] + 70 * math.sin(1.3 * u), base[1] - 40 * (1 - math.cos(1.3 * u)) * 0.5)
        far = (hip[0] + 150, hip[1] + 320)
        if t < k["pit2"]:
            f = ease_io((t - k["toofar"]) / 0.8)
            return (base[0] + (far[0] - base[0]) * f, base[1] + (far[1] - base[1]) * f)
        f = ease_io((t - k["pit2"]) / 0.8)
        return (far[0] + (base[0] - far[0]) * f, far[1] + (base[1] - far[1]) * f)

    def draw_twobone(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["tb_in"], "两根骨头：余弦定理")
        cx, cy, s = self.CHAM_AT
        branch(ctx, 140, 700, 660)
        tgt = self._foot_target(t)
        hip = (cx + 0.55 * s, cy + 0.35 * s)
        d_true = math.hypot(tgt[0] - hip[0], tgt[1] - hip[1])
        bend = -1.0
        if t >= k["mantis"]:
            bend = -1.0 + 2.0 * ease_io((t - k["mantis"]) / 0.3)
        if t >= k["pole"] + 0.6:
            bend = 1.0 - 2.0 * ease_io((t - k["pole"] - 0.6) / 0.4)
        knee, foot = two_bone(hip, tgt, self.L1, self.L2, bend)
        gone = k["vanish"] <= t < k["clamp"]
        # back leg stays planted
        bh = (cx - 0.55 * s, cy + 0.35 * s)
        bk, bf = two_bone(bh, (bh[0] - 40, 652), self.L1 * 0.8, self.L2 * 0.8, -1.0)
        leg(ctx, bh, bk, bf)
        mood = "calm"
        if t >= k["onestep"]:
            mood = "happy"
        if t >= k["toofar"]:
            mood = "calm"
        if t >= k["vanish"]:
            mood = "wow"
        if t >= k["straight"]:
            mood = "calm"
        if t >= k["mantis"]:
            mood = "wow"
        if t >= k["bendway"]:
            mood = "happy"
        chameleon(ctx, cx, cy, s, look_at=tgt, t=t, mood=mood, legs=False)
        if not gone:
            ga = ease_out((t - k["clamp"]) / 0.4) if t >= k["clamp"] else 1.0
            leg(ctx, hip, knee, foot, alpha=ga)
        else:
            sweat(ctx, cx + 1.3 * s, cy - 0.9 * s, 40, 1.0)
        puff(ctx, hip[0] + 60, hip[1] + 150, 70, t - k["vanish"])
        target_mark(ctx, *tgt, 26 * pop(t - k["tb_in"] - 0.5))
        # the triangle and its sides
        if t >= k["pts3"] and not gone and t < k["pit2"]:
            a = ease_out((t - k["pts3"]) / 0.4)
            stroke(ctx, [hip, foot], 1, ORANGE, 4, alpha=a, dash=[12, 10])
            for (x, y), lab in [(hip, "髋"), (knee, "膝"), (foot, "脚")]:
                draw_text(ctx, lab, "hand", 38, INK, x + 52, y - 10, alpha=a, stroke=4)
            if t >= k["sides"]:
                sa = ease_out((t - k["sides"]) / 0.4)
                mid = lambda p, q: ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                for (p, q), lab, col, dx in [((hip, knee), "1", BLUE, -48), ((knee, foot), "2", BLUE, -48),
                                             ((hip, foot), "d", ORANGE, 40)]:
                    mx, my = mid(p, q)
                    if lab == "d":
                        kx, ky = knee[0] - mx, knee[1] - my
                        kn = math.hypot(kx, ky) or 1.0
                        draw_text(ctx, "d", "mono", 46, ORANGE, mx - kx / kn * 56, my - ky / kn * 56, alpha=sa, stroke=4)
                    else:
                        rich(ctx, [("L", "mono", 46, col), (lab, "mono", 30, col, 12)], mx + dx, my, alpha=sa)
        # right column: the two formulas
        x0 = 720
        fo = 1 - ease_out((t - k["pit_in"]) / 0.4)      # the two formulas make room for the pitfalls
        f1, c1, f2, c2 = stack(335, [42, 34, 42, 34], 0.85)
        if t < k["pit_in"] and t >= k["law"]:
            pill(ctx, 1090, 240, "余弦定理", ORANGE, pop(t - k["law"]), size=46)
        if fo > 0 and t >= k["knee"]:
            rich(ctx, [("cos θ", "mono", 42, INK), ("2", "mono", 26, INK, 11), (" = (d² − L", "mono", 42, INK), ("1", "mono", 26, INK, 11),
                       ("² − L", "mono", 42, INK), ("2", "mono", 26, INK, 11), ("²) / (2·L", "mono", 42, INK),
                       ("1", "mono", 26, INK, 11), ("·L", "mono", 42, INK), ("2", "mono", 26, INK, 11), (")", "mono", 42, INK)],
                 x0, f1, anchor="l", alpha=ease_out((t - k["knee"]) / 0.5) * fo)
            draw_text(ctx, "膝盖弯几度", "hand", 34, GREY, x0, c1, anchor="lm", alpha=ease_out((t - k["knee"] - 0.4) / 0.4) * fo)
        if fo > 0 and t >= k["thigh"]:
            rich(ctx, [("cos α = (L", "mono", 42, INK), ("1", "mono", 26, INK, 11), ("² + d² − L", "mono", 42, INK),
                       ("2", "mono", 26, INK, 11), ("²) / (2·L", "mono", 42, INK), ("1", "mono", 26, INK, 11), ("·d)", "mono", 42, INK)],
                 x0, f2, anchor="l", alpha=ease_out((t - k["thigh"]) / 0.5) * fo)
            draw_text(ctx, "大腿往哪偏", "hand", 34, GREY, x0, c2, anchor="lm", alpha=ease_out((t - k["thigh"] - 0.4) / 0.4) * fo)
        if k["onestep"] <= t < k["pit_in"]:
            draw_text(ctx, "一步到位！", "hand", 60, GREEN, 1090, 705, scale=pop(t - k["onestep"]), rot=-0.04, stroke=6)
            sticker(ctx, 1330, 690, 30, "star", pop(t - k["onestep"] - 0.3), col=GREEN)
        if k["noguess"] <= t < k["pit_in"]:
            pill(ctx, 1090, 830, "不用猜 · 不用循环", BLUE, pop(t - k["noguess"]), size=44)
        if t < k["pit_in"]:
            return
        # pit 1: out of reach gives NaN
        if t >= k["pit1"]:
            pill(ctx, 800, 235, "坑 1", RED, pop(t - k["pit1"]), size=44)
        p1, p2, p3, p4 = stack(345, [40, 42, 46, 40], 0.85)
        if t >= k["toofar"]:
            draw_text(ctx, f"d = {math.hypot(150, 320):.0f}  >  L₁ + L₂ = {self.L1 + self.L2:.0f}", "mono", 40, INK,
                      1130, p1, alpha=ease_out((t - k["toofar"] - 0.8) / 0.4))
        if t >= k["over1"]:
            dfar = math.hypot(150, 320)
            c2 = (dfar * dfar - self.L1 ** 2 - self.L2 ** 2) / (2 * self.L1 * self.L2)
            rich(ctx, [("cos θ", "mono", 42, RED), ("2", "mono", 26, RED, 11), (f" = {c2:.2f}  > 1", "mono", 42, RED)], 1130, p2,
                 alpha=ease_out((t - k["over1"]) / 0.4))
        if t >= k["nan"]:
            draw_text(ctx, "acos(…) = NaN", "mono", 46, RED, 1130, p3, scale=pop(t - k["nan"]), stroke=5)
        if t >= k["clamp"]:
            fill_round_rect(ctx, 730, p4 - 46, 800, 92, 18, (238, 248, 240), ease_out((t - k["clamp"]) / 0.4))
            rich(ctx, [("d = clamp(d, |L", "mono", 40, GREEN), ("1", "mono", 26, GREEN, 11), (" − L", "mono", 40, GREEN),
                       ("2", "mono", 26, GREEN, 11), ("|, L", "mono", 40, GREEN), ("1", "mono", 26, GREEN, 11),
                       (" + L", "mono", 40, GREEN), ("2", "mono", 26, GREEN, 11), (")", "mono", 40, GREEN)], 1130, p4,
                 alpha=ease_out((t - k["clamp"]) / 0.4))
        # pit 2: the knee can fold either way
        if t >= k["pit2"]:
            pill(ctx, 800, 770, "坑 2", RED, pop(t - k["pit2"]), size=44)
        if k["mantis"] <= t < k["pole"] + 0.6:
            draw_text(ctx, "螳螂腿！", "hand", 52, RED, 1130, 770, scale=pop(t - k["mantis"]), rot=-0.05, stroke=5)
        if t >= k["pole"]:
            px, py = hip[0] + 230, hip[1] + 90
            fa = pop(t - k["pole"])
            stroke(ctx, [(px, py + 50), (px, py - 50)], 1, INK, 5, alpha=min(1.0, fa))
            ctx.new_path()
            ctx.move_to(px, py - 50)
            ctx.line_to(px + 50 * fa, py - 35)
            ctx.line_to(px, py - 20)
            ctx.close_path()
            ctx.set_source_rgba(*rgb(GREEN, min(1.0, fa)))
            ctx.fill()
            stroke(ctx, [knee, (px, py)], 1, GREEN, 3, alpha=0.6 * min(1.0, fa), dash=[8, 8])
            pill(ctx, 1130, 885, "极向量：膝盖朝它弯", GREEN, fa, size=44)

    # ----- 4.6 / 4.7 FABRIK on the tongue -----
    def _plan_fabrik(self):
        k = self.k
        cx, cy, s = 330, 600, 130
        self.fb_cham = (cx, cy, s)
        root = (cx + 1.55 * s, cy)
        self.fb_root = root
        self.fb_L = 80.0
        self.fb_fly = (860, 380)
        init = [(root[0] + i * self.fb_L * math.cos(0.45), root[1] + i * self.fb_L * math.sin(0.45)) for i in range(7)]
        self.fb_init = init
        back, fwd = fabrik_steps(init, self.fb_fly, self.fb_L)
        self.fb_back, self.fb_fwd = back, fwd
        gap_b = max(0.3, min(0.5, (k["pulled"] - k["back"]) / 6.5))
        gap_f = max(0.3, min(0.5, (k["closer"] - k["fwd"]) / 6.5))
        self.t_back = [k["back"] + gap_b * (j + 0.5) for j in range(6)]
        self.t_fwd = [k["fwd"] + gap_f * (j + 0.5) for j in range(6)]
        # later iterations
        p = fwd[-1]
        self.fb_iters = [p]
        for _ in range(5):
            b, f = fabrik_steps(p, self.fb_fly, self.fb_L)
            p = f[-1]
            self.fb_iters.append(p)
        err = lambda q: math.hypot(q[-1][0] - self.fb_fly[0], q[-1][1] - self.fb_fly[1])
        self.fb_err = [err(init)] + [err(q) for q in self.fb_iters]

    def _fabrik_pose(self, t):
        k = self.k
        seq = [(k["fb_in"], self.fb_init), (k["pin_tip"], self.fb_back[0])]
        seq += [(tt, self.fb_back[j + 1]) for j, tt in enumerate(self.t_back)]
        seq += [(k["pin_root"], self.fb_fwd[0])]
        seq += [(tt, self.fb_fwd[j + 1]) for j, tt in enumerate(self.t_fwd)]
        seq += [(k["more"] + 0.6 * j, q) for j, q in enumerate(self.fb_iters[1:])]
        cur, prev, t0 = self.fb_init, self.fb_init, 0.0
        for ts, q in seq:
            if t >= ts:
                prev, cur, t0 = cur, q, ts
        return lerp_pts(prev, cur, ease_out((t - t0) / 0.28))

    def _fabrik_iter_count(self, t):
        k = self.k
        if t < self.t_fwd[-1]:
            return 0
        return 1 + sum(1 for j in range(5) if t >= k["more"] + 0.6 * j)

    def draw_fabrik(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["fb_in"], "多节舌头：FABRIK")
        cx, cy, s = self.fb_cham
        branch(ctx, 120, 640, cy + 0.98 * s)
        root = self.fb_root
        reach = 6 * self.fb_L
        fly = self.fb_fly
        if t >= k["compare"]:
            f = ease_io((t - k["compare"]) / 1.0)
            fly = (fly[0] + (1290 - fly[0]) * f, fly[1] + (230 - fly[1]) * f)
        if t < k["line"]:
            pts = self._fabrik_pose(t)
        else:
            d = math.atan2(fly[1] - root[1], fly[0] - root[0])
            straight = [(root[0] + i * self.fb_L * math.cos(d), root[1] + i * self.fb_L * math.sin(d)) for i in range(7)]
            pts = lerp_pts(self._fabrik_pose(t), straight, ease_io((t - k["line"]) / 0.6))
        mood = "calm"
        if k["pulled"] <= t < k["pass2"]:
            mood = "wow"
        if t >= k["closer"]:
            mood = "happy"
        if t >= k["compare"]:
            mood = "calm"
        if t >= k["wait"]:
            mood = "sad"
        out = chameleon(ctx, cx, cy, s, look_at=fly, t=t, mood=mood, mouth_open=1.0 if t >= k["six"] else 0.0)
        if t >= k["longer"]:
            a = ease_out((t - k["longer"]) / 0.5)
            ctx.new_path()
            ctx.arc(root[0], root[1], reach, -1.2, 0.9)
            ctx.set_source_rgba(*rgb(PURPLE, 0.7 * a))
            ctx.set_line_width(4)
            ctx.set_dash([14, 10])
            ctx.stroke()
            ctx.set_dash([])
            draw_text(ctx, "舌头总长", "hand", 38, PURPLE, root[0] + reach * math.cos(-0.9) + 70,
                      root[1] + reach * math.sin(-0.9) - 10, alpha=a)
        if t >= k["six"]:
            ta = ease_out((t - k["six"]) / 0.4)
            tongue(ctx, pts, alpha=ta)
            for i, (x, y) in enumerate(pts):
                ctx.new_path()
                ctx.arc(x, y, 9, 0, TAU)
                ctx.set_source_rgba(1, 1, 1, ta)
                ctx.fill_preserve()
                ctx.set_source_rgba(*rgb((150, 40, 60), ta))
                ctx.set_line_width(3)
                ctx.stroke()
        if t >= k["fan"]:
            fa = ease_out((t - k["fan"]) / 0.5)
            for j in (2, 3, 4):
                px, py = pts[j]
                dx, dy = pts[j][0] - pts[j - 1][0], pts[j][1] - pts[j - 1][1]
                base = math.atan2(dy, dx)
                ctx.new_path()
                ctx.move_to(px, py)
                ctx.arc(px, py, 60, base - 0.6, base + 0.6)
                ctx.close_path()
                ctx.set_source_rgba(*rgb(GREEN, 0.22 * fa))
                ctx.fill_preserve()
                ctx.set_source_rgba(*rgb(GREEN, 0.7 * fa))
                ctx.set_line_width(3)
                ctx.stroke()
        self._fly(ctx, fly[0] + 6 * math.sin(t * 7), fly[1] + 5 * math.cos(t * 9), t, 1.2)
        # step labels
        if t >= k["fabrik"]:
            pill(ctx, 1370, 100, "FABRIK · 2011", ORANGE, pop(t - k["fabrik"]), size=46)
        if t >= k["lines"]:
            draw_text(ctx, "不用三角函数，只沿直线摆点", "hand", 40, GREY, 1080, 210,
                      alpha=ease_out((t - k["lines"]) / 0.4) * (1 - ease_out((t - k["longer"] + 0.2) / 0.3)))
        if k["pass1"] <= t < k["compare"]:
            back = t < k["pass2"]
            lab = "第一趟：往回拉（舌尖按到苍蝇）" if back else "第二趟：往外拉（舌根按回嘴里）"
            col = BLUE if back else GREEN
            t0 = k["pass1"] if back else k["pass2"]
            pill(ctx, 1000, 295, lab, col, pop(t - t0), size=42)
        if k["pulled"] <= t < k["pin_root"] + 0.3:
            ctx.new_path()
            ctx.arc(root[0], root[1], 24, 0, TAU)
            ctx.set_source_rgba(*rgb(RED, 0.9))
            ctx.set_line_width(4)
            ctx.set_dash([8, 6])
            ctx.stroke()
            ctx.set_dash([])
            draw_text(ctx, "舌根被拽出来了！", "hand", 48, RED, root[0] + 40, root[1] + 120, scale=pop(t - k["pulled"]),
                      stroke=5)
        # error bars per pass
        if t >= self.t_fwd[-1] - 0.2 and t < k["compare"] + 0.5:
            ea = ease_out((t - self.t_fwd[-1] + 0.2) / 0.4) * (1 - ease_out((t - k["compare"]) / 0.5))
            x0, y0 = 960, 860
            draw_text(ctx, "舌尖离苍蝇还差", "hand", 38, INK, x0 + 230, 535, alpha=ea)
            n = self._fabrik_iter_count(t)
            emax = self.fb_err[0]
            for j in range(6):
                if j > n:
                    break
                h = 240 * self.fb_err[j] / emax
                col = GREY if j == 0 else (GREEN if self.fb_err[j] < 2 else ORANGE)
                fill_round_rect(ctx, x0 + j * 80, y0 - max(4, h), 52, max(4, h), 8, col, ea)
                draw_text(ctx, "前" if j == 0 else str(j), "hand", 34, GREY, x0 + j * 80 + 26, y0 + 30, alpha=ea)
                draw_text(ctx, f"{self.fb_err[j]:.0f}" if self.fb_err[j] >= 2 else f"{self.fb_err[j]:.1f}", "mono", 30, INK, x0 + j * 80 + 26, y0 - max(4, h) - 22, alpha=ea)
            draw_text(ctx, "趟", "hand", 34, GREY, x0 + 6 * 80 + 10, y0 + 30, alpha=ea)
        if k["tiny"] <= t < k["lim_in"] + 0.3:
            sticker(ctx, fly[0] + 60, fly[1] - 60, 28, "tick", pop(t - k["tiny"]), col=GREEN)
        if t >= k["fan"] and t < k["compare"]:
            pill(ctx, 1080, 405, "每趟拉完，把关节夹回扇形里", GREEN, pop(t - k["fan"]), size=40)
        if t >= k["line"]:
            pill(ctx, 1000, 460, "比舌头还远 → 伸直指过去", PURPLE, pop(t - k["line"]), size=42)
        if t >= k["wait"]:
            draw_text(ctx, "等它飞近一点…", "hand", 44, GREY, 640, 860, alpha=ease_out((t - k["wait"]) / 0.4))

    # ----- 4.8 back in the world: blend weight, then feet on stairs -----
    def _idle_tongue(self, root, s, t):
        return [(root[0] + 10 * i * math.cos(i * 0.9), root[1] + 6 + 8 * i * math.sin(i * 0.9) * 0.5) for i in range(7)]

    def draw_stairs(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0)
        self.veil(ctx, 0.85)
        # top: the blend weight w hands the tongue over from idle to IK
        cx, cy, s = 360, 330, 95
        branch(ctx, 160, 700, cy + 0.98 * s)
        fx, fy = 900 + 60 * math.cos(t * 1.1), 300 + 40 * math.sin(t * 1.9)
        w = 0.0
        if t >= k["w01"]:
            w = ease_io((t - k["w01"]) / 2.0)
        if t >= k["stairs"] + 1.0:
            w = 1.0 - ease_io((t - k["stairs"] - 1.0) / 1.2)
        out = chameleon(ctx, cx, cy, s, look_at=(fx, fy), t=t, mouth_open=w, mood="happy" if w > 0.95 else "calm")
        root = out["mouth"]
        L = (math.hypot(fx - root[0], fy - root[1]) + 30) / 6
        p = [(root[0] + i * L * 0.3, root[1] + i * 3) for i in range(7)]
        for _ in range(6):
            _, f = fabrik_steps(p, (fx, fy), L)
            p = f[-1]
        if w > 0.02:
            tongue(ctx, lerp_pts(self._idle_tongue(root, s, t), p, w), w=12)
        self._fly(ctx, fx, fy, t, 1.1)
        if t >= k["w"]:
            a = ease_out((t - k["w"]) / 0.4)
            ctx.push_group()
            draw_text(ctx, "w", "mono", 52, ORANGE, 1000, 160)
            x0, x1 = 1050, 1400
            stroke(ctx, [(x0, 160), (x1, 160)], 1, (205, 205, 212), 10)
            kx = x0 + (x1 - x0) * w
            stroke(ctx, [(x0, 160), (kx, 160)], 1, ORANGE, 10)
            ctx.new_path()
            ctx.arc(kx, 160, 17, 0, TAU)
            ctx.set_source_rgba(1, 1, 1)
            ctx.fill_preserve()
            ctx.set_source_rgba(*rgb(ORANGE))
            ctx.set_line_width(5)
            ctx.stroke()
            draw_text(ctx, "0 待机", "hand", 36, GREY, x0 - 10, 240, anchor="lm")
            draw_text(ctx, "1 IK 接管", "hand", 36, GREY, x1 + 10, 240, anchor="rm")
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(a)
        if t < k["stairs"] - 0.3:
            return
        # bottom: two little walkers on stairs
        a = ease_out((t - k["stairs"] + 0.3) / 0.5)
        for side, x0, title, col in [(0, 110, "只用关键帧", GREY), (1, 820, "关键帧 + 射线 + 两骨骼 IK", GREEN)]:
            if side == 1 and t < k["ray"] - 0.4:
                continue
            pa = a if side == 0 else ease_out((t - k["ray"] + 0.4) / 0.5)
            card(ctx, x0, 460, 640, 480, col, (255, 255, 255), pa, seed=60 + side)
            if pa <= 0:
                continue
            ctx.push_group()
            draw_text(ctx, title, "hand", 42, col, x0 + 320, 497)
            self._walker(ctx, t, x0, side)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(pa)
        if t >= k["rhythm"]:
            pill(ctx, 435, 1007, "关键帧 → 走路的韵律", BLUE, pop(t - k["rhythm"]), size=42)
        if t >= k["terrain"]:
            pill(ctx, 1135, 1007, "IK → 地形的高低", GREEN, pop(t - k["terrain"]), size=42)

    def _walker(self, ctx, t, x0, side):
        k = self.k
        sx0, step_w, step_h, base = x0 + 60, 105, 34, 905

        def ground(x):
            n = max(0, min(4, int((x - sx0) // step_w)))
            return base - n * step_h

        pts = [(sx0, base)]
        for n in range(5):
            pts += [(sx0 + n * step_w, base - n * step_h), (sx0 + (n + 1) * step_w, base - n * step_h)]
            if n < 4:
                pts.append((sx0 + (n + 1) * step_w, base - (n + 1) * step_h))
        pts += [(sx0 + 5 * step_w, base - 4 * step_h), (sx0 + 5 * step_w, base + 20), (sx0, base + 20)]
        ctx.new_path()
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ctx.set_source_rgba(*rgb((222, 205, 180)))
        ctx.fill_preserve()
        ctx.set_source_rgba(*rgb(BRANCH_DARK))
        ctx.set_line_width(4)
        ctx.stroke()
        hx = x0 + 320
        ph = TAU * 0.9 * t
        feet_x = [hx - 10 + 42 * math.sin(ph), hx - 10 + 42 * math.sin(ph + math.pi)]
        lifts = [22 * max(0.0, math.cos(ph)), 22 * max(0.0, math.cos(ph + math.pi))]
        Lb = 62.0
        if side == 0:
            hip_y = base - 3 * step_h - 2 * Lb + 8
            feet = [(fx, hip_y + 2 * Lb - 8 - l) for fx, l in zip(feet_x, lifts)]
        else:
            g = [ground(fx) for fx in feet_x]
            hip_y = max(g) - 2 * Lb + 14
            feet = [(fx, gg - l) for fx, gg, l in zip(feet_x, g, lifts)]
        hip = (hx, hip_y)
        knees = []
        for f in feet:
            kn, _ = two_bone(hip, f, Lb, Lb, bend=-1.0)
            knees.append(kn)
        bad = side == 0 and any(f[1] > ground(f[0]) + 4 for f in feet)
        person(ctx, hip, knees, feet, s=0.85, mood="wow" if bad else "happy", col=BLUE)
        if side == 0:
            for f in feet:
                if f[1] > ground(f[0]) + 4:
                    ctx.new_path()
                    ctx.arc(f[0] + 8, f[1], 22, 0, TAU)
                    ctx.set_source_rgba(*rgb(RED, 0.8))
                    ctx.set_line_width(4)
                    ctx.stroke()
            draw_text(ctx, "脚踩进台阶里", "hand", 38, RED, x0 + 150, 580, alpha=1.0 if bad else 0.35)
        else:
            if t >= k["ray"]:
                ra = ease_out((t - k["ray"]) / 0.4)
                for f in feet:
                    stroke(ctx, [(f[0], hip_y - 20), (f[0], ground(f[0]))], 1, GREEN, 4, alpha=ra, dash=[10, 8])
                    ctx.new_path()
                    ctx.arc(f[0], ground(f[0]), 8, 0, TAU)
                    ctx.set_source_rgba(*rgb(GREEN, ra))
                    ctx.fill()
            if t >= k["hit"]:
                draw_text(ctx, "射线撞到台阶 → 落脚点", "hand", 36, GREEN, x0 + 320, 580, alpha=ease_out((t - k["hit"]) / 0.4))
            if t >= k["only"]:
                draw_text(ctx, "只改两条腿", "hand", 36, INK, x0 + 530, 690, alpha=ease_out((t - k["only"]) / 0.4))


if __name__ == "__main__":
    run(Ep04, "ep04")
