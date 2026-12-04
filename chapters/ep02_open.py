"""Episode 2 opening: back in the pixel world, a recap of episode 1, the five-branch map, then on to the mushroom.

Usage:
  .venv/bin/python chapters/ep02_open.py --stills 5,30,55
  .venv/bin/python chapters/ep02_open.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.render.engine import (
    BLUE, GREEN, GREY, INK, ORANGE, PURPLE, RED, Chapter, arrow, card, clamp01, draw_image, draw_text, ease_io,
    ease_out, fill_round_rect, line_pts, pill, pop, rect_pts, rgb, rich, run, sprite, stroke,
)
from pipeline.render.world import MUSHROOM_BASE, WORLD_CAM, World, draw_cursor

VINE_GREEN = (60, 140, 80)


class Ep02Open(Chapter):
    SCENES = {"world": "draw_world", "branches": "draw_branches", "go": "draw_go"}
    SCENE_CAM = {"world": WORLD_CAM}
    TAIL = 2.4
    CARD = (100, 680, 290, 282)  # first category card: x, y, w, h; each next one steps 300 right and 135 up

    def setup(self):
        tl, c = self.tl, self.cue
        self.k = k = {
            "hello": tl.start["e2_open"], "last": c("e2_open", "上一期"), "zero": c("e2_open", "一个关键帧都没有"),
            "rule": c("e2_open", "不存姿势"), "live": c("e2_open", "每一帧的动作"),
            "how": c("e2_open", "那规则到底该怎么写"), "open": c("e2_open", "这一期"),
            "br_in": tl.start["e2_cats"], "five": c("e2_cats", "五大分支"),
            "b1": c("e2_cats", "第一类"), "d1": c("e2_cats", "物体自己不出力"), "r1": c("e2_cats", "代表是这朵蘑菇"),
            "b2": c("e2_cats", "第二类"), "d2": c("e2_cats", "身体按固定的节拍"), "r2": c("e2_cats", "代表是毛毛虫"),
            "b3": c("e2_cats", "第三类"), "d3": c("e2_cats", "先定好要够到哪儿"), "r3": c("e2_cats", "代表是变色龙"),
            "b4": c("e2_cats", "第四类"), "d4": c("e2_cats", "每个个体只盯着"), "r4": c("e2_cats", "代表是鱼群"),
            "b5": c("e2_cats", "第五类"), "d5": c("e2_cats", "连形状本身"), "r5": c("e2_cats", "代表是藤蔓"),
            "stairs": c("e2_cats", "从单个点受力出发"),
            "go_in": tl.start["e2_first"], "first": c("e2_first", "第一站"), "cat": c("e2_first", "外力驱动"),
            "mush": c("e2_first", "就拿这朵"), "wind": c("e2_first", "风一吹"), "poke": c("e2_first", "戳一下"),
            "dot": c("e2_first", "其实只有一个"), "start": c("e2_first", "我们就从这里出发"),
        }
        self.world = World(tl.total, tongue_times=[k["hello"] + 3.2], pokes=[(k["poke"] + 0.05, -12.0)])
        self.spr = {n: sprite(n) for n in ["mushroom", "cat_head", "cat_seg", "chameleon", "fish_orange",
                                           "fish_blue", "twig", "bud"]}
        ev = self.events
        for key in ["zero", "b1", "b2", "b3", "b4", "b5", "r1", "r2", "r3", "r4", "r5", "first", "mush"]:
            ev.append((k[key], "pop", 0.4))
        for key in ["rule", "five", "stairs", "dot", "d1", "d2", "d3", "d4", "d5"]:
            ev.append((k[key], "pen", 0.3))
        ev += [(k["hello"] + 3.2, "slurp", 0.4), (k["last"] + 0.8, "whoosh_s", 0.4), (k["how"], "boing", 0.3),
               (k["wind"], "whoosh", 0.4), (k["poke"] + 0.05, "boing", 0.55), (k["poke"] + 0.05, "boom", 0.2),
               (k["start"], "ding", 0.4)]
        # the camera climbs the staircase one card at a time, then pulls back for the whole map
        for i, key in enumerate(["b1", "b2", "b3", "b4", "b5"]):
            cx, cy = self.CARD[0] + 300 * i + self.CARD[2] / 2 + 40, self.CARD[1] - 135 * i + self.CARD[3] / 2 - 15
            self.look(k[key] - 0.4, cx - 350, cy - 243, cx + 350, cy + 243, dur=1.2, zmax=1.9)
        self.back(k["stairs"] - 0.3)

    def schedule(self):
        k, sw = self.k, [s[0] for s in self.tl.switch]
        return [
            (k["hello"] + 0.9, "happy"), (k["last"], "look"), (k["zero"], "point"), (k["rule"], "front"),
            (k["how"], "think"), (k["open"], "happy"),
            (sw[0], "front"), (k["b1"], "point"), (k["b3"], "look"), (k["b4"], "point"), (k["r5"], "look"),
            (k["stairs"], "happy"),
            (sw[1], "look"), (k["cat"], "point"), (k["poke"] + 0.2, "surprised"), (k["dot"], "point"),
            (k["start"], "happy"),
        ]

    # ----- cold open: series title, then last episode in one panel -----
    def draw_world(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0 + 0.03 * clamp01(t / 18))
        lock = 1 - ease_out((t - k["last"] - 0.5) / 0.5)
        if lock > 0:
            draw_text(ctx, "程序化动画", "hand", 136, BLUE, 880, 250, scale=pop(t - 0.5), alpha=lock, stroke=8)
            if t > 1.1:
                ctx.push_group()
                pill(ctx, 880, 375, "合集 · 第 2 集", ORANGE, pop(t - 1.1), size=42)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(lock)
        if t >= k["how"]:
            ctx.set_source_rgba(*rgb((252, 247, 232), 0.78 * ease_out((t - k["how"]) / 0.5)))
            ctx.paint()
        if t >= k["last"] + 0.8:
            p = ease_out((t - k["last"] - 0.8) / 0.5)
            x0, w, h = 330, 1100, 270
            y0 = -300 + 400 * p
            fill_round_rect(ctx, x0 + 6, y0 + 9, w, h, 22, (0, 0, 0), 0.12)
            fill_round_rect(ctx, x0, y0, w, h, 22, (255, 255, 255), 0.96)
            pill(ctx, x0 + 130, y0 + 52, "上期回顾", ORANGE, 1.0, size=36)
            if t >= k["zero"]:
                draw_text(ctx, "关键帧：0", "hand", 44, RED, x0 + w - 160, y0 + 52, scale=pop(t - k["zero"]))
            if t >= k["rule"]:
                draw_text(ctx, "不存姿势，只存规则", "hand", 60, BLUE, x0 + w / 2, y0 + 135,
                          reveal=ease_out((t - k["rule"]) / 0.9))
            if t >= k["live"]:
                rich(ctx, [("x", "mono", 38, INK), ("t+1", "mono", 23, INK, 12), (" = f( x", "mono", 38, INK),
                           ("t", "mono", 23, INK, 12), (", ", "mono", 38, INK), ("输入", "hand", 36, INK),
                           (", Δt )", "mono", 38, INK), ("    每一帧现场算", "hand", 36, GREY)],
                     x0 + w / 2, y0 + 215, alpha=ease_out((t - k["live"]) / 0.5))
        if t >= k["how"]:
            draw_text(ctx, "规则，到底怎么写？", "hand", 116, ORANGE, 880, 560, scale=pop(t - k["how"]), stroke=8,
                      rot=-0.03)
        if t >= k["open"]:
            draw_text(ctx, "这一期：动手拆开五大分支", "hand", 56, INK, 880, 720,
                      reveal=ease_out((t - k["open"]) / 0.9), stroke=5)

    # ----- the five-branch map: the category comes first, the creature only stands for it -----
    def draw_branches(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        draw_text(ctx, "五大分支", "hand", 68, INK, 320, 95, scale=pop(t - k["br_in"]))
        stroke(ctx, line_pts(190, 142, 450, 142), ease_out((t - k["br_in"] - 0.4) / 0.6), ORANGE, 6)
        draw_text(ctx, "按「动作从哪来」分类", "hand", 36, GREY, 320, 190, reveal=ease_out((t - k["br_in"] - 0.8) / 0.9))
        if t >= k["stairs"]:
            p = ease_out((t - k["stairs"]) / 1.4)
            arrow(ctx, 80, 640, 1270, 100, p, RED, 7, seed=12, head=28)
            draw_text(ctx, "由浅入深", "hand", 56, RED, 610, 335, rot=-0.43,
                      alpha=ease_out((t - k["stairs"] - 0.8) / 0.5))
        items = [("① 外力驱动", "自己不出力", "被推了才会动", "蘑菇", BLUE),
                 ("② 节奏与约束", "按节拍自己发力", "各节互相拉住", "毛毛虫", GREEN),
                 ("③ 目标驱动", "先定好要够到哪", "再反推每个关节", "变色龙", ORANGE),
                 ("④ 群体涌现", "个体只看邻居", "凑一起自然成群", "鱼群", PURPLE),
                 ("⑤ 结构生长", "连形状本身", "都按规则长出来", "藤蔓", VINE_GREEN)]
        x0, y0, w, h = self.CARD
        for i, (cat, l1, l2, who, col) in enumerate(items):
            x, y, n = x0 + i * 300, y0 - i * 135, str(i + 1)
            if t < k["b" + n]:
                # empty slots sketch the staircase before each category is named
                g = ease_out((t - k["five"] - 0.18 * i) / 0.4)
                if g > 0:
                    stroke(ctx, rect_pts(x, y, w, h, 18), g, GREY, 3, alpha=0.45, dash=[14, 12])
                    draw_text(ctx, "?", "hand", 72, GREY, x + w / 2, y + h / 2, alpha=0.4 * g)
                continue
            s = pop(t - k["b" + n])
            card(ctx, x, y, w, h, col, (255, 255, 255), s, seed=i * 5)
            ctx.save()
            ctx.translate(x + w / 2, y + h / 2)
            ctx.scale(s, s)
            ctx.translate(-x - w / 2, -y - h / 2)
            draw_text(ctx, cat, "hand", 40, col, x + w / 2, y + 44)
            td = t - k["d" + n]
            draw_text(ctx, l1, "hand", 28, INK, x + w / 2, y + 92, reveal=ease_out(td / 0.6))
            draw_text(ctx, l2, "hand", 28, INK, x + w / 2, y + 128, reveal=ease_out((td - 0.9) / 0.6))
            tr = t - k["r" + n]
            if tr >= 0:
                a = ease_out(tr / 0.4)
                stroke(ctx, line_pts(x + 22, y + 156, x + w - 22, y + 156, 6), a, col, 2, alpha=0.5, dash=[8, 8])
                draw_text(ctx, "代表", "hand", 24, GREY, x + 24, y + 182, anchor="lm", alpha=a)
                draw_text(ctx, who, "hand", 34, col, x + w - 24, y + 182, anchor="rm", alpha=a)
                ctx.save()
                ctx.translate(x + w / 2, y + 232)
                ctx.scale(pop(tr), pop(tr))
                self._branch_icon(ctx, i, 0, 0, tr)
                ctx.restore()
            ctx.restore()

    def _branch_icon(self, ctx, i, x, y, tt):
        sp = self.spr
        if i == 0:
            rot = 0.18 * math.sin(tt * 4) * math.exp(-0.3 * tt) + 0.03 * math.sin(tt * 2)
            draw_image(ctx, sp["mushroom"], x, y + 40, scale=0.78, rot=rot, anchor=(0.5, 0.97), nearest=True)
        elif i == 1:
            for j in range(5):
                draw_image(ctx, sp["cat_seg"], x + 40 - j * 22, y + 8 * math.sin(tt * 5 - j * 0.8), scale=0.62, nearest=True)
            draw_image(ctx, sp["cat_head"], x + 64, y + 8 * math.sin(tt * 5 + 0.8), scale=0.62, nearest=True)
        elif i == 2:
            draw_image(ctx, sp["chameleon"], x, y + 3 * math.sin(tt * 2), scale=0.6, nearest=True)
        elif i == 3:
            for j in range(3):
                draw_image(ctx, sp["fish_orange" if j != 1 else "fish_blue"], x - 50 + j * 45 + 10 * math.sin(tt * 2 + j),
                           y + (j - 1) * 18, scale=0.52, nearest=True)
        else:
            g = clamp01(tt / 1.5)
            draw_image(ctx, sp["twig"], x, y + 32, scale=0.4 + 0.55 * g, anchor=(0.5, 1), nearest=True)
            if g >= 1:
                draw_image(ctx, sp["bud"], x + 22, y - 30, scale=0.7 * pop(tt - 1.5), nearest=True)

    # ----- first stop: external force; the world is cleared away so only the mushroom and its one point remain -----
    def draw_go(self, ctx, t):
        k = self.k
        zoom, focus = 1.9, (560, 760)
        self.world.draw(ctx, t, zoom=zoom, focus=focus)

        def scr(x, y):
            return focus[0] + zoom * (x - focus[0]), focus[1] + zoom * (y - focus[1])

        # the busy world dims as soon as the topic is named and is wiped once the explanation starts
        veil = 0.86 * ease_out((t - k["first"]) / 0.6) + 0.14 * ease_io((t - k["dot"] + 0.8) / 0.8)
        if veil > 0:
            ctx.push_group()
            self.draw_board(ctx)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(veil)
            bx, by = scr(*MUSHROOM_BASE)
            g = ease_out((t - k["first"]) / 0.6)
            stroke(ctx, [(bx - 330 + 33 * j, by + 4 + 3 * math.sin(j * 1.7)) for j in range(21)], g, INK, 5,
                   alpha=0.55 * veil)
            self.world.draw_mushroom(ctx, t, zoom=zoom, focus=focus)
        if t >= k["first"]:
            pill(ctx, 1110, 150, "第一站", ORANGE, pop(t - k["first"]), size=48)
        if t >= k["cat"]:
            draw_text(ctx, "外力驱动", "hand", 112, BLUE, 1110, 275, scale=pop(t - k["cat"]), stroke=8)
        if t >= k["mush"]:
            draw_text(ctx, "代表：蘑菇", "hand", 46, GREY, 1110, 385, alpha=ease_out((t - k["mush"]) / 0.4), stroke=5)
        wind_a = ease_out((t - k["wind"]) / 0.4) * (1 - ease_out((t - k["poke"] + 0.3) / 0.4))
        if wind_a > 0:
            for i in range(5):
                x = ((t - k["wind"]) * 900 + i * 520) % 2400 - 300
                y = 420 + i * 95 + 18 * math.sin(t * 2 + i)
                pts = [(x + j * 22, y + 12 * math.sin(j * 0.55 + i)) for j in range(12)]
                stroke(ctx, pts, 1, (255, 255, 255), 9, alpha=0.75 * wind_a)
                stroke(ctx, pts, 1, (120, 170, 220), 4, alpha=0.8 * wind_a)
        cap_y = MUSHROOM_BASE[1] - 160
        tp = k["poke"]
        near, far = (MUSHROOM_BASE[0] + 130, cap_y), (MUSHROOM_BASE[0] + 330, cap_y + 40)
        if tp - 0.3 <= t < tp + 0.6:
            f = ease_io((t - (tp - 0.3)) / 0.3) if t < tp else 1 - ease_io((t - tp) / 0.6)
            sx, sy = scr(far[0] + (near[0] - far[0]) * f, far[1] + (near[1] - far[1]) * f)
            draw_cursor(ctx, sx, sy, press=1.0 if abs(t - tp) < 0.08 else 0.0, scale=2.4)
        if 0 <= t - tp < 0.35:
            sx, sy = scr(*near)
            q = (t - tp) / 0.35
            for i in range(8):
                a = i * math.pi / 4
                stroke(ctx, line_pts(sx + 30 * math.cos(a), sy + 30 * math.sin(a),
                                     sx + (40 + 70 * q) * math.cos(a), sy + (40 + 70 * q) * math.sin(a), 3),
                       1, ORANGE, 6, alpha=1 - q)
        if t >= k["dot"]:
            a = ease_out((t - k["dot"]) / 0.5)
            ang = self.world.mushroom_angle(t)
            arm = 128
            bx, by = scr(*MUSHROOM_BASE)
            px, py = scr(MUSHROOM_BASE[0] + arm * math.sin(ang), MUSHROOM_BASE[1] - arm * math.cos(ang))
            stroke(ctx, line_pts(bx, by, px, py, 8), a, (255, 255, 255), 9, dash=[16, 12])
            stroke(ctx, line_pts(bx, by, px, py, 8), a, INK, 4, dash=[16, 12])
            s = pop(t - k["dot"])
            ctx.set_source_rgba(1, 1, 1, min(1.0, s))
            ctx.arc(px, py, 30 * s, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgba(*rgb(RED, min(1.0, s)))
            ctx.arc(px, py, 22 * s, 0, 2 * math.pi)
            ctx.fill()
            push = ease_out((t - k["dot"] - 0.5) / 0.5)
            if push > 0:
                arrow(ctx, px + 40, py, px + 250, py, push, (255, 255, 255), 14, seed=3, head=30)
                arrow(ctx, px + 40, py, px + 250, py, push, RED, 7, seed=3, head=30)
                draw_text(ctx, "外力", "hand", 52, RED, px + 150, py - 55, alpha=push, stroke=6)
            draw_text(ctx, "= 一个被外力推着走的点", "hand", 58, INK, 1110, 490,
                      reveal=ease_out((t - k["dot"] - 0.3) / 1.0), stroke=5)
            stroke(ctx, line_pts(790, 535, 1430, 535, 12), ease_out((t - k["dot"] - 1.0) / 0.6), ORANGE, 6)


if __name__ == "__main__":
    run(Ep02Open, "ep02_open")
