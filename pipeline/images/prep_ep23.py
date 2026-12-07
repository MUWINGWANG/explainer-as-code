"""Cut the gpt-image-2 sheets for episodes 2 and 3 into transparent parts, and build the presenter's closed-mouth poses.

Inputs (assets/illustrations/ep23/, generated on a transparent background by pipeline/images/gen_image.py):
  mushroom_moods_raw.png         five pixel mushrooms in a row: calm, happy, wow, dizzy, sad
  caterpillar_parts_raw.png      top row five heads (calm, happy, wow, sad, dizzy); middle row three body segments and
                                 two antennae; bottom row one long leaf
  icons_raw.png                  row 1 heart, star, tick, sparkle, question; row 2 sweat, dizzy, puff, exclaim, twinkle
  miku_mouths_raw.png            five mouths from closed to wide open
  miku_happy_closed_raw.png      the happy pose redrawn with the mouth closed (not used, see presenter())
Outputs:
  assets/sprites/ep23/<name>.png                      one file per part
  assets/pilot/presenter/{happy,surprised}_rest.png   the pose with the mouth closed, for lip sync
  assets/pilot/presenter/mouth_<0..4>.png             the mouths, used by the presenter's lip sync

Usage: .venv/bin/python pipeline/images/prep_ep23.py [--preview out.jpg]
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "assets/illustrations/ep23"
OUT = ROOT / "assets/sprites/ep23"
PRESENTER = ROOT / "assets/pilot/presenter"

MUSH = ["mush_calm", "mush_happy", "mush_wow", "mush_dizzy", "mush_sad"]
HEADS = ["cat_head_calm", "cat_head_happy", "cat_head_wow", "cat_head_sad", "cat_head_dizzy"]
MIDDLE = ["cat_seg", "cat_seg_b", "cat_seg_c", "cat_antenna", "cat_antenna_b"]
ICONS = [["heart", "star", "tick", "sparkle", "question"], ["sweat", "dizzy", "puff", "exclaim", "twinkle"]]
# a point inside the open mouth on the 864x1152 happy pose
HAPPY_MOUTH = (439, 646)


def groups(img, reach, min_area=400):
    """Opaque parts of a sheet; pieces closer than `reach` px join one group (a '?' and its dot, the dizzy ring)."""
    a = np.asarray(img)[..., 3] > 60
    a = ndimage.binary_opening(a, iterations=1)
    lab, _ = ndimage.label(ndimage.binary_dilation(a, iterations=reach))
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab)):
        mask = (lab == i + 1) & a
        if mask.sum() < min_area:
            continue
        ys, xs = np.nonzero(mask)
        out.append(dict(mask=mask, box=(xs.min(), ys.min(), xs.max() + 1, ys.max() + 1),
                        c=((xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2)))
    return out


def rows(found, n_rows):
    """Split groups into rows by their centre y (largest gaps), each row sorted left to right."""
    found = sorted(found, key=lambda g: g["c"][1])
    gaps = np.argsort(np.diff([g["c"][1] for g in found]))[::-1][: n_rows - 1]
    cuts = sorted(gaps + 1)
    out, s = [], 0
    for c in list(cuts) + [len(found)]:
        out.append(sorted(found[s:c], key=lambda g: g["c"][0]))
        s = c
    return out


def cut(img, g, pad=2):
    x0, y0, x1, y1 = g["box"]
    part = np.asarray(img).copy()
    keep = ndimage.binary_dilation(g["mask"], iterations=1)
    part[..., 3] = np.where(keep, part[..., 3], 0)
    # hard pixel-art edge: no half-transparent fringe
    part[..., 3] = np.where(part[..., 3] > 110, 255, 0)
    box = (max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad)
    return Image.fromarray(part).crop(box)


def save(part, name):
    OUT.mkdir(parents=True, exist_ok=True)
    part.save(OUT / f"{name}.png")
    print(name, part.size)
    return part


def sheets():
    made = []
    img = Image.open(SRC / "mushroom_moods_raw.png").convert("RGBA")
    (row,) = rows(groups(img, 8), 1)
    assert len(row) == 5, len(row)
    for name, g in zip(MUSH, row):
        made.append(save(cut(img, g), name))

    img = Image.open(SRC / "caterpillar_parts_raw.png").convert("RGBA")
    top, mid, bot = rows(groups(img, 12), 3)
    assert (len(top), len(mid), len(bot)) == (5, 5, 1), (len(top), len(mid), len(bot))
    for name, g in zip(HEADS + MIDDLE + ["cat_leaf"], top + mid + bot):
        made.append(save(cut(img, g), name))

    img = Image.open(SRC / "icons_raw.png").convert("RGBA")
    r1, r2 = rows(groups(img, 14), 2)
    assert (len(r1), len(r2)) == (5, 5), (len(r1), len(r2))
    for names, row in zip(ICONS, (r1, r2)):
        for name, g in zip(names, row):
            made.append(save(cut(img, g), name))
    return made


def mouths():
    img = Image.open(SRC / "miku_mouths_raw.png").convert("RGBA")
    (row,) = rows(groups(img, 10, min_area=150), 1)
    assert len(row) == 5, len(row)
    for i, g in enumerate(row):
        x0, y0, x1, y1 = g["box"]
        part = img.crop((x0 - 3, y0 - 3, x1 + 3, y1 + 3))
        part.save(PRESENTER / f"mouth_{i}.png")
        print(f"mouth_{i}", part.size)


def _skin(pose):
    return np.median(pose[620:700, 330:560][..., :3].reshape(-1, 3)[
        (pose[620:700, 330:560][..., :3].reshape(-1, 3).min(1) > 215)], axis=0)


def mouth_mask(a, cx, cy):
    """The drawn open mouth around (cx, cy): its pink inside and dark outline as one connected blob."""
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    m = ((r - b > 40) & (r > 150) & (g < 200)) | (a[..., :3].max(-1) < 120)
    lab, _ = ndimage.label(ndimage.binary_closing(m, iterations=2))
    return lab == lab[cy, cx]


def closed_pose(name, cx, cy):
    """Paint the open mouth over with the face's skin and lay the closed image2 mouth where the top lip was.
    Returns the mouth anchor (centre of the top lip) and width in pose pixels, for meta.json."""
    base = Image.open(PRESENTER / f"{name}.png").convert("RGBA")
    a = np.asarray(base).copy()
    mask = ndimage.binary_dilation(mouth_mask(a, cx, cy), iterations=3)
    ys, xs = np.nonzero(mask)
    a[mask, :3] = _skin(a).astype(np.uint8)
    out = Image.fromarray(a)
    w = int(xs.max() - xs.min())
    m = Image.open(PRESENTER / "mouth_0.png").convert("RGBA")
    k = 0.62 * w / m.width
    m = m.resize((round(m.width * k), round(m.height * k)), Image.LANCZOS)
    mx, my = (xs.min() + xs.max()) / 2, ys.min() + 0.25 * (ys.max() - ys.min())
    out.alpha_composite(m, (round(mx - m.width / 2), round(my - m.height / 2)))
    out.save(PRESENTER / f"{name}_rest.png")
    print(f"{name}_rest mouth at {mx:.0f},{my:.0f} width {w}")
    return (float(mx), float(my)), float(w)


def presenter():
    """happy and surprised were drawn with an open mouth; give them a closed one so the lips can move with the voice.
    (miku_happy_closed_raw.png is kept for reference: its skin tone is a shade off, so a patch from it shows.)"""
    meta_path = PRESENTER / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    for name, (cx, cy) in [("happy", HAPPY_MOUTH), ("surprised", (438, 660))]:
        (mx, my), w = closed_pose(name, cx, cy)
        meta["poses"][name].update(rest=f"{name}_rest.png", mouth=[mx, my], mouth_w=round(0.7 * w, 1))
    meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")


def main():
    made = sheets()
    mouths()
    presenter()
    if "--preview" in sys.argv:
        w = sum(p.width for p in made) // 2 + 600
        sheet = Image.new("RGBA", (w, 900), (240, 236, 224, 255))
        x, y = 0, 0
        for p in made:
            q = p.copy()
            q.thumbnail((220, 220))
            if x + q.width > w:
                x, y = 0, y + 230
            sheet.alpha_composite(q, (x, y))
            x += q.width + 16
        for i, n in enumerate(["happy_rest", "surprised_rest"]):
            q = Image.open(PRESENTER / f"{n}.png").crop((300, 520, 580, 760))
            sheet.alpha_composite(q, (w - 600 + 300 * i, 600))
        sheet.convert("RGB").save(sys.argv[sys.argv.index("--preview") + 1], quality=90)


if __name__ == "__main__":
    main()
