"""The smallest complete episode: two pages, three narration lines. Copy this file to start a new one.

It shows every moving part once: cue times taken from the narration, sound events, the presenter's pose schedule,
framing a page on its content, a camera push-in, and the drawing helpers. docs/CHAPTER_GUIDE.md walks through it.

Usage (from the repo root; the narration has to be synthesized first):
  .venv/bin/python pipeline/tts/synth_lines.py chapters/template_lines.json build/template/audio
  .venv/bin/python chapters/template.py --stills 4,9,14,21
  .venv/bin/python chapters/template.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.render.engine import (
    BLUE, GREEN, INK, ORANGE, Chapter, arrow, card, draw_text, ease_out, jitter, line_pts, pill, pop, pop_soft, rich,
    run, stroke,
)


class Template(Chapter):
    # scene name (the "scene" field of each narration line) -> the method that draws it
    SCENES = {"board": "draw_page", "recap": "draw_recap"}
    TAIL = 2.5      # seconds held after the last line
    FADE_OUT = 0.6

    def setup(self):
        c = self.cue
        # every animation is tied to the moment a word is spoken: cue(line id, a word that occurs in that line)
        self.k = k = {
            "title": c("t1", "标题"), "card": c("t1", "卡片"), "arrow": c("t1", "箭头"),
            "key": c("t2", "重点"), "one": c("t3", "记住一件事"), "sync": c("t3", "对齐"),
        }
        # (time, sound name, gain); the whoosh on a page change is added by the engine
        self.events += [(k["title"], "pen", 0.3), (k["card"], "pop", 0.4), (k["key"], "tick", 0.3),
                        (k["one"], "pop", 0.4), (k["sync"] + 0.3, "ding", 0.35)]
        # where the camera starts on each page: the board rectangle that holds what is on it
        self.SCENE_CAM = {"board": self.fit(200, 90, 1500, 580), "recap": self.fit(140, 200, 1500, 660)}
        # push in on the row just before its key point is spoken; the rectangle holds whole elements, never half a card
        self.look(k["key"] - 0.3, 330, 270, 1350, 590)

    def schedule(self):
        """(time, pose): look while the board animates, point at the key thing, happy on the conclusion."""
        k, switch = self.k, self.tl.switch[0][0]
        return [(k["title"], "look"), (k["key"], "point"), (switch, "front"), (k["sync"], "happy")]

    def draw_page(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        draw_text(ctx, "最小示例", "hand", 64, INK, 820, 150, reveal=ease_out((t - k["title"]) / 0.8))
        stroke(ctx, jitter(line_pts(690, 200, 950, 200), 3), ease_out((t - k["title"] - 0.4) / 0.5), BLUE, 6)
        if t >= k["card"]:
            s = pop(t - k["card"])
            card(ctx, 330, 300, 520, 200, BLUE, (234, 241, 252), s, seed=3)
            draw_text(ctx, "一张卡片", "hand", 52, BLUE, 590, 365, scale=s)
            draw_text(ctx, "标题 52，说明 40", "hand", 40, INK, 590, 440, scale=s)
        if t >= k["arrow"]:
            ta = t - k["arrow"]
            arrow(ctx, 880, 400, 1000, 400, ease_out(ta / 0.4), ORANGE, 5, seed=5)
            # one line of mixed sizes: (text, font key, size, colour, optional drop below the line)
            rich(ctx, [("x", "mono", 52, INK), ("t+1", "mono", 31, INK, 15), (" = f( x", "mono", 52, INK),
                       ("t", "mono", 31, INK, 15), (" )", "mono", 52, INK)], 1190, 400, alpha=ease_out((ta - 0.3) / 0.4))
        if t >= k["key"]:
            pill(ctx, 1190, 520, "重点在这里", ORANGE, pop(t - k["key"]), size=42)

    def draw_recap(self, ctx, t):
        k = self.k
        self.draw_board(ctx)
        # a page is never empty when it slides in: its title is already there
        draw_text(ctx, "收尾", "hand", 64, INK, 820, 250, reveal=ease_out((t - self.tl.switch[0][0]) / 0.6))
        if t < k["one"]:
            return
        card(ctx, 170, 420, 1300, 220, GREEN, (238, 248, 240), pop_soft(t - k["one"]), seed=7)
        a = ease_out((t - k["one"] - 0.15) / 0.4)
        draw_text(ctx, "每个动作，对齐到一个词", "hand", 58, GREEN, 250, 495, anchor="lm", alpha=a)
        draw_text(ctx, "时间来自台词，不手写秒数", "hand", 42, INK, 250, 575, anchor="lm", alpha=a)
        if t >= k["sync"]:
            stroke(ctx, [(1340, 530), (1358, 550), (1394, 506)], ease_out((t - k["sync"]) / 0.35), GREEN, 10)


if __name__ == "__main__":
    run(Template, "template")
