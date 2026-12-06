"""Pieces every episode of the series shares: the episode list, the category tag, recap cards and the end card."""

import math

from .engine import (
    BLUE, GREEN, GREY, INK, ORANGE, PURPLE, arrow, card, draw_text, ease_out, fill_round_rect, pop, pop_soft,
    probe_cover, rect_pts, rgb, stroke, text_size,
)

VINE_GREEN = (60, 140, 80)

# episode number -> (title on the end card, colour); episodes 2-6 take one category each
EPISODES = {
    1: ("它到底是什么", GREEN),
    2: ("① 外力驱动", BLUE),
    3: ("② 节奏与约束", GREEN),
    4: ("③ 目标驱动", ORANGE),
    5: ("④ 群体涌现", PURPLE),
    6: ("⑤ 结构生长", VINE_GREEN),
}


def category_tag(ctx, a, category, example, col):
    """Screen-space tag in the top-right corner: which category this episode is in, and what stands in for it."""
    if a <= 0:
        return
    w1 = text_size(category, "hand", 38)[0]
    w2 = text_size(example, "hand", 30)[0]
    w, h = w1 + w2 + 62, 66
    x, y = 1894 - w, 24 - 90 * (1 - a)
    fill_round_rect(ctx, x + 4, y + 6, w, h, 20, (60, 60, 90), 0.12)
    fill_round_rect(ctx, x, y, w, h, 20, (255, 255, 255), 0.97)
    stroke(ctx, rect_pts(x, y, w, h, 20), 1, col, 4)
    draw_text(ctx, category, "hand", 38, col, x + 20, y + h / 2 - 1, anchor="lm")
    stroke(ctx, [(x + w1 + 30, y + 16), (x + w1 + 30, y + h - 16)], 1, GREY, 2, alpha=0.6)
    draw_text(ctx, example, "hand", 30, GREY, x + w1 + 42, y + h / 2, anchor="lm")


def recap_card(ctx, t, i, t_in, t_done, col, fill, y, h=210, x=150, w=1340):
    """One numbered takeaway card with a tick once it is done; returns the alpha for its text (0 before it shows)."""
    if t < t_in:
        return 0.0
    s = pop_soft(t - t_in)
    card(ctx, x, y, w, h, col, fill, s, seed=11 + i * 7)
    a = ease_out((t - t_in - 0.15) / 0.4)
    ctx.new_path()
    ctx.set_source_rgba(*rgb(col, a))
    ctx.arc(x + 100, y + h / 2, 0.25 * h * min(1.0, s), 0, 2 * math.pi)
    ctx.fill()
    draw_text(ctx, str(i + 1), "hand", round(0.3 * h), (255, 255, 255), x + 100, y + h / 2 - 2, alpha=a)
    if t >= t_done:
        cx, cy = x + w - 90, y + h / 2
        stroke(ctx, [(cx - 26, cy), (cx - 8, cy + 20), (cx + 28, cy - 24)], ease_out((t - t_done) / 0.35), GREEN, 10)
    return a


def end_card(ctx, tb, ep, cx=880):
    """Closing card: wipes the board, says goodbye, ticks this episode off and points at the next one."""
    if tb < 0:
        return
    ctx.set_source_rgba(*rgb((252, 247, 232), 0.95 * ease_out(tb / 0.5)))
    ctx.paint()
    probe_cover(0.95 * ease_out(tb / 0.5))
    nxt = EPISODES.get(ep + 1)
    draw_text(ctx, "下期见！" if nxt else "全集完！", "hand", 150, BLUE, cx, 300, scale=pop(tb - 0.15), stroke=8)
    draw_text(ctx, "程序化动画 · 合集", "hand", 46, INK, cx, 450, alpha=ease_out((tb - 0.5) / 0.5))
    title, col = EPISODES[ep]
    s1, s2 = pop(tb - 0.8), pop(tb - 1.2)
    x1 = cx - 550 if nxt else cx - 240
    card(ctx, x1, 540, 480, 170, col, (255, 255, 255), s1, seed=4)
    draw_text(ctx, f"第 {ep} 集", "hand", 34, col, x1 + 240, 585, scale=s1)
    draw_text(ctx, title, "hand", 46, INK, x1 + 240, 655, scale=s1)
    if tb > 1.3:
        stroke(ctx, [(x1 + 405, 580), (x1 + 420, 597), (x1 + 450, 560)], ease_out((tb - 1.3) / 0.35), GREEN, 9)
    if not nxt:
        return
    title2, col2 = nxt
    arrow(ctx, cx - 50, 625, cx + 50, 625, ease_out((tb - 1.1) / 0.4), GREY, 6, seed=7, head=20)
    if s2 > 0:
        fill_round_rect(ctx, cx + 56, 526, 508, 198, 26, (255, 226, 110), 0.55 * min(1.0, s2))
    card(ctx, cx + 70, 540, 480, 170, col2, (255, 255, 255), s2, seed=9)
    draw_text(ctx, f"第 {ep + 1} 集 · 下期", "hand", 34, col2, cx + 310, 585, scale=s2)
    draw_text(ctx, title2, "hand", 50, INK, cx + 310, 655, scale=s2)
