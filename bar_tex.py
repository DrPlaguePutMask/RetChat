"""Textures made for the trigger bars – one motif per theme, none borrowed from the message textures.

Each tile is drawn in white (only its see-through-ness matters); bar_look.tinted() colours it so it stands out from
the fill under it (dark marks on a light fill, pale marks on a dark one).  Tiles repeat sideways along the bar and are
24–32 px tall, the usual bar height.
"""

from __future__ import annotations

import math
import random
from typing import Callable, Dict, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPolygonF

W = QColor(255, 255, 255)


def _a(a: int) -> QColor:
    c = QColor(W)
    c.setAlpha(a)
    return c


def _pen(p, a, w=1.0):
    p.setPen(QPen(_a(a), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)


def _star(cx, cy, r, n=5, inner=0.45):
    return QPolygonF([QPointF(cx + math.cos(math.radians(-90 + i * 180 / n)) * (r if i % 2 == 0 else r * inner),
                              cy + math.sin(math.radians(-90 + i * 180 / n)) * (r if i % 2 == 0 else r * inner))
                      for i in range(n * 2)])


# ── effect themes ──
def b_matrix(p, w, h):                      # binary code running along the bar: 0 1 columns, a bright cursor
    f = QFont("Consolas")
    f.setPixelSize(9)
    f.setBold(True)
    p.setFont(f)
    rnd = random.Random(1)
    for i, x in enumerate(range(1, w, 10)):                  # sparse columns, each a short run of bits
        y0 = rnd.uniform(0, h)
        for k in range(3):
            p.setPen(_a((200, 120, 60)[k]))
            p.drawText(QPointF(x, (y0 + k * 9) % (h + 9)), rnd.choice("01"))


def b_thunder(p, w, h):                     # a zig-zag lightning line with little forks
    _pen(p, 200, 1.4)
    pts = [QPointF(0, h * 0.5)]
    for i, x in enumerate(range(6, w + 1, 6)):
        pts.append(QPointF(x, h * (0.25 if i % 2 == 0 else 0.75)))
    p.drawPolyline(QPolygonF(pts))
    _pen(p, 110, 0.8)
    p.drawLine(QPointF(w * 0.5, h * 0.25), QPointF(w * 0.5 + 4, h * 0.05))


def b_fire(p, w, h):                        # flame tongues licking up from the bottom
    p.setPen(Qt.PenStyle.NoPen)
    for i, x in enumerate(range(0, w, 8)):
        ht = h * (0.45 + 0.25 * ((i * 7) % 3) / 2)
        path = QPainterPath(QPointF(x, h))
        path.cubicTo(x - 1, h - ht * 0.5, x + 5, h - ht * 0.7, x + 4, h - ht)
        path.cubicTo(x + 7, h - ht * 0.55, x + 9, h - ht * 0.3, x + 8, h)
        p.fillPath(path, _a(120))


def b_lava(p, w, h):                        # cooled crust plates split by glowing cracks
    _pen(p, 190, 1.3)
    rnd = random.Random(4)
    x = 0.0
    while x < w:
        x2 = x + rnd.uniform(8, 14)
        p.drawPolyline(QPolygonF([QPointF(x2, 0), QPointF(x2 - 2, h * 0.4), QPointF(x2 + 1, h * 0.65), QPointF(x2 - 1, h)]))
        x = x2
    p.drawLine(QPointF(0, h * 0.55), QPointF(w, h * 0.5))


def b_aurora(p, w, h):                      # soft rippling ribbons
    for k, a in ((0.3, 150), (0.55, 100), (0.8, 70)):
        _pen(p, a, 2.0)
        path = QPainterPath(QPointF(0, h * k))
        for x in range(0, w + 1, 2):
            path.lineTo(x, h * k + math.sin(x / w * math.tau + k * 5) * 2.5)
        p.drawPath(path)


def b_cyberpunk(p, w, h):                   # hazard stripes on the left half, a barcode on the right
    p.setPen(Qt.PenStyle.NoPen)
    for k in range(-2, 5):
        p.setBrush(_a(120))
        x = k * 8
        p.drawPolygon(QPolygonF([QPointF(x, h), QPointF(x + 4, h), QPointF(x + 4 + h * 0.5, 0), QPointF(x + h * 0.5, 0)]))
    rnd = random.Random(6)
    x = w * 0.55
    while x < w:
        bw = rnd.choice((1, 1, 2, 3))
        p.fillRect(QRectF(x, h * 0.2, bw, h * 0.6), _a(170))
        x += bw + rnd.choice((1, 2))


def b_synthwave(p, w, h):                   # retro sun stripes: horizontal lines getting thicker downwards
    for i in range(5):
        y = h * (0.2 + i * 0.17)
        p.fillRect(QRectF(0, y, w, 0.6 + i * 0.5), _a(90 + i * 25))


def b_toxic(p, w, h):                       # rising bubbles of different sizes
    rnd = random.Random(8)
    for _ in range(6):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(1.5, 4)
        _pen(p, 170, 1.0)
        p.drawEllipse(QPointF(x, y), r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_a(200))
        p.drawEllipse(QPointF(x - r * 0.35, y - r * 0.35), r * 0.25, r * 0.25)


def b_neon(p, w, h):                        # the glass tube: a bright highlight line + its reflection
    p.fillRect(QRectF(0, h * 0.22, w, 1.6), _a(210))
    p.fillRect(QRectF(0, h * 0.72, w, 0.8), _a(90))


# ── game themes ──
def b_football(p, w, h):                    # pitch mowing stripes + a chalk halfway mark
    p.fillRect(QRectF(0, 0, w / 2, h), _a(60))
    _pen(p, 200, 1.2)
    p.drawLine(QPointF(w * 0.75, 0), QPointF(w * 0.75, h))


def b_valorant(p, w, h):                    # sharp chevrons pointing forward  > > >
    _pen(p, 190, 1.6)
    for x in range(2, w, 9):
        p.drawPolyline(QPolygonF([QPointF(x, h * 0.2), QPointF(x + 4, h * 0.5), QPointF(x, h * 0.8)]))


def b_cs(p, w, h):                          # an ammo belt: brass rounds side by side
    p.setPen(Qt.PenStyle.NoPen)
    for x in range(1, w, 6):
        p.setBrush(_a(150))
        p.drawRoundedRect(QRectF(x, h * 0.3, 4, h * 0.5), 1, 1)
        p.setBrush(_a(220))
        path = QPainterPath(QPointF(x, h * 0.3))
        path.quadTo(x + 2, h * 0.05, x + 4, h * 0.3)
        p.fillPath(path, _a(220))


def b_fortnite(p, w, h):                    # shield cells: a row of hexagons
    _pen(p, 160, 1.0)
    r = h * 0.28
    for i, x in enumerate(range(0, w + 8, 9)):
        cy = h * (0.35 if i % 2 == 0 else 0.65)
        p.drawPolygon(QPolygonF([QPointF(x + math.cos(math.radians(a)) * r, cy + math.sin(math.radians(a)) * r)
                                 for a in range(0, 360, 60)]))


def b_pubg(p, w, h):                        # crate wood: planks, grain and nails
    _pen(p, 110, 0.8)
    for y in (h * 0.33, h * 0.66):
        p.drawLine(QPointF(0, y), QPointF(w, y))
    rnd = random.Random(15)
    for _ in range(5):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        p.drawLine(QPointF(x, y), QPointF(x + rnd.uniform(5, 12), y + rnd.uniform(-0.6, 0.6)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_a(210))
    for y in (h * 0.17, h * 0.5, h * 0.83):
        p.drawEllipse(QPointF(w - 3, y), 0.9, 0.9)


def b_dota(p, w, h):                        # a carved knot band (the Dota HUD gold trim)
    _pen(p, 170, 1.0)
    path = QPainterPath(QPointF(0, h * 0.5))
    for x in range(0, w + 1, 2):
        path.lineTo(x, h * 0.5 + math.sin(x / w * math.tau * 2) * h * 0.25)
    p.drawPath(path)
    path = QPainterPath(QPointF(0, h * 0.5))
    for x in range(0, w + 1, 2):
        path.lineTo(x, h * 0.5 - math.sin(x / w * math.tau * 2) * h * 0.25)
    p.drawPath(path)


def b_gta(p, w, h):                         # wanted-level star outlines
    _pen(p, 180, 1.0)
    for x in range(6, w, 12):
        p.drawPolygon(_star(x, h * 0.5, h * 0.3))


def b_minecraft(p, w, h):                   # the XP bar: dithered pixels getting denser to the right
    rnd = random.Random(19)
    p.setPen(Qt.PenStyle.NoPen)
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            if rnd.random() < 0.18 + 0.4 * (x / w):
                p.fillRect(QRectF(x, y, 2, 2), _a(rnd.choice((90, 150))))


def b_r3stive(p, w, h):                     # grill grate bars with grease drops
    for x in range(0, w, 6):
        p.fillRect(QRectF(x, 0, 2, h), _a(120))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_a(200))
    for x, y in ((w * 0.3, h * 0.7), (w * 0.8, h * 0.4)):
        p.drawEllipse(QPointF(x, y), 1.2, 1.6)


def b_scorpion(p, w, h):                    # snake / scorpion scales
    _pen(p, 150, 0.9)
    for row in range(3):
        y = h * (0.2 + row * 0.3)
        off = 3 if row % 2 else 0
        for x in range(-3 + off, w + 6, 6):
            p.drawArc(QRectF(x, y - 3, 6, 6), 180 * 16, 180 * 16)


BAR_TEX: Dict[str, Tuple[int, int, Callable]] = {
    "matrix": (60, 27, b_matrix), "thunder": (36, 24, b_thunder), "fire": (32, 26, b_fire), "Lava": (48, 24, b_lava),
    "aurora": (64, 24, b_aurora), "Cyberpunk": (64, 24, b_cyberpunk), "Synthwave": (16, 24, b_synthwave),
    "Toxic": (40, 24, b_toxic), "neon": (16, 24, b_neon),
    "football": (40, 24, b_football), "valorant": (18, 24, b_valorant), "cs": (12, 24, b_cs),
    "fortnite": (18, 24, b_fortnite), "pubg": (48, 24, b_pubg), "dota": (48, 24, b_dota), "gta": (24, 24, b_gta),
    "minecraft": (48, 24, b_minecraft), "r3stive": (12, 24, b_r3stive), "scorpion": (12, 24, b_scorpion),
}
_cache: Dict[str, QImage] = {}


def image(key: str) -> Optional[QImage]:
    spec = BAR_TEX.get(key)
    if spec is None:
        return None
    img = _cache.get(key)
    if img is None:
        w, h, fn = spec
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fn(p, w, h)
        p.end()
        _cache[key] = img
    return img
