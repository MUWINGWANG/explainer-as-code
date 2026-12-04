"""Cut the generated Live2D part sheets into four registered layers for the episode-1 Live2D page.

Inputs (gpt-image-2, kept out of git): assets/illustrations/l2d_parts_raw.png (back hair, front hair, side locks,
transparent) and l2d_parts2_raw.png (bare head and body on a baked-in checkerboard).
Outputs: assets/illustrations/l2d_{back,body,head,front}.png, all on the same CANVAS so that drawing them at the
same origin, in that order, puts the character back together.

Usage: .venv/bin/python pipeline/images/prep_l2d.py [--preview out.jpg]
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
ILL = ROOT / "assets/illustrations"
CANVAS = (600, 720)
# layer -> (width on the canvas, centre x, top y); tuned by eye against assets/illustrations/meme.png
PLACE = {
    "back": (560, 300, 14),
    "body": (330, 300, 440),
    "head": (366, 300, 150),
    "front": (410, 300, 22),
}


def drop_checkerboard(img):
    """The second sheet came back opaque with a grey/white checkerboard: flood it away from the borders."""
    rgb = np.asarray(img.convert("RGB")).astype(int)
    grey = (rgb.max(axis=2) - rgb.min(axis=2) < 22) & (rgb.min(axis=2) > 95)
    mask = Image.fromarray((grey * 255).astype(np.uint8)).copy()
    w, h = mask.size
    for x, y in [(x, y) for x in range(0, w, 16) for y in (0, h - 1)] + [(x, y) for y in range(0, h, 16) for x in (0, w - 1)]:
        if mask.getpixel((x, y)) == 255:
            ImageDraw.floodfill(mask, (x, y), 128)
    alpha = np.where(np.asarray(mask) == 128, 0, 255).astype(np.uint8)
    out = img.convert("RGBA")
    out.putalpha(Image.fromarray(alpha))
    return out


def split_parts(img, cell=4, min_area=1500):
    """Connected blobs of the sheet, largest noise-free ones only, each cropped to its box, sorted left to right.

    Labelling runs on a 1/cell-scale mask (PIL flood fill, no scipy here); each crop keeps only its own blob's alpha.
    """
    alpha = np.asarray(img.split()[3])
    h, w = alpha.shape[0] // cell * cell, alpha.shape[1] // cell * cell
    small = (alpha[:h, :w].reshape(h // cell, cell, w // cell, cell) > 40).mean(axis=(1, 3)) > 0.5
    mask = Image.fromarray((small * 255).astype(np.uint8)).copy()
    parts, label = [], 0
    while True:
        todo = np.argwhere(np.asarray(mask) == 255)
        if not len(todo):
            break
        label += 1
        y, x = todo[0]
        ImageDraw.floodfill(mask, (int(x), int(y)), 100)
        blob = np.asarray(mask) == 100
        if blob.sum() * cell * cell >= min_area:
            keep = Image.fromarray((blob * 255).astype(np.uint8)).resize((w, h), Image.NEAREST).filter(ImageFilter.MaxFilter(13))
            part = img.crop((0, 0, w, h))
            part.putalpha(ImageChops.multiply(part.split()[3], keep))
            parts.append(part.crop(part.getbbox()))
        mask.paste(0, mask=Image.fromarray((blob * 255).astype(np.uint8)))
    return parts


def place(part, name):
    w, cx, top = PLACE[name]
    part = part.resize((w, round(part.height * w / part.width)), Image.LANCZOS)
    out = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    out.alpha_composite(part, (cx - w // 2, top))
    return out


def main():
    hair = sorted(split_parts(Image.open(ILL / "l2d_parts_raw.png").convert("RGBA")), key=lambda p: -p.width)
    rest = sorted(split_parts(drop_checkerboard(Image.open(ILL / "l2d_parts2_raw.png"))), key=lambda p: -p.height)
    print("hair parts", [p.size for p in hair], "head/body", [p.size for p in rest])
    layers = {"back": place(hair[0], "back"), "body": place(rest[1], "body"), "head": place(rest[0], "head"),
              "front": place(hair[1], "front")}
    for name, im in layers.items():
        im.save(ILL / f"l2d_{name}.png")
    if "--preview" in sys.argv:
        sheet = Image.new("RGBA", (CANVAS[0] * 5, CANVAS[1]), (214, 226, 238, 255))
        whole = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
        for i, name in enumerate(["back", "body", "head", "front"]):
            whole.alpha_composite(layers[name])
            sheet.alpha_composite(layers[name], (CANVAS[0] * (i + 1), 0))
        sheet.alpha_composite(whole, (0, 0))
        sheet.convert("RGB").save(sys.argv[sys.argv.index("--preview") + 1], quality=90)


if __name__ == "__main__":
    main()
