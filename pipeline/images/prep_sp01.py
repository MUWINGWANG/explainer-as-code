"""Cut the generated sheets for the special episode (sp01) into transparent parts.

Inputs (generated on white, kept next to the outputs):
  assets/illustrations/sp01/actor_raw.jpg         motion-capture actor parts sheet (side view)
  assets/illustrations/sp01/mocap_studio_raw.jpg  motion-capture studio scene
  assets/illustrations/sp01/chibi_heads_raw.png   chibi Miku heads, four expressions (gpt-image-2, transparent)
  assets/illustrations/sp01/chibi_body_raw.png    chibi Miku body pieces (gpt-image-2)
Outputs: assets/illustrations/sp01/actor_<part>.png, mocap_studio.png, chibi_*.png and chibi_anchors.json.

The actor sheet draws each limb as one piece, so only its head, torso and pelvis are used and the chapter draws
the actor's limbs itself. The chibi limbs are cut at the knee and elbow instead, and chibi_anchors.json gives each
piece's two bone ends ([top, bottom] in piece pixels) so the chapter can lay it along an IK bone.

Usage: .venv/bin/python pipeline/images/prep_sp01.py [--preview out.jpg]
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "assets/illustrations/sp01"
# sheet -> part -> approximate blob centre on the 1280x720 sheet; the nearest blob is taken
PARTS = {
    "actor": {"head": (904, 82), "torso": (749, 211), "pelvis": (910, 234)},
}
STUDIO_CROP = (0, 0, 930, 720)  # the right third of the studio art is empty paper
# chibi Miku (gpt-image-2, side view facing right), sheet is 1536x1024
CHIBI_BODY = {"tail": (202, 290), "torso": (878, 306), "arm": (1128, 350), "skirt": (1378, 378),
              "leg": (226, 782)}
CHIBI_HEADS = ("calm", "happy", "dizzy", "surprised")  # left to right on chibi_heads_raw.png
JOINT_OVERLAP = 6  # rows shared by the two halves of a limb so the joint has no gap


def _axis(mask, r0, r1):
    """Mean x of the mask over rows r0..r1 and the middle row: a point on the limb's centre line."""
    ys, xs = np.nonzero(mask[r0:r1])
    return [float(xs.mean()), float((r0 + r1) / 2)]


def _split_row(rgb, mask, lo, hi, test):
    """First row in lo..hi whose masked pixels mostly pass test (e.g. the dark arm warmer, the teal stocking band)."""
    for y in range(int(lo * len(mask)), int(hi * len(mask))):
        row = mask[y]
        if row.sum() > 8 and test(rgb[y][row]).mean() > 0.5:
            return y
    raise ValueError("no split row")


def chibi():
    """Heads by expression, plus each limb cut at its joint into two pieces, with bone anchors in piece pixels."""
    anchors = {}
    heads = Image.open(DIR / "chibi_heads_raw.png").convert("RGBA")
    alpha = np.asarray(heads)[..., 3] > 40
    comp, _ = ndimage.label(ndimage.binary_closing(alpha, iterations=2))
    found = sorted((sl for sl in ndimage.find_objects(comp) if (sl[0].stop - sl[0].start) > 200), key=lambda s: s[1].start)
    for name, sl in zip(CHIBI_HEADS, found):
        heads.crop((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop)).save(DIR / f"chibi_head_{name}.png")
    img = Image.open(DIR / "chibi_body_raw.png")
    rgb = np.asarray(img.convert("RGB")).astype(int)
    pieces = blobs(img, min_area=800)
    for name, (x, y) in CHIBI_BODY.items():
        (cx, cy), mask, sl = min(pieces, key=lambda b: (b[0][0] - x) ** 2 + (b[0][1] - y) ** 2)
        part = cut(img, mask, sl)
        m = np.asarray(part)[..., 3] > 128
        c = np.asarray(part.convert("RGB")).astype(int)
        h = len(m)
        if name in ("leg", "arm"):
            if name == "leg":  # the teal band at the top of the stocking is the knee
                split = _split_row(c, m, 0.25, 0.6, lambda p: (p[:, 2] > 150) & (p[:, 0] < 140))
            else:  # the top of the dark arm warmer is the elbow
                split = _split_row(c, m, 0.08, 0.5, lambda p: p.max(-1) < 110)
            top = part.crop((0, 0, part.width, split + JOINT_OVERLAP))
            bot = part.crop((0, split - JOINT_OVERLAP, part.width, h))
            upper, lower = ("thigh", "shin") if name == "leg" else ("upper", "fore")
            top.save(DIR / f"chibi_{name}_{upper}.png")
            bot.save(DIR / f"chibi_{name}_{lower}.png")
            anchors[f"{name}_{upper}"] = [_axis(m, 0, 12), _axis(m, split - 4, split + 4)]
            j = _axis(m, split - 4, split + 4)
            j[1] -= split - JOINT_OVERLAP
            far = 0.72 if name == "leg" else 0.97  # ankle above the boot sole; fingertips for the hand
            end = _axis(m, int(far * h) - 6, int(far * h) + 6)
            end[1] -= split - JOINT_OVERLAP
            anchors[f"{name}_{lower}"] = [j, end]
        else:
            part.save(DIR / f"chibi_{name}.png")
            anchors[name] = [_axis(m, 0, 10), _axis(m, h - 10, h)]
        print(f"chibi_{name}", part.size)
    (DIR / "chibi_anchors.json").write_text(json.dumps(anchors, indent=1), encoding="utf-8")


def blobs(img, white=232, min_area=1500):
    a = np.asarray(img.convert("RGB")).astype(int)
    lab, _ = ndimage.label(a.min(-1) > white)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    fg = ndimage.binary_opening(~np.isin(lab, list(border)), iterations=1)
    comp, _ = ndimage.label(fg)
    out = []
    for i, sl in enumerate(ndimage.find_objects(comp)):
        mask = comp == i + 1
        if mask.sum() < min_area:
            continue
        cy, cx = (sl[0].start + sl[0].stop) / 2, (sl[1].start + sl[1].stop) / 2
        out.append(((cx, cy), mask, sl))
    return out


def cut(img, mask, sl):
    keep = Image.fromarray((ndimage.binary_dilation(mask, iterations=1) * 255).astype(np.uint8))
    keep = keep.filter(ImageFilter.GaussianBlur(0.6))
    part = img.convert("RGBA")
    part.putalpha(keep)
    pad = 3
    box = (max(0, sl[1].start - pad), max(0, sl[0].start - pad), sl[1].stop + pad, sl[0].stop + pad)
    return part.crop(box)


def main():
    made = []
    for sheet, want in PARTS.items():
        img = Image.open(DIR / f"{sheet}_raw.jpg")
        found = blobs(img)
        for name, (x, y) in want.items():
            (cx, cy), mask, sl = min(found, key=lambda b: (b[0][0] - x) ** 2 + (b[0][1] - y) ** 2)
            assert abs(cx - x) < 40 and abs(cy - y) < 40, f"{sheet}_{name}: nearest blob at {cx:.0f},{cy:.0f}"
            part = cut(img, mask, sl)
            part.save(DIR / f"{sheet}_{name}.png")
            made.append(part)
            print(f"{sheet}_{name}", part.size)
    studio = Image.open(DIR / "mocap_studio_raw.jpg").convert("RGB").crop(STUDIO_CROP)
    studio.save(DIR / "mocap_studio.png")
    chibi()
    if "--preview" in sys.argv:
        w = sum(p.width for p in made) + 20 * len(made)
        sheet = Image.new("RGBA", (w, max(p.height for p in made)), (214, 226, 238, 255))
        x = 0
        for p in made:
            sheet.alpha_composite(p, (x, 0))
            x += p.width + 20
        sheet.convert("RGB").save(sys.argv[sys.argv.index("--preview") + 1], quality=90)


if __name__ == "__main__":
    main()
