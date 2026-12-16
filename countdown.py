"""On-screen countdown for trigger actions that last a while ("keyboard blocked, 7 s left").

A see-through, click-through, always-on-top window on one monitor, only there while something counts down.  It is
drawn in the chat theme's bar look (bar_look.spec): the same colours, texture, font and glow as the trigger bars.
Two looks: a ring with the number inside, or a bar that empties.  Several countdowns show next to / above each other.
Games in exclusive full screen draw over every window, so borderless / windowed mode is needed there."""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QFontMetricsF, QGuiApplication, QPainter,
                         QPainterPath, QPen)
from PyQt6.QtWidgets import QWidget

import bar_look

LOOKS = {"ring": "Ring", "bar": "Bar"}
PLACES = {"top": "Top", "center": "Center", "bottom": "Bottom", "top_left": "Top left", "top_right": "Top right",
          "bottom_left": "Bottom left", "bottom_right": "Bottom right"}
FADE_IN, FADE_OUT = 0.22, 0.40
EDGE = 36                       # px between the countdown and the edge of the screen
LAST = 3.0                      # the last seconds pulse


def clock(left: float) -> str:
    """7 → "7", 95 → "1:35"."""
    n = max(0, math.ceil(left - 0.02))
    return str(n) if n < 60 else f"{n // 60}:{n % 60:02d}"


def _contrast(a: QColor, b: QColor) -> float:
    """WCAG contrast of two colours, 1…21."""
    def lum(c):
        return sum(k * (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)
                   for k, x in ((0.2126, c.redF()), (0.7152, c.greenF()), (0.0722, c.blueF())))
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


class Item:
    """One thing that counts down."""

    def __init__(self, key: str, icon: str, text: str, secs: float, now: float):
        self.key, self.icon, self.text = key, icon, text
        self.born, self.until, self.total = now, now + secs, max(0.1, secs)
        self.gone: Optional[float] = None               # when it started to fade out

    def left(self, now: float) -> float:
        return max(0.0, self.until - now)

    def alpha(self, now: float) -> float:
        a = min(1.0, (now - self.born) / FADE_IN)
        return a if self.gone is None else max(0.0, min(a, 1 - (now - self.gone) / FADE_OUT))


class Countdown(QWidget):
    def __init__(self, style):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("RetChat countdown")
        self.items: List[Item] = []
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self.set_style(style)

    # ── what counts down ─────────────────────────────────────────────────────
    def start(self, key: str, icon: str, text: str, secs: float):
        """Count *secs* down.  The same *key* again (the keyboard blocked once more): the later end counts."""
        if secs < 0.5:
            return
        now = time.time()
        for it in self.items:
            if it.key == key and it.gone is None:
                if now + secs > it.until:
                    it.until, it.total = now + secs, secs
                it.text = text
                break
        else:
            self.items.append(Item(key, icon, text, secs, now))
        self._place()
        self.show()
        self._timer.start()

    def stop(self, prefix: str = ""):
        """End every countdown whose key starts with *prefix* (all of them when empty)."""
        now = time.time()
        for it in self.items:
            if it.key.startswith(prefix) and it.gone is None:
                it.gone = now

    def running(self, prefix: str = "") -> bool:
        return any(it.gone is None and it.key.startswith(prefix) for it in self.items)

    def _tick(self):
        now = time.time()
        for it in self.items:
            if it.gone is None and it.until <= now:
                it.gone = now
        n = len(self.items)
        self.items = [it for it in self.items if it.gone is None or now - it.gone < FADE_OUT]
        if not self.items:
            self._timer.stop()
            self.hide()
            return
        if len(self.items) != n:
            self._place()
        self.update()

    # ── look and place ───────────────────────────────────────────────────────
    def set_style(self, style):
        self.style_ = style
        self.spec = bar_look.spec(style, True)           # the theme's look, also when the bars themselves are plain
        self.tex = bar_look.texture_image(self.spec, style)
        # the theme's bar colours that stand out from the dark (or light) ground behind them
        ground = self._solid(self.spec["track"], 1.0)
        n = len(self.spec["palette"])
        self.use = [i for i in range(n) if _contrast(QColor(self._solid(bar_look.colors(self.spec, i)[0], 1.0)), ground) >= 2.2] or [0]
        self.ink = max((QColor("#ffffff"), QColor("#10131a")), key=lambda c: _contrast(c, ground))
        if self.items:
            self._place()
            self.update()

    def _k(self) -> float:
        return max(0.5, min(2.5, int(self.style_.timer_scale) / 100))

    def _font(self, px: float) -> QFont:
        f = QFont(self.spec.get("font") or "Segoe UI")
        f.setPixelSize(max(8, round(px)))
        f.setBold(True)
        if self.spec.get("caps"):
            f.setCapitalization(QFont.Capitalization.AllUppercase)
        return f

    def _cell(self, it: Item) -> tuple:
        """(width, height) of one countdown, with room for its glow."""
        k = self._k()
        if self.style_.timer_look == "bar":
            return 340 * k + 2 * 18 * k, 34 * k + 2 * 12 * k
        w, h = 128 * k, 128 * k
        if self.style_.timer_label:
            w = max(w, QFontMetricsF(self._font(15 * k)).horizontalAdvance(self._label(it)) + 28 * k)
            h += (8 + 28) * k
        return w + 2 * 18 * k, h + 2 * 18 * k

    def _label(self, it: Item) -> str:
        """The text, shortened when someone blocks a very long list of keys."""
        fm = QFontMetricsF(self._font(15 * self._k()))
        return fm.elidedText(it.text, Qt.TextElideMode.ElideRight, 300 * self._k())

    def _place(self):
        cells = [self._cell(it) for it in self.items]
        if not cells:
            return
        if self.style_.timer_look == "bar":
            w, h = max(c[0] for c in cells), sum(c[1] for c in cells)
        else:
            w, h = sum(c[0] for c in cells), max(c[1] for c in cells)
        w, h = math.ceil(w), math.ceil(h)
        screens = QGuiApplication.screens()
        n = int(self.style_.timer_monitor)
        scr = (screens[n] if 0 <= n < len(screens) else QGuiApplication.primaryScreen()).geometry()
        pos = self.style_.timer_pos
        x = (scr.left() + EDGE if "left" in pos else scr.right() + 1 - EDGE - w if "right" in pos
             else scr.left() + (scr.width() - w) // 2)
        y = (scr.top() + EDGE if pos.startswith("top") else scr.bottom() + 1 - EDGE - h if pos.startswith("bottom")
             else scr.top() + (scr.height() - h) // 2)
        new = QRect(int(x), int(y), w, h)
        if new != self.geometry():
            self.setGeometry(new)

    # ── painting ─────────────────────────────────────────────────────────────
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.draw(p, time.time())
        p.end()

    def draw(self, p: QPainter, now: float):
        x = y = 0.0
        bar = self.style_.timer_look == "bar"
        for n, it in enumerate(self.items):
            i = self.use[n % len(self.use)]
            w, h = self._cell(it)
            p.save()
            p.setOpacity(it.alpha(now))
            if bar:
                self._bar(p, QRectF(x, y, w, h), it, i, now)
                y += h
            else:
                self._ring(p, QRectF(x, y, w, h), it, i, now)
                x += w
            p.restore()

    def _beat(self, it: Item, now: float) -> float:
        """0…1, a short beat at the start of each of the last seconds."""
        left = it.left(now)
        if it.gone is not None or left > LAST or it.total <= LAST:
            return 0.0
        return max(0.0, 1 - (math.ceil(left) - left) * 2.2)

    @staticmethod
    def _solid(col: str, least: float) -> QColor:
        import pack_render as pr
        c = QColor(pr._c(col))
        c.setAlphaF(max(least, c.alphaF()))              # a game is behind it: never too see-through to read
        return c

    def _glow(self, p: QPainter, path: QPainterPath, i: int, size: float, power: float):
        import pack_render as pr
        col = QColor(pr._c(self.spec.get("glow_color") or bar_look.colors(self.spec, i)[0]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for n in range(5, 0, -1):
            col.setAlphaF(min(0.30, 0.05 + 0.12 * power) * (1 - n / 6))
            p.setPen(QPen(col, size * n / 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)

    def _bar(self, p: QPainter, cell: QRectF, it: Item, i: int, now: float):
        k, s, beat = self._k(), self.spec, self._beat(it, now)
        r = cell.adjusted(18 * k, 12 * k, -18 * k, -12 * k)
        self._glow(p, bar_look.shape_path(r, s["shape"]), i, 5 * k, float(s.get("glow", 0.5)) + beat)
        left = it.left(now)
        text = f"{it.text}  ·  \u2068{clock(left)}\u2069" if self.style_.timer_label else clock(left)
        fs = 16 * k
        while fs > 8 and QFontMetricsF(self._font(fs)).horizontalAdvance(text) > r.width() - 20 * k:
            fs -= 1
        solid = dict(s, track="#%02x%02x%02x%02x" % self._solid(s["track"], 0.86).getRgb())
        bar_look.paint(p, r, solid, i, left / it.total, beat, text, round(fs), QColor(), self.tex)

    def _ring(self, p: QPainter, cell: QRectF, it: Item, i: int, now: float):
        import pack_render as pr
        k, s, beat = self._k(), self.spec, self._beat(it, now)
        left = it.left(now)
        d = 128 * k
        ring = QRectF(cell.center().x() - d / 2, cell.top() + 18 * k, d, d)
        wide = 11 * k                                    # the ring's thickness
        track = self._solid(s["track"], 0.86)
        # the disc, with the theme's texture faintly on it
        disc = QPainterPath()
        disc.addEllipse(ring)
        self._glow(p, disc, i, 5 * k, float(s.get("glow", 0.5)) + beat)
        p.fillPath(disc, track)
        tex = bar_look.tinted(self.tex, bar_look.ink_on(track.name()))
        if tex is not None:
            p.save()
            p.setClipPath(disc)
            p.setOpacity(p.opacity() * float(s.get("texture_opacity", 0.35)) * 0.3)
            p.fillRect(ring, QBrush(tex))
            p.restore()
        bc = QColor(pr._c(s["border"]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(bc, max(1.0, float(s.get("border_width", 1.2)) * k)))
        p.drawEllipse(ring.adjusted(0.5, 0.5, -0.5, -0.5))
        # the empty ring, and what is left of it: it runs out clockwise from the top
        c1, c2 = (QColor(pr._c(c)) for c in bar_look.colors(s, i))
        inner = ring.adjusted(wide, wide, -wide, -wide)
        groove = QColor(self.ink)
        groove.setAlphaF(0.13)
        p.setPen(QPen(groove, wide))
        p.drawEllipse(inner)
        frac = min(1.0, left / it.total)
        if frac > 0.002:
            g = QConicalGradient(inner.center(), 90)
            g.setColorAt(0, c1)
            g.setColorAt(0.5, c2)
            g.setColorAt(1, c1)
            cap = Qt.PenCapStyle.RoundCap if s["shape"] in ("round", "soft") else Qt.PenCapStyle.FlatCap
            p.setPen(QPen(QBrush(g), wide * (1 + 0.14 * beat), Qt.PenStyle.SolidLine, cap))
            p.drawArc(inner, 90 * 16, round(frac * 360 * 16))
        # icon and number
        col = QColor(self.ink)
        cx, cy = ring.center().x(), ring.center().y()
        self._icon(p, it.icon, QPointF(cx, cy - 27 * k), k, col)
        text = clock(left)
        px = (46 if len(text) < 3 else 32) * k * (1 + 0.10 * beat)
        p.setFont(self._font(px))
        p.setPen(col)
        p.drawText(QRectF(cx - d / 2, cy - 20 * k, d, 56 * k), Qt.AlignmentFlag.AlignCenter, text)
        if self.style_.timer_label:
            font = self._font(15 * k)
            label = self._label(it)
            w = QFontMetricsF(font).horizontalAdvance(label) + 28 * k
            pill = QRectF(cx - w / 2, ring.bottom() + 8 * k, w, 28 * k)
            path = bar_look.shape_path(pill, s["shape"])
            p.fillPath(path, track)
            p.setPen(QPen(bc, max(1.0, k)))
            p.drawPath(path)
            p.setFont(font)
            p.setPen(col)
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, label)

    @staticmethod
    def _icon(p: QPainter, name: str, c: QPointF, k: float, col: QColor):
        """Small drawn icons (the emoji ones look different on every Windows)."""
        p.save()
        p.translate(c)
        p.scale(k, k)
        p.setPen(QPen(col, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if name == "mouse":
            p.drawRoundedRect(QRectF(-6, -9, 12, 18), 6, 6)
            p.drawLine(QPointF(0, -5.5), QPointF(0, -2))
        elif name == "power":
            p.drawArc(QRectF(-7.5, -6.5, 15, 15), 125 * 16, 290 * 16)
            p.drawLine(QPointF(0, -9), QPointF(0, -1))
        elif name == "key":
            p.drawRoundedRect(QRectF(-8.5, -8.5, 17, 17), 4, 4)
            p.drawRoundedRect(QRectF(-5, -6, 10, 9.5), 2.5, 2.5)
        else:
            p.drawRoundedRect(QRectF(-12, -7.5, 24, 15), 3.5, 3.5)
            for x in (-7.5, -2.5, 2.5, 7.5):
                p.drawPoint(QPointF(x, -2.8))
            p.drawLine(QPointF(-5, 3), QPointF(5, 3))
        p.restore()


def for_trigger(action: str, key: str, T) -> Dict[str, str]:
    """What a trigger's countdown says, or {} for actions that don't last."""
    if action == "block_key":
        from input_block import split_keys
        keys = ", ".join(split_keys(key))
        return {"key": f"block:key:{keys.lower()}", "icon": "key", "text": T("{keys} blocked").format(keys=keys)}
    if action == "block_keyboard":
        return {"key": "block:keyboard", "icon": "keyboard", "text": T("Keyboard blocked")}
    if action == "block_mouse":
        return {"key": "block:mouse", "icon": "mouse", "text": T("Mouse blocked")}
    if action == "shutdown":
        return {"key": "shutdown", "icon": "power", "text": T("PC shuts down")}
    return {}
