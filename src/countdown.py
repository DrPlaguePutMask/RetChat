"""On-screen countdown for trigger actions that last a while ("keyboard blocked, 7 s left").

A see-through, click-through, always-on-top window on one monitor, only there while something counts down.  It is
drawn in the chat theme's bar look (bar_look.spec): the same colours, texture, font and glow as the trigger bars.
Two looks: a ring with the number inside, or a bar that empties.  Several countdowns show next to / above each other.
Beside it a little character shows what is blocked (block_art.py), and the text says who set it off.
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
import block_art
import block_help
from i18n import T

LOOKS = {"ring": "Ring", "bar": "Bar"}
PLACES = {"top": "Top", "center": "Center", "bottom": "Bottom", "top_left": "Top left", "top_right": "Top right",
          "bottom_left": "Bottom left", "bottom_right": "Bottom right"}
FADE_IN, FADE_OUT = 0.22, 0.40
EDGE = 36                       # px between the countdown and the edge of the screen
LAST = 3.0                      # the last seconds pulse
WHO_MAX = 22                    # letters of a name that are shown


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


def name_ink(c: QColor, ground: QColor, ink: QColor) -> QColor:
    """The theme's colour for the name, as far towards the plain ink as it takes to read it easily."""
    for n in range(11):
        x = QColor.fromRgbF(*(u + (v - u) * n / 10 for u, v in zip(c.getRgbF()[:3], ink.getRgbF()[:3])))
        if _contrast(x, ground) >= 5:
            return x
    return ink


class Item:
    """One thing that counts down."""

    def __init__(self, key: str, icon: str, text: str, secs: float, now: float, who: str = "", keys=()):
        self.key, self.icon, self.text, self.who, self.keys = key, icon, text, who, list(keys)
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
    def start(self, key: str, icon: str, text: str, secs: float, who: str = "", keys=()):
        """Count *secs* down.  The same *key* again (the keyboard blocked once more): the later end counts, and the
        last one who did it is named.  *keys*: the blocked keys, for the character."""
        if secs < 0.5:
            return
        now = time.time()
        for it in self.items:
            if it.key == key and it.gone is None:
                if now + secs > it.until:
                    it.until, it.total = now + secs, secs
                it.text, it.who = text, who
                break
        else:
            self.items.append(Item(key, icon, text, secs, now, who, keys))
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
        if self.helper is not None:
            self.helper.warm()                           # its pictures are loaded one by one before it runs in
        out = (block_art.OUT_HELP if self.helper else block_art.OUT) if self.style_.timer_anim else FADE_OUT
        self.items = [it for it in self.items if it.gone is None or now - it.gone < out]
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
        self._timer.setInterval(16 if style.timer_anim else 33)
        self.helper = block_help.of_theme(style) if style.timer_anim else None     # the theme's character comes to help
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
        k, art = self._k(), self.style_.timer_anim
        if self.style_.timer_look == "bar":
            w, h = 340 * k + 2 * 18 * k, 34 * k + 2 * 12 * k
            return (w + (92 + self._more(0.72)) * k, max(h, 104 * k)) if art else (w, h)
        w, h = (128 + (138 + self._more() if art else 0)) * k, 128 * k
        pill = self._pill(it)
        if pill:
            w, h = max(w, pill[0]), h + 8 * k + pill[1]
        return w + 2 * 18 * k, h + 2 * 18 * k

    def _room(self) -> int:
        """Empty space above everything, for a character that jumps on what is blocked (it moves nothing)."""
        return math.ceil(58 * self._k() * (0.74 if self.style_.timer_look == "bar" else 1.0)) if self.helper else 0

    def _more(self, s: float = 1.0) -> float:
        """Extra room for the theme's character."""
        return block_art.MORE * s if self.helper else 0.0

    def _who(self, it: Item) -> str:
        """"by Ali", or "" (switched off, or nobody is known: a test)."""
        name = " ".join(str(it.who or "").split())
        if not name or not self.style_.timer_who:
            return ""
        return T("by {who}").format(who="\u2068" + (name if len(name) <= WHO_MAX else name[:WHO_MAX - 1] + "…") + "\u2069")

    def _pill(self, it: Item) -> tuple:
        """(width, height, [(text, size)]) of the text under the ring, () without any."""
        k = self._k()
        lines = ([(self._label(it), 15)] if self.style_.timer_label else []) + \
                ([(self._who(it), 13)] if self._who(it) else [])
        if not lines:
            return ()
        w = max(QFontMetricsF(self._font(s * k)).horizontalAdvance(t) for t, s in lines) + 28 * k
        return w, (28 if len(lines) == 1 else 46) * k, lines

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
        new = QRect(int(x), int(y) - self._room(), w, h + self._room())
        if new != self.geometry():
            self.setGeometry(new)

    # ── painting ─────────────────────────────────────────────────────────────
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.draw(p, time.time())
        p.end()

    def draw(self, p: QPainter, now: float):
        x, y = 0.0, float(self._room())
        bar = self.style_.timer_look == "bar"
        for n, it in enumerate(self.items):
            i = self.use[n % len(self.use)]
            w, h = self._cell(it)
            cell, k = QRectF(x, y, w, h), self._k()
            p.save()
            p.setOpacity(it.alpha(now))
            if bar:
                more = self._more(0.72)
                box = QRectF(cell.x() + 10 * k, cell.center().y() - 46 * k, (98 + more) * k, 92 * k)
                self._bar(p, cell.adjusted((92 + more) * k, (h - 58 * k) / 2, 0, -(h - 58 * k) / 2)
                          if self.style_.timer_anim else cell, it, i, now)
                y += h
            else:
                more = self._more()
                box = QRectF(cell.center().x() - (133 + more / 2) * k, cell.top() + 18 * k, (132 + more) * k, 128 * k)
                self._ring(p, cell, it, i, now)
                x += w
            p.restore()
            if self.style_.timer_anim:                   # after the end it stays a moment longer than the timer
                import pack_render as pr
                c1, c2 = (QColor(pr._c(c)) for c in bar_look.colors(self.spec, i))
                gone = None if it.gone is None else now - it.gone
                block_art.paint(p, box, it.icon, it.keys, now - it.born, max(0.0, it.until - (it.gone or now)), gone, c1, c2,
                                self.helper)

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
        parts = ([it.text] if self.style_.timer_label else []) + ([self._who(it)] if self._who(it) else [])
        number = [f"\u2068{clock(left)}\u2069"] if it.gone is None else []      # no "0" while it fades out
        text = "  ·  ".join(([" ".join(parts)] if parts else []) + number)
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
        ring = QRectF(cell.center().x() + ((5 + self._more() / 2) * k if self.style_.timer_anim else -d / 2), cell.top() + 18 * k, d, d)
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
        text = clock(left) if it.gone is None else ""    # no "0" while it fades out
        px = (46 if len(text) < 3 else 32) * k * (1 + 0.10 * beat)
        p.setFont(self._font(px))
        p.setPen(col)
        p.drawText(QRectF(cx - d / 2, cy - 20 * k, d, 56 * k), Qt.AlignmentFlag.AlignCenter, text)
        under = self._pill(it)
        if under:
            w, h, lines = under
            pill = QRectF(cell.center().x() - w / 2, ring.bottom() + 8 * k, w, h)
            path = bar_look.shape_path(pill, s["shape"])
            p.fillPath(path, track)
            p.setPen(QPen(bc, max(1.0, k)))
            p.drawPath(path)
            for n, (label, size) in enumerate(lines):
                p.setFont(self._font(size * k))
                if len(lines) == 2:
                    at = QRectF(pill.x(), pill.y() + (4 if n == 0 else 23) * k, w, 20 * k)
                else:
                    at = pill
                p.setPen(col if n == 0 and self.style_.timer_label else name_ink(c1, track, col))
                p.drawText(at, Qt.AlignmentFlag.AlignCenter, label)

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
        names = split_keys(key)
        mouse = names and all(n.lower().startswith(("mouse", "wheel")) for n in names)       # only mouse buttons
        return {"key": f"block:key:{keys.lower()}", "icon": "mouse" if mouse else "key",
                "text": T("{keys} blocked").format(keys=keys), "keys": names}
    if action == "block_keyboard":
        return {"key": "block:keyboard", "icon": "keyboard", "text": T("Keyboard blocked")}
    if action == "block_mouse":
        return {"key": "block:mouse", "icon": "mouse", "text": T("Mouse blocked")}
    if action == "shutdown":
        return {"key": "shutdown", "icon": "power", "text": T("PC shuts down")}
    return {}
