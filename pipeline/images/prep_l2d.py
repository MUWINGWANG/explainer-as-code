"""Cut the generated part sheets of the Miku presenter into four registered layers for the episode-1 Live2D page.

Inputs (gpt-image-2 with assets/pilot/presenter/front.png as reference, kept out of git):
  assets/illustrations/l2d_miku_hair_raw.png   left twin tail, hair cap, right twin tail
  assets/illustrations/l2d_miku_body_raw.png   bare head with headphones, body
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
# part -> (layer, width on the canvas, left x, top y); tuned by eye against the presenter art
PLACE = {
    "tail_l": ("back", 176, 6, 88),
    "tail_r": ("back", 176, 418, 88),
    "body": ("body", 316, 142, 436),
    "head": ("head", 372, 114, 128),
    "cap": ("front", 400, 100, 84),
}
ORDER = ("back", "body", "head", "front")


def split_parts(img, cell=4, min_area=1500):
    """Connected blobs of the sheet (noise dropped), each cropped to its box, sorted left to right.

    Labelling runs on a 1/cell-scale mask (PIL flood fill, no scipy here); each crop keeps only its own blob's alpha.
    """
    alpha = np.asarray(img.split()[3])
    h, w = alpha.shape[0] // cell * cell, alpha.shape[1] // cell * cell
    small = (alpha[:h, :w].reshape(h // cell, cell, w // cell, cell) > 40).mean(axis=(1, 3)) > 0.5
    mask = Image.fromarray((small * 255).astype(np.uint8)).copy()
    parts = []
    while True:
        todo = np.argwhere(np.asarray(mask) == 255)
        if not len(todo):
            break
        y, x = todo[0]
        ImageDraw.floodfill(mask, (int(x), int(y)), 100)
        blob = np.asarray(mask) == 100
        if blob.sum() * cell * cell >= min_area:
            keep = Image.fromarray((blob * 255).astype(np.uint8)).resize((w, h), Image.NEAREST).filter(ImageFilter.MaxFilter(13))
            part = img.crop((0, 0, w, h))
            part.putalpha(ImageChops.multiply(part.split()[3], keep))
            box = part.getbbox()
            parts.append((box[0], part.crop(box)))
        mask.paste(0, mask=Image.fromarray((blob * 255).astype(np.uint8)))
    return [p for _, p in sorted(parts, key=lambda xp: xp[0])]


def main():
    hair = split_parts(Image.open(ILL / "l2d_miku_hair_raw.png").convert("RGBA"))
    rest = split_parts(Image.open(ILL / "l2d_miku_body_raw.png").convert("RGBA"))
    print("hair parts", [p.size for p in hair], "head/body", [p.size for p in rest])
    assert len(hair) == 3 and len(rest) == 2, "expected tail, cap, tail and head, body"
    parts = {"tail_l": hair[0], "cap": hair[1], "tail_r": hair[2], "head": rest[0], "body": rest[1]}
    layers = {name: Image.new("RGBA", CANVAS, (0, 0, 0, 0)) for name in ORDER}
    for key, (layer, w, x, y) in PLACE.items():
        part = parts[key]
        layers[layer].alpha_composite(part.resize((w, round(part.height * w / part.width)), Image.LANCZOS), (x, y))
    for name, im in layers.items():
        im.save(ILL / f"l2d_{name}.png")
    if "--preview" in sys.argv:
        sheet = Image.new("RGBA", (CANVAS[0] * 5, CANVAS[1]), (214, 226, 238, 255))
        whole = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
        for i, name in enumerate(ORDER):
            whole.alpha_composite(layers[name])
            sheet.alpha_composite(layers[name], (CANVAS[0] * (i + 1), 0))
        sheet.alpha_composite(whole, (0, 0))
        sheet.convert("RGB").save(sys.argv[sys.argv.index("--preview") + 1], quality=90)


if __name__ == "__main__":
    main()
