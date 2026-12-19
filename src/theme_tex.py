"""A texture of its own inside the message box for every built-in theme.

Each colour / effect theme gets a small seamless tile drawn here with QPainter, in the theme's own colours
(starfield, ripples, leaves, honeycomb, flames, magma cracks, circuit board …); the game themes get detailed tiles
(GTA city print, Fortnite storm build grid, R3sTivE grill, Football pitch + goal net, Valorant tactical map, CS
sandstone with bullet holes, PUBG map grid over camo, Dota carved temple stone, Minecraft ores + grass block).
Event cards get a texture per kind (donate = banknote paper, gift = wrapping paper, sub = confetti, follow = star
stickers, raid = map + route, redeem = gem lattice, notice = newsprint), tinted by the theme.  The same picture goes to the OBS page as a PNG data URI,
so the app and OBS match.  Tiles are see-through so the message text stays easy to read.
"""

from __future__ import annotations

import base64
import math
import random
from typing import Callable, Dict, Optional, Tuple

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImage, QLinearGradient, QBrush, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


def _c(col, a: int) -> QColor:
    q = QColor(col)
    q.setAlpha(max(0, min(255, a)))
    return q


def _wrap(w, h):
    return [(dx, dy) for dx in (-w, 0, w) for dy in (-h, 0, h)]


def _leaf(cx, cy, s, ang) -> QPainterPath:
    p = QPainterPath(QPointF(-s, 0))
    p.quadTo(0, -s * 0.55, s, 0)
    p.quadTo(0, s * 0.55, -s, 0)
    from PyQt6.QtGui import QTransform
    t = QTransform()
    t.translate(cx, cy)
    t.rotate(ang)
    return t.map(p)


def _heart(cx, cy, s) -> QPainterPath:
    p = QPainterPath(QPointF(cx, cy + s * 0.9))
    p.cubicTo(cx - s * 1.4, cy - s * 0.1, cx - s * 0.6, cy - s * 1.1, cx, cy - s * 0.35)
    p.cubicTo(cx + s * 0.6, cy - s * 1.1, cx + s * 1.4, cy - s * 0.1, cx, cy + s * 0.9)
    return p


# ── colour themes ──
def t_midnight(p, w, h, c):                                    # starfield with a faint constellation
    rnd = random.Random(1)
    stars = [(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(0.5, 1.4), rnd.randint(50, 150)) for _ in range(22)]
    p.setPen(QPen(_c(c["user"], 34), 0.7))
    for a, b in ((0, 3), (3, 7), (7, 11), (11, 2)):
        p.drawLine(QPointF(stars[a][0], stars[a][1]), QPointF(stars[b][0], stars[b][1]))
    p.setPen(Qt.PenStyle.NoPen)
    for x, y, r, a in stars:
        for dx, dy in _wrap(w, h):
            p.setBrush(_c(c["text"], a))
            p.drawEllipse(QPointF(x + dx, y + dy), r, r)
    p.setPen(QPen(_c(c["user"], 120), 0.8))
    for x, y in ((stars[5][0], stars[5][1]), (stars[14][0], stars[14][1])):
        p.drawLine(QPointF(x - 3, y), QPointF(x + 3, y))
        p.drawLine(QPointF(x, y - 3), QPointF(x, y + 3))


def t_neon(p, w, h, c):                                         # glowing neon tubes with joints
    for wd, a in ((5, 14), (1.4, 70)):
        p.setPen(QPen(_c(c["border"], a), wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0, h * 0.3), QPointF(w * 0.4, h * 0.3))
        p.drawLine(QPointF(w * 0.4, h * 0.3), QPointF(w * 0.6, h * 0.7))
        p.drawLine(QPointF(w * 0.6, h * 0.7), QPointF(w, h * 0.7))
        p.drawLine(QPointF(w * 0.4, h * 0.3), QPointF(w * 0.4, 0))
        p.drawLine(QPointF(w * 0.6, h * 0.7), QPointF(w * 0.6, h))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(c["user"], 140))
    for x, y in ((w * 0.4, h * 0.3), (w * 0.6, h * 0.7)):
        p.drawEllipse(QPointF(x, y), 1.8, 1.8)


def t_ocean(p, w, h, c):                                        # layered ripples
    for k, (a, amp, ph) in enumerate(((60, 3.0, 0), (34, 2.2, 1.7), (48, 2.6, 3.1), (26, 1.8, 4.4))):
        y0 = h * (k + 0.5) / 4
        path = QPainterPath(QPointF(0, y0))
        for i in range(1, 33):
            x = w * i / 32
            path.lineTo(x, y0 + math.sin(x / w * math.tau * 2 + ph) * amp)
        p.setPen(QPen(_c(c["user"], a), 1.1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)


def t_forest(p, w, h, c):                                       # scattered leaves with a midrib
    rnd = random.Random(4)
    for _ in range(9):
        x, y, s, ang = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(4, 8), rnd.uniform(0, 180)
        for dx, dy in _wrap(w, h):
            lf = _leaf(x + dx, y + dy, s, ang)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(c["border"], 80))
            p.drawPath(lf)
            p.setPen(QPen(_c(c["user"], 60), 0.6))
            r = math.radians(ang)
            p.drawLine(QPointF(x + dx - math.cos(r) * s, y + dy - math.sin(r) * s),
                       QPointF(x + dx + math.cos(r) * s, y + dy + math.sin(r) * s))


def t_sunset(p, w, h, c):                                       # retro horizon stripes + a few birds
    for i, (y, th) in enumerate(((h * 0.18, 1.0), (h * 0.36, 1.6), (h * 0.56, 2.4), (h * 0.8, 3.4))):
        p.fillRect(QRectF(0, y, w, th), _c(c["user"], 34 + i * 6))
    p.setPen(QPen(_c(c["text"], 70), 0.8))
    for bx, by in ((w * 0.2, h * 0.28), (w * 0.27, h * 0.24), (w * 0.7, h * 0.46)):
        p.drawLine(QPointF(bx - 2.5, by - 1.2), QPointF(bx, by))
        p.drawLine(QPointF(bx, by), QPointF(bx + 2.5, by - 1.2))


def _flower(p, cx, cy, r, col, n=5):
    for i in range(n):
        a = i / n * math.tau
        p.drawEllipse(QPointF(cx + math.cos(a) * r, cy + math.sin(a) * r), r * 0.75, r * 0.75)
    p.setBrush(col)
    p.drawEllipse(QPointF(cx, cy), r * 0.45, r * 0.45)


def t_rose(p, w, h, c):                                         # small roses / petals
    rnd = random.Random(6)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(6):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(2.2, 3.6)
        for dx, dy in _wrap(w, h):
            p.setBrush(_c(c["border"], 70))
            _flower(p, x + dx, y + dy, r, _c(c["user"], 120))


def t_gold(p, w, h, c):                                         # art-deco fans
    p.setBrush(Qt.BrushStyle.NoBrush)
    for row in range(3):
        for col in range(3):
            cx = col * w / 2 + (w / 4 if row % 2 else 0)
            cy = row * h / 2
            for k, a in ((1.0, 70), (0.7, 45), (0.4, 30)):
                p.setPen(QPen(_c(c["user"], a), 0.9))
                r = w / 4 * k
                p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), 180 * 16, -180 * 16)


def t_light(p, w, h, c):                                        # notebook paper: ruled lines + fibres
    for y in range(6, h, 9):
        p.fillRect(QRectF(0, y, w, 0.8), QColor(70, 120, 210, 48))
    rnd = random.Random(8)
    p.setPen(QPen(QColor(0, 0, 0, 14), 0.6))
    for _ in range(14):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        p.drawLine(QPointF(x, y), QPointF(x + rnd.uniform(-4, 4), y + rnd.uniform(-1, 1)))


def t_glass(p, w, h, c):                                        # frosted glass: light streaks + frost specks
    for x0, wd, a in ((w * 0.1, 10, 22), (w * 0.45, 4, 30), (w * 0.62, 16, 14)):
        g = QLinearGradient(x0, 0, x0 + wd, 0)
        g.setColorAt(0, QColor(255, 255, 255, 0))
        g.setColorAt(0.5, QColor(255, 255, 255, a))
        g.setColorAt(1, QColor(255, 255, 255, 0))
        p.save()
        p.translate(0, 0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        for dx in (-w, 0, w):
            p.drawPolygon(QPolygonF([QPointF(x0 + dx, 0), QPointF(x0 + wd + dx, 0), QPointF(x0 + wd + dx - h * 0.4, h),
                                     QPointF(x0 + dx - h * 0.4, h)]))
        p.restore()
    rnd = random.Random(9)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(40):
        p.setBrush(QColor(255, 255, 255, rnd.randint(12, 40)))
        p.drawEllipse(QPointF(rnd.uniform(0, w), rnd.uniform(0, h)), 0.6, 0.6)


def t_pink(p, w, h, c):                                         # tiny hearts
    p.setPen(Qt.PenStyle.NoPen)
    for i, (x, y, s) in enumerate(((w * 0.25, h * 0.25, 3), (w * 0.75, h * 0.75, 3), (w * 0.75, h * 0.25, 2),
                                   (w * 0.25, h * 0.75, 2))):
        p.setBrush(_c(c["user"], 95 if s == 3 else 60))
        p.drawPath(_heart(x, y, s))


def t_bubblegum(p, w, h, c):                                    # bubbles with a highlight
    rnd = random.Random(11)
    for _ in range(9):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(2.5, 8)
        for dx, dy in _wrap(w, h):
            p.setPen(QPen(_c(c["border"], 70), 0.9))
            p.setBrush(_c(c["border"], 16))
            p.drawEllipse(QPointF(x + dx, y + dy), r, r)
            p.setPen(QPen(QColor(255, 255, 255, 110), 0.9))
            p.drawArc(QRectF(x + dx - r * 0.6, y + dy - r * 0.6, r * 1.2, r * 1.2), 100 * 16, 70 * 16)


def t_lavender(p, w, h, c):                                     # lavender sprigs
    rnd = random.Random(12)
    for _ in range(5):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        for dx, dy in _wrap(w, h):
            p.setPen(QPen(_c(c["text"], 40), 0.7))
            p.drawLine(QPointF(x + dx, y + dy + 9), QPointF(x + dx + 2, y + dy - 7))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(c["user"], 70))
            for k in range(6):
                yy = y + dy - 6 + k * 2.2
                p.drawEllipse(QPointF(x + dx + 2 - k * 0.25 + (1.1 if k % 2 else -1.1), yy), 1.1, 1.3)


def t_crimson(p, w, h, c):                                      # claw slashes
    rnd = random.Random(13)
    for _ in range(3):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        for dx, dy in _wrap(w, h):
            for k in range(3):
                p.setPen(QPen(_c(c["border"], 105 - k * 12), 1.8 - k * 0.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                ox = x + dx + k * 4
                p.drawLine(QPointF(ox, y + dy), QPointF(ox + 9, y + dy + 14))


def t_teal(p, w, h, c):                                         # honeycomb
    r = w / 6
    hh = r * math.sqrt(3)
    p.setPen(QPen(_c(c["user"], 46), 0.9))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for row in range(-1, int(h / hh) + 2):
        for col in range(-1, 5):
            cx = col * r * 3 + (r * 1.5 if row % 2 else 0)
            cy = row * hh / 2
            pts = [QPointF(cx + r * math.cos(a), cy + r * math.sin(a)) for a in (math.radians(60 * i) for i in range(7))]
            p.drawPolyline(QPolygonF(pts))


def t_aqua(p, w, h, c):                                         # water caustics
    rnd = random.Random(14)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for _ in range(8):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(6, 13)
        for dx, dy in _wrap(w, h):
            path = QPainterPath()
            for i in range(13):
                a = i / 12 * math.tau
                rr = r * (1 + 0.28 * math.sin(a * 3 + x))
                pt = QPointF(x + dx + math.cos(a) * rr, y + dy + math.sin(a) * rr * 0.7)
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            p.setPen(QPen(_c(c["user"], 40), 1.0))
            p.drawPath(path)


def t_lime(p, w, h, c):                                         # zig-zag chevrons
    for k, a in ((0, 50), (1, 28)):
        y0 = h * (0.3 + k * 0.45)
        pts = [QPointF(x * w / 8, y0 + (3.5 if x % 2 else -3.5)) for x in range(9)]
        p.setPen(QPen(_c(c["user"], a), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.MiterJoin))
        p.drawPolyline(QPolygonF(pts))


def t_mono(p, w, h, c):                                         # newspaper halftone (bigger dots to one corner)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(c["text"], 34))
    for yy in range(0, h, 6):
        for xx in range(0, w, 6):
            r = 0.4 + 1.6 * ((xx + yy) / (w + h))
            p.drawEllipse(QPointF(xx + 3 + (3 if (yy // 6) % 2 else 0), yy + 3), r, r)


def t_coral(p, w, h, c):                                        # branching coral
    rnd = random.Random(16)

    def branch(x, y, ang, ln, d):
        if d == 0 or ln < 2:
            return
        x2, y2 = x + math.cos(ang) * ln, y + math.sin(ang) * ln
        p.setPen(QPen(_c(c["border"], 30 + d * 10), d * 0.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x, y), QPointF(x2, y2))
        branch(x2, y2, ang - rnd.uniform(0.3, 0.7), ln * 0.72, d - 1)
        branch(x2, y2, ang + rnd.uniform(0.3, 0.7), ln * 0.72, d - 1)
    for bx in (w * 0.25, w * 0.75):
        branch(bx, h, -math.pi / 2, h * 0.28, 4)


# ── effect themes ──
def t_matrix(p, w, h, c):                                       # faint columns of glyphs
    f = QFont("Consolas")
    f.setPixelSize(9)
    p.setFont(f)
    rnd = random.Random(20)
    chars = "01ｱｲｳｴｵｶｷｸ7Z<>=+"
    for col in range(int(w / 10)):
        for row in range(int(h / 11)):
            a = rnd.choice((0, 0, 20, 34, 60))
            if a:
                p.setPen(_c(c["user"], a))
                p.drawText(QPointF(col * 10 + 1, row * 11 + 9), rnd.choice(chars))


def t_thunder(p, w, h, c):                                      # crackling lightning lines
    rnd = random.Random(21)
    for _ in range(3):
        x, y = rnd.uniform(0, w), 0
        pts = [QPointF(x, y)]
        while y < h:
            y += rnd.uniform(5, 10)
            x += rnd.uniform(-6, 6)
            pts.append(QPointF(x, y))
        for wd, a in ((3, 16), (0.9, 70)):
            p.setPen(QPen(_c(c["user"], a), wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            for dx in (-w, 0, w):
                p.drawPolyline(QPolygonF([QPointF(q.x() + dx, q.y()) for q in pts]))


def t_fire(p, w, h, c):                                         # rounded flame tongues licking up
    for i, (fx_, hk) in enumerate(((0.12, 0.75), (0.37, 0.95), (0.62, 0.65), (0.87, 0.85))):
        cx, hh = w * fx_, h * hk
        path = QPainterPath(QPointF(cx - 7, h))
        path.cubicTo(cx - 10, h - hh * 0.45, cx - 2, h - hh * 0.55, cx - 1, h - hh * 0.8)
        path.quadTo(cx + 1, h - hh, cx + 2, h - hh * 0.78)
        path.cubicTo(cx + 4, h - hh * 0.5, cx + 10, h - hh * 0.4, cx + 7, h)
        g = QLinearGradient(0, h, 0, h - hh)
        g.setColorAt(0, _c(c["border"], 80))
        g.setColorAt(0.6, _c(c["user"], 45))
        g.setColorAt(1, _c(c["user"], 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawPath(path)


def t_lava(p, w, h, c):                                         # cooled crust plates with glowing cracks
    rnd = random.Random(23)
    pts = [(rnd.uniform(0, w), rnd.uniform(0, h)) for _ in range(9)]
    for (x1, y1) in pts:
        near = sorted(pts, key=lambda q: (q[0] - x1) ** 2 + (q[1] - y1) ** 2)[1:3]
        for (x2, y2) in near:
            for dx, dy in _wrap(w, h):
                for wd, a in ((3.5, 18), (1.0, 90)):
                    p.setPen(QPen(_c(c["border"], a), wd))
                    p.drawLine(QPointF(x1 + dx, y1 + dy), QPointF((x1 + x2) / 2 + dx + rnd.uniform(-2, 2),
                                                                (y1 + y2) / 2 + dy + rnd.uniform(-2, 2)))


def t_aurora(p, w, h, c):                                       # soft vertical aurora curtains
    for i, hue in enumerate((0.42, 0.5, 0.72, 0.36)):
        x0 = w * (i + 0.3) / 4
        col = QColor.fromHsvF(hue, 0.7, 1.0)
        for k in range(9):                                     # thin lines that fade out sideways = soft edges
            a = int(46 * (1 - abs(k - 4) / 5))
            g = QLinearGradient(0, 0, 0, h)
            g.setColorAt(0, _c(col, 0))
            g.setColorAt(0.5, _c(col, a))
            g.setColorAt(1, _c(col, a // 6))
            p.fillRect(QRectF(x0 + k * 1.4 + math.sin(k + i) * 1.5, 0, 1.4, h), QBrush(g))


def t_cyberpunk(p, w, h, c):                                    # circuit board traces + pads + a glitch bar
    p.setPen(QPen(_c(c["user"], 52), 1.0))
    for (x1, y1, x2, y2, x3, y3) in ((0, 10, 20, 10, 28, 18), (28, 18, 64, 18, 64, 18), (10, 64, 10, 40, 22, 30),
                                     (40, 0, 40, 30, 52, 42), (52, 42, 52, 64, 52, 64)):
        p.drawPolyline(QPolygonF([QPointF(x1 * w / 64, y1 * h / 64), QPointF(x2 * w / 64, y2 * h / 64),
                                  QPointF(x3 * w / 64, y3 * h / 64)]))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(c["border"], 90))
    for x, y in ((28, 18), (22, 30), (52, 42), (20, 10)):
        p.drawRect(QRectF(x * w / 64 - 1.5, y * h / 64 - 1.5, 3, 3))
    p.fillRect(QRectF(w * 0.6, h * 0.78, w * 0.3, 1.6), _c(c["border"], 70))


def t_synthwave(p, w, h, c):                                    # neon grid getting denser downwards
    p.setPen(QPen(_c(c["border"], 50), 0.8))
    y, gap = 2.0, 3.0
    while y < h:
        p.drawLine(QPointF(0, y), QPointF(w, y))
        gap *= 1.3
        y += gap
    for x in range(0, w, 12):
        p.drawLine(QPointF(x + 0.5, 0), QPointF(x + 0.5, h))


def t_toxic(p, w, h, c):                                        # slime drips from the top + bubbles
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(c["user"], 42))
    for x, ln in ((w * 0.15, h * 0.35), (w * 0.42, h * 0.6), (w * 0.7, h * 0.25), (w * 0.88, h * 0.45)):
        path = QPainterPath(QPointF(x - 3, 0))
        path.lineTo(x - 2, ln)
        path.cubicTo(x - 3.5, ln + 4, x + 3.5, ln + 4, x + 2, ln)
        path.lineTo(x + 3, 0)
        p.drawPath(path)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(c["user"], 60), 0.8))
    for x, y, r in ((w * 0.3, h * 0.8, 2.5), (w * 0.55, h * 0.85, 1.6), (w * 0.8, h * 0.75, 2)):
        p.drawEllipse(QPointF(x, y), r, r)


# ── game tiles (fixed colours, registered into game_themes._TILE) ──
def g_gta_city(p, w, h):                                       # sun-faded city print: sun, skyline, palms
    p.setPen(Qt.PenStyle.NoPen)
    g = QLinearGradient(0, h * 0.2, 0, h * 0.7)
    g.setColorAt(0, QColor(255, 179, 71, 46))
    g.setColorAt(1, QColor(255, 95, 162, 30))
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(w * 0.7, h * 0.55), h * 0.3, h * 0.3)
    rnd = random.Random(30)
    x = 0.0
    while x < w:
        bw, bh = rnd.uniform(6, 14), rnd.uniform(h * 0.2, h * 0.6)
        p.fillRect(QRectF(x, h - bh, bw - 1, bh), QColor(255, 95, 162, 34))
        for wy in range(int(h - bh + 3), int(h - 2), 4):                 # windows
            for wx in range(int(x + 2), int(x + bw - 2), 3):
                if rnd.random() < 0.35:
                    p.fillRect(QRectF(wx, wy, 1, 1.2), QColor(45, 226, 230, 60))
        x += bw
    p.setPen(QPen(QColor(25, 8, 40, 60), 1.2))
    for px in (w * 0.18, w * 0.88):                                       # palms
        p.drawLine(QPointF(px, h), QPointF(px + 3, h * 0.45))
        for a in (-150, -110, -70, -30):
            r = math.radians(a)
            p.drawLine(QPointF(px + 3, h * 0.45), QPointF(px + 3 + math.cos(r) * 7, h * 0.45 + math.sin(r) * 4 + 3))


def g_fortnite_storm(p, w, h):                                 # build grid under a purple storm
    p.setPen(QPen(QColor(159, 210, 255, 34), 1))
    for x in range(0, w, 24):
        p.drawLine(QPointF(x + 0.5, 0), QPointF(x + 0.5, h))
    for y in range(0, h, 24):
        p.drawLine(QPointF(0, y + 0.5), QPointF(w, y + 0.5))
    p.setPen(QPen(QColor(159, 210, 255, 18), 1))
    for x in range(0, w, 24):
        p.drawLine(QPointF(x + 2, 22), QPointF(x + 22, 2))
    rnd = random.Random(31)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(6):                                                    # storm clouds
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(10, 22)
        for dx, dy in _wrap(w, h):
            g = QLinearGradient(x + dx, y + dy - r, x + dx, y + dy + r)
            g.setColorAt(0, QColor(180, 77, 255, 34))
            g.setColorAt(1, QColor(180, 77, 255, 0))
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(x + dx, y + dy), r, r * 0.6)
    p.setPen(QPen(QColor(220, 200, 255, 70), 1))                           # a little storm lightning
    p.drawPolyline(QPolygonF([QPointF(w * 0.6, h * 0.1), QPointF(w * 0.56, h * 0.3), QPointF(w * 0.62, h * 0.32),
                              QPointF(w * 0.57, h * 0.5)]))


def g_r3stive_grill(p, w, h):                                  # grill bars + little sausages with mustard
    p.setPen(QPen(QColor(0, 0, 0, 70), 2.2))
    for k in range(-4, 8):
        x = k * 12
        p.drawLine(QPointF(x, h), QPointF(x + h * 0.6, 0))
    rnd = random.Random(32)
    for _ in range(4):
        x, y, ang = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(-30, 30)
        for dx, dy in _wrap(w, h):
            p.save()
            p.translate(x + dx, y + dy)
            p.rotate(ang)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(196, 70, 40, 70))
            p.drawRoundedRect(QRectF(-8, -2.6, 16, 5.2), 2.6, 2.6)
            p.setPen(QPen(QColor(255, 210, 63, 120), 0.9))
            p.drawPolyline(QPolygonF([QPointF(-6 + i * 2, -0.8 if i % 2 else 0.8) for i in range(7)]))
            p.restore()


def _star(cx, cy, r, n=5, inner=0.45, rot=-90.0) -> QPolygonF:
    pts = []
    for i in range(n * 2):
        a = math.radians(rot + i * 180.0 / n)
        rr = r if i % 2 == 0 else r * inner
        pts.append(QPointF(cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return QPolygonF(pts)


def g_football_pitch(p, w, h):                                 # checker mowing, chalk lines + corner arc, grass
    for i in range(2):
        for j in range(2):
            if (i + j) % 2 == 0:
                p.fillRect(QRectF(i * w / 2, j * h / 2, w / 2, h / 2), QColor(255, 255, 255, 13))
            else:
                p.fillRect(QRectF(i * w / 2, j * h / 2, w / 2, h / 2), QColor(0, 0, 0, 14))
    rnd = random.Random(70)
    for _ in range(140):                                                  # grass blades
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        c = QColor(200, 255, 176, rnd.randint(10, 26)) if rnd.random() < 0.5 else QColor(4, 40, 10, rnd.randint(14, 30))
        p.setPen(QPen(c, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        a = rnd.uniform(-0.4, 0.4)
        p.drawLine(QPointF(x, y), QPointF(x + math.sin(a) * 4, y - math.cos(a) * 4))
    chalk = QPen(QColor(255, 255, 255, 46), 2.0)
    p.setPen(chalk)
    p.drawLine(QPointF(0, h * 0.72), QPointF(w, h * 0.72))                # touchline
    p.drawLine(QPointF(w * 0.62, h * 0.72), QPointF(w * 0.62, h))         # box edge
    p.setPen(QPen(QColor(255, 255, 255, 60), 1.2))                        # corner flag
    fx_, fy_ = w * 0.62, h * 0.72
    p.drawLine(QPointF(fx_, fy_), QPointF(fx_, fy_ - 14))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 220, 60, 70))
    p.drawPolygon(QPolygonF([QPointF(fx_, fy_ - 14), QPointF(fx_ + 8, fy_ - 11), QPointF(fx_, fy_ - 8)]))
    p.setBrush(QColor(255, 255, 255, 40))
    p.drawEllipse(QPointF(w * 0.25, h * 0.3), 1.6, 1.6)                   # penalty spot


def g_football_net(p, w, h):                                   # goal-net mesh on the name tab
    p.setPen(QPen(QColor(255, 255, 255, 40), 0.9))
    s = 8.0
    for row in range(-1, int(h / (s * 0.866)) + 2):
        y = row * s * 0.866
        off = (s / 2) if row % 2 else 0
        for col in range(-1, int(w / s) + 2):
            x = col * s + off
            p.drawLine(QPointF(x, y), QPointF(x + s / 2, y + s * 0.866))
            p.drawLine(QPointF(x, y), QPointF(x - s / 2, y + s * 0.866))


def g_valorant_tactical(p, w, h):                              # tactical map: shards, site letters, brackets, path
    rnd = random.Random(71)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(8):
        cx, cy, s, a0 = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(14, 40), rnd.uniform(0, 6.28)
        pts = [(cx + math.cos(a0 + i * 2.1) * s * rnd.uniform(0.5, 1), cy + math.sin(a0 + i * 2.1) * s * rnd.uniform(0.5, 1))
               for i in range(3)]
        p.setBrush(QColor(255, 70, 85, rnd.randint(10, 20)) if rnd.random() < 0.4 else QColor(236, 232, 225, rnd.randint(6, 12)))
        for dx, dy in _wrap(w, h):
            p.drawPolygon(QPolygonF([QPointF(x + dx, y + dy) for x, y in pts]))
    f = QFont("Bahnschrift")
    f.setPixelSize(30)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(236, 232, 225, 20))
    p.drawText(QPointF(w * 0.12, h * 0.42), "A")
    p.drawText(QPointF(w * 0.62, h * 0.9), "B")
    p.setPen(QPen(QColor(255, 70, 85, 50), 1.4))                          # corner brackets
    for x, y, sx, sy in ((w * 0.55, h * 0.12, 1, 1), (w * 0.9, h * 0.38, -1, -1)):
        p.drawPolyline(QPolygonF([QPointF(x, y + sy * 8), QPointF(x, y), QPointF(x + sx * 8, y)]))
    p.setPen(QPen(QColor(236, 232, 225, 26), 1.0, Qt.PenStyle.DashLine))  # rotate path
    p.drawPolyline(QPolygonF([QPointF(0, h * 0.6), QPointF(w * 0.35, h * 0.6), QPointF(w * 0.5, h * 0.45),
                              QPointF(w, h * 0.45)]))


def g_cs_bricks(p, w, h):                                      # sandstone bricks, dust and bullet holes
    rnd = random.Random(72)
    bw, bh = 32, 16
    for row in range(int(h / bh)):
        off = (bw / 2) if row % 2 else 0
        for col in range(-1, int(w / bw) + 1):
            x, y = col * bw + off, row * bh
            p.fillRect(QRectF(x + 1, y + 1, bw - 2, bh - 2), QColor(230, 200, 150, rnd.randint(6, 18)))
            p.fillRect(QRectF(x + 1, y + bh - 3, bw - 2, 2), QColor(0, 0, 0, 16))
    p.setPen(QPen(QColor(40, 28, 12, 50), 1))
    for row in range(int(h / bh) + 1):
        p.drawLine(QPointF(0, row * bh + 0.5), QPointF(w, row * bh + 0.5))
        off = (bw / 2) if row % 2 else 0
        for col in range(-1, int(w / bw) + 1):
            p.drawLine(QPointF(col * bw + off + 0.5, row * bh), QPointF(col * bw + off + 0.5, row * bh + bh))
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(70):
        p.setBrush(QColor(217, 195, 154, rnd.randint(14, 34)))
        r = rnd.uniform(0.4, 1.1)
        p.drawEllipse(QPointF(rnd.uniform(0, w), rnd.uniform(0, h)), r, r)
    for x, y in ((w * 0.3, h * 0.35), (w * 0.78, h * 0.7)):               # bullet holes
        p.setBrush(QColor(255, 235, 200, 40))
        p.drawEllipse(QPointF(x + 0.6, y + 0.6), 2.6, 2.6)
        p.setBrush(QColor(10, 6, 2, 120))
        p.drawEllipse(QPointF(x, y), 1.8, 1.8)
        p.setPen(QPen(QColor(10, 6, 2, 60), 0.7))
        for a in (20, 140, 250):
            r = math.radians(a)
            p.drawLine(QPointF(x + math.cos(r) * 2, y + math.sin(r) * 2), QPointF(x + math.cos(r) * 6, y + math.sin(r) * 5))
        p.setPen(Qt.PenStyle.NoPen)


def g_pubg_map(p, w, h):                                       # camo under a map grid + a dashed flight path
    import game_themes as gt
    gt._camo(p, w, h, random.Random(41), 14, 18, 30)
    p.setPen(QPen(QColor(240, 230, 200, 22), 1))
    for x in range(0, w, 50):
        p.drawLine(QPointF(x + 0.5, 0), QPointF(x + 0.5, h))
    for y in range(0, h, 50):
        p.drawLine(QPointF(0, y + 0.5), QPointF(w, y + 0.5))
    f = QFont("Consolas")
    f.setPixelSize(8)
    p.setFont(f)
    p.setPen(QColor(240, 230, 200, 40))
    for i, x in enumerate(range(0, w, 50)):
        p.drawText(QPointF(x + 3, 9), "ABC"[i % 3])
    p.setPen(QPen(QColor(242, 169, 0, 60), 1.4, Qt.PenStyle.DashLine))    # plane route
    p.drawLine(QPointF(0, h * 0.85), QPointF(w, h * 0.15))
    p.drawLine(QPointF(-w, h * 0.85 + h * 0.7), QPointF(0, h * 0.85))


def g_dota_temple(p, w, h):                                    # carved stone: slabs, cracks, moss, engraved runes
    import game_themes as gt
    rnd = random.Random(73)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(150):
        p.setBrush(QColor(255, 225, 180, rnd.randint(5, 14)) if rnd.random() < 0.5 else QColor(0, 0, 0, rnd.randint(12, 28)))
        r = rnd.uniform(0.5, 1.6)
        p.drawEllipse(QPointF(rnd.uniform(0, w), rnd.uniform(0, h)), r, r)
    p.setPen(QPen(QColor(0, 0, 0, 50), 1.2))                              # slab joints
    p.drawLine(QPointF(0, h * 0.5), QPointF(w, h * 0.5))
    p.drawLine(QPointF(w * 0.4, 0), QPointF(w * 0.4, h * 0.5))
    p.drawLine(QPointF(w * 0.8, h * 0.5), QPointF(w * 0.8, h))
    gt._cracks(p, w, h, rnd, 3, 40)
    for _ in range(5):                                                    # moss
        x, y = rnd.uniform(0, w), rnd.choice((h * 0.5, h, 0.0)) + rnd.uniform(-3, 3)
        for _ in range(9):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(110, 150, 60, rnd.randint(22, 44)))
            p.drawEllipse(QPointF(x + rnd.uniform(-8, 8), y + rnd.uniform(-3, 3)), rnd.uniform(1, 2.6), rnd.uniform(1, 2))
    f = QFont("Segoe UI Symbol")
    f.setPixelSize(14)
    p.setFont(f)
    for i, (x, y) in enumerate(((w * 0.1, h * 0.36), (w * 0.55, h * 0.3), (w * 0.2, h * 0.85), (w * 0.62, h * 0.86))):
        ch = "ᚠᚱᛟᛉ"[i]
        p.setPen(QColor(0, 0, 0, 60))
        p.drawText(QPointF(x + 0.8, y + 0.8), ch)
        p.setPen(QColor(255, 200, 120, 34))
        p.drawText(QPointF(x, y), ch)


def g_mc_ores(p, w, h):                                        # stone blocks (16 px) with ores, 2 px pixels
    rnd = random.Random(74)
    px = 2
    ores = {(0, 0): (60, 220, 230), (1, 1): (255, 205, 60), (2, 0): (230, 40, 40), (3, 1): (40, 40, 40)}
    for by in range(0, h, 16):
        for bx in range(0, w, 16):
            for yy in range(by, by + 16, px):
                for xx in range(bx, bx + 16, px):
                    r = rnd.random()
                    if r < 0.22:
                        p.fillRect(QRectF(xx, yy, px, px), QColor(255, 255, 255, 26))
                    elif r < 0.5:
                        p.fillRect(QRectF(xx, yy, px, px), QColor(0, 0, 0, 40))
            ore = ores.get(((bx // 16) % 4, (by // 16) % 2))
            if ore and rnd.random() < 0.8:
                ox, oy = bx + rnd.randrange(2, 10, 2), by + rnd.randrange(2, 10, 2)
                for dx, dy in ((0, 0), (2, 0), (0, 2), (4, 2), (2, 4), (4, 4)):
                    p.fillRect(QRectF(ox + dx, oy + dy, px, px), QColor(*ore, 120))
                    p.fillRect(QRectF(ox + dx, oy + dy, 1, 1), QColor(255, 255, 255, 60))
            p.fillRect(QRectF(bx, by + 15, 16, 1), QColor(0, 0, 0, 36))      # block edges
            p.fillRect(QRectF(bx + 15, by, 1, 16), QColor(0, 0, 0, 36))


def g_mc_grass(p, w, h):                                       # grass-block side on the name tab
    rnd = random.Random(75)
    px = 2
    for xx in range(0, w, px):
        top = 4 + rnd.choice((0, 0, 2, 2, 4))
        for yy in range(0, h, px):
            if yy < top:
                c = QColor(110, 190, 60, 120 if rnd.random() < 0.6 else 80)
            else:
                c = rnd.choice((QColor(130, 90, 50, 60), QColor(90, 60, 30, 80), QColor(60, 40, 20, 90), QColor(150, 110, 70, 40)))
            p.fillRect(QRectF(xx, yy, px, px), c)


# ── event cards: a different texture for every kind of event (tinted by the theme) ──
def k_donate(p, w, h, ink, acc):                               # banknote paper: fibres, folds, guilloche, serial
    rnd = random.Random(80)
    for _ in range(110):                                                  # paper fibres
        x, y, a = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(0, 6.28)
        p.setPen(QPen(_c(ink, rnd.randint(8, 20)), 0.6))
        p.drawLine(QPointF(x, y), QPointF(x + math.cos(a) * 4, y + math.sin(a) * 4))
    for x0 in (w * 0.33, w * 0.71):                                       # fold creases: a light and a dark edge
        p.setPen(QPen(_c(ink, 34), 1.0))
        p.drawLine(QPointF(x0, 0), QPointF(x0 + 6, h))
        p.setPen(QPen(QColor(0, 0, 0, 40), 1.0))
        p.drawLine(QPointF(x0 + 1.2, 0), QPointF(x0 + 7.2, h))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for k in range(4):                                                    # guilloche waves
        ph = k * 1.1
        p.setPen(QPen(_c(acc, 44) if k % 2 == 0 else _c(ink, 20), 0.8))
        pts = [QPointF(x, h * 0.55 + math.sin(x / w * 2 * math.tau + ph) * h * 0.22 + math.sin(x / w * 5 * math.tau) * 2)
               for x in range(0, w + 1, 2)]
        p.drawPolyline(QPolygonF(pts))
    f = QFont("Consolas")
    f.setPixelSize(8)
    p.setFont(f)
    p.setPen(_c(acc, 70))
    p.drawText(QPointF(w * 0.42, 9), "A 0482 51")                         # serial number
    f = QFont("Georgia")
    f.setPixelSize(int(h * 0.42))
    f.setBold(True)
    p.setFont(f)
    p.setPen(_c(ink, 26))
    p.drawText(QRectF(w * 0.06, 0, w * 0.3, h), Qt.AlignmentFlag.AlignVCenter, "¤")


def k_gift(p, w, h, ink, acc):                                 # wrapping paper: stripes, dots, little bows
    p.setPen(QPen(_c(acc, 34), 5))
    for k in range(-2, 4):
        p.drawLine(QPointF(k * w / 2, h), QPointF(k * w / 2 + h, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(ink, 26))
    for x, y in ((w * 0.25, h * 0.25), (w * 0.75, h * 0.75)):
        p.drawEllipse(QPointF(x, y), 1.6, 1.6)
    p.setPen(QPen(_c(ink, 44), 1.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for x, y in ((w * 0.75, h * 0.25), (w * 0.25, h * 0.75)):             # bow: two loops + tails
        p.drawEllipse(QPointF(x - 3, y), 3, 2)
        p.drawEllipse(QPointF(x + 3, y), 3, 2)
        p.drawLine(QPointF(x, y), QPointF(x - 2, y + 5))
        p.drawLine(QPointF(x, y), QPointF(x + 2, y + 5))


def k_sub(p, w, h, ink, acc):                                  # party confetti strips + streamers
    rnd = random.Random(82)
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(16):
        x, y, a = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(0, 180)
        c = _c(acc, rnd.randint(50, 80)) if i % 3 else _c(ink, rnd.randint(30, 50))
        for dx, dy in _wrap(w, h):
            p.save()
            p.translate(x + dx, y + dy)
            p.rotate(a)
            p.setBrush(c)
            p.drawRect(QRectF(-3, -1, 6, 2))
            p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(acc, 40), 1.0))
    for y0 in (h * 0.3, h * 0.78):                                        # curly streamers
        pts = [QPointF(x, y0 + math.sin(x / w * 3 * math.tau) * 4) for x in range(0, w + 1, 2)]
        p.drawPolyline(QPolygonF(pts))


def k_follow(p, w, h, ink, acc):                               # sticker sheet of outlined stars
    rnd = random.Random(83)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(7):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(3, 7)
        for dx, dy in _wrap(w, h):
            p.setPen(QPen(_c(acc, 60) if i % 2 == 0 else _c(ink, 30), 1.0))
            p.drawPolygon(_star(x + dx, y + dy, r, rot=-90 + i * 9))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(ink, 22))
    for _ in range(10):
        p.drawEllipse(QPointF(rnd.uniform(0, w), rnd.uniform(0, h)), 0.9, 0.9)


def k_raid(p, w, h, ink, acc):                                 # topographic map + a dashed raid route with arrows
    p.setBrush(Qt.BrushStyle.NoBrush)
    for k in range(6):                                                    # contour lines
        p.setPen(QPen(_c(ink, 18 if k % 3 else 30), 0.8))
        y0 = (k + 0.5) * h / 6
        pts = [QPointF(x, y0 + math.sin(x / w * math.tau + k * 1.3) * 5 + math.sin(x / w * 2 * math.tau + k) * 3)
               for x in range(0, w + 1, 2)]
        p.drawPolyline(QPolygonF(pts))
    p.setPen(QPen(_c(acc, 80), 1.4, Qt.PenStyle.DashLine))
    route = [QPointF(0, h * 0.75), QPointF(w * 0.3, h * 0.55), QPointF(w * 0.6, h * 0.62), QPointF(w, h * 0.35)]
    p.drawPolyline(QPolygonF(route))
    p.setPen(QPen(_c(acc, 90), 1.4))
    for a, b in ((route[1], route[0]), (route[3], route[2])):            # arrowheads along the route
        ang = math.atan2(a.y() - b.y(), a.x() - b.x())
        for s in (2.5, -2.5):
            p.drawLine(a, QPointF(a.x() - math.cos(ang + s / 5) * 6, a.y() - math.sin(ang + s / 5) * 6))
    p.setPen(QPen(_c(acc, 70), 1.2))                                      # an X on the target
    x, y = w * 0.6, h * 0.62
    p.drawLine(QPointF(x - 3, y - 3), QPointF(x + 3, y + 3))
    p.drawLine(QPointF(x - 3, y + 3), QPointF(x + 3, y - 3))


def k_redeem(p, w, h, ink, acc):                               # faceted gem lattice (channel points)
    p.setPen(QPen(_c(ink, 18), 0.8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(-1, 3):
        for j in range(-1, 3):
            cx, cy = i * w / 2 + (w / 4 if j % 2 else 0), j * h / 2
            gem = QPolygonF([QPointF(cx, cy - h / 4), QPointF(cx + w / 4, cy), QPointF(cx, cy + h / 4), QPointF(cx - w / 4, cy)])
            if (i + j) % 3 == 0:
                p.setBrush(_c(acc, 26))
            else:
                p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(gem)
            p.drawLine(QPointF(cx - w / 4, cy), QPointF(cx + w / 4, cy))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(ink, 50))
    p.drawPolygon(_star(w * 0.25, h * 0.25, 2.2, 4, 0.3))


def k_notice(p, w, h, ink, acc):                               # newsprint: headline bar + columns of text
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(ink, 26))
    p.drawRoundedRect(QRectF(4, 4, w * 0.55, 4), 2, 2)
    rnd = random.Random(86)
    col_w = (w - 12) / 2
    for c in range(2):
        x0 = 4 + c * (col_w + 4)
        for y in range(13, h - 2, 5):
            p.setBrush(_c(ink, 16))
            p.drawRoundedRect(QRectF(x0, y, col_w * rnd.uniform(0.6, 1.0), 2), 1, 1)
    p.setPen(QPen(_c(acc, 40), 0.8))
    p.drawLine(QPointF(w / 2, 12), QPointF(w / 2, h - 2))


KIND_TEX: Dict[str, Tuple[int, int, Callable]] = {
    "donate": (128, 56, k_donate), "gift": (40, 40, k_gift), "sub": (64, 56, k_sub), "follow": (60, 52, k_follow),
    "raid": (120, 56, k_raid), "redeem": (40, 28, k_redeem), "notice": (80, 56, k_notice),
}


TEX: Dict[str, Tuple[int, int, Callable]] = {
    "Midnight": (96, 96, t_midnight), "Neon": (64, 64, t_neon), "Ocean": (96, 48, t_ocean), "Forest": (96, 96, t_forest),
    "Sunset": (128, 48, t_sunset), "Rose": (80, 80, t_rose), "Gold": (48, 24, t_gold), "Light": (64, 54, t_light),
    "Glass": (96, 96, t_glass), "Pink": (40, 40, t_pink), "Bubblegum": (96, 96, t_bubblegum),
    "Lavender": (80, 80, t_lavender), "Crimson": (96, 96, t_crimson), "Teal": (60, 52, t_teal), "Aqua": (96, 96, t_aqua),
    "Lime": (48, 24, t_lime), "Mono": (48, 48, t_mono), "Coral": (96, 64, t_coral),
    "matrix": (60, 66, t_matrix), "thunder": (96, 96, t_thunder), "fire": (64, 48, t_fire), "Lava": (96, 96, t_lava),
    "aurora": (96, 64, t_aurora), "Cyberpunk": (64, 64, t_cyberpunk), "Synthwave": (48, 48, t_synthwave),
    "Toxic": (64, 48, t_toxic),
}
for _k in ("Matrix", "Thunder", "Fire", "Aurora"):
    TEX.setdefault(_k, TEX[_k.lower()])
TEX["neon"] = TEX["Cyberpunk"]
def _twice(fn):
    """Draw a tile twice (same seed → same marks): about double the strength, for tiles that read too faint."""
    def f(p, w, h, *a):
        fn(p, w, h, *a)
        fn(p, w, h, *a)
    return f


GAME_TILES = {("gta", "body"): (160, 64, g_gta_city), ("fortnite", "body"): (96, 96, g_fortnite_storm),
              ("r3stive", "body"): (96, 96, g_r3stive_grill),
              ("football", "body"): (96, 96, _twice(g_football_pitch)), ("football", "tab"): (48, 28, g_football_net),
              ("valorant", "body"): (120, 120, _twice(g_valorant_tactical)), ("cs", "body"): (96, 64, _twice(g_cs_bricks)),
              ("pubg", "body"): (150, 150, _twice(g_pubg_map)), ("dota", "body"): (96, 96, _twice(g_dota_temple)),
              ("minecraft", "body"): (128, 64, g_mc_ores), ("minecraft", "tab"): (32, 32, g_mc_grass)}

_cache: Dict[tuple, QImage] = {}


def _key(style) -> str:
    import theme_look
    return theme_look.key_of(style)


def image(style) -> Optional[QImage]:
    """The texture tile of the current colour / effect theme, or None (game / streamer / pack themes have their own)."""
    import packs
    fx = getattr(style, "theme_fx", "none") or "none"
    if packs.is_pack_fx(fx) or fx not in ("none", "neon", "matrix", "thunder", "fire", "aurora"):
        return None
    k = _key(style)
    spec = TEX.get(k)
    if spec is None:
        return None
    ck = (k, style.color_user, style.border_color, style.color_text)
    img = _cache.get(ck)
    if img is None:
        w, h, fn = spec
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fn(p, w, h, {"user": style.color_user, "border": style.border_color, "text": style.color_text})
        p.end()
        if len(_cache) > 40:
            _cache.clear()
        _cache[ck] = img
    return img


def game_image(fx: str, part: str = "body") -> Optional[QImage]:
    spec = GAME_TILES.get((fx, part))
    if spec is None:
        return None
    ck = ("game", fx, part)
    img = _cache.get(ck)
    if img is None:
        w, h, fn = spec
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fn(p, w, h)
        p.end()
        _cache[ck] = img
    return img


def data_uri(img: Optional[QImage], alpha: float = 1.0) -> str:
    """The picture as CSS url(); *alpha* < 1 makes it that much see-through ("Message opacity" on the OBS page)."""
    if img is None:
        return ""
    if alpha < 0.999:
        out = QImage(img.size(), QImage.Format.Format_ARGB32_Premultiplied)
        out.fill(Qt.GlobalColor.transparent)
        q = QPainter(out)
        q.setOpacity(max(0.0, alpha))
        q.drawImage(0, 0, img)
        q.end()
        img = out
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return "url('data:image/png;base64," + base64.b64encode(bytes(ba)).decode("ascii") + "')"


def css_for(style, alpha: float = 1.0) -> str:
    """The message-box tile for the OBS page (colour / effect themes, plus the game tiles in GAME_TILES)."""
    img = image(style)
    if img is None:
        img = game_image(getattr(style, "theme_fx", ""))
    return data_uri(img, alpha)


def css_tab_for(style, alpha: float = 1.0) -> str:
    """The name-tab tile for the OBS page when the game has its own (Football net, Minecraft grass); else ""."""
    if image(style) is not None:
        return ""
    return data_uri(game_image(getattr(style, "theme_fx", ""), "tab"), alpha)


def kind_image(kind: str, ink: str, acc: str) -> Optional[QImage]:
    """The event card's own texture for one kind of event (donate = banknote paper, gift = wrapping paper,
    sub = confetti, follow = star stickers, raid = map + route, redeem = gem lattice, notice = newsprint),
    tinted with the theme's text colour and the kind's colour."""
    spec = KIND_TEX.get(kind) or KIND_TEX["notice"]
    ck = ("kind", kind, ink, acc)
    img = _cache.get(ck)
    if img is None:
        w, h, fn = spec
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        import pack_render as pr                  # reads CSS #rrggbbaa right
        ic, ac = pr._c(ink), pr._c(acc)
        ic.setAlpha(255)
        ac.setAlpha(255)
        _twice(fn)(p, w, h, ic, ac)
        p.end()
        if len(_cache) > 80:
            _cache.clear()
        _cache[ck] = img
    return img


def kind_css(spec: dict) -> Dict[str, str]:
    """{kind: data URI} of the event card textures for the OBS page (same tiles as the app)."""
    import theme_look
    from events import KINDS
    ink = spec.get("text") or "#ffffff"
    return {k: data_uri(kind_image(k, ink, theme_look.kind_color(spec, k, col))) for k, (_i, _l, col) in KINDS.items()}


# ── chat games' box (poll / raffle): a tile per theme, drawn white – game_look tints it to the card's ink ──
def _gw(p, a, w=1.0):
    p.setPen(QPen(QColor(255, 255, 255, a), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)


def _gf(p, a):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, a))


def _poly(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


# styled colour themes
def gb_midnight(p, w, h):                          # crescent moons and four-point stars
    for cx, cy, r in ((w * 0.25, h * 0.3, 6), (w * 0.75, h * 0.75, 4.5)):
        moon = QPainterPath()
        moon.addEllipse(QPointF(cx, cy), r, r)
        cut = QPainterPath()
        cut.addEllipse(QPointF(cx + r * 0.45, cy - r * 0.3), r * 0.85, r * 0.85)
        p.fillPath(moon.subtracted(cut), QColor(255, 255, 255, 170))
    _gf(p, 200)
    for x, y, s in ((w * 0.7, h * 0.22, 3), (w * 0.15, h * 0.78, 2.2), (w * 0.45, h * 0.55, 1.6)):
        p.drawPolygon(_poly((x, y - s), (x + s * 0.25, y - s * 0.25), (x + s, y), (x + s * 0.25, y + s * 0.25), (x, y + s),
                            (x - s * 0.25, y + s * 0.25), (x - s, y), (x - s * 0.25, y - s * 0.25)))


def gb_neon(p, w, h):                              # neon sign arrows and brackets
    _gw(p, 190, 1.6)
    p.drawPolyline(_poly((w * 0.1, h * 0.3), (w * 0.35, h * 0.3), (w * 0.3, h * 0.2)))
    p.drawLine(QPointF(w * 0.35, h * 0.3), QPointF(w * 0.3, h * 0.4))
    p.drawPolyline(_poly((w * 0.7, h * 0.55), (w * 0.6, h * 0.55), (w * 0.6, h * 0.85), (w * 0.7, h * 0.85)))
    p.drawPolyline(_poly((w * 0.8, h * 0.55), (w * 0.9, h * 0.55), (w * 0.9, h * 0.85), (w * 0.8, h * 0.85)))


def gb_ocean(p, w, h):                             # little fish swimming
    _gw(p, 170, 1.1)
    for x, y, s in ((w * 0.25, h * 0.3, 7), (w * 0.7, h * 0.7, 5)):
        body = QPainterPath(QPointF(x - s, y))
        body.quadTo(x, y - s * 0.7, x + s, y)
        body.quadTo(x, y + s * 0.7, x - s, y)
        p.drawPath(body)
        p.drawPolygon(_poly((x - s, y), (x - s * 1.6, y - s * 0.5), (x - s * 1.6, y + s * 0.5)))


def gb_forest(p, w, h):                            # pine tree outlines
    _gw(p, 170, 1.1)
    for x, y, s in ((w * 0.25, h * 0.75, 12), (w * 0.72, h * 0.45, 9)):
        p.drawPolyline(_poly((x - s * 0.6, y), (x, y - s * 1.4), (x + s * 0.6, y), (x - s * 0.6, y)))
        p.drawPolyline(_poly((x - s * 0.45, y - s * 0.55), (x, y - s * 1.6), (x + s * 0.45, y - s * 0.55)))
        p.drawLine(QPointF(x, y), QPointF(x, y + s * 0.3))


def gb_sunset(p, w, h):                            # mountain ridge lines layered
    for k, a in ((0.55, 170), (0.8, 110)):
        _gw(p, a, 1.2)
        pts = [(0, h * k)]
        for i in range(1, 7):
            pts.append((w * i / 6, h * k - (8 if i % 2 else 2) * (1.2 - k)))
        p.drawPolyline(_poly(*pts))


def gb_rose(p, w, h):                              # a thorny vine across
    _gw(p, 170, 1.1)
    path = QPainterPath(QPointF(0, h * 0.5))
    path.cubicTo(w * 0.3, h * 0.2, w * 0.6, h * 0.8, w, h * 0.5)
    p.drawPath(path)
    for x, y, d in ((w * 0.22, h * 0.36, -1), (w * 0.5, h * 0.52, 1), (w * 0.78, h * 0.6, -1)):
        p.drawLine(QPointF(x, y), QPointF(x + 3, y + 5 * d))


def gb_gold(p, w, h):                              # argyle diamonds
    _gw(p, 150, 1.0)
    p.drawPolygon(_poly((w / 2, 0), (w, h / 2), (w / 2, h), (0, h / 2)))
    _gw(p, 80, 0.7)
    p.drawLine(QPointF(0, 0), QPointF(w, h))
    p.drawLine(QPointF(w, 0), QPointF(0, h))


def gb_light(p, w, h):                             # graph paper
    _gw(p, 70, 0.6)
    for k in range(0, int(w), 8):
        p.drawLine(QPointF(k + 0.5, 0), QPointF(k + 0.5, h))
    for k in range(0, int(h), 8):
        p.drawLine(QPointF(0, k + 0.5), QPointF(w, k + 0.5))
    _gw(p, 150, 0.9)
    p.drawLine(QPointF(0, 0.5), QPointF(w, 0.5))
    p.drawLine(QPointF(0.5, 0), QPointF(0.5, h))


def gb_glass(p, w, h):                             # bevelled panes with a shine
    _gw(p, 60, 0.8)
    p.drawRect(QRectF(3, 3, w - 6, h - 6))
    _gw(p, 140, 1.4)
    p.drawLine(QPointF(w * 0.12, h * 0.45), QPointF(w * 0.3, h * 0.2))
    p.drawLine(QPointF(w * 0.2, h * 0.55), QPointF(w * 0.38, h * 0.3))


def gb_pink(p, w, h):                              # ribbon bows
    _gw(p, 170, 1.1)
    for x, y, s in ((w * 0.3, h * 0.35, 6), (w * 0.72, h * 0.72, 4.5)):
        p.drawPolygon(_poly((x, y), (x - s, y - s * 0.6), (x - s, y + s * 0.6)))
        p.drawPolygon(_poly((x, y), (x + s, y - s * 0.6), (x + s, y + s * 0.6)))
        p.drawLine(QPointF(x, y), QPointF(x - s * 0.5, y + s))
        p.drawLine(QPointF(x, y), QPointF(x + s * 0.5, y + s))


def gb_bubblegum(p, w, h):                         # candy sprinkles
    rnd = random.Random(201)
    for _ in range(7):
        x, y, a = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(0, 180)
        _gw(p, rnd.choice((130, 190)), 2.0)
        dx, dy = math.cos(math.radians(a)) * 2.5, math.sin(math.radians(a)) * 2.5
        p.drawLine(QPointF(x - dx, y - dy), QPointF(x + dx, y + dy))


def gb_lavender(p, w, h):                          # butterflies
    _gw(p, 170, 1.0)
    for x, y, s in ((w * 0.3, h * 0.35, 6), (w * 0.74, h * 0.7, 4.5)):
        for d in (-1, 1):
            wing = QPainterPath(QPointF(x, y))
            wing.cubicTo(x + d * s * 1.4, y - s * 1.2, x + d * s * 1.6, y + s * 0.2, x, y)
            wing.cubicTo(x + d * s * 1.2, y + s * 0.4, x + d * s * 0.9, y + s * 1.2, x, y + s * 0.3)
            p.drawPath(wing)


def gb_crimson(p, w, h):                           # tribal spikes along the bottom
    _gw(p, 150, 1.2)                               # a short band of spikes, then room
    pts = []
    for i in range(7):
        x = w * i / 6
        pts += [(x, h), (x + w / 12, h - 8)]
    p.drawPolyline(_poly(*pts[:-1], (w, h)))


def gb_teal(p, w, h):                              # seigaiha wave scales
    _gw(p, 150, 1.0)
    for cx, cy in ((0, h), (w / 2, h), (w, h)):        # one row of wave scales along the bottom of each tile
        for r in (w / 4, w / 6, w / 12):
            p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), 0, 180 * 16)


def gb_aqua(p, w, h):                              # falling droplets
    _gf(p, 170)
    for x, y, s in ((w * 0.25, h * 0.3, 5), (w * 0.7, h * 0.65, 4), (w * 0.5, h * 0.9, 3)):
        d = QPainterPath(QPointF(x, y - s))
        d.cubicTo(x + s * 0.7, y, x + s * 0.6, y + s * 0.8, x, y + s * 0.8)
        d.cubicTo(x - s * 0.6, y + s * 0.8, x - s * 0.7, y, x, y - s)
        p.drawPath(d)


def gb_lime(p, w, h):                              # a grid of small plus signs
    _gw(p, 160, 1.4)
    for x, y in ((w * 0.25, h * 0.25), (w * 0.75, h * 0.75)):
        p.drawLine(QPointF(x - 3, y), QPointF(x + 3, y))
        p.drawLine(QPointF(x, y - 3), QPointF(x, y + 3))


def gb_mono(p, w, h):                              # piano keys
    kw, kh = 9.0, 18.0                             # a small keyboard: 8 white keys + black keys, then room
    _gw(p, 70, 0.7)
    for i in range(9):
        p.drawLine(QPointF(4 + i * kw, 4), QPointF(4 + i * kw, 4 + kh))
    p.drawLine(QPointF(4, 4 + kh), QPointF(4 + 8 * kw, 4 + kh))
    _gf(p, 120)
    for i in (1, 2, 4, 5, 6):
        p.drawRect(QRectF(4 + i * kw - 2.5, 4, 5, kh * 0.6))


def gb_coral(p, w, h):                             # sea shells
    _gw(p, 170, 1.0)
    for x, y, s in ((w * 0.3, h * 0.4, 8), (w * 0.72, h * 0.78, 6)):
        p.drawPolyline(_poly((x - s, y + s * 0.5), (x, y - s * 0.6), (x + s, y + s * 0.5)))
        p.drawArc(QRectF(x - s, y - s * 0.2, 2 * s, s * 1.4), 180 * 16, 180 * 16)
        for k in (-0.5, 0, 0.5):
            p.drawLine(QPointF(x, y - s * 0.6), QPointF(x + k * s * 1.4, y + s * 1.1))


# effect themes
def gb_matrix(p, w, h):                            # a terminal: prompt lines with a cursor
    f = QFont("Consolas")
    f.setPixelSize(9)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(255, 255, 255, 170))
    p.drawText(QPointF(3, h * 0.35), "> vote_")
    p.setPen(QColor(255, 255, 255, 100))
    p.drawText(QPointF(3, h * 0.8), "> 0x1F")


def gb_thunder(p, w, h):                           # a storm cloud with rain dashes
    _gf(p, 120)
    for cx, cy, r in ((w * 0.3, h * 0.3, 6), (w * 0.42, h * 0.24, 7), (w * 0.55, h * 0.3, 5.5)):
        p.drawEllipse(QPointF(cx, cy), r, r * 0.8)
    _gw(p, 160, 1.0)
    for x in (w * 0.3, w * 0.42, w * 0.54):
        p.drawLine(QPointF(x, h * 0.48), QPointF(x - 2, h * 0.62))
    _gw(p, 200, 1.3)
    p.drawPolyline(_poly((w * 0.8, h * 0.55), (w * 0.75, h * 0.72), (w * 0.82, h * 0.72), (w * 0.77, h * 0.9)))


def gb_fire(p, w, h):                              # heat shimmer lines and sparks
    _gw(p, 120, 1.0)
    for k in (0.3, 0.7):
        path = QPainterPath(QPointF(w * k, h))
        path.cubicTo(w * k - 6, h * 0.66, w * k + 6, h * 0.33, w * k, 0)
        p.drawPath(path)
    _gf(p, 200)
    for x, y in ((w * 0.5, h * 0.3), (w * 0.15, h * 0.6), (w * 0.85, h * 0.2)):
        p.drawEllipse(QPointF(x, y), 1.2, 1.2)


def gb_lava(p, w, h):                              # volcanic pebbles
    rnd = random.Random(205)
    _gw(p, 150, 1.0)
    for _ in range(4):
        x, y, s = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(3, 6)
        p.drawPolygon(_poly(*[(x + math.cos(a) * s * rnd.uniform(0.7, 1), y + math.sin(a) * s * rnd.uniform(0.6, 1))
                              for a in (0, 1.2, 2.3, 3.4, 4.6, 5.6)]))


def gb_aurora(p, w, h):                            # mountain silhouette under stars
    _gw(p, 140, 1.1)
    p.drawPolyline(_poly((0, h * 0.85), (w * 0.25, h * 0.55), (w * 0.4, h * 0.7), (w * 0.6, h * 0.45), (w * 0.8, h * 0.68),
                         (w, h * 0.6)))
    _gf(p, 190)
    for x, y in ((w * 0.2, h * 0.2), (w * 0.55, h * 0.15), (w * 0.85, h * 0.3)):
        p.drawEllipse(QPointF(x, y), 0.9, 0.9)


def gb_cyberpunk(p, w, h):                         # HUD corners and a crosshair
    _gw(p, 170, 1.2)
    s = 6
    for x, y, dx, dy in ((3, 3, 1, 1), (w - 3, 3, -1, 1), (3, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
        p.drawPolyline(_poly((x, y + dy * s), (x, y), (x + dx * s, y)))
    p.drawLine(QPointF(w / 2 - 4, h / 2), QPointF(w / 2 + 4, h / 2))
    p.drawLine(QPointF(w / 2, h / 2 - 4), QPointF(w / 2, h / 2 + 4))


def gb_synthwave(p, w, h):                         # VHS tracking lines and a triangle
    for y, a in ((h * 0.2, 90), (h * 0.24, 50), (h * 0.8, 70)):
        p.fillRect(QRectF(0, y, w, 1.2), QColor(255, 255, 255, a))
    _gw(p, 170, 1.2)
    p.drawPolygon(_poly((w * 0.5, h * 0.35), (w * 0.62, h * 0.62), (w * 0.38, h * 0.62)))


def gb_toxic(p, w, h):                             # slime splats
    _gf(p, 150)
    for x, y, s in ((w * 0.3, h * 0.35, 5), (w * 0.72, h * 0.72, 4)):
        p.drawEllipse(QPointF(x, y), s, s * 0.8)
        for a in (0.4, 1.9, 3.3, 5.0):
            p.drawEllipse(QPointF(x + math.cos(a) * s * 1.5, y + math.sin(a) * s * 1.3), s * 0.25, s * 0.25)


def gb_neonfx(p, w, h):                            # a neon tube grid
    _gw(p, 130, 1.2)
    p.drawRoundedRect(QRectF(4, 4, w - 8, h - 8), 6, 6)


# game themes
def gb_football(p, w, h):                          # a tactics board: X, O and a run arrow
    _gw(p, 170, 1.3)
    x, y = w * 0.25, h * 0.3
    p.drawLine(QPointF(x - 3, y - 3), QPointF(x + 3, y + 3))
    p.drawLine(QPointF(x - 3, y + 3), QPointF(x + 3, y - 3))
    p.drawEllipse(QPointF(w * 0.72, h * 0.68), 3.5, 3.5)
    _gw(p, 130, 1.0)
    path = QPainterPath(QPointF(w * 0.3, h * 0.4))
    path.quadTo(w * 0.35, h * 0.75, w * 0.62, h * 0.7)
    p.drawPath(path)
    p.drawPolyline(_poly((w * 0.58, h * 0.64), (w * 0.62, h * 0.7), (w * 0.57, h * 0.75)))


def gb_valorant(p, w, h):                          # a site outline with an angular marker
    _gw(p, 150, 1.1)
    p.drawPolyline(_poly((w * 0.1, h * 0.2), (w * 0.55, h * 0.2), (w * 0.55, h * 0.45), (w * 0.8, h * 0.45), (w * 0.8, h * 0.85)))
    _gf(p, 180)
    p.drawPolygon(_poly((w * 0.3, h * 0.55), (w * 0.38, h * 0.68), (w * 0.22, h * 0.68)))


def gb_cs(p, w, h):                                # a radar: grid and blips
    _gw(p, 100, 0.7)
    for k in (0.33, 0.66):
        p.drawLine(QPointF(w * k, 0), QPointF(w * k, h))
        p.drawLine(QPointF(0, h * k), QPointF(w, h * k))
    _gf(p, 200)
    for x, y in ((w * 0.2, h * 0.55), (w * 0.75, h * 0.25)):
        p.drawEllipse(QPointF(x, y), 1.6, 1.6)


def gb_fortnite(p, w, h):                          # build pieces: a wall and a ramp
    _gw(p, 160, 1.2)
    x, y = w * 0.15, h * 0.2
    p.drawRect(QRectF(x, y, 22, 18))
    p.drawLine(QPointF(x, y), QPointF(x + 22, y + 18))
    x, y = w * 0.65, h * 0.85
    p.drawPolygon(_poly((x, y), (x + 24, y), (x + 24, y - 18)))


def gb_pubg(p, w, h):                              # map squares with a drop marker
    _gw(p, 100, 0.7)
    p.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))
    _gw(p, 180, 1.2)
    x, y = w * 0.65, h * 0.4
    p.drawLine(QPointF(x - 4, y - 4), QPointF(x + 4, y + 4))
    p.drawLine(QPointF(x - 4, y + 4), QPointF(x + 4, y - 4))


def gb_dota(p, w, h):                              # the lanes: a diagonal mid lane with tower dots
    _gw(p, 120, 1.0)
    p.drawLine(QPointF(0, h), QPointF(w, 0))
    p.drawPolyline(_poly((0, h * 0.7), (0, 0), (w * 0.3, 0)))
    _gf(p, 190)
    for k in (0.3, 0.6):
        p.drawRect(QRectF(w * k - 1.5, h * (1 - k) - 1.5, 3, 3))


def gb_gta(p, w, h):                               # a city map: streets and a pin
    _gw(p, 100, 1.0)
    for k in (0.3, 0.75):
        p.drawLine(QPointF(w * k, 0), QPointF(w * k, h))
    p.drawLine(QPointF(0, h * 0.55), QPointF(w, h * 0.55))
    _gf(p, 190)
    x, y = w * 0.55, h * 0.3
    pin = QPainterPath(QPointF(x, y + 6))
    pin.cubicTo(x - 5, y, x - 3, y - 5, x, y - 5)
    pin.cubicTo(x + 3, y - 5, x + 5, y, x, y + 6)
    p.drawPath(pin)


def gb_minecraft(p, w, h):                         # a crafting grid, 3 × 3
    _gw(p, 130, 1.0)
    s = 9.0
    x0, y0 = w * 0.6, h * 0.25
    for i in range(4):
        p.drawLine(QPointF(x0 + i * s, y0), QPointF(x0 + i * s, y0 + 3 * s))
        p.drawLine(QPointF(x0, y0 + i * s), QPointF(x0 + 3 * s, y0 + i * s))
    p.fillRect(QRectF(x0 + s + 2, y0 + s + 2, s - 4, s - 4), QColor(255, 255, 255, 170))


def gb_r3stive(p, w, h):                           # a menu board: dotted price lines
    _gw(p, 120, 1.0)
    for y in (h * 0.3, h * 0.55, h * 0.8):
        p.drawLine(QPointF(w * 0.08, y), QPointF(w * 0.6, y))
        for x in range(int(w * 0.62), int(w * 0.85), 3):
            p.drawPoint(QPointF(x, y))
    _gf(p, 170)
    for y in (h * 0.3, h * 0.55, h * 0.8):
        p.drawEllipse(QPointF(w * 0.9, y), 1.6, 1.6)


def gb_scorpion(p, w, h):                          # sand dunes and a curled tail
    _gw(p, 120, 1.0)
    for k in (0.7, 0.9):
        path = QPainterPath(QPointF(0, h * k))
        path.cubicTo(w * 0.3, h * (k - 0.15), w * 0.6, h * (k + 0.05), w, h * (k - 0.1))
        p.drawPath(path)
    _gw(p, 170, 1.3)
    path = QPainterPath(QPointF(w * 0.6, h * 0.55))
    path.cubicTo(w * 0.7, h * 0.2, w * 0.9, h * 0.25, w * 0.82, h * 0.4)
    p.drawPath(path)
    p.drawPolyline(_poly((w * 0.8, h * 0.36), (w * 0.82, h * 0.4), (w * 0.86, h * 0.38)))


GAMEBOX_TILES: Dict[str, Tuple[int, int, Callable]] = {         # big tiles: each motif stands alone, not a wallpaper
    "Midnight": (150, 72, gb_midnight), "Neon": (160, 72, gb_neon), "Ocean": (150, 72, gb_ocean),
    "Forest": (150, 72, gb_forest), "Sunset": (192, 64, gb_sunset), "Rose": (160, 56, gb_rose), "Gold": (40, 40, gb_gold),
    "Light": (48, 48, gb_light), "Glass": (110, 72, gb_glass), "Pink": (150, 72, gb_pink),
    "Bubblegum": (120, 72, gb_bubblegum), "Lavender": (150, 72, gb_lavender), "Crimson": (150, 64, gb_crimson),
    "Teal": (72, 72, gb_teal), "Aqua": (130, 72, gb_aqua), "Lime": (72, 56, gb_lime), "Mono": (150, 64, gb_mono),
    "Coral": (150, 72, gb_coral),
    "matrix": (160, 56, gb_matrix), "thunder": (180, 72, gb_thunder), "fire": (96, 64, gb_fire), "Lava": (130, 72, gb_lava),
    "aurora": (192, 64, gb_aurora), "Cyberpunk": (130, 72, gb_cyberpunk), "Synthwave": (140, 72, gb_synthwave),
    "Toxic": (150, 72, gb_toxic), "neon": (96, 72, gb_neonfx),
    "football": (170, 72, gb_football), "valorant": (170, 72, gb_valorant), "cs": (96, 72, gb_cs),
    "fortnite": (160, 72, gb_fortnite), "pubg": (140, 96, gb_pubg), "dota": (130, 72, gb_dota), "gta": (150, 80, gb_gta),
    "minecraft": (170, 72, gb_minecraft), "r3stive": (200, 64, gb_r3stive), "scorpion": (200, 72, gb_scorpion),
}


def gamebox_image(style) -> Optional[QImage]:
    """The texture of the chat games' box (poll / raffle) for the current built-in theme, or None (simple colour
    themes stay plain, packs use their theme.games texture).  White marks – game_look tints them to the card's ink."""
    import packs
    import theme_look
    if packs.is_pack_fx(getattr(style, "theme_fx", "none") or "none"):
        return None
    key = theme_look.key_of(style)
    spec = GAMEBOX_TILES.get(key)
    if spec is None:
        return None
    ck = ("gamebox", key)
    img = _cache.get(ck)
    if img is None:
        w, h, fn = spec
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fn(p, w, h)
        p.end()
        _cache[ck] = img
    return img
