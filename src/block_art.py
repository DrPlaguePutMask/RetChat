"""Little animated characters beside the on-screen countdown (countdown.py): what is blocked, and how it feels about it.

* keyboard – chains and a padlock slam onto it, it shakes and mashes its keys, the lock pops open at the end
* mouse    – a cage drops over it, it rattles the bars, the cage flies up at the end
* key      – the blocked keys themselves, with their letters, held by one padlock
* power    – a PC that gets sleepier and sleepier until it shuts down

Everything is drawn (no pictures), in the theme's two bar colours.  A character lives in a box of W × H units around
(0, 0); ``paint`` scales it into the given rectangle.  Only time decides what it does, so it can be tested anywhere."""

from __future__ import annotations

import math
from typing import List, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen

W, H = 132.0, 124.0             # the box a character is drawn in
MORE = 78.0                     # so much wider with the theme's own character left of it (block_help.py)
OUT, OUT_HELP = 1.15, 1.9       # seconds the happy (or sleepy) end takes after the countdown is over
SLAM = 0.50                     # when the lock / the cage lands
LINE, STEEL, GOLD = QColor("#1b1d2a"), QColor("#c3cad9"), QColor("#ffc83d")
FLOOR = 46.0


# ── time ──────────────────────────────────────────────────────────────────────
def seg(t: float, a: float, b: float) -> float:
    """0…1 while t goes from a to b."""
    return min(1.0, max(0.0, (t - a) / (b - a)))


def back(x: float) -> float:
    """Comes in a little too far and settles."""
    x -= 1
    return 1 + 2.7 * x ** 3 + 1.7 * x ** 2


def fall(x: float) -> float:
    """0…1 like something heavy that lands with one small hop."""
    return (x / 0.7) ** 2 if x < 0.7 else 1 - 0.16 * math.sin(math.pi * (x - 0.7) / 0.3)


def struggle(t: float, left: float) -> float:
    """How hard it tries to get free, 0…1: now and then, and without a break in the last three seconds."""
    if t < SLAM + 0.5:
        return 0.0
    c = (t - SLAM - 0.5) % 2.7
    now_and_then = math.sin(math.pi * c / 1.1) if c < 1.1 else 0.0
    return max(now_and_then, 0.45 + 0.45 * (1 - left / 3) if left < 3 else 0.0)


# ── small parts ───────────────────────────────────────────────────────────────
def _mix(a: QColor, b: QColor, x: float) -> QColor:
    return QColor.fromRgbF(*(max(0.0, min(1.0, u + (v - u) * x)) for u, v in zip(a.getRgbF()[:3], b.getRgbF()[:3])))


def _pen(col: QColor = LINE, w: float = 2.4) -> QPen:
    return QPen(col, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _shadow(p: QPainter, w: float, lift: float = 0.0):
    p.setPen(Qt.PenStyle.NoPen)
    s = 1 - min(0.5, lift / 60)
    p.setBrush(QColor(0, 0, 0, int(80 * s)))
    p.drawEllipse(QPointF(0, FLOOR + 5), w * s, 5 * s)


def _eyes(p: QPainter, x: float, y: float, gap: float, r: float, mood: str, look: float = 0.0, ink: QColor = LINE):
    """Two eyes: open | shut | squeeze (> <) | happy (^ ^) | wide | sleepy."""
    for side in (-1, 1):
        c = QPointF(x + side * gap / 2, y)
        if mood in ("open", "wide"):
            k = 1.28 if mood == "wide" else 1.0
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ink)
            p.drawEllipse(c, r * 0.86 * k, r * 1.12 * k)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(c + QPointF(look * r * 0.32 + r * 0.22, -r * 0.42), r * 0.34 * k, r * 0.36 * k)
            continue
        p.setPen(_pen(ink, r * 0.62))
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        if mood == "squeeze":
            path.moveTo(c + QPointF(side * r, -r * 0.8))
            path.lineTo(c + QPointF(-side * r * 0.7, 0))
            path.lineTo(c + QPointF(side * r, r * 0.8))
        elif mood == "happy":
            path.moveTo(c + QPointF(-r, r * 0.45))
            path.quadTo(c + QPointF(0, -r * 1.35), c + QPointF(r, r * 0.45))
        else:                                                      # shut / sleepy
            path.moveTo(c + QPointF(-r, 0))
            path.quadTo(c + QPointF(0, r * 0.9), c + QPointF(r, 0))
        p.drawPath(path)


def _mouth(p: QPainter, x: float, y: float, w: float, mood: str, ink: QColor = LINE):
    p.setPen(_pen(ink, 2.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath(QPointF(x - w / 2, y))
    if mood == "smile":
        p.setBrush(QColor("#ff6b81"))
        path.quadTo(QPointF(x, y + w * 1.15), QPointF(x + w / 2, y))
        path.closeSubpath()
    elif mood == "grit":                                           # wavy, teeth together
        for n in range(1, 5):
            path.lineTo(QPointF(x - w / 2 + n * w / 4, y + (2.2 if n % 2 else -0.4)))
    elif mood == "oh":
        p.setBrush(ink)
        p.drawEllipse(QPointF(x, y + 1), w * 0.2, w * 0.27)
        return
    else:                                                          # sad
        path.quadTo(QPointF(x, y - w * 0.55), QPointF(x + w / 2, y))
    p.drawPath(path)


def _cheeks(p: QPainter, x: float, y: float, gap: float, r: float):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 110, 140, 95))
    for side in (-1, 1):
        p.drawEllipse(QPointF(x + side * gap / 2, y), r, r * 0.62)


def _sweat(p: QPainter, x: float, y: float, t: float):
    q = (t * 1.1) % 1.0
    p.setPen(_pen(LINE, 1.2))
    c = QColor("#7cd4ff")
    c.setAlphaF(1 - seg(q, 0.7, 1.0))
    p.setBrush(c)
    y += q * 12
    path = QPainterPath(QPointF(x, y - 5))
    path.cubicTo(QPointF(x + 4, y), QPointF(x + 3, y + 4), QPointF(x, y + 4))
    path.cubicTo(QPointF(x - 3, y + 4), QPointF(x - 4, y), QPointF(x, y - 5))
    p.drawPath(path)


def _burst(p: QPainter, x: float, y: float, r0: float, q: float, col: QColor, n: int = 8):
    """Short lines that shoot outwards when something lands."""
    if not 0 < q < 1:
        return
    c = QColor(col)
    c.setAlphaF(1 - q)
    p.setPen(_pen(c, 3.0 * (1 - q) + 0.6))
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        d = QPointF(math.cos(a), math.sin(a) * 0.8)
        p.drawLine(QPointF(x, y) + d * (r0 + 14 * q), QPointF(x, y) + d * (r0 + 6 + 22 * q))


def _star(p: QPainter, x: float, y: float, r: float, a: float, col: QColor):
    path = QPainterPath()
    for i in range(10):
        s = r if i % 2 == 0 else r * 0.46
        q = QPointF(x + s * math.sin(a + i * math.pi / 5), y - s * math.cos(a + i * math.pi / 5))
        path.lineTo(q) if i else path.moveTo(q)
    path.closeSubpath()
    p.setPen(_pen(LINE, 1.4))
    p.setBrush(col)
    p.drawPath(path)


def _party(p: QPainter, g: float, c1: QColor, c2: QColor):
    """Stars that fly off when it is free again."""
    q = seg(g, 0.12, 0.95)
    if not 0 < q < 1:
        return
    p.save()
    p.setOpacity(p.opacity() * (1 - seg(q, 0.55, 1.0)))
    out = 1 - (1 - q) ** 2.4
    for i, (ang, far) in enumerate(((-2.7, 60), (-2.05, 56), (-1.2, 58), (-0.5, 62), (-1.62, 50), (0.05, 56), (3.1, 56))):
        _star(p, math.cos(ang) * far * out, 4 + math.sin(ang) * far * 0.86 * out + 16 * q * q, 7.5 - (i % 3) * 1.6,
              q * (3 if i % 2 else -3), (GOLD, c1, c2)[i % 3])
    p.restore()


def _lock(p: QPainter, x: float, y: float, s: float, ang: float = 0.0, opened: float = 0.0):
    """A golden padlock; *opened* 0…1 lifts and turns its shackle."""
    p.save()
    p.translate(x, y)
    p.rotate(ang)
    p.scale(s, s)
    p.save()
    p.translate(0, -9 * opened)
    if opened > 0.02:                                              # it swings open around its left leg
        p.translate(-7, -4)
        p.rotate(-34 * opened)
        p.translate(7, 4)
    bow = QPainterPath(QPointF(-7, 0))
    bow.lineTo(-7, -9)
    bow.arcTo(QRectF(-7, -16, 14, 14), 180, -180)
    bow.lineTo(7, 0 if opened < 0.3 else -5)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(LINE, 7.4))
    p.drawPath(bow)
    p.setPen(_pen(STEEL, 3.6))
    p.drawPath(bow)
    p.restore()
    r = QRectF(-13, -5, 26, 21)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor("#ffe38a"))
    g.setColorAt(0.45, GOLD)
    g.setColorAt(1, QColor("#e79a17"))
    p.setPen(_pen(LINE, 2.4))
    p.setBrush(g)
    p.drawRoundedRect(r, 5.5, 5.5)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 130))
    p.drawRoundedRect(QRectF(-9.5, -2.2, 9, 3), 1.5, 1.5)
    p.setBrush(LINE)
    p.drawEllipse(QPointF(0, 4), 3.1, 3.1)
    p.drawRoundedRect(QRectF(-1.4, 5, 2.8, 6), 1.2, 1.2)
    p.restore()


def _chain(p: QPainter, a: QPointF, b: QPointF, sag: float = 0.0, wave: float = 0.0):
    """Steel links from a to b: seen from the front and from the side in turn."""
    d = b - a
    length = math.hypot(d.x(), d.y())
    n = max(2, round(length / 8.2))
    ang = math.degrees(math.atan2(d.y(), d.x()))
    for i in range(n + 1):
        q = i / n
        c = a + d * q + QPointF(0, 4 * q * (1 - q) * sag + math.sin(q * 9 + wave * 14) * min(2.4, abs(wave) * 2.4))
        p.save()
        p.translate(c)
        p.rotate(ang)
        if i % 2:
            p.setPen(_pen(LINE, 5.4))
            p.drawLine(QPointF(-3.6, 0), QPointF(3.6, 0))
            p.setPen(_pen(STEEL, 2.6))
            p.drawLine(QPointF(-3.6, 0), QPointF(3.6, 0))
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
            link = QRectF(-6.2, -3.9, 12.4, 7.8)
            p.setPen(_pen(LINE, 5.0))
            p.drawRoundedRect(link, 3.9, 3.9)
            p.setPen(_pen(STEEL, 2.3))
            p.drawRoundedRect(link, 3.9, 3.9)
        p.restore()


def _mood(t: float, left: float, amp: float, g: Optional[float]) -> tuple:
    """(eyes, mouth, where it looks)."""
    if g is not None:
        return ("happy", "smile", 0.0)
    if t < SLAM:
        return "open", "sad", 0.0                                  # it sees something coming
    if t < SLAM + 0.45:
        return "wide", "oh", 0.0
    if amp > 0.3:
        return "squeeze", "grit", 0.0
    if (t % 1.9) < 0.12:
        return "shut", "sad", 0.0
    return "open", "sad", math.sin(t * 1.15)


def _hop(g: Optional[float]) -> float:
    """Jumps for joy, twice."""
    if g is None:
        return 0.0
    return 25 * math.sin(math.pi * seg(g, 0.14, 0.56)) + 10 * math.sin(math.pi * seg(g, 0.58, 0.86))


# ── the characters ────────────────────────────────────────────────────────────
def _keyboard(p: QPainter, t: float, left: float, g: Optional[float], c1: QColor, c2: QColor, _keys, amp: float):
    shake = math.sin(t * 41) * 2.6 * amp
    tilt = math.sin(t * 23) * 3.4 * amp
    slam = seg(t, SLAM, SLAM + 0.28)
    squash = 0.16 * math.sin(math.pi * slam) if g is None else 0.0
    hop = _hop(g)
    _shadow(p, 54, hop)
    p.save()
    p.translate(shake, FLOOR - hop)
    p.rotate(tilt if g is None else 5 * math.sin(g * 15) * (1 - seg(g, 0.5, 1)))
    grow = back(seg(t, 0, 0.3))
    p.scale(grow * (1 + squash * 0.6), grow * (1 - squash))
    p.translate(0, -38)                                            # its middle, standing on the floor
    # the case: a light body with a darker lip below
    body = QRectF(-54, -36, 108, 70)
    p.setPen(_pen())
    p.setBrush(_mix(c1, QColor("#20222f"), 0.62))
    p.drawRoundedRect(body.translated(0, 5), 13, 13)
    grad = QLinearGradient(body.topLeft(), body.bottomLeft())
    grad.setColorAt(0, _mix(c1, QColor("#ffffff"), 0.80))
    grad.setColorAt(1, _mix(c1, QColor("#ffffff"), 0.50))
    p.setBrush(grad)
    p.drawRoundedRect(body, 13, 13)
    # its face, above the keys
    eyes, mouth, look = _mood(t, left, amp, g)
    _eyes(p, 0, -24, 32, 5.4, eyes, look)
    _mouth(p, 0, -21.5, 9, mouth)
    _cheeks(p, 0, -18.5, 52, 5)
    # the keys; while it fights they go down wildly, and when free they dance in a wave
    for row, (y, n, w) in enumerate(((-12, 9, 9.4), (0.5, 8, 10.6), (13, 0, 0))):
        cells = [(-47.5 + i * (95 / n) + (95 / n - w) / 2, w) for i in range(n)] if n else \
            [(-47.5, 15), (-29.5, 59), (32.5, 15)]
        for i, (x, kw) in enumerate(cells):
            down = 0.0
            if amp > 0.2:
                down = 2.4 * amp * (math.sin(t * 30 + i * 2.7 + row * 1.9) > 0.35)
            elif g is not None:
                down = 2.0 * max(0.0, math.sin(g * 16 - i * 0.7))
            hot = (i * 5 + row * 3) % 7 == 0
            top = _mix(c2, QColor("#ffffff"), 0.12) if hot else QColor("#fbfbff")
            p.setPen(_pen(LINE, 1.5))
            p.setBrush(_mix(top, QColor("#20222f"), 0.35))
            p.drawRoundedRect(QRectF(x, y + 2.4, kw, 9.6), 2.6, 2.6)
            p.setBrush(top)
            p.drawRoundedRect(QRectF(x, y + down, kw, 9.6), 2.6, 2.6)
    # chains and lock
    if g is None:
        q = fall(seg(t, 0.24, SLAM + 0.16))
        dy = -112 * (1 - q)
        rattle = math.sin(t * 47) * amp
        _chain(p, QPointF(-55, -14 + dy), QPointF(55, 27 + dy), 4, 0.5 * rattle)
        _chain(p, QPointF(55, -14 + dy), QPointF(-55, 27 + dy), 4, -0.5 * rattle)
        _lock(p, rattle * 2.2, 5 + dy, 1.12, rattle * 13, 0.0)
    else:                                                          # it bursts: the chains fly apart, the lock drops
        q = seg(g, 0.10, 0.55)
        p.save()
        p.setOpacity(p.opacity() * (1 - seg(q, 0.35, 1.0)))
        d = 46 * q
        _chain(p, QPointF(-55 - d, -14 - d * 0.7), QPointF(-6 - d, 5 - d * 0.7), 4, q)
        _chain(p, QPointF(55 + d, -14 - d * 0.7), QPointF(6 + d, 5 - d * 0.7), 4, -q)
        _chain(p, QPointF(-55 - d, 27 + d * 0.3), QPointF(-6 - d, 7 + d * 0.3), 4, q)
        _chain(p, QPointF(55 + d, 27 + d * 0.3), QPointF(6 + d, 7 + d * 0.3), 4, -q)
        _lock(p, 26 * q, 5 - 40 * q + 78 * q * q, 1.12, 150 * q, seg(g, 0.0, 0.12))
        p.restore()
    p.restore()
    if g is None:
        _burst(p, 0, 10, 40, seg(t, SLAM, SLAM + 0.32), c2)
        if amp > 0.35:
            _sweat(p, 58, -30, t)
            _sweat(p, -58, -24, t + 0.5)


def _mouse(p: QPainter, t: float, left: float, g: Optional[float], c1: QColor, c2: QColor, _keys, amp: float):
    run = math.sin(t * 13) * 11 * amp                              # it runs from bar to bar
    slam = seg(t, SLAM, SLAM + 0.28)
    hop = _hop(g) + (5 * abs(math.sin(t * 13)) * amp)
    _shadow(p, 46 if g is None else 30, hop if g is not None else 0)
    if g is None and t > SLAM - 0.3:                               # the back of the cage
        _cage(p, t, amp, None, front=False)
    p.save()
    p.translate(run, FLOOR - 2 - hop)
    p.rotate(run * 0.9 if g is None else 7 * math.sin(g * 15) * (1 - seg(g, 0.5, 1)))
    grow = back(seg(t, 0, 0.3))
    scared = 0.14 * math.sin(math.pi * slam) if g is None else 0.0
    p.scale(grow * (1 + scared), grow * (1 - scared))
    # the cable is its tail
    tail = QPainterPath(QPointF(0, -72))
    s = math.sin(t * (4 + 9 * amp)) * (3 + 3 * amp)
    tail.cubicTo(QPointF(2 + s, -84), QPointF(17 - s, -76), QPointF(17 + s * 0.6, -90))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(LINE, 6.2))
    p.drawPath(tail)
    p.setPen(_pen(_mix(c1, QColor("#ffffff"), 0.35), 2.8))
    p.drawPath(tail)
    # round ears behind the body
    for side in (-1, 1):
        p.setPen(_pen())
        p.setBrush(_mix(c1, QColor("#ffffff"), 0.45))
        ear = QPointF(side * 20, -65)
        p.drawEllipse(ear, 11, 11)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_mix(c2, QColor("#ffffff"), 0.3))
        p.drawEllipse(ear, 5.6, 5.6)
    body = QPainterPath(QPointF(0, -74))
    body.cubicTo(QPointF(25, -74), QPointF(28, -52), QPointF(28, -30))
    body.cubicTo(QPointF(28, -8), QPointF(17, 0), QPointF(0, 0))
    body.cubicTo(QPointF(-17, 0), QPointF(-28, -8), QPointF(-28, -30))
    body.cubicTo(QPointF(-28, -52), QPointF(-25, -74), QPointF(0, -74))
    grad = QLinearGradient(QPointF(-20, -74), QPointF(18, 0))
    grad.setColorAt(0, _mix(c1, QColor("#ffffff"), 0.86))
    grad.setColorAt(1, _mix(c1, QColor("#ffffff"), 0.46))
    p.setPen(_pen())
    p.setBrush(grad)
    p.drawPath(body)
    # the two buttons (one clicks wildly) and the wheel
    p.save()
    p.setClipPath(body)
    click = amp > 0.2
    for side in (-1, 1):
        if (click and math.sin(t * 26 + side) > 0.2) or (g is not None and math.sin(g * 18 + side * 1.6) > 0.3):
            p.setPen(Qt.PenStyle.NoPen)
            col = QColor(c2)
            col.setAlphaF(0.55)
            p.setBrush(col)
            p.drawRect(QRectF(0 if side > 0 else -30, -80, 30, 36))
    p.setPen(_pen(LINE, 2.0))
    p.drawLine(QPointF(-30, -44), QPointF(30, -44))
    p.drawLine(QPointF(0, -74), QPointF(0, -44))
    p.restore()
    p.setPen(_pen(LINE, 1.8))
    p.setBrush(c2)
    p.drawRoundedRect(QRectF(-3.8, -65, 7.6, 14), 3.8, 3.8)
    p.drawLine(QPointF(-2, -58 + 3 * math.sin(t * 9) * max(0.2, amp)), QPointF(2, -58 + 3 * math.sin(t * 9) * max(0.2, amp)))
    eyes, mouth, look = _mood(t, left, amp, g)
    _eyes(p, 0, -29, 24, 5.4, eyes, look)
    _mouth(p, 0, -18, 9, mouth)
    _cheeks(p, 0, -20, 38, 4.6)
    p.restore()
    if g is None:
        if t > SLAM - 0.3:
            _cage(p, t, amp, None, front=True)
        _burst(p, 0, FLOOR - 4, 44, seg(t, SLAM, SLAM + 0.32), c2)
        if amp > 0.35:
            _sweat(p, 30, -40, t)
    else:
        _cage(p, t, 0, g, front=True)


def _cage(p: QPainter, t: float, amp: float, g: Optional[float], front: bool):
    """A round bird cage around the mouse."""
    p.save()
    if g is None:
        p.translate(math.sin(t * 39) * 1.8 * amp, -118 * (1 - fall(seg(t, SLAM - 0.3, SLAM + 0.16))))
        p.translate(0, FLOOR)
        p.rotate(math.sin(t * 13) * 2.6 * amp)                     # the mouse bumps into the bars
        p.translate(0, -FLOOR)
    else:                                                          # up and away
        q = seg(g, 0.0, 0.42)
        p.setOpacity(p.opacity() * (1 - seg(q, 0.45, 1.0)))
        p.translate(6 * q, -92 * q * q)
        p.rotate(14 * q)
    top, low, rx = -48.0, FLOOR, 45.0
    if not front:
        p.setPen(_pen(QColor(27, 29, 42, 150), 3.2))
        for x in (-28, -9.5, 9.5, 28):
            p.drawLine(QPointF(x, top + 20), QPointF(x, low - 5))
        p.restore()
        return
    dome = QPainterPath()
    for x in (-rx, -22.5, 0.0, 22.5, rx):
        dome.moveTo(QPointF(0, top - 6))
        dome.cubicTo(QPointF(x * 0.75, top - 5), QPointF(x, top + 9), QPointF(x, top + 28))
        dome.lineTo(QPointF(x, low))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(LINE, 6.0))
    p.drawPath(dome)
    p.setPen(_pen(STEEL, 2.9))
    p.drawPath(dome)
    for y in (top + 27, low):                                      # two hoops
        hoop = QRectF(-rx - 3, y - 4, 2 * rx + 6, 8)
        p.setPen(_pen(LINE, 2.2))
        g_ = QLinearGradient(hoop.topLeft(), hoop.topRight())
        g_.setColorAt(0, QColor("#8f98ab"))
        g_.setColorAt(0.35, QColor("#eef1f7"))
        g_.setColorAt(1, QColor("#98a1b4"))
        p.setBrush(g_)
        p.drawRoundedRect(hoop, 4, 4)
    p.setPen(_pen(LINE, 2.2))                                      # the ring on top
    p.setBrush(GOLD)
    p.drawEllipse(QPointF(0, top - 8), 5.4, 5.4)
    p.restore()


def _key(p: QPainter, t: float, left: float, g: Optional[float], c1: QColor, c2: QColor, keys: List[str], amp: float):
    names = (keys or ["?"])[:3]
    n = len(names)
    size = {1: 70.0, 2: 54.0, 3: 41.0}[n]
    slam = seg(t, SLAM, SLAM + 0.28)
    squash = 0.16 * math.sin(math.pi * slam) if g is None else 0.0
    _shadow(p, 20 + size * n * 0.42, _hop(g))
    eyes, mouth, look = _mood(t, left, amp, g)
    for i, name in enumerate(names):
        late = i * 0.05
        hop = _hop(None if g is None else max(0.0, g - late))
        p.save()
        x = (i - (n - 1) / 2) * (size + 2.5)
        p.translate(x + math.sin(t * 40 + i * 2) * 2.2 * amp, FLOOR - hop)
        p.rotate(math.sin(t * 24 + i * 1.7) * 4 * amp)
        grow = back(seg(t, late, 0.3 + late))
        p.scale(grow * (1 + squash * 0.6), grow * (1 - squash))
        cap = QRectF(-size / 2, -size - 5, size, size)
        p.setPen(_pen())
        p.setBrush(_mix(c1, QColor("#20222f"), 0.55))
        p.drawRoundedRect(cap.adjusted(0, 6, 0, 5), size * 0.2, size * 0.2)
        grad = QLinearGradient(cap.topLeft(), cap.bottomLeft())
        grad.setColorAt(0, _mix(c1, QColor("#ffffff"), 0.86))
        grad.setColorAt(1, _mix(c1, QColor("#ffffff"), 0.46))
        p.setBrush(grad)
        press = 3.0 * amp * (math.sin(t * 28 + i * 2.2) > 0.2)
        p.drawRoundedRect(cap.translated(0, press), size * 0.2, size * 0.2)
        text = name if len(name) <= 7 else name[:6] + "…"
        f = QFont("Segoe UI")
        f.setBold(True)
        px = size * (0.42 if len(text) <= 2 else 0.30)
        while True:
            f.setPixelSize(max(6, round(px)))
            if px <= 7 or QFontMetricsF(f).horizontalAdvance(text) <= size * 0.84:
                break
            px -= 1
        p.setFont(f)
        p.setPen(LINE)
        p.drawText(QRectF(cap.x(), cap.y() + press + size * 0.03, size, size * 0.46), Qt.AlignmentFlag.AlignCenter, text)
        _eyes(p, 0, cap.y() + press + size * 0.60, size * 0.42, size * 0.075, eyes, look)
        _mouth(p, 0, cap.y() + press + size * 0.72, size * 0.14, mouth)
        p.restore()
    y, wide = FLOOR - 12, size * n / 2 + 4
    if g is None:
        dy = -110 * (1 - fall(seg(t, 0.24, SLAM + 0.16)))
        rattle = math.sin(t * 47) * amp
        _chain(p, QPointF(-wide, y - 2 + dy), QPointF(wide, y - 2 + dy), 7, 0.5 * rattle)
        _lock(p, rattle * 2, y + 7 + dy, 0.92, rattle * 14)
        _burst(p, 0, y, 34, seg(t, SLAM, SLAM + 0.32), c2)
        if amp > 0.35:
            _sweat(p, wide + 6, -14, t)
    else:
        q = seg(g, 0.08, 0.55)
        p.save()
        p.setOpacity(p.opacity() * (1 - seg(q, 0.35, 1.0)))
        _chain(p, QPointF(-wide - 40 * q, y - 2), QPointF(-6 - 40 * q, y + 4 + 16 * q), 4, q)
        _chain(p, QPointF(wide + 40 * q, y - 2), QPointF(6 + 40 * q, y + 4 + 16 * q), 4, -q)
        _lock(p, 24 * q, y + 7 - 34 * q + 52 * q * q, 0.92, 150 * q, seg(g, 0.0, 0.1))
        p.restore()


def _power(p: QPainter, t: float, left: float, g: Optional[float], c1: QColor, c2: QColor, _keys, amp: float):
    """A PC that is about to go to sleep: its screen gets darker, its eyes close, Z Z Z."""
    total = t + left
    tired = min(1.0, t / total) if total > 0 and g is None else 1.0
    off = 0.0 if g is None else seg(g, 0.0, 0.45)
    nod = math.sin(t * 1.6) * (1.5 + 2.5 * tired) + math.sin(t * 38) * 4 * amp * (g is None)
    _shadow(p, 36)
    p.save()
    p.translate(0, FLOOR)
    grow = back(seg(t, 0, 0.3))
    p.scale(grow, grow)
    p.setPen(_pen())
    p.setBrush(_mix(c1, QColor("#ffffff"), 0.45))
    p.drawRoundedRect(QRectF(-24, -8, 48, 8), 4, 4)
    p.drawRect(QRectF(-7, -20, 14, 13))
    p.translate(0, -18)
    p.rotate(nod)
    case = QRectF(-52, -72, 104, 70)
    p.setBrush(_mix(c1, QColor("#ffffff"), 0.66))
    p.drawRoundedRect(case, 11, 11)
    scr = case.adjusted(7, 7, -7, -9)
    lit = _mix(_mix(c1, QColor("#ffffff"), 0.25), QColor("#12141f"), 0.15 + 0.6 * tired)
    p.setBrush(_mix(lit, QColor("#07080d"), off))
    p.drawRoundedRect(scr, 6, 6)
    ink = QColor("#f4f6ff")
    c = scr.center()
    if off < 1:
        p.save()
        p.setClipRect(scr)
        p.translate(c)
        p.scale(1, max(0.02, 1 - off))
        mood = "shut" if g is not None or tired > 0.72 or (t % 2.4) < 0.16 + 0.5 * tired else "open"
        if mood == "open":                                         # the lids sink
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(ink)
            for side in (-1, 1):
                p.drawChord(QRectF(side * 17 - 6.5, -11, 13, 15), int((180 + 60 * tired) * 16),
                            int((360 - 120 * tired - 360 * 0.12) * 16)) if tired > 0.25 else \
                    p.drawEllipse(QPointF(side * 17, -4), 5.6, 7)
        else:
            _eyes(p, 0, -3, 34, 6, "shut", 0, ink)
        _mouth(p, 0, 11, 9 + 3 * math.sin(t * 1.6), "oh" if tired > 0.5 else "sad", ink)
        p.restore()
    p.restore()
    for i in range(3):                                             # Z Z Z, more of them the later it gets
        q = (t * 0.42 + i / 3) % 1.0
        if tired < 0.2 + i * 0.12:
            continue
        f = QFont("Segoe UI")
        f.setBold(True)
        f.setPixelSize(round(11 + 9 * q))
        p.setFont(f)
        col = _mix(c2, QColor("#ffffff"), 0.35)
        col.setAlphaF(math.sin(math.pi * q) * (1 - off))
        path = QPainterPath()
        path.addText(QPointF(38 + 14 * q + 3 * math.sin(q * 7), -36 - 22 * q), f, "Z")
        line = QColor(LINE)
        line.setAlphaF(col.alphaF())
        p.setPen(_pen(line, 3.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.fillPath(path, col)


ART = {"keyboard": _keyboard, "mouse": _mouse, "key": _key, "power": _power}


def _places(icon: str, keys: List[str]) -> tuple:
    """(upper edge, where the chain is held, the lock) of what is blocked."""
    if icon == "mouse":
        return -50.0, QPointF(-46, FLOOR - 3), QPointF(-34, -4)
    if icon == "key":
        n = min(3, max(1, len(keys)))
        size = {1: 70.0, 2: 54.0, 3: 41.0}[n]
        return FLOOR - size - 5, QPointF(-size * n / 2 - 4, FLOOR - 14), QPointF(0, FLOOR - 5)
    if icon == "power":
        return -44.0, QPointF(-50, 0), QPointF(0, -8)
    return -28.0, QPointF(-53, 34), QPointF(0, 14)


def paint(p: QPainter, r: QRectF, icon: str, keys: List[str], t: float, left: float, gone: Optional[float],
          c1: QColor, c2: QColor, helper=None):
    """Draw *icon*'s character into *r*.  *t*: seconds since it started, *left*: seconds that are left, *gone*: seconds
    since the countdown ended (None = still running), *keys*: the blocked keys' names ("key" only), *helper*: the chat
    theme's character that tries to free it (block_help.of_theme) – *r* is W + MORE wide then."""
    k = min(r.width() / (W + (MORE if helper else 0)), r.height() / H)
    out = OUT_HELP if helper else OUT
    icon = icon if icon in ART else "keyboard"
    p.save()
    p.translate(r.center())
    p.scale(k, k)
    if gone is not None:
        p.setOpacity(p.opacity() * (1 - seg(gone, out - 0.35, out)))
    amp, sc = 0.0 if gone is not None or icon == "power" else struggle(t, left), None
    if helper:
        import block_help
        p.translate(MORE / 2, 0)
        top, grip, lock = _places(icon, keys)
        sc = block_help.Scene(helper, icon, t, left, gone, FLOOR, top, grip)
        amp = max(amp * 0.6, sc.hit, 0.55 * sc.pull if gone is None else 0.0)
        behind = sc.y >= FLOOR - 1                       # on the floor it stands behind the chain, in the air before it
        if behind:
            sc.paint(p)
        if sc.rope is not None:
            _chain(p, sc.rope, grip + QPointF(-3 * sc.pull, 0), 3, 0.35 * sc.pull)
        p.save()
        p.translate(-3.5 * sc.pull, FLOOR)
        p.rotate(-3.2 * sc.pull)
        p.translate(0, -FLOOR + 2.5 * sc.hit)
    ART[icon](p, t, left, gone, c1, c2, keys, amp)
    if gone is not None and icon != "power":
        _party(p, gone, c1, c2)
    if sc is not None:
        p.restore()
        if not behind:
            sc.paint(p)
        sc.paint_shot(p, lock)
        sc.paint_spark(p, *((-30, 0) if "swipe" in getattr(helper, "states", {}) or "stomp" in getattr(helper, "states", {})
                            else (0, top + 12)))
    p.restore()
