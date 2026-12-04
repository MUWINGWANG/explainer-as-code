"""Episode 1 (chapters 0 + 1): opening, CG coordinates, keyframe vs procedural, two-layer diagram, skinning,
a short note on Live2D, boundaries, then a three-point recap and the teaser for episode 2.

Usage:
  .venv/bin/python chapters/ch01.py --stills 5,40,80
  .venv/bin/python chapters/ch01.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.render.engine import (
    BLUE, FPS, GREEN, GREY, INK, ORANGE, PURPLE, RED, Chapter, arrow, card, clamp01, draw_image, draw_mesh, draw_text,
    ease_io, ease_out, ellipse_pts, fill_round_rect, grid_mesh, illustration, jitter, line_pts, pill, pop, pop_soft,
    rect_pts, rgb, rich, run, sprite, stroke, text_size,
)
from pipeline.render.series import end_card
from pipeline.render.world import MUSHROOM_BASE, WORLD_CAM, World, draw_cursor


class Ch01(Chapter):
    SCENES = {"world": "draw_world", "cg": "draw_cg", "kf": "draw_kf", "poke": "draw_poke",
              "layers": "draw_layers", "skin": "draw_skin", "l2d": "draw_l2d", "bound": "draw_bound",
              "recap": "draw_recap",
              "next": "draw_next"}
    SCENE_CAM = {"world": WORLD_CAM, "next": WORLD_CAM}
    TAIL = 4.2
    FADE_OUT = 0.9
    MEME_GRID = (8, 9)

    def setup(self):
        tl, c = self.tl, self.cue
        self.k = k = {
            "mush": c("c0_open", "蘑菇在晃"), "tongue": c("c0_open", "吐舌头"), "panel": c("c0_open", "时间轴"),
            "sweep": c("c0_open", "空空如也"), "zero": c("c0_open", "一个关键帧都没有"),
            "these": c("c0_open", "这些动作"), "title": c("c0_open", "这就是程序化动画"),
            "cg_title": tl.start["c1_cg"], "cg_three": c("c1_cg", "三大块"), "card1": c("c1_cg", "建模"),
            "card3": c("c1_cg", "渲染"), "card2": c("c1_cg", "夹在中间"), "branch": c("c1_cg", "程序化动画，就是"),
            "kf0": c("c1_kf", "第 0 帧"), "kf30": c("c1_kf", "第 30 帧"), "mid": c("c1_kf", "中间 29 帧"),
            "interp": c("c1_kf", "插值"), "linear": c("c1_kf", "线性插值"), "bezier": c("c1_kf", "贝塞尔曲线"),
            "slowfast": c("c1_kf", "两头慢"), "f15": c("c1_kf", "第 15 帧"), "frozen": c("c1_kf", "冻死了"),
            "stair": c("c1_kf", "台阶突然"),
            "loop_in": tl.start["c1_loop"], "nostore": c("c1_loop", "不存姿势"), "closed": c("c1_loop", "闭环"),
            "state": c("c1_loop", "当前状态"), "rule": c("c1_loop", "规则函数 f"),
            "next": c("c1_loop", "下一帧的状态"), "draw": c("c1_loop", "画到屏幕上"),
            "poke_in": tl.start["c1_poke"], "poke1": c("c1_poke", "左边轻戳"), "poke2": c("c1_poke", "右边猛戳"),
            "norule": c("c1_poke", "没有一条反应"),
            "la_in": tl.start["c1_layers_a"], "la_q": c("c1_layers_a", "谁包含谁"),
            "la_two": c("c1_layers_a", "上下独立的两层"),
            "drive": c("c1_layers_b", "上层叫驱动层"), "d1": c("c1_layers_b", "手摆的关键帧"),
            "d2": c("c1_layers_b", "动作捕捉"), "d3": c("c1_layers_b", "程序化规则现算"),
            "deform": c("c1_layers_b", "下层叫变形层"), "deform_q": c("c1_layers_b", "怎么让画面跟着变形"),
            "sk_in": tl.start["c1_skin"], "bones": c("c1_skin", "装一副看不见的骨架"),
            "weights": c("c1_skin", "分配权重"), "skin": c("c1_skin", "这一步叫蒙皮"),
            "angles": c("c1_skin", "每根骨头这一帧转几度"), "pipe": c("c1_skin", "流水线干活"),
            "p1": c("c1_skin", "走路关键帧"), "p2": c("c1_skin", "程序化层插进来"), "blend": c("c1_skin", "混合权重 w"),
            "ex1": c("c1_skin", "脚贴合"), "ex2": c("c1_skin", "头转向目标"), "ex3": c("c1_skin", "尾巴随惯性"),
            "p34": c("c1_skin", "最后才蒙皮渲染"), "meme": c("c1_skin", "摇头表情包"), "live2d": c("c1_skin", "Live2D"),
            "sine": c("c1_skin", "正弦波"), "fishvine": c("c1_skin", "鱼群和藤蔓"),
            "l_in": tl.start["c1_l2d"], "l_three": c("c1_l2d", "三种来源"), "l_big": c("c1_l2d", "表情和大动作"),
            "l_src1": c("c1_l2d", "手调关键帧"), "l_src2": c("c1_l2d", "面部捕捉"), "l_hair": c("c1_l2d", "头发甩动"),
            "l_breath": c("c1_l2d", "呼吸"), "l_blink": c("c1_l2d", "眨眼"), "l_proc": c("c1_l2d", "程序化规则"),
            "l_auto": c("c1_l2d", "自动补上"), "l_same": c("c1_l2d", "这和游戏角色"), "l_g1": c("c1_l2d", "关键帧打底"),
            "l_g2": c("c1_l2d", "程序化修正"), "l_idea": c("c1_l2d", "同一个思路"),
            "bd_in": tl.start["c1_bound"], "bd1": c("c1_bound", "不等于物理模拟"), "bd1b": c("c1_bound", "三角函数"),
            "bd2": c("c1_bound", "不等于 AI 动画"), "bd2a": c("c1_bound", "海量数据"), "bd2b": c("c1_bound", "工程师亲手"),
            "rc_in": tl.start["c1_recap"], "rc_three": c("c1_recap", "记住三件事"),
            "r1": c("c1_recap", "第一"), "r1b": c("c1_recap", "每一帧都拿"),
            "r2": c("c1_recap", "第二"), "r2b": c("c1_recap", "那是绑骨"),
            "r3": c("c1_recap", "第三"), "r3b": c("c1_recap", "规则是人亲手"),
            "nx_in": tl.start["c1_teaser"], "nx_back": c("c1_teaser", "回到这个小世界"),
            "nx_five": c("c1_teaser", "五大分支"), "g1": c("c1_teaser", "外力驱动"), "g2": c("c1_teaser", "节奏与约束"),
            "g3": c("c1_teaser", "目标驱动"), "g4": c("c1_teaser", "群体涌现"), "g5": c("c1_teaser", "结构生长"),
            "n1": c("c1_teaser", "蘑菇"), "n2": c("c1_teaser", "毛毛虫"), "n3": c("c1_teaser", "变色龙"),
            "n4": c("c1_teaser", "鱼群"), "n5": c("c1_teaser", "藤蔓"), "nx_ex": c("c1_teaser", "一个例子"),
            "nx_easy": c("c1_teaser", "先从最简单的"), "bye": c("c1_teaser", "我们下期见"),
        }
        self.world = World(tl.total, tongue_times=[k["tongue"], k["n3"] + 0.1],
                           pokes=[(k["poke1"] + 0.05, 5.0), (k["poke2"] + 0.05, -14.0), (k["n1"], 6.0)])
        self.spr = {n: sprite(n) for n in ["mushroom", "fish_orange", "twig"]}
        # illustrations generated with gpt-image-2 (pipeline/images/gen_image.py), deformed live by the meshes below
        self.tex = {"arm": illustration("arm"), "meme": illustration("meme", 460)}
        w, h = self.tex["arm"].get_width(), self.tex["arm"].get_height()
        self.arm_mesh = ([(w * i / 20, h * v) for v in self.ARM_ROWS for i in range(21)], grid_mesh(20, 4, w, h)[1])
        self.meme_mesh = grid_mesh(*self.MEME_GRID, self.tex["meme"].get_width(), self.tex["meme"].get_height())
        # the same character cut into four registered layers (pipeline/images/prep_l2d.py) for the Live2D page
        self.l2d = {n: illustration("l2d_" + n) for n in self.L2D_ORDER}
        self.l2d_mesh = grid_mesh(*self.L2D_GRID, *self.L2D_CANVAS)
        self.l2d_t0 = k["l_in"] + 0.9  # the hand-keyed head motion plays from the start; details join in later
        self.l2d_ax, self.l2d_hair = self._l2d_sim(self.l2d_t0, k["bd_in"] - self.l2d_t0 + 2)
        ev = self.events
        for key in ["panel", "zero", "card1", "card3", "card2", "kf0", "kf30", "state", "rule", "draw",
                    "d1", "d2", "d3", "p1", "p2", "ex1", "ex2", "ex3", "bd1", "bd2", "r1", "r2", "r3",
                    "n1", "n2", "n3", "n4", "n5", "l_src1", "l_src2", "l_proc"]:
            ev.append((k[key], "pop", 0.4))
        for key in ["g1", "g2", "g3", "g4", "g5", "l_hair", "l_breath", "l_blink"]:
            ev.append((k[key], "tick", 0.3))
        for key in ["cg_title", "branch", "interp", "bezier", "next", "la_two", "deform", "bones", "weights",
                    "blend", "rc_three", "l_three"]:
            ev.append((k[key], "pen", 0.3))
        ev += [(k["tongue"], "slurp", 0.5), (k["sweep"], "tick", 0.35), (k["title"], "ding", 0.45),
               (k["frozen"], "tick", 0.4), (k["stair"], "boing", 0.3), (k["poke1"] + 0.05, "boing", 0.35),
               (k["poke2"] + 0.05, "boing", 0.6), (k["poke2"] + 0.05, "boom", 0.25),
               (k["r1b"], "tick", 0.3), (k["r2b"], "tick", 0.3), (k["r3b"] + 1.2, "ding", 0.3),
               (k["l_same"], "whoosh_s", 0.35), (k["l_idea"], "ding", 0.4),
               (k["n3"] + 0.1, "slurp", 0.4), (k["nx_five"], "ding", 0.4), (k["bye"], "whoosh_s", 0.45),
               (k["bye"] + 0.25, "ding", 0.5)]
        self._camera_moves()

    def _camera_moves(self):
        """Push in on whatever is being explained, pull back when the whole board matters."""
        k, tl = self.k, self.tl
        self.look(k["branch"] - 0.3, 120, 190, 1520, 850)
        self.look(k["kf0"] - 0.4, 40, 10, 1000, 560)
        self.back(k["bezier"] - 0.5)
        self.look(k["loop_in"] - 0.2, 960, 10, 1620, 800)
        self.look(k["la_in"], 160, 150, 1520, 680, dur=2.5)
        self.back(k["la_two"] - 1.0)
        self.look(k["sk_in"] + 0.3, 60, 30, 900, 750)
        self.look(k["pipe"] - 0.3, 900, 20, 1620, 720)
        self.back(k["meme"] - 0.6)
        self.look(k["bd1"] - 0.2, 60, 30, 860, 770)
        self.look(k["bd2"] - 0.4, 820, 30, 1600, 770)
        self.back(tl.end("c1_bound") - 2.2)
        self.look(k["rc_in"], 100, 20, 1540, 900, dur=3.0)

    def schedule(self):
        k, c, sw = self.k, self.cue, [s[0] for s in self.tl.switch]
        return [
            (k["mush"], "look"), (k["panel"], "point"), (k["zero"], "surprised"), (k["these"], "front"),
            (k["title"], "happy"),
            (sw[0], "front"), (k["card1"], "look"), (k["card2"], "point"), (k["branch"] + 1.6, "happy"),
            (sw[1], "front"), (k["kf0"], "point"), (k["linear"], "look"), (k["bezier"], "point"),
            (k["frozen"], "think"), (k["stair"], "surprised"),
            (k["loop_in"], "front"), (k["closed"], "look"), (k["rule"], "point"), (k["draw"] + 1.0, "front"),
            (sw[2], "look"), (k["poke2"] + 0.2, "surprised"), (k["norule"], "front"),
            (sw[3], "front"), (k["la_q"], "think"), (k["la_two"], "point"), (k["drive"], "point"),
            (k["deform_q"], "front"),
            (sw[4], "front"), (k["bones"], "look"), (k["skin"], "point"), (k["pipe"], "front"), (k["p2"], "point"),
            (k["p34"], "front"), (k["meme"], "happy"), (k["live2d"], "look"), (k["fishvine"], "point"),
            (sw[5], "front"), (k["l_three"], "point"), (k["l_hair"], "look"), (k["l_same"], "front"),
            (k["l_idea"], "happy"),
            (sw[6], "front"), (k["bd1"], "point"), (k["bd2"], "point"), (k["bd2b"], "front"),
            (sw[7], "front"), (k["r1"], "point"), (k["r1b"], "look"), (k["r2"], "point"), (k["r2b"], "front"),
            (k["r3"], "point"), (k["r3b"], "happy"),
            (sw[8], "think"), (k["nx_back"], "look"), (k["g1"], "front"), (k["n1"], "point"), (k["nx_ex"], "front"),
            (k["nx_easy"], "point"),
            (k["bye"], "happy"),
        ]

    # ----- 0 opening world -----
    def draw_world(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0 + 0.04 * clamp01(t / 20))
        self._keyframe_panel(ctx, t)
        if t >= k["title"]:
            s = pop(t - k["title"])
            draw_text(ctx, "程序化动画", "hand", 140, BLUE, 880, 340, scale=s, stroke=8)
            draw_text(ctx, "Procedural Animation", "hand", 42, INK, 880, 440,
                      alpha=ease_out((t - k["title"] - 0.3) / 0.5), stroke=4)
            pill(ctx, 880, 520, "合集 · 第 1 集", ORANGE, pop(t - k["title"] - 0.7), size=36)

    def _keyframe_panel(self, ctx, t):
        k = self.k
        if t < k["panel"]:
            return
        p = ease_out((t - k["panel"]) / 0.5)
        y0 = -140 + 250 * p
        x0, w, h = 350, 1060, 120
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
                draw_text(ctx, str(i * 10), "mono", 18, GREY, x, ty - 30)
        if t >= k["sweep"]:
            px = tx0 + (tx1 - tx0) * ease_io((t - k["sweep"]) / 1.6)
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

    # ----- 1.1 CG three blocks -----
    def draw_cg(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        draw_text(ctx, "计算机图形学", "hand", 76, INK, 820, 110, reveal=ease_out((t - k["cg_title"]) / 0.9))
        stroke(ctx, jitter(line_pts(590, 160, 1050, 160), 3), ease_out((t - k["cg_title"] - 0.5) / 0.6), BLUE, 6)
        if t >= k["cg_three"]:
            draw_text(ctx, "三大块", "hand", 36, GREY, 1120, 115, anchor="lm", alpha=ease_out((t - k["cg_three"]) / 0.4))
        cards = [("card1", 130, "建模", "长什么样", BLUE, (231, 239, 252)),
                 ("card2", 650, "动画与模拟", "怎么动起来", GREEN, (229, 246, 235)),
                 ("card3", 1170, "渲染", "光怎么变成像素", ORANGE, (253, 238, 226))]
        for key, x, title, sub, col, fill in cards:
            if t < k[key]:
                continue
            s = pop(t - k[key])
            cx = x + 170
            ctx.save()
            ctx.translate(cx, 345)
            ctx.scale(s, s)
            ctx.translate(-cx, -345)
            if key == "card2":
                fill_round_rect(ctx, x - 14, 206, 368, 278, 26, (255, 226, 110), 0.55 * ease_out((t - k[key] - 0.3) / 0.5))
            fill_round_rect(ctx, x + 5, 228, 340, 250, 20, (60, 60, 90), 0.10)
            fill_round_rect(ctx, x, 220, 340, 250, 20, fill)
            stroke(ctx, jitter(rect_pts(x, 220, 340, 250, 20), len(key) * 7 + x % 13), 1, col, 5)
            draw_text(ctx, title, "hand", 56, col, cx, 300)
            draw_text(ctx, sub, "hand", 34, INK, cx, 372)
            ctx.restore()
        if t >= k["branch"]:
            tb = t - k["branch"]
            for i, (bx, label, col) in enumerate([(190, "关键帧", INK), (650, "动作捕捉", INK), (1110, "程序化动画", ORANGE)]):
                ta = tb - 0.25 * i
                arrow(ctx, 820, 488, bx + 170, 600, ease_out(ta / 0.45), GREEN, 5, seed=40 + i)
                if ta > 0.35:
                    card(ctx, bx, 612, 340, 96, col, (255, 255, 255), pop(ta - 0.35), seed=60 + i)
                    draw_text(ctx, label, "hand", 46, col, bx + 170, 660, scale=pop(ta - 0.35))
            stroke(ctx, jitter(ellipse_pts(1280, 660, 230, 82, turns=1.12), 77, 2.5), ease_out((tb - 1.3) / 0.7), RED, 6)
            if tb > 2.0:
                draw_text(ctx, "今天的主角", "hand", 40, RED, 1280, 795, alpha=ease_out((tb - 2.0) / 0.4))

    # ----- 1.2 keyframes vs procedural -----
    def draw_kf(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        fade = 1 - ease_out((t - k["loop_in"]) / 0.9)
        if fade > 0:
            ctx.push_group()
            self._kf_left(ctx, t)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(fade)
        if t >= k["loop_in"]:
            self._loop(ctx, t)

    def _kf_left(self, ctx, t):
        k = self.k
        ms = self.spr["mushroom"]
        draw_text(ctx, "关键帧动画", "hand", 58, INK, 560, 70)
        tx0, tx1, ty = 330, 900, 170
        stroke(ctx, line_pts(tx0, ty, tx1, ty), 1, INK, 3)
        for f in range(0, 31, 5):
            x = tx0 + (tx1 - tx0) * f / 30
            stroke(ctx, line_pts(x, ty - 10, x, ty + 10, 2), 1, INK, 2)
            draw_text(ctx, str(f), "mono", 20, GREY, x, ty + 28)
        for key, f, lab in [("kf0", 0, "A"), ("kf30", 30, "B")]:
            if t >= k[key]:
                x = tx0 + (tx1 - tx0) * f / 30
                s = pop(t - k[key])
                ctx.save()
                ctx.translate(x, ty)
                ctx.scale(s, s)
                ctx.rotate(math.pi / 4)
                ctx.rectangle(-11, -11, 22, 22)
                ctx.set_source_rgba(*rgb(ORANGE))
                ctx.fill()
                ctx.restore()
                draw_text(ctx, "姿势 " + lab, "hand", 30, ORANGE, x, ty - 40, scale=s)
        row_l, row_e = 430, 760
        msc = 1.8
        if t >= k["kf0"]:
            if t < k["linear"]:
                draw_image(ctx, ms, tx0, row_l, scale=msc, anchor=(0.5, 1), nearest=True)
            if t >= k["kf30"] and t < k["linear"]:
                draw_image(ctx, ms, tx1, row_l, scale=msc, anchor=(0.5, 1), alpha=0.9, nearest=True)
        if k["mid"] <= t < k["linear"]:
            for i, f in enumerate(range(5, 30, 5)):
                a = 0.3 * ease_out((t - k["mid"] - 0.12 * i) / 0.3)
                draw_image(ctx, ms, tx0 + (tx1 - tx0) * f / 30, row_l, scale=msc, anchor=(0.5, 1), alpha=a, nearest=True)
        if t >= k["interp"]:
            rich(ctx, [("p(t) = (1 − t)·A + t·B", "mono", 38, BLUE)], (tx0 + tx1) / 2, row_l + 50,
                 alpha=ease_out((t - k["interp"]) / 0.5))
        u_play = None
        if t >= k["linear"]:
            u = clamp01(((t - k["linear"]) % 2.6) / 2.0)
            u_play = u
            draw_image(ctx, ms, tx0 + (tx1 - tx0) * u, row_l, scale=msc, anchor=(0.5, 1), nearest=True)
            draw_text(ctx, "线性插值", "hand", 40, INK, 160, row_l - 100, scale=pop(t - k["linear"]))
            draw_text(ctx, "匀速，像机器人", "hand", 30, GREY, 160, row_l - 50, alpha=ease_out((t - k["linear"]) / 0.5))
        if t >= k["bezier"]:
            u = clamp01(((t - k["linear"]) % 2.6) / 2.0)
            e = 3 * u * u - 2 * u ** 3
            a = ease_out((t - k["bezier"]) / 0.4)
            draw_image(ctx, ms, tx0 + (tx1 - tx0) * e, row_e, scale=msc, anchor=(0.5, 1), alpha=a, nearest=True)
            draw_text(ctx, "缓动曲线", "hand", 40, GREEN, 160, row_e - 100, scale=pop(t - k["bezier"]))
            draw_text(ctx, "两头慢、中间快", "hand", 30, GREY, 160, row_e - 50, alpha=a)
            ga = a * (1 - ease_out((t - k["stair"]) / 0.4))
            gx, gy, gw, gh = 1060, 300, 460, 320
            draw_text(ctx, "贝塞尔缓动曲线", "hand", 44, GREEN, gx + gw / 2, gy - 70, alpha=ga)
            stroke(ctx, line_pts(gx, gy + gh, gx + gw, gy + gh), 1, INK, 3, alpha=ga)
            stroke(ctx, line_pts(gx, gy + gh, gx, gy), 1, INK, 3, alpha=ga)
            draw_text(ctx, "时间", "hand", 28, GREY, gx + gw, gy + gh + 30, anchor="rm", alpha=ga)
            draw_text(ctx, "进度", "hand", 28, GREY, gx - 14, gy, anchor="rm", alpha=ga)
            pts = [(gx + gw * i / 40, gy + gh - gh * (3 * (i / 40) ** 2 - 2 * (i / 40) ** 3)) for i in range(41)]
            stroke(ctx, pts, ease_out((t - k["bezier"]) / 1.0), GREEN, 6, alpha=ga)
            stroke(ctx, line_pts(gx, gy + gh, gx + gw, gy), 1, GREY, 2, alpha=ga, dash=[8, 8])
            for (hx, hy), (px, py) in [((gx + gw * 0.45, gy + gh), (gx, gy + gh)), ((gx + gw * 0.55, gy), (gx + gw, gy))]:
                stroke(ctx, line_pts(px, py, hx, hy, 4), 1, ORANGE, 3, alpha=ga, dash=[8, 6])
                ctx.set_source_rgba(*rgb(ORANGE, ga))
                ctx.arc(hx, hy, 11, 0, 2 * math.pi)
                ctx.fill()
            if u_play is not None:
                e = 3 * u_play ** 2 - 2 * u_play ** 3
                ctx.set_source_rgba(*rgb(RED, ga))
                ctx.arc(gx + gw * u_play, gy + gh - gh * e, 11, 0, 2 * math.pi)
                ctx.fill()
            if t >= k["slowfast"]:
                rich(ctx, [("s(t) = 3t", "mono", 40, GREEN), ("2", "mono", 24, GREEN, -14),
                           (" − 2t", "mono", 40, GREEN), ("3", "mono", 24, GREEN, -14)],
                     gx + gw / 2, gy + gh + 90, alpha=ga * ease_out((t - k["slowfast"]) / 0.5))
        if u_play is not None:
            px = tx0 + (tx1 - tx0) * u_play
            stroke(ctx, line_pts(px, ty - 26, px, ty + 14, 3), 1, RED, 3)
        if t >= k["f15"]:
            x15 = (tx0 + tx1) / 2
            s = pop(t - k["f15"])
            ctx.save()
            ctx.translate(x15, ty)
            ctx.scale(s, s)
            fill_round_rect(ctx, -26, -26, 52, 52, 10, (120, 180, 240), 0.35)
            stroke(ctx, rect_pts(-26, -26, 52, 52, 10), 1, BLUE, 3)
            ctx.restore()
            if t >= k["frozen"]:
                draw_text(ctx, "早已写死", "hand", 34, BLUE, x15, ty - 62, scale=pop(t - k["frozen"]), rot=-0.05)
        stair_a = ease_out((t - k["stair"] - 0.3) / 0.4) * (1 - ease_out((t - k["loop_in"]) / 0.5))
        if stair_a > 0:
            bx, by = 1010, 640
            ctx.save()
            ctx.move_to(bx, by)
            for i in range(4):
                ctx.line_to(bx + 110 * i + 110, by - 60 * i)
                ctx.line_to(bx + 110 * i + 110, by - 60 * (i + 1))
            ctx.line_to(bx + 550, by - 240)
            ctx.line_to(bx + 550, by)
            ctx.close_path()
            ctx.set_source_rgba(*rgb((190, 160, 120), stair_a))
            ctx.fill()
            ctx.restore()
            draw_text(ctx, "+10 cm ?", "hand", 48, RED, bx + 300, by - 330, alpha=stair_a, scale=pop(t - k["stair"]))
            draw_text(ctx, "每种坡度都提前画一遍？", "hand", 36, INK, bx + 275, by + 60, alpha=stair_a)

    def _loop(self, ctx, t):
        k = self.k
        cx, cy, r = 1290, 430, 210
        draw_text(ctx, "程序化动画", "hand", 54, ORANGE, cx, 70, scale=pop(t - k["loop_in"]))
        if t >= k["nostore"]:
            draw_text(ctx, "不存姿势，只存规则", "hand", 36, INK, cx, 135, reveal=ease_out((t - k["nostore"]) / 0.8))
        nodes = [("state", "当前状态", "位置 · 速度 · 目标", -90, BLUE),
                 ("rule", "规则 f", "你写的函数", 30, ORANGE),
                 ("draw", "新姿势", "画到屏幕上", 150, GREEN)]
        if t >= k["closed"]:
            pts = ellipse_pts(cx, cy, r, r, a0=-90, turns=1.0, n=120)
            stroke(ctx, jitter(pts, 9, 1.4), ease_out((t - k["closed"]) / 1.2), GREY, 4, dash=[14, 10])
            ang = -90 + (t - k["closed"]) * 80
            px, py = cx + r * math.cos(math.radians(ang)), cy + r * math.sin(math.radians(ang))
            ctx.set_source_rgba(*rgb(RED, ease_out((t - k["closed"] - 1.0) / 0.3)))
            ctx.arc(px, py, 10, 0, 2 * math.pi)
            ctx.fill()
        for key, title, sub, a, col in nodes:
            if t < k[key]:
                continue
            nx, ny = cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))
            s = pop(t - k[key])
            card(ctx, nx - 120, ny - 55, 240, 110, col, (255, 255, 255), s, seed=a % 50)
            draw_text(ctx, title, "hand", 40, col, nx, ny - 14, scale=s)
            draw_text(ctx, sub, "hand", 24, GREY, nx, ny + 28, scale=s)
        if t >= k["next"]:
            a = ease_out((t - k["next"]) / 0.5)
            rich(ctx, [("x", "mono", 40, INK), ("t+1", "mono", 24, INK, 12), (" = f( x", "mono", 40, INK),
                       ("t", "mono", 24, INK, 12), (", ", "mono", 40, INK), ("输入", "hand", 38, INK),
                       (", Δt )", "mono", 40, INK)], cx, 740, alpha=a)

    # ----- 1.2 poke -----
    def draw_poke(self, ctx, t):
        k = self.k
        zoom, focus = 1.9, (560, 760)
        self.world.draw(ctx, t, zoom=zoom, focus=focus)

        def scr(x, y):
            return focus[0] + zoom * (x - focus[0]), focus[1] + zoom * (y - focus[1])

        cap_y = MUSHROOM_BASE[1] - 160
        for tp, side, dur, label, col, size in [(k["poke1"], -1, 0.5, "轻戳", BLUE, 50), (k["poke2"], 1, 0.25, "猛戳！", RED, 72)]:
            near = (MUSHROOM_BASE[0] + side * 130, cap_y)
            far = (MUSHROOM_BASE[0] + side * 330, cap_y + 40)
            if tp - dur <= t < tp + 0.6:
                if t < tp:
                    f = ease_io((t - (tp - dur)) / dur)
                else:
                    f = 1 - ease_io((t - tp) / 0.6)
                x = far[0] + (near[0] - far[0]) * f
                y = far[1] + (near[1] - far[1]) * f
                sx, sy = scr(x, y)
                draw_cursor(ctx, sx, sy, press=1.0 if abs(t - tp) < 0.08 else 0.0, scale=2.4)
            if t >= tp:
                sx, sy = scr(near[0] + side * 60, cap_y - 170)
                draw_text(ctx, label, "hand", size, col, sx, sy, scale=pop(t - tp), stroke=6,
                          alpha=1 - clamp01((t - tp - 2.2) / 0.5))
            if side == 1 and 0 <= t - tp < 0.35:
                sx, sy = scr(*near)
                q = (t - tp) / 0.35
                for i in range(8):
                    a = i * math.pi / 4
                    stroke(ctx, line_pts(sx + 30 * math.cos(a), sy + 30 * math.sin(a),
                                         sx + (40 + 70 * q) * math.cos(a), sy + (40 + 70 * q) * math.sin(a), 3),
                           1, ORANGE, 6, alpha=1 - q)
        if t >= k["norule"]:
            a = ease_out((t - k["norule"]) / 0.5)
            fill_round_rect(ctx, 900, 110, 640, 170, 20, (255, 255, 255), 0.94 * a)
            draw_text(ctx, "同一条规则", "hand", 46, INK, 1220, 160, alpha=a)
            rich(ctx, [("m·a = −k·x − c·v", "mono", 38, BLUE)], 1220, 228, alpha=a)

    # ----- 1.3 two layers -----
    def draw_layers(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        fade = 1 - ease_out((t - k["la_two"]) / 0.5)
        if fade > 0:
            for i, (x, txt, col) in enumerate([(400, "程序化动画", ORANGE), (840, "绑骨动画", BLUE), (1280, "摇头表情包", PURPLE)]):
                s = pop(t - k["la_in"] - 0.6 - 0.5 * i)
                ctx.save()
                ctx.push_group()
                stroke(ctx, jitter(ellipse_pts(x, 330, 200, 90, turns=1.05), 20 + i), 1, col, 5)
                draw_text(ctx, txt, "hand", 46, col, x, 330)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(fade * clamp01(s * 1.5))
                ctx.restore()
            if t >= k["la_q"]:
                draw_text(ctx, "谁包含谁？", "hand", 68, RED, 840, 560, scale=pop(t - k["la_q"]), alpha=fade)
                for x in (620, 1060):
                    stroke(ctx, jitter(line_pts(x - 20, 430, x + 20, 500), 3), 1, GREY, 3, dash=[8, 8], alpha=fade)
        if t < k["la_two"]:
            return
        bands = [(130, "驱动层：动作数值从哪来", BLUE, (234, 241, 252), "drive"),
                 (560, "变形层：数值怎么改画面", ORANGE, (253, 240, 228), "deform")]
        for i, (y, title, col, fill, key) in enumerate(bands):
            p = ease_out((t - k["la_two"] - 0.3 * i) / 0.6)
            fill_round_rect(ctx, 110, y, 1460, 300, 24, fill, p)
            stroke(ctx, jitter(rect_pts(110, y, 1460, 300, 24), 31 + i), p, col, 5)
            draw_text(ctx, title, "hand", 42, col, 150, y + 45, anchor="lm", reveal=ease_out((t - k[key]) / 0.7) if t >= k[key] else 0)
            draw_text(ctx, "上层" if i == 0 else "下层", "hand", 36, col, 1530, y + 45, anchor="rm", alpha=p)
        a = ease_out((t - k["la_two"] - 0.6) / 0.5)
        arrow(ctx, 840, 440, 840, 550, a, INK, 5, seed=5)
        draw_text(ctx, "动作数值", "hand", 34, INK, 870, 495, anchor="lm", alpha=a)
        for key, x, txt in [("d1", 370, "关键帧"), ("d2", 840, "动作捕捉"), ("d3", 1310, "程序化规则")]:
            if t >= k[key]:
                s = pop(t - k[key])
                card(ctx, x - 180, 230, 360, 130, BLUE, (255, 255, 255), s, seed=x % 41)
                draw_text(ctx, txt, "hand", 46, ORANGE if key == "d3" else BLUE, x, 295, scale=s)
        if t >= k["deform"]:
            for i, (x, txt) in enumerate([(370, "绑骨 + 蒙皮"), (840, "变形网格"), (1310, "直接改位置或结构")]):
                s = pop(t - k["deform"] - 0.9 - 0.35 * i)
                card(ctx, x - 200, 660, 400, 130, ORANGE, (255, 255, 255), s, seed=x % 37)
                draw_text(ctx, txt, "hand", 42, ORANGE, x, 725, scale=s)

    # ----- 1.3 skinning and pipeline -----
    ARM = (150, 620, 250, 300)  # shoulder x, y; upper-arm and forearm lengths (the hand sits at the far end)
    ARM_W, ARM_H = 640, 125     # the arm illustration's size on the board
    ARM_ROWS = (0.0, 0.09, 0.53, 0.97, 1.0)  # mesh rows across the picture; the middle three lie on the sleeve

    def _arm(self, t):
        """Linear blend skinning of the arm illustration over two bones; returns joints, elbow angle, mesh points."""
        sx, sy, l1, l2 = self.ARM
        th1 = -0.10 + 0.10 * math.sin(t * 1.3)
        th2 = -0.6 * (0.5 - 0.5 * math.cos(t * 1.7))
        ex, ey = sx + l1 * math.cos(th1), sy + l1 * math.sin(th1)
        wx, wy = ex + l2 * math.cos(th1 + th2), ey + l2 * math.sin(th1 + th2)

        def m1(x, y):
            dx, dy = x - sx, y - sy
            c, s = math.cos(th1), math.sin(th1)
            return sx + c * dx - s * dy, sy + s * dx + c * dy

        def m2(x, y):
            dx, dy = x - (sx + l1), y - sy
            c, s = math.cos(th2), math.sin(th2)
            return m1(sx + l1 + c * dx - s * dy, sy + s * dx + c * dy)

        verts = []
        for v in self.ARM_ROWS:
            for i in range(21):
                x, y = sx - 10 + i * self.ARM_W / 20, sy + (v - 0.5) * self.ARM_H
                w2 = clamp01((x - (sx + 172)) / 140)
                a1, b1 = m1(x, y)
                a2, b2 = m2(x, y)
                verts.append(((1 - w2) * a1 + w2 * a2, (1 - w2) * b1 + w2 * b2, w2))
        return (sx, sy), (ex, ey), (wx, wy), th2, verts

    def draw_skin(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        # the arm rests while it is being rigged and only starts to move once it is skinned
        sh, el, wr, th2, verts = self._arm(max(0.0, t - k["skin"] + 0.3))
        # the arm demo steps aside while the camera is on the pipeline, then comes back for the wide shot
        arm_a = 1 - ease_out((t - k["pipe"] + 0.4) / 0.7) + ease_out((t - k["meme"] + 0.6) / 0.8)
        ctx.push_group()
        tex = self.tex["arm"]
        src, tris = self.arm_mesh
        draw_mesh(ctx, tex, src, [(x, y) for x, y, _ in verts], tris, alpha=ease_out((t - k["sk_in"] - 0.3) / 0.6))
        if t >= k["weights"]:
            a = ease_out((t - k["weights"]) / 0.6)
            skin = verts[21:84]
            for j in range(3):
                stroke(ctx, [(x, y) for x, y, _ in skin[j * 21:(j + 1) * 21]], a, (255, 255, 255), 2, alpha=0.75)
            for i in range(21):
                stroke(ctx, [(skin[i + 21 * j][0], skin[i + 21 * j][1]) for j in range(3)], a, (255, 255, 255), 2,
                       alpha=0.75)
            for x, y, w2 in skin:
                col = (int(43 + 189 * w2), int(91 + 40 * w2), int(168 - 110 * w2))
                ctx.set_source_rgba(1, 1, 1, a)
                ctx.arc(x, y, 7, 0, 2 * math.pi)
                ctx.fill()
                ctx.set_source_rgba(*rgb(col, a))
                ctx.arc(x, y, 5, 0, 2 * math.pi)
                ctx.fill()
            hx, hy, _ = skin[7]
            ctx.set_source_rgba(*rgb(RED, a))
            ctx.set_line_width(4)
            ctx.arc(hx, hy, 15, 0, 2 * math.pi)
            ctx.stroke()
            stroke(ctx, line_pts(hx - 6, hy - 15, hx - 40, hy - 78, 4), a, RED, 3)
            draw_text(ctx, "0.7 × 骨1 + 0.3 × 骨2", "hand", 36, RED, 70, hy - 108, anchor="lm", alpha=a)
        if t >= k["bones"]:
            a = ease_out((t - k["bones"]) / 0.5)
            for (x0, y0), (x1, y1), col in [(sh, el, BLUE), (el, wr, ORANGE)]:
                stroke(ctx, [(x0, y0), (x1, y1)], a, (255, 255, 255), 16)
                stroke(ctx, [(x0, y0), (x1, y1)], a, col, 10)
            for x, y in (sh, el, wr):
                ctx.set_source_rgba(1, 1, 1, a)
                ctx.arc(x, y, 12, 0, 2 * math.pi)
                ctx.fill_preserve()
                ctx.set_source_rgba(*rgb(INK, a))
                ctx.set_line_width(3)
                ctx.stroke()
            draw_text(ctx, "骨1", "hand", 30, BLUE, (sh[0] + el[0]) / 2, (sh[1] + el[1]) / 2 + 98, alpha=a)
            draw_text(ctx, "骨2", "hand", 30, ORANGE, (el[0] + wr[0]) / 2 + 30, (el[1] + wr[1]) / 2 + 98, alpha=a)
        if t >= k["skin"]:
            rich(ctx, [("v′ = Σ w", "mono", 44, INK), ("i", "mono", 26, INK, 13), (" · M", "mono", 44, INK),
                       ("i", "mono", 26, INK, 13), (" · v", "mono", 44, INK)], 460, 170,
                 alpha=ease_out((t - k["skin"]) / 0.5))
            draw_text(ctx, "蒙皮", "hand", 52, GREEN, 460, 95, scale=pop(t - k["skin"]))
        if t >= k["angles"]:
            a = ease_out((t - k["angles"]) / 0.4)
            draw_text(ctx, f"θ = {math.degrees(th2):5.1f}°", "mono", 34, ORANGE, 560, 725, anchor="lm", alpha=a)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(clamp01(arm_a))
        if t >= k["pipe"]:
            draw_text(ctx, "引擎每一帧的流水线", "hand", 48, INK, 1260, 70, reveal=ease_out((t - k["pipe"] - 0.3) / 0.9))
            steps = [("p1", "① 播关键帧", INK), ("p2", "② 程序化层覆盖部分骨骼", ORANGE),
                     ("p34", "③ 蒙皮", INK), ("p34", "④ 渲染", INK)]
            for i, (key, txt, col) in enumerate(steps):
                y = 130 + i * 106
                tin = k[key] + (0.5 if i == 3 else 0)
                if t < tin:
                    g = ease_out((t - k["pipe"] - 0.8 - 0.2 * i) / 0.4)
                    if g > 0:
                        stroke(ctx, rect_pts(960, y, 600, 88, 18), g, GREY, 3, alpha=0.4, dash=[14, 12])
                    continue
                s = pop(t - tin)
                hl = key == "p2"
                card(ctx, 960, y, 600, 88, col, (255, 236, 180) if hl else (255, 255, 255), s, seed=i * 9)
                draw_text(ctx, txt, "hand", 42, col, 1260, y + 44, scale=s)
                if i > 0:
                    arrow(ctx, 1260, y - 24, 1260, y - 2, s, GREY, 3, seed=i, head=10)
        if t >= k["blend"]:
            draw_text(ctx, "最终姿势 = 混合(关键帧, 程序化, w)", "hand", 38, ORANGE, 1260, 590,
                      reveal=ease_out((t - k["blend"]) / 0.9))
        for i, key, txt in [(0, "ex1", "脚贴台阶"), (1, "ex2", "头转向目标"), (2, "ex3", "尾巴甩动")]:
            if t >= k[key]:
                pill(ctx, 1060 + i * 200, 660, txt, ORANGE, pop(t - k[key]), size=32)
        if t >= k["meme"]:
            tm = t - k["meme"]
            a = ease_out(tm / 0.5)
            self._meme(ctx, tm, a, mesh=ease_out((t - k["live2d"]) / 0.6))
            rich(ctx, [("摇头表情包 = ", "hand", 38, PURPLE), ("正弦 + 弹簧", "hand", 38, ORANGE),
                       (" → 变形网格", "hand", 38, PURPLE)], 370, 800, anchor="l", alpha=a)
            if t >= k["live2d"]:
                draw_text(ctx, "（Live2D 把图片切碎拉扯）", "hand", 30, GREY, 1080, 802, anchor="lm",
                          alpha=ease_out((t - k["live2d"]) / 0.5))
        if t >= k["fishvine"]:
            a = ease_out((t - k["fishvine"]) / 0.5)
            draw_image(ctx, self.spr["fish_orange"], 400 + 12 * math.sin(t * 3), 915, scale=0.9, alpha=a, nearest=True)
            draw_image(ctx, self.spr["twig"], 475, 915, scale=0.9, alpha=a, nearest=True)
            rich(ctx, [("鱼群 · 藤蔓 = ", "hand", 38, GREEN), ("程序化", "hand", 38, ORANGE),
                       (" → 直接改坐标、改结构", "hand", 38, GREEN)], 525, 915, anchor="l", alpha=a)

    def _meme(self, ctx, tm, alpha, mesh=0.0):
        """The head-shake sticker: a deforming grid under the picture, a sine sways the body, a lagging spring the hair."""
        tex = self.tex["meme"]
        tw, th = tex.get_width(), tex.get_height()
        sc = 320 / th
        x0, y0 = 195 - tw * sc / 2, 720
        src, tris = self.meme_mesh
        sway = 0.11 * math.sin(tm * 5)
        lag = math.sin(tm * 5 - 1.3)
        px, py = x0 + tw * sc / 2, y0 + th * sc
        c, s = math.cos(sway), math.sin(sway)
        dst = []
        for u, v in src:
            x, y = x0 + u * sc, y0 + v * sc
            dx, dy = x - px, y - py
            x, y = px + c * dx - s * dy, py + s * dx + c * dy
            side = clamp01((abs(u / tw - 0.5) - 0.2) / 0.3)
            low = clamp01((v / th - 0.3) / 0.7)
            dst.append((x + 34 * lag * side * low * low, y))
        draw_mesh(ctx, tex, src, dst, tris, alpha=alpha)
        if mesh > 0:
            nx, ny = self.MEME_GRID
            for j in range(ny + 1):
                stroke(ctx, dst[j * (nx + 1):(j + 1) * (nx + 1)], mesh, PURPLE, 1.6, alpha=0.55)
            for i in range(nx + 1):
                stroke(ctx, [dst[j * (nx + 1) + i] for j in range(ny + 1)], mesh, PURPLE, 1.6, alpha=0.55)

    # ----- 1.4 Live2D in one breath: three sources mixed, the same idea as "keyframes first, procedural on top" -----
    L2D_CANVAS = (600, 720)                  # every layer is drawn on this canvas, so they stack by themselves
    L2D_GRID = (8, 10)
    L2D_ORDER = ("back", "body", "head", "front")
    NECK = (300, 470)
    L2D_POSES = (0.0, -1.0, 0.7, -0.5, 1.0)  # head angles the hand-keyed "big motion" steps through

    def _l2d_sim(self, t0, total):
        """Per-frame demo parameters from t0 on: a head angle that moves pose to pose like keyframes, and how far
        a spring chasing that angle trails behind it, which is what swings the hair."""
        n = int(total * FPS) + 2
        w, zeta, sub = 2 * math.pi * 1.3, 0.22, 8
        dt = 1 / FPS / sub
        poses = self.L2D_POSES
        chase = vel = 0.0
        axs, hairs = [], []
        for i in range(n):
            for j in range(sub):
                tau = (i * sub + j) * dt
                step = int(tau / 1.3)
                p0, p1 = poses[step % len(poses)], poses[(step + 1) % len(poses)]
                ax = p0 + (p1 - p0) * ease_io((tau - step * 1.3) / 0.55)
                vel += (w * w * (ax - chase) - 2 * zeta * w * vel) * dt
                chase += vel * dt
            axs.append(ax)
            hairs.append(max(-1.3, min(1.3, 1.6 * (chase - ax))))
        return axs, hairs

    def _l2d_pts(self, name, ax=0.0, breath=0.0, hair=0.0):
        """Mesh points of one layer on the canvas for the given parameters.

        ax: head angle, -1..1 (parts nearer the viewer shift further than far ones); breath, hair: about -1..1.
        """
        out = []
        for u, v in self.l2d_mesh[0]:
            x, y = u, v
            if name == "body":
                x = 300 + (x - 300) * (1 + 0.012 * breath)
                y = 720 - (720 - y) * (1 + 0.03 * breath)
            else:
                near = math.cos(math.pi / 2 * max(-1.0, min(1.0, (u - 300) / 210))) ** 2
                if name == "head":
                    x += ax * (6 + 30 * near)
                elif name == "front":
                    x += ax * (14 + 34 * near) + hair * 26 * clamp01((v - 150) / 230) ** 2
                else:
                    x += -ax * 14 * (1 - v / 720) + hair * 44 * clamp01((v - 200) / 500) ** 2
                y -= 6 * breath
            out.append((x, y))
        return out

    def _l2d_draw(self, ctx, cx, cy, sc, ax=0.0, breath=0.0, hair=0.0, alpha=1.0, wire=0.0):
        """The layered character, centred on (cx, cy) at scale sc, deformed by its parameters."""
        if alpha <= 0:
            return
        src, tris = self.l2d_mesh
        nx, ny = self.L2D_GRID
        ctx.push_group()
        for name in self.L2D_ORDER:
            dst = [(cx + (x - 300) * sc, cy + (y - 360) * sc) for x, y in self._l2d_pts(name, ax, breath, hair)]
            draw_mesh(ctx, self.l2d[name], src, dst, tris)
            if wire > 0 and name == "front":
                for j in range(ny + 1):
                    stroke(ctx, dst[j * (nx + 1):(j + 1) * (nx + 1)], 1, PURPLE, 1.4, alpha=0.4 * wire)
                for i in range(nx + 1):
                    stroke(ctx, [dst[j * (nx + 1) + i] for j in range(ny + 1)], 1, PURPLE, 1.4, alpha=0.4 * wire)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(alpha)

    def draw_l2d(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        title = "Live2D 角色：三种来源混在一起"
        draw_text(ctx, title, "hand", 60, INK, 90, 82, anchor="lm", reveal=ease_out((t - k["l_in"] - 0.2) / 0.9))
        tw = text_size(title, "hand", 60)[0]
        stroke(ctx, jitter(line_pts(90 + tw - 400, 126, 90 + tw - 14, 126), 5), ease_out((t - k["l_three"]) / 0.6), ORANGE, 6)

        # right: the character itself, i.e. the deformation layer; its parameters come from the sources on the left
        i = max(0, min(int((t - self.l2d_t0) * FPS), len(self.l2d_ax) - 1))
        ax = self.l2d_ax[i] if t >= self.l2d_t0 else 0.0
        hair = self.l2d_hair[i] * ease_out((t - k["l_hair"]) / 0.5) if t >= k["l_hair"] else 0.0
        tb = t - k["l_breath"]
        breath = math.sin(tb * 2.4) * ease_out(tb / 0.5) if tb > 0 else 0.0
        a = ease_out((t - k["l_in"] - 0.3) / 0.5)
        pill(ctx, 1260, 168, "变形层：Live2D", PURPLE, pop(t - k["l_in"] - 0.3), size=40)
        card(ctx, 1010, 215, 500, 480, PURPLE, (250, 246, 254), min(1.0, a * 1.2), seed=31)
        self._l2d_draw(ctx, 1260, 458, 0.58, ax=ax, breath=breath, hair=hair, alpha=a, wire=1.0)

        # left: the driver layer; two hand-made sources for the big motion, procedural rules for the details
        pill(ctx, 350, 168, "驱动层：三种来源", BLUE, pop(t - k["l_three"]), size=40)
        for key, y, txt in [("l_src1", 215, "手调关键帧"), ("l_src2", 325, "面部捕捉")]:
            s = pop(t - k[key])
            card(ctx, 90, y, 520, 92, BLUE, (255, 255, 255), s, seed=y % 37)
            draw_text(ctx, txt, "hand", 44, BLUE, 350, y + 46, scale=s)
            arrow(ctx, 622, y + 46, 998, 400 + (y - 270) * 0.3, ease_out((t - k[key] - 0.3) / 0.5), BLUE, 5, seed=y % 29,
                  head=18)
        if t >= k["l_big"]:
            draw_text(ctx, "表情 · 大动作", "hand", 38, BLUE, 810, 262, alpha=ease_out((t - k["l_big"]) / 0.4))
        y = 470
        if t < k["l_proc"]:
            g = ease_out((t - k["l_hair"] + 0.3) / 0.4)
            if g > 0:
                stroke(ctx, rect_pts(90, y, 520, 92, 18), g, ORANGE, 3, alpha=0.6, dash=[14, 12])
        else:
            s = pop(t - k["l_proc"])
            glow = ease_out((t - k["l_auto"]) / 0.4) * (0.75 + 0.25 * math.sin((t - k["l_auto"]) * 5))
            if glow > 0:
                fill_round_rect(ctx, 76, y - 14, 548, 120, 28, (255, 226, 110), 0.6 * glow)
            card(ctx, 90, y, 520, 92, ORANGE, (255, 255, 255), s, seed=17)
            draw_text(ctx, "程序化规则", "hand", 46, ORANGE, 350, y + 46, scale=s)
            arrow(ctx, 622, y + 46, 998, 505, ease_out((t - k["l_proc"] - 0.3) / 0.5), ORANGE, 6, seed=19, head=18)
        if t >= k["l_auto"]:
            draw_text(ctx, "细节自动补上", "hand", 38, ORANGE, 810, 566, alpha=ease_out((t - k["l_auto"]) / 0.4))
        names = [("l_hair", "头发甩动"), ("l_breath", "呼吸"), ("l_blink", "眨眼")]
        widths = [text_size(n, "hand", 38)[0] + 16 for _, n in names]
        x = 350 - (sum(widths) + 20 * 2) / 2
        for (key, n), w in zip(names, widths):
            pill(ctx, x + w / 2, 612, n, ORANGE, pop(t - k[key]), size=38)
            x += w + 20

        # bottom: the link back to the main line
        if t >= k["l_same"]:
            s = pop_soft(t - k["l_same"])
            card(ctx, 90, 745, 1420, 140, GREEN, (238, 248, 240), s, seed=43)
            a = ease_out((t - k["l_same"] - 0.2) / 0.4)
            draw_text(ctx, "游戏角色：", "hand", 48, INK, 130, 815, anchor="lm", alpha=a)
            draw_text(ctx, "关键帧打底", "hand", 48, BLUE, 375, 815, anchor="lm", alpha=ease_out((t - k["l_g1"]) / 0.4))
            draw_text(ctx, "+ 程序化修正", "hand", 48, ORANGE, 640, 815, anchor="lm", alpha=ease_out((t - k["l_g2"]) / 0.4))
            draw_text(ctx, "= 同一个思路", "hand", 60, GREEN, 1230, 813, scale=pop(t - k["l_idea"]), rot=-0.02)

    # ----- 1.3 boundaries -----
    def draw_bound(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        draw_text(ctx, "两个边界", "hand", 60, INK, 830, 80, scale=pop(t - k["bd_in"]))
        if t >= k["bd1"]:
            s = pop_soft(t - k["bd1"])
            card(ctx, 100, 170, 700, 560, BLUE, (234, 241, 252), s, seed=3)
            rich(ctx, [("程序化动画 ", "hand", 44, ORANGE), ("≠", "hand", 54, RED), (" 物理模拟", "hand", 44, BLUE)],
                 450, 250, scale=s)
            draw_text(ctx, "物理只是写规则的素材之一", "hand", 34, INK, 450, 330, alpha=ease_out((t - k["bd1"] - 0.6) / 0.5))
        if t >= k["bd1b"]:
            for i, (txt, col) in enumerate([("物理", BLUE), ("三角函数", ORANGE), ("几何约束", GREEN), ("语法规则", PURPLE)]):
                pill(ctx, 290 + (i % 2) * 320, 450 + (i // 2) * 110, txt, col, pop(t - k["bd1b"] - 0.35 * i), size=38)
        if t >= k["bd2"]:
            s = pop_soft(t - k["bd2"])
            card(ctx, 860, 170, 700, 560, PURPLE, (243, 236, 250), s, seed=8)
            rich(ctx, [("程序化动画 ", "hand", 44, ORANGE), ("≠", "hand", 54, RED), (" AI 动画", "hand", 44, PURPLE)],
                 1210, 250, scale=s)
        rows = [("bd2a", 400, "AI", "海量数据 → 训练 → f", PURPLE), ("bd2b", 560, "程序化", "工程师 → 亲手写 → f", ORANGE)]
        for key, y, who, flow, col in rows:
            if t >= k[key]:
                a = ease_out((t - k[key]) / 0.5)
                draw_text(ctx, who, "hand", 40, col, 915, y, anchor="lm", alpha=a)
                draw_text(ctx, flow, "hand", 36, INK, 1090, y, anchor="lm", reveal=ease_out((t - k[key]) / 1.0))

    # ----- recap: three takeaways -----
    def draw_recap(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        draw_text(ctx, "这一期，记住三件事", "hand", 64, INK, 820, 88, reveal=ease_out((t - k["rc_in"] - 0.5) / 1.0))
        stroke(ctx, jitter(line_pts(540, 134, 1100, 134), 21), ease_out((t - k["rc_three"]) / 0.6), ORANGE, 6)
        rows = [("r1", "r1b", k["r2"] - 0.3, BLUE, (234, 241, 252)),
                ("r2", "r2b", k["r3"] - 0.3, ORANGE, (253, 240, 228)),
                ("r3", "r3b", k["r3b"] + 1.2, PURPLE, (243, 236, 250))]
        for i, (key, key2, done, col, fill) in enumerate(rows):
            if t < k[key]:
                continue
            y = 175 + i * 240
            s = pop_soft(t - k[key])
            card(ctx, 150, y, 1340, 210, col, fill, s, seed=11 + i * 7)
            a = ease_out((t - k[key] - 0.15) / 0.4)
            ctx.set_source_rgba(*rgb(col, a))
            ctx.arc(250, y + 105, 52 * min(1.0, s), 0, 2 * math.pi)
            ctx.fill()
            draw_text(ctx, str(i + 1), "hand", 64, (255, 255, 255), 250, y + 103, alpha=a)
            a2 = ease_out((t - k[key2]) / 0.5)
            if i == 0:
                draw_text(ctx, "不存姿势，只存规则", "hand", 58, col, 345, y + 70, anchor="lm", alpha=a)
                rich(ctx, [("x", "mono", 40, INK), ("t+1", "mono", 24, INK, 12), (" = f( x", "mono", 40, INK),
                           ("t", "mono", 24, INK, 12), (", ", "mono", 40, INK), ("输入", "hand", 38, INK),
                           (", Δt )", "mono", 40, INK), ("    每一帧现场算", "hand", 38, GREY)],
                     345, y + 148, anchor="l", alpha=a2)
            elif i == 1:
                draw_text(ctx, "只管「动作数值从哪来」", "hand", 58, col, 345, y + 70, anchor="lm", alpha=a)
                draw_text(ctx, "画面怎么变形 → 交给绑骨、变形网格这些下层", "hand", 38, INK, 345, y + 148,
                          anchor="lm", alpha=a2)
            else:
                rich(ctx, [("≠", "hand", 64, RED), (" 物理模拟", "hand", 58, col), ("     ≠", "hand", 64, RED),
                           (" AI 动画", "hand", 58, col)], 345, y + 70, anchor="l", alpha=a)
                draw_text(ctx, "规则，是人亲手写出来的", "hand", 38, INK, 345, y + 148, anchor="lm", alpha=a2)
            if t >= done:
                cx, cy = 1400, y + 105
                stroke(ctx, [(cx - 26, cy), (cx - 8, cy + 20), (cx + 28, cy - 24)], ease_out((t - done) / 0.35), GREEN, 10)

    # ----- teaser for episode 2 and end card -----
    def draw_next(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0)
        if t >= k["nx_back"]:
            pill(ctx, 880, 125, "下期预告", ORANGE, pop(t - k["nx_back"]), size=42)
        if t >= k["nx_five"]:
            draw_text(ctx, "五大分支", "hand", 124, BLUE, 880, 240, scale=pop(t - k["nx_five"]), stroke=8)
        # the five categories are named first, in a row; then each one lands on the creature that stands for it
        cats = [("g1", "n1", "① 外力驱动", "① 蘑菇", 360, 735, BLUE), ("g2", "n2", "② 节奏与约束", "② 毛毛虫", 440, 560, GREEN),
                ("g3", "n3", "③ 目标驱动", "③ 变色龙", 1250, 665, ORANGE), ("g4", "n4", "④ 群体涌现", "④ 鱼群", 984, 955, PURPLE),
                ("g5", "n5", "⑤ 结构生长", "⑤ 藤蔓", 1590, 245, (60, 140, 80))]
        widths = [text_size(c[2], "hand", 34)[0] + 16 for c in cats]
        x = 880 - (sum(widths) + 24 * 4) / 2
        for (gkey, nkey, cat, who, sx, sy, col), w in zip(cats, widths):
            if t >= k[gkey]:
                pill(ctx, x + w / 2, 352, cat, col, pop(t - k[gkey]), size=34)
            if t >= k[nkey]:
                pill(ctx, sx, sy, who, col, pop(t - k[nkey]), size=42)
            x += w + 24
        ex = ease_out((t - k["nx_ex"]) / 0.5) * (1 - ease_out((t - k["nx_easy"] + 0.3) / 0.4))
        if ex > 0:
            draw_text(ctx, "角色 = 每一类里的一个例子", "hand", 46, INK, 800, 438, alpha=ex, stroke=5)
        if t >= k["nx_easy"]:
            rich(ctx, [("下一期：", "hand", 46, INK), ("① 外力驱动", "hand", 52, BLUE)], 800, 438,
                 alpha=ease_out((t - k["nx_easy"]) / 0.5))
        end_card(ctx, t - k["bye"], 1)


if __name__ == "__main__":
    run(Ch01, "ch01")
