"""Anchor grid for planning where things go on a page, and a picture of it for looking at stills.

The grid is laid over the content area of the screen (the part left of the presenter and above the subtitles),
6 columns (1-6, left to right) by 4 rows (A-D, top to bottom), 216.7 x 225 px per cell:

          1    2    3    4    5    6
     A   A1   A2   A3   A4   A5   A6
     B   B1   B2   B3   B4   B5   B6
     C   C1   C2   C3   C4   C5   C6
     D   D1   D2   D3   D4   D5   D6

Plan a page in cells ("title in A1-A6, three cards in B1-C6"), then ask `Chapter.area("B1", "C2")` for the board-unit
rectangle those cells cover and draw inside it. The idea of placing everything by named grid cells instead of raw
coordinates comes from Code2Video (https://github.com/showlab/Code2Video, MIT); the grid itself is sized for this
project's screen layout, and nothing here is copied from that project.
"""

AREA = (40.0, 28.0, 1340.0, 928.0)   # screen px; equals Chapter.FOCUS +- Chapter.FREE / 2
COLS, ROWS = 6, 4
PRESENTER = (1385.0, 515.0, 1920.0, 1080.0)   # measured from rendered frames: she covers x >= 1394, y >= 518
SUBTITLE = (0.0, 955.0, 1385.0, 1080.0)       # the subtitle bar is centred at (700, 1000), 42 px text
CATEGORY_TAG = (1420.0, 0.0, 1920.0, 120.0)  # the top-right category tag (series.category_tag): nothing else may sit under it


def screen_rect(a, b=None):
    """Screen rectangle covered by the cells a..b (inclusive), e.g. screen_rect("A1", "B3")."""
    b = b or a
    def cell(name):
        row, col = "ABCD".index(name[0].upper()), int(name[1:]) - 1
        if not (0 <= col < COLS):
            raise ValueError(f"no such cell: {name}")
        return row, col
    (r0, c0), (r1, c1) = cell(a), cell(b)
    r0, r1, c0, c1 = min(r0, r1), max(r0, r1), min(c0, c1), max(c0, c1)
    x0, y0, x1, y1 = AREA
    cw, ch = (x1 - x0) / COLS, (y1 - y0) / ROWS
    return x0 + c0 * cw, y0 + r0 * ch, x0 + (c1 + 1) * cw, y0 + (r1 + 1) * ch


def board_rect(cam, rect):
    """Convert a screen rectangle to board units under the camera cam = (scale, tx, ty)."""
    s, tx, ty = cam
    x0, y0, x1, y1 = rect
    return (x0 - tx) / s, (y0 - ty) / s, (x1 - tx) / s, (y1 - ty) / s


def draw_grid(img):
    """Return a copy of a 1920x1080 PIL image with the anchor grid, the presenter zone and the subtitle zone drawn on."""
    from PIL import Image, ImageDraw, ImageFont
    out = img.convert("RGBA")
    over = Image.new("RGBA", out.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    d.rectangle(PRESENTER, fill=(220, 40, 40, 40))
    d.rectangle(SUBTITLE, fill=(220, 40, 40, 40))
    x0, y0, x1, y1 = AREA
    cw, ch = (x1 - x0) / COLS, (y1 - y0) / ROWS
    font = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 26)
    for i in range(COLS + 1):
        d.line([(x0 + i * cw, y0), (x0 + i * cw, y1)], fill=(0, 120, 255, 150), width=2)
    for j in range(ROWS + 1):
        d.line([(x0, y0 + j * ch), (x1, y0 + j * ch)], fill=(0, 120, 255, 150), width=2)
    for j in range(ROWS):
        for i in range(COLS):
            d.text((x0 + i * cw + 8, y0 + j * ch + 4), f"{'ABCD'[j]}{i + 1}", font=font, fill=(0, 90, 220, 230))
    return Image.alpha_composite(out, over).convert("RGB")
