"""Cut out every presenter pose and build blink overlays plus mouth anchors.

All poses share one 864x1152 framing, so sprites keep full-canvas coordinates
and the renderer can swap poses without the body jumping.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets/teacher/presenter"
OUT = ROOT / "assets/pilot/presenter"

SKIN = (255, 241, 232)
POSES = {
    "front": {"lipsync": True, "blink": True},
    "look": {"lipsync": True, "blink": True},
    "point": {"lipsync": True, "blink": True},
    "think": {"lipsync": True, "blink": True},
    "surprised": {"lipsync": False, "blink": False},
    "happy": {"lipsync": False, "blink": False},
}
FACE = (180, 380, 700, 720)


def cutout(arr):
    bg_like = np.linalg.norm(arr.astype(np.float32) - 255, axis=2) < 18
    labels, n = ndimage.label(bg_like)
    edge = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    sizes = ndimage.sum(bg_like, labels, range(1, n + 1))
    big = np.flatnonzero(sizes > 4000) + 1
    fg = ~np.isin(labels, np.union1d(edge[edge > 0], big))
    return ndimage.binary_opening(fg, iterations=1)


def find_eyes(arr):
    x0, y0, x1, y1 = FACE
    sub = arr[y0:y1, x0:x1].astype(np.float32)
    iris = (sub[..., 0] < 80) & (sub[..., 1] > 60) & (sub[..., 1] < 130) & (sub[..., 2] > 80) & (sub[..., 2] < 150)
    iris = ndimage.binary_opening(iris, iterations=3)
    lab, n = ndimage.label(iris)
    if n < 2:
        return []
    areas = ndimage.sum(iris, lab, range(1, n + 1))
    ids = np.argsort(areas)[::-1][:2] + 1
    raw = []
    for i in ids:
        ys, xs = np.nonzero(lab == i)
        raw.append((x0 + xs.min(), y0 + ys.min(), x0 + xs.max(), y0 + ys.max()))
    raw.sort()
    (l0, t0, r0, b0), (l1, t1, r1, b1) = raw
    return [(l0 - 60, t0 - 55, r0 + 20, b0 + 50), (l1 - 20, t1 - 55, r1 + 60, b1 + 50)]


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


def find_mouth(arr, eyes):
    ey = max(b[3] for b in eyes)
    cx = (eyes[0][2] + eyes[1][0]) / 2
    x0, y0, x1, y1 = int(cx - 90), int(ey), int(cx + 90), int(ey + 110)
    sub = arr[y0:y1, x0:x1].astype(np.float32)
    m = (sub[..., 0] - sub[..., 1] > 45) & (sub[..., 0] < 215) & (sub[..., 1] < 140)
    lab, n = ndimage.label(m)
    areas = ndimage.sum(m, lab, range(1, n + 1))
    i = int(np.argmax(areas)) + 1
    ys, xs = np.nonzero(lab == i)
    return [float(x0 + xs.mean()), float(y0 + ys.mean())], float(xs.max() - xs.min())


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {"skin": SKIN, "poses": {}}
    for name, opt in POSES.items():
        im = Image.open(SRC / f"{name}.jpg").convert("RGB")
        arr = np.asarray(im)
        fg = cutout(arr)
        alpha = Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
        rgba = im.convert("RGBA")
        rgba.putalpha(alpha)
        rgba.save(OUT / f"{name}.png")
        bottom = int(np.nonzero(fg.any(axis=1))[0].max())
        info = {"bottom": bottom}
        eyes = find_eyes(arr) if (opt["blink"] or opt["lipsync"]) else []
        if opt["blink"] and len(eyes) == 2:
            blink = Image.new("RGBA", im.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(blink)
            for box in eyes:
                m = eye_mask(arr, box)
                blink.paste(Image.new("RGBA", im.size, SKIN + (255,)), (0, 0),
                            Image.fromarray((m * 255).astype(np.uint8)))
                x0, y0, x1, y1 = box
                cy = y0 + (y1 - y0) * 0.62
                pts = [(x0 + 18 + (x1 - x0 - 36) * i / 30, cy + 14 * np.sin(np.pi * i / 30)) for i in range(31)]
                d.line(pts, fill=(45, 30, 30, 255), width=10, joint="curve")
            blink.save(OUT / f"{name}_blink.png")
            info["blink"] = True
        if opt["lipsync"] and len(eyes) == 2:
            info["mouth"], info["mouth_w"] = find_mouth(arr, eyes)
        info["eyes"] = [list(map(int, b)) for b in eyes]
        meta["poses"][name] = info
        print(name, info)
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
