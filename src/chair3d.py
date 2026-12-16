"""A small 3D model of a racing-style gaming chair (black leather, red bolsters and pillows, 5-star base), turned
around its swivel and rendered with perspective, lighting and depth sorting into a sprite sheet
(logo/chair_sprite.png) – the spinning chair of the Sandali special message (app and OBS page use the frames).

Run ``python chair3d.py`` to render the sheet again after changing the model.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Tuple

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF, QRadialGradient, QBrush

FRAMES, COLS = 48, 12          # 48 views = one full turn (7.5° apart)
FW, FH = 120, 156              # frame size (the 100 × 130 character box, 1.2×)
SHEET = "chair_sprite.png"

Vec = Tuple[float, float, float]
BLACK, RED, DARK, METAL = "#2c2c32", "#d81e2a", "#18181b", "#b9bbc2"


# ── model ─────────────────────────────────────────────────────────────────────
def prism(profile, z0, z1, col, xf=None, side=0):
    """Extrude a counter-clockwise (x, y) profile from z0 to z1 → faces [(points, colour, side)].
    *side*: +1 / −1 for parts lying on the front / back of the backrest (drawn just in front of it from that side)."""
    f = [[(x, y, z1) for x, y in profile], [(x, y, z0) for x, y in reversed(profile)]]
    n = len(profile)
    for i in range(n):
        (xa, ya), (xb, yb) = profile[i], profile[(i + 1) % n]
        f.append([(xa, ya, z0), (xb, yb, z0), (xb, yb, z1), (xa, ya, z1)])
    if xf:
        f = [[xf(p) for p in face] for face in f]
    return [(face, col, side) for face in f]


def box(x0, x1, y0, y1, z0, z1, col, xf=None, side=0):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, col, xf, side)


def rounded(x0, x1, y0, y1, r, n=3):
    """Counter-clockwise rounded rectangle profile."""
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return lambda p: (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c)


def tilt_back(deg, pivot_y, pivot_z):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    def f(p):
        y, z = p[1] - pivot_y, p[2] - pivot_z
        return (p[0], pivot_y + y * c - z * s, pivot_z + y * s + z * c)
    return f


def upper_parts():
    """Everything that turns with the seat (front of the chair faces +z)."""
    parts = []
    # seat: black middle, raised red bolsters, the mechanism under it
    parts += prism(rounded(-18, 18, 40, 48, 2), -22, 26, BLACK, lambda p: (p[0], p[1], p[2]))
    parts += box(-26, -18, 40, 51, -22, 26, RED)
    parts += box(18, 26, 40, 51, -22, 26, RED)
    parts += box(-10, 10, 34, 40, -10, 10, DARK)
    # armrests: posts + pads
    for sx in (-1, 1):
        x0, x1 = (27, 31) if sx > 0 else (-31, -27)
        parts += box(x0, x1, 42, 58, -8, 0, DARK)
        px0, px1 = (25, 33) if sx > 0 else (-33, -25)
        parts += box(px0, px1, 58, 61.5, -16, 10, "#1b1b1f")
    # backrest (with wings), tilted back a little, and what is on its front / back
    back = [(-20, 48), (20, 48), (24, 62), (25, 78), (23, 92), (25, 100), (24, 110), (16, 117), (-16, 117),
            (-24, 110), (-25, 100), (-23, 92), (-25, 78), (-24, 62)]
    tb = tilt_back(-9, 48, -25)
    parts += prism(back, -30, -21, BLACK, tb)
    parts += box(-24, -16, 52, 108, -21, -17.5, RED, tb, 1)            # red side bolsters
    parts += box(16, 24, 52, 108, -21, -17.5, RED, tb, 1)
    parts += box(-16, 16, 56, 104, -21, -19.6, "#2a2a30", tb, 1)       # black centre panel
    parts += prism(rounded(-12, 12, 100, 110, 3), -21, -15, RED, tb, 1)  # headrest pillow
    parts += prism(rounded(-14, 14, 60, 71, 4), -21, -14, RED, tb, 1)    # lumbar pillow
    parts += box(-18, -14, 104, 107.5, -21, -20.3, DARK, tb, 1)        # belt slots
    parts += box(14, 18, 104, 107.5, -21, -20.3, DARK, tb, 1)
    parts += box(-2.5, 2.5, 54, 112, -31, -30, RED, tb, -1)            # racing stripes on the back
    parts += box(-19, 19, 108, 110.5, -31, -30, RED, tb, -1)
    parts += box(-21, -18, 56, 106, -31, -30, RED, tb, -1)
    parts += box(18, 21, 56, 106, -31, -30, RED, tb, -1)
    # gas lift
    oct8 = [(3.2 * math.cos(i * math.pi / 4), 3.2 * math.sin(i * math.pi / 4)) for i in range(8)]
    parts += prism(oct8, 14, 34, METAL, lambda p: (p[0], p[2], -p[1]))  # extruded along y
    return parts


def base_parts():
    """The 5-star base with casters (does not turn)."""
    parts = []
    oct8 = [(5.5 * math.cos(i * math.pi / 4), 5.5 * math.sin(i * math.pi / 4)) for i in range(8)]
    parts += prism(oct8, 8, 15, DARK, lambda p: (p[0], p[2], -p[1]))
    for i in range(5):
        a = 0.3 + i * 2 * math.pi / 5
        r = rot_y(a)
        parts += box(4, 31, 9, 13, -2.6, 2.6, "#202024", r)
        parts += box(10, 30, 13, 13.6, -0.9, 0.9, RED, r)                # red accent on each leg
        parts += box(27.5, 33.5, 2, 8.5, -2.2, 2.2, "#101012", r)        # caster
    return parts


# ── renderer ──────────────────────────────────────────────────────────────────
ELEV = math.radians(16)         # camera looks down a little
DIST = 330.0
LIGHT = (-0.45, 0.65, 0.62)
_ll = math.sqrt(sum(v * v for v in LIGHT))
LIGHT = tuple(v / _ll for v in LIGHT)


def _cam(p):
    x, y, z = p
    c, s = math.cos(ELEV), math.sin(ELEV)
    return (x, y * c - z * s, y * s + z * c)


def _norm(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    ln = math.sqrt(sum(v * v for v in n)) or 1.0
    return tuple(v / ln for v in n)


def render(p: QPainter, angle: float, w: float, h: float):
    """Draw the chair turned by *angle* into a w × h area (bottom-centre = floor)."""
    k = h / 142.0
    cx, cy = w / 2, h - 7 * k
    turn = rot_y(angle)
    faces = [(list(map(turn, f)), col, sd) for f, col, sd in upper_parts()] + base_parts()
    facing = 1 if math.cos(angle) > 0 else -1          # which side of the backrest we see
    out = []
    for pts, col, sd in faces:
        cam = [_cam(q) for q in pts]
        n = _norm(cam[0], cam[1], cam[2])
        scr = []
        for x, y, z in cam:
            s = DIST / (DIST - z)
            scr.append(QPointF(cx + x * s * k, cy - y * s * k))
        # back-face culling on the projected polygon (counter-clockwise = facing us; screen y points down)
        area = sum(scr[i].x() * scr[(i + 1) % len(scr)].y() - scr[(i + 1) % len(scr)].x() * scr[i].y()
                   for i in range(len(scr)))
        if area >= 0:
            continue
        depth = sum(q[2] for q in cam) / len(cam) + (6.0 * (1 if sd == facing else -1) if sd else 0.0)
        out.append((depth, scr, col, n))
    out.sort(key=lambda t: t[0])
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    # soft floor shadow
    g = QRadialGradient(QPointF(cx, cy + 1 * k), 40 * k)
    g.setColorAt(0, QColor(0, 0, 0, 110))
    g.setColorAt(1, QColor(0, 0, 0, 0))
    p.save()
    p.translate(cx, cy + 1 * k)
    p.scale(1.0, 0.18)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(0, 0), 40 * k, 40 * k)
    p.restore()
    for depth, scr, col, n in out:
        base = QColor(col)
        d = max(0.0, sum(a * b for a, b in zip(n, LIGHT)))
        hv = (LIGHT[0], LIGHT[1], LIGHT[2] + 1.0)
        hl = math.sqrt(sum(v * v for v in hv))
        spec = max(0.0, sum(a * b / hl for a, b in zip(n, hv))) ** 24
        f = (0.55 + 0.9 * d) if col in (BLACK, DARK, "#2a2a30", "#1b1b1f", "#202024", "#101012") else (0.32 + 0.75 * d)
        shiny = 0.55 if col in (METAL, RED) else 0.35
        r = min(255, int(base.red() * f + 255 * spec * shiny))
        gg = min(255, int(base.green() * f + 255 * spec * shiny))
        b = min(255, int(base.blue() * f + 255 * spec * shiny))
        p.setBrush(QColor(r, gg, b))
        dark = r + gg + b < 200
        p.setPen(QPen(QColor(min(255, r + 55), min(255, gg + 55), min(255, b + 60), 150) if dark else
                      QColor(max(0, r - 40), max(0, gg - 40), max(0, b - 40), 200), 0.6))
        p.drawPolygon(QPolygonF(scr))


def frame_angle(i: int) -> float:
    return 2 * math.pi * i / FRAMES


def render_sheet(path: Path):
    rows = (FRAMES + COLS - 1) // COLS
    S = 2                                              # draw at 2× then scale down: smooth edges
    big = QImage(FW * COLS * S, FH * rows * S, QImage.Format.Format_ARGB32_Premultiplied)
    big.fill(Qt.GlobalColor.transparent)
    p = QPainter(big)
    for i in range(FRAMES):
        p.save()
        p.translate((i % COLS) * FW * S, (i // COLS) * FH * S)
        render(p, frame_angle(i), FW * S, FH * S)
        p.restore()
    p.end()
    sheet = big.scaled(FW * COLS, FH * rows, Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    sheet.save(str(path))
    return sheet


if __name__ == "__main__":
    from PyQt6.QtGui import QGuiApplication
    app = QGuiApplication(sys.argv)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "logo" / SHEET
    render_sheet(out)
    print("wrote", out)
