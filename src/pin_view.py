"""The pinned message in the app and the overlay (pins.py has the rules, obs_pin.py the OBS page's twin).

Three looks: "theme" – the message in the chat theme's own box, only bolder; "banner" – one wide bar; "note" – a paper
note with a pushpin.  The card sits inside ChatView, above or below the messages."""

from __future__ import annotations

import copy
import math
import time
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import (QAbstractTextDocumentLayout, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath,
                         QPalette, QPen, QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import QMenu, QSizePolicy, QWidget

import glass
import i18n
import pins
from chat_view import ChatView
from i18n import T

ENTER, LEAVE = 0.45, 0.3
ANIMS = ("drop", "slide", "pop", "fade", "none")
BAR = 9                                # room for the line that shows the time left


def ease_out(k: float) -> float:
    return 1 - (1 - k) ** 3


def back(k: float) -> float:
    return 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2


def pin_shape() -> QPainterPath:
    """A little pin in a 20 × 20 field around (0, 0) – the OBS page draws the same (obs_pin.PIN_SVG)."""
    p = QPainterPath()
    p.setFillRule(Qt.FillRule.WindingFill)
    p.addRoundedRect(QRectF(-5, -10, 10, 3.4), 1.4, 1.4)
    p.addPolygon(QPolygonF([QPointF(-3, -7), QPointF(3, -7), QPointF(3.9, -1), QPointF(-3.9, -1), QPointF(-3, -7)]))
    p.addRoundedRect(QRectF(-6.4, -1.4, 12.8, 3), 1.4, 1.4)
    p.addPolygon(QPolygonF([QPointF(-1, 1.4), QPointF(1, 1.4), QPointF(0, 10), QPointF(-1, 1.4)]))
    return p.simplified()


def draw_pin(p: QPainter, x: float, y: float, size: float, c: QColor, tilt: float = 35):
    p.save()
    p.translate(x + size / 2, y + size / 2)
    p.rotate(tilt)
    p.scale(size / 20, size / 20)
    p.fillPath(pin_shape(), c)
    p.restore()


class _Message(ChatView):
    """Builds and draws the one pinned message with the chat's own code; it is never a window or a visible part itself."""

    def __init__(self, images, card: "PinCard"):
        self.card = card
        self.extra = 0
        super().__init__(images, copy.copy(card.host.style_), None, False)
        self.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)

    def isVisible(self):                                   # GIF emotes move while the card is seen
        return self.card.isVisible()

    def devicePixelRatioF(self):
        return self.card.devicePixelRatioF()

    def _avail(self):
        return float(max(120, self.card.width() if self.card else 300))

    def in_view(self, x, y):
        o = self.card.pos()
        return QPointF(o.x() + x, o.y() + y)

    def _layout_item(self, it, avail):
        """Like in the chat, but as wide as the chat, with room for the time line."""
        super()._layout_item(it, avail)
        if self.style_.layout != "bubbles":
            return
        side = 0.0 if it.ax is None else self._av_size() + 8
        full = avail - 2 * self.SIDE - side
        px, _py = self._pads(it)
        it.doc.setTextWidth(full - 2 * px - self._sp_w(it))
        it.w = full
        it.h += self.extra
        if self._shape and self._shape["tab"].get("full"):
            it.tw = full
        it.x = self.SIDE if it.rtl or it.ax is None else self.SIDE + side
        it.shp = it.gdeco = it.cache = None


class PinCard(QWidget):
    def __init__(self, host: ChatView):
        super().__init__(host)
        self.host = host
        self.on_unpin = None                   # app window: callback() – the tag turns into "Unpin" under the mouse
        self.pin: Optional[pins.Pin] = None
        self._msg: Optional[_Message] = None
        self._born, self._gone = 0.0, 0.0
        self.on_height = None                  # Appearance ▸ Pin: callback(height)
        self._hover = False
        self._tag = QRectF()
        self._doc = (None, QPointF())          # the text and where it stands (for links)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.setFixedHeight(0)
        self.hide()

    # ── what is pinned ──
    def set_pin(self, pin: Optional[pins.Pin]):
        if pin is None:
            if self.pin is not None and not self._gone:
                self._gone = time.time()
                self._timer.start(16)
            return
        new = self.pin is None or self._gone or pin is not self.pin
        self.pin, self._gone = pin, 0.0
        if new:
            self._born, self._hover = time.time(), False
        self.show()
        self.restyle()
        self._timer.start(16)

    def restyle(self):
        """The style, the size or the pin changed."""
        if self.pin is None:
            return
        st = self.host.style_
        self.look, self.col = pins.style_of(st), {k: QColor(v) for k, v in pins.colours(st).items()}
        s = copy.copy(st)
        s.font_size = max(8, round(st.font_size * st.pin_scale / 100))
        s.fade_after, s.show_history, s.effects, s.highlight_triggers, s.show_bots = 0.0, True, {}, False, True
        s.bg_alpha, s.show_time, s.max_messages = 0.0, False, 5
        s.show_avatars = st.show_avatars and st.pin_avatar
        if self.look == "theme":
            s.layout = "bubbles"
            if not glass.is_glass(st):
                s.bubble_alpha = max(0.85, st.bubble_alpha)
        else:                                              # only its text is used: name + words in one line
            s.layout, s.theme_fx, s.theme_key, s.show_avatars = "compact", "none", "", False
            s.shape_source, s.theme_font, s.border_width, s.line_gap = "theme", st.theme_font, 0, 0
            if self.look == "note":
                s.color_text, s.color_user, s.use_user_colors = self.col["pen"].name(), self.col["penname"].name(), False
                s.color_reply = self.col["penname"].name()
                s.show_platform = s.show_badges = False
        if self._msg is None:
            self._msg = _Message(self.host.images, self)
            self.host.images.ready.connect(lambda _u: self.update())
        m = self._msg
        m.extra = BAR if self.look == "theme" and self._timed() else 0
        m.style_ = s
        m.backdrop = None
        m.apply_style()
        m.backdrop = self.host.backdrop
        m._msgs = [pins.shown(self.pin.msg)]
        self._layout()

    def _layout(self):
        if self.pin is None or self._msg is None:
            return
        m = self._msg
        m.rerender()
        if not m._items:
            return
        it = m._items[0]
        it.anim = False
        if self.look == "theme":
            m._layout_item(it, m._avail())
            it.y = it.yd = 12.0 + (18 if self._above(it) else 0)
            h = it.y + it.h + 10
        else:
            mx = 62 if self.look == "banner" else 76
            it.doc.setTextWidth(max(60.0, self.width() - mx))
            h = it.doc.size().height() + (it.rh + m.REPLY_GAP if it.rh else 0) + (56 + 10 if self.look == "banner" else 56 + 30)
        self._item = it
        if self.height() != math.ceil(h):
            self.setFixedHeight(math.ceil(h))
            self.host.room_changed()
        if self.on_height:
            self.on_height(self.height())
        self.updateGeometry()
        self.update()

    def _above(self, it) -> bool:
        """Is there too little room next to the name for even the shortest tag?  Then it stands above the box."""
        full = self._one_piece()
        return (it.w - (it.hw if full else it.tw)) < 74

    def _one_piece(self) -> bool:
        m = self._msg
        return glass.is_glass(self.host.style_) or bool(m._shape and m._shape["tab"].get("full"))

    def _timed(self) -> bool:
        return bool(self.host.style_.pin_time and self.pin and self.pin.secs)

    def sizeHint(self):
        return QSize(200, self.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.pin is not None and e.size().width() != e.oldSize().width():
            self._layout()

    # ── time ──
    def _tick(self):
        now = time.time()
        if self._gone:
            if now - self._gone >= LEAVE:
                self._timer.stop()
                self.pin, self._gone = None, 0.0
                self.setFixedHeight(0)
                self.hide()
                self.host.room_changed()
                return
        elif now - self._born > 2.6:
            if self._timer.interval() != 50:
                self._timer.setInterval(50)
        self.update()

    def _show(self):
        """(how far it has come in 0-1, opacity)"""
        now = time.time()
        k = min(1.0, (now - self._born) / ENTER) if self.host.style_.pin_anim != "none" else 1.0
        out = max(0.0, 1 - (now - self._gone) / LEAVE) if self._gone else 1.0
        return k, min(1.0, k * 1.8) * out

    def _glow(self) -> float:
        age = time.time() - self._born
        return self.host.style_.pin_glow / 100 * (1 + 0.8 * abs(math.sin(age * math.pi / 0.8)) if age < 2.4 else 1.0)

    # ── mouse (app window only) ──
    def mouseMoveEvent(self, e):
        over = bool(self.on_unpin) and self._tag.adjusted(-4, -4, 4, 4).contains(e.position())
        if over != self._hover:
            self._hover = over
            self.update()
        self.setCursor(Qt.CursorShape.PointingHandCursor if over or self._link(e.position()) else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, _):
        self._hover = False
        self.update()

    def _link(self, pos: QPointF) -> Optional[str]:
        d, o = self._doc
        return d.documentLayout().anchorAt(pos - o) or None if d is not None and self.host.main else None

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if self._hover and self.on_unpin:
                self.on_unpin()
                return
            href = self._link(e.position())
            if href:
                self.host.open_link(href)
                return
        super().mousePressEvent(e)

    def contextMenuEvent(self, e):
        if not self.host.main or self.pin is None or not self.on_unpin:
            return
        m = self.pin.msg
        menu = QMenu(self)
        menu.addAction(T("📌  Unpin"), self.on_unpin)
        menu.addSeparator()
        menu.addAction(T("Copy text"), lambda: self.host.copy(m.get("text", "")))
        menu.exec(e.globalPos())

    # ── drawing ──
    def paintEvent(self, _):
        if self.pin is None or not getattr(self, "_item", None):
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
                         | QPainter.RenderHint.TextAntialiasing)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.LANG == "fa" else Qt.LayoutDirection.LeftToRight)     # the label's own
        k, op = self._show()
        st, w, h = self.host.style_, self.width(), self.height()
        p.setOpacity(op)
        a = st.pin_anim
        if k < 1:
            if a == "drop":
                p.translate(0, (back(k) - 1) * 46 * (1 if st.pin_place != "bottom" else -1))
            elif a == "slide":
                p.translate((ease_out(k) - 1) * 90 * (-1 if self._item.rtl else 1), 0)
            elif a == "pop":
                s = 0.7 + 0.3 * back(k)
                p.translate(w / 2, h / 2)
                p.scale(s, s)
                p.translate(-w / 2, -h / 2)
        {"theme": self._theme, "banner": self._banner, "note": self._note}[self.look](p, w, h)
        p.end()

    @staticmethod
    def _glow_path(p: QPainter, path: QPainterPath, c: QColor, strength: float):
        p.setBrush(Qt.BrushStyle.NoBrush)
        for width, a in ((16, 0.05), (11, 0.09), (7, 0.15), (4, 0.28)):
            q = QColor(c)
            q.setAlphaF(min(1.0, a * strength))
            p.setPen(QPen(q, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)

    def _frac(self) -> float:
        left = self.pin.left()
        return 1.0 if left is None else left / max(1, self.pin.secs)

    def _bar(self, p: QPainter, r: QRectF, c: QColor, rad: float, rtl: bool, back_a: float = 0.25):
        p.setPen(Qt.PenStyle.NoPen)
        q = QColor(c)
        q.setAlphaF(back_a)
        p.setBrush(q)
        p.drawRoundedRect(r, rad, rad)
        p.setBrush(c)
        n = r.width() * self._frac()
        p.drawRoundedRect(QRectF(r.right() - n if rtl else r.x(), r.y(), n, r.height()), rad, rad)

    def _words(self, long: bool = True) -> str:
        by = self.pin.by if self.host.style_.pin_who else ""
        return T("Pinned by {name}").format(name=f"\u2068{by}\u2069") if by and long else by or (T("Pinned") if long else "")

    @staticmethod
    def _font(px: int, weight: int = 700) -> QFont:
        f = QFont("Segoe UI")
        f.setPixelSize(px)
        f.setWeight(QFont.Weight(weight))
        return f

    def _time(self) -> str:
        return pins.clock(self.pin.left()) if self._timed() else ""

    def _tag_pill(self, p: QPainter, room: float, place):
        """"📌 Pinned by Sara  4:32" on the accent colour, shorter when there is little room; under the mouse: "✕ Unpin"."""
        p.setFont(self._font(11))
        fm = QFontMetricsF(p.font())
        rtl, tm = self._item.rtl, self._time()
        tries = [(T("✕  Unpin"), "")] if self._hover else [(self._words(), tm), (self._words(False), tm), ("", tm), (self._words(False), ""), ("", "")]
        for words, clock in tries:
            a, b = fm.horizontalAdvance(words), fm.horizontalAdvance(clock)
            w = 24 + (a + 4 if words else 0) + (b + 6 if clock else 0) + 5
            if w <= room:
                break
        r = self._tag = place(w, 20.0)
        ac, ink = self.col["accent"], self.col["ink"]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ac.lighter(115) if self._hover else ac)
        p.drawRoundedRect(r, 10, 10)
        draw_pin(p, r.right() - 21 if rtl else r.x() + 6, r.y() + 3, 14, ink, -35 if rtl else 35)
        p.setPen(ink)
        v = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute
        left, right = Qt.AlignmentFlag.AlignLeft | v, Qt.AlignmentFlag.AlignRight | v
        inner = QRectF(r.x() + 10, r.y() - 0.5, r.width() - 34, r.height()) if rtl else QRectF(r.x() + 24, r.y() - 0.5, r.width() - 34, r.height())
        p.drawText(inner, right if rtl else left, words)
        if clock:
            q = QColor(ink)
            q.setAlphaF(0.75)
            p.setPen(q)
            p.drawText(inner, left if rtl else right, clock)

    def _theme(self, p: QPainter, w: float, h: float):
        m, it, ac = self._msg, self._item, self.col["accent"]
        tab, body, shape, _tp, body_path = m._shapes(it, it.x, it.yd)
        if self._glow() > 0:
            self._glow_path(p, shape, ac, self._glow())
        st = m.style_
        bub, tabc = QColor(st.bubble_bg), QColor(st.name_bg)
        bub.setAlphaF(max(0.0, min(1.0, st.bubble_alpha)))
        tabc.setAlphaF(max(0.0, min(1.0, st.bubble_alpha)))
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.palette.setColor(QPalette.ColorRole.Text, QColor(st.color_text))
        p.save()
        m.canvas._paint_item(p, it, it.yd, time.time(), (True, bub, tabc, QColor(st.border_color), ctx))
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ac, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
        p.drawPath(shape)
        one, bx = self._one_piece(), shape.boundingRect()
        if self._timed():
            p.save()
            p.setClipPath(shape, Qt.ClipOperation.IntersectClip)
            inset = 16 if glass.is_glass(st) else 10
            self._bar(p, QRectF(body.x() + inset, bx.bottom() - 9, body.width() - 2 * inset, 4), ac, 2, it.rtl)
            p.restore()
        px, py = m._pads(it)
        self._doc = (it.doc, QPointF(it.x + px + (m._sp_w(it) if it.rtl else 0),
                                     it.yd + it.th - 1 + py + (it.rh + m.REPLY_GAP if it.rh else 0)))
        above = self._above(it)
        gap = 12 if glass.is_glass(st) else 8 if one else 4
        room = it.w - 2 * gap if above else it.w - (it.hw if one else it.tw) - gap - 6

        def place(tw, th):
            x = it.x + gap if it.rtl else it.x + it.w - tw - gap
            if above:
                return QRectF(x, it.yd - th - 3, tw, th)
            if one:
                return QRectF(x, it.yd + (6 if glass.is_glass(st) else 0) + (it.th - th) / 2, tw, th)
            return QRectF(x, it.yd + it.th - 1 - th - (3 if it.th > 22 else 1), tw, th)
        self._tag_pill(p, room, place)

    def _label_line(self, p: QPainter, r: QRectF, c: QColor, icon: bool, sep: str = ""):
        """The small line of the banner and the note: who pinned it at the start, the time at the end."""
        rtl, x0 = self._item.rtl, 0.0
        if icon:
            draw_pin(p, r.right() - 16 if rtl else r.x(), r.y() + 1, 16, c, -35 if rtl else 35)
            x0 = 21.0
        words, tm = (T("✕  Unpin"), "") if self._hover else (self._words(), self._time())
        inner = r.adjusted(0 if rtl else x0, 0, -x0 if rtl else 0, 0)
        p.setFont(self._font(11 if icon else 12))
        fm = QFontMetricsF(p.font())
        p.setPen(c)
        v = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute
        a, b = Qt.AlignmentFlag.AlignLeft | v, Qt.AlignmentFlag.AlignRight | v
        tw = fm.horizontalAdvance(tm)
        room = inner.width() - (tw + 12 if tm else 0)
        words = fm.elidedText(words, Qt.TextElideMode.ElideRight, room)
        p.drawText(inner, b if rtl else a, words)
        p.drawText(inner, a if rtl else b, tm)
        n = fm.horizontalAdvance(words) + x0
        self._tag = QRectF(r.right() - n if rtl else r.x(), r.y(), n, r.height())

    def _text(self, p: QPainter, x: float, y: float, colour: QColor):
        it, m = self._item, self._msg
        p.save()
        p.translate(x, y)
        if it.rh:
            m._paint_reply(p, it, it.doc.textWidth())
            p.translate(0, it.rh + m.REPLY_GAP)
            y += it.rh + m.REPLY_GAP
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.palette.setColor(QPalette.ColorRole.Text, colour)
        it.doc.documentLayout().draw(p, ctx)
        p.restore()
        self._doc = (it.doc, QPointF(x, y))

    def _banner(self, p: QPainter, w: float, h: float):
        c, rtl = self.col, self._item.rtl
        r = QRectF(12, 12, w - 24, h - 22)
        pa = QPainterPath()
        pa.addRoundedRect(r, 8, 8)
        if self._glow() > 0:
            self._glow_path(p, pa, c["accent"], self._glow() * 0.7)
        g = QLinearGradient(r.topRight() if rtl else r.topLeft(), r.topLeft() if rtl else r.topRight())
        g.setColorAt(0, c["bg1"])
        g.setColorAt(1, c["bg2"])
        p.fillPath(pa, g)
        p.save()
        p.setClipPath(pa, Qt.ClipOperation.IntersectClip)
        p.fillRect(QRectF(r.right() - 6 if rtl else r.x(), r.y(), 6, r.height()), c["accent"])
        if self._timed():
            self._bar(p, QRectF(r.x(), r.bottom() - 4, r.width(), 4), c["accent"], 0, rtl)
        p.restore()
        x0, x1 = r.x() + (12 if rtl else 18), r.right() - (18 if rtl else 12)
        self._label_line(p, QRectF(x0, r.y() + 8, x1 - x0, 18), c["label"], True)
        self._text(p, x1 - self._item.doc.textWidth() if rtl else x0, r.y() + 29, c["text"])

    def _note(self, p: QPainter, w: float, h: float):
        c, rtl = self.col, self._item.rtl
        r = QRectF(20, 20, w - 40, h - 36)
        p.save()
        p.translate(r.center())
        p.rotate(max(-1.2, -220 / max(1, w)) * (-1 if rtl else 1))
        p.translate(-r.center())
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(7):
            p.setBrush(QColor(0, 0, 0, 16))
            p.drawRoundedRect(r.adjusted(-i + 2, -i + 5, i + 1, i + 4), 6, 6)
        f = 20.0
        if rtl:                                            # the folded corner is where the text ends
            pts = [r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft() + QPointF(f, 0), r.bottomLeft() - QPointF(0, f)]
            fold = [r.bottomLeft() + QPointF(f, 0), r.bottomLeft() - QPointF(0, f), r.bottomLeft() + QPointF(f, -f)]
        else:
            pts = [r.topLeft(), r.topRight(), r.bottomRight() - QPointF(0, f), r.bottomRight() - QPointF(f, 0), r.bottomLeft()]
            fold = [r.bottomRight() - QPointF(0, f), r.bottomRight() - QPointF(f, 0), r.bottomRight() - QPointF(f, f)]
        pa = QPainterPath()
        pa.addPolygon(QPolygonF(pts))
        pa.closeSubpath()
        if self._glow() > 0:
            self._glow_path(p, pa, c["accent"], self._glow() * 0.55)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, c["paper"].lighter(103))
        g.setColorAt(1, c["paper2"])
        p.fillPath(pa, g)
        fo = QPainterPath()
        fo.addPolygon(QPolygonF(fold))
        fo.closeSubpath()
        p.fillPath(fo, c["fold"])
        x0, x1 = r.x() + 18, r.right() - 18
        self._label_line(p, QRectF(x0, r.y() + 11, x1 - x0, 18), c["penname"], False)
        self._text(p, x1 - self._item.doc.textWidth() if rtl else x0, r.y() + 32, c["pen"])
        if self._timed():
            q = QColor(c["penname"])
            q.setAlphaF(0.75)
            self._bar(p, QRectF(x0 + (12 if rtl else 0), r.bottom() - 11, r.width() - 48, 4), q, 2, rtl, 0.18)
        p.restore()
        ac, cx = c["accent"], w / 2                        # the pushpin
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(QPointF(cx + 4, 23), 9, 7)
        g = QRadialGradient(QPointF(cx - 3, 15), 13)
        g.setColorAt(0, ac.lighter(170))
        g.setColorAt(0.5, ac)
        g.setColorAt(1, ac.darker(170))
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, 18), 10, 10)
        p.setBrush(QColor(255, 255, 255, 150))
        p.drawEllipse(QPointF(cx - 3, 14), 2.6, 2.2)
