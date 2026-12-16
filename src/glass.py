"""iOS-style "Liquid Glass" themes, clear and frosted (app side; the OBS twin with the same numbers is obs_glass.py).

Each message is one pane of glass: the picture behind it is bent toward the rim (refraction through a rounded bevel),
optionally blurred, with a lit edge and no grey fill.  Where the picture comes from:

* overlay window – the screen behind it (glass_capture.py);
* OBS page       – screenshots of the source under the chat (obs_link.py);
* main window    – a drawn wallpaper, so the theme can be judged there;
* none of these  – the pane keeps its lit edge and a light sheen ("flat").

The bevel profile follows archisvaze/liquid-glass (https://github.com/archisvaze/liquid-glass, MIT licence,
Copyright (c) 2026 Archis Vaze), the idea of doing it live in PyQt pyglass by neomosh8
(https://github.com/neomosh8/pyglass, MIT licence, Copyright (c) 2026 neomosh8).  No numpy: the bend is drawn as
one-pixel strips, rows first and then columns.
"""

from __future__ import annotations

import math
from collections import OrderedDict
from typing import List, Optional

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import (QBrush, QColor, QConicalGradient, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                         QPixmap, QRadialGradient, QTransform)

NAMES = {"Liquid Glass": "clear", "Liquid Glass frosted": "frost"}        # theme name → kind of glass
M = 26                                                          # room around a message for its shadow
RADIUS, LINE_R = 22.0, 12.0                                     # corners: message, one-line message (compact layout)
BEZEL, THICK, IOR = 18.0, 56.0, 1.5                             # bevel width, glass thickness, refraction index
BLUR = {"clear": 0.0, "frost": 8.0}                             # blur radius in pixels
TAB_PAD, BOX_PAD, LIFT = (17.0, 5.0), (17.0, 6.0), 3.0          # the name sits inside the pane, close to its text
SHADOW = ((34.0, 0.010), (24.0, 0.012), (15.0, 0.016), (8.0, 0.022))     # width, strength – moved down 7 px
GLOW = ((14.0, 0.035), (8.0, 0.05), (4.0, 0.08))                # light gathering along the inside of the edge
RIM = ((0.0, 0.98), (0.22, 0.25), (0.34, 0.12), (0.5, 0.90), (0.72, 0.25), (0.84, 0.12), (1.0, 0.98))  # clockwise from top-left
FLAT = (0.17, 0.05, 0.12, 0.16)                                 # no picture: sheen top / middle / bottom, black under it
DIM_FROM, DIM_BY, DIM_MAX = 0.50, 0.95, 0.42                    # bright picture → darken it a little behind the text
GLINT_EVERY, GLINT_LEN = 9.0, 1.0                               # a light glides over on arrival, then every 9 s


def mode(style) -> Optional[str]:
    """"clear" / "frost" for the glass themes, else None."""
    if (getattr(style, "theme_fx", "none") or "none") != "none":
        return None
    return NAMES.get(getattr(style, "theme_key", ""))


def is_glass(style) -> bool:
    return mode(style) is not None


def outline(w: float, h: float, x: float = 0.0, y: float = 0.0, rad: float = RADIUS) -> QPainterPath:
    p = QPainterPath()
    r = min(rad, w / 2, h / 2)
    p.addRoundedRect(QRectF(x, y, w, h), r, r)
    return p


def shapes(x: float, y: float, w: float, h: float, tw: float, th: float, rtl: bool):
    """Same answer as ChatView._shapes (tab, box, whole outline, tab path, box path) – here all one pane."""
    shape = outline(w, h, x, y)
    return QRectF(x + w - tw if rtl else x, y, tw, th), QRectF(x, y, w, h), shape, QPainterPath(), shape


# ── the bend ──────────────────────────────────────────────────────────────────
def _profile() -> List[float]:
    """How far (px) each pixel of the bevel, counted from the rim, looks toward the middle."""
    eta, out = 1 / IOR, []

    def height(v):
        return (1 - (1 - v) ** 4) ** 0.25
    for i in range(int(BEZEL)):
        v = (i + 0.5) / BEZEL
        d = (height(min(1.0, v + 1e-4)) - height(v)) / 1e-4
        m = math.sqrt(d * d + 1)
        nx, ny = -d / m, -1 / m
        k = 1 - eta * eta * (1 - ny * ny)
        s = math.sqrt(max(0.0, k))
        rx, ry = -(eta * ny + s) * nx, eta - (eta * ny + s) * ny
        out.append(abs(rx * (height(v) * BEZEL + THICK) / ry) * 0.5)
    return out


PROFILE = _profile()


def bend(pic: QImage, x: float, y: float, w: int, h: int) -> QImage:
    """The w×h piece of *pic* at (x, y), seen through the glass."""
    fmt = QImage.Format.Format_ARGB32_Premultiplied
    a = QImage(w, h, fmt)
    a.fill(Qt.GlobalColor.transparent)
    p = QPainter(a)
    b = min(len(PROFILE), h // 2)
    k = min(1.0, (h / 2) / (PROFILE[0] + 1))                     # thin panes bend less, so they never look past the middle
    p.drawImage(QRectF(0, b, w, h - 2 * b), pic, QRectF(x, y + b, w, h - 2 * b))
    for i in range(b):
        s = PROFILE[i] * k
        p.drawImage(QRectF(0, i, w, 1), pic, QRectF(x, y + i + s, w, 1))
        p.drawImage(QRectF(0, h - 1 - i, w, 1), pic, QRectF(x, y + h - 1 - i - s, w, 1))
    p.end()
    c = QImage(a)
    p = QPainter(c)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    b = min(len(PROFILE), w // 2)
    k = min(1.0, (w / 2) / (PROFILE[0] + 1))
    for i in range(b):
        s = PROFILE[i] * k
        p.drawImage(QRectF(i, 0, 1, h), a, QRectF(i + s, 0, 1, h))
        p.drawImage(QRectF(w - 1 - i, 0, 1, h), a, QRectF(w - 1 - i - s, 0, 1, h))
    p.end()
    return c


class Backdrop:
    """The picture behind a chat view, in the view's own pixels, ready for its kind of glass."""

    def __init__(self, img: QImage, kind: str, size: QSize):
        full = img.copy() if img.size() == size else img.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio,
                                                         Qt.TransformationMode.SmoothTransformation)
        small = full.scaled(max(1, size.width() // 24), max(1, size.height() // 24), Qt.AspectRatioMode.IgnoreAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)
        self.small = small.convertToFormat(QImage.Format.Format_Grayscale8)
        r = BLUR[kind]
        if r > 0:                                                # shrink smoothly and grow again = a cheap soft blur
            q = full
            for f in (r * 1.4, r * 0.7):
                q = q.scaled(max(2, round(size.width() / f)), max(2, round(size.height() / f)),
                             Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            full = q.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.img = full
        self.panes: dict = {}

    def dim(self, x, y, w, h) -> float:
        """How much black to lay behind the text so white letters stay readable (0 on a dark picture)."""
        sw, sh, tot, n = self.small.width(), self.small.height(), 0, 0
        for j in range(max(0, int(y / 24)), min(sh, int((y + h) / 24) + 1)):
            for i in range(max(0, int(x / 24)), min(sw, int((x + w) / 24) + 1)):
                tot += self.small.pixelColor(i, j).lightness()
                n += 1
        return max(0.0, min(DIM_MAX, (tot / max(1, n) / 255 - DIM_FROM) * DIM_BY))

    def pane(self, x: float, y: float, w: float, h: float) -> QImage:
        key = (round(x), round(y), math.ceil(w), math.ceil(h))
        im = self.panes.get(key)
        if im is None:
            im = bend(self.img, key[0], key[1], key[2], key[3])
            d = self.dim(*key)
            if d > 0.01:
                p = QPainter(im)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
                p.fillRect(im.rect(), QColor(0, 0, 0, int(d * 255)))
                p.end()
            if len(self.panes) > 80:
                self.panes.clear()
            self.panes[key] = im
        return im


_paper: dict = {}


def wallpaper(size: QSize) -> QImage:
    """A soft colourful picture for the main window, where nothing but the app's dark panel is behind the chat."""
    key = (size.width(), size.height())
    img = _paper.get(key)
    if img is None:
        w, h = max(2, key[0]), max(2, key[1])
        img = QImage(w, h, QImage.Format.Format_RGB32)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, w, h)
        for at, c in ((0.0, "#1b2a6b"), (0.45, "#5b3fa8"), (0.75, "#c14f86"), (1.0, "#f0894f")):
            g.setColorAt(at, QColor(c))
        p.fillRect(0, 0, w, h, QBrush(g))
        p.setPen(Qt.PenStyle.NoPen)
        u = min(w, h)
        for cx, cy, r, c in ((0.16, 0.2, 0.42, "#2fb4ff"), (0.86, 0.34, 0.36, "#ff5f9e"), (0.3, 0.74, 0.5, "#2f3fd0"),
                             (0.78, 0.86, 0.4, "#ffb347"), (0.55, 0.5, 0.24, "#39d7c0")):
            q = QRadialGradient(QPointF(cx * w, cy * h), r * u)
            c0, c1 = QColor(c), QColor(c)
            c0.setAlpha(225)
            c1.setAlpha(0)
            q.setColorAt(0, c0)
            q.setColorAt(0.72, c0)
            q.setColorAt(1, c1)
            p.setBrush(QBrush(q))
            p.drawEllipse(QPointF(cx * w, cy * h), r * u, r * u)
        for i in range(7):                                       # ribbons, so the bending at the edges shows
            path = QPainterPath(QPointF(-20, h * (0.06 + i * 0.16)))
            path.cubicTo(w * 0.3, h * (-0.1 + i * 0.16), w * 0.6, h * (0.3 + i * 0.16), w + 20, h * (0.08 + i * 0.16))
            p.setPen(QPen(QColor(255, 255, 255, 58 if i % 2 else 34), 9 if i % 2 else 22))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        p.fillRect(0, 0, w, h, QColor(8, 10, 22, 105))             # calm enough to read and work in front of
        p.end()
        if len(_paper) > 4:
            _paper.clear()
        _paper[key] = img
    return img


# ── the pane's own light ──────────────────────────────────────────────────────
def _w(a: float) -> QColor:
    return QColor(255, 255, 255, int(max(0.0, min(1.0, a)) * 255))


def _pen(brush, width: float) -> QPen:
    return QPen(QBrush(brush), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _light(p: QPainter, path: QPainterPath, tint: QColor, flat: bool):
    r = path.boundingRect()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(Qt.BrushStyle.NoBrush)
    outside = QPainterPath()
    outside.addRect(r.adjusted(-M, -M, M, M))
    p.save()
    p.setClipPath(outside.subtracted(path))                      # the shadow must not darken the see-through pane
    low = path.translated(0, 7)
    for width, al in SHADOW:
        p.setPen(_pen(QColor(0, 0, 0, max(1, round(al * 255))), width))
        p.drawPath(low)
    p.setPen(_pen(QColor(0, 0, 0, 22), 2.2))
    p.drawPath(path)
    p.restore()
    if flat:
        a, b, c, under = FLAT
        p.fillPath(path, QColor(0, 0, 0, int(under * 255)))
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        for at, al in ((0.0, a), (0.45, b), (1.0, c)):
            g.setColorAt(at, _w(al))
        p.fillPath(path, QBrush(g))
    p.fillPath(path, tint)
    p.save()
    p.setClipPath(path)
    for width, al in GLOW:
        p.setPen(_pen(_w(al), width))
        p.drawPath(path)
    p.restore()
    g = QConicalGradient(r.center(), 140)                        # the lit edge, brightest top-left and bottom-right
    for at, al in RIM:
        g.setColorAt(1 - at, _w(al))
    inner = QPainterPath()
    rr = min(r.height(), r.width()) / 2
    rad = max(0.0, min(rr, path_radius(path)) - 0.7)
    inner.addRoundedRect(r.adjusted(0.7, 0.7, -0.7, -0.7), rad, rad)
    p.setPen(_pen(g, 1.4))
    p.drawPath(inner)


def path_radius(path: QPainterPath) -> float:
    """The corner radius of an outline() path (its first point lies one radius below the corner, or beside it)."""
    r, e = path.boundingRect(), path.elementAt(0)
    return max(abs(e.x - r.left()), abs(e.y - r.top()))


_cache: "OrderedDict[tuple, QPixmap]" = OrderedDict()


def light(w: float, h: float, tint: QColor, flat: bool, dpr: float, rad: float = RADIUS) -> QPixmap:
    """Shadow, tint and lit edge rendered once per size (margin M on every side); equal sizes share it."""
    key = (round(w, 1), round(h, 1), tint.rgba(), flat, round(dpr, 2), rad)
    pm = _cache.get(key)
    if pm is None:
        pm = QPixmap(int((w + 2 * M) * dpr) + 1, int((h + 2 * M) * dpr) + 1)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        _light(p, outline(w, h, M, M, rad), tint, flat)
        p.end()
        _cache[key] = pm
        while len(_cache) > 160:
            _cache.popitem(last=False)
    else:
        _cache.move_to_end(key)
    return pm


def paint(p: QPainter, w: float, h: float, tint: QColor, back: Optional[Backdrop], at: QPointF, dpr: float,
          stain: Optional[QBrush] = None, rad: float = RADIUS) -> QPainterPath:
    """One pane with its top-left corner at the painter's origin; *at* = the same corner inside the view."""
    path = outline(w, h, rad=rad)
    if back is not None:
        b = QBrush(back.pane(at.x(), at.y(), w, h))
        b.setTransform(QTransform())
        p.fillPath(path, b)
    if stain is not None:
        p.fillPath(path, stain)
    p.drawPixmap(QPointF(-M, -M), light(w, h, tint, back is None, dpr, rad))
    return path


def glint_live(age: float) -> bool:
    return age >= 0 and age % GLINT_EVERY < GLINT_LEN + 0.1


def glint(p: QPainter, path: QPainterPath, age: float, strength: float):
    k = (age % GLINT_EVERY) / GLINT_LEN if age >= 0 else 2.0
    if k >= 1 or strength <= 0.01:
        return
    r = path.boundingRect()
    bw = max(26.0, r.height() * 0.9)
    k = k * k * (3 - 2 * k)
    x = r.left() - 2 * bw + (r.width() + 3 * bw) * k
    g = QLinearGradient(x, r.top(), x + bw, r.top() + bw * 0.45)
    for at, al in ((0.0, 0.0), (0.5, 0.40), (1.0, 0.0)):
        g.setColorAt(at, _w(al * strength))
    p.fillPath(path, QBrush(g))


def legible(pm: QPixmap) -> QPixmap:
    """The text with a soft dark halo baked in, so white letters stay readable over a bright game."""
    dpr = pm.devicePixelRatio()
    ink = QPixmap(pm)
    q = QPainter(ink)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    q.fillRect(QRectF(0, 0, pm.width() / dpr, pm.height() / dpr), QColor(0, 0, 0))
    q.end()
    out = QPixmap(pm.size())
    out.setDevicePixelRatio(dpr)
    out.fill(Qt.GlobalColor.transparent)
    q = QPainter(out)
    for dx, dy, a in ((0, 1, 0.30), (-1, 0.4, 0.16), (1, 0.4, 0.16), (0, 2, 0.16), (0, -0.6, 0.12)):
        q.setOpacity(a)
        q.drawPixmap(QPointF(dx, dy), ink)
    q.setOpacity(1.0)
    q.drawPixmap(QPointF(0, 0), pm)
    q.end()
    return out
