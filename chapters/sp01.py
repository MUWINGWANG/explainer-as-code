"""Special episode · From lookup to learning: data-driven and learned animation (`sp01`).

Cold open (pond world -> what if rules cannot be written by hand?) -> three tiers (data-driven != AI) ->
tier 1: motion blending & retargeting with IK -> state-machine explosion -> tier 2: motion matching with a live
nearest-neighbour search + Learned Motion Matching -> tier 3a: physics characters + RL (Active Ragdoll clarification,
pure task reward goes weird, DeepMimic / AMP with mocap reward) -> tier 3b: motion diffusion models (MDM, vs Perlin
noise, offline vs real-time boundary) -> engineering boundary & hybrid pipeline -> three takeaways + special end card.

Usage:
  .venv/bin/python chapters/sp01.py --stills 5,40,90
  .venv/bin/python chapters/sp01.py --out build/sp01/sp01.mp4
"""

import functools
import json
import math
import sys
from pathlib import Path

import cairo
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.render.cute import dizzy_stars, person, sparkles, sticker, sweat
from pipeline.render.engine import (
    BLUE, FPS, GREEN, GREY, INK, ORANGE, RED, Chapter, Noise1D, stack, arrow, card, clamp01, draw_image, draw_text,
    ease_io, ease_out, fill_round_rect, jitter, line_pts, pil_to_surface, pill, pop, pop_soft, probe_cover,
    rect_pts, rgb, rich, run, stroke, text_size,
)
from pipeline.render.series import category_tag, page_title, recap_card
from pipeline.render.world import WORLD_CAM, World

TAU = 2 * math.pi
TEAL = (38, 152, 148)
TEAL_FILL = (232, 248, 246)
PURPLE = (140, 90, 190)
PURPLE_FILL = (243, 236, 250)
BLUE_FILL = (234, 241, 252)
ORANGE_FILL = (253, 240, 228)
GREEN_FILL = (238, 248, 240)
RED_FILL = (253, 236, 234)
CREAM = (252, 247, 232)


def two_bone(h, tgt, L1, L2, bend=1.0):
    """Analytic two-bone IK (reused from ep04): hip h -> knee -> foot toward tgt."""
    dx, dy = tgt[0] - h[0], tgt[1] - h[1]
    d = math.hypot(dx, dy) or 1e-6
    dc = min(max(d, abs(L1 - L2) + 1e-3), L1 + L2 - 1e-3)
    a = math.acos(max(-1.0, min(1.0, (L1 * L1 + dc * dc - L2 * L2) / (2 * L1 * dc))))
    th = math.atan2(dy, dx) + bend * a
    knee = (h[0] + L1 * math.cos(th), h[1] + L1 * math.sin(th))
    foot = (h[0] + dx / d * dc, h[1] + dy / d * dc)
    return knee, foot


def build_motion_db():
    """Real synthetic mocap clip database for live Motion Matching nearest-neighbour lookup.

    Each clip defines a characteristic velocity vector (vx, vy) and curvature (turn rate) so that
    given a live query (current velocity + future trajectory samples at 0.3 s and 0.6 s), we compute
    the actual weighted squared Euclidean cost across all clips every frame and pick the argmin.
    """
    specs = [
        ("待机", 0.0, 0.0, 0.0),
        ("慢走", 0.55, 0.0, 0.0),
        ("快走", 0.95, 0.0, 0.0),
        ("小跑", 1.35, 0.0, 0.0),
        ("左转", 0.80, -0.75, -1.6),
        ("右转", 0.80, 0.75, 1.6),
        ("急停", 0.15, 0.0, 0.0),
        ("横移", 0.10, -0.85, 0.0),
    ]
    db = []
    for name, vx, vy, turn in specs:
        # feature vector: [vx, vy, traj0.3_x, traj0.3_y, traj0.6_x, traj0.6_y]
        a1, a2 = turn * 0.3, turn * 0.6
        spd = math.hypot(vx, vy)
        ang0 = math.atan2(vy, vx) if spd > 1e-3 else 0.0
        t1x, t1y = spd * 0.3 * math.cos(ang0 + a1), spd * 0.3 * math.sin(ang0 + a1)
        t2x, t2y = t1x + spd * 0.3 * math.cos(ang0 + a2), t1y + spd * 0.3 * math.sin(ang0 + a2)
        feat = np.array([vx, vy, t1x, t1y, t2x, t2y], dtype=float)
        db.append({"name": name, "vx": vx, "vy": vy, "turn": turn, "feat": feat})
    return db


def query_motion(t_local):
    """Smoothly changing player joystick trajectory query at time t_local."""
    # cycle through walk -> run -> turn left -> sharp turn right -> brake -> strafe
    segs = [
        (0.0, 2.2, (0.60, 0.0, 0.0)),
        (2.2, 4.4, (1.25, 0.05, 0.1)),
        (4.4, 7.0, (0.82, -0.72, -1.5)),
        (7.0, 9.6, (0.78, 0.72, 1.5)),
        (9.6, 12.0, (0.12, 0.0, 0.0)),
        (12.0, 15.0, (0.12, -0.82, 0.0)),
    ]
    u = t_local % 15.0
    for a, b, val in segs:
        if a <= u < b:
            vx, vy, turn = val
            break
    else:
        vx, vy, turn = 0.6, 0.0, 0.0
    # gentle continuous wiggle so costs move organically
    vx += 0.06 * math.sin(t_local * 2.1)
    vy += 0.06 * math.cos(t_local * 1.7)
    spd = math.hypot(vx, vy)
    ang0 = math.atan2(vy, vx) if spd > 1e-3 else 0.0
    t1x, t1y = spd * 0.3 * math.cos(ang0 + turn * 0.3), spd * 0.3 * math.sin(ang0 + turn * 0.3)
    t2x, t2y = t1x + spd * 0.3 * math.cos(ang0 + turn * 0.6), t1y + spd * 0.3 * math.sin(ang0 + turn * 0.6)
    return np.array([vx, vy, t1x, t1y, t2x, t2y], dtype=float)


def eval_mm_costs(db, q):
    """Weighted squared distance between query q and every clip in db (live calculation)."""
    w = np.array([1.2, 1.2, 1.8, 1.8, 2.2, 2.2])
    costs = [float(np.sum(w * (item["feat"] - q) ** 2)) for item in db]
    best = int(np.argmin(costs))
    return costs, best


ART = Path(__file__).resolve().parents[1] / "assets/illustrations/sp01"
OUTLINE = (62, 52, 46)


@functools.lru_cache(maxsize=None)
def art(name):
    """Transparent part cut by pipeline/images/prep_sp01.py."""
    return pil_to_surface(Image.open(ART / f"{name}.png"))


def _seg(ctx, a, b, width, col, alpha=1.0):
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for w, c in ((width + 6, OUTLINE), (width, col)):
        ctx.new_path()
        ctx.move_to(*a)
        ctx.line_to(*b)
        ctx.set_line_width(w)
        ctx.set_source_rgba(*rgb(c, alpha))
        ctx.stroke()
    ctx.restore()


def _ball(ctx, x, y, r, col, alpha=1.0):
    ctx.new_path()
    ctx.arc(x, y, r, 0, TAU)
    ctx.set_source_rgba(*rgb(col, alpha))
    ctx.fill_preserve()
    ctx.set_source_rgba(*rgb(OUTLINE, alpha))
    ctx.set_line_width(2.5)
    ctx.stroke()


def _part(ctx, name, x, y, width, rot=0.0, alpha=1.0):
    surf = art(name)
    draw_image(ctx, surf, x, y, scale=width / surf.get_width(), rot=rot, alpha=alpha)


@functools.lru_cache(maxsize=None)
def _anchors():
    return json.loads((ART / "chibi_anchors.json").read_text(encoding="utf-8"))


def _bone_piece(ctx, name, a, b, width_k, alpha=1.0):
    """Lay chibi piece `name` so its two anchors land on a and b: width scaled by width_k, length stretched to fit."""
    (tx, ty), (bx, by) = _anchors()[name]
    surf = art(f"chibi_{name}")
    pang = math.atan2(by - ty, bx - tx)
    plen = math.hypot(bx - tx, by - ty) or 1.0
    bang = math.atan2(b[1] - a[1], b[0] - a[0])
    blen = math.hypot(b[0] - a[0], b[1] - a[1])
    ctx.save()
    ctx.translate(*a)
    ctx.rotate(bang - math.pi / 2)
    ctx.scale(width_k, blen / plen)
    ctx.rotate(-(pang - math.pi / 2))
    ctx.translate(-tx, -ty)
    ctx.set_source_surface(surf, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint_with_alpha(alpha)
    ctx.restore()


CHIBI_HEADS = ("calm", "happy", "dizzy", "surprised")
CHIBI_L = (52.0, 44.0)  # thigh and shin in units of s, in the proportion of the cut pieces


def chibi(ctx, hip, knees, feet, s=1.0, mood="calm", alpha=1.0, arms=(0.35, -0.35), t=0.0, tilt=0.0):
    """Chibi Miku cut from the gpt-image-2 sheets: every piece laid along a bone the caller (IK) has solved.

    arms are the two upper-arm angles from straight down; the far arm is part of the torso art and only the near
    one moves. The twin tail swings on a lagging sine so it trails the body.
    """
    hx, hy = hip
    k = 0.30 * s  # piece pixels -> screen
    neck = (hx + 6 * s + 60 * s * math.sin(tilt), hy - 62 * s)
    # twin tail, hanging from the back of the head
    root = (neck[0] - 26 * s, neck[1] - 74 * s)
    sw = 0.18 * math.sin(t * 3.1 - 0.8) + 0.25 * math.sin(tilt)
    _bone_piece(ctx, "tail", root, (root[0] - 150 * s * math.sin(0.12 + sw), root[1] + 150 * s * math.cos(sw)),
                0.42 * s, alpha)
    for kn, f in zip(knees, feet):
        _bone_piece(ctx, "leg_thigh", hip, kn, k, alpha)
        _bone_piece(ctx, "leg_shin", kn, f, k, alpha)
    torso = art("chibi_torso")
    draw_image(ctx, torso, hx + 2 * s, hy - 14 * s, scale=0.27 * s, rot=tilt, anchor=(0.52, 0.97), alpha=alpha)
    skirt = art("chibi_skirt")
    draw_image(ctx, skirt, hx, hy - 20 * s, scale=0.27 * s, rot=tilt * 0.6, anchor=(0.5, 0.08), alpha=alpha)
    sh = (neck[0] + 4 * s, neck[1] + 10 * s)
    ang = arms[0]
    elbow = (sh[0] + 11 * s * math.sin(ang), sh[1] + 11 * s * math.cos(ang))
    fa = ang + 0.3
    hand = (elbow[0] + 56 * s * math.sin(fa), elbow[1] + 56 * s * math.cos(fa))
    _bone_piece(ctx, "arm_fore", elbow, hand, 0.24 * s, alpha)
    _bone_piece(ctx, "arm_upper", sh, elbow, 0.24 * s, alpha)
    head = art(f"chibi_head_{mood if mood in CHIBI_HEADS else 'calm'}")
    wob = 0.12 * math.sin(t * 9) if mood == "dizzy" else 0.0
    draw_image(ctx, head, neck[0], neck[1] + 8 * s, scale=120 * s / head.get_width(), rot=tilt + wob,
               anchor=(0.5, 0.92), alpha=alpha)


ACT_NAVY = (60, 86, 122)
ACT_SKIN = (249, 201, 153)


def _dot(ctx, x, y, r, alpha=1.0):
    ctx.new_path()
    ctx.arc(x, y, r, 0, TAU)
    ctx.set_source_rgba(*rgb((255, 255, 255), alpha))
    ctx.fill()


def actor(ctx, hip, knees, feet, s=1.0, alpha=1.0, arms=(0.35, -0.35)):
    """Motion-capture actor in a marker suit, side view: sheet-cut head, torso and pelvis on code-drawn limbs."""
    hx, hy = hip
    sh = (hx, hy - 96 * s)
    for ang in arms:
        elbow = (sh[0] + 34 * s * math.sin(ang), sh[1] + 34 * s * math.cos(ang))
        fa = ang + 0.45
        hand = (elbow[0] + 30 * s * math.sin(fa), elbow[1] + 30 * s * math.cos(fa))
        _seg(ctx, sh, elbow, 12 * s, ACT_NAVY, alpha)
        _seg(ctx, elbow, hand, 11 * s, ACT_NAVY, alpha)
        _ball(ctx, *hand, 6.5 * s, ACT_SKIN, alpha)
        _dot(ctx, *elbow, 2.6 * s, alpha)
    for k, f in zip(knees, feet):
        _seg(ctx, hip, k, 15 * s, ACT_NAVY, alpha)
        _seg(ctx, k, f, 14 * s, ACT_NAVY, alpha)
        _seg(ctx, f, (f[0] + 15 * s, f[1] + 1), 11 * s, ACT_NAVY, alpha)
        _dot(ctx, *k, 3 * s, alpha)
        _dot(ctx, f[0] + 2 * s, f[1] - 3 * s, 2.6 * s, alpha)
    _part(ctx, "actor_pelvis", hx, hy - 8 * s, 40 * s, alpha=alpha)
    _part(ctx, "actor_torso", hx - 2 * s, hy - 68 * s, 44 * s, alpha=alpha)
    _part(ctx, "actor_head", hx + 4 * s, hy - 140 * s, 64 * s, alpha=alpha)


def _stick_walk(ctx, cx, ground_y, phase, stride, height=130.0, s=0.68, col=BLUE, mood="calm",
                ik_ground=None, lift_y=0.0, who="person", t=0.0):
    """Little walker (cute.person, the mocap actor or chibi Miku); optionally clamps feet to ik_ground via two-bone IK."""
    L1, L2 = (CHIBI_L[0] * s, CHIBI_L[1] * s) if who == "chibi" else (48 * s, 48 * s)
    hip = (cx, ground_y - height * s + lift_y + 6 * s * abs(math.sin(phase)))
    knees, feet = [], []
    for ph in (phase, phase + math.pi):
        fx = cx + stride * s * math.sin(ph)
        fy = ground_y - max(0.0, math.cos(ph)) * 22 * s + lift_y
        if ik_ground is not None:
            fy = min(fy, ik_ground)
            if math.cos(ph) <= 0.15:
                fy = ik_ground
        k_pt, f_pt = two_bone(hip, (fx, fy), L1, L2, bend=-1.0)
        knees.append(k_pt)
        feet.append(f_pt)
    swing = 0.55 * math.sin(phase) * min(1.0, stride / 50)
    if who == "actor":
        actor(ctx, hip, knees, feet, s=s, arms=(swing, -swing))
    elif who == "chibi":
        chibi(ctx, hip, knees, feet, s=s, mood=mood, arms=(swing, -swing), t=t)
    else:
        person(ctx, hip, knees, feet, s=s, mood=mood, col=col)


class Sp01(Chapter):
    SCENES = {
        "world": "draw_world",
        "tiers": "draw_tiers",
        "reuse": "draw_reuse",
        "state": "draw_state",
        "mm": "draw_mm",
        "rl": "draw_rl",
        "diff": "draw_diff",
        "bound": "draw_bound",
        "recap": "draw_recap",
    }
    SCENE_CAM = {}
    TAIL = 5.0
    FADE_OUT = 0.8
    TEXT_SCALE, LEAD_K, MIN_TEXT = 1.15, 1.0, (29, 34)   # bigger text, roomier lines (user request)

    def setup(self):
        tl, c = self.tl, self.cue
        self.SCENE_CAM = {}
        self.k = k = {
            # world
            "w_in": tl.start["s0_open"],
            "words": c("s0_open", "几个大词"),
            "premise": c("s0_open", "亲手写出来的"),
            "mush": c("s0_open", "蘑菇跑弹簧"),
            "cham": c("s0_open", "变色龙算三角形"),
            "fish": c("s0_open", "鱼群看九宫格"),
            "cant": c("s0_open", "写不出公式"),
            "data": c("s0_open", "数据出场了"),
            # tiers
            "ti_in": tl.start["s1_tiers"],
            "notai": c("s1_tiers", "两回事"),
            "three": c("s1_tiers", "分成三档"),
            "t1": c("s1_tiers", "第一档叫直接复用"),
            "t1_no": c("s1_tiers", "压根不训练"),
            "t2": c("s1_tiers", "第二档叫检索拼接"),
            "t2_mm": c("s1_tiers", "动作匹配"),
            "t2_yr": c("s1_tiers", "二零一六年"),
            "t3": c("s1_tiers", "第三档学成函数"),
            "t3_ai": c("s1_tiers", "真正轮到 AI"),
            "t3_ex": c("s1_tiers", "强化学习和扩散模型"),
            "journey": c("s1_tiers", "从查库一路走到学出来"),
            # reuse
            "re_in": tl.start["s2_reuse"],
            "note": c("s2_reuse", "片段处理"),
            "blend": c("s2_reuse", "从慢走切到快跑"),
            "alpha": c("s2_reuse", "权重 α"),
            "tall": c("s2_reuse", "一米八演员"),
            "fail": c("s2_reuse", "立刻翻车"),
            "retarget": c("s2_reuse", "重定向"),
            "ik": c("s2_reuse", "第四集学过的 IK"),
            "helper": c("s2_reuse", "给数据打下手"),
            # state
            "st_in": tl.start["s3_state"],
            "studio": c("s3_state", "动捕棚里"),
            "stick": c("s3_state", "玩家手里的摇杆"),
            "fsm": c("s3_state", "画状态机"),
            "clean": c("s3_state", "还挺清爽"),
            "more": c("s3_state", "可动作一多"),
            "n2": c("s3_state", "状态数的平方"),
            "c380": c("s3_state", "三百八十条"),
            "crash": c("s3_state", "一起崩溃"),
            # mm
            "mm_in": tl.start["s4_mm_a"],
            "yr16": c("s4_mm_a", "二零一六年"),
            "mm_name": c("s4_mm_a", "动作匹配"),
            "db": c("s4_mm_a", "铺成一大张库"),
            "traj": c("s4_mm_a", "未来轨迹"),
            "cost": c("s4_mm_a", "算出一个代价"),
            "live": c("s4_mm_a", "现场真算"),
            "turn": c("s4_mm_a", "摇杆一拐弯"),
            "mm_b": tl.start["s4_mm_b"],
            "layer": c("s4_mm_b", "换了一层"),
            "like": c("s4_mm_b", "两个状态像不像"),
            "mem": c("s4_mm_b", "占的内存就越多"),
            "lmm": c("s4_mm_b", "Learned Motion Matching"),
            "enter3": c("s4_mm_b", "正式进入第三档"),
            # rl
            "rl_in": tl.start["s5_rl_a"],
            "rag": c("s5_rl_a", "Active Ragdoll"),
            "pd": c("s5_rl_a", "PD 控制器"),
            "rl": c("s5_rl_a", "强化学习上场"),
            "reward": c("s5_rl_a", "只写奖励函数"),
            "mil": c("s5_rl_a", "摔上几百万次"),
            "rl_b": tl.start["s5_rl_b"],
            "pit": c("s5_rl_b", "踩一个坑"),
            "weird": c("s5_rl_b", "极其鬼畜"),
            "fix": c("s5_rl_b", "动捕数据也接进奖励里"),
            "dm": c("s5_rl_b", "DeepMimic"),
            "amp": c("s5_rl_b", "AMP"),
            "push": c("s5_rl_b", "被推了一把"),
            "retire": c("s5_rl_b", "依然没退休"),
            # diff
            "df_in": tl.start["s6_diff"],
            "mdm": c("s6_diff", "MDM"),
            "cond": c("s6_diff", "挥手打招呼"),
            "gauss": c("s6_diff", "高斯白噪声"),
            "denoise": c("s6_diff", "一步步去噪"),
            "wave": c("s6_diff", "连贯的挥手动作"),
            "perlin": c("s6_diff", "Perlin 噪声"),
            "nostruct": c("s6_diff", "什么结构都没有"),
            "offline": c("s6_diff", "离线生成片段"),
            "lag": c("s6_diff", "去噪延迟高"),
            # bound
            "bd_in": tl.start["s7_bound"],
            "mix": c("s7_bound", "混着用"),
            "hand_pro": c("s7_bound", "手写规则胜在"),
            "data_pro": c("s7_bound", "数据与学习型刚好相反"),
            "pipe": c("s7_bound", "现代游戏常见的一条管线"),
            "p_off": c("s7_bound", "离线用动捕"),
            "p_run": c("s7_bound", "运行时用动作匹配"),
            "p_ik": c("s7_bound", "第四集的 IK"),
            "p_sp": c("s7_bound", "第二集的弹簧"),
            "arena": c("s7_bound", "物理引擎搭出来的考场"),
            "base": c("s7_bound", "实时后处理的底子"),
            # recap
            "rc_in": tl.start["s8_recap"],
            "rc_3": c("s8_recap", "记住三件事"),
            "r1": c("s8_recap", "第一，"),
            "r1b": c("s8_recap", "前两档压根不训练"),
            "r2": c("s8_recap", "第二，"),
            "r2b": c("s8_recap", "变成写怎么算像不像"),
            "r3": c("s8_recap", "第三，"),
            "r3b": c("s8_recap", "前六集的手写规则负责"),
            "done": c("s8_recap", "两块拼图"),
            "bye": c("s8_recap", "我们番外完"),
        }

        self.world = World(tl.total, tongue_times=[k["cham"] + 0.3], pokes=[(k["mush"], 1.5)])
        self.db = build_motion_db()
        self.noise = Noise1D(19)
        rng = np.random.default_rng(42)
        self.gpts = rng.normal(0, 1, (80, 2))

        self.SCENE_CAM.update({
            "world": WORLD_CAM,
            "tiers": self.fit(110, 30, 1510, 960),
            "reuse": self.fit(110, 30, 1510, 960),
            "state": self.fit(110, 30, 1510, 960),
            "mm": self.fit(110, 30, 1510, 960),
            "rl": self.fit(110, 30, 1510, 960),
            "diff": self.fit(110, 30, 1510, 960),
            "bound": self.fit(110, 30, 1510, 960),
            "recap": self.fit(110, 30, 1510, 960),
        })

        ev = self.events
        for key in ["words", "t1", "t2", "t3", "blend", "retarget", "fsm", "yr16", "db", "layer", "lmm",
                    "rag", "rl", "mdm", "cond", "perlin", "offline", "hand_pro", "data_pro",
                    "p_off", "p_run", "p_ik", "p_sp", "r1", "r2", "r3"]:
            ev.append((k[key], "pop", 0.38))
        for key in ["alpha", "cost", "reward", "denoise", "rc_3"]:
            ev.append((k[key], "pen", 0.3))
        for key in ["t1_no", "t2_yr", "r1b", "r2b", "r3b", "turn"]:
            ev.append((k[key], "tick", 0.32))
        ev += [
            (k["cant"], "whoosh_s", 0.38), (k["data"], "ding", 0.45),
            (k["t3_ai"], "ding", 0.4), (k["fail"], "boing", 0.45), (k["ik"], "ding", 0.45),
            (k["c380"], "boom", 0.25), (k["crash"], "boing", 0.4),
            (k["enter3"], "ding", 0.45), (k["weird"], "boing", 0.45), (k["dm"], "ding", 0.45),
            (k["wave"], "ding", 0.4), (k["base"], "ding", 0.45),
            (k["bye"], "whoosh_s", 0.45), (k["bye"] + 0.25, "ding", 0.5),
        ]

    def schedule(self):
        k = self.k
        return sorted([
            (0.9, "happy"), (k["premise"], "point"), (k["cant"], "think"), (k["data"], "happy"),
            (k["ti_in"] - 0.5, "front"), (k["notai"], "point"), (k["t1"], "look"), (k["t2"], "look"),
            (k["t3_ai"], "point"), (k["journey"], "happy"),
            (k["re_in"] - 0.5, "front"), (k["blend"], "look"), (k["fail"], "surprised"), (k["ik"], "happy"),
            (k["st_in"] - 0.5, "think"), (k["fsm"], "look"), (k["more"], "point"), (k["c380"], "surprised"),
            (k["mm_in"] - 0.5, "front"), (k["yr16"], "point"), (k["live"], "look"), (k["turn"], "happy"),
            (k["mm_b"], "think"), (k["layer"], "point"), (k["lmm"], "look"), (k["enter3"], "happy"),
            (k["rl_in"] - 0.5, "front"), (k["rag"], "point"), (k["reward"], "look"), (k["rl_b"], "think"),
            (k["weird"], "surprised"), (k["dm"], "happy"), (k["push"], "look"),
            (k["df_in"] - 0.5, "front"), (k["mdm"], "point"), (k["denoise"], "look"), (k["perlin"], "point"),
            (k["offline"], "think"),
            (k["bd_in"] - 0.5, "think"), (k["mix"], "point"), (k["pipe"], "look"), (k["base"], "happy"),
            (k["rc_in"] - 0.5, "front"), (k["r1"], "point"), (k["r2"], "look"), (k["r3"], "point"),
            (k["done"], "happy"), (k["bye"], "happy"),
        ], key=lambda p: p[0])

    def draw_overlay(self, ctx, t):
        k = self.k
        a = ease_out((t - k["ti_in"] + 0.2) / 0.5) * (1 - ease_out((t - k["bye"] + 0.3) / 0.4))
        category_tag(ctx, a, "番外篇", "数据驱动与学习型", TEAL)

    def _title(self, ctx, t, t0, text, tag="番外篇", col=TEAL):
        page_title(ctx, t, t0 - 0.5, tag, col, text)

    def _veil(self, ctx, a):
        if a <= 0:
            return
        ctx.push_group()
        self.draw_board(ctx)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)

    # ----- 0. cold open -----
    # 版面：像素小世界全屏；开场标题 A2-B5；薄雾后三张手写规则胶囊 B1-B6；问题卡 C2-D5
    def draw_world(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0 + 0.03 * min(1.0, t / 18))
        lock = 1 - ease_out((t - k["premise"] + 0.2) / 0.5)
        if lock > 0:
            ty, py = stack(230, [136, 69])
            draw_text(ctx, "程序化动画", "hand", 136, BLUE, 880, ty, scale=pop(t - 0.4), alpha=lock, stroke=8)
            if t > 0.9:
                ctx.push_group()
                pill(ctx, 880, py, "合集 · 番外篇", TEAL, pop(t - 0.9), size=46)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(lock)
        v = ease_out((t - k["premise"] + 0.3) / 0.6)
        self._veil(ctx, 0.88 * v)
        if t >= k["premise"]:
            draw_text(ctx, "前六集的前提：规则由人亲手写出来", "hand", 54, INK, 880, 240,
                      reveal=ease_out((t - k["premise"]) / 0.7))
        for key, x, txt, col in [
            ("mush", 300, "蘑菇：弹簧方程", BLUE),
            ("cham", 760, "变色龙：三角形 IK", ORANGE),
            ("fish", 1260, "鱼群：九宫格 Boids", PURPLE),
        ]:
            if t >= k[key]:
                pill(ctx, x, 370, txt, col, pop(t - k[key]), size=42)
        if t >= k["cant"]:
            s = pop_soft(t - k["cant"])
            card(ctx, 300, 470, 1160, 280, ORANGE, ORANGE_FILL, s, seed=5)
            yc1, yc2 = stack(540, [56, 40], 0.9)
            draw_text(ctx, "要是动作复杂到，人写不出公式呢？", "hand", 56, ORANGE, 880, yc1, scale=s)
            draw_text(ctx, "格斗连招 · 碎石急停转身 · 全身真实韵律", "hand", 40, INK, 880, yc2,
                      alpha=ease_out((t - k["cant"] - 0.5) / 0.4))
        if t >= k["data"]:
            s = pop(t - k["data"])
            pill(ctx, 880, 825, "从查库到学出来：数据驱动与学习型", TEAL, s, size=50)
            sparkles(ctx, 1450, 815, 55, t - k["data"], alpha=min(1.0, s), n=4)

    # ----- 1. three tiers: data-driven != AI -----
    # 版面：标题 A1-A6；三张并列大卡 B1-C6；下方两组归类横条 D1-D6
    def draw_tiers(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["ti_in"], "数据驱动 ≠ 人工智能")
        if t >= k["notai"]:
            pill(ctx, 1380, 112, "按数据怎么用，分三档", ORANGE, pop(t - k["notai"]), size=38)

        specs = [
            ("t1", 70, 440, BLUE, BLUE_FILL, "第一档", "直接复用", "动作混合 · 重定向", "不训练", "t1_no"),
            ("t2", 565, 440, TEAL, TEAL_FILL, "第二档", "检索拼接", "动作匹配（2016 已商用）", "不训练", "t2_yr"),
            ("t3", 1060, 440, ORANGE, ORANGE_FILL, "第三档", "学成函数", "强化学习 · 扩散模型", "真正训练模型 · AI", "t3_ai"),
        ]
        for i, (key, x, w, col, fill, tier, name, ex, badge, bkey) in enumerate(specs):
            if t < k[key]:
                continue
            s = pop_soft(t - k[key])
            y = 250
            h = 470
            card(ctx, x, y, w, h, col, fill, s, seed=10 + i * 5)
            pill(ctx, x + w / 2, y + 58, tier, col, s, size=40)
            draw_text(ctx, name, "hand", 58, col, x + w / 2, y + 165, scale=s)
            draw_text(ctx, ex, "hand", 30, INK, x + w / 2, y + 270, alpha=ease_out((t - k[key] - 0.25) / 0.4))
            if t >= k[bkey]:
                bcol = RED if i == 2 else GREY
                pill(ctx, x + w / 2, y + h - 62, badge, bcol, pop(t - k[bkey]), size=38)
            if i > 0 and t >= k[key]:
                arrow(ctx, x - 44, 470, x - 8, 470, ease_out((t - k[key]) / 0.4), GREY, 6, seed=20 + i, head=16)

        if t >= k["t2_yr"]:
            a = ease_out((t - k["t2_yr"]) / 0.5)
            fill_round_rect(ctx, 70, 765, 935, 90, 18, BLUE_FILL, a)
            stroke(ctx, rect_pts(70, 765, 935, 90, 18), a, BLUE, 4)
            draw_text(ctx, "前两档：拿现成动作来用（不训练）", "hand", 40, BLUE, 537, 810, alpha=a)
        if t >= k["t3_ex"]:
            a = ease_out((t - k["t3_ex"]) / 0.5)
            fill_round_rect(ctx, 1060, 765, 440, 90, 18, ORANGE_FILL, a)
            stroke(ctx, rect_pts(1060, 765, 440, 90, 18), a, ORANGE, 4)
            draw_text(ctx, "第三档：训练神经网络", "hand", 36, ORANGE, 1280, 810, alpha=a)
        if t >= k["journey"]:
            draw_text(ctx, "今天沿着三档：从查库 → 走到学出来", "hand", 46, INK, 785, 940,
                      reveal=ease_out((t - k["journey"]) / 0.6))

    # ----- 2. tier 1: blending and retargeting -----
    # 版面：标题 A1-A6；左卡（动作混合）B1-D3；右卡（重定向 + IK）B4-D6
    def draw_reuse(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["re_in"], "第一档 · 直接复用", tag="第一档", col=BLUE)
        if t >= k["note"]:
            pill(ctx, 1340, 112, "动画片段处理 · 数据接管的起点", GREY, pop(t - k["note"]), size=30)

        # Left card: motion blending
        if t >= k["blend"] - 0.5:
            s = pop_soft(t - (k["blend"] - 0.5))
            card(ctx, 100, 190, 660, 720, BLUE, (255, 255, 255), s, seed=31)
            draw_text(ctx, "动作混合", "hand", 52, BLUE, 430, 250, scale=s)
            alpha_val = 0.5 - 0.5 * math.cos(max(0.0, t - k["blend"]) * 0.9)
            ground_y = 600
            stroke(ctx, line_pts(160, ground_y, 700, ground_y), 1, (160, 125, 90), 8)
            stride = 32 + 54 * alpha_val
            speed = 4.5 + 5.0 * alpha_val
            _stick_walk(ctx, 430, ground_y, t * speed, stride, height=130, s=0.72, col=BLUE, mood="happy",
                        who="chibi", t=t)
            # slider
            sx0, sx1, sy = 215, 645, 735
            stroke(ctx, [(sx0, sy), (sx1, sy)], 1, GREY, 8)
            kx = sx0 + (sx1 - sx0) * alpha_val
            ctx.new_path()
            ctx.arc(kx, sy, 18, 0, TAU)
            ctx.set_source_rgba(*rgb(ORANGE))
            ctx.fill()
            draw_text(ctx, "走", "hand", 36, GREY, sx0 - 38, sy)
            draw_text(ctx, "跑", "hand", 36, GREY, sx1 + 38, sy)
            draw_text(ctx, f"α = {alpha_val:.2f}", "mono", 38, ORANGE, kx, sy - 75)
            if t >= k["alpha"]:
                a = ease_out((t - k["alpha"]) / 0.5)
                fill_round_rect(ctx, 130, 805, 600, 85, 16, BLUE_FILL, a)
                draw_text(ctx, "姿势 = (1 − α)·走 + α·跑", "mono", 40, BLUE, 430, 847, alpha=a)

        # Right card: retargeting + IK
        if t >= k["tall"] - 0.3:
            s = pop_soft(t - (k["tall"] - 0.3))
            card(ctx, 820, 190, 660, 720, ORANGE, (255, 255, 255), s, seed=37)
            draw_text(ctx, "动作重定向", "hand", 52, ORANGE, 1150, 250, scale=s)
            gy = 635
            stroke(ctx, line_pts(880, gy, 1420, gy), 1, (160, 125, 90), 8)
            ph = t * 5.2
            # Tall actor on left
            _stick_walk(ctx, 1010, gy, ph, 46, height=138, s=0.82, col=BLUE, mood="calm", ik_ground=gy,
                        who="actor")
            draw_text(ctx, "1.8 m 演员", "hand", 34, GREY, 1010, 700)
            arrow(ctx, 1100, 480, 1200, 480, ease_out((t - k["tall"]) / 0.5), GREY, 6, seed=3, head=18)
            # Short character on right: floats before IK, lands solidly after IK
            fixed = t >= k["ik"]
            if fixed:
                _stick_walk(ctx, 1290, gy, ph, 38, height=120, s=0.58, col=GREEN, mood="happy", ik_ground=gy,
                            who="chibi", t=t)
                draw_text(ctx, "Q 版角色", "hand", 34, GREEN, 1290, 700)
                pill(ctx, 1150, 810, "比例缩放 + 第 4 集 IK 钉住脚", GREEN, pop(t - k["ik"]), size=34)
            else:
                _stick_walk(ctx, 1290, gy, ph, 46, height=138, s=0.58, col=RED, mood="surprised", lift_y=-46,
                            who="chibi", t=t)
                draw_text(ctx, "Q 版角色", "hand", 34, RED, 1290, 700)
                if t >= k["fail"]:
                    draw_text(ctx, "悬空 / 穿地！", "hand", 46, RED, 1290, 372, scale=pop(t - k["fail"]),
                              rot=-0.05, stroke=6)
                    stroke(ctx, [(1230, gy - 2), (1350, gy - 2)], 1, RED, 4, dash=[8, 6])

        if t >= k["helper"]:
            draw_text(ctx, "前六集的手写规则，已经开始给数据打下手", "hand", 40, TEAL, 790, 965,
                      alpha=ease_out((t - k["helper"]) / 0.5))

    def _studio(self, ctx, t):
        """Motion-capture studio art and the question it raises, gone before the state machine is drawn."""
        k = self.k
        a = 1 - ease_out((t - k["fsm"] + 0.45) / 0.45)
        if t < k["studio"] - 0.3 or a <= 0:
            return
        s = pop_soft(t - (k["studio"] - 0.3))
        x, y, w, h = 130, 185, 860, 680
        ctx.push_group()
        card(ctx, x, y, w, h, TEAL, (255, 255, 255), s, seed=47)
        if s > 0:
            ctx.save()
            ctx.translate(x + w / 2, y + h / 2)
            ctx.scale(s, s)
            ctx.translate(-x - w / 2, -y - h / 2)
            ix, iy, iw, ih, r = x + 12, y + 12, w - 24, h - 24, 12
            ctx.new_sub_path()
            ctx.arc(ix + iw - r, iy + r, r, -math.pi / 2, 0)
            ctx.arc(ix + iw - r, iy + ih - r, r, 0, math.pi / 2)
            ctx.arc(ix + r, iy + ih - r, r, math.pi / 2, math.pi)
            ctx.arc(ix + r, iy + r, r, math.pi, 1.5 * math.pi)
            ctx.close_path()
            ctx.clip()
            surf = art("mocap_studio")
            sc = max(iw / surf.get_width(), ih / surf.get_height())
            draw_image(ctx, surf, ix + iw / 2, iy + ih / 2, scale=sc)
            ctx.restore()
        pill(ctx, 1305, 330, "动捕棚：几小时的走跑跳停", TEAL, pop(t - k["studio"] - 0.4), size=38)
        if t >= k["stick"]:
            s2 = pop_soft(t - k["stick"])
            fill_round_rect(ctx, 1050, 420, 440, 230, 22, ORANGE_FILL, min(1.0, s2))
            stroke(ctx, rect_pts(1050, 420, 440, 230, 22), min(1.0, s2), ORANGE, 4)
            ys1, ys2 = stack(490, [44, 44], 0.9)
            draw_text(ctx, "摇杆一动", "hand", 44, ORANGE, 1270, ys1, scale=s2)
            draw_text(ctx, "该切到哪一段？", "hand", 44, INK, 1270, ys2, scale=s2)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)

    # ----- 3.1 state machine explosion -----
    # 版面：标题 A1-A6；左半状态机网络 B1-D4；右半公式与爆炸结论 B5-D6
    def draw_state(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["st_in"], "直觉写法：手画状态机", tag="第二档", col=TEAL)
        self._studio(ctx, t)

        nodes = [
            ("站立", 480, 290, BLUE),
            ("走路", 760, 360, GREEN),
            ("跑步", 790, 590, ORANGE),
            ("急停", 540, 740, RED),
            ("左转", 270, 670, PURPLE),
            ("右转", 240, 430, TEAL),
            ("下蹲", 500, 520, GREY),
            ("后退", 650, 230, PURPLE),
        ]
        n_vis = 4 if t < k["more"] else 8
        # draw edges first so nodes sit cleanly on top
        if t >= k["fsm"]:
            base_edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
            for idx, (a, b) in enumerate(base_edges):
                p0, p1 = (nodes[a][1], nodes[a][2]), (nodes[b][1], nodes[b][2])
                prog = ease_out((t - k["fsm"] - 0.25 * idx) / 0.4)
                stroke(ctx, [p0, p1], prog, BLUE, 5, alpha=0.8)
        if t >= k["more"]:
            eprog = ease_out((t - k["more"]) / 1.4)
            # dense red spiderweb of transitions
            pairs = [(i, j) for i in range(n_vis) for j in range(i + 1, n_vis) if (i, j) not in [(0, 1), (1, 2), (2, 3), (0, 3)]]
            n_show = int(eprog * len(pairs))
            for i, j in pairs[:n_show]:
                stroke(ctx, [(nodes[i][1], nodes[i][2]), (nodes[j][1], nodes[j][2])], 1, RED, 3, alpha=0.55)

        for idx, (name, x, y, col) in enumerate(nodes[:n_vis]):
            t_in = k["fsm"] + idx * 0.15 if idx < 4 else k["more"] + (idx - 4) * 0.18
            s = pop(t - t_in)
            if s > 0:
                pill(ctx, x, y, name, col, s, size=40)

        # right column
        xr = 1230
        if k["clean"] <= t < k["more"]:
            pill(ctx, xr, 340, "3–4 个状态：还挺清爽", GREEN, pop(t - k["clean"]), size=40)
        if t >= k["n2"]:
            s = pop_soft(t - k["n2"])
            card(ctx, 970, 230, 520, 300, RED, RED_FILL, s, seed=45)
            ya, yb, yc = stack(292, [40, 50, 36], 0.85)
            draw_text(ctx, "n 个状态，最多有", "hand", 40, INK, xr, ya, scale=s)
            draw_text(ctx, "n · (n − 1) 条过渡", "mono", 50, RED, xr, yb, scale=s)
            draw_text(ctx, "连线数按平方爆炸", "hand", 36, GREY, xr, yc, scale=s)
        if t >= k["c380"]:
            s = pop(t - k["c380"])
            fill_round_rect(ctx, 970, 580, 520, 140, 20, (255, 240, 200), min(1.0, s))
            draw_text(ctx, "20 个状态 → 380 条线", "hand", 46, RED, xr, 650, scale=s)
        if t >= k["crash"]:
            draw_text(ctx, "满屏蜘蛛网，改一处炸一片！", "hand", 44, RED, xr, 810,
                      scale=pop(t - k["crash"]), rot=-0.03)

    # ----- 3.2 motion matching: live nearest-neighbour search -----
    # 版面：标题 A1-A6；左侧动作库实时代价条 B1-C3；右侧轨迹与小人 B4-C6；下方辨析卡与 LMM D1-D6
    def draw_mm(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["mm_in"], "第二档 · 动作匹配", tag="第二档", col=TEAL)
        if t >= k["yr16"]:
            pill(ctx, 1330, 112, "2016 · Clavet · GDC ·《荣誉战魂》", INK, pop(t - k["yr16"]), size=30)

        # live calculation of nearest-neighbour costs at current time
        t_sim = t - k["turn"] + 4.5  # the query's left-turn segment starts at 4.4 s: land it on "摇杆一拐弯"
        q = query_motion(t_sim)
        costs, best = eval_mm_costs(self.db, q)

        # Left panel: clip database with real-time cost bars
        if t >= k["db"] - 0.3:
            s = pop_soft(t - (k["db"] - 0.3))
            card(ctx, 100, 190, 670, 600, TEAL, (255, 255, 255), s, seed=51)
            draw_text(ctx, "动捕库 · 每帧实时算代价", "hand", 40, TEAL, 435, 238, scale=s)
            max_c = max(max(costs), 4.0)
            for i, (item, cost) in enumerate(zip(self.db, costs)):
                y = 318 + i * 64
                is_best = (i == best) and t >= k["cost"]
                if is_best:
                    fill_round_rect(ctx, 115, y - 29, 640, 58, 10, (255, 236, 160), 0.9)
                draw_text(ctx, item["name"], "hand", 34, TEAL if is_best else INK, 190, y)
                bw = min(330.0, 330.0 * (cost / max_c))
                bar_col = GREEN if is_best else (180, 192, 210)
                fill_round_rect(ctx, 290, y - 12, max(12.0, bw), 24, 8, bar_col)
                draw_text(ctx, f"{cost:.2f}", "mono", 30, GREEN if is_best else GREY, 695, y)

        # Right panel: live character + query future trajectory + cost formula
        if t >= k["traj"] - 0.3:
            s = pop_soft(t - (k["traj"] - 0.3))
            card(ctx, 830, 190, 670, 600, BLUE, (255, 255, 255), s, seed=53)
            draw_text(ctx, "现场真算 · 最近邻跳转", "hand", 40, BLUE, 1165, 238, scale=s)
            cx, cy = 1140, 440
            # floor disc
            ctx.save()
            ctx.translate(cx, cy + 45)
            ctx.scale(230, 80)
            ctx.new_path()
            ctx.arc(0, 0, 1, 0, TAU)
            ctx.restore()
            ctx.set_source_rgba(*rgb(BLUE_FILL))
            ctx.fill()
            # future trajectory points from query q
            p0 = (cx, cy + 45)
            p1 = (cx + q[2] * 240, cy + 45 + q[3] * 130)
            p2 = (cx + q[4] * 240, cy + 45 + q[5] * 130)
            stroke(ctx, [p0, p1, p2], 1, ORANGE, 7, dash=[10, 8])
            for pt in (p1, p2):
                ctx.new_path()
                ctx.arc(pt[0], pt[1], 10, 0, TAU)
                ctx.set_source_rgba(*rgb(ORANGE))
                ctx.fill()
            # character walking at the matched clip's speed
            b_item = self.db[best]
            spd = math.hypot(b_item["vx"], b_item["vy"])
            _stick_walk(ctx, cx, cy + 45, t * (2.5 + 5.5 * spd), 12 + 42 * min(1.2, spd),
                        height=120, s=0.62, col=TEAL, mood="happy", ik_ground=cy + 45, who="chibi", t=t)
            pill(ctx, 1365, 330, f"选中：{b_item['name']}", GREEN, 1.0, size=36)
            if t >= k["cost"]:
                a = ease_out((t - k["cost"]) / 0.5)
                fill_round_rect(ctx, 855, 660, 620, 90, 16, BLUE_FILL, a)
                draw_text(ctx, "代价 = w₁·‖速度差‖² + w₂·‖轨迹差‖²", "mono", 32, BLUE, 1165, 705, alpha=a)

        # Bottom band: key insight + Learned Motion Matching bridge
        if t >= k["layer"] and t < k["lmm"] - 0.3:
            s = pop_soft(t - k["layer"])
            card(ctx, 75, 845, 1450, 190, ORANGE, ORANGE_FILL, s, seed=57)
            draw_text(ctx, "不是不写规则，而是把规则抬高了一层", "hand", 46, ORANGE, 800, 900, scale=s)
            draw_text(ctx, "手写「何时切哪个动作」  →  手写「怎么衡量两个状态像不像」", "hand", 36, INK, 800, 990,
                      alpha=ease_out((t - k["like"]) / 0.4))
        if t >= k["lmm"] - 0.3:
            s = pop_soft(t - (k["lmm"] - 0.3))
            card(ctx, 75, 845, 1450, 190, PURPLE, PURPLE_FILL, s, seed=59)
            draw_text(ctx, "2020 · Learned Motion Matching（SIGGRAPH）", "hand", 44, PURPLE, 800, 900, scale=s)
            draw_text(ctx, "动作库越大越吃内存  →  用神经网络压缩检索表，正式进入第三档", "hand", 36, INK, 800, 990,
                      alpha=ease_out((t - k["lmm"] - 0.3) / 0.4))

    # ----- 4. tier 3a: physics character + RL -----
    # 版面：标题 A1-A6；澄清横条 B1-B6；左半 RL 闭环 C1-D3；右半翻车 vs DeepMimic/AMP C4-D6
    def draw_rl(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["rl_in"], "第三档 · 物理角色 + 强化学习", tag="第三档", col=ORANGE)
        pill(ctx, 1560, 112, "示意", GREY, 1.0, size=34)

        # Active Ragdoll clarification bar at top
        if t >= k["rag"]:
            s = pop_soft(t - k["rag"])
            fill_round_rect(ctx, 100, 190, 1400, 90, 18, BLUE_FILL, min(1.0, s))
            stroke(ctx, rect_pts(100, 190, 1400, 90, 18), min(1.0, s), BLUE, 4)
            draw_text(ctx, "先纠偏：经典 Active Ragdoll 是手调 PD 物理控制器，不需要训练", "hand", 36, BLUE, 800, 235,
                      scale=s)

        # Left side: RL loop
        if t >= k["rl"] - 0.2:
            s = pop_soft(t - (k["rl"] - 0.2))
            card(ctx, 75, 330, 685, 640, ORANGE, (255, 255, 255), s, seed=61)
            draw_text(ctx, "强化学习闭环", "hand", 46, ORANGE, 420, 385, scale=s)
            # 3 nodes in a triangle loop
            n1 = (420, 480)
            n2 = (250, 690)
            n3 = (590, 690)
            for (x, y, lab, col) in [
                (n1[0], n1[1], "策略网络 π", ORANGE),
                (n2[0], n2[1], "物理引擎", BLUE),
                (n3[0], n3[1], "奖励 r", GREEN),
            ]:
                pill(ctx, x, y, lab, col, s, size=40)
            arrow(ctx, 365, 530, 295, 645, s, ORANGE, 5, seed=1, head=16)
            draw_text(ctx, "关节力矩", "hand", 32, GREY, 215, 585, alpha=s)
            arrow(ctx, 395, 690, 445, 690, s, BLUE, 5, seed=2, head=16)
            draw_text(ctx, "新状态", "hand", 32, GREY, 420, 745, alpha=s)
            arrow(ctx, 555, 645, 480, 530, s, GREEN, 5, seed=3, head=16)
            draw_text(ctx, "更新权重", "hand", 32, GREY, 625, 585, alpha=s)
            if t >= k["reward"]:
                fill_round_rect(ctx, 120, 800, 600, 150, 16, ORANGE_FILL, ease_out((t - k["reward"]) / 0.4))
                ya, yb = stack(838, [38, 34], 0.85)
                draw_text(ctx, "人不写怎么走，只写什么算好", "hand", 38, ORANGE, 420, ya)
                if t >= k["mil"]:
                    n_try = int(10 ** min(6.5, 2.0 + (t - k["mil"]) * 1.1))
                    draw_text(ctx, f"物理引擎里试错：{n_try:,} 次", "mono", 34, INK, 420, yb)

        # Right side: first pure task reward goes weird, then DeepMimic / AMP fixes it
        if t >= k["pit"] - 0.3:
            fixed = t >= k["fix"]
            s = pop_soft(t - (k["pit"] - 0.3))
            col = GREEN if fixed else RED
            fill = GREEN_FILL if fixed else RED_FILL
            card(ctx, 815, 330, 685, 640, col, (255, 255, 255), s, seed=65)
            gy = 800
            stroke(ctx, line_pts(840, gy, 1450, gy), 1, (160, 125, 90), 8)
            if not fixed:
                draw_text(ctx, "只写任务奖励：钻空子学出鬼畜跑姿", "hand", 40, RED, 1145, 385)
                fill_round_rect(ctx, 835, 435, 620, 78, 14, RED_FILL)
                draw_text(ctx, "r = 往前走 − 摔倒", "mono", 38, RED, 1145, 474)
                # twitching weird hopping figure
                hop = abs(math.sin(t * 11)) * 28
                cx = 1145 + 36 * math.sin(t * 4)
                hip = (cx, gy - 90 - hop)
                k1 = (cx - 42 + 24 * math.sin(t * 17), gy - 55 - hop * 0.5)
                k2 = (cx + 48 + 20 * math.cos(t * 19), gy - 72 - hop * 0.4)
                f1 = (cx - 20 + 30 * math.sin(t * 15), gy - hop * 0.6)
                f2 = (cx + 68 + 26 * math.cos(t * 13), gy - 32 - hop * 0.7)
                chibi(ctx, hip, [k1, k2], [f1, f2], s=0.62, mood="dizzy", t=t * 3,
                      arms=(2.4 + 0.9 * math.sin(t * 13), 0.0), tilt=0.35 * math.sin(t * 7))
                if t >= k["weird"]:
                    pill(ctx, 1145, 890, "得分拉满，长得离谱！", RED, pop(t - k["weird"]), size=42)
                    dizzy_stars(ctx, cx, gy - 212 - hop, 46, t)
            else:
                draw_text(ctx, "接入动捕奖励：像真人又能抗撞", "hand", 40, GREEN, 1145, 385)
                fill_round_rect(ctx, 825, 435, 640, 82, 14, GREEN_FILL)
                draw_text(ctx, "r = w₁·任务奖励 + w₂·像参考动捕", "mono", 36, GREEN, 1145, 476)
                # smooth runner, gets nudged by a flying ball at k["push"]
                push_dt = t - k["push"]
                nudge = 0.0
                if 0.0 <= push_dt < 1.2:
                    nudge = 32 * math.sin(math.pi * push_dt / 1.2)
                _stick_walk(ctx, 1145 + nudge, gy, t * 7.0, 56, height=130, s=0.74, col=GREEN, mood="happy",
                            ik_ground=gy, who="chibi", t=t)
                if -0.5 < push_dt < 1.0:
                    bx = 860 + clamp01((push_dt + 0.5) / 0.6) * 260
                    ctx.new_path()
                    ctx.arc(bx, gy - 120, 22, 0, TAU)
                    ctx.set_source_rgba(*rgb(ORANGE))
                    ctx.fill()
                    draw_text(ctx, "推！", "hand", 36, ORANGE, bx - 45, gy - 155)
                if t >= k["dm"]:
                    pill(ctx, 1157, 855, "2018 DeepMimic", GREEN, pop(t - k["dm"]), size=34)
                    pill(ctx, 1157, 932, "2021 AMP（SIGGRAPH）", GREEN, pop(t - k["dm"] - 0.25), size=34)
                if t >= k["retire"]:
                    draw_text(ctx, "到了第三档，动捕数据依然没退休", "hand", 38, INK, 1157, 580,
                              alpha=ease_out((t - k["retire"]) / 0.4))

    # ----- 5. tier 3b: motion diffusion models -----
    # 版面：标题 A1-A6；上半去噪四步 B1-B6；下半 Perlin vs 高斯白噪声对比 C1-C6；底部边界横条 D1-D6
    def draw_diff(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["df_in"], "第三档 · 动作扩散模型", tag="第三档", col=PURPLE)
        if t >= k["mdm"]:
            pill(ctx, 1290, 112, "2023 · MDM · ICLR", PURPLE, pop(t - k["mdm"]), size=32)
        pill(ctx, 1555, 112, "示意", GREY, 1.0, size=34)

        # Top band: 4 denoising steps from Gaussian noise to waving character
        if t >= k["cond"] - 0.3:
            pill(ctx, 340, 225, "条件：「挥手打招呼」", ORANGE, pop(t - (k["cond"] - 0.3)), size=38)
            if t >= k["denoise"]:
                rich(ctx, [("x", "mono", 40, PURPLE), ("t−1", "mono", 26, PURPLE, 12),
                           (" = 去噪网络(x", "mono", 40, PURPLE), ("t", "mono", 26, PURPLE, 12),
                           (", t, 条件)", "mono", 40, PURPLE)],
                     1070, 225, alpha=ease_out((t - k["denoise"]) / 0.5))

        steps = [
            ("第 T 步 · 纯噪声", 1.0, k["gauss"]),
            ("去噪中", 0.55, k["denoise"]),
            ("接近成形", 0.2, k["denoise"] + 1.0),
            ("第 0 步 · 清晰动作", 0.0, k["wave"]),
        ]
        for i, (lab, nlevel, tin) in enumerate(steps):
            if t < tin:
                continue
            s = pop_soft(t - tin)
            x = 75 + i * 375
            col = PURPLE if i == 3 else GREY
            fill = PURPLE_FILL if i == 3 else (255, 255, 255)
            card(ctx, x, 275, 320, 300, col, fill, s, seed=70 + i)
            parts = lab.split(" · ")
            lys = [315] if len(parts) == 1 else list(stack(310, [34, 34], 0.85))
            for ln, ly in zip(parts, lys):
                draw_text(ctx, ln, "hand", 34, col, x + 160, ly, scale=s)
            cx, cy = x + 160, 525
            # x_t = clean joints + nlevel * Gaussian noise: at step T only scattered joints, bones fade in as it clears
            wave_a = math.sin(t * 7.0) * 0.45
            joints = {
                "head": (0, -100), "neck": (0, -70), "hip": (0, -18),
                "lknee": (-14, 12), "lfoot": (-24, 44), "rknee": (14, 12), "rfoot": (24, 44),
                "lelbow": (-30, -48), "lhand": (-44, -26),
                "relbow": (34, -84), "rhand": (52 + 18 * math.cos(wave_a), -116 + 22 * math.sin(wave_a)),
            }
            frozen = np.random.default_rng(100 + i * 17).normal(0, 1, (len(joints), 2))
            live = np.random.default_rng(300 + i * 17 + int(t * 6)).normal(0, 1, (len(joints), 2))
            noise = frozen + 0.35 * live
            pos = {}
            for j, (name, (dx, dy)) in enumerate(joints.items()):
                px = cx + dx + nlevel * 62 * noise[j, 0]
                py = cy + dy + nlevel * 48 * noise[j, 1]
                pos[name] = (min(max(px, x + 22), x + 298), min(max(py, 392), 566))
            ink = PURPLE if i == 3 else INK
            bone_a = (1 - nlevel) ** 1.5
            if bone_a > 0.02:
                for a_n, b_n in [("head", "neck"), ("neck", "hip"), ("hip", "lknee"), ("lknee", "lfoot"),
                                 ("hip", "rknee"), ("rknee", "rfoot"), ("neck", "lelbow"), ("lelbow", "lhand"),
                                 ("neck", "relbow"), ("relbow", "rhand")]:
                    stroke(ctx, [pos[a_n], pos[b_n]], 1, ink, 7, alpha=bone_a)
            for name, (px, py) in pos.items():
                r = 18 if name == "head" and nlevel < 0.6 else 7
                ctx.new_path()
                ctx.arc(px, py, r, 0, TAU)
                ctx.set_source_rgba(*rgb((255, 236, 215) if r > 7 else ink))
                ctx.fill_preserve()
                ctx.set_source_rgba(*rgb(ink))
                ctx.set_line_width(4)
                ctx.stroke()
            if i < 3 and t >= steps[i + 1][2]:
                arrow(ctx, x + 328, 425, x + 367, 425, 1.0, PURPLE, 5, seed=10 + i, head=14)

        # Middle band: Perlin noise vs Gaussian white noise
        if t >= k["perlin"]:
            s = pop_soft(t - k["perlin"])
            card(ctx, 95, 625, 660, 215, BLUE, BLUE_FILL, s, seed=75)
            draw_text(ctx, "第 2 集 · Perlin 噪声", "hand", 40, BLUE, 420, 668, scale=s)
            pts = [(125 + j * 15, 745 + 34 * self.noise(j * 0.14 + t * 0.6)) for j in range(41)]
            stroke(ctx, pts, 1, BLUE, 6)
            draw_text(ctx, "自带平滑连续结构，直接吹动蘑菇", "hand", 34, INK, 420, 805, scale=s)

        if t >= k["nostruct"]:
            s = pop_soft(t - k["nostruct"])
            card(ctx, 850, 625, 660, 215, ORANGE, ORANGE_FILL, s, seed=77)
            draw_text(ctx, "扩散起点 · 高斯白噪声", "hand", 40, ORANGE, 1175, 668, scale=s)
            for gx, gy in self.gpts:
                px = 1175 + max(-270, min(270, gx * 110))
                py = 745 + max(-34, min(34, gy * 18))
                ctx.new_path()
                ctx.arc(px, py, 4.5, 0, TAU)
                ctx.set_source_rgba(*rgb(ORANGE, 0.85))
                ctx.fill()
            draw_text(ctx, "本身毫无结构，全靠学出来的去噪过程", "hand", 34, INK, 1175, 805, scale=s)

        # Bottom engineering boundary bar
        if t >= k["offline"]:
            s = pop_soft(t - k["offline"])
            fill_round_rect(ctx, 75, 885, 1445, 150, 20, (255, 246, 200), min(1.0, s))
            stroke(ctx, rect_pts(75, 885, 1445, 150, 20), min(1.0, s), ORANGE, 4)
            ya4, yb4 = stack(930, [38, 34], 0.85)
            draw_text(ctx, "工程边界：目前多用于离线生成动作素材", "hand", 38, INK, 797, ya4, scale=s)
            if t >= k["lag"]:
                draw_text(ctx, "直接进实时游戏主循环仍少见（多步去噪延迟高 · 难一帧急转）", "hand", 34, RED, 797, yb4,
                          alpha=ease_out((t - k["lag"]) / 0.4))

    # ----- 6. engineering boundary & hybrid pipeline -----
    # 版面：标题 A1-A6；上半左右对比卡 B1-C6；下半 4 步混合流水线 D1-D6
    def draw_bound(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        self._title(ctx, t, k["bd_in"], "不是替代，是分工")
        if t >= k["mix"]:
            pill(ctx, 1340, 112, "真实项目几乎都是混着用", GREEN, pop(t - k["mix"]), size=38)

        # Two comparison cards
        if t >= k["hand_pro"]:
            s = pop_soft(t - k["hand_pro"])
            card(ctx, 100, 195, 670, 290, BLUE, BLUE_FILL, s, seed=81)
            yh, y1, y2 = stack(250, [46, 32, 32], 0.9)
            draw_text(ctx, "手写规则（前六集）", "hand", 46, BLUE, 435, yh, scale=s)
            draw_text(ctx, "强项：可控 · 省算力 · 一帧响应意外", "hand", 32, GREEN, 435, y1 + 10, scale=s)
            draw_text(ctx, "短板：难写出细腻的全身拟人韵律", "hand", 32, RED, 435, y2 + 20, scale=s)
        if t >= k["data_pro"]:
            s = pop_soft(t - k["data_pro"])
            card(ctx, 860, 195, 670, 290, TEAL, TEAL_FILL, s, seed=83)
            draw_text(ctx, "数据与学习型（番外）", "hand", 46, TEAL, 1195, yh, scale=s)
            draw_text(ctx, "强项：动作自然丰富 · 省状态机", "hand", 32, GREEN, 1195, y1 + 10, scale=s)
            draw_text(ctx, "短板：吃数据算力 · 分布外容易失控", "hand", 32, RED, 1195, y2 + 20, scale=s)

        # Hybrid modern game animation pipeline (4 steps)
        if t >= k["pipe"]:
            draw_text(ctx, "现代游戏里常见的一条混合管线", "hand", 42, INK, 800, 548,
                      alpha=ease_out((t - k["pipe"]) / 0.4))
        stages = [
            ("p_off", "① 离线素材", "动捕 / 扩散模型", PURPLE, PURPLE_FILL),
            ("p_run", "② 运行时主动作", "动作匹配 / 策略", TEAL, TEAL_FILL),
            ("p_ik", "③ 贴地防穿模", "第 4 集 · IK", ORANGE, ORANGE_FILL),
            ("p_sp", "④ 次级甩动", "第 2 集 · 弹簧", BLUE, BLUE_FILL),
        ]
        for i, (key, head, sub, col, fill) in enumerate(stages):
            if t < k[key]:
                continue
            s = pop_soft(t - k[key])
            x = 70 + i * 380
            card(ctx, x, 610, 320, 175, col, fill, s, seed=85 + i)
            yh2, ys2 = stack(660, [30, 30], 0.95)
            draw_text(ctx, head, "hand", 30, col, x + 160, yh2, scale=s)
            draw_text(ctx, sub, "hand", 30, INK, x + 160, ys2 + 8, scale=s)
            if i > 0:
                arrow(ctx, x - 44, 698, x - 8, 698, ease_out((t - k[key]) / 0.35), GREY, 6, seed=30 + i, head=16)

        if t >= k["arena"]:
            s = pop_soft(t - k["arena"])
            fill_round_rect(ctx, 100, 840, 1400, 150, 20, GREEN_FILL, min(1.0, s))
            stroke(ctx, rect_pts(100, 840, 1400, 150, 20), min(1.0, s), GREEN, 4)
            ya3, yb3 = stack(885, [40, 36], 0.85)
            draw_text(ctx, "前六集的手写规则没有过时", "hand", 40, GREEN, 800, ya3, scale=s)
            if t >= k["base"]:
                draw_text(ctx, "它们成了训练环境、奖励设计和实时后处理的底子", "hand", 36, INK, 800, yb3,
                          alpha=ease_out((t - k["base"]) / 0.4))

    # ----- 7. recap + special end card -----
    # 版面：标题 A1-A6；三条总结卡 B1-D6；片尾番外完覆盖层
    def draw_recap(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        t0 = k["rc_in"]
        tx = page_title(ctx, t, t0 - 0.5, "番外 · 数据与学习型", TEAL, "记住三件事", x=110, size=54)
        stroke(ctx, jitter(line_pts(tx, 164, tx + 330, 164), 21), ease_out((t - k["rc_3"]) / 0.6), ORANGE, 6)

        items = [
            ("数据驱动 ≠ 人工智能", "直接复用、检索拼接、学成函数分三档，前两档不训练", BLUE, BLUE_FILL),
            ("人不是不写规则，是把规则抬高了一层", "写切哪个动作 → 写怎么算像不像 → 写什么算好", ORANGE, ORANGE_FILL),
            ("真实工程几乎都是混着用", "数据与模型负责像人，前六集的手写规则负责稳、准、可控", GREEN, GREEN_FILL),
        ]
        done_t = [k["r2"] - 0.3, k["r3"] - 0.3, k["done"] - 0.3]
        kinds = ["heart", "star", "tick"]
        for i, (main, sub, col, fill) in enumerate(items):
            y = 215 + i * 250
            a = recap_card(ctx, t, i, k[f"r{i + 1}"], done_t[i], col, fill, y, h=200)
            if a <= 0:
                continue
            ym, ys = stack(y + 62, [50, 38], 0.85)
            draw_text(ctx, main, "hand", 50, col, 345, ym, anchor="lm", alpha=a)
            draw_text(ctx, sub, "hand", 38, INK, 345, ys, anchor="lm", alpha=ease_out((t - k[f"r{i + 1}b"]) / 0.5))
            if t >= done_t[i]:
                sticker(ctx, 1500, y + 30, 26, kinds[i], pop(t - done_t[i] - 0.2), col=col)

        # special end card (mirrors series.end_card without modifying ep 1-6)
        tb = t - k["bye"]
        if tb >= 0:
            a_end = 0.96 * ease_out(tb / 0.5)
            ctx.set_source_rgba(*rgb(CREAM, a_end))
            ctx.paint()
            probe_cover(a_end)
            cx = 820
            ye1, ye2 = stack(250, [150, 46], 0.7)
            draw_text(ctx, "番外完！", "hand", 150, TEAL, cx, ye1, scale=pop(tb - 0.15), stroke=8)
            draw_text(ctx, "程序化动画 · 番外篇", "hand", 46, INK, cx, ye2, alpha=ease_out((tb - 0.5) / 0.5))
            s1 = pop(tb - 0.8)
            x1 = cx - 320
            card(ctx, x1, 590, 640, 220, TEAL, (255, 255, 255), s1, seed=4)
            yc1, yc2 = stack(650, [36, 50], 0.85)
            draw_text(ctx, "番外 · 数据驱动与学习型", "hand", 36, TEAL, cx, yc1, scale=s1)
            draw_text(ctx, "从查库到学出来", "hand", 50, INK, cx, yc2, scale=s1)
            if tb > 1.3:
                stroke(ctx, [(x1 + 555, 640), (x1 + 572, 658), (x1 + 604, 620)],
                       ease_out((tb - 1.3) / 0.35), GREEN, 9)


if __name__ == "__main__":
    run(Sp01, "sp01")
