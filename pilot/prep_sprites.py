"""Cut sprites out of the generated sheets by flood-filling the background from the borders."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "pilot" / "sprites"
EXPRESSIONS = ["explain", "shush", "surprised", "think", "wink", "point"]


def cut(path: Path, tol: float, min_area: int, close: int = 3) -> list[Image.Image]:
    im = Image.open(path).convert("RGB")
    arr = np.asarray(im).astype(np.float32)
    h, w, _ = arr.shape
    border = np.concatenate([arr[0], arr[:, 0], arr[:, -1]])
    bg = np.median(border, axis=0)
    bg_like = np.linalg.norm(arr - bg, axis=2) < tol
    labels, _ = ndimage.label(bg_like)
    edge_ids = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    background = np.isin(labels, edge_ids[edge_ids > 0])
    fg = ~background
    fg = ndimage.binary_opening(fg, iterations=1)
    grouped = ndimage.binary_dilation(fg, iterations=close)
    comp, n = ndimage.label(grouped)
    boxes = []
    for i, sl in enumerate(ndimage.find_objects(comp), start=1):
        area = int((comp[sl] == i).sum())
        if area >= min_area:
            boxes.append((sl, i))
    boxes.sort(key=lambda b: (round(b[0][0].start / (h / 4)), b[0][1].start))
    alpha_full = Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    sprites = []
    for sl, i in boxes:
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        crop = im.crop((x0, y0, x1, y1)).convert("RGBA")
        own = (comp[y0:y1, x0:x1] == i)
        a = np.asarray(alpha_full.crop((x0, y0, x1, y1))).astype(np.float32) * own
        crop.putalpha(Image.fromarray(a.astype(np.uint8)))
        sprites.append(crop)
    return sprites


def cut_grid(path: Path, cols: int, rows: int, tol: float) -> list[Image.Image]:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    tmp = OUT / "_cell.png"
    sprites = []
    for r in range(rows):
        for c in range(cols):
            im.crop((c * w // cols, r * h // rows, (c + 1) * w // cols, (r + 1) * h // rows)).save(tmp)
            parts = cut(tmp, tol=tol, min_area=8000, close=4)
            sprites.append(max(parts, key=lambda s: s.width * s.height))
    tmp.unlink()
    return sprites


def cut_cell_all(cell: Image.Image, tol: float = 18, hole_area: int = 2500) -> Image.Image:
    """Keep every non-background blob in the cell, including detached props like ? marks."""
    arr = np.asarray(cell.convert("RGB")).astype(np.float32)
    bg_like = np.linalg.norm(arr - 255, axis=2) < tol
    labels, n = ndimage.label(bg_like)
    edge_ids = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    sizes = ndimage.sum(bg_like, labels, range(1, n + 1))
    big = np.flatnonzero(sizes > hole_area) + 1
    background = np.isin(labels, np.union1d(edge_ids[edge_ids > 0], big))
    fg = ndimage.binary_opening(~background, iterations=1)
    comp, m = ndimage.label(fg)
    areas = ndimage.sum(fg, comp, range(1, m + 1))
    fg = np.isin(comp, np.flatnonzero(areas > 40) + 1)
    ys, xs = np.nonzero(fg)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    alpha = Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    out = cell.convert("RGBA")
    out.putalpha(alpha)
    return out.crop((x0, y0, x1, y1))


def cut_miku() -> None:
    sheet = Image.open(ROOT / "assets/teacher/miku_sheet.jpg").convert("RGB")
    w, h = sheet.size
    for i, name in enumerate(EXPRESSIONS):
        r, c = divmod(i, 3)
        cell = sheet.crop((c * w // 3, r * h // 2, (c + 1) * w // 3, (r + 1) * h // 2))
        cut_cell_all(cell).save(OUT / f"miku_{name}.png")


def main() -> None:
    if "--miku" in __import__("sys").argv:
        OUT.mkdir(parents=True, exist_ok=True)
        cut_miku()
        return
    OUT.mkdir(parents=True, exist_ok=True)
    pixel = cut(ROOT / "assets/teacher/pixel_sheet.jpg", tol=22, min_area=20000)
    paint = cut_grid(ROOT / "assets/teacher/paint_sheet.jpg", 3, 2, tol=14)
    print("pixel sprites", len(pixel), "paint sprites", len(paint))
    for name, sp in zip(EXPRESSIONS, pixel):
        if name == "point":
            sp = ImageOps.mirror(sp)
        sp.save(OUT / f"pixel_{name}.png")
    for name, sp in zip(EXPRESSIONS, paint):
        sp.save(OUT / f"paint_{name}.png")
    assets = cut(ROOT / "assets/style/07_asset_sheet.jpg", tol=22, min_area=1500, close=2)
    mushroom = assets[0]
    mushroom.save(OUT / "mushroom.png")
    for p in sorted(OUT.glob("*.png")):
        print(p.name, Image.open(p).size)


if __name__ == "__main__":
    main()
