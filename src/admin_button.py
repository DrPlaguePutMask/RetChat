"""The admin mode button at the top of the window: a drawn shield, warm when it is off, green when it is on.

Off it is a button ("Turn on admin mode") that restarts RetChat as administrator; on it is a quiet badge.
"""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QVariantAnimation
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QAbstractButton

AMBER, AMBER_HI, GREEN = QColor("#f59e0b"), QColor("#fbbf24"), QColor("#22c55e")


def shield(r: QRectF) -> QPainterPath:
    """A shield shape inside *r*."""
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    p = QPainterPath()
    p.moveTo(x + w / 2, y)
    p.cubicTo(x + w * 0.72, y + h * 0.1, x + w * 0.88, y + h * 0.12, x + w, y + h * 0.14)
    p.cubicTo(x + w, y + h * 0.58, x + w * 0.8, y + h * 0.84, x + w / 2, y + h)
    p.cubicTo(x + w * 0.2, y + h * 0.84, x, y + h * 0.58, x, y + h * 0.14)
    p.cubicTo(x + w * 0.12, y + h * 0.12, x + w * 0.28, y + h * 0.1, x + w / 2, y)
    p.closeSubpath()
    return p


class AdminButton(QAbstractButton):
    """``set_admin(bool)``; *clicked* asks for the restart (only while it is off)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._admin = False
        self._texts = ("Turn on admin mode", "Admin mode on")
        self._hover = 0.0
        self._anim = QVariantAnimation(self, duration=160)
        self._anim.valueChanged.connect(self._set_hover)
        f = QFont(self.font())
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.DemiBold)
        self.setFont(f)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def set_texts(self, off: str, on: str):
        self._texts = (off, on)
        self.updateGeometry()
        self.update()

    def set_admin(self, on: bool):
        self._admin = bool(on)
        self.setEnabled(not on)
        self.setCursor(Qt.CursorShape.ArrowCursor if on else Qt.CursorShape.PointingHandCursor)
        self.updateGeometry()
        self.update()

    def text_now(self) -> str:
        return self._texts[1 if self._admin else 0]

    def sizeHint(self) -> QSize:
        return QSize(QFontMetrics(self.font()).horizontalAdvance(self.text_now()) + 48, 30)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def _set_hover(self, v):
        self._hover = float(v)
        self.update()

    def _fade(self, to: float):
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(to)
        self._anim.start()

    def enterEvent(self, e):
        if not self._admin:
            self._fade(1.0)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._fade(0.0)
        super().leaveEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        rad = r.height() / 2
        col = GREEN if self._admin else AMBER
        h = self._hover
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        if self._admin:                                     # a quiet badge
            g.setColorAt(0, QColor(34, 197, 94, 40))
            g.setColorAt(1, QColor(34, 197, 94, 18))
        else:                                               # an inviting button that glows on hover
            a = 0.22 + 0.2 * h
            g.setColorAt(0, QColor(251, 191, 36, int(255 * a)))
            g.setColorAt(1, QColor(245, 120, 11, int(255 * (a * 0.75))))
        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 220 if self._admin else int(170 + 85 * h)), 1.2))
        p.setBrush(g)
        p.drawRoundedRect(r, rad, rad)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        # the shield
        s = QRectF(0, 0, 14, 16)
        s.moveCenter(QPointF(r.right() - 17 if rtl else r.left() + 17, r.center().y()))
        sh = shield(s)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col if self._admin else (AMBER_HI if h > 0.5 else AMBER))
        p.drawPath(sh)
        pen = QPen(QColor("#0e1016"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        c = s.center()
        if self._admin:                                     # a tick
            path = QPainterPath(QPointF(c.x() - 3.2, c.y() + 0.2))
            path.lineTo(QPointF(c.x() - 0.8, c.y() + 2.6))
            path.lineTo(QPointF(c.x() + 3.4, c.y() - 2.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        else:                                               # a lightning bolt: more power
            bolt = QPainterPath(QPointF(c.x() + 1.2, c.y() - 4.6))
            for dx, dy in ((-3.4, 0.9), (-0.2, 0.9), (-1.2, 4.6), (3.4, -0.9), (0.2, -0.9)):
                bolt.lineTo(QPointF(c.x() + dx, c.y() + dy))
            bolt.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#1b1406"))
            p.drawPath(bolt)
        # the text
        p.setPen(QColor("#bbf7d0") if self._admin else QColor("#fde68a") if h < 0.5 else QColor("#fff7d6"))
        p.setFont(self.font())
        tr = r.adjusted(14, 0, -30, 0) if rtl else r.adjusted(30, 0, -12, 0)
        p.drawText(tr, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignHCenter), self.text_now())
        if self.hasFocus():
            p.setPen(QPen(QColor(255, 255, 255, 120), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(2, 2, -2, -2), rad - 2, rad - 2)
        p.end()
