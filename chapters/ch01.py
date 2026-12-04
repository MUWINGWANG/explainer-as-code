"""Chapter 0 + 1: opening, CG coordinates, keyframe vs procedural, two-layer diagram, skinning, five branches.

Usage:
  .venv/bin/python chapters/ch01.py --stills 5,40,80
  .venv/bin/python chapters/ch01.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cairo
from PIL import Image

from pipeline.render.engine import (
    BLUE, GREEN, INK, ORANGE, RED, ROOT, Chapter, arrow, clamp01, draw_image, draw_text, ease_io, ease_out,
    ellipse_pts, fill_round_rect, jitter, line_pts, pil_to_surface, pop, rect_pts, rgb, run, stroke, text_size,
)
from pipeline.render.world import MUSHROOM_BASE, World, draw_cursor

GREY = (120, 120, 130)
PURPLE = (140, 90, 190)


def sprite(name):
    return pil_to_surface(Image.open(ROOT / f"assets/sprites/{name}.png"))


def rich(ctx, segs, x, y, anchor="m", alpha=1.0, scale=1.0):
    """Lay out (text, font, size, color[, dy]) segments on one baseline; used for subscripts and mixed fonts."""
    widths = [text_size(s[0], s[1], s[2])[0] - 10 for s in segs]
    total = sum(widths)
    x0 = {"l": 0, "m": -total / 2, "r": -total}[anchor]
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    cx = x0
    for s, w in zip(segs, widths):
        dy = s[4] if len(s) > 4 else 0
        draw_text(ctx, s[0], s[1], s[2], s[3], cx - 5, dy, anchor="lm", alpha=alpha)
        cx += w
    ctx.restore()


def pill(ctx, x, y, txt, col, s=1.0, size=30, fill=(255, 255, 255)):
    if s <= 0:
        return
    tw, th = text_size(txt, "hand", size)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    fill_round_rect(ctx, -tw / 2 - 8, -th / 2 + 2, tw + 16, th - 4, (th - 4) / 2, fill)
    stroke(ctx, rect_pts(-tw / 2 - 8, -th / 2 + 2, tw + 16, th - 4, (th - 4) / 2 - 1), 1, col, 3)
    draw_text(ctx, txt, "hand", size, col, 0, 0)
    ctx.restore()


def card(ctx, x, y, w, h, col, fill, s=1.0, seed=0, width=4):
    if s <= 0:
        return
    ctx.save()
    ctx.translate(x + w / 2, y + h / 2)
    ctx.scale(s, s)
    ctx.translate(-x - w / 2, -y - h / 2)
    fill_round_rect(ctx, x, y, w, h, 18, fill)
    stroke(ctx, jitter(rect_pts(x, y, w, h, 18), seed), 1, col, width)
    ctx.restore()


class Ch01(Chapter):
    SCENES = {"world": "draw_world", "cg": "draw_cg", "kf": "draw_kf", "poke": "draw_poke",
              "layers": "draw_layers", "skin": "draw_skin", "bound": "draw_bound", "branches": "draw_branches"}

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
            "bd_in": tl.start["c1_bound"], "bd1": c("c1_bound", "不等于物理模拟"), "bd1b": c("c1_bound", "三角函数"),
            "bd2": c("c1_bound", "不等于 AI 动画"), "bd2a": c("c1_bound", "海量数据"), "bd2b": c("c1_bound", "工程师亲手"),
            "br_in": tl.start["c1_branch"], "b1": c("c1_branch", "蘑菇"), "b2": c("c1_branch", "毛毛虫"),
            "b3": c("c1_branch", "变色龙"), "b4": c("c1_branch", "鱼群"), "b5": c("c1_branch", "藤蔓"),
            "stairs": c("c1_branch", "从单个点受力出发"), "detail": c("c1_branch", "数学和工程细节"),
        }
        self.world = World(tl.total, tongue_times=[k["tongue"]],
                           pokes=[(k["poke1"] + 0.05, 5.0), (k["poke2"] + 0.05, -14.0)])
        self.spr = {n: sprite(n) for n in ["mushroom", "cat_head", "cat_seg", "chameleon", "fish_orange",
                                           "fish_blue", "twig", "bud", "leaf"]}
        ev = self.events
        for key in ["panel", "zero", "card1", "card3", "card2", "kf0", "kf30", "state", "rule", "draw",
                    "d1", "d2", "d3", "p1", "p2", "ex1", "ex2", "ex3", "bd1", "bd2", "b1", "b2", "b3", "b4", "b5"]:
            ev.append((k[key], "pop", 0.4))
        for key in ["cg_title", "branch", "interp", "bezier", "next", "la_two", "deform", "bones", "weights",
                    "blend", "stairs"]:
            ev.append((k[key], "pen", 0.3))
        ev += [(k["tongue"], "slurp", 0.5), (k["sweep"], "tick", 0.35), (k["title"], "ding", 0.45),
               (k["frozen"], "tick", 0.4), (k["stair"], "boing", 0.3), (k["poke1"] + 0.05, "boing", 0.35),
               (k["poke2"] + 0.05, "boing", 0.6), (k["poke2"] + 0.05, "boom", 0.25), (k["detail"], "ding", 0.35)]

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
            (sw[5], "front"), (k["bd1"], "point"), (k["bd2"], "point"), (k["bd2b"], "front"),
            (sw[6], "front"), (k["b1"], "point"), (k["b5"] + 1.0, "look"), (k["stairs"], "front"),
            (k["detail"], "happy"),
        ]

    # ----- 0 opening world -----
    def draw_world(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0 + 0.04 * clamp01(t / 20))
        self._keyframe_panel(ctx, t)
        if t >= k["title"]:
            s = pop(t - k["title"])
            draw_text(ctx, "程序化动画", "hand", 132, BLUE, 960, 330, scale=s, stroke=8)
            draw_text(ctx, "Procedural Animation", "hand", 40, INK, 960, 425,
                      alpha=ease_out((t - k["title"] - 0.3) / 0.5), stroke=4)

    def _keyframe_panel(self, ctx, t):
        k = self.k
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
        draw_text(ctx, "计算机图形学", "hand", 76, INK, 960, 110, reveal=ease_out((t - k["cg_title"]) / 0.9))
        stroke(ctx, jitter(line_pts(730, 160, 1190, 160), 3), ease_out((t - k["cg_title"] - 0.5) / 0.6), BLUE, 6)
        if t >= k["cg_three"]:
            draw_text(ctx, "三大块", "hand", 34, GREY, 1260, 115, anchor="lm", alpha=ease_out((t - k["cg_three"]) / 0.4))
        cards = [("card1", 270, "建模", "长什么样", BLUE, (231, 239, 252)),
                 ("card2", 790, "动画与模拟", "怎么动起来", GREEN, (229, 246, 235)),
                 ("card3", 1310, "渲染", "光怎么变成像素", ORANGE, (253, 238, 226))]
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
            fill_round_rect(ctx, x, 220, 340, 250, 20, fill)
            stroke(ctx, jitter(rect_pts(x, 220, 340, 250, 20), len(key) * 7 + x % 13), 1, col, 5)
            draw_text(ctx, title, "hand", 54, col, cx, 300)
            draw_text(ctx, sub, "hand", 32, INK, cx, 370)
            ctx.restore()
        if t >= k["branch"]:
            tb = t - k["branch"]
            for i, (bx, label, col) in enumerate([(330, "关键帧", INK), (790, "动作捕捉", INK), (1250, "程序化动画", ORANGE)]):
                ta = tb - 0.25 * i
                arrow(ctx, 960, 488, bx + 170, 600, ease_out(ta / 0.45), GREEN, 5, seed=40 + i)
                if ta > 0.35:
                    card(ctx, bx, 612, 340, 96, col, (255, 255, 255), pop(ta - 0.35), seed=60 + i)
                    draw_text(ctx, label, "hand", 44, col, bx + 170, 660, scale=pop(ta - 0.35))
            stroke(ctx, jitter(ellipse_pts(1420, 660, 230, 82, turns=1.12), 77, 2.5), ease_out((tb - 1.3) / 0.7), RED, 6)
            if tb > 2.0:
                draw_text(ctx, "今天的主角", "hand", 36, RED, 1420, 790, alpha=ease_out((tb - 2.0) / 0.4))

    # ----- 1.2 keyframes vs procedural -----
    def draw_kf(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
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
            gx, gy, gw, gh = 1080, 300, 460, 320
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
            bx, by = 1060, 640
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
            draw_text(ctx, "每种坡度都提前画一遍？", "hand", 34, INK, bx + 275, by + 60, alpha=stair_a)
        if t >= k["loop_in"]:
            self._loop(ctx, t)

    def _loop(self, ctx, t):
        k = self.k
        cx, cy, r = 1350, 430, 210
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
            fill_round_rect(ctx, 1020, 120, 640, 150, 20, (255, 255, 255), 0.92 * a)
            draw_text(ctx, "同一条规则", "hand", 40, INK, 1340, 165, alpha=a)
            rich(ctx, [("m·a = −k·x − c·v", "mono", 34, BLUE)], 1340, 225, alpha=a)

    # ----- 1.3 two layers -----
    def draw_layers(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        fade = 1 - ease_out((t - k["la_two"]) / 0.5)
        if fade > 0:
            for i, (x, txt, col) in enumerate([(480, "程序化动画", ORANGE), (960, "绑骨动画", BLUE), (1440, "摇头表情包", PURPLE)]):
                s = pop(t - k["la_in"] - 0.6 - 0.5 * i)
                ctx.save()
                ctx.push_group()
                stroke(ctx, jitter(ellipse_pts(x, 330, 200, 90, turns=1.05), 20 + i), 1, col, 5)
                draw_text(ctx, txt, "hand", 46, col, x, 330)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(fade * clamp01(s * 1.5))
                ctx.restore()
            if t >= k["la_q"]:
                draw_text(ctx, "谁包含谁？", "hand", 64, RED, 960, 560, scale=pop(t - k["la_q"]), alpha=fade)
                for x in (720, 1200):
                    stroke(ctx, jitter(line_pts(x - 20, 430, x + 20, 500), 3), 1, GREY, 3, dash=[8, 8], alpha=fade)
        if t < k["la_two"]:
            return
        bands = [(130, "驱动层：动作数值从哪来", BLUE, (234, 241, 252), "drive"),
                 (560, "变形层：数值怎么改画面", ORANGE, (253, 240, 228), "deform")]
        for i, (y, title, col, fill, key) in enumerate(bands):
            p = ease_out((t - k["la_two"] - 0.3 * i) / 0.6)
            fill_round_rect(ctx, 150, y, 1500, 300, 24, fill, p)
            stroke(ctx, jitter(rect_pts(150, y, 1500, 300, 24), 31 + i), p, col, 5)
            draw_text(ctx, title, "hand", 40, col, 190, y + 45, anchor="lm", reveal=ease_out((t - k[key]) / 0.7) if t >= k[key] else 0)
            draw_text(ctx, "上层" if i == 0 else "下层", "hand", 34, col, 1610, y + 45, anchor="rm", alpha=p)
        a = ease_out((t - k["la_two"] - 0.6) / 0.5)
        arrow(ctx, 900, 440, 900, 550, a, INK, 5, seed=5)
        draw_text(ctx, "动作数值", "hand", 30, INK, 930, 495, anchor="lm", alpha=a)
        for key, x, txt in [("d1", 420, "关键帧"), ("d2", 900, "动作捕捉"), ("d3", 1380, "程序化规则")]:
            if t >= k[key]:
                s = pop(t - k[key])
                card(ctx, x - 180, 230, 360, 130, BLUE, (255, 255, 255), s, seed=x % 41)
                draw_text(ctx, txt, "hand", 46, ORANGE if key == "d3" else BLUE, x, 295, scale=s)
        if t >= k["deform"]:
            for i, (x, txt) in enumerate([(420, "绑骨 + 蒙皮"), (900, "变形网格"), (1380, "直接改位置或结构")]):
                s = pop(t - k["deform"] - 0.9 - 0.35 * i)
                card(ctx, x - 200, 660, 400, 130, ORANGE, (255, 255, 255), s, seed=x % 37)
                draw_text(ctx, txt, "hand", 42, ORANGE, x, 725, scale=s)

    # ----- 1.3 skinning and pipeline -----
    def _arm(self, t):
        sx, sy = 150, 500
        l1, l2 = 330, 290
        th1 = -0.15 + 0.12 * math.sin(t * 1.3)
        th2 = -0.95 * (0.5 - 0.5 * math.cos(t * 1.7))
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
        for row in (-58, 58):
            for i in range(21):
                x, y = sx + i * 30, sy + row
                w2 = clamp01((x - (sx + 255)) / 150)
                a1, b1 = m1(x, y)
                a2, b2 = m2(x, y)
                verts.append(((1 - w2) * a1 + w2 * a2, (1 - w2) * b1 + w2 * b2, w2))
        return (sx, sy), (ex, ey), (wx, wy), th2, verts

    def draw_skin(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        sh, el, wr, th2, verts = self._arm(t - k["bones"] if t > k["bones"] else 0.0)
        if t >= k["weights"]:
            a = ease_out((t - k["weights"]) / 0.6)
            top, bot = verts[:21], verts[21:]
            ctx.save()
            ctx.move_to(top[0][0], top[0][1])
            for v in top[1:]:
                ctx.line_to(v[0], v[1])
            for v in reversed(bot):
                ctx.line_to(v[0], v[1])
            ctx.close_path()
            ctx.set_source_rgba(*rgb((150, 205, 120), 0.55 * a))
            ctx.fill_preserve()
            ctx.set_source_rgba(*rgb((70, 140, 60), a))
            ctx.set_line_width(3)
            ctx.stroke()
            for x, y, w2 in verts:
                col = (int(60 + 180 * w2), int(120 - 40 * w2), int(200 - 150 * w2))
                ctx.set_source_rgba(*rgb(col, a))
                ctx.arc(x, y, 6, 0, 2 * math.pi)
                ctx.fill()
            hx, hy, _ = verts[10]
            ctx.set_source_rgba(*rgb(RED, a))
            ctx.set_line_width(4)
            ctx.arc(hx, hy, 15, 0, 2 * math.pi)
            ctx.stroke()
            ctx.restore()
            stroke(ctx, line_pts(hx, hy - 15, hx - 40, hy - 95, 4), a, RED, 3)
            draw_text(ctx, "0.7 × 骨1 + 0.3 × 骨2", "hand", 36, RED, hx - 40, hy - 125, alpha=a)
        if t >= k["bones"]:
            a = ease_out((t - k["bones"]) / 0.5)
            for (x0, y0), (x1, y1), col in [(sh, el, BLUE), (el, wr, ORANGE)]:
                stroke(ctx, [(x0, y0), (x1, y1)], a, col, 12)
            for x, y in (sh, el, wr):
                ctx.set_source_rgba(1, 1, 1, a)
                ctx.arc(x, y, 12, 0, 2 * math.pi)
                ctx.fill_preserve()
                ctx.set_source_rgba(*rgb(INK, a))
                ctx.set_line_width(3)
                ctx.stroke()
            draw_text(ctx, "骨1", "hand", 30, BLUE, (sh[0] + el[0]) / 2, (sh[1] + el[1]) / 2 + 80, alpha=a)
            draw_text(ctx, "骨2", "hand", 30, ORANGE, (el[0] + wr[0]) / 2 + 30, (el[1] + wr[1]) / 2 + 70, alpha=a)
        if t >= k["skin"]:
            rich(ctx, [("v′ = Σ w", "mono", 44, INK), ("i", "mono", 26, INK, 13), (" · M", "mono", 44, INK),
                       ("i", "mono", 26, INK, 13), (" · v", "mono", 44, INK)], 460, 170,
                 alpha=ease_out((t - k["skin"]) / 0.5))
            draw_text(ctx, "蒙皮", "hand", 52, GREEN, 460, 95, scale=pop(t - k["skin"]))
        if t >= k["angles"]:
            a = ease_out((t - k["angles"]) / 0.4)
            draw_text(ctx, f"θ = {math.degrees(th2):5.1f}°", "mono", 32, ORANGE, el[0] - 10, el[1] + 120, anchor="lm", alpha=a)
        if t >= k["pipe"]:
            steps = [("p1", "① 播关键帧", INK), ("p2", "② 程序化层覆盖部分骨骼", ORANGE),
                     ("p34", "③ 蒙皮", INK), ("p34", "④ 渲染", INK)]
            for i, (key, txt, col) in enumerate(steps):
                y = 90 + i * 115
                tin = k[key] + (0.5 if i == 3 else 0)
                if t < tin:
                    continue
                s = pop(t - tin)
                hl = key == "p2"
                card(ctx, 1000, y, 640, 88, col, (255, 236, 180) if hl else (255, 255, 255), s, seed=i * 9)
                draw_text(ctx, txt, "hand", 42, col, 1320, y + 44, scale=s)
                if i > 0:
                    arrow(ctx, 1320, y - 26, 1320, y - 2, s, GREY, 3, seed=i, head=10)
        if t >= k["blend"]:
            draw_text(ctx, "最终姿势 = 混合(关键帧, 程序化, w)", "hand", 38, ORANGE, 1320, 565,
                      reveal=ease_out((t - k["blend"]) / 0.9))
        for i, key, txt in [(0, "ex1", "脚贴台阶"), (1, "ex2", "头转向目标"), (2, "ex3", "尾巴甩动")]:
            if t >= k[key]:
                pill(ctx, 1100 + i * 215, 635, txt, ORANGE, pop(t - k[key]), size=32)
        if t >= k["meme"]:
            a = ease_out((t - k["meme"]) / 0.5)
            hx, hy = 210, 760
            sway = 0.25 * math.sin((t - k["meme"]) * 5)
            ctx.save()
            ctx.translate(hx, hy + 50)
            ctx.rotate(sway)
            ctx.set_source_rgba(*rgb((255, 226, 200), a))
            ctx.arc(0, -50, 46, 0, 2 * math.pi)
            ctx.fill_preserve()
            ctx.set_source_rgba(*rgb(INK, a))
            ctx.set_line_width(3)
            ctx.stroke()
            for ex in (-16, 16):
                ctx.arc(ex, -56, 5, 0, 2 * math.pi)
                ctx.fill()
            lag = 0.4 * math.sin((t - k["meme"]) * 5 - 1.2)
            for side in (-1, 1):
                stroke(ctx, [(side * 40, -80), (side * 70 + 30 * lag, -30), (side * 60 + 50 * lag, 20)], a, (60, 40, 30), 7)
            ctx.restore()
            rich(ctx, [("摇头表情包 = ", "hand", 38, PURPLE), ("正弦 + 弹簧", "hand", 38, ORANGE),
                       (" → 变形网格", "hand", 38, PURPLE)], 300, 770, anchor="l", alpha=a)
            if t >= k["live2d"]:
                draw_text(ctx, "（Live2D 把图片切碎拉扯）", "hand", 28, GREY, 1000, 770, anchor="lm",
                          alpha=ease_out((t - k["live2d"]) / 0.5))
        if t >= k["fishvine"]:
            a = ease_out((t - k["fishvine"]) / 0.5)
            draw_image(ctx, self.spr["fish_orange"], 175 + 12 * math.sin(t * 3), 900, scale=0.9, alpha=a, nearest=True)
            draw_image(ctx, self.spr["twig"], 250, 900, scale=0.9, alpha=a, nearest=True)
            rich(ctx, [("鱼群 · 藤蔓 = ", "hand", 38, GREEN), ("程序化", "hand", 38, ORANGE),
                       (" → 直接改坐标、改结构", "hand", 38, GREEN)], 300, 900, anchor="l", alpha=a)

    # ----- 1.3 boundaries -----
    def draw_bound(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        draw_text(ctx, "两个边界", "hand", 56, INK, 900, 80, scale=pop(t - k["bd_in"]))
        if t >= k["bd1"]:
            s = pop(t - k["bd1"])
            card(ctx, 150, 170, 700, 560, BLUE, (234, 241, 252), s, seed=3)
            rich(ctx, [("程序化动画 ", "hand", 44, ORANGE), ("≠", "hand", 54, RED), (" 物理模拟", "hand", 44, BLUE)],
                 500, 250, scale=s)
            draw_text(ctx, "物理只是写规则的素材之一", "hand", 32, INK, 500, 330, alpha=ease_out((t - k["bd1"] - 0.6) / 0.5))
        if t >= k["bd1b"]:
            for i, (txt, col) in enumerate([("物理", BLUE), ("三角函数", ORANGE), ("几何约束", GREEN), ("语法规则", PURPLE)]):
                pill(ctx, 340 + (i % 2) * 320, 450 + (i // 2) * 110, txt, col, pop(t - k["bd1b"] - 0.35 * i), size=38)
        if t >= k["bd2"]:
            s = pop(t - k["bd2"])
            card(ctx, 950, 170, 700, 560, PURPLE, (243, 236, 250), s, seed=8)
            rich(ctx, [("程序化动画 ", "hand", 44, ORANGE), ("≠", "hand", 54, RED), (" AI 动画", "hand", 44, PURPLE)],
                 1300, 250, scale=s)
        rows = [("bd2a", 400, "AI", "海量数据 → 训练 → f", PURPLE), ("bd2b", 560, "程序化", "工程师 → 亲手写 → f", ORANGE)]
        for key, y, who, flow, col in rows:
            if t >= k[key]:
                a = ease_out((t - k[key]) / 0.5)
                draw_text(ctx, who, "hand", 40, col, 1010, y, anchor="lm", alpha=a)
                draw_text(ctx, flow, "hand", 36, INK, 1190, y, anchor="lm", reveal=ease_out((t - k[key]) / 1.0))

    # ----- 1.4 five branches -----
    def draw_branches(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        draw_text(ctx, "五大分支", "hand", 60, INK, 300, 90, scale=pop(t - k["br_in"]))
        if t >= k["stairs"]:
            p = ease_out((t - k["stairs"]) / 1.4)
            arrow(ctx, 90, 640, 1380, 100, p, RED, 6, seed=12, head=26)
            draw_text(ctx, "由浅入深", "hand", 52, RED, 660, 330, rot=-0.4, alpha=ease_out((t - k["stairs"] - 0.8) / 0.5))
        items = [("b1", "一阶", "外力", "蘑菇", BLUE), ("b2", "二阶", "节奏与约束", "毛毛虫", GREEN),
                 ("b3", "三阶", "目标与运动学", "变色龙", ORANGE), ("b4", "四阶", "群体与涌现", "鱼群", PURPLE),
                 ("b5", "五阶", "生长与拓扑", "藤蔓", (60, 140, 80))]
        for i, (key, lv, kind, who, col) in enumerate(items):
            if t < k[key]:
                continue
            x, y = 110 + i * 310, 690 - i * 130
            s = pop(t - k[key])
            card(ctx, x, y, 290, 200, col, (255, 255, 255), s, seed=i * 5)
            ctx.save()
            ctx.translate(x + 145, y + 100)
            ctx.scale(s, s)
            ctx.translate(-x - 145, -y - 100)
            draw_text(ctx, lv, "hand", 30, col, x + 22, y + 32, anchor="lm")
            draw_text(ctx, kind, "hand", 30, INK, x + 268, y + 32, anchor="rm")
            draw_text(ctx, who, "hand", 36, col, x + 145, y + 170)
            self._branch_icon(ctx, i, x + 145, y + 105, t - k[key])
            ctx.restore()

    def _branch_icon(self, ctx, i, x, y, tt):
        sp = self.spr
        if i == 0:
            draw_image(ctx, sp["mushroom"], x, y + 40, scale=0.85, rot=0.18 * math.sin(tt * 4) * math.exp(-0.3 * tt) + 0.03 * math.sin(tt * 2),
                       anchor=(0.5, 0.97), nearest=True)
        elif i == 1:
            for j in range(5):
                draw_image(ctx, sp["cat_seg"], x + 40 - j * 22, y + 8 * math.sin(tt * 5 - j * 0.8), scale=0.6, nearest=True)
            draw_image(ctx, sp["cat_head"], x + 64, y + 8 * math.sin(tt * 5 + 0.8), scale=0.6, nearest=True)
        elif i == 2:
            draw_image(ctx, sp["chameleon"], x, y, scale=0.55, nearest=True)
        elif i == 3:
            for j in range(3):
                draw_image(ctx, sp["fish_orange" if j != 1 else "fish_blue"], x - 50 + j * 45 + 10 * math.sin(tt * 2 + j),
                           y + (j - 1) * 18, scale=0.5, nearest=True)
        else:
            g = clamp01(tt / 1.5)
            draw_image(ctx, sp["twig"], x, y + 30, scale=0.4 + 0.5 * g, anchor=(0.5, 1), nearest=True)
            if g >= 1:
                draw_image(ctx, sp["bud"], x + 20, y - 30, scale=0.7, nearest=True)


if __name__ == "__main__":
    run(Ch01, "ch01")
