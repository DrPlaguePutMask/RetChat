"""Drawings for the chat games, all made here: the line icons of the Games tab, the boss, the little runners."""

from __future__ import annotations

import math
from typing import Optional

from PyQt6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient


def _line(*pts, close=False) -> QPainterPath:
    path = QPainterPath(QPointF(*pts[0]))
    for x, y in pts[1:]:
        path.lineTo(x, y)
    if close:
        path.closeSubpath()
    return path


# ══ icons on a 24 × 24 grid: (lines, filled parts), like main_tabs.py ══

def _poll():
    line = QPainterPath()
    for x, h in ((3, 7), (9.75, 13), (16.5, 10)):
        line.addRoundedRect(QRectF(x, 20 - h, 4.5, h), 1.4, 1.4)
    line.addPath(_line((8.4, 4.2), (11.2, 6.4), (15.6, 2)))
    return line, QPainterPath()


def _raffle():
    line, dots = QPainterPath(), QPainterPath()
    line.moveTo(3, 7)
    line.lineTo(21, 7)
    line.lineTo(21, 10)
    line.arcTo(QRectF(19, 10, 4, 4), 90, 180)
    line.lineTo(21, 17)
    line.lineTo(3, 17)
    line.lineTo(3, 14)
    line.arcTo(QRectF(1, 10, 4, 4), 270, 180)
    line.closeSubpath()
    for y in (9.2, 12, 14.8):
        dots.addEllipse(QPointF(9, y), 0.85, 0.85)
    star = QPainterPath()
    for i in range(10):
        r, a = (2.9 if i % 2 == 0 else 1.25), -math.pi / 2 + i * math.pi / 5
        pt = QPointF(14.8 + r * math.cos(a), 12.2 + r * math.sin(a))
        star.moveTo(pt) if i == 0 else star.lineTo(pt)
    star.closeSubpath()
    dots.addPath(star)
    return line, dots


def _wheel():
    line, dots = QPainterPath(), QPainterPath()
    line.addEllipse(QPointF(12, 13.2), 8.6, 8.6)
    for i in range(6):
        a = math.pi / 6 + i * math.pi / 3
        line.addPath(_line((12 + 2 * math.cos(a), 13.2 + 2 * math.sin(a)), (12 + 8.6 * math.cos(a), 13.2 + 8.6 * math.sin(a))))
    dots.addEllipse(QPointF(12, 13.2), 2, 2)
    dots.addPath(_line((9.6, 1.4), (14.4, 1.4), (12, 6.4), close=True))
    return line, dots


def _boss():
    line, dots = QPainterPath(), QPainterPath()
    line.moveTo(4, 21)
    line.lineTo(4, 12)
    line.cubicTo(4, 7.2, 7.6, 5.4, 12, 5.4)
    line.cubicTo(16.4, 5.4, 20, 7.2, 20, 12)
    line.lineTo(20, 21)
    line.lineTo(17.3, 18.8)
    line.lineTo(14.6, 21)
    line.lineTo(12, 18.8)
    line.lineTo(9.4, 21)
    line.lineTo(6.7, 18.8)
    line.closeSubpath()
    line.addPath(_line((5.6, 7.8), (4, 2.6), (8.8, 5.7)))
    line.addPath(_line((18.4, 7.8), (20, 2.6), (15.2, 5.7)))
    dots.addPath(_line((7, 10), (10.7, 12), (7.4, 13.6), close=True))
    dots.addPath(_line((17, 10), (13.3, 12), (16.6, 13.6), close=True))
    return line, dots


def _war():
    line, dots = QPainterPath(), QPainterPath()
    line.addPath(_line((2, 15), (22, 15)))                      # a rope pulled both ways, a flag on the knot
    line.addPath(_line((5.6, 11.4), (2, 15), (5.6, 18.6)))
    line.addPath(_line((18.4, 11.4), (22, 15), (18.4, 18.6)))
    line.addPath(_line((12, 3), (12, 19.4)))
    dots.addPath(_line((12, 2.6), (12, 10), (18, 6.3), close=True))
    return line, dots


def _race():
    line, dots = QPainterPath(), QPainterPath()
    line.addPath(_line((5, 2.6), (5, 21.4)))
    line.addRect(QRectF(5, 3.6, 15, 9.6))
    for cx in range(4):
        for cy in range(2):
            if (cx + cy) % 2 == 0:
                dots.addRect(QRectF(5 + cx * 3.75, 3.6 + cy * 4.8, 3.75, 4.8))
    return line, dots


def _word():
    line, dots = QPainterPath(), QPainterPath()
    line.addRoundedRect(QRectF(1.6, 7, 6.4, 8.4), 1.5, 1.5)
    line.addRoundedRect(QRectF(8.8, 7, 6.4, 8.4), 1.5, 1.5)
    line.addRoundedRect(QRectF(16, 7, 6.4, 8.4), 1.5, 1.5)
    line.addPath(_line((3.2, 13.6), (4.8, 9), (6.4, 13.6)))
    line.addPath(_line((3.8, 12.1), (5.8, 12.1)))
    line.addPath(_line((10.6, 19), (13.4, 19)))
    dots.addEllipse(QPointF(12, 11.2), 1.1, 1.1)
    dots.addEllipse(QPointF(19.2, 11.2), 1.1, 1.1)
    return line, dots


def _predict():
    line, dots = QPainterPath(), QPainterPath()
    line.addEllipse(QPointF(12, 10.4), 7.6, 7.6)
    line.addPath(_line((6.6, 16.2), (4.8, 21), (19.2, 21), (17.4, 16.2)))
    s = QPainterPath(QPointF(13.6, 6))
    for x, y, cx, cy in ((17, 9.4, 13.8, 9.2), (13.6, 12.8, 13.8, 9.6), (10.2, 9.4, 13.4, 9.6), (13.6, 6, 13.4, 9.2)):
        s.quadTo(cx, cy, x, y)
    dots.addPath(s)
    dots.addEllipse(QPointF(9, 13.2), 1, 1)
    return line, dots


def _board():
    line, dots = QPainterPath(), QPainterPath()
    line.moveTo(6.6, 3.4)
    line.lineTo(17.4, 3.4)
    line.lineTo(17.4, 9)
    line.cubicTo(17.4, 12.6, 15.2, 14.6, 12, 14.6)
    line.cubicTo(8.8, 14.6, 6.6, 12.6, 6.6, 9)
    line.closeSubpath()
    line.addPath(_line((6.6, 5.2), (3, 5.2), (3.4, 9), (6.8, 10.4)))
    line.addPath(_line((17.4, 5.2), (21, 5.2), (20.6, 9), (17.2, 10.4)))
    line.addPath(_line((12, 14.6), (12, 18)))
    dots.addRoundedRect(QRectF(7.4, 18, 9.2, 2.8), 1, 1)
    return line, dots


def _gear():
    line = QPainterPath()
    first = True
    for i in range(8):                                          # eight teeth, each a little narrower at the top
        for da, r in ((-0.27, 7.4), (-0.17, 10.2), (0.17, 10.2), (0.27, 7.4)):
            a = i * math.pi / 4 + da
            pt = QPointF(12 + r * math.cos(a), 12 + r * math.sin(a))
            line.moveTo(pt) if first else line.lineTo(pt)
            first = False
    line.closeSubpath()
    line.addEllipse(QPointF(12, 12), 3, 3)
    return line, QPainterPath()


def _pen():
    line = _line((4, 20), (5, 15.4), (15.8, 4.6), (19.4, 8.2), (8.6, 19), close=True)
    line.addPath(_line((13.2, 7.2), (16.8, 10.8)))
    return line, QPainterPath()


def _cross():
    line = _line((5.5, 5.5), (18.5, 18.5))
    line.addPath(_line((18.5, 5.5), (5.5, 18.5)))
    return line, QPainterPath()


ICONS = {"pen": _pen, "cross": _cross, "poll": _poll, "raffle": _raffle, "wheel": _wheel, "boss": _boss, "war": _war, "race": _race, "word": _word,
         "predict": _predict, "board": _board, "gear": _gear}
COLORS = {"poll": "#7c5cff", "raffle": "#f5b942", "wheel": "#ec4899", "boss": "#ef5350", "war": "#22c3ee",
          "race": "#22c55e", "word": "#a78bfa", "predict": "#f97316", "board": "#ffd23f"}


def draw_icon(p: QPainter, kind: str, box: QRectF, color: QColor) -> None:
    line, dots = ICONS[kind]()
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(box.topLeft())
    p.scale(box.width() / 24, box.height() / 24)
    p.fillPath(dots, color)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(color, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(line)
    p.restore()


# ══ the boss ══

def draw_boss(p: QPainter, box: QRectF, color: str = "#8b5cf6") -> None:
    """RetChat's own boss: a grumpy round monster with horns and one gold tooth."""
    base = QColor(color)
    dark, light = base.darker(190), base.lighter(135)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(box.topLeft())
    p.scale(box.width() / 100, box.height() / 100)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 70))
    p.drawEllipse(QPointF(50, 95), 33, 4)
    ink = QPen(dark.darker(150), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(ink)
    p.setBrush(dark)                                            # feet
    p.drawEllipse(QRectF(24, 85, 21, 11))
    p.drawEllipse(QRectF(55, 85, 21, 11))
    for s in (-1, 1):                                           # horns
        h = QPainterPath(QPointF(50 + s * 19, 24))
        h.cubicTo(50 + s * 27, 21, 50 + s * 34, 13, 50 + s * 32, 2)
        h.cubicTo(50 + s * 45, 12, 50 + s * 45, 28, 50 + s * 33, 36)
        h.closeSubpath()
        p.setBrush(QColor("#f3e3bd"))
        p.drawPath(h)
    for s in (-1, 1):                                           # arms, fists on the hips
        a = QPainterPath(QPointF(50 + s * 33, 50))
        a.cubicTo(50 + s * 50, 52, 50 + s * 50, 70, 50 + s * 36, 73)
        a.lineTo(50 + s * 32, 63)
        a.closeSubpath()
        p.setBrush(base.darker(125))
        p.drawPath(a)
    body = QPainterPath(QPointF(50, 16))
    body.cubicTo(80, 16, 88, 42, 86, 62)
    body.cubicTo(84, 84, 70, 91, 50, 91)
    body.cubicTo(30, 91, 16, 84, 14, 62)
    body.cubicTo(12, 42, 20, 16, 50, 16)
    g = QRadialGradient(QPointF(38, 34), 68)
    g.setColorAt(0, light)
    g.setColorAt(0.55, base)
    g.setColorAt(1, dark)
    p.setBrush(QBrush(g))
    p.drawPath(body)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 42))                       # belly
    p.drawEllipse(QPointF(50, 76), 21, 12)
    p.setBrush(QColor(0, 0, 0, 34))
    for x, y, r in ((24, 50, 3.2), (29, 60, 2.2), (75, 47, 3.4), (71, 58, 2)):
        p.drawEllipse(QPointF(x, y), r, r)
    for s in (-1, 1):                                           # eyes under heavy brows
        p.setPen(QPen(dark.darker(150), 1.6))
        p.setBrush(QColor("#fff7d6"))
        p.drawEllipse(QPointF(50 + s * 14, 43), 8.6, 9.4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#c81e1e"))
        p.drawEllipse(QPointF(50 + s * 12, 45), 4.2, 4.6)
        p.setBrush(QColor("#160407"))
        p.drawEllipse(QPointF(50 + s * 12, 45), 2.1, 2.5)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QPointF(50 + s * 12 - 1.4, 43.2), 1.1, 1.1)
        brow = QPainterPath(QPointF(50 + s * 27, 29))
        brow.lineTo(50 + s * 4, 38)
        brow.lineTo(50 + s * 5, 43)
        brow.lineTo(50 + s * 28, 36)
        brow.closeSubpath()
        p.setBrush(dark.darker(135))
        p.drawPath(brow)
    mouth = QPainterPath(QPointF(30, 63))
    mouth.cubicTo(40, 57, 60, 57, 70, 63)
    mouth.cubicTo(66, 75, 34, 75, 30, 63)
    p.setPen(QPen(dark.darker(150), 1.8))
    p.setBrush(QColor("#3a0610"))
    p.drawPath(mouth)
    for x, col in ((36, "#fffdf4"), (45, "#fffdf4"), (55, "#ffd23f"), (64, "#fffdf4")):
        t = _line((x - 3.4, 60.4), (x + 3.4, 60.4), (x, 67.4), close=True)
        p.setPen(QPen(dark.darker(150), 0.9))
        p.setBrush(QColor(col))
        p.drawPath(t)
    p.restore()


def _theme_character(style, size: int) -> Optional[QImage]:
    """The chat theme's own character, if it has one."""
    import packs
    import theme_look
    fx = getattr(style, "theme_fx", "none") or "none"
    if packs.is_pack_fx(fx):
        import pack_render as pr
        pk, th = packs.pack_of_fx(fx), packs.theme_of_fx(fx) or {}
        mv = next((m for m in (th.get("background") or {}).get("movers") or [] if m.get("routine")), None)
        if not pk or not mv:
            return None
        st = mv.get("states") or {}
        pm = pr.pixmap(pk, st.get("idle") or st.get("sit") or mv["art"], 0.0, size, size, 1.0)
        return pm.toImage() if pm is not None and not pm.isNull() else None
    key = theme_look.key_of(style)
    if key not in ("r3stive", "scorpion"):
        return None
    import streamer_art as sa
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if key == "r3stive":
        sa.hotdog_sprite(p, size / 2, size * 0.94, size * 0.84, 0.0, 0.0, "walk", 0.0, 1)
    else:
        sa.draw_hamid(p, QRectF(0, size * 0.05, size, size * 0.92), 0.0, 0.3, 0.0)
    p.end()
    return img


def boss_image(style=None, color: str = "#8b5cf6", size: int = 300) -> QImage:
    """The boss as a picture: the chat theme's character (*style* given), else RetChat's own."""
    img = None
    if style is not None:
        try:
            img = _theme_character(style, size)
        except Exception:                                       # a broken picture must not stop the game
            img = None
    if img is None:
        img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        draw_boss(p, QRectF(0, 0, size, size), color)
        p.end()
    return img


def png(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


# ══ a runner ══

def draw_runner(p: QPainter, x: float, y: float, h: float, color: QColor, step: float) -> None:
    """A little bean with legs, standing on (x, y), *h* tall, facing right.  *step*: radians of its walk."""
    p.save()
    p.translate(x, y)
    p.scale(h / 20, h / 20)
    ink = QColor(color).darker(210)
    p.setPen(QPen(ink, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for s in (0, math.pi):
        a = math.sin(step + s)
        p.drawLine(QPointF(0, -6), QPointF(4.4 * a, -max(0.0, 2.2 * math.cos(step + s))))
    p.translate(0, -1.2 * abs(math.sin(step)))
    p.setPen(QPen(ink, 1.1))
    g = QLinearGradient(0, -20, 0, -4)
    g.setColorAt(0, QColor(color).lighter(125))
    g.setColorAt(1, color)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(QRectF(-5.4, -19, 10.8, 14.6), 5.2, 5.2)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(2.6, -13.6), 2.3, 2.5)
    p.setBrush(QColor("#101018"))
    p.drawEllipse(QPointF(3.4, -13.4), 1.1, 1.3)
    p.restore()
