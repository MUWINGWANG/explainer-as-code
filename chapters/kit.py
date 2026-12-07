"""Pages every category episode (3-6) shares, so each episode file only draws its own technique.

`KitPart` is a mixin used next to `Chapter`. The episode fills `self.kit` in its setup with the texts, colours and
cue times below, then calls `self.setup_kit()`. It also provides four callbacks that draw its own creature:

  hero_spot(ctx, t, a)      cold open: the creature, big, over the veiled world (board units of the world camera)
  draw_def_body(ctx, t)     definition page: the diagram between the title and the "same category" pills
  hero_define(ctx, t)       definition page: the creature at the bottom left
  hero_recap(ctx, t, x, y)  recap page: a small creature at (x, y)
  next_critter(ctx, t, cx, cy)  teaser page: next episode's creature inside the window centred at (cx, cy)

Required `self.kit` keys: ep, num ("第二类"), cat ("节奏与约束"), tag ("② 节奏与约束"), col, fill, example ("毛毛虫"),
recap_last (three (text, colour) stickers), def_same (list of names), recap (three (main, sub) pairs),
recap_more (three names), next_num, next_cat, next_col, next_example, next_pre (caption of the teaser).
Required cue keys in `self.k`: last, rl1, rl2, rl3, hero, num, cat, same, s1.., example, three,
r1, r1b, r2, r2b, r3, r3b, ex, ex1, ex2, ex3, sameset, bye, and pre, up, nextcat when there is a teaser page.
"""

import math

from pipeline.render import engine
from pipeline.render.pix import sticker
from pipeline.render.engine import (
    GREY, INK, ORANGE, RED, arrow, card, draw_text, ease_out, fill_round_rect, line_pts, pill, pill_size, pop,
    pop_soft, rgb, stack, stroke, stroke_round_rect, text_size,
)
from pipeline.render.series import PAGE_TITLE_Y, end_card, page_title, recap_card
from pipeline.render.world import WORLD_CAM, World

CREAM = (252, 247, 232)


class KitPart:
    KIT_SCENES = {"world": "draw_world", "define": "draw_define", "recap": "draw_recap", "next": "draw_next"}

    def setup_kit(self, tongue_times=(), pokes=()):
        k, K = self.k, self.kit
        self.world = World(self.tl.total, tongue_times=tongue_times, pokes=pokes)
        self.SCENE_CAM.update({
            "world": WORLD_CAM,
            "define": self.fit(110, 50, 1510, 990),
            "recap": self.fit(110, 30, 1530, 950),
            "next": self.fit(110, 40, 1530, 960),
        })
        ev = self.events
        ev += [(k["last"] + 0.5, "whoosh_s", 0.4), (k["hero"], "whoosh_s", 0.35),
               (k["num"], "pop", 0.4), (k["cat"], "ding", 0.4), (k["example"], "pop", 0.45),
               (k["three"], "pen", 0.3), (k["sameset"], "ding", 0.4), (k["bye"], "whoosh_s", 0.45),
               (k["bye"] + 0.25, "ding", 0.5)]
        if "pre" in k:
            ev += [(k["pre"], "pen", 0.3), (k["up"], "whoosh_s", 0.4), (k["nextcat"], "pop", 0.45)]
        for key in ["rl1", "rl2", "rl3", "r1", "r2", "r3", "ex1", "ex2", "ex3"]:
            ev.append((k[key], "pop", 0.4))
        for key in ["r1b", "r2b", "r3b"]:
            ev.append((k[key], "tick", 0.3))
        for i in range(len(K["def_same"])):
            ev.append((k[f"s{i + 1}"], "tick", 0.35))

    def schedule_kit(self):
        k, sw = self.k, [s[0] for s in self.tl.switch]
        sw_def = self.tl.start[self._line_of("define")] - 1.0
        sw_rc = self.tl.start[self._line_of("recap")] - 1.0
        out = [
            (0.9, "happy"), (k["last"], "look"), (k["rl1"], "point"), (k["rl3"], "look"), (k["hero"], "front"),
            (sw_def, "front"), (k["cat"], "point"), (k["same"] - 0.3, "look"), (k["example"], "happy"),
            (sw_rc, "front"), (k["r1"], "point"), (k["r2"], "look"), (k["r3"], "point"), (k["ex"], "front"),
            (k["sameset"], "happy"), (k["bye"], "happy"),
        ]
        if "up" in k:
            sw_nx = self.tl.start[self._line_of("next")] - 1.0
            out += [(sw_nx, "think"), (k["up"], "look"), (k["nextcat"], "point")]
        return out

    def _line_of(self, scene):
        return next(ln["id"] for ln in self.tl.lines if ln["scene"] == scene)

    def veil(self, ctx, a):
        if a <= 0:
            return
        ctx.push_group()
        self.draw_board(ctx)
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)

    # ----- cold open: series title, last episode in one panel, then the world clears around this one's creature -----
    def draw_world(self, ctx, t):
        k, K = self.k, self.kit
        self.world.draw(ctx, t)
        lock = 1 - ease_out((t - k["last"] - 0.3) / 0.5)
        if lock > 0:
            ty, py = stack(250, [136, 66])
            draw_text(ctx, "程序化动画", "hand", 136, (43, 91, 168), 880, ty, scale=pop(t - 0.5), alpha=lock, stroke=8)
            if t > 1.1:
                ctx.push_group()
                pill(ctx, 880, py, f"合集 · 第 {K['ep']} 集", ORANGE, pop(t - 1.1), size=44)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(lock)
        hero = ease_out((t - k["hero"]) / 0.6)
        self.veil(ctx, 0.9 * hero)
        if hero > 0:
            self.hero_spot(ctx, t, hero)
        if t >= k["last"] + 0.5:
            p = ease_out((t - k["last"] - 0.5) / 0.5) * (1 - ease_out((t - k["hero"] - 0.2) / 0.5))
            if p > 0:
                x0, w, h = 300, 1180, 250
                y0 = (110 - 14 * (1 - min(1.0, p))) if engine.TEXT_SCALE != 1.0 else -290 + 400 * p
                ctx.push_group()
                fill_round_rect(ctx, x0 + 6, y0 + 9, w, h, 24, (0, 0, 0), 0.12)
                fill_round_rect(ctx, x0, y0, w, h, 24, (255, 255, 255), 0.97)
                pill(ctx, x0 + 140, y0 + 56, "上期回顾", ORANGE, 1.0, size=40)
                sticker(ctx, x0 + w - 70, y0 + 56, 30, "heart", pop(t - k["last"] - 0.9), col=(232, 110, 150))
                xs = self._row_xs([s for s, _ in K["recap_last"]], 42, 34, x0 + w / 2)
                for i, ((txt, col), x) in enumerate(zip(K["recap_last"], xs)):
                    pill(ctx, x, y0 + 160, txt, col, pop(t - k[f"rl{i + 1}"]), size=42)
                ctx.pop_group_to_source()
                ctx.paint_with_alpha(engine.clamp01(p) if engine.TEXT_SCALE != 1.0 else 1.0)

    @staticmethod
    def _row_xs(texts, size, gap, cx):
        widths = [pill_size(s, size)[0] for s in texts]
        x = cx - (sum(widths) + gap * (len(texts) - 1)) / 2
        out = []
        for w in widths:
            out.append(x + w / 2)
            x += w + gap
        return out

    @staticmethod
    def def_layout():
        """Board y of the definition page: category-number pill, category name, underline, the two body cards
        (top, height), the "same category" label and its pill row. Episodes with enlarged text get a tighter top."""
        if engine.TEXT_SCALE == 1.0:
            return dict(num=100, cat=269, line=335, top=385, h=220, same=660, pills=785, example=890)
        return dict(num=92, cat=262, line=338, top=388, h=275, same=712, pills=822, example=935)

    # ----- definition: category name, its rule in one picture, other members, today's example -----
    def draw_define(self, ctx, t):
        k, K = self.k, self.kit
        self.draw_board(ctx)
        t0 = self.tl.switch[0][0] + 0.9 if self.tl.switch else 0
        # 版面：顶部 编号标签 + 类名 + 下划线；中间 两张等大卡（draw_def_body，y 380-600）；下面 同类标签行；底部 今天的例子
        L = self.def_layout()
        y_num, y_cat, y_ul = L["num"], L["cat"], L["line"]
        pill(ctx, 810, y_num, K["num"], ORANGE, pop(t - min(k["num"], t0)), size=50)
        draw_text(ctx, K["cat"], "hand", 104, K["col"], 810, y_cat, scale=pop(t - k["cat"]), stroke=8)
        if t >= k["cat"]:
            stroke(ctx, line_pts(560, y_ul, 1060, y_ul), ease_out((t - k["cat"] - 0.3) / 0.5), K["col"], 6)
        self.draw_def_body(ctx, t)
        y_same, y_pills = L["same"], L["pills"]
        if t >= k["same"] - 0.4:
            draw_text(ctx, "同一类的还有", "hand", 40, GREY, 810, y_same, alpha=ease_out((t - k["same"] + 0.4) / 0.4))
            names = K["def_same"]
            for i, (n, x) in enumerate(zip(names, self._row_xs(names, 42, 24, 810))):
                pill(ctx, x, y_pills, n, K["col"], pop(t - k[f"s{i + 1}"]), size=42)
        if t >= k["example"]:
            te = t - k["example"]
            self.hero_define(ctx, t)
            draw_text(ctx, f"今天的例子：{K['example']}", "hand", 60, ORANGE, 960, L["example"], scale=pop(te), stroke=6)
            sticker(ctx, 1330, L["example"] - 50, 32, "star", pop(te - 0.3), col=ORANGE)

    # ----- recap: three takeaways, then the creature was only an example -----
    def draw_recap(self, ctx, t):
        k, K = self.k, self.kit
        self.draw_board(ctx)
        t0 = self.tl.start[self._line_of("recap")]
        tx = page_title(ctx, t, t0, K["tag"], K["col"], "记住三件事", x=150, size=58)
        stroke(ctx, line_pts(tx, PAGE_TITLE_Y + 48, tx + 300, PAGE_TITLE_Y + 48), ease_out((t - k["three"]) / 0.6), ORANGE, 6)
        fills = [((43, 91, 168), (234, 241, 252)), ((232, 131, 58), (253, 240, 228)), ((58, 157, 93), (238, 248, 240))]
        nxt = [k["r2"] - 0.3, k["r3"] - 0.3, k["ex"] - 0.3]
        kinds = ["heart", "star", "tick"]
        for i, ((main, sub), (col, fill)) in enumerate(zip(K["recap"], fills)):
            big = engine.TEXT_SCALE != 1.0
            y = (172 + i * 236) if big else (176 + i * 220)
            ch = 188 if big else 186
            a = recap_card(ctx, t, i, k[f"r{i + 1}"], nxt[i], col, fill, y, h=ch)
            if a <= 0:
                continue
            ym, ys = stack(y + (50 if big else 60), [52, 40], 0.8 if big else None)
            draw_text(ctx, main, "hand", 52, col, 345, ym, anchor="lm", alpha=a)
            draw_text(ctx, sub, "hand", 40, INK, 345, ys, anchor="lm", alpha=ease_out((t - k[f"r{i + 1}b"]) / 0.5))
            if t >= nxt[i]:
                sticker(ctx, 1310, y + ch / 2, 28, kinds[i], pop(t - nxt[i] - 0.2), col=col)
        if t >= k["ex"]:
            te = t - k["ex"]
            big = engine.TEXT_SCALE != 1.0
            y = 900 if big else 880
            fl, fp, fs, x_lab = (40, 38, 44, 270) if big else (46, 42, 50, 300)
            self.hero_recap(ctx, t, 210 if not big else 190, y)
            label = f"{K['example']}只是例子"
            draw_text(ctx, label, "hand", fl, ORANGE, x_lab, y, anchor="lm", reveal=ease_out(te / 0.6))
            ax = x_lab + text_size(label, "hand", fl)[0] + 10
            arrow(ctx, ax, y, ax + 60, y, ease_out((t - k["ex1"] + 0.3) / 0.4), GREY, 6, seed=14, head=18)
            px = ax + 80
            for j, txt in enumerate(K["recap_more"]):
                w = pill_size(txt, fp)[0]
                pill(ctx, px + w / 2, y, txt, K["col"], pop(t - k[f"ex{j + 1}"]), size=fp)
                px += w + 18
            if t >= k["sameset"]:
                draw_text(ctx, "同一套规则", "hand", fs, (58, 157, 93), px + 20, y, anchor="lm",
                          scale=pop(t - k["sameset"]), rot=-0.03)

    # ----- teaser: what this category does not cover, a window on the next creature, end card -----
    def draw_next(self, ctx, t):
        k, K = self.k, self.kit
        self.draw_board(ctx)
        t0 = self.tl.start[self._line_of("next")]
        pill(ctx, 810, 110, K["tag"], K["col"], pop(t - t0 + 0.6), size=56)
        tw = text_size(K["tag"], "hand", 56)[0]
        if t >= t0:
            stroke(ctx, [(810 + tw / 2 + 30, 106), (810 + tw / 2 + 52, 130), (810 + tw / 2 + 98, 78)],
                   ease_out((t - t0) / 0.35), (58, 157, 93), 10)
        if t >= k["pre"]:
            draw_text(ctx, K["next_pre"], "hand", 60, INK, 810, 250, reveal=ease_out((t - k["pre"]) / 0.8))
            stroke(ctx, line_pts(500, 300, 1120, 300, 12), ease_out((t - k["pre"] - 0.7) / 0.6), ORANGE, 6)
        spot = ease_out((t - k["up"]) / 0.6)
        if spot > 0:
            sx, sy, sw, sh = 250, 390, 640, 400
            ctx.save()
            fill_round_rect(ctx, sx + 6, sy + 10, sw, sh, 26, (60, 60, 90), 0.1 * spot)
            fill_round_rect(ctx, sx, sy, sw, sh, 26, CREAM, spot)
            ctx.new_path()
            ctx.rectangle(sx, sy, sw, sh)
            ctx.clip()
            ctx.push_group()
            self.next_critter(ctx, t, sx + sw / 2, sy + sh / 2)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(spot)
            ctx.restore()
            stroke_round_rect(ctx, sx, sy, sw, sh, 26, K["next_col"], 6, alpha=spot)
            yn, yc, ye = (450, 590, 745) if engine.TEXT_SCALE != 1.0 else (480, 580, 710)
            pill(ctx, 1210, yn, f"下期 · {K['next_num']}", ORANGE, pop(t - k["up"]), size=46)
        if t >= k["nextcat"]:
            pill(ctx, 1210, yc, K["next_cat"], K["next_col"], pop(t - k["nextcat"]), size=64)
            draw_text(ctx, f"例子：{K['next_example']}", "hand", 42, GREY, 1210, ye,
                      alpha=ease_out((t - k["nextcat"] - 0.6) / 0.4))
        end_card(ctx, t - k["bye"], K["ep"], cx=820)
