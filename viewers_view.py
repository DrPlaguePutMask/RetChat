"""Live viewer count: a total chip and one chip per platform, with numbers that count up/down smoothly."""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional

from PyQt6.QtCore import QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy, QWidget

from images import platform_icon

ANIM = 0.7          # seconds for a number to glide to its new value


def fmt(n: float) -> str:
    return f"{int(round(n)):,}"


class _Chip(QWidget):
    """One rounded chip: [logo or live dot + eye] number [label]."""

    def __init__(self, platform: Optional[str], parent=None):
        super().__init__(parent)
        self.platform = platform           # None = the total chip
        self.label = ""
        self.shown = 0.0
        self._from = self._to = 0.0
        self._t0 = 0.0
        self._bump = 0.0
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setToolTip(platform.title() if platform else "")

    def set_value(self, n: int, label: str = ""):
        self.label = label
        if n == self._to and self._t0:
            return
        first = self._t0 == 0.0
        self._from, self._to, self._t0 = self.shown, float(n), time.time()
        if first:
            self.shown = self._from = float(n)
        else:
            self._bump = time.time()
        self.updateGeometry()
        self.update()

    def step(self) -> bool:
        """Advance the animation; True while still moving."""
        if self.shown == self._to:
            return bool(self._bump and time.time() - self._bump < 0.5)
        k = min(1.0, (time.time() - self._t0) / ANIM)
        k = 1 - (1 - k) ** 3                                   # ease-out
        self.shown = self._from + (self._to - self._from) * k
        if k >= 1.0:
            self.shown = self._to
        self.update()
        return True

    def _font(self, big=True) -> QFont:
        f = QFont(self.font())
        f.setPixelSize(15 if big else 11)
        f.setBold(big)
        return f

    def sizeHint(self) -> QSize:
        fm = QFontMetricsF(self._font())
        w = 12 + 18 + 7 + fm.horizontalAdvance(fmt(max(self._to, self.shown))) + 12
        if self.label:
            w += 6 + QFontMetricsF(self._font(False)).horizontalAdvance(self.label)
        if self.platform is None:
            w += 12                                            # live dot
        return QSize(int(math.ceil(w)), 30)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        total = self.platform is None
        if total:
            g = QLinearGradient(r.topLeft(), r.topRight())
            g.setColorAt(0, QColor("#ff2d55"))
            g.setColorAt(1, QColor("#7c5cff"))
            p.fillPath(path, g)
        else:
            p.fillPath(path, QColor(255, 255, 255, 18))
            p.setPen(QPen(QColor(255, 255, 255, 34), 1))
            p.drawPath(path)
        # little "bump" glow when the number changes
        if self._bump:
            a = max(0.0, 1 - (time.time() - self._bump) / 0.5)
            if a > 0:
                p.setPen(QPen(QColor(255, 255, 255, int(110 * a)), 2))
                p.drawPath(path)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        x = 12.0
        cy = r.center().y()
        items: List[tuple] = []
        if total:
            items.append(("dot", 8.0))
            items.append(("gap", 6.0))
            items.append(("eye", 18.0))
        else:
            items.append(("logo", 18.0))
        items.append(("gap", 7.0))
        fm = QFontMetricsF(self._font())
        num = fmt(self.shown)
        items.append(("num", fm.horizontalAdvance(num)))
        if self.label:
            fl = QFontMetricsF(self._font(False))
            items += [("gap", 6.0), ("lbl", fl.horizontalAdvance(self.label))]
        if rtl:
            items.reverse()
        for kind, w in items:
            if kind == "dot":
                pulse = 0.5 + 0.5 * math.sin(time.time() * 4)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, int(70 + 60 * pulse)))
                p.drawEllipse(QRectF(x - 2, cy - 6, 12, 12))
                p.setBrush(QColor("#ffffff"))
                p.drawEllipse(QRectF(x, cy - 4, 8, 8))
            elif kind == "eye":
                self._eye(p, QRectF(x, cy - 9, 18, 18))
            elif kind == "logo":
                pm = platform_icon(self.platform or "", 18)
                p.drawPixmap(QRectF(x, cy - 9, 18, 18), pm, QRectF(pm.rect()))
            elif kind == "num":
                p.setFont(self._font())
                p.setPen(QColor("#ffffff"))
                p.drawText(QRectF(x, r.top(), w + 2, r.height()), Qt.AlignmentFlag.AlignVCenter, num)
            elif kind == "lbl":
                p.setFont(self._font(False))
                p.setPen(QColor(255, 255, 255, 215 if total else 160))
                p.drawText(QRectF(x, r.top() + 1, w + 2, r.height()), Qt.AlignmentFlag.AlignVCenter, self.label)
            x += w
        p.end()

    @staticmethod
    def _eye(p: QPainter, r: QRectF):
        p.save()
        p.setPen(QPen(QColor("#ffffff"), 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        eye = QPainterPath()
        eye.moveTo(r.left(), r.center().y())
        eye.quadTo(r.center().x(), r.top() - 1, r.right(), r.center().y())
        eye.quadTo(r.center().x(), r.bottom() + 1, r.left(), r.center().y())
        p.drawPath(eye)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(r.center(), 3.2, 3.2)
        p.restore()


class ViewerBar(QWidget):
    """``set_counts({"kick": 120, "twitch": 40}, show_total=True, label="viewers")``; hides itself when empty."""

    ORDER = ("twitch", "kick", "youtube", "aparat", "onefa")

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(6)
        self._total = _Chip(None, self)
        self._lay.addWidget(self._total)
        self._chips: Dict[str, _Chip] = {}
        for pf in self.ORDER:
            c = _Chip(pf, self)
            c.hide()
            self._chips[pf] = c
            self._lay.addWidget(c)
        self._lay.addStretch()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        self.hide()

    def set_counts(self, counts: Dict[str, int], show_total: bool = True, label: str = "viewers"):
        any_ = bool(counts)
        self._total.setVisible(any_ and show_total)
        if any_:
            self._total.set_value(sum(counts.values()), label)
        for pf, chip in self._chips.items():
            if pf in counts:
                chip.set_value(counts[pf])
                chip.show()
            else:
                chip.hide()
        self.setVisible(any_)

    def total_text(self) -> str:
        return fmt(self._total._to) if self._total.isVisible() else ""

    def _tick(self):
        if not self.isVisible():
            return
        for c in [self._total, *self._chips.values()]:
            if c.isVisible() and c.step():
                c.updateGeometry()
        if self._total.isVisible():
            self._total.update()                                # live dot pulse
