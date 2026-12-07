"""16:9 covers for specials ("番外"), in the same two looks as the 4:3 ones: classic and cute.

A special has no category strip and no presenter bust; the scene sticker (a gpt-image-2 picture on white, see
build/cover_art/gen_sp01.sh) fills the blueprint disc instead. All lettering is drawn here, never by the image model.

Usage:
  .venv/bin/python pipeline/cover/make_covers_sp.py              # every special, both looks
  .venv/bin/python pipeline/cover/make_covers_sp.py --only 7 --look cute

Output: build/covers_sp/<look>/<name>_cover.{png,jpg}.  Slot numbers are the keys of make_covers_43.EPISODES.
"""

import argparse
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_covers as mc  # noqa: E402
import make_covers_43 as m43  # noqa: E402
from make_covers import H, ROOT, SS, W, YUANTI, paste, px, rounded, shadow_of, text_layer  # noqa: E402

ART16 = {7: dict(w=820, x=1516, bottom=1040)}
SUB = {"动作匹配": "Motion Matching", "强化学习": "RL + Ragdoll", "扩散模型": "Diffusion"}


def chips(canvas, items, candy):
    cw, ch, gap, x0, y0 = 270, 150, 22, 90, 800
    for i, (name, col) in enumerate(items):
        x = x0 + i * (cw + gap)
        card = rounded((cw, ch), 28, (255, 255, 255, 255), outline=col + (255,), width=6)
        t1, p1 = text_layer(name, YUANTI, 50, col)
        card.alpha_composite(t1, (card.width // 2 - t1.width // 2, px(36) - p1))
        t2, p2 = text_layer(SUB.get(name, ""), YUANTI, 26, (110, 112, 128))
        card.alpha_composite(t2, (card.width // 2 - t2.width // 2, px(100) - p2))
        paste(canvas, shadow_of(card, 10, 0.24, (120, 140, 190) if candy else (30, 40, 70)), x + 4, y0 + 10)
        paste(canvas, card, x, y0)


def sparkle_layer():
    lay = Image.new("RGBA", (px(W), px(H)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    spots = [(980, 130, 30, "star", m43.BUTTER), (1860, 170, 24, "spark", m43.MINT), (1100, 960, 22, "spark", m43.PINK),
             (1880, 940, 30, "star", m43.BUTTER), (830, 560, 20, "spark", m43.SKY), (1730, 60, 20, "star", m43.PINK),
             (60, 1010, 22, "star", m43.PINK), (790, 200, 18, "spark", m43.BUTTER)]
    for x, y, r, kind, col in spots:
        pts = m43.star_shape(x, y, r) if kind == "star" else m43.sparkle_shape(x, y, r)
        d.polygon(pts, fill=col + (255,), outline=(255, 255, 255, 255), width=px(3))
    return lay


def cute_background(spec):
    c = Image.new("RGBA", (px(W), px(H)), m43.CREAM + (255,))
    d = ImageDraw.Draw(c)
    for yy in range(18, H, 34):
        for xx in range(18 + (17 if (yy // 34) % 2 else 0), W, 34):
            r = px(2.6)
            d.ellipse((px(xx) - r, px(yy) - r, px(xx) + r, px(yy) + r), fill=(246, 222, 214, 255))
    halo = Image.new("RGBA", (px(1100), px(1100)), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((px(100), px(100), px(1000), px(1000)), fill=spec["pastel"] + (120,))
    paste(c, halo.filter(ImageFilter.GaussianBlur(px(30))), 1516, 560, anchor="mm")
    return c


def sticker(canvas, ep, look):
    lay, _ = m43.sticker_layer(ep, look, ART16[ep])
    spec = ART16[ep]
    x, y = spec["x"] - lay.width / SS / 2, spec["bottom"] - lay.height / SS
    paste(canvas, shadow_of(lay, 12, 0.3 if look == "classic" else 0.22,
                            (30, 40, 70) if look == "classic" else (60, 50, 90)), x + 8, y + 12)
    paste(canvas, lay, x, y)


def make(ep, look):
    cfg = m43.EPISODES[ep]
    if look == "classic":
        canvas = mc.background()
        mc.portal(canvas, 1516, 560, 466, mc.TEAL)
    else:
        canvas = cute_background(cfg)
    sticker(canvas, ep, look)
    mc.title_block(canvas, cfg["badge"], cfg["col"], m43.title_line(cfg, True).split("：")[0] + "：" + cfg["topic"],
                   cfg["hook"])
    chips(canvas, cfg["chips"], look == "cute")
    if look == "cute":
        canvas.alpha_composite(sparkle_layer())
    out = canvas.convert("RGB").resize((W, H), Image.LANCZOS)
    d = ROOT / "build/covers_sp" / look
    d.mkdir(parents=True, exist_ok=True)
    name = m43.stem(ep)
    out.save(d / f"{name}_cover.png")
    out.save(d / f"{name}_cover.jpg", quality=93)
    print("wrote", d / f"{name}_cover.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", type=int)
    ap.add_argument("--look", choices=["cute", "classic"])
    args = ap.parse_args()
    for n in ([args.only] if args.only else sorted(ART16)):
        for look in ([args.look] if args.look else ["classic", "cute"]):
            make(n, look)
