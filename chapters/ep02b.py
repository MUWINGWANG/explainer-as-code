"""Episode 2, second cut · category 1, external force (example: the mushroom). Relaid out in the cute style.

Opening (recap of episode 1, the five-branch map, this episode's category) -> spring and damping -> the two knobs
-> explicit vs semi-implicit Euler -> Perlin wind -> sliders in the world -> recap -> teaser for episode 3.

Usage:
  .venv/bin/python chapters/ep02b.py --stills 5,40,80
  .venv/bin/python chapters/ep02b.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chapters.ep02b_force import ForcePart
from chapters.ep02b_open import OpenPart
from pipeline.render.engine import BLUE, Chapter, ease_out, run
from pipeline.render.series import category_tag
from pipeline.render.world import WORLD_CAM


class Ep02b(OpenPart, ForcePart, Chapter):
    SCENES = {**OpenPart.OPEN_SCENES, **ForcePart.FORCE_SCENES}
    SCENE_CAM = {"world": WORLD_CAM}
    TAIL = 4.2
    FADE_OUT = 0.9

    def setup(self):
        self.setup_open()
        self.setup_force()

    def schedule(self):
        return self.schedule_open() + self.schedule_force()

    def draw_overlay(self, ctx, t):
        # from the moment the category is named until the teaser moves on to the next one
        a = ease_out((t - self.k["cat"] - 0.6) / 0.5) * (1 - ease_out((t - self.f["up"]) / 0.4))
        category_tag(ctx, a, "① 外力驱动", "例子：蘑菇", BLUE)


if __name__ == "__main__":
    run(Ep02b, "ep02b")
