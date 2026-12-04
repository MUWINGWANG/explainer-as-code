"""Cut out the presenter and build a closed-eye overlay for blinking.

Face landmarks are in source-image pixels of assets/teacher/miku_presenter.jpg (864x1152).
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets/teacher/miku_presenter.jpg"
OUT = ROOT / "assets/pilot/presenter"

SKIN = (255, 241, 232)
EYES = [(232, 452, 391, 628), (479, 450, 635, 626)]
MOUTH = (434, 637)


def cutout(im):
    arr = np.asarray(im).astype(np.float32)
    bg_like = np.linalg.norm(arr - 255, axis=2) < 18
    labels, n = ndimage.label(bg_like)
    edge = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    sizes = ndimage.sum(bg_like, labels, range(1, n + 1))
    big = np.flatnonzero(sizes > 4000) + 1
    fg = ~np.isin(labels, np.union1d(edge[edge > 0], big))
    fg = ndimage.binary_opening(fg, iterations=1)
    return fg


def eye_mask(arr, box):
    x0, y0, x1, y1 = box
    sub = arr[y0:y1, x0:x1].astype(np.float32)
    dark = sub.mean(axis=2) < 120
    white = sub.min(axis=2) > 247
    cand = dark | white
    comp, n = ndimage.label(cand)
    areas = ndimage.sum(cand, comp, range(1, n + 1))
    keep = np.isin(comp, np.flatnonzero(areas > 300) + 1)
    keep = ndimage.binary_closing(np.pad(keep, 8), iterations=6)[8:-8, 8:-8]
    keep = ndimage.binary_fill_holes(keep)
    keep = ndimage.binary_dilation(keep, iterations=3)
    yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
    cx, cy = (x1 - x0) / 2, (y1 - y0) / 2
    keep &= ((xx - cx) / (cx + 2)) ** 2 + ((yy - cy) / (cy + 2)) ** 2 <= 1
    pts = np.argwhere(keep)[:, ::-1]
    hull = pts[ConvexHull(pts).vertices]
    hull_img = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(hull_img).polygon([tuple(p) for p in hull], fill=255)
    keep = np.asarray(hull_img) > 0
    teal = (sub[..., 0] < 170) & (sub[..., 1] > 170) & (sub[..., 2] > 170)
    lab, _ = ndimage.label(teal)
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    hair = np.isin(lab, edge[edge > 0])
    teal_dark = (sub[..., 2] > sub[..., 0] + 30) & (sub.mean(axis=2) < 170)
    lab2, _ = ndimage.label(ndimage.binary_dilation(teal_dark, iterations=1))
    edge2 = np.unique(np.concatenate([lab2[0], lab2[-1], lab2[:, 0], lab2[:, -1]]))
    strands = np.isin(lab2, edge2[edge2 > 0])
    blush = (sub[..., 0] - sub[..., 1]) > 22
    keep &= ~(hair | strands | blush)
    full = np.zeros(arr.shape[:2], bool)
    full[y0:y1, x0:x1] = keep
    return full


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    im = Image.open(SRC).convert("RGB")
    arr = np.asarray(im)
    fg = cutout(im)
    ys, xs = np.nonzero(fg)
    crop = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    alpha = Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    rgba = im.convert("RGBA")
    rgba.putalpha(alpha)
    rgba.crop(crop).save(OUT / "base.png")

    blink = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(blink)
    for box in EYES:
        m = eye_mask(arr, box)
        layer = Image.new("RGBA", im.size, SKIN + (255,))
        blink.paste(layer, (0, 0), Image.fromarray((m * 255).astype(np.uint8)))
        x0, y0, x1, y1 = box
        cy = y0 + (y1 - y0) * 0.62
        pts = [(x0 + 10 + (x1 - x0 - 20) * i / 30,
                cy + 16 * np.sin(np.pi * i / 30)) for i in range(31)]
        d.line(pts, fill=(45, 30, 30, 255), width=10, joint="curve")
    blink.crop(crop).save(OUT / "blink.png")

    meta = {"crop": [int(v) for v in crop], "mouth": [MOUTH[0] - int(crop[0]), MOUTH[1] - int(crop[1])],
            "skin": SKIN}
    (OUT / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    print(meta)


if __name__ == "__main__":
    main()
