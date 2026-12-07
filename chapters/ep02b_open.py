"""Episode 2 opening: back in the pixel world, a recap of episode 1, the five-branch map, then this episode's
category (external force) with its definition, other things in the same category, and the mushroom as the example.

`OpenPart` is a mixin; `chapters/ep02b.py` chains it with the category's own scenes into the full episode.
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chapters.ep02b_force import draw_text, mush_face, pill
from pipeline.render.engine import (
    BLUE, GREEN, GREY, INK, ORANGE, PURPLE, RED, arrow, card, clamp01, draw_image, ease_io,
    ease_out, fill_round_rect, line_pts, pill_size, pop, pop_soft, rect_pts, rgb, rich, sprite, stack, stroke,
    stroke_round_rect, text_size,
)
from pipeline.render.series import VINE_GREEN
from pipeline.render.world import MUSHROOM_BASE, World, draw_cursor


class OpenPart:
    OPEN_SCENES = {"world": "draw_world", "branches": "draw_branches", "go": "draw_go"}
    # five category rows, all the same size: x, top of the first row, w, h, pitch
    ROWS = (200, 190, 900, 128, 156)
    EXAMPLE = (1150, 330, 390, 330)  # "the creature is only an example" card: x, y, w, h

    def setup_open(self):
        tl, c = self.tl, self.cue
        self.k = k = {
            "hello": tl.start["e2_open"], "last": c("e2_open", "上一期"), "zero": c("e2_open", "一个关键帧都没有"),
            "rule": c("e2_open", "不存姿势"), "live": c("e2_open", "每一帧的动作"),
            "how": c("e2_open", "那规则到底该怎么写"), "open": c("e2_open", "从这一期开始"),
            "br_in": tl.start["e2_cats"], "five": c("e2_cats", "五大分支"),
            "b1": c("e2_cats", "第一类"), "d1": c("e2_cats", "物体自己不出力"), "r1": c("e2_cats", "代表是这朵蘑菇"),
            "b2": c("e2_cats", "第二类"), "d2": c("e2_cats", "身体按固定的节拍"), "r2": c("e2_cats", "代表是毛毛虫"),
            "b3": c("e2_cats", "第三类"), "d3": c("e2_cats", "先定好要够到哪儿"), "r3": c("e2_cats", "代表是变色龙"),
            "b4": c("e2_cats", "第四类"), "d4": c("e2_cats", "每个个体只盯着"), "r4": c("e2_cats", "代表是鱼群"),
            "b5": c("e2_cats", "第五类"), "d5": c("e2_cats", "连形状本身"), "r5": c("e2_cats", "代表是藤蔓"),
            "example": c("e2_cats", "只是各自那一类里的一个例子"), "reuse": c("e2_cats", "换个对象照样能用"),
            "stairs": c("e2_cats", "从单个点受力出发"),
            "go_in": tl.start["e2_first"], "first": c("e2_first", "这一期讲第一类"), "cat": c("e2_first", "外力驱动"),
            "def": c("e2_first", "自己不会出力"), "def2": c("e2_first", "外面推它的力"),
            "def3": c("e2_first", "想回到原位"),
            "s1": c("e2_first", "头发"), "s2": c("e2_first", "裙摆"), "s3": c("e2_first", "尾巴"),
            "s4": c("e2_first", "果冻"), "s5": c("e2_first", "跟着角色走的镜头"), "same": c("e2_first", "都归这一类"),
            "mush": c("e2_first", "最简单的一个例子"), "wind": c("e2_first", "风一吹"), "poke": c("e2_first", "戳一下"),
            "dot": c("e2_first", "其实只有一个"), "start": c("e2_first", "我们就从这里出发"),
        }
        self.world = World(tl.total, tongue_times=[k["hello"] + 3.2], pokes=[(k["poke"] + 0.05, -12.0)])
        self.spr = {n: sprite(n) for n in ["mushroom", "cat_head", "cat_seg", "chameleon", "fish_orange",
                                           "fish_blue", "twig", "bud"]}
        ev = self.events
        for key in ["zero", "b1", "b2", "b3", "b4", "b5", "r1", "r2", "r3", "r4", "r5", "first", "mush", "example",
                    "s1", "s2", "s3", "s4", "s5"]:
            ev.append((k[key], "pop", 0.4))
        for key in ["rule", "five", "stairs", "dot", "d1", "d2", "d3", "d4", "d5", "def"]:
            ev.append((k[key], "pen", 0.3))
        ev += [(k["hello"] + 3.2, "slurp", 0.4), (k["last"] + 0.8, "whoosh_s", 0.4), (k["how"], "boing", 0.3),
               (k["wind"], "whoosh", 0.4), (k["poke"] + 0.05, "boing", 0.55), (k["poke"] + 0.05, "pop", 0.3),
               (k["start"], "ding", 0.4)]
    def schedule_open(self):
        k, sw = self.k, [s[0] for s in self.tl.switch]
        return [
            (k["hello"] + 0.9, "happy"), (k["last"], "look"), (k["zero"], "point"), (k["rule"], "front"),
            (k["how"], "think"), (k["open"], "happy"),
            (sw[0], "front"), (k["b1"], "point"), (k["b3"], "look"), (k["b4"], "point"), (k["r5"], "look"),
            (k["example"], "front"), (k["stairs"], "happy"),
            (sw[1], "look"), (k["cat"], "point"), (k["def"], "front"), (k["s1"], "look"), (k["mush"], "point"),
            (k["poke"] + 0.2, "surprised"), (k["dot"], "point"), (k["start"], "happy"),
        ]

    # ----- cold open: series title, then last episode in one panel -----
    def draw_world(self, ctx, t):
        k = self.k
        self.world.draw(ctx, t, zoom=1.0)
        lock = 1 - ease_out((t - k["last"] - 0.5) / 0.5)
        if lock > 0:
            ty, py = stack(250, [136, 63])
            draw_text(ctx, "程序化动画", "hand", 136, BLUE, 880, ty, scale=pop(t - 0.5), alpha=lock, stroke=8)
            if t > 1.1:
                ctx.push_group()
                pill(ctx, 880, py, "合集 · 第 2 集", ORANGE, pop(t - 1.1), size=42)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(lock)
        if t >= k["how"]:
            ctx.set_source_rgba(*rgb((252, 247, 232), 0.78 * ease_out((t - k["how"]) / 0.5)))
            ctx.paint()
        if t >= k["last"] + 0.8:
            p = ease_out((t - k["last"] - 0.8) / 0.5)
            x0, w, h = 330, 1100, 310
            y0 = -340 + 420 * p
            y1, y2, y3 = stack(y0 + 62, [54, 60, 38])
            fill_round_rect(ctx, x0 + 6, y0 + 9, w, h, 22, (0, 0, 0), 0.12)
            fill_round_rect(ctx, x0, y0, w, h, 22, (255, 255, 255), 0.96)
            pill(ctx, x0 + 150, y1, "上期回顾", ORANGE, 1.0, size=36)
            if t >= k["zero"]:
                draw_text(ctx, "关键帧：0", "hand", 44, RED, x0 + w - 160, y1, scale=pop(t - k["zero"]))
            if t >= k["rule"]:
                draw_text(ctx, "不存姿势，只存规则", "hand", 60, BLUE, x0 + w / 2, y2,
                          reveal=ease_out((t - k["rule"]) / 0.9))
            if t >= k["live"]:
                rich(ctx, [("x", "mono", 38, INK), ("t+1", "mono", 23, INK, 12), (" = f( x", "mono", 38, INK),
                           ("t", "mono", 23, INK, 12), (", ", "mono", 38, INK), ("输入", "hand", 36, INK),
                           (", Δt )", "mono", 38, INK), ("    每一帧现场算", "hand", 36, GREY)],
                     x0 + w / 2, y3, alpha=ease_out((t - k["live"]) / 0.5))
        qy, oy = stack(548, [116, 56], k=1.1)
        if t >= k["how"]:
            draw_text(ctx, "规则，到底怎么写？", "hand", 116, ORANGE, 940, qy, scale=pop(t - k["how"]), stroke=8,
                      rot=-0.03)
        if t >= k["open"]:
            draw_text(ctx, "接下来五期：一期拆开一类", "hand", 56, INK, 1060, oy,
                      reveal=ease_out((t - k["open"]) / 0.9), stroke=5)

    # ----- the five-branch map: the category comes first, the creature only stands for it -----
    def draw_branches(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        # 版面：标题行 A1-A4；五条等大的横卡 B1-D4（左侧竖排「由浅入深」箭头）；右侧「角色 = 例子」卡 B5-C6
        x0, y0, w, h, pitch = self.ROWS
        draw_text(ctx, "五大分支", "hand", 68, INK, x0, 98, anchor="lm", scale=pop(t - k["br_in"]))
        tw = text_size("五大分支", "hand", 68)[0]
        stroke(ctx, line_pts(x0, 146, x0 + tw - 12, 146), ease_out((t - k["br_in"] - 0.4) / 0.6), ORANGE, 6)
        draw_text(ctx, "按「动作从哪来」分类", "hand", 40, GREY, x0 + tw + 24, 104, anchor="lm",
                  reveal=ease_out((t - k["br_in"] - 0.8) / 0.9))
        if t >= k["stairs"]:
            p = ease_out((t - k["stairs"]) / 1.4)
            ax = x0 - 66
            arrow(ctx, ax, y0 + 6, ax, y0 + 4 * pitch + h - 6, p, RED, 7, seed=12, head=24)
            a = ease_out((t - k["stairs"] - 0.8) / 0.5)
            for j, ch in enumerate("由浅入深"):
                draw_text(ctx, ch, "hand", 40, RED, ax - 44, y0 + 2 * pitch + h / 2 + (j - 1.5) * 76, alpha=a)
        if t >= k["example"]:
            # the creatures are stand-ins: the thing to take away from each episode is the category's rule
            ex, ey, ew, eh = self.EXAMPLE
            s = pop_soft(t - k["example"])
            card(ctx, ex, ey, ew, eh, ORANGE, (255, 244, 214), s)
            l1, l2, l3 = stack(ey + 95, [50, 40, 40])
            rich(ctx, [("角色", "hand", 50, INK), (" = ", "hand", 50, GREY), ("一个例子", "hand", 50, ORANGE)],
                 ex + ew / 2, l1, scale=s)
            rv = ease_out((t - k["reuse"] + 0.6) / 0.9)
            draw_text(ctx, "类别是一套规则", "hand", 40, INK, ex + ew / 2, l2, reveal=rv)
            draw_text(ctx, "换个对象照样能用", "hand", 40, INK, ex + ew / 2, l3, reveal=ease_out((t - k["reuse"]) / 0.9))
        items = [("① 外力驱动", "自己不出力，", "被推了才会动", "蘑菇", BLUE),
                 ("② 节奏与约束", "按节拍自己发力，", "各节互相拉住", "毛毛虫", GREEN),
                 ("③ 目标驱动", "先定好要够到哪，", "再反推每个关节", "变色龙", ORANGE),
                 ("④ 群体涌现", "个体只看邻居，", "凑一起自然成群", "鱼群", PURPLE),
                 ("⑤ 结构生长", "连形状本身，", "都按规则长出来", "藤蔓", VINE_GREEN)]
        # while one row is being named, the rows already named step back so the eye stays on the new one
        cur = sum(1 for n in range(1, 6) if t >= k["b" + str(n)] - 0.4) - 1
        spot_in = ease_out((t - k["b1"] + 0.4) / 0.5) * (1 - ease_out((t - k["example"] + 0.5) / 0.6))
        for i, (cat, l1, l2, who, col) in enumerate(items):
            x, y, n = x0, y0 + i * pitch, str(i + 1)
            cy = y + h / 2
            dim = 1.0 - 0.6 * spot_in if i != cur else 1.0
            if t < k["b" + n]:
                # empty slots before each category is named
                g = ease_out((t - k["five"] - 0.18 * i) / 0.4)
                if g > 0:
                    stroke_round_rect(ctx, x, y, w, h, 22, GREY, 3, alpha=0.45 * g, dash=[14, 12])
                    draw_text(ctx, "?", "hand", 64, GREY, x + w / 2, cy, alpha=0.4 * g)
                continue
            ctx.push_group()
            card(ctx, x, y, w, h, col, (255, 255, 255), pop(t - k["b" + n]))
            ta = ease_out((t - k["b" + n] - 0.15) / 0.4)
            draw_text(ctx, cat, "hand", 46, col, x + 36, cy, anchor="lm", alpha=ta)
            td = t - k["d" + n]
            dx, (d1, d2) = x + 360, stack(cy - 30.5, [36, 36])
            draw_text(ctx, l1.rstrip("，"), "hand", 36, INK, dx, d1, anchor="lm", reveal=ease_out(td / 0.6))
            draw_text(ctx, l2, "hand", 36, INK, dx, d2, anchor="lm", reveal=ease_out((td - 0.9) / 0.6))
            tr = t - k["r" + n]
            if tr >= 0:
                a = ease_out(tr / 0.4)
                stroke(ctx, line_pts(x + w - 210, y + 22, x + w - 210, y + h - 22, 6), a, col, 2, alpha=0.5, dash=[8, 8])
                draw_text(ctx, who, "hand", 32, col, x + w - 105, cy + 38, alpha=a)
                ctx.push_group()
                self._branch_icon(ctx, i, x + w - 105, cy - 16, tr)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(a)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(dim)

    def _branch_icon(self, ctx, i, x, y, tt):
        sp = self.spr
        """A small moving icon (about 60 tall) centred at (x, y)."""
        if i == 0:
            rot = 0.18 * math.sin(tt * 4) * math.exp(-0.3 * tt) + 0.03 * math.sin(tt * 2)
            draw_image(ctx, sp["mushroom"], x, y + 30, scale=0.6, rot=rot, anchor=(0.5, 0.97), nearest=True)
        elif i == 1:
            for j in range(5):
                draw_image(ctx, sp["cat_seg"], x + 30 - j * 18, y + 6 * math.sin(tt * 5 - j * 0.8), scale=0.5, nearest=True)
            draw_image(ctx, sp["cat_head"], x + 50, y + 6 * math.sin(tt * 5 + 0.8), scale=0.5, nearest=True)
        elif i == 2:
            draw_image(ctx, sp["chameleon"], x, y + 3 * math.sin(tt * 2), scale=0.6, nearest=True)
        elif i == 3:
            for j in range(3):
                draw_image(ctx, sp["fish_orange" if j != 1 else "fish_blue"], x - 45 + j * 45 + 8 * math.sin(tt * 2 + j),
                           y + (j - 1) * 12, scale=0.42, nearest=True)
        else:
            # it grows by uncovering from the ground up, never by scaling
            g = ease_out(tt / 1.5)
            top = y + 30 - 60 * g
            ctx.save()
            ctx.new_path()
            ctx.rectangle(x - 60, top, 120, 200)
            ctx.clip()
            draw_image(ctx, sp["twig"], x, y + 30, scale=0.85, anchor=(0.5, 1), nearest=True)
            ctx.restore()
            if g >= 0.99:
                draw_image(ctx, sp["bud"], x + 18, y - 26, scale=0.6 * pop(tt - 1.5), nearest=True)

    # ----- first stop: external force; the world is cleared away so only the mushroom and its one point remain -----
    def draw_go(self, ctx, t):
        k = self.k
        zoom, focus = 1.9, (560, 760)
        self.world.draw(ctx, t, zoom=zoom, focus=focus)

        def scr(x, y):
            return focus[0] + zoom * (x - focus[0]), focus[1] + zoom * (y - focus[1])

        # the busy world dims as soon as the topic is named and is wiped once the explanation starts
        veil = 0.86 * ease_out((t - k["first"]) / 0.6) + 0.14 * ease_io((t - k["def"] + 0.8) / 0.8)
        if veil > 0:
            ctx.push_group()
            self.draw_board(ctx)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(veil)
            bx, by = scr(*MUSHROOM_BASE)
            g = ease_out((t - k["first"]) / 0.6)
            stroke(ctx, [(bx - 330 + 33 * j, by + 4 + 3 * math.sin(j * 1.7)) for j in range(21)], g, INK, 5,
                   alpha=0.55 * veil)
            mood = "wow" if 0 <= t - k["poke"] < 1.4 else ("happy" if 0 <= t - k["wind"] < 1.6 else None)
            ctx.save()
            ctx.translate(*focus)
            ctx.scale(zoom, zoom)
            ctx.translate(-focus[0], -focus[1])
            mush_face(ctx, *MUSHROOM_BASE, 2.4, self.world.mushroom_angle(t), mood)
            ctx.restore()
        # 版面：右栏 A4-D6 一列居中（x = 1130），从上到下等行距；左下是蘑菇
        cx = 1200
        y_tag, y_cat, y_def, y_eq, y_same, y_pills, y_ex = stack(105, [48, 112, 52, 42, 36, 60, 56])
        if t >= k["first"]:
            pill(ctx, cx, y_tag, "第一类", ORANGE, pop(t - k["first"]), size=48)
        if t >= k["cat"]:
            draw_text(ctx, "外力驱动", "hand", 112, BLUE, cx, y_cat, scale=pop(t - k["cat"]), stroke=8)
        if t >= k["def"]:
            draw_text(ctx, "自己不出力", "hand", 52, INK, cx, y_def, reveal=ease_out((t - k["def"]) / 0.6), stroke=5)
            left = [("动作 = ", "hand", 42, INK), ("外面推它的力", "hand", 42, RED)]
            right = [(" + ", "hand", 42, INK), ("回到原位的劲", "hand", 42, BLUE)]
            wl, wr = (sum(text_size(sg[0], sg[1], sg[2])[0] - 10 for sg in part) for part in (left, right))
            rich(ctx, left, cx - (wl + wr) / 2, y_eq, anchor="l", alpha=ease_out((t - k["def2"]) / 0.4))
            rich(ctx, right, cx - (wl + wr) / 2 + wl, y_eq, anchor="l", alpha=ease_out((t - k["def3"]) / 0.4))
        if t >= k["s1"] - 0.4:
            draw_text(ctx, "同一类的还有", "hand", 36, GREY, cx, y_same, alpha=ease_out((t - k["s1"] + 0.4) / 0.4), stroke=4)
            names = ["头发", "裙摆", "尾巴", "果冻", "镜头跟随"]
            widths = [pill_size(n, 38)[0] for n in names]
            gap = 22
            x = cx - (sum(widths) + gap * 4) / 2
            for i, (n, w) in enumerate(zip(names, widths)):
                pill(ctx, x + w / 2, y_pills, n, BLUE, pop(t - k["s" + str(i + 1)]), size=38)
                x += w + gap
        if t >= k["mush"]:
            tm = t - k["mush"]
            draw_text(ctx, "今天的例子：蘑菇", "hand", 56, ORANGE, cx, y_ex, scale=pop(tm), stroke=6)
            arrow(ctx, cx - 250, y_ex + 20, cx - 380, y_ex + 90, ease_out((tm - 0.3) / 0.4), ORANGE, 6, seed=9, head=22)
        wind_a = ease_out((t - k["wind"]) / 0.4) * (1 - ease_out((t - k["poke"] + 0.3) / 0.4))
        if wind_a > 0:
            ctx.save()
            ctx.rectangle(-400, 0, 1180, 1200)
            ctx.clip()
            for i in range(5):
                x = ((t - k["wind"]) * 900 + i * 520) % 2400 - 300
                y = 420 + i * 95 + 18 * math.sin(t * 2 + i)
                pts = [(x + j * 22, y + 12 * math.sin(j * 0.55 + i)) for j in range(12)]
                stroke(ctx, pts, 1, (255, 255, 255), 9, alpha=0.75 * wind_a)
                stroke(ctx, pts, 1, (120, 170, 220), 4, alpha=0.8 * wind_a)
            ctx.restore()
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
                arrow(ctx, px + 40, py, px + 210, py, push, (255, 255, 255), 14, seed=3, head=30)
                arrow(ctx, px + 40, py, px + 210, py, push, RED, 7, seed=3, head=30)
                draw_text(ctx, "外力", "hand", 52, RED, px + 120, py + 58, alpha=push, stroke=6)
            y_dot = stack(105, [48, 112, 52, 42, 36, 60, 56, 56])[-1]
            draw_text(ctx, "= 一个被外力推着走的点", "hand", 56, INK, 1200, y_dot,
                      reveal=ease_out((t - k["dot"] - 0.3) / 1.0), stroke=5)
            stroke(ctx, line_pts(900, y_dot + 44, 1500, y_dot + 44, 12), ease_out((t - k["dot"] - 1.0) / 0.6), ORANGE, 6)
