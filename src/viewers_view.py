"""Live viewer count: a total chip and one chip per site, numbers that glide to new values,
colours taken from the chat theme.  Used above the chat, in the chat overlay, and in separate
floating "viewer counter" windows (as many as you like, each with its own options)."""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional

from PyQt6.QtCore import QPoint, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QBoxLayout, QLayout, QMenu, QSizePolicy, QVBoxLayout, QWidget

from images import platform_icon

ANIM = 0.7          # seconds for a number to glide to its new value
ORDER = ("twitch", "kick", "youtube", "aparat", "onefa")
NAMES = {"twitch": "Twitch", "kick": "Kick", "youtube": "YouTube", "aparat": "Aparat", "onefa": "OneFa"}
SIZES = ((0.75, "Small"), (1.0, "Normal"), (1.5, "Large"), (2.0, "Huge"), (3.0, "Giant"))


def fmt(n: float) -> str:
    return f"{int(round(n)):,}"


def _lum(c: QColor) -> float:
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c.red()) + 0.7152 * ch(c.green()) + 0.0722 * ch(c.blue())


def _qc(v) -> QColor:
    """QColor from #rgb / #rrggbb / #rrggbbaa (CSS order)."""
    v = str(v or "")
    if len(v) == 9 and v.startswith("#"):
        try:
            return QColor(int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16), int(v[7:9], 16))
        except ValueError:
            pass
    c = QColor(v)
    return c if c.isValid() else QColor("#ffffff")


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


class ViewerTheme:
    """Chip colours from the chat theme: total chip = accent (name colour) gradient, site chips =
    message box colour with the border colour, text in the theme's text colour."""

    def __init__(self, style=None):
        self.total_border: Optional[QColor] = None             # outline of the total chip (None = none)
        self.radius: Optional[float] = None                    # corner radius (None = pill)
        if style is not None and not getattr(style, "viewers_follow_theme", True):
            self._own(style)                                   # the user's own counter colours
            return
        try:
            import pack_render
            cs = (pack_render.counters(getattr(style, "theme_fx", "")) if style is not None else None)
        except Exception:
            cs = None
        accent = QColor(getattr(style, "color_user", "#7cc4ff") or "#7cc4ff")
        border = QColor(getattr(style, "border_color", "#3a4158") or "#3a4158")
        bubble = QColor(getattr(style, "bubble_bg", "#1d2130") or "#1d2130")
        text = QColor(getattr(style, "color_text", "#e6e8ef") or "#e6e8ef")
        alpha = float(getattr(style, "bubble_alpha", 0.88) or 0.88)
        self.accent = accent
        self.accent2 = _mix(accent, border, 0.55) if _lum(border) < _lum(accent) else _mix(accent, QColor("#000"), 0.35)
        mid = _mix(self.accent, self.accent2, 0.5)
        self.on_accent = QColor("#111318") if _lum(mid) > 0.42 else QColor("#ffffff")
        self.chip_bg = QColor(bubble)
        self.chip_bg.setAlphaF(max(0.55, min(1.0, alpha)))
        self.chip_border = QColor(border)
        self.chip_text = text
        self.glow = (getattr(style, "theme_fx", "none") or "none") != "none"     # effect themes: glowing total
        if cs:                                                 # a pack theme's own counter colours
            for key, attr in (("accent", "accent"), ("accent2", "accent2"), ("accent_text", "on_accent"),
                              ("fill", "chip_bg"), ("outline", "chip_border"), ("text", "chip_text")):
                if cs.get(key):
                    setattr(self, attr, _qc(cs[key]))
            if cs.get("total_outline"):
                self.total_border = _qc(cs["total_outline"])
            self.radius = cs.get("radius")
            if cs.get("glow") is not None:
                self.glow = bool(cs["glow"])

    def _own(self, st):
        self.accent = _qc(st.viewers_accent)
        self.accent2 = _qc(st.viewers_accent2)
        self.on_accent = _qc(st.viewers_accent_text)
        self.chip_bg = _qc(st.viewers_fill)
        self.chip_border = _qc(st.viewers_outline)
        self.chip_text = _qc(st.viewers_text)
        self.total_border = _qc(st.viewers_outline)
        self.glow = (getattr(st, "theme_fx", "none") or "none") != "none"

    def css(self) -> dict:
        """The same colours for the OBS page."""
        def rgba(c: QColor):
            return f"rgba({c.red()},{c.green()},{c.blue()},{c.alphaF():.2f})"
        return {"accent": self.accent.name(), "accent2": self.accent2.name(), "on_accent": self.on_accent.name(),
                "chip_bg": rgba(self.chip_bg), "chip_border": rgba(self.chip_border),
                "chip_text": self.chip_text.name(),
                "total_border": rgba(self.total_border) if self.total_border is not None else "transparent",
                "radius": f"{self.radius}px" if self.radius is not None else "999px"}


class _Chip(QWidget):
    """One rounded chip: [live dot + eye] or [logo], the number, and for the total a label."""

    def __init__(self, platform: Optional[str], bar: "ViewerBar"):
        super().__init__(bar)
        self.bar = bar
        self.platform = platform           # None = the total chip
        self.label = ""
        self.shown = 0.0
        self._from = self._to = 0.0
        self._t0 = 0.0
        self._bump = 0.0
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setToolTip(NAMES.get(platform, "") if platform else "")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_value(self, n: int, label: str = ""):
        changed = label != self.label
        self.label = label
        if n == self._to and self._t0:
            if changed:
                self.updateGeometry()
                self.update()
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
        """Advance the animation; True while something is still changing."""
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
        f = QFont(self.bar.font())
        s = self.bar.scale
        f.setPixelSize(max(8, int(round((15 if big else 11) * s))))
        f.setBold(big)
        return f

    def sizeHint(self) -> QSize:
        s = self.bar.scale
        fm = QFontMetricsF(self._font())
        w = (12 + 18 + 7 + 12) * s + fm.horizontalAdvance(fmt(max(self._to, self.shown)))
        if self.label:
            w += 6 * s + QFontMetricsF(self._font(False)).horizontalAdvance(self.label)
        if self.platform is None:
            w += 14 * s                                        # live dot
        m = self._margin()
        return QSize(int(math.ceil(w + 2 * m)), int(round(30 * s + 2 * m)))

    def _margin(self) -> float:
        """Room around the total chip for its glow in effect themes."""
        return 6.0 * self.bar.scale if (self.platform is None and self.bar.theme.glow) else 0.0

    def paintEvent(self, _):
        th, s = self.bar.theme, self.bar.scale
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        m = self._margin()
        r = QRectF(self.rect()).adjusted(0.5 + m, 0.5 + m, -0.5 - m, -0.5 - m)
        path = QPainterPath()
        rad = r.height() / 2 if th.radius is None else min(r.height() / 2, th.radius * s)
        path.addRoundedRect(r, rad, rad)
        total = self.platform is None
        fg = th.on_accent if total else th.chip_text
        if total and th.glow:
            p.setBrush(Qt.BrushStyle.NoBrush)
            for i in range(6, 0, -1):
                c = QColor(th.accent)
                c.setAlphaF(0.16 * (1 - i / 7))
                p.setPen(QPen(c, i * m / 3))
                p.drawPath(path)
        if total:
            g = QLinearGradient(r.topLeft(), r.topRight())
            g.setColorAt(0, th.accent)
            g.setColorAt(1, th.accent2)
            p.fillPath(path, g)
            if th.total_border is not None:
                p.setPen(QPen(th.total_border, 1.2))
                p.drawPath(path)
        else:
            p.fillPath(path, th.chip_bg)
            p.setPen(QPen(th.chip_border, 1))
            p.drawPath(path)
        if self._bump:                                         # short glow when the number changes
            a = max(0.0, 1 - (time.time() - self._bump) / 0.5)
            if a > 0:
                c = QColor(fg)
                c.setAlpha(int(120 * a))
                p.setPen(QPen(c, 2))
                p.drawPath(path)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        x = 12.0 * s + m
        cy = r.center().y()
        ic = 18.0 * s
        items: List[tuple] = []
        if total:
            items += [("dot", 8.0 * s), ("gap", 6.0 * s), ("eye", ic)]
        else:
            items.append(("logo", ic))
        items.append(("gap", 7.0 * s))
        num = fmt(self.shown)
        items.append(("num", QFontMetricsF(self._font()).horizontalAdvance(num)))
        if self.label:
            items += [("gap", 6.0 * s), ("lbl", QFontMetricsF(self._font(False)).horizontalAdvance(self.label))]
        if rtl:
            items.reverse()
        for kind, w in items:
            if kind == "dot":
                pulse = 0.5 + 0.5 * math.sin(time.time() * 4)
                halo = QColor(fg)
                halo.setAlpha(int(70 + 60 * pulse))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(halo)
                p.drawEllipse(QRectF(x - 2 * s, cy - 6 * s, 12 * s, 12 * s))
                p.setBrush(fg)
                p.drawEllipse(QRectF(x, cy - 4 * s, 8 * s, 8 * s))
            elif kind == "eye":
                self._eye(p, QRectF(x, cy - ic / 2, ic, ic), fg, s)
            elif kind == "logo":
                pm = platform_icon(self.platform or "", int(round(ic)))
                p.drawPixmap(QRectF(x, cy - ic / 2, ic, ic), pm, QRectF(pm.rect()))
            elif kind == "num":
                p.setFont(self._font())
                p.setPen(fg)
                p.drawText(QRectF(x, r.top(), w + 2, r.height()), Qt.AlignmentFlag.AlignVCenter, num)
            elif kind == "lbl":
                p.setFont(self._font(False))
                c = QColor(fg)
                c.setAlpha(215)
                p.setPen(c)
                p.drawText(QRectF(x, r.top() + 1, w + 2, r.height()), Qt.AlignmentFlag.AlignVCenter, self.label)
            x += w
        p.end()

    @staticmethod
    def _eye(p: QPainter, r: QRectF, c: QColor, s: float):
        p.save()
        p.setPen(QPen(c, 1.8 * s))
        p.setBrush(Qt.BrushStyle.NoBrush)
        eye = QPainterPath()
        eye.moveTo(r.left(), r.center().y())
        eye.quadTo(r.center().x(), r.top() - 1, r.right(), r.center().y())
        eye.quadTo(r.center().x(), r.bottom() + 1, r.left(), r.center().y())
        p.drawPath(eye)
        p.setBrush(c)
        p.drawEllipse(r.center(), 3.2 * s, 3.2 * s)
        p.restore()


class ViewerBar(QWidget):
    """``set_data(per_site, show_total, sites, label)``.

    *per_site* has every site's viewers; the total is always their sum.  *sites* says which
    site chips to show (empty = only the total).  Hides itself when there is nothing to show
    unless ``keep_visible`` is set (floating windows stay visible with 0).
    """

    ORDER = ORDER

    def __init__(self, parent=None, vertical: bool = False, scale: float = 1.0, keep_visible: bool = False):
        super().__init__(parent)
        self.scale = scale
        self.theme = ViewerTheme()
        self.keep_visible = keep_visible
        self._lay = QBoxLayout(QBoxLayout.Direction.TopToBottom if vertical else QBoxLayout.Direction.LeftToRight, self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(int(6 * scale))
        self._total = _Chip(None, self)
        self._lay.addWidget(self._total)
        self._chips: Dict[str, _Chip] = {}
        for pf in ORDER:
            c = _Chip(pf, self)
            c.hide()
            self._chips[pf] = c
            self._lay.addWidget(c)
        self._stretch = not vertical
        if self._stretch:
            self._lay.addStretch()
        self.set_vertical(vertical)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)
        if not keep_visible:
            self.hide()

    # options ---------------------------------------------------------------
    def set_theme(self, style):
        self.theme = ViewerTheme(style)
        for c in self._all():
            c.updateGeometry()
            c.update()

    def set_scale(self, scale: float):
        self.scale = scale
        self._lay.setSpacing(int(6 * scale))
        for c in self._all():
            c.updateGeometry()
            c.update()

    def set_vertical(self, vertical: bool):
        self._lay.setDirection(QBoxLayout.Direction.TopToBottom if vertical else QBoxLayout.Direction.LeftToRight)
        align = Qt.AlignmentFlag.AlignLeft if vertical else Qt.AlignmentFlag.AlignVCenter
        for c in self._all():
            self._lay.setAlignment(c, align)

    # data ------------------------------------------------------------------
    def set_data(self, per_site: Dict[str, int], show_total: bool = True, sites=(), label: str = "viewers"):
        have = bool(per_site)
        tot_vis = show_total and (have or self.keep_visible)
        self._total.setVisible(tot_vis)
        if tot_vis:
            self._total.set_value(sum(per_site.values()), label)
        any_chip = False
        for pf, chip in self._chips.items():
            if pf in per_site and pf in sites:
                chip.set_value(per_site[pf])
                chip.show()
                any_chip = True
            else:
                chip.hide()
        self.setVisible(self.keep_visible or tot_vis or any_chip)

    def total_text(self) -> str:
        return fmt(self._total._to) if self._total.isVisible() else ""

    def visible_sites(self) -> List[str]:
        return [pf for pf, c in self._chips.items() if not c.isHidden()]

    def _all(self):
        return [self._total, *self._chips.values()]

    def _tick(self):
        if not self.isVisible():
            return
        for c in self._all():
            if not c.isHidden() and c.step():
                c.updateGeometry()
        if not self._total.isHidden():
            self._total.update()                                # live dot pulse


class ViewerWindow(QWidget):
    """A floating viewer counter on top of every window.  Drag to move; right-click for its
    options (total, sites, layout, size, lock / click-through, close).  ``changed`` asks the
    app to save; ``closed`` tells it the window is gone."""

    changed = pyqtSignal()
    closed = pyqtSignal(object)

    def __init__(self, cfg: Optional[dict] = None, tr=lambda s: s):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("RetChat viewers")
        self.tr_ = tr
        c = dict(cfg or {})
        self.cfg = {"total": bool(c.get("total", True)), "sites": list(c.get("sites", list(ORDER))),
                    "vertical": bool(c.get("vertical", False)), "scale": float(c.get("scale", 1.5)),
                    "locked": bool(c.get("locked", False)), "pos": c.get("pos")}
        # "follow": use the app's Viewer count settings (total / each site / which sites).  It turns off
        # when total or sites are changed from this counter's own menu.  Counters saved before this
        # option existed follow the app unless they had been changed from the defaults.
        if "follow" in c:
            self.cfg["follow"] = bool(c["follow"])
        else:
            self.cfg["follow"] = self.cfg["total"] and self.cfg["sites"] == list(ORDER)
        self._app = (True, list(ORDER))                 # the app's (show total, sites to show)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)   # window follows the chips' size
        self.bar = ViewerBar(self, self.cfg["vertical"], self.cfg["scale"], keep_visible=True)
        lay.addWidget(self.bar)
        self._drag: Optional[QPoint] = None
        self._per: Dict[str, int] = {}
        self._label = "viewers"
        if self.cfg["pos"]:
            self.move(*self.cfg["pos"])
        self._apply_lock(self.cfg["locked"], show=False)

    # data / looks ----------------------------------------------------------
    def set_app_options(self, show_total: bool, sites):
        """The app's Viewer count settings; used while this counter follows the app."""
        self._app = (bool(show_total), list(sites))

    def options(self):
        """(show total, sites) this counter uses right now."""
        if self.cfg.get("follow", True):
            return self._app
        return self.cfg["total"], self.cfg["sites"]

    def set_data(self, per_site: Dict[str, int], label: str):
        self._per, self._label = dict(per_site), label
        total, sites = self.options()
        self.bar.set_data(self._per, total, sites, label)
        if not total and not self.bar.visible_sites():
            self.bar.set_data(self._per, True, (), label)      # never an empty, invisible window

    def _own(self):
        """Total / sites were changed from this counter's menu: stop following the app."""
        if self.cfg.get("follow", True):
            self.cfg["total"], self.cfg["sites"] = self._app[0], list(self._app[1])
            self.cfg["follow"] = False

    def set_theme(self, style):
        self.bar.set_theme(style)

    def _redo(self):
        self.bar.set_vertical(self.cfg["vertical"])
        self.bar.set_scale(self.cfg["scale"])
        self.set_data(self._per, self._label)
        self.changed.emit()

    # lock = click-through ---------------------------------------------------
    def _apply_lock(self, locked: bool, show: bool = True):
        self.cfg["locked"] = locked
        pos = self.pos()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, locked)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.move(pos)
        if show:
            self.show()
        self.update()

    def set_locked(self, locked: bool):
        self._apply_lock(locked)
        self.changed.emit()

    # mouse (drag the chips to move; right-click for options) -----------------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.cfg["pos"] = [self.x(), self.y()]
            self.changed.emit()

    def contextMenuEvent(self, e):
        T = self.tr_
        m = QMenu(self)

        def check(text, on, fn):
            a = QAction(T(text), m)
            a.setCheckable(True)
            a.setChecked(on)
            a.toggled.connect(fn)
            return a
        m.addAction(check("Same as the app (Appearance ▸ Viewer count)", self.cfg.get("follow", True),
                          lambda on: (self.cfg.update(follow=on), self._redo())))
        cur_total, cur_sites = self.options()
        m.addAction(check("Show the total", cur_total,
                          lambda on: (self._own(), self.cfg.update(total=on), self._redo())))
        sm = m.addMenu(T("Sites"))
        for pf in ORDER:
            a = QAction(NAMES[pf], sm)
            a.setCheckable(True)
            a.setChecked(pf in cur_sites)

            def tog(on, pf=pf):
                self._own()
                s = [x for x in self.cfg["sites"] if x != pf] + ([pf] if on else [])
                self.cfg["sites"] = [x for x in ORDER if x in s]
                self._redo()
            a.toggled.connect(tog)
            sm.addAction(a)
        lm = m.addMenu(T("Layout"))
        for vert, text in ((False, "Row"), (True, "Column")):
            a = QAction(T(text), lm)
            a.setCheckable(True)
            a.setChecked(self.cfg["vertical"] == vert)
            a.triggered.connect(lambda _=False, v=vert: (self.cfg.update(vertical=v), self._redo()))
            lm.addAction(a)
        zm = m.addMenu(T("Size"))
        for sc, text in SIZES:
            a = QAction(T(text), zm)
            a.setCheckable(True)
            a.setChecked(abs(self.cfg["scale"] - sc) < 0.01)
            a.triggered.connect(lambda _=False, s=sc: (self.cfg.update(scale=s), self._redo()))
            zm.addAction(a)
        m.addSeparator()
        m.addAction(check("Lock (clicks go through)", self.cfg["locked"], self.set_locked))
        close = QAction(T("Close this viewer counter"), m)
        close.triggered.connect(self.close)
        m.addAction(close)
        m.exec(e.globalPos())

    def closeEvent(self, e):
        self.closed.emit(self)
        super().closeEvent(e)

    def to_cfg(self) -> dict:
        self.cfg["pos"] = [self.x(), self.y()]
        return dict(self.cfg)
