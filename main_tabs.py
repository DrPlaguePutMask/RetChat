"""The main menu of the app window (Channels, Triggers, Appearance, Games…): one wide bar with an icon above each
name and a highlight that slides to the chosen one.

It is still a QTabWidget, so pages, saved tab number, translation, keyboard and screen readers work as before."""

from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QEvent, QPointF, QRectF, QSize, Qt, QVariantAnimation
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QTabBar, QTabWidget

import theme

HEIGHT = 66          # the whole bar
PAD = 4              # between the bar's edge and the highlight
GAP = 8              # under the bar, before the page


def _p(*pts, close=False) -> QPainterPath:
    path = QPainterPath(QPointF(*pts[0]))
    for x, y in pts[1:]:
        path.lineTo(x, y)
    if close:
        path.closeSubpath()
    return path


def _channels():
    """Broadcast: a dot with waves on both sides."""
    line, dots = QPainterPath(), QPainterPath()
    for r in (5.0, 9.0):
        box = QRectF(12 - r, 12 - r, 2 * r, 2 * r)
        for start in (-48, 132):
            line.arcMoveTo(box, start)
            line.arcTo(box, start, 96)
    dots.addEllipse(QPointF(12, 12), 2.0, 2.0)
    return line, dots


def _triggers():
    return _p((13, 2.5), (4.5, 13.5), (11, 13.5), (10.5, 21.5), (19.5, 10), (13, 10), close=True), QPainterPath()


def _appearance():
    """A paint palette."""
    line, dots = QPainterPath(), QPainterPath()
    line.moveTo(12, 3)
    line.cubicTo(6.5, 3, 2.5, 7, 2.5, 12)
    line.cubicTo(2.5, 17, 6.5, 21, 11.5, 21)
    line.cubicTo(13.6, 21, 14.2, 19.4, 13.4, 18)
    line.cubicTo(12.6, 16.4, 13.6, 15, 15.4, 15)
    line.lineTo(17.5, 15)
    line.cubicTo(20, 15, 21.5, 13.4, 21.5, 11)
    line.cubicTo(21.5, 6.4, 17.3, 3, 12, 3)
    for x, y in ((7, 12), (9, 7.6), (14, 6.8), (17.6, 10)):
        dots.addEllipse(QPointF(x, y), 1.35, 1.35)
    return line, dots


def _games():
    """A gamepad."""
    line, dots = QPainterPath(), QPainterPath()
    line.addRoundedRect(QRectF(2, 6.5, 20, 11.5), 5.75, 5.75)
    line.addPath(_p((6, 12.25), (10, 12.25)))
    line.addPath(_p((8, 10.25), (8, 14.25)))
    dots.addEllipse(QPointF(15.2, 13.6), 1.3, 1.3)
    dots.addEllipse(QPointF(17.9, 10.9), 1.3, 1.3)
    return line, dots


def _obs():
    """A camera that streams."""
    line, dots = QPainterPath(), QPainterPath()
    line.addRoundedRect(QRectF(2, 6, 13.5, 12), 3, 3)
    line.addPath(_p((15.5, 10.4), (21.5, 7), (21.5, 17), (15.5, 13.6)))
    dots.addEllipse(QPointF(8.75, 12), 2.2, 2.2)
    return line, dots


def _donations():
    line = QPainterPath()
    line.moveTo(12, 20.5)
    line.cubicTo(5, 15.8, 2.5, 12.4, 2.5, 8.8)
    line.cubicTo(2.5, 5.9, 4.7, 3.8, 7.4, 3.8)
    line.cubicTo(9.3, 3.8, 11, 4.8, 12, 6.5)
    line.cubicTo(13, 4.8, 14.7, 3.8, 16.6, 3.8)
    line.cubicTo(19.3, 3.8, 21.5, 5.9, 21.5, 8.8)
    line.cubicTo(21.5, 12.4, 19, 15.8, 12, 20.5)
    return line, QPainterPath()


def _other():
    line = QPainterPath()
    line.addEllipse(QPointF(12, 12), 8, 8)
    return line, QPainterPath()


ICONS = {"Channels": _channels, "Triggers": _triggers, "Appearance": _appearance, "Games": _games,
         "OBS": _obs, "Donations": _donations}            # by the tab's English name


class MainTabBar(QTabBar):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("mainTabs")
        self.setDrawBase(False)
        self.setExpanding(True)
        self.setUsesScrollButtons(False)
        self.setElideMode(Qt.TextElideMode.ElideNone)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._known = (None, (13, []))       # the last _layout()
        self._hover = -1
        self._ring = False                   # keyboard focus ring, not shown for mouse clicks
        self._mark = QRectF()                # where the highlight is now
        self._slide = QVariantAnimation(self)
        self._slide.setDuration(190)
        self._slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._slide.valueChanged.connect(self._slid)
        self.currentChanged.connect(self._go)

    # ── size: the same share of the width for every tab; in a narrow window a long name gets more than a short one ──
    def _layout(self) -> tuple:
        """(text size in px, width of each tab)."""
        n = max(1, self.count())
        par = self.parentWidget()
        full = par.width() if par else self.width()
        names = [self.tabText(i) for i in range(self.count())]
        key = (full, tuple(names), self.font().family())
        if key != self._known[0]:
            edge = 2 * PAD + 4                            # what a tab needs around its name
            size, widths = 13, []
            for size in range(13, 9, -1):
                fm = QFontMetricsF(self._label_font(size))
                need = [fm.horizontalAdvance(t) + edge for t in names]
                if max(need, default=0) <= full / n:
                    widths = [full / n] * n               # all equal
                    break
                if sum(need) <= full or size == 10:
                    more = max(0.0, full - sum(need)) / n
                    widths = [w + more for w in need]
                    break
            ends = [round(sum(widths[:i + 1])) for i in range(len(widths))]
            self._known = (key, (size, [b - a for a, b in zip([0] + ends, ends)]))
        return self._known[1]

    def tabSizeHint(self, i: int) -> QSize:
        widths = self._layout()[1]
        return QSize(max(36, widths[i] if i < len(widths) else 0), HEIGHT + GAP)

    def minimumTabSizeHint(self, _i: int) -> QSize:
        return QSize(36, HEIGHT + GAP)

    def tabInserted(self, i: int):
        super().tabInserted(i)
        if self.tabData(i) is None:
            self.setTabData(i, self.tabText(i))          # the English name: the icon stays after translation

    # ── the sliding highlight ────────────────────────────────────────────────
    def _cell(self, i: int) -> QRectF:
        r = QRectF(self.tabRect(i))
        return QRectF(r.x() + PAD, r.y() + PAD, r.width() - 2 * PAD, HEIGHT - 2 * PAD)

    def _go(self, i: int):
        if i < 0:
            return
        self._slide.stop()
        if self._mark.isEmpty() or not self.isVisible():
            self._mark = QRectF()
            self.update()
            return
        self._slide.setStartValue(QRectF(self._mark))
        self._slide.setEndValue(self._cell(i))
        self._slide.start()

    def _slid(self, r):
        self._mark = QRectF(r)
        self.update()

    def tabLayoutChange(self):
        super().tabLayoutChange()
        self._slide.stop()
        self._mark = QRectF()
        self.update()

    # ── hover and focus ──────────────────────────────────────────────────────
    def _set_hover(self, i: int):
        if i != self._hover:
            self._hover = i
            self.update()

    def mouseMoveEvent(self, e):
        super().mouseMoveEvent(e)
        self._set_hover(self.tabAt(e.position().toPoint()))

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self._set_hover(-1)

    def focusInEvent(self, e):
        self._ring = e.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)
        super().focusInEvent(e)
        self.update()

    def focusOutEvent(self, e):
        self._ring = False
        super().focusOutEvent(e)
        self.update()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.Type.LayoutDirectionChange, QEvent.Type.FontChange):
            self._mark = QRectF()
            self.update()

    # ── painting ─────────────────────────────────────────────────────────────
    def _label_font(self, px: int) -> QFont:
        f = QFont(self.font())
        f.setWeight(QFont.Weight.DemiBold)
        f.setPixelSize(px)
        return f

    def paintEvent(self, _e):
        if not self.count():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QColor(theme.CARD))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, HEIGHT - 1), 14, 14)

        cur = self.currentIndex()
        if self._mark.isEmpty() and cur >= 0:
            self._mark = self._cell(cur)
        if 0 <= self._hover < self.count() and self._hover != cur:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.CARD_HI))
            p.drawRoundedRect(self._cell(self._hover), 11, 11)
        g = QLinearGradient(self._mark.topLeft(), self._mark.bottomRight())
        g.setColorAt(0, QColor("#7c5cff"))
        g.setColorAt(1, QColor("#8b35e8"))
        p.setPen(QPen(QColor(255, 255, 255, 46), 1))
        p.setBrush(g)
        p.drawRoundedRect(self._mark.adjusted(0.5, 0.5, -0.5, -0.5), 11, 11)
        if self._ring and self.hasFocus():
            p.setPen(QPen(QColor("white"), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(self._mark.adjusted(2.5, 2.5, -2.5, -2.5), 9, 9)

        font = self._label_font(self._layout()[0])
        for i in range(self.count()):
            cell = self._cell(i)
            col = QColor("white" if i == cur else theme.TEXT if i == self._hover else "#aab0c6")
            line, dots = ICONS.get(self.tabData(i), _other)()
            p.save()
            p.translate(cell.center().x() - 12, cell.y() + 7)
            p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(line)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawPath(dots)
            p.restore()
            p.setFont(font)
            p.setPen(col)
            p.drawText(QRectF(cell.x(), cell.y() + 33, cell.width(), cell.height() - 35),
                       Qt.AlignmentFlag.AlignCenter, self.tabText(i))
        p.end()


class MainTabs(QTabWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTabBar(MainTabBar(self))
        self.setDocumentMode(True)           # the bar takes the full width
