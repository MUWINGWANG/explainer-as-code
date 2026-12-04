"""The pixel pond world shared by every chapter: mushroom on a spring, fish, fly and chameleon tongue."""

import math

import cairo
import numpy as np
from PIL import Image

from .engine import FPS, H, ROOT, W, Noise1D, draw_image, ease_io, ease_out, pil_to_surface, rgb

MUSHROOM_BASE = (560, 885)
MOUTH = (1150, 518)
POND = (984, 822, 300, 78)
WORLD_CAM = (0.93, -80.0, -60.0)  # camera for full-world scenes: vine clears the presenter, top of board at y≈65


def sim_sway(total, pokes=()):
    """Damped angular spring driven by noise wind; pokes are (time, angular velocity kick)."""
    n = int(total * FPS) + 2
    wind = Noise1D(7)
    w0, zeta = 2 * math.pi * 1.1, 0.14
    th, om = 0.0, 0.0
    out = np.zeros(n)
    sub = 8
    dt = 1 / FPS / sub
    kicks = {int(round(t * FPS)): v for t, v in pokes}
    for i in range(n):
        om += kicks.get(i, 0.0)
        for k in range(sub):
            t = (i * sub + k) * dt
            torque = 22 * (wind(t * 0.6) + 0.35)
            acc = -w0 * w0 * th - 2 * zeta * w0 * om + torque
            om += acc * dt
            th += om * dt
        out[i] = th
    return out


class World:
    def __init__(self, total, tongue_times=(), pokes=()):
        bg = Image.open(ROOT / "assets/pilot/world_bg.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
        self.bg = pil_to_surface(bg)
        self.mushroom = pil_to_surface(Image.open(ROOT / "assets/sprites/mushroom.png"))
        self.sway = sim_sway(total, pokes)
        self.tongue_times = list(tongue_times)
        self.fly_noise = (Noise1D(11), Noise1D(12))
        self.fish = [(Noise1D(30 + i), i * 2 * math.pi / 7, 0.55 + 0.08 * (i % 3)) for i in range(7)]

    def mushroom_angle(self, t):
        return float(self.sway[min(int(t * FPS), len(self.sway) - 1)]) * 0.5

    def draw(self, ctx, t, zoom=1.0, focus=(W / 2, H * 0.6)):
        ctx.set_source_rgba(*rgb((252, 247, 232)))
        ctx.paint()
        ctx.save()
        ctx.translate(*focus)
        ctx.scale(zoom, zoom)
        ctx.translate(-focus[0], -focus[1])
        draw_image(ctx, self.bg, 0, 0, anchor=(0, 0))
        self._fish(ctx, t)
        draw_image(ctx, self.mushroom, *MUSHROOM_BASE, scale=2.4, rot=self.mushroom_angle(t),
                   anchor=(0.5, 0.97), nearest=True)
        self._fly_tongue(ctx, t)
        ctx.restore()

    def draw_mushroom(self, ctx, t, zoom=1.0, focus=(W / 2, H * 0.6), alpha=1.0):
        """Just the mushroom, exactly where `draw` puts it; for lifting it above a veil that clears the background."""
        ctx.save()
        ctx.translate(*focus)
        ctx.scale(zoom, zoom)
        ctx.translate(-focus[0], -focus[1])
        draw_image(ctx, self.mushroom, *MUSHROOM_BASE, scale=2.4, rot=self.mushroom_angle(t),
                   anchor=(0.5, 0.97), alpha=alpha, nearest=True)
        ctx.restore()

    def _fish(self, ctx, t):
        cx, cy, rx, ry = POND
        ctx.save()
        ctx.new_path()
        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(rx + 30, ry + 14)
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()
        ctx.clip()
        for i, (nz, ph, rr) in enumerate(self.fish):
            a = ph + 0.55 * t + 0.6 * nz(t * 0.4)
            r = rr + 0.18 * nz(t * 0.3 + 5)
            x, y = cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)
            heading = math.atan2(ry * math.cos(a), -rx * math.sin(a))
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(heading)
            wag = 0.35 * math.sin(t * 12 + i)
            ctx.set_source_rgba(*rgb((240, 120, 50), 0.9))
            ctx.save()
            ctx.scale(20, 9)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
            ctx.fill()
            ctx.save()
            ctx.translate(-18, 0)
            ctx.rotate(wag)
            ctx.move_to(0, 0)
            ctx.line_to(-14, -9)
            ctx.line_to(-14, 9)
            ctx.close_path()
            ctx.restore()
            ctx.fill()
            ctx.set_source_rgba(1, 1, 1, 0.9)
            ctx.arc(10, -2, 3, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
        ctx.restore()

    def _fly_tongue(self, ctx, t):
        nx, ny = self.fly_noise
        fx = 1010 + 70 * nx(t * 0.8)
        fy = 380 + 45 * ny(t * 0.8)
        past = [tt for tt in self.tongue_times if tt <= t]
        tt = t - past[-1] if past else 99.0
        reach = 0.0
        if 0 <= tt < 0.22:
            reach = ease_out(tt / 0.22)
        elif 0.22 <= tt < 0.55:
            reach = 1 - ease_io((tt - 0.22) / 0.33)
        caught = 0.22 <= tt < 2.2
        if reach > 0:
            tx = MOUTH[0] + (fx - MOUTH[0]) * reach
            ty = MOUTH[1] + (fy - MOUTH[1]) * reach
            ctx.save()
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_source_rgba(*rgb((232, 110, 150)))
            ctx.set_line_width(12)
            ctx.move_to(*MOUTH)
            ctx.line_to(tx, ty)
            ctx.stroke()
            ctx.arc(tx, ty, 11, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
            if caught:
                fx, fy = tx, ty
        if caught and reach <= 0.02:
            return
        alpha = 1.0 if tt < 2.2 or tt > 50 else ease_out((tt - 2.2) / 0.6)
        flap = abs(math.sin(t * 60))
        ctx.save()
        ctx.set_source_rgba(0.75, 0.88, 1.0, 0.8 * alpha)
        for s in (-1, 1):
            ctx.save()
            ctx.translate(fx + s * 6, fy - 7)
            ctx.scale(8, 4 + 4 * flap)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
            ctx.fill()
        ctx.set_source_rgba(0.12, 0.12, 0.14, alpha)
        ctx.arc(fx, fy, 7, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()


def draw_cursor(ctx, x, y, press=0.0, scale=1.6):
    """Pixel-ish hand pointer whose fingertip sits at (x, y)."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale * (1 - 0.12 * press), scale * (1 - 0.12 * press))
    pts = [(0, 0), (0, 26), (6, 20), (11, 31), (16, 29), (11, 18), (19, 18)]
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgba(1, 1, 1, 1)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.1, 0.1, 0.12, 1)
    ctx.set_line_width(2.2)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()
    ctx.restore()
