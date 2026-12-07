"""Find layout problems in an episode without watching it: sample frames, read back where every piece of text landed.

Usage (from the repo root, after the narration has been synthesized):
  .venv/bin/python pipeline/render/lint.py chapters/ch01.py ch01
  .venv/bin/python pipeline/render/lint.py chapters/ep03.py ep03 --every 1.5
  .venv/bin/python pipeline/render/lint.py chapters/ep03.py ep03 --grid 60,140     # also write stills with the anchor grid

<name> is the same name the chapter passes to run(). Exit status 1 when there is an error-level finding.

What it checks, on every sampled frame (times inside a page slide are skipped):
  error  text overlaps other text                    (boxes of one rich() line are not compared with each other)
  error  text under the presenter or the subtitle bar
  error  text cut by the screen edge                 (fully off-screen text is fine: pages are bigger than the screen)
  error  text smaller than 26 (tick numbers: 22), warn for 26-31   (size as written in the code, in board units;
         sub/superscripts exempt)
  error  line spacing: two stacked texts closer than LINE_GAP x the taller one's height (ink box to ink box)
  error  cards side by side (same row or column) that are not the same size, or closer than CARD_GAP px
  error  pills that touch each other or a card edge they do not sit inside
  error  text or a card too close to the top of the screen (< TOP_MARGIN px)
  warn   content sits high: the visible text is all in the top part of the content area, bottom half empty
  warn   a whole quarter of the content area is empty while the page is full
What it cannot see: text covered by a card or an image, shapes overlapping shapes, wrong content, whether it looks good.
Look at the stills for those.
"""

import argparse
import importlib.util
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pipeline.render import engine, layout  # noqa: E402
from pipeline.render.engine import PROBE, Chapter, Timeline  # noqa: E402

OVERLAP_MIN_PX = 4         # the boxes must intersect by at least this much in both directions
OVERLAP_MIN_FRAC = 0.10    # ...and by this fraction of the smaller box's area
CUT_TOL = 3                # px of overhang past the screen edge that still counts as inside
SMALL_ERR, SMALL_WARN, TICK_ERR = 26, 32, 22
LINE_GAP = 0.8             # clear space between two stacked lines, in heights of the taller ink box
CARD_GAP = 48              # px between neighbouring cards
PILL_GAP = 14              # px between neighbouring pills
SIZE_TOL = 4               # px: cards in one row or column must match within this
TOP_MARGIN = 40            # px from the top edge of the screen


def is_tick(txt):
    return all(c in "0123456789.-+%°" for c in txt)


def x_overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0])


def check_spacing(boxes, shapes):
    W = engine.W
    vis = [b for b in boxes if 0 <= b["box"][0] and b["box"][2] <= W and b["box"][3] > 0 and b["box"][1] < engine.H]
    for i, a in enumerate(vis):
        for b in vis[i + 1:]:
            if a["group"] is not None and a["group"] is b["group"]:
                continue
            if is_tick(a["text"]) or is_tick(b["text"]) or a["sub"] or b["sub"]:
                continue
            up, lo = (a, b) if a["box"][1] <= b["box"][1] else (b, a)
            ov = x_overlap(up["box"], lo["box"])
            if ov < 0.3 * min(up["box"][2] - up["box"][0], lo["box"][2] - lo["box"][0]):
                continue
            gap = lo["box"][1] - up["box"][3]
            need = LINE_GAP * max(up["box"][3] - up["box"][1], lo["box"][3] - lo["box"][1])
            if 0 <= gap < need:
                yield "error", "行距太小", tuple(sorted((up["text"][:18], lo["text"][:18]))), f"间隔 {gap:.0f} px，至少 {need:.0f}"
    cards = [s["box"] for s in shapes if s["kind"] == "card"]
    for i, a in enumerate(cards):
        for b in cards[i + 1:]:
            if inter(a, b)[0] > 0:
                continue   # nested or stacked on purpose
            same_row = abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2) < 12 or abs(a[1] - b[1]) < 12
            same_col = abs((a[0] + a[2]) / 2 - (b[0] + b[2]) / 2) < 12 or abs(a[0] - b[0]) < 12
            wa, ha, wb, hb = a[2] - a[0], a[3] - a[1], b[2] - b[0], b[3] - b[1]
            tag = f"{wa:.0f}x{ha:.0f} / {wb:.0f}x{hb:.0f}"
            if same_row and (abs(ha - hb) > SIZE_TOL or abs(wa - wb) > SIZE_TOL) or same_col and abs(wa - wb) > SIZE_TOL:
                yield "error", "并排卡片大小不一", (), tag
            if same_row:
                gap = max(b[0] - a[2], a[0] - b[2])
                if 0 <= gap < CARD_GAP:
                    yield "error", "卡片挨得太近", (), f"横向间隔 {gap:.0f} px"
            if same_col:
                gap = max(b[1] - a[3], a[1] - b[3])
                if 0 <= gap < CARD_GAP * 0.5:
                    yield "error", "卡片挨得太近", (), f"纵向间隔 {gap:.0f} px"
    pills = [s["box"] for s in shapes if s["kind"] == "pill"]
    for i, a in enumerate(pills):
        for b in pills[i + 1:]:
            w, h = inter((a[0] - PILL_GAP / 2, a[1], a[2] + PILL_GAP / 2, a[3]), (b[0] - PILL_GAP / 2, b[1], b[2] + PILL_GAP / 2, b[3]))
            if w > 0 and h > 0:
                yield "error", "标签挨得太近", (), "box %s / %s" % ([round(v) for v in a], [round(v) for v in b])
        for c in cards:
            inside = c[0] <= a[0] and a[2] <= c[2] and c[1] <= a[1] and a[3] <= c[3]
            w, h = inter(a, c)
            if not inside and w > 2 and h > 2:
                yield "error", "标签压到卡片边", (), "box %s" % [round(v) for v in a]
    for b in vis:
        if b["box"][1] < TOP_MARGIN:
            yield "error", "太靠上", (b["text"][:18],), f"top {b['box'][1]:.0f} px"
    for c in cards + pills:
        if 0 < c[3] and c[1] < TOP_MARGIN - 8:
            yield "error", "太靠上", ("卡片/标签",), f"top {c[1]:.0f} px"


def load_chapter(path):
    spec = importlib.util.spec_from_file_location("lint_target", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lint_target"] = mod
    spec.loader.exec_module(mod)
    found = [v for v in vars(mod).values()
             if inspect.isclass(v) and issubclass(v, Chapter) and v is not Chapter and v.__module__ == mod.__name__]
    if not found:
        sys.exit(f"no Chapter subclass defined in {path}")
    return found[-1]


def inter(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return (w, h) if w > 0 and h > 0 else (0.0, 0.0)


def area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def check_frame(boxes, line_end, shapes=()):
    """Yield (level, kind, texts, detail) for one frame's text boxes and card/pill boxes."""
    W, H = engine.W, engine.H
    yield from check_spacing(boxes, shapes)
    shapes_vis = [s["box"] for s in shapes]
    for s in shapes:   # a pill or card hiding under the category tag is invisible in the text-only checks
        w, h = inter(s["box"], layout.CATEGORY_TAG)
        if w > 6 and h > 6 and not (s["box"][0] <= 0 and s["box"][2] >= engine.W):
            yield "error", "压到右上角标签", (s.get("kind", "框"),), "box %s" % [round(v) for v in s["box"]]
    for i, a in enumerate(boxes):
        ab = a["box"]
        # fully off screen: the page is bigger than the screen, nothing to report
        if ab[2] <= 0 or ab[0] >= W or ab[3] <= 0 or ab[1] >= H:
            continue
        txt = a["text"][:18]
        if ab[0] < -CUT_TOL or ab[1] < -CUT_TOL or ab[2] > W + CUT_TOL or ab[3] > H + CUT_TOL:
            yield "error", "被屏幕边缘切掉", (txt,), "box %s" % [round(v) for v in ab]
        for name, zone in (("讲解员", layout.PRESENTER), ("字幕条", layout.SUBTITLE), ("右上角标签", layout.CATEGORY_TAG)):
            w, h = inter(ab, zone)
            if w > 6 and h > 6:
                yield "error", f"压到{name}", (txt,), "box %s" % [round(v) for v in ab]
        if not a["sub"]:
            tick = all(c in "0123456789.-+%°" for c in a["text"])   # axis tick labels may go down to 22
            lo, hi = engine.MIN_TEXT
            if a["size"] < (TICK_ERR if tick else lo):
                yield "error", "字太小", (txt,), f"size {a['size']:g}"
            elif a["size"] < hi and not tick:
                yield "warn", f"字偏小({lo}-{hi - 1})", (txt,), f"size {a['size']:g}"
        for b in boxes[i + 1:]:
            if a["group"] is not None and a["group"] is b["group"]:
                continue
            w, h = inter(ab, b["box"])
            if w >= OVERLAP_MIN_PX and h >= OVERLAP_MIN_PX and w * h >= OVERLAP_MIN_FRAC * min(area(ab), area(b["box"])):
                yield "error", "文字重叠", tuple(sorted((txt, b["text"][:18]))), f"{w:.0f}x{h:.0f} px"
    if line_end:
        x0, y0, x1, y1 = layout.AREA
        vis = [b["box"] for b in boxes if b["box"][0] >= x0 - CUT_TOL and b["box"][2] <= x1 + CUT_TOL
               and b["box"][1] >= y0 - CUT_TOL and b["box"][3] <= y1 + CUT_TOL]
        if len(vis) >= 3:
            top, bottom = min(b[1] for b in vis), max(b[3] for b in vis)
            if bottom < y0 + 0.55 * (y1 - y0):
                yield "warn", "内容偏上", (), f"文字只占 y {top:.0f}-{bottom:.0f}，内容区是 {y0:.0f}-{y1:.0f}"
        if len(vis) >= 5:
            xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
            for name, q in (("左上", (x0, y0, xm, ym)), ("右上", (xm, y0, x1, ym)), ("左下", (x0, ym, xm, y1)),
                            ("右下", (xm, ym, x1, y1))):
                if not any(inter(b, q)[0] > 0 for b in vis + shapes_vis):
                    yield "warn", "整块空着", (name,), "内容区四分之一没有任何东西"


def sample_times(ch, every):
    tl = ch.tl
    times = {}
    for ln in tl.lines:
        a, b = tl.start[ln["id"]], tl.end(ln["id"])
        times[round((a + b) / 2, 2)] = False
        times[round(b - 0.3, 2)] = True          # the end of a line is when its page is fullest
    t = 1.0
    while t < tl.total - 0.5:
        times.setdefault(round(t, 2), False)
        t += every
    def in_slide(t):
        return any(ts - 0.05 <= t <= ts + 0.95 for ts, _, _ in tl.switch)
    return sorted((t, e) for t, e in times.items() if 0.5 <= t < tl.total - 0.3 and not in_slide(t))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chapter")
    ap.add_argument("name")
    ap.add_argument("--every", type=float, default=2.0, help="also sample every N seconds (default 2)")
    ap.add_argument("--grid", help="comma-separated seconds: also write stills with the anchor grid drawn on")
    args = ap.parse_args()

    cls = load_chapter(ROOT / args.chapter)
    tl = Timeline(ROOT / f"build/{args.name}/audio", tail=cls.TAIL)
    ch = cls(tl)
    assert (layout.AREA[0], layout.AREA[1]) == (ch.FOCUS[0] - ch.FREE[0] / 2, ch.FOCUS[1] - ch.FREE[1] / 2), \
        "layout.AREA no longer matches Chapter.FOCUS/FREE"

    if args.grid:
        from PIL import Image
        out = ROOT / f"build/{args.name}/grid"
        out.mkdir(parents=True, exist_ok=True)
        for f in out.glob("*.png"):
            f.unlink()
        for s in args.grid.split(","):
            t = float(s)
            tmp = out / "_tmp.png"
            ch.frame(t).write_to_png(str(tmp))
            layout.draw_grid(Image.open(tmp)).save(out / f"{t:07.2f}.png")
            tmp.unlink()
        print("grid stills in", out)

    PROBE.active = True
    found = {}
    times = sample_times(ch, args.every)
    for t, line_end in times:
        PROBE.boxes = []
        PROBE.shapes = []
        ch.frame(t)
        for level, kind, texts, detail in check_frame(PROBE.boxes, line_end, PROBE.shapes):
            key = (level, kind, texts)
            if key not in found:
                found[key] = [t, 0, detail]
            found[key][1] += 1
    PROBE.active = False

    errors = sum(1 for k in found if k[0] == "error")
    for (level, kind, texts), (t0, n, detail) in sorted(found.items(), key=lambda kv: (kv[1][0], kv[0][0] != "error")):
        label = "错误" if level == "error" else "提醒"
        where = " / ".join(f"「{x}」" for x in texts)
        print(f"{label} | {int(t0) // 60}:{t0 % 60:04.1f} 起 {n} 帧 | {kind} {where} | {detail}")
    print(f"采样 {len(times)} 帧：{errors} 项错误，{len(found) - errors} 项提醒")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
