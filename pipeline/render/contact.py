"""Tile the stills of a chapter into one contact sheet for quick layout review.

Usage: .venv/bin/python pipeline/render/contact.py build/ch01/stills out.jpg [cols] [cell_width]
"""

import sys
from pathlib import Path

from PIL import Image


def main():
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    cols = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    cw = int(sys.argv[4]) if len(sys.argv) > 4 else 640
    ch = cw * 9 // 16
    files = sorted(src.glob("*.png"))
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cw * cols, ch * rows), "white")
    for i, f in enumerate(files):
        sheet.paste(Image.open(f).convert("RGB").resize((cw, ch), Image.LANCZOS), ((i % cols) * cw, (i // cols) * ch))
    sheet.save(out, quality=88)


if __name__ == "__main__":
    main()
