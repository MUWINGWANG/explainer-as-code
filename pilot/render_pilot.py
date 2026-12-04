"""Render the 2-minute pilot video with either pixel or paint teacher overlay."""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 1920, 1080, 30
SR = 48000

FONT_HAND = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/00bfc46ccb002b730e29def5116e0a571fb617d8.asset/AssetData/Hannotate.ttc"
FONT_SANS = "/System/Library/Fonts/Hiragino Sans GB.ttc"
FONT_MONO = "/System/Library/Fonts/Menlo.ttc"

BG_CREAM = (251, 247, 238)
GRID_COLOR = (234, 227, 213)
INK = (35, 39, 47)
MUTED = (107, 114, 128)
ORANGE = (232, 111, 58)
ORANGE_BG = (255, 241, 230)
BLUE = (46, 111, 216)
BLUE_BG = (234, 242, 255)
TEAL = (28, 152, 134)
TEAL_BG = (230, 247, 244)
RED = (217, 68, 54)
RED_BG = (253, 236, 235)
WHITE = (255, 255, 255)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float) -> float:
    t = clamp(t)
    c1, c3 = 1.70158, 2.70158
    return 1.0 + c3 * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


def ease_in_out(t: float) -> float:
    t = clamp(t)
    return 3 * t * t - 2 * t * t * t


class Fonts:
    def __init__(self) -> None:
        self._cache: dict[tuple[str, int, int], ImageFont.FreeTypeFont] = {}

    def get(self, kind: str, size: int) -> ImageFont.FreeTypeFont:
        path, idx = {
            "hand": (FONT_HAND, 2),
            "hand_reg": (FONT_HAND, 0),
            "sans": (FONT_SANS, 2),
            "sans_reg": (FONT_SANS, 0),
            "mono": (FONT_MONO, 0),
        }[kind]
        key = (path, idx, size)
        if key not in self._cache:
            self._cache[key] = ImageFont.truetype(path, size, index=idx)
        return self._cache[key]


FONTS = Fonts()


def make_grid_bg() -> Image.Image:
    im = Image.new("RGB", (W, H), BG_CREAM)
    d = ImageDraw.Draw(im)
    step = 48
    for x in range(0, W, step):
        d.line([(x, 0), (x, H)], fill=GRID_COLOR, width=1)
    for y in range(0, H, step):
        d.line([(0, y), (W, y)], fill=GRID_COLOR, width=1)
    return im


def add_sticker_outline(im: Image.Image, radius: int = 8) -> Image.Image:
    pad = radius + 6
    canvas = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    canvas.paste(im, (pad, pad), im)
    alpha = canvas.getchannel("A")
    dilated = alpha.filter(ImageFilter.MaxFilter(radius * 2 + 1))
    outline = Image.new("RGBA", canvas.size, (255, 255, 255, 255))
    outline.putalpha(dilated)
    shadow = Image.new("RGBA", canvas.size, (30, 25, 20, 48))
    shadow.putalpha(dilated.filter(ImageFilter.GaussianBlur(8)))
    out = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    out.alpha_composite(shadow, (4, 8))
    out.alpha_composite(outline, (0, 0))
    out.alpha_composite(canvas, (0, 0))
    return out


def load_teacher_sprites(style: str) -> dict[str, Image.Image]:
    names = ["explain", "shush", "surprised", "think", "wink", "point"]
    out: dict[str, Image.Image] = {}
    target_h = 320 if style == "pixel" else 500
    resample = Image.Resampling.NEAREST if style == "pixel" else Image.Resampling.LANCZOS
    for name in names:
        p = ROOT / "assets/pilot/sprites" / f"{style}_{name}.png"
        im = Image.open(p).convert("RGBA")
        scale = target_h / im.height
        resized = im.resize((int(im.width * scale), target_h), resample)
        if style == "paint":
            resized = add_sticker_outline(resized, radius=7)
        else:
            resized = add_sticker_outline(resized, radius=4)
        out[name] = resized
    return out


def split_subtitles(text: str, t0: float, dur: float) -> list[tuple[float, float, str]]:
    parts = [p.strip() for p in re.split(r"(?<=[，。；？])", text) if p.strip()]
    merged: list[str] = []
    for p in parts:
        if merged and len(merged[-1]) + len(p) <= 22:
            merged[-1] += p
        else:
            merged.append(p)
    total = sum(len(p) for p in merged) or 1
    out = []
    cur = t0
    for p in merged:
        d = dur * (len(p) / total)
        out.append((cur, cur + d, p.rstrip("，。；")))
        cur += d
    return out


def draw_subtitle(im: Image.Image, text: str) -> None:
    if not text:
        return
    font = FONTS.get("sans", 34)
    d = ImageDraw.Draw(im, "RGBA")
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 26, 14
    cx = 760
    y1 = H - 34
    y0 = y1 - th - pad_y * 2
    x0 = cx - tw // 2 - pad_x
    x1 = cx + tw // 2 + pad_x
    d.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=(28, 32, 38, 205))
    d.text((x0 + pad_x, y0 + pad_y - bbox[1]), text, font=font, fill=(255, 255, 255, 255))


def draw_teacher(
    im: Image.Image,
    sprites: dict[str, Image.Image],
    style: str,
    expr: str,
    t: float,
    since_change: float,
) -> None:
    sp = sprites[expr]
    pop = 1.0 + 0.08 * math.exp(-since_change * 14.0) * math.sin(since_change * 26.0)
    bob = int(math.sin(t * 2.4) * 5)
    if abs(pop - 1.0) > 0.005:
        resample = Image.Resampling.NEAREST if style == "pixel" else Image.Resampling.BILINEAR
        nw, nh = max(1, int(sp.width * pop)), max(1, int(sp.height * pop))
        sp = sp.resize((nw, nh), resample)
    anchor_x = 1710 if style == "pixel" else 1685
    anchor_y = H - 28 if style == "pixel" else H - 6
    x = anchor_x - sp.width // 2
    y = anchor_y - sp.height + bob
    im.paste(sp, (x, y), sp)


def draw_rounded_card(
    d: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    fill: tuple[int, int, int],
    outline: tuple[int, int, int],
    width: int = 4,
    radius: int = 24,
) -> None:
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0 + 6, y0 + 8, x1 + 6, y1 + 8], radius=radius, fill=(224, 217, 202))
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill, outline=outline, width=width)


def draw_arrow(
    d: ImageDraw.ImageDraw,
    p0: tuple[float, float],
    p1: tuple[float, float],
    color: tuple[int, int, int],
    width: int = 5,
    head: float = 16,
) -> None:
    d.line([p0, p1], fill=color, width=width)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    a1 = (p1[0] - head * math.cos(ang - 0.45), p1[1] - head * math.sin(ang - 0.45))
    a2 = (p1[0] - head * math.cos(ang + 0.45), p1[1] - head * math.sin(ang + 0.45))
    d.polygon([p1, a1, a2], fill=color)


def simulate_euler(explicit: bool, steps: int = 180, dt: float = 0.14) -> list[tuple[float, float]]:
    x, v = 1.0, 0.0
    pts = [(x, v)]
    for _ in range(steps):
        a = -x
        if explicit:
            x = x + v * dt
            v = v + a * dt
        else:
            v = v + a * dt
            x = x + v * dt
        pts.append((x, v))
    return pts


def synth_sfx(n_samples: int, events: list[tuple[float, str]]) -> np.ndarray:
    buf = np.zeros(n_samples, dtype=np.float32)
    rng = np.random.default_rng(42)
    for t_sec, kind in events:
        i0 = int(t_sec * SR)
        if kind == "whoosh":
            n = int(0.45 * SR)
            t = np.linspace(0, 1, n, dtype=np.float32)
            noise = rng.normal(0, 1, n).astype(np.float32)
            # Simple low-pass via moving average
            k = np.ones(18, dtype=np.float32) / 18.0
            noise = np.convolve(noise, k, mode="same")
            env = np.maximum(0.0, np.sin(np.pi * t)) ** 1.5
            sig = noise * env * 0.22
        elif kind == "pop":
            n = int(0.11 * SR)
            t = np.linspace(0, 0.11, n, dtype=np.float32)
            freq = 360.0 + 480.0 * np.exp(-t * 35.0)
            phase = 2 * np.pi * np.cumsum(freq) / SR
            sig = np.sin(phase) * np.exp(-t * 32.0) * 0.18
        elif kind == "boom":
            n = int(0.55 * SR)
            t = np.linspace(0, 0.55, n, dtype=np.float32)
            freq = 150.0 * np.exp(-t * 5.0) + 38.0
            phase = 2 * np.pi * np.cumsum(freq) / SR
            noise = rng.normal(0, 1, n).astype(np.float32) * np.exp(-t * 9.0) * 0.25
            sig = (np.sin(phase) * np.exp(-t * 6.0) * 0.35 + noise) * 0.75
        else:
            continue
        i1 = min(n_samples, i0 + len(sig))
        if i1 > i0 >= 0:
            buf[i0:i1] += sig[: i1 - i0]
    return buf


def build_audio_mix(timeline: list[dict], starts: dict[str, float], total_dur: float, sfx_events: list[tuple[float, str]], out_wav: Path) -> None:
    n_samples = int((total_dur + 0.2) * SR)
    mix = synth_sfx(n_samples, sfx_events)
    for item in timeline:
        with wave.open(str(ROOT / item["wav"]), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
            arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        i0 = int(starts[item["id"]] * SR)
        i1 = min(n_samples, i0 + len(arr))
        mix[i0:i1] += arr[: i1 - i0] * 0.92
    peak = float(np.max(np.abs(mix))) or 1.0
    if peak > 0.95:
        mix = mix * (0.95 / peak)
    pcm = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


class PilotRenderer:
    def __init__(self, teacher_style: str, timeline: list[dict]) -> None:
        self.style = teacher_style
        self.timeline = timeline
        self.grid_bg = make_grid_bg()
        self.world_bg = Image.open(ROOT / "assets/pilot/world_bg.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        mush = Image.open(ROOT / "assets/pilot/sprites/mushroom.png").convert("RGBA")
        self.mushroom = mush.resize((int(mush.width * 1.45), int(mush.height * 1.45)), Image.Resampling.NEAREST)
        self.sprites = load_teacher_sprites(teacher_style)
        self.exp_pts = simulate_euler(explicit=True, steps=130, dt=0.145)
        self.semi_pts = simulate_euler(explicit=False, steps=140, dt=0.145)

        # Compute segment start/end times
        self.starts: dict[str, float] = {}
        self.ends: dict[str, float] = {}
        t = 0.4
        gaps = {"p01_open": 0.55, "p02_cg": 0.55, "p03_euler_a": 0.35, "p04_euler_b": 0.35, "p05_euler_c": 0.9}
        for item in timeline:
            self.starts[item["id"]] = t
            t += item["duration"]
            self.ends[item["id"]] = t
            t += gaps[item["id"]]
        self.total_dur = t

        self.subtitles: list[tuple[float, float, str]] = []
        for item in timeline:
            self.subtitles.extend(split_subtitles(item["text"], self.starts[item["id"]], item["duration"]))

        # Expression cues: (time, expr)
        s = self.starts
        d = {item["id"]: item["duration"] for item in timeline}
        self.expr_cues: list[tuple[float, str]] = [
            (0.0, "explain"),
            (s["p01_open"] + d["p01_open"] * 0.38, "shush"),
            (s["p01_open"] + d["p01_open"] * 0.84, "wink"),
            (s["p02_cg"], "explain"),
            (s["p02_cg"] + d["p02_cg"] * 0.55, "point"),
            (s["p02_cg"] + d["p02_cg"] * 0.85, "wink"),
            (s["p03_euler_a"], "explain"),
            (s["p03_euler_a"] + d["p03_euler_a"] * 0.25, "think"),
            (s["p03_euler_a"] + d["p03_euler_a"] * 0.78, "surprised"),
            (s["p04_euler_b"], "think"),
            (s["p04_euler_b"] + d["p04_euler_b"] * 0.56, "point"),
            (s["p05_euler_c"], "explain"),
            (s["p05_euler_c"] + d["p05_euler_c"] * 0.24, "point"),
            (s["p05_euler_c"] + d["p05_euler_c"] * 0.62, "wink"),
        ]

        self.sfx_events: list[tuple[float, str]] = [
            (self.ends["p01_open"], "whoosh"),
            (s["p02_cg"] + d["p02_cg"] * 0.24, "pop"),
            (s["p02_cg"] + d["p02_cg"] * 0.42, "pop"),
            (s["p02_cg"] + d["p02_cg"] * 0.56, "pop"),
            (self.ends["p02_cg"], "whoosh"),
            (s["p03_euler_a"] + d["p03_euler_a"] * 0.50, "pop"),
            (s["p03_euler_a"] + d["p03_euler_a"] * 0.86, "boom"),
            (s["p05_euler_c"] + d["p05_euler_c"] * 0.16, "pop"),
        ]

    def current_expr(self, t: float) -> tuple[str, float]:
        expr, t0 = self.expr_cues[0]
        for ct, ce in self.expr_cues:
            if t >= ct:
                expr, t0 = ce, ct
            else:
                break
        return expr, t - t0

    def current_subtitle(self, t: float) -> str:
        for a, b, txt in self.subtitles:
            if a <= t <= b:
                return txt
        return ""

    def render_world(self, t: float) -> Image.Image:
        t0 = self.starts["p01_open"]
        dur = self.ends["p01_open"] - t0
        p = clamp((t - t0) / dur)
        # Subtle camera push-in
        zoom = 1.0 + 0.035 * ease_in_out(p)
        nw, nh = int(W * zoom), int(H * zoom)
        bg = self.world_bg.resize((nw, nh), Image.Resampling.BILINEAR)
        x0, y0 = (nw - W) // 2, (nh - H) // 2
        frame = bg.crop((x0, y0, x0 + W, y0 + H))

        # Swaying mushroom on the left grassy spot (smooth pseudo-Perlin wind)
        angle = 11.0 * math.sin(t * 2.1) + 5.0 * math.sin(t * 3.7 + 1.2)
        rot = self.mushroom.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        mx = int(285 - rot.width // 2)
        my = int(775 - rot.height)
        frame.paste(rot, (mx, my), rot)

        d = ImageDraw.Draw(frame, "RGBA")
        # Empty keyframe timeline bar at 38%
        tl_p = ease_out_cubic((p - 0.36) / 0.10)
        if tl_p > 0.01:
            y_bar = int(910 + (1.0 - tl_p) * 140)
            d.rounded_rectangle([72, y_bar - 18, 1380, y_bar + 54], radius=16, fill=(255, 255, 255, 232), outline=(180, 172, 158, 255), width=3)
            d.text((98, y_bar - 4), "时间轴", font=FONTS.get("hand", 30), fill=INK)
            for k in range(13):
                tx = 225 + k * 78
                d.line([(tx, y_bar + 2), (tx, y_bar + 34)], fill=(195, 188, 175, 255), width=2)
            # Playhead
            ph_x = 225 + int(((t * 110) % 936))
            d.line([(ph_x, y_bar - 8), (ph_x, y_bar + 44)], fill=ORANGE, width=4)
            d.rounded_rectangle([1195, y_bar - 6, 1362, y_bar + 42], radius=12, fill=ORANGE_BG, outline=ORANGE, width=3)
            d.text((1212, y_bar + 2), "关键帧：0", font=FONTS.get("hand", 28), fill=ORANGE)

        # Title pop at 82%
        title_p = ease_out_back((p - 0.80) / 0.10)
        if title_p > 0.01:
            box_w = int(520 * title_p)
            box_h = int(112 * title_p)
            cx, cy = 740, 150
            draw_rounded_card(d, (cx - box_w // 2, cy - box_h // 2, cx + box_w // 2, cy + box_h // 2), WHITE, ORANGE, width=5, radius=24)
            if title_p > 0.6:
                d.text((cx - 195, cy - 42), "程序化动画", font=FONTS.get("hand", 74), fill=INK)

        return frame

    def render_cg(self, t: float) -> Image.Image:
        t0 = self.starts["p02_cg"]
        dur = self.ends["p02_cg"] - t0
        p = clamp((t - t0) / dur)
        frame = self.grid_bg.copy()
        d = ImageDraw.Draw(frame, "RGBA")

        # Title
        d.text((90, 62), "计算机图形学 · 三大块", font=FONTS.get("hand", 58), fill=INK)
        d.line([(90, 138), (690, 138)], fill=ORANGE, width=5)

        cards = [
            (0.22, (90, 210, 460, 470), BLUE_BG, BLUE, "1. 建模", "Modeling", "解决「长什么样」"),
            (0.54, (530, 195, 950, 485), ORANGE_BG, ORANGE, "2. 动画与模拟", "Animation & Sim", "解决「怎么动起来」"),
            (0.38, (1020, 210, 1390, 470), TEAL_BG, TEAL, "3. 渲染", "Rendering", "光线算成屏幕像素"),
        ]
        for start_p, box, fill, border, title, sub, desc in cards:
            cp = ease_out_back((p - start_p) / 0.08)
            if cp <= 0.01:
                continue
            dy = int((1.0 - cp) * 35)
            b = (box[0], box[1] + dy, box[2], box[3] + dy)
            draw_rounded_card(d, b, fill, border, width=5 if border == ORANGE else 4)
            d.text((b[0] + 28, b[1] + 28), title, font=FONTS.get("hand", 46), fill=border)
            d.text((b[0] + 30, b[1] + 92), sub, font=FONTS.get("mono", 22), fill=MUTED)
            d.text((b[0] + 28, b[1] + 150), desc, font=FONTS.get("sans", 28), fill=INK)

        if p > 0.58:
            draw_arrow(d, (468, 340), (522, 340), MUTED, width=5)
            draw_arrow(d, (958, 340), (1012, 340), MUTED, width=5)

        # Branches under Animation & Sim
        br_p = ease_out_cubic((p - 0.72) / 0.10)
        if br_p > 0.01:
            branches = [
                (290, "关键帧动画", False),
                (670, "动作捕捉", False),
                (1060, "程序化动画", True),
            ]
            for bx, label, hi in branches:
                draw_arrow(d, (740, 492), (bx, 610), ORANGE if hi else MUTED, width=4)
                bw = 280 if hi else 240
                draw_rounded_card(
                    d,
                    (bx - bw // 2, 620, bx + bw // 2, 725),
                    ORANGE_BG if hi else WHITE,
                    ORANGE if hi else (185, 180, 170),
                    width=5 if hi else 3,
                    radius=18,
                )
                tw = d.textlength(label, font=FONTS.get("hand", 40))
                d.text((bx - tw / 2, 646), label, font=FONTS.get("hand", 40), fill=ORANGE if hi else INK)

            # Hand-drawn highlight ring around 程序化动画
            ring_p = clamp((p - 0.85) / 0.09)
            if ring_p > 0.01:
                end_deg = int(360 * ring_p)
                d.arc([902, 602, 1218, 743], start=-110, end=-110 + end_deg, fill=RED, width=6)

        return frame

    def render_euler(self, t: float) -> Image.Image:
        frame = self.grid_bg.copy()
        d = ImageDraw.Draw(frame, "RGBA")

        sa, ea = self.starts["p03_euler_a"], self.ends["p03_euler_a"]
        sb, eb = self.starts["p04_euler_b"], self.ends["p04_euler_b"]
        sc, ec = self.starts["p05_euler_c"], self.ends["p05_euler_c"]
        pa = clamp((t - sa) / (ea - sa))
        pb = clamp((t - sb) / (eb - sb)) if t >= sb else 0.0
        pc = clamp((t - sc) / (ec - sc)) if t >= sc else 0.0

        # Header
        if t < sb:
            header = "数值积分：显式欧拉为什么会飞出屏幕？"
        elif t < sc:
            header = "相空间：为什么轨迹会螺旋外扩？"
        else:
            header = "对调两行：半隐式欧拉稳住轨道"
        d.text((84, 54), header, font=FONTS.get("hand", 52), fill=INK)
        d.line([(84, 126), (1020, 126)], fill=TEAL if t >= sc + 4.0 else ORANGE, width=5)

        # Left column: Code card (x=84..600, y=170..430)
        code_p = ease_out_back((pa - 0.46) / 0.08) if t < sb else 1.0
        if code_p > 0.01:
            swap_p = ease_in_out((pc - 0.14) / 0.10) if t >= sc else 0.0
            is_semi = swap_p > 0.5
            border = TEAL if is_semi else RED
            bg = TEAL_BG if is_semi else RED_BG
            title = "半隐式欧拉 (Semi-Implicit)" if is_semi else "显式欧拉 (Explicit Euler)"
            draw_rounded_card(d, (84, 170, 610, 415), bg, border, width=4)
            d.text((112, 192), title, font=FONTS.get("hand", 34), fill=border)
            y_top, y_bot = 264, 330
            y_x = int(y_top + (y_bot - y_top) * swap_p)
            y_v = int(y_bot - (y_bot - y_top) * swap_p)
            d.text((120, y_x), "x = x + v * dt", font=FONTS.get("mono", 32), fill=INK)
            d.text((120, y_v), "v = v + a * dt", font=FONTS.get("mono", 32), fill=INK)

        # Left bottom: Mushroom spring demo box (x=84..610, y=455..865)
        draw_rounded_card(d, (84, 455, 610, 865), WHITE, (190, 184, 172), width=3)
        d.text((110, 474), "弹簧蘑菇实时模拟", font=FONTS.get("hand", 30), fill=MUTED)
        pivot = (347, 795)
        if t < sb:
            if pa < 0.72:
                ang = 18.0 * math.sin(t * 4.2)
                off_x, off_y = 0, 0
            else:
                k = (pa - 0.72) / 0.28
                amp = 18.0 * math.exp(k * 2.6)
                ang = amp * math.sin(t * 7.5)
                if pa > 0.86:
                    fly = (pa - 0.86) / 0.14
                    off_x = int(fly * 620)
                    off_y = int(-fly * 540)
                else:
                    off_x, off_y = 0, 0
        elif t < sc:
            off_x, off_y, ang = 9999, 9999, 0.0
        else:
            ang = 20.0 * math.sin(t * 4.5)
            off_x, off_y = 0, 0

        if off_x < 1000:
            rot = self.mushroom.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
            mx = pivot[0] - rot.width // 2 + off_x
            my = pivot[1] - rot.height + off_y
            frame.paste(rot, (mx, my), rot)
        if (t < sb and pa > 0.86) or (sb <= t < sc):
            d.rounded_rectangle([168, 610, 526, 706], radius=16, fill=RED_BG, outline=RED, width=4)
            d.text((208, 634), "数值爆炸 · 飞出屏幕!", font=FONTS.get("hand", 36), fill=RED)

        # Right-center: Phase space plot (x=660..1400, y=170..865)
        draw_rounded_card(d, (660, 170, 1400, 865), WHITE, (190, 184, 172), width=3)
        cx, cy = 1030, 530
        scale = 128.0
        # Axes
        d.line([(720, cy), (1340, cy)], fill=(195, 190, 180), width=3)
        d.line([(cx, 225), (cx, 820)], fill=(195, 190, 180), width=3)
        d.text((1268, cy + 12), "位置 x", font=FONTS.get("sans", 24), fill=MUTED)
        d.text((cx + 14, 225), "速度 v", font=FONTS.get("sans", 24), fill=MUTED)
        d.text((690, 192), "相空间 (Phase Space)", font=FONTS.get("hand", 34), fill=INK)

        # Ideal circle (dashed)
        r = int(scale)
        for deg in range(0, 360, 12):
            a0 = math.radians(deg)
            a1 = math.radians(deg + 6)
            d.line(
                [(cx + r * math.cos(a0), cy - r * math.sin(a0)), (cx + r * math.cos(a1), cy - r * math.sin(a1))],
                fill=(150, 160, 175),
                width=3,
            )

        # Explicit Euler spiral (draws during p04, stays faint during p05)
        if t >= sb:
            n_exp = int(clamp((pb - 0.12) / 0.72) * (len(self.exp_pts) - 1)) if t < sc else len(self.exp_pts) - 1
            if n_exp > 2:
                pts_xy = [(cx + x * scale, cy - v * scale) for x, v in self.exp_pts[:n_exp]]
                pts_xy = [(x, y) for x, y in pts_xy if 675 <= x <= 1385 and 210 <= y <= 845]
                col = (235, 180, 175) if t >= sc + 4.0 else RED
                if len(pts_xy) > 1:
                    d.line(pts_xy, fill=col, width=4 if t < sc + 4.0 else 3)
                    if t < sc:
                        lx, ly = pts_xy[-1]
                        d.ellipse([lx - 9, ly - 9, lx + 9, ly + 9], fill=RED)

        # Semi-implicit closed orbit (draws during p05)
        if t >= sc:
            n_semi = int(clamp((pc - 0.22) / 0.45) * (len(self.semi_pts) - 1))
            if n_semi > 2:
                pts_xy = [(cx + x * scale, cy - v * scale) for x, v in self.semi_pts[:n_semi]]
                d.line(pts_xy, fill=TEAL, width=5)
                lx, ly = pts_xy[-1]
                d.ellipse([lx - 9, ly - 9, lx + 9, ly + 9], fill=TEAL)

        # Legend
        if t >= sb + 3.0:
            d.text((690, 816), "● 显式欧拉：螺旋外扩", font=FONTS.get("sans", 24), fill=RED)
        if t >= sc + 5.0:
            d.text((1030, 816), "● 半隐式欧拉：闭合稳定", font=FONTS.get("sans", 24), fill=TEAL)

        return frame

    def render_frame(self, t: float) -> Image.Image:
        t_world_end = self.ends["p01_open"]
        t_cg_start = self.starts["p02_cg"]
        t_cg_end = self.ends["p02_cg"]
        t_euler_start = self.starts["p03_euler_a"]

        if t < t_world_end:
            frame = self.render_world(t)
        elif t < t_cg_start:
            p = ease_in_out((t - t_world_end) / (t_cg_start - t_world_end))
            f1 = self.render_world(t_world_end - 0.01)
            f2 = self.render_cg(t_cg_start)
            dx = int(W * p)
            frame = Image.new("RGB", (W, H), BG_CREAM)
            frame.paste(f1, (-dx, 0))
            frame.paste(f2, (W - dx, 0))
        elif t < t_cg_end:
            frame = self.render_cg(t)
        elif t < t_euler_start:
            p = ease_in_out((t - t_cg_end) / (t_euler_start - t_cg_end))
            f1 = self.render_cg(t_cg_end - 0.01)
            f2 = self.render_euler(t_euler_start)
            dx = int(W * p)
            frame = Image.new("RGB", (W, H), BG_CREAM)
            frame.paste(f1, (-dx, 0))
            frame.paste(f2, (W - dx, 0))
        else:
            frame = self.render_euler(t)

        expr, since = self.current_expr(t)
        draw_teacher(frame, self.sprites, self.style, expr, t, since)
        draw_subtitle(frame, self.current_subtitle(t))
        return frame


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", choices=["pixel", "paint"], required=True)
    ap.add_argument("--stills-only", action="store_true")
    args = ap.parse_args()

    timeline = json.loads((ROOT / "build/pilot/audio/timeline.json").read_text())
    r = PilotRenderer(args.teacher, timeline)

    out_dir = ROOT / "build/pilot"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Save 3 key stills for quick visual verification
    stills_t = [
        ("01_world", r.starts["p01_open"] + 21.5),
        ("02_cg", r.starts["p02_cg"] + 25.0),
        ("03_euler", r.starts["p05_euler_c"] + 16.0),
    ]
    for name, ts in stills_t:
        r.render_frame(ts).save(out_dir / f"still_{args.teacher}_{name}.jpg", quality=92)
    if args.stills_only:
        print("Saved stills for", args.teacher)
        return

    mix_wav = out_dir / "mix.wav"
    if not mix_wav.exists():
        build_audio_mix(timeline, r.starts, r.total_dur, r.sfx_events, mix_wav)

    out_mp4 = out_dir / f"pilot_{args.teacher}.mp4"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(mix_wav),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n_frames = int(math.ceil(r.total_dur * FPS))
    assert proc.stdin is not None
    for f in range(n_frames):
        im = r.render_frame(f / FPS)
        proc.stdin.write(im.tobytes())
        if f % 300 == 0:
            print(f"[{args.teacher}] {f}/{n_frames} ({100*f/n_frames:.0f}%)", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"ffmpeg failed with {rc}")
    print("Wrote", out_mp4, f"({r.total_dur:.1f}s)")


if __name__ == "__main__":
    main()
