"""Game themes: Football, Valorant style, Counter-Strike style, Fortnite style, PUBG style.

Everything here is original artwork drawn with QPainter (no logos, fonts, pictures or other
assets of the games): message textures and outlines, the chat-area background, the big
one-off effects and the drawn football / supply crate.  Textures are small tiles cached as
pixmaps; backgrounds are cached per size and only their moving parts are drawn each frame.
"""

from __future__ import annotations

import math
import random
from typing import Dict, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QLinearGradient, QPainter, QPainterPath,
                         QPen, QPixmap, QPolygonF, QRadialGradient, QTransform)

from i18n import T

GAME_FX = ("football", "valorant", "cs", "fortnite", "pubg", "dota", "gta")
GAME_BG_ANIMATED = {"valorant", "cs", "fortnite", "pubg", "dota", "gta"}   # the football pitch does not move
GAME_RAIN = {"football": "football"}                            # theme rain now and then: drawn footballs
BURST_DUR = {"football": 2.1, "valorant": 1.15, "cs": 1.6, "fortnite": 1.7, "pubg": 2.4, "dota": 1.7, "gta": 1.9}
VAL_CUT = 11.0          # Valorant style: size of the cut corners
CS_CUT = 5.0            # Counter-Strike style: chamfered corners
DECO_M = 14             # margin around a cached message decoration (glow + outline)

WHITE = QColor("#ffffff")
BLACK = QColor("#000000")


def _rgba(c, a: float) -> QColor:
    q = QColor(c)
    q.setAlphaF(max(0.0, min(1.0, a)))
    return q


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


_tiles: Dict[tuple, QPixmap] = {}
_bgs: Dict[tuple, QPixmap] = {}


def _tile(key, w: int, h: int, draw, dpr: float = 1.0) -> QPixmap:
    pm = _tiles.get(key)
    if pm is None:
        pm = QPixmap(max(1, int(w * dpr)), max(1, int(h * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw(p, w, h)
        p.end()
        if len(_tiles) > 80:
            _tiles.clear()
        _tiles[key] = pm
    return pm


def _wrap(w, h):
    return [(dx, dy) for dx in (-w, 0, w) for dy in (-h, 0, h)]


# ══════════════════════════════════════════════════════════════════════════════
# Texture tiles (drawn on top of the message / name-tab colour, so custom colours still apply)
# ══════════════════════════════════════════════════════════════════════════════

def _blades(p, w, h, rng, n, light, dark, amin, amax, lmin=2.0, lmax=4.0):
    for _ in range(n):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        c = QColor(light if rng.random() < 0.5 else dark)
        c.setAlpha(rng.randint(amin, amax))
        p.setPen(QPen(c, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        ln, a = rng.uniform(lmin, lmax), rng.uniform(-0.45, 0.45)
        p.drawLine(QPointF(x, y), QPointF(x + math.sin(a) * ln, y - math.cos(a) * ln))


def _football_body(p, w, h):                     # mowing stripes + a little grass
    p.fillRect(QRectF(0, 0, w / 2, h), QColor(255, 255, 255, 12))
    _blades(p, w, h, random.Random(7), 80, "#ffffff", "#000000", 6, 18)


def _football_tab(p, w, h):                      # proper grass: strong stripes + blades
    p.fillRect(QRectF(0, 0, w / 2, h), QColor(255, 255, 255, 30))
    p.fillRect(QRectF(w / 2, 0, w / 2, h), QColor(0, 0, 0, 18))
    _blades(p, w, h, random.Random(11), 230, "#c8ffb0", "#06300c", 22, 60, 2.0, 5.0)


def _valorant_body(p, w, h):                     # sharp geometric shards + hairlines
    rng = random.Random(23)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(10):
        cx, cy, s, a0 = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(16, 54), rng.uniform(0, 6.28)
        pts = [(cx + math.cos(a0 + i * 2.1 + rng.uniform(-0.45, 0.45)) * s * rng.uniform(0.45, 1.0),
                cy + math.sin(a0 + i * 2.1 + rng.uniform(-0.45, 0.45)) * s * rng.uniform(0.45, 1.0)) for i in range(3)]
        p.setBrush(QColor(255, 70, 85, rng.randint(10, 18)) if rng.random() < 0.35
                   else QColor(236, 232, 225, rng.randint(6, 12)))
        for dx, dy in _wrap(w, h):
            p.drawPolygon(QPolygonF([QPointF(x + dx, y + dy) for x, y in pts]))
    p.setPen(QPen(QColor(236, 232, 225, 14), 1))
    for _ in range(3):
        x0 = rng.uniform(0, w)
        for dx in (-w, 0):
            p.drawLine(QPointF(x0 + dx, 0), QPointF(x0 + dx + h, h))


def _hatch(p, w, h, c):
    p.setPen(QPen(c, 1))
    for k in (-1, 0, 1):
        p.drawLine(QPointF(k * w, h), QPointF(k * w + w, 0))


def _valorant_tab(p, w, h):
    _hatch(p, w, h, QColor(236, 232, 225, 16))


def _cs_body(p, w, h):                           # brushed steel + dust
    rng = random.Random(31)
    for _ in range(110):
        y, x, ln = rng.uniform(0, h), rng.uniform(0, w), rng.uniform(20, 130)
        c = QColor(255, 255, 255, rng.randint(5, 13)) if rng.random() < 0.55 else QColor(0, 0, 0, rng.randint(8, 20))
        p.setPen(QPen(c, 1))
        for dx in (-w, 0):
            p.drawLine(QPointF(x + dx, y), QPointF(x + dx + ln, y))
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(55):
        p.setBrush(QColor(217, 195, 154, rng.randint(14, 34)))
        r = rng.uniform(0.4, 1.2)
        p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, h)), r, r)


def _cs_tab(p, w, h):                            # canvas weave
    _hatch(p, w, h, QColor(0, 0, 0, 26))
    p.setPen(QPen(QColor(255, 255, 255, 10), 1))
    for k in (-1, 0, 1):
        p.drawLine(QPointF(k * w, 0), QPointF(k * w + w, h))


def _fortnite_body(p, w, h):                     # building grid
    p.setPen(QPen(QColor(159, 210, 255, 30), 1))
    p.drawLine(QPointF(0, 0.5), QPointF(w, 0.5))
    p.drawLine(QPointF(0.5, 0), QPointF(0.5, h))
    p.setPen(QPen(QColor(159, 210, 255, 12), 1))
    p.drawLine(QPointF(2, h - 2), QPointF(w - 2, 2))          # a faint brace in every cell
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 46))
    for dx, dy in ((0, 0), (w, 0), (0, h), (w, h)):
        p.drawEllipse(QPointF(dx + 0.5, dy + 0.5), 1.3, 1.3)


def _fortnite_tab(p, w, h):                      # halftone dots
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 24))
    p.drawEllipse(QPointF(w / 2, h / 2), 0.9, 0.9)


CAMO = ((107, 122, 58), (168, 153, 106), (59, 47, 30), (22, 24, 16))


def _camo(p, w, h, rng, n, amin, amax, scale=1.0):
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(n):
        c = QColor(*CAMO[i % len(CAMO)])
        c.setAlpha(rng.randint(amin, amax))
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        blob = QPainterPath()
        for _ in range(rng.randint(3, 5)):
            e = QPainterPath()
            e.addEllipse(QPointF(cx + rng.uniform(-16, 16) * scale, cy + rng.uniform(-10, 10) * scale),
                         rng.uniform(8, 24) * scale, rng.uniform(6, 15) * scale)
            blob = blob.united(e)
        for dx, dy in _wrap(w, h):
            p.fillPath(blob.translated(dx, dy), c)


def _pubg_body(p, w, h):                         # woodland camo
    _camo(p, w, h, random.Random(41), 16, 22, 36)


def _pubg_tab(p, w, h):                          # crate wood: grain, plank seam, nails
    rng = random.Random(43)
    for i in range(7):
        y0, amp, ph = 2 + i * 4.4 + rng.uniform(-1, 1), rng.uniform(0.6, 1.6), rng.uniform(0, 6.28)
        c = QColor(30, 18, 6, rng.randint(26, 50)) if i % 2 else QColor(255, 230, 180, rng.randint(12, 24))
        p.setPen(QPen(c, 1))
        pts = [QPointF(x, y0 + amp * math.sin(ph + x / w * 6.283 * 2)) for x in range(0, w + 1, 4)]
        p.drawPolyline(QPolygonF(pts))
    p.setPen(QPen(QColor(20, 10, 2, 70), 1))
    p.drawLine(QPointF(0, 16.5), QPointF(w, 16.5))
    p.setPen(QPen(QColor(20, 10, 2, 90), 2))
    p.drawLine(QPointF(w - 1, 0), QPointF(w - 1, h))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(210, 200, 170, 120))
    p.drawEllipse(QPointF(w - 6, 5), 1.1, 1.1)


def _cracks(p, w, h, rng, n, alpha, seg=(4, 9), wrap=True):
    for _ in range(n):
        x, y, a = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0, 6.28)
        pts = [(x, y)]
        for _ in range(rng.randint(*seg)):
            a += rng.uniform(-0.8, 0.8)
            x, y = x + math.cos(a) * rng.uniform(3, 9), y + math.sin(a) * rng.uniform(3, 9)
            pts.append((x, y))
        for dx, dy in (_wrap(w, h) if wrap else [(0, 0)]):
            p.setPen(QPen(QColor(0, 0, 0, alpha), 1.1))
            p.drawPolyline(QPolygonF([QPointF(px + dx, py + dy) for px, py in pts]))
            p.setPen(QPen(QColor(255, 220, 170, alpha // 3), 0.8))
            p.drawPolyline(QPolygonF([QPointF(px + dx + 0.8, py + dy + 0.8) for px, py in pts]))


def _dota_body(p, w, h):                         # old dark stone: specks + hairline cracks
    rng = random.Random(53)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(170):
        p.setBrush(QColor(255, 225, 180, rng.randint(5, 14)) if rng.random() < 0.5 else QColor(0, 0, 0, rng.randint(12, 30)))
        r = rng.uniform(0.5, 1.8)
        p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, h)), r, r)
    _cracks(p, w, h, rng, 4, 46)


def _dota_tab(p, w, h):                          # tooled leather
    rng = random.Random(59)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(60):
        p.setBrush(QColor(0, 0, 0, rng.randint(16, 34)) if rng.random() < 0.6 else QColor(255, 200, 150, rng.randint(8, 16)))
        p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, h)), rng.uniform(0.6, 1.5), rng.uniform(0.4, 1.0))


def _gta_body(p, w, h):                          # CRT-ish scanlines
    p.fillRect(QRectF(0, 0, w, 1), QColor(255, 255, 255, 13))
    p.fillRect(QRectF(0, 2, w, 1), QColor(0, 0, 0, 22))


def _gta_tab(p, w, h):                           # tiny diagonal pin-stripes
    _hatch(p, w, h, QColor(255, 255, 255, 14))


_TILE = {
    ("dota", "body"): (96, 96, _dota_body), ("dota", "tab"): (40, 40, _dota_tab),
    ("gta", "body"): (8, 4, _gta_body), ("gta", "tab"): (10, 10, _gta_tab),
    ("football", "body"): (44, 44, _football_body), ("football", "tab"): (44, 44, _football_tab),
    ("valorant", "body"): (120, 120, _valorant_body), ("valorant", "tab"): (12, 12, _valorant_tab),
    ("cs", "body"): (160, 48, _cs_body), ("cs", "tab"): (8, 8, _cs_tab),
    ("fortnite", "body"): (28, 28, _fortnite_body), ("fortnite", "tab"): (6, 6, _fortnite_tab),
    ("pubg", "body"): (150, 150, _pubg_body), ("pubg", "tab"): (96, 32, _pubg_tab),
}


def tile(fx: str, part: str) -> Optional[QPixmap]:
    spec = _TILE.get((fx, part))
    if spec is None:
        return None
    w, h, draw = spec
    return _tile(("tile", fx, part), w, h, draw)


def _texture(p: QPainter, path: QPainterPath, rect: QRectF, pm: Optional[QPixmap], op: float):
    if pm is None or op <= 0.01:
        return
    p.save()
    p.setClipPath(path, Qt.ClipOperation.IntersectClip)
    p.setOpacity(p.opacity() * op)
    p.fillRect(rect, QBrush(pm))
    p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# Message shape, decoration, glow, name font
# ══════════════════════════════════════════════════════════════════════════════

def radius(fx: str, rad: float) -> float:
    if fx == "pubg":
        return min(rad, 5.0)
    if fx == "fortnite":
        return max(rad, 10.0)
    if fx == "dota":
        return min(rad, 6.0)
    return rad


def tab_extra(fx: str) -> float:
    """Extra room at the end of the name tab (cut corner / hazard stripes)."""
    return {"valorant": 8.0, "cs": 18.0}.get(fx, 0.0)


def _poly(pts) -> QPainterPath:
    path = QPainterPath()
    path.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
    path.closeSubpath()
    return path


def shapes(fx: str, x: float, y: float, w: float, h: float, tw: float, th: float, rtl: bool):
    """Angular message shapes (tab, body, outline, tab path, body path), or None for rounded ones."""
    if fx not in ("valorant", "cs"):
        return None
    body = QRectF(x, y + th - 1, w, h - th + 1)
    tab = QRectF(x + w - tw if rtl else x, y, tw, th)
    # built left-to-right with the tab on the left, then mirrored for right-to-left messages
    l, r, t, b = x, x + w, body.top(), body.bottom()
    tl, tr, tt, tb = x, x + tw, y, y + th + 0.5
    if fx == "valorant":
        c = min(VAL_CUT, th * 0.45)
        tab_pts = [(tl, tt), (tr - c, tt), (tr, tt + c), (tr, tb), (tl, tb)]
        cb = min(12.0, body.height() * 0.45)
        top = [(r - 6, t), (r, t + 6)] if w - tw > 8 else [(r, t)]
        body_pts = [(l, t)] + top + [(r, b - cb), (r - cb, b), (l, b)]
    else:
        c = CS_CUT
        tab_pts = [(tl, tt + c), (tl + c, tt), (tr - c, tt), (tr, tt + c), (tr, tb), (tl, tb)]
        top = [(r - c, t), (r, t + c)] if w - tw > c + 2 else [(r, t)]
        body_pts = [(l, t)] + top + [(r, b - c), (r - c, b), (l + c, b), (l, b - c)]
    tab_path, body_path = _poly(tab_pts), _poly(body_pts)
    if rtl:
        m = QTransform(-1, 0, 0, 1, 2 * x + w, 0)
        tab_path, body_path = m.map(tab_path), m.map(body_path)
    return tab, body, tab_path.united(body_path), tab_path, body_path


def glow(fx: str, st):
    """Theme glow colour + strength for a message."""
    if fx == "football":
        return QColor("#5dff7a"), 0.26
    if fx == "valorant":
        return QColor(st.border_color), 0.5
    if fx == "cs":
        return QColor(st.color_user), 0.22
    if fx == "fortnite":
        return QColor(st.border_color), 0.62
    if fx == "dota":
        return QColor("#ff5a1f"), 0.34
    if fx == "gta":
        return QColor(st.border_color), 0.55
    return QColor(st.color_user), 0.16                       # pubg


_UP, _SC = QFont.Capitalization.AllUppercase, QFont.Capitalization.SmallCaps
NAME_FONT = {   # family, capitalisation, letter spacing (%), weight, italic
    "football": ("Bahnschrift", _UP, 104.0, QFont.Weight.Bold, False),
    "valorant": ("Bahnschrift", _UP, 108.0, QFont.Weight.DemiBold, False),
    "cs": ("Bahnschrift", _UP, 107.0, QFont.Weight.Bold, False),
    "fortnite": ("", None, 100.0, QFont.Weight.Black, False),
    "pubg": ("Bahnschrift", _UP, 106.0, QFont.Weight.Bold, False),
    "dota": ("Georgia", _SC, 104.0, QFont.Weight.Bold, False),
    "gta": ("", None, 102.0, QFont.Weight.Black, True),
}
# the same for the OBS page (CSS)
NAME_CSS = {
    "football": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.04em",
    "valorant": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.08em;font-weight:600",
    "cs": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.07em",
    "fortnite": "font-weight:900",
    "pubg": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.06em",
    "dota": "font-family:Georgia,var(--font);font-variant:small-caps;letter-spacing:.04em",
    "gta": "font-weight:900;font-style:italic",
}


def _lum(c: QColor) -> float:
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c.red()) + 0.7152 * ch(c.green()) + 0.0722 * ch(c.blue())


def tab_name_color(fx: str, color: str, name_bg: str) -> str:
    """Game themes have coloured name tabs (grass, bright blue…): lift user colours that would
    blend into the tab so every name stays readable."""
    if fx not in GAME_FX:
        return color
    c, bg = QColor(color), QColor(name_bg)
    if not c.isValid() or not bg.isValid():
        return color
    lb = _lum(bg)
    target = WHITE if lb < 0.35 else BLACK
    for i in range(11):
        cc = _mix(c, target, i / 10)
        lc = _lum(cc)
        if (max(lc, lb) + 0.05) / (min(lc, lb) + 0.05) >= 3.2:
            return cc.name()
    return target.name()


def style_name_font(fx: str, f: QFont) -> QFont:
    spec = NAME_FONT.get(fx)
    if spec is None:
        return f
    fam, caps, spacing, weight, italic = spec
    if fam:
        f.setFamilies([fam, f.family()])
    if caps is not None:
        f.setCapitalization(caps)
    if spacing != 100.0:
        f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, spacing)
    f.setWeight(weight)
    if italic:
        f.setItalic(True)
    return f


def paint_bubble(p: QPainter, fx: str, st, shape: QPainterPath, tab_path: QPainterPath, body_path: QPainterPath,
                 tab: QRectF, body: QRectF, rtl: bool):
    """Message box + name tab of a game theme: colour, texture, outline and the little details."""
    a = max(0.0, min(1.0, st.bubble_alpha))
    tex = min(1.0, a / 0.85)
    border, user = QColor(st.border_color), QColor(st.color_user)
    bw = float(st.border_width)
    p.fillPath(body_path, _rgba(st.bubble_bg, a))
    if fx == "fortnite":                               # glossy cartoon tab
        base = QColor(st.name_bg)
        g = QLinearGradient(0, tab.top(), 0, tab.bottom())
        g.setColorAt(0, _rgba(_mix(base, WHITE, 0.30), a))
        g.setColorAt(0.55, _rgba(base, a))
        g.setColorAt(1, _rgba(_mix(base, BLACK, 0.28), a))
        p.fillPath(tab_path, QBrush(g))
    else:
        p.fillPath(tab_path, _rgba(st.name_bg, a))
    _texture(p, body_path, body, tile(fx, "body"), tex)
    _texture(p, tab_path, tab, tile(fx, "tab"), tex)
    end_x = tab.left() if rtl else tab.right()
    sgn = 1 if rtl else -1                            # from the tab's end towards its start

    def stroke(c, wdt, join=Qt.PenJoinStyle.RoundJoin, style=Qt.PenStyle.SolidLine):
        pen = QPen(c, wdt, style, Qt.PenCapStyle.RoundCap, join)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        return pen

    if fx == "football":
        p.save()                                      # pitch corner arc in the far bottom corner
        p.setClipPath(body_path)
        stroke(_rgba(border, 0.5), 1.3)
        if rtl:
            p.drawArc(QRectF(body.left() + 3 - 10, body.bottom() - 3 - 10, 20, 20), 0, 90 * 16)
        else:
            p.drawArc(QRectF(body.right() - 3 - 10, body.bottom() - 3 - 10, 20, 20), 90 * 16, 90 * 16)
        p.restore()
        stroke(_rgba(border, 0.95), max(1.8, bw))     # white chalk line
        p.drawPath(shape)
    elif fx == "valorant":
        p.save()
        p.setClipPath(tab_path)
        bar = QRectF(tab.right() - 3, tab.top(), 3, tab.height()) if rtl else QRectF(tab.left(), tab.top(), 3, tab.height())
        p.fillRect(bar, user)
        p.restore()
        cb = min(12.0, body.height() * 0.45)
        p.save()
        p.setClipPath(body_path)
        stroke(QColor(236, 232, 225, 220), 2.0, Qt.PenJoinStyle.MiterJoin)
        if rtl:
            p1, p2 = QPointF(body.left() + cb + 2.8, body.bottom() - 2.8), QPointF(body.left() + 2.8, body.bottom() - cb - 2.8)
        else:
            p1, p2 = QPointF(body.right() - cb - 2.8, body.bottom() - 2.8), QPointF(body.right() - 2.8, body.bottom() - cb - 2.8)
        p.drawLine(p1, p2)
        p.restore()
        stroke(_rgba(border, 0.95), max(1.4, bw), Qt.PenJoinStyle.MiterJoin)
        p.drawPath(shape)
    elif fx == "cs":
        p.save()                                      # hazard stripes at the end of the name tab
        p.setClipPath(tab_path)
        hz = QRectF(end_x - 14 if not rtl else end_x, tab.top(), 14, tab.height())
        p.fillRect(hz, QColor(12, 12, 10, 200))
        p.setClipRect(hz, Qt.ClipOperation.IntersectClip)
        stroke(_rgba(user, 0.9), 3.2, Qt.PenJoinStyle.MiterJoin)
        x0 = hz.left() - tab.height()
        while x0 < hz.right() + 2:
            p.drawLine(QPointF(x0, tab.bottom()), QPointF(x0 + tab.height(), tab.top()))
            x0 += 7
        p.restore()
        stroke(_rgba(border, 0.95), max(1.2, bw), Qt.PenJoinStyle.MiterJoin)
        p.drawPath(shape)
        if body.height() > 20:                        # rivets
            spots = [(body.left() + 6, body.bottom() - 6), (body.right() - 6, body.bottom() - 6)]
            if body.width() - tab.width() > 16:
                spots.append((body.left() + 6 if rtl else body.right() - 6, body.top() + 6))
            for sx, sy in spots:
                g = QRadialGradient(QPointF(sx - 0.6, sy - 0.6), 2.4)
                g.setColorAt(0, QColor(220, 222, 210, 230))
                g.setColorAt(1, QColor(70, 72, 62, 230))
                p.setPen(QPen(QColor(10, 10, 8, 160), 0.8))
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(sx, sy), 1.9, 1.9)
    elif fx == "fortnite":
        for rect, path, k in ((body, body_path, 0.10), (tab, tab_path, 0.20)):
            g = QLinearGradient(0, rect.top(), 0, rect.top() + rect.height() * 0.5)
            g.setColorAt(0, QColor(255, 255, 255, int(255 * k * tex)))
            g.setColorAt(1, QColor(255, 255, 255, 0))
            p.save()
            p.setClipPath(path)
            p.fillRect(rect, QBrush(g))
            p.restore()
        stroke(QColor(11, 6, 48, 225), bw + 3.6)      # cartoon outline: dark outer line…
        p.drawPath(shape)
        stroke(border, max(1.7, bw + 0.6))            # …and the bright inner one
        p.drawPath(shape)
    elif fx == "dota":
        g = QLinearGradient(0, tab.top(), 0, tab.bottom())              # metal sheen on the tab
        g.setColorAt(0, QColor(255, 210, 150, int(40 * tex)))
        g.setColorAt(0.5, QColor(255, 210, 150, 0))
        g.setColorAt(1, QColor(0, 0, 0, int(50 * tex)))
        p.save()
        p.setClipPath(tab_path)
        p.fillRect(tab, QBrush(g))
        p.restore()
        stroke(QColor(16, 9, 4, 210), bw + 3.2, Qt.PenJoinStyle.MiterJoin)   # dark rim
        p.drawPath(shape)
        stroke(border, max(1.4, bw), Qt.PenJoinStyle.MiterJoin)            # bronze
        p.drawPath(shape)
        stroke(_rgba(_mix(border, QColor("#ffe7a8"), 0.6), 0.55), 0.6, Qt.PenJoinStyle.MiterJoin)
        p.drawPath(shape)
        gold = _mix(user, WHITE, 0.15)
        corners = [(body.left(), body.bottom()), (body.right(), body.bottom()),
                   (tab.right() if rtl else tab.left(), tab.top())]
        for cx, cy in corners:                                              # little gold studs
            p.save()
            p.translate(cx + (3 if cx <= body.left() + 1 else -3), cy + (3 if cy <= tab.top() + 1 else -3))
            p.rotate(45)
            p.setPen(QPen(QColor(30, 16, 4, 200), 0.8))
            p.setBrush(gold)
            p.drawRect(QRectF(-2.4, -2.4, 4.8, 4.8))
            p.restore()
    elif fx == "gta":
        p.save()                                      # sunset band along the top of the name tab
        p.setClipPath(tab_path)
        g = QLinearGradient(tab.left(), 0, tab.right(), 0)
        for st_, col in ((0, "#ffb347"), (0.5, "#ff5fa2"), (1, "#8a5cff")):
            g.setColorAt(st_, QColor(col))
        p.fillRect(QRectF(tab.left(), tab.top(), tab.width(), 3), QBrush(g))
        p.restore()
        p.save()                                      # warm glow rising from the bottom of the box
        p.setClipPath(body_path)
        g = QLinearGradient(0, body.bottom(), 0, body.top() + body.height() * 0.3)
        g.setColorAt(0, QColor(255, 95, 162, int(46 * tex)))
        g.setColorAt(1, QColor(255, 95, 162, 0))
        p.fillRect(body, QBrush(g))
        p.restore()
        p.save()                                      # neon double line: teal shadow + pink tube
        p.translate(1.4, 1.4)
        stroke(QColor(45, 226, 230, 150), max(1.2, bw))
        p.drawPath(shape)
        p.restore()
        stroke(_rgba(border, 0.98), max(1.5, bw))
        p.drawPath(shape)
    else:                                             # pubg
        p.save()
        p.setClipPath(tab_path)
        stroke(QColor(28, 16, 4, 150), 1.5, Qt.PenJoinStyle.MiterJoin)   # crate frame
        p.drawRect(tab.adjusted(1.5, 1.5, -1.5, 1.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(214, 200, 160, 200))
        for nx in (tab.left() + 4.5, tab.right() - 4.5):
            p.drawEllipse(QPointF(nx, tab.top() + 4.5), 1.1, 1.1)
        p.restore()
        if body.height() > 16 and body.width() > 30:                     # webbing stitches
            pen = stroke(_rgba(border, 0.32), 1.0, Qt.PenJoinStyle.MiterJoin, Qt.PenStyle.CustomDashLine)
            pen.setDashPattern([3.0, 3.0])
            p.setPen(pen)
            p.drawRoundedRect(body.adjusted(4, 4, -4, -4), 2, 2)
        stroke(_rgba(border, 0.95), max(1.2, bw), Qt.PenJoinStyle.MiterJoin)
        p.drawPath(shape)


def paint_compact(p: QPainter, fx: str, st, r: QRectF, line: QPainterPath, rtl: bool):
    """Compact layout: a light textured strip with an accent bar at the start of the line."""
    a = max(0.0, min(1.0, st.bubble_alpha)) * 0.55
    p.fillPath(line, _rgba(st.bubble_bg, a))
    _texture(p, line, r, tile(fx, "body"), min(1.0, a / 0.5) * 0.8)
    bar = QRectF(r.right() - 3, r.top() + 2, 3, r.height() - 4) if rtl else QRectF(r.left(), r.top() + 2, 3, r.height() - 4)
    p.fillRect(bar, QColor(st.border_color))


# ══════════════════════════════════════════════════════════════════════════════
# Sprites: football, crate + parachute, stars
# ══════════════════════════════════════════════════════════════════════════════

def _pentagon(cx, cy, r, rot) -> QPolygonF:
    return QPolygonF([QPointF(cx + r * math.cos(rot + i * 2 * math.pi / 5 - math.pi / 2),
                              cy + r * math.sin(rot + i * 2 * math.pi / 5 - math.pi / 2)) for i in range(5)])


def draw_ball(p: QPainter, cx: float, cy: float, r: float):
    """A classic black-and-white football (truncated icosahedron look), drawn from scratch."""
    p.save()
    circle = QPainterPath()
    circle.addEllipse(QPointF(cx, cy), r, r)
    g = QRadialGradient(QPointF(cx - r * 0.35, cy - r * 0.4), r * 1.5)
    g.setColorAt(0, QColor("#ffffff"))
    g.setColorAt(0.55, QColor("#eceff1"))
    g.setColorAt(1, QColor("#9aa3aa"))
    p.fillPath(circle, QBrush(g))
    p.setClipPath(circle)
    dark = QColor("#16181c")
    pr = r * 0.36
    centre = _pentagon(cx, cy, pr, 0)
    p.setPen(QPen(QColor(40, 44, 50, 200), max(0.8, r * 0.05)))
    for i in range(5):                                 # seams from the centre patch outwards
        a = i * 2 * math.pi / 5 - math.pi / 2
        p.drawLine(QPointF(cx + pr * math.cos(a), cy + pr * math.sin(a)),
                   QPointF(cx + r * 0.72 * math.cos(a), cy + r * 0.72 * math.sin(a)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(dark)
    p.drawPolygon(centre)
    for i in range(5):                                 # outer patches, cut by the ball's edge
        a = i * 2 * math.pi / 5 - math.pi / 2 + math.pi / 5
        ox, oy = cx + r * 0.92 * math.cos(a), cy + r * 0.92 * math.sin(a)
        p.drawPolygon(_pentagon(ox, oy, pr * 0.95, a + math.pi / 2))
    p.setClipping(False)
    shade = QRadialGradient(QPointF(cx - r * 0.3, cy - r * 0.35), r * 1.25)
    shade.setColorAt(0.6, QColor(0, 0, 0, 0))
    shade.setColorAt(1, QColor(0, 0, 0, 70))
    p.fillPath(circle, QBrush(shade))
    p.setPen(QPen(QColor(20, 22, 26, 200), max(0.8, r * 0.05)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.restore()


def draw_crate(p: QPainter, cx: float, cy: float, s: float):
    """Wooden supply crate (frame + X brace), centred, s = width."""
    h = s * 0.8
    r = QRectF(cx - s / 2, cy - h / 2, s, h)
    p.save()
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor("#a8793e"))
    g.setColorAt(1, QColor("#6e4a22"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRect(r)
    p.setPen(QPen(QColor(50, 30, 10, 120), max(0.6, s * 0.02)))
    for i in range(1, 4):
        y = r.top() + r.height() * i / 4
        p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
    fw = max(2.0, s * 0.12)
    p.setPen(QPen(QColor("#4a3015"), fw, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(r.adjusted(fw / 2, fw / 2, -fw / 2, -fw / 2))
    p.drawLine(QPointF(r.left() + fw, r.top() + fw), QPointF(r.right() - fw, r.bottom() - fw))
    p.setPen(QPen(QColor(255, 255, 255, 40), 1))
    p.drawLine(QPointF(r.left() + 1, r.top() + 1), QPointF(r.right() - 1, r.top() + 1))
    p.restore()


def draw_chute(p: QPainter, cx: float, top: float, wdt: float, hang: float, op: float = 1.0):
    """Striped parachute canopy with lines down to (cx, top + hang)."""
    p.save()
    p.setOpacity(p.opacity() * op)
    ch = wdt * 0.42
    canopy = QPainterPath()
    canopy.moveTo(cx - wdt / 2, top + ch)
    canopy.cubicTo(cx - wdt / 2, top - ch * 0.15, cx + wdt / 2, top - ch * 0.15, cx + wdt / 2, top + ch)
    for i in range(4, -1, -1):                         # scalloped lower edge
        x0 = cx - wdt / 2 + wdt * (i + 1) / 5
        canopy.quadTo(x0 - wdt / 10, top + ch * 0.72, x0 - wdt / 5, top + ch)
    canopy.closeSubpath()
    p.save()
    p.setClipPath(canopy)
    for i in range(5):
        p.fillRect(QRectF(cx - wdt / 2 + wdt * i / 5, top - ch, wdt / 5 + 0.5, ch * 2.2),
                   QColor("#e04a2f") if i % 2 == 0 else QColor("#f3ede0"))
    p.restore()
    p.setPen(QPen(QColor(40, 20, 10, 200), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(canopy)
    p.setPen(QPen(QColor(230, 225, 210, 170), 0.8))
    for i in range(5):
        p.drawLine(QPointF(cx - wdt / 2 + wdt * i / 4, top + ch), QPointF(cx, top + hang))
    p.restore()


def _star(cx, cy, r, rot) -> QPolygonF:
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = rot + i * math.pi / 5 - math.pi / 2
        pts.append(QPointF(cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return QPolygonF(pts)


def _palm(p: QPainter, x: float, base: float, height: float, col: QColor, lean: float = 0.18):
    """Palm-tree silhouette: a curved trunk and drooping fronds."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(col)
    top = QPointF(x + height * lean, base - height)
    trunk = QPainterPath()
    tw = max(1.5, height * 0.045)
    trunk.moveTo(x - tw, base)
    trunk.quadTo(x + height * lean * 0.2 - tw * 0.6, base - height * 0.55, top.x() - tw * 0.4, top.y())
    trunk.lineTo(top.x() + tw * 0.4, top.y())
    trunk.quadTo(x + height * lean * 0.2 + tw * 0.6, base - height * 0.55, x + tw, base)
    trunk.closeSubpath()
    p.drawPath(trunk)
    for a in (-160, -125, -90, -55, -20, 15, -195):
        rad_ = math.radians(a)
        ln = height * 0.42
        tip = QPointF(top.x() + math.cos(rad_) * ln, top.y() + math.sin(rad_) * ln * 0.55 + ln * 0.35)
        mid = QPointF(top.x() + math.cos(rad_) * ln * 0.55, top.y() + math.sin(rad_) * ln * 0.55 - ln * 0.08)
        fr = QPainterPath()
        fr.moveTo(top)
        fr.quadTo(mid + QPointF(0, -ln * 0.10), tip)
        fr.quadTo(mid + QPointF(0, ln * 0.06), top)
        p.drawPath(fr)
    p.restore()


def rain_pixmap(kind: str, size: int, dpr: float = 1.0) -> QPixmap:
    """Pixmap for a drawn rain drop (only footballs for now)."""
    def draw(p, w, h):
        draw_ball(p, w / 2, h / 2, w / 2 - 1.5)
    return _tile(("rain", kind, size, dpr), size, size, draw, dpr)


def button_icon(fx: str, th: dict, size: int = 24) -> QPixmap:
    """Small round preview for the theme button: the theme's texture with a little emblem."""
    dpr = 2.0

    def draw(p, w, h):
        c = QPainterPath()
        c.addEllipse(QRectF(0.5, 0.5, w - 1, h - 1))
        p.fillPath(c, QColor(th["name_bg"] if fx in ("football", "pubg") else th["bubble_bg"]))
        part = "tab" if fx in ("football", "pubg") else "body"
        _texture(p, c, QRectF(0, 0, w, h), tile(fx, part), 1.0)
        p.setClipPath(c)
        cx, cy = w / 2, h / 2
        user, border = QColor(th["color_user"]), QColor(th["border_color"])
        if fx == "football":
            draw_ball(p, cx, cy, w * 0.27)
        elif fx == "valorant":                         # a sharp diamond cut by a slash (no game logo)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(user, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
            p.drawPolygon(QPolygonF([QPointF(cx, h * 0.2), QPointF(w * 0.8, cy), QPointF(cx, h * 0.8), QPointF(w * 0.2, cy)]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ece8e1"))
            p.drawPolygon(QPolygonF([QPointF(w * 0.30, h * 0.70), QPointF(w * 0.36, h * 0.74),
                                     QPointF(w * 0.72, h * 0.30), QPointF(w * 0.66, h * 0.26)]))
            p.setBrush(QColor("#3ee6c1"))
            p.drawPolygon(QPolygonF([QPointF(w * 0.74, h * 0.2), QPointF(w * 0.86, h * 0.2), QPointF(w * 0.86, h * 0.32)]))
        elif fx == "cs":
            p.setPen(QPen(user, 2.4))
            for k in range(-2, 3):
                x0 = cx + k * 6
                p.drawLine(QPointF(x0 - h, h), QPointF(x0 + h * 0.0, 0))
            p.setPen(QPen(QColor("#e8e2d0"), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), w * 0.2, w * 0.2)
            p.drawLine(QPointF(cx, cy - w * 0.32), QPointF(cx, cy + w * 0.32))
            p.drawLine(QPointF(cx - w * 0.32, cy), QPointF(cx + w * 0.32, cy))
        elif fx == "fortnite":
            g = QConicalGradient(QPointF(cx, cy), 0)
            g.setColorAt(0, _rgba(border, 0.9))
            g.setColorAt(0.5, _rgba(QColor("#3df2ff"), 0.2))
            g.setColorAt(1, _rgba(border, 0.9))
            p.setPen(QPen(QBrush(g), 3))
            p.drawArc(QRectF(cx - 7, cy - 7, 14, 14), 30 * 16, 300 * 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(user)
            p.drawPolygon(_star(cx, cy, w * 0.17, 0))
        elif fx == "dota":
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(user, 1.4))
            p.drawEllipse(QPointF(cx, cy), w * 0.30, w * 0.30)
            p.setPen(QPen(_rgba(user, 0.8), 1.0))
            p.drawPolygon(_pentagon(cx, cy, w * 0.27, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ff5a1f"))
            p.drawEllipse(QPointF(cx, cy), w * 0.08, w * 0.08)
        elif fx == "gta":
            g = QLinearGradient(0, h * 0.2, 0, h * 0.62)
            g.setColorAt(0, QColor("#ffb347"))
            g.setColorAt(1, QColor("#ff5fa2"))
            sun = QPainterPath()
            sun.addEllipse(QPointF(cx, h * 0.55), w * 0.28, w * 0.28)
            cut = QPainterPath()
            cut.addRect(QRectF(0, h * 0.58, w, h))
            for yy in (0.44, 0.50):
                cut.addRect(QRectF(0, h * yy, w, h * 0.025))
            p.fillPath(sun.subtracted(cut), QBrush(g))
            p.setPen(QPen(QColor("#2de2e6"), 1.0))
            for yy in (0.66, 0.74, 0.82):
                p.drawLine(QPointF(w * 0.2, h * yy), QPointF(w * 0.8, h * yy))
            _palm(p, w * 0.26, h * 0.86, h * 0.48, QColor(10, 4, 22))
        else:
            draw_chute(p, cx, h * 0.12, w * 0.6, h * 0.42)
            draw_crate(p, cx, h * 0.68, w * 0.36)
        p.setClipping(False)
        p.setPen(QPen(border, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(0.8, 0.8, w - 1.6, h - 1.6))
    return _tile(("btn", fx, th["bubble_bg"], th["name_bg"], th["border_color"], size), size, size, draw, dpr)


# ══════════════════════════════════════════════════════════════════════════════
# Chat-area backgrounds (drawn only when "Chat area opacity" is above 0)
# ══════════════════════════════════════════════════════════════════════════════

def _make_bg(fx: str, w: int, h: int, dpr: float, st) -> QPixmap:
    pm = QPixmap(max(1, int(w * dpr)), max(1, int(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    rng = random.Random(hash(fx) & 0xffff)
    user, border = QColor(st.color_user), QColor(st.border_color)
    if fx == "football":                              # the pitch: mowing stripes + chalk lines
        band = 34
        for i in range(0, h // band + 1, 2):
            p.fillRect(QRectF(0, i * band, w, band), QColor(255, 255, 255, 10))
        _blades(p, w, h, rng, int(w * h / 260), "#c8ffb0", "#021a06", 8, 22, 2.0, 4.0)
        chalk = QPen(QColor(255, 255, 255, 46), 2)
        p.setPen(chalk)
        p.setBrush(Qt.BrushStyle.NoBrush)
        m = 8.0
        p.drawRect(QRectF(m, m, w - 2 * m, h - 2 * m))
        p.drawLine(QPointF(m, h / 2), QPointF(w - m, h / 2))
        cr = min(w, h) * 0.17
        p.drawEllipse(QPointF(w / 2, h / 2), cr, cr)
        p.setBrush(QColor(255, 255, 255, 60))
        p.drawEllipse(QPointF(w / 2, h / 2), 2.5, 2.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        bw_, bh = w * 0.58, min(h * 0.15, 110)
        gw, gh = w * 0.28, bh * 0.38
        for top in (True, False):
            y0 = m if top else h - m
            sgn = 1 if top else -1
            p.drawRect(QRectF(w / 2 - bw_ / 2, min(y0, y0 + sgn * bh), bw_, bh))
            p.drawRect(QRectF(w / 2 - gw / 2, min(y0, y0 + sgn * gh), gw, gh))
            ar = bh * 0.55
            arc = QRectF(w / 2 - ar, y0 + sgn * bh * 0.66 - ar, 2 * ar, 2 * ar)
            if top:
                p.drawArc(arc, -40 * 16, -100 * 16)
            else:
                p.drawArc(arc, 40 * 16, 100 * 16)
        for cx, cy, a0 in ((m, m, 270), (w - m, m, 180), (m, h - m, 0), (w - m, h - m, 90)):
            p.drawArc(QRectF(cx - 9, cy - 9, 18, 18), a0 * 16, 90 * 16)
        vg = QRadialGradient(QPointF(w / 2, h / 2), max(w, h) * 0.75)       # floodlit centre
        vg.setColorAt(0, QColor(255, 255, 230, 14))
        vg.setColorAt(0.6, QColor(0, 0, 0, 0))
        vg.setColorAt(1, QColor(0, 0, 0, 90))
        p.fillRect(QRectF(0, 0, w, h), QBrush(vg))
    elif fx == "valorant":                            # big sharp shards
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(max(6, w * h // 26000)):
            cx, cy, s, a0 = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(40, 150), rng.uniform(0, 6.28)
            pts = [QPointF(cx + math.cos(a0 + i * 2.1 + rng.uniform(-0.4, 0.4)) * s * rng.uniform(0.4, 1.0),
                           cy + math.sin(a0 + i * 2.1 + rng.uniform(-0.4, 0.4)) * s * rng.uniform(0.4, 1.0))
                   for i in range(3)]
            p.setBrush(_rgba(user, rng.uniform(0.03, 0.07)) if rng.random() < 0.4
                       else QColor(236, 232, 225, rng.randint(6, 14)))
            p.drawPolygon(QPolygonF(pts))
        p.setPen(QPen(QColor(236, 232, 225, 14), 1))
        for _ in range(5):
            x0 = rng.uniform(-h, w)
            p.drawLine(QPointF(x0, 0), QPointF(x0 + h * 0.7, h))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_rgba(user, 0.10))                 # angular corner block
        p.drawPolygon(QPolygonF([QPointF(w, h - 90), QPointF(w, h), QPointF(w - 90, h)]))
        p.setBrush(QColor(62, 230, 193, 26))
        p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(54, 0), QPointF(0, 54)]))
    elif fx == "cs":                                  # dusty concrete panels
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(int(w * h / 500)):
            p.setBrush(QColor(217, 195, 154, rng.randint(6, 20)) if rng.random() < 0.6
                       else QColor(0, 0, 0, rng.randint(10, 26)))
            r_ = rng.uniform(0.4, 1.6)
            p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, h)), r_, r_)
        p.setPen(QPen(QColor(0, 0, 0, 40), 1))
        for x in range(120, w, 120):
            p.drawLine(QPointF(x, 0), QPointF(x, h))
        for y in range(140, h, 140):
            p.drawLine(QPointF(0, y), QPointF(w, y))
        g = QLinearGradient(0, h, 0, h * 0.55)
        g.setColorAt(0, QColor(160, 120, 60, 34))
        g.setColorAt(1, QColor(160, 120, 60, 0))
        p.fillRect(QRectF(0, h * 0.55, w, h * 0.45), QBrush(g))
        p.save()                                      # faint hazard band along the bottom
        band = QRectF(0, h - 10, w, 10)
        p.setClipRect(band)
        p.setPen(QPen(_rgba(user, 0.16), 5))
        for x0 in range(-20, w + 20, 14):
            p.drawLine(QPointF(x0, h), QPointF(x0 + 10, h - 10))
        p.restore()
    elif fx == "fortnite":                            # build grid + storm edge
        p.setPen(QPen(QColor(159, 210, 255, 16), 1))
        for x in range(0, w, 36):
            p.drawLine(QPointF(x + 0.5, 0), QPointF(x + 0.5, h))
        for y in range(0, h, 36):
            p.drawLine(QPointF(0, y + 0.5), QPointF(w, y + 0.5))
        g = QRadialGradient(QPointF(w / 2, h * 0.55), max(w, h) * 0.75)
        g.setColorAt(0, QColor(0, 0, 0, 0))
        g.setColorAt(0.55, _rgba(border, 0.04))
        g.setColorAt(1, _rgba(border, 0.22))
        p.fillRect(QRectF(0, 0, w, h), QBrush(g))
    elif fx == "dota":                                # dark stone floor with cracks, a faint rune ring
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(int(w * h / 420)):
            p.setBrush(QColor(255, 225, 180, rng.randint(4, 12)) if rng.random() < 0.5 else QColor(0, 0, 0, rng.randint(14, 34)))
            r_ = rng.uniform(0.5, 2.2)
            p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, h)), r_, r_)
        _cracks(p, w, h, rng, max(6, w * h // 14000), 60, (6, 16), wrap=False)
        p.setPen(QPen(QColor(0, 0, 0, 50), 1))                          # flagstone joints
        y = 0
        row = 0
        while y < h:
            y2 = y + rng.uniform(60, 110)
            p.drawLine(QPointF(0, y2), QPointF(w, y2))
            x = (row % 2) * 50.0 + rng.uniform(0, 40)
            while x < w:
                p.drawLine(QPointF(x, y), QPointF(x, y2))
                x += rng.uniform(90, 150)
            y, row = y2, row + 1
        cx, cy, R = w / 2, h * 0.72, min(w, h) * 0.32
        p.setPen(QPen(_rgba(user, 0.10), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), R, R)
        p.drawEllipse(QPointF(cx, cy), R * 0.82, R * 0.82)
        for i in range(24):                                              # rune ticks between the rings
            a = i * math.pi / 12
            p.drawLine(QPointF(cx + math.cos(a) * R * 0.84, cy + math.sin(a) * R * 0.84),
                       QPointF(cx + math.cos(a + 0.08) * R * 0.97, cy + math.sin(a + 0.08) * R * 0.97))
        vg = QRadialGradient(QPointF(w / 2, h / 2), max(w, h) * 0.75)
        vg.setColorAt(0.5, QColor(0, 0, 0, 0))
        vg.setColorAt(1, QColor(0, 0, 0, 110))
        p.fillRect(QRectF(0, 0, w, h), QBrush(vg))
    elif fx == "gta":                                 # neon sunset over the sea, palms
        hz = h * 0.74
        sky = QLinearGradient(0, 0, 0, hz)
        sky.setColorAt(0, QColor(30, 10, 60, 0))
        sky.setColorAt(0.55, QColor(140, 40, 150, 60))
        sky.setColorAt(1, QColor(255, 120, 90, 110))
        p.fillRect(QRectF(0, 0, w, hz), QBrush(sky))
        sr = min(w * 0.30, h * 0.20)
        sun = QPainterPath()
        sun.addEllipse(QPointF(w / 2, hz - sr * 0.25), sr, sr)
        cut = QPainterPath()
        cut.addRect(QRectF(0, hz, w, h))
        for i in range(5):                                               # retro sun stripes
            yy = hz - sr * 0.25 - sr * 0.1 + i * sr * 0.17
            cut.addRect(QRectF(0, yy, w, 2 + i * 1.6))
        sg = QLinearGradient(0, hz - sr * 1.3, 0, hz)
        sg.setColorAt(0, QColor(255, 200, 90, 120))
        sg.setColorAt(1, QColor(255, 80, 150, 120))
        p.fillPath(sun.subtracted(cut), QBrush(sg))
        sea = QLinearGradient(0, hz, 0, h)
        sea.setColorAt(0, QColor(255, 95, 162, 60))
        sea.setColorAt(1, QColor(20, 10, 50, 40))
        p.fillRect(QRectF(0, hz, w, h - hz), QBrush(sea))
        p.setPen(QPen(QColor(45, 226, 230, 70), 1))
        p.drawLine(QPointF(0, hz), QPointF(w, hz))
        pc = QColor(8, 3, 20, 150)
        _palm(p, w * 0.06, h + 4, min(h * 0.42, w * 0.7), pc, 0.22)
        _palm(p, w * 0.16, h + 4, min(h * 0.30, w * 0.5), pc, 0.30)
        _palm(p, w * 0.93, h + 4, min(h * 0.36, w * 0.6), pc, -0.20)
    else:                                             # pubg: camo + map grid
        _camo(p, w, h, rng, max(10, w * h // 9000), 10, 20, 3.0)
        p.setPen(QPen(QColor(232, 220, 180, 18), 1))
        step = 64
        for x in range(step, w, step):
            p.drawLine(QPointF(x + 0.5, 0), QPointF(x + 0.5, h))
        for y in range(step, h, step):
            p.drawLine(QPointF(0, y + 0.5), QPointF(w, y + 0.5))
        f = QFont("Bahnschrift")
        f.setPixelSize(9)
        p.setFont(f)
        p.setPen(QColor(232, 220, 180, 50))
        for i, x in enumerate(range(0, w, step)):
            p.drawText(QPointF(x + 4, 12), chr(65 + i % 26))
        for i, y in enumerate(range(step, h, step)):
            p.drawText(QPointF(4, y - 4), str(i + 1))
    p.end()
    return pm


def paint_bg(view, p: QPainter, fx: str, now: float, st, op: float, dt: float):
    w, h = view.width(), view.height()
    if w < 4 or h < 4:
        return
    dpr = view.devicePixelRatioF() or 1.0
    key = (fx, w, h, dpr, st.color_user, st.border_color)
    pm = _bgs.get(key)
    if pm is None:
        if len(_bgs) > 6:
            _bgs.clear()
        pm = _bgs[key] = _make_bg(fx, w, h, dpr, st)
    p.save()
    p.setOpacity(op)
    p.drawPixmap(0, 0, pm)
    p.restore()
    s = getattr(view, "_gstate", None)
    if s is None or s.get("fx") != fx:
        s = view._gstate = {"fx": fx, "t0": now}
    rng = random
    user, border = QColor(st.color_user), QColor(st.border_color)
    if fx == "valorant":
        t = (now - s["t0"]) % 6.0                     # a sharp light sweep every few seconds
        if t < 1.0:
            k = t
            bx = -w * 0.6 + w * 2.2 * k
            g = QLinearGradient(bx - 60, 0, bx + 60, 0)
            c = _rgba(user, 0.10 * op * math.sin(math.pi * k))
            g.setColorAt(0, _rgba(user, 0))
            g.setColorAt(0.5, c)
            g.setColorAt(1, _rgba(user, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawPolygon(QPolygonF([QPointF(bx - 30, 0), QPointF(bx + 30, 0),
                                     QPointF(bx + 30 - h * 0.5, h), QPointF(bx - 30 - h * 0.5, h)]))
        tri = s.setdefault("tri", [[rng.uniform(0, w), rng.uniform(0, h), rng.uniform(8, 22), rng.uniform(0, 360),
                                    rng.uniform(-30, 30), rng.uniform(5, 11), rng.random() < 0.5] for _ in range(7)])
        for q in tri:
            q[1] -= q[2] * dt
            q[3] += q[4] * dt
            if q[1] < -20:
                q[0], q[1] = rng.uniform(0, w), h + 20
            c = _rgba(user if q[6] else QColor("#3ee6c1"), 0.28 * op)
            p.setPen(QPen(c, 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.save()
            p.translate(q[0], q[1])
            p.rotate(q[3])
            p.drawPolygon(QPolygonF([QPointF(0, -q[5]), QPointF(q[5] * 0.9, q[5] * 0.6), QPointF(-q[5] * 0.9, q[5] * 0.6)]))
            p.restore()
    elif fx == "cs":                                  # slow drifting smoke
        puffs = s.setdefault("puffs", [[rng.uniform(0, w), rng.uniform(h * 0.3, h), rng.uniform(60, 130),
                                        rng.uniform(-8, 8), rng.uniform(-5, -1), rng.uniform(0, 6.28)] for _ in range(5)])
        p.setPen(Qt.PenStyle.NoPen)
        for q in puffs:
            q[0] += q[3] * dt
            q[1] += q[4] * dt
            if q[1] < -q[2] or q[0] < -q[2] or q[0] > w + q[2]:
                q[0], q[1] = rng.uniform(0, w), h + q[2] * 0.6
            g = QRadialGradient(QPointF(q[0], q[1]), q[2])
            g.setColorAt(0, QColor(170, 170, 160, int(255 * 0.09 * op * (0.8 + 0.2 * math.sin(now * 0.7 + q[5])))))
            g.setColorAt(1, QColor(170, 170, 160, 0))
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(q[0], q[1]), q[2], q[2])
    elif fx == "fortnite":                            # swirling storm + specks + a flash now and then
        cx, cy = w / 2, h * 0.55
        sw, sh = max(8, w // 4), max(8, h // 4)       # swirl drawn small and scaled up: soft anyway, 16× cheaper
        img = s.get("swirl")
        if img is None or img.width() != sw or img.height() != sh:
            img = s["swirl"] = QPixmap(sw, sh)
        img.fill(Qt.GlobalColor.transparent)
        q = QPainter(img)
        g = QConicalGradient(QPointF(sw / 2, sh * 0.55), (now * 14) % 360)
        for i in range(9):
            g.setColorAt(i / 8, _rgba(border, 0.07 * op) if i % 2 == 0 else _rgba(border, 0.0))
        q.fillRect(QRectF(0, 0, sw, sh), QBrush(g))
        q.end()
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QRectF(0, 0, w, h), img, QRectF(0, 0, sw, sh))
        p.restore()
        specks = s.setdefault("specks", [[rng.uniform(0, 6.28), rng.uniform(40, max(60, max(w, h) * 0.7)),
                                          rng.uniform(0.15, 0.4), rng.uniform(1.0, 2.2), rng.random() < 0.6]
                                         for _ in range(26)])
        p.setPen(Qt.PenStyle.NoPen)
        for q in specks:
            q[0] += q[2] * dt
            p.setBrush(_rgba(border if q[4] else QColor("#3df2ff"), 0.45 * op))
            p.drawEllipse(QPointF(cx + math.cos(q[0]) * q[1], cy + math.sin(q[0]) * q[1] * 0.8), q[3], q[3])
        nxt = s.setdefault("flash", now + rng.uniform(6, 12))
        if now > nxt:
            ft = now - nxt
            if ft < 0.22:
                p.fillRect(QRectF(0, 0, w, h), _rgba(border, 0.10 * op * (1 - ft / 0.22)))
            else:
                s["flash"] = now + rng.uniform(8, 15)
    elif fx == "dota":                                # embers rising, the rune ring breathing
        cx, cy, R = w / 2, h * 0.72, min(w, h) * 0.32
        pulse = 0.5 + 0.5 * math.sin(now * 1.3)
        g = QRadialGradient(QPointF(cx, cy), R * 1.1)
        g.setColorAt(0, _rgba(user, 0.0))
        g.setColorAt(0.75, _rgba(user, 0.05 * op * pulse))
        g.setColorAt(0.9, _rgba(user, 0.10 * op * pulse))
        g.setColorAt(1, _rgba(user, 0.0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), R * 1.1, R * 1.1)
        em = s.setdefault("em", [])
        while len(em) < max(10, w // 18):
            em.append([rng.uniform(0, w), h + rng.uniform(0, 80), rng.uniform(-10, 10), rng.uniform(22, 60),
                       rng.uniform(1.0, 2.4), rng.uniform(0, 6.28)])
        for e_ in em:
            e_[0] += (e_[2] + 10 * math.sin(now * 1.5 + e_[5])) * dt
            e_[1] -= e_[3] * dt
            life = max(0.0, min(1.0, e_[1] / max(1.0, h)))
            if e_[1] < -8:
                e_[0], e_[1] = rng.uniform(0, w), h + rng.uniform(0, 40)
                continue
            c = _mix(QColor("#ff5a1f"), QColor("#ffd27a"), 1 - life)
            c.setAlphaF(op * 0.75 * life * (0.6 + 0.4 * math.sin(now * 9 + e_[5])))
            p.setBrush(c)
            p.drawEllipse(QPointF(e_[0], e_[1]), e_[4], e_[4])
    elif fx == "gta":                                 # glints dancing on the water
        hz = h * 0.74
        gl = s.setdefault("gl", [[rng.uniform(0, w), rng.uniform(hz + 4, h), rng.uniform(6, 26), rng.uniform(0, 6.28),
                                  rng.uniform(1.5, 3.5)] for _ in range(max(8, w // 30))])
        for q in gl:
            a = 0.5 + 0.5 * math.sin(now * q[4] + q[3])
            depth = (q[1] - hz) / max(1.0, h - hz)
            p.setPen(QPen(QColor(255, 190, 220, int(255 * 0.35 * op * a * (1 - depth * 0.6))), 1.2))
            p.drawLine(QPointF(q[0] - q[2] / 2, q[1]), QPointF(q[0] + q[2] / 2, q[1]))
    elif fx == "pubg":                                # a plane crosses now and then and drops a crate
        period, fly = 18.0, 7.0
        t = (now - s["t0"]) % period
        if t < fly + 5.0:
            x0, y0, x1, y1 = -40.0, h * 0.10, w + 40.0, h * 0.24
            k = min(1.0, t / fly)
            ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
            light = QColor(232, 220, 180)
            if t < fly:
                pen = QPen(_rgba(light, 0.14 * op), 1.2, Qt.PenStyle.CustomDashLine)
                pen.setDashPattern([2.0, 4.0])
                p.setPen(pen)
                p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
                px, py = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
                p.save()
                p.translate(px, py)
                p.rotate(ang)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_rgba(light, 0.42 * op))
                p.drawRoundedRect(QRectF(-11, -2, 22, 4), 2, 2)                     # fuselage
                p.drawPolygon(QPolygonF([QPointF(-2, -1), QPointF(3, -1), QPointF(-1, -12), QPointF(-4, -12)]))
                p.drawPolygon(QPolygonF([QPointF(-2, 1), QPointF(3, 1), QPointF(-1, 12), QPointF(-4, 12)]))
                p.drawPolygon(QPolygonF([QPointF(-11, -1), QPointF(-8, -1), QPointF(-10, -5), QPointF(-12, -5)]))
                p.drawPolygon(QPolygonF([QPointF(-11, 1), QPointF(-8, 1), QPointF(-10, 5), QPointF(-12, 5)]))
                p.restore()
            td = t - fly * 0.5                                                      # crate dropped mid-way
            if td > 0:
                dx, dy = x0 + (x1 - x0) * 0.5, y0 + (y1 - y0) * 0.5
                cy_ = dy + 18 + td * 34
                fade = max(0.0, min(1.0, (fly * 0.5 + 5.0 - td) / 1.5))
                if cy_ < h + 30 and fade > 0:
                    p.save()
                    p.setOpacity(p.opacity() * 0.55 * op * fade)
                    sw = 4 * math.sin(td * 1.6)
                    draw_chute(p, dx + sw, cy_ - 34, 30, 26)
                    draw_crate(p, dx + sw, cy_, 14)
                    p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# Big one-off effects
# ══════════════════════════════════════════════════════════════════════════════

def burst_init(b: dict, w: float, h: float):
    fx, x, y = b["fx"], b["x"], b["y"]
    rnd = random.uniform
    if fx == "football":
        left = random.random() < 0.5
        b["sx"], b["sy"] = (-30.0 if left else w + 30.0), h + 30.0
        b["ctrl"] = ((b["sx"] + x) / 2, min(y, h) - h * 0.45 - 40)
        b["conf"] = [(rnd(-1, 1) * 260, rnd(-420, -120), rnd(3, 7), rnd(0, 360), rnd(-600, 600),
                      random.random() < 0.55) for _ in range(46)]
        b["label"] = T("GOAL!")
    elif fx == "valorant":
        b["shards"] = [(rnd(0, 6.283), rnd(220, 560), rnd(6, 16), rnd(0, 360), rnd(-720, 720),
                        random.choice(("#ff4655", "#ece8e1", "#3ee6c1")), rnd(0.55, 1.0)) for _ in range(18)]
        b["ang"] = rnd(18, 34)
    elif fx == "cs":
        b["kind"] = "flash" if random.random() < 0.6 else "smoke"
        b["dur"] = 1.6 if b["kind"] == "flash" else 2.4
        b["puffs"] = [(rnd(0, 6.283), rnd(20, 90), rnd(50, 105), rnd(0, 0.5), rnd(0.75, 1.0)) for _ in range(14)]
    elif fx == "fortnite":
        b["stars"] = [(rnd(0, 6.283), rnd(160, 420), rnd(6, 13), rnd(0, 6.28), rnd(-6, 6),
                       random.choice(("#ffe23d", "#3df2ff", "#ff5ad7", "#ffffff"))) for _ in range(16)]
        b["rmax"] = math.hypot(max(x, w - x), max(y, h - y)) + 40
    elif fx == "dota":
        b["sparks"] = [(rnd(0, 6.283), rnd(80, 260), rnd(1.5, 3.2), rnd(0.5, 1.0)) for _ in range(30)]
        b["rot"] = rnd(0, 360)
    elif fx == "gta":
        b["stars_y"] = max(30.0, y - 46) if y > 80 else y + 46
    elif fx == "pubg":
        b["sw"] = rnd(0, 6.28)
        b["smoke"] = [(rnd(0, 0.9), rnd(-14, 14), rnd(30, 70), rnd(12, 26)) for _ in range(16)]


def _ease_out(k):
    return 1 - (1 - max(0.0, min(1.0, k))) ** 3


def burst_paint(p: QPainter, b: dict, t: float, k: float, w: float, h: float):
    fx, x, y = b["fx"], b["x"], b["y"]
    c1, c2 = b["c1"], b["c2"]
    full = QRectF(0, 0, w, h)
    if fx == "football":
        T_HIT = 0.42
        if t < T_HIT + 0.35:                          # the shot: a curling ball into the message
            u = min(1.0, t / T_HIT)
            sx, sy = b["sx"], b["sy"]
            cx_, cy_ = b["ctrl"]
            bx = (1 - u) ** 2 * sx + 2 * (1 - u) * u * cx_ + u * u * x
            by = (1 - u) ** 2 * sy + 2 * (1 - u) * u * cy_ + u * u * y
            r = 18 - 6 * u
            if t > T_HIT:
                r *= max(0.0, 1 - (t - T_HIT) / 0.35)
            if r > 1:
                p.save()
                p.translate(bx, by)
                p.rotate(t * 900)
                draw_ball(p, 0, 0, r)
                p.restore()
        if t >= T_HIT:                                # net ripple + flash + confetti + GOAL!
            tt = t - T_HIT
            if tt < 0.18:
                p.fillRect(full, QColor(255, 255, 255, int(70 * (1 - tt / 0.18))))
            if tt < 0.8:
                bulge = 26 * math.exp(-tt * 4) * math.cos(tt * 14)
                a = 0.75 * (1 - tt / 0.8)
                p.setPen(QPen(QColor(255, 255, 255, int(255 * a)), 1.2))
                sp, n = 13.0, 7
                for axis in (0, 1):
                    for i in range(-n, n + 1):
                        pts = []
                        for j in range(-n, n + 1):
                            gx, gy = (i * sp, j * sp) if axis == 0 else (j * sp, i * sp)
                            d = math.hypot(gx, gy)
                            f = math.exp(-(d / 55.0) ** 2)
                            push = bulge * f / max(1.0, d) if d > 0 else 0
                            pts.append(QPointF(x + gx + gx * push, y + gy + gy * push))
                        p.drawPolyline(QPolygonF(pts))
            p.setPen(Qt.PenStyle.NoPen)
            for vx, vy, sz, rot, vr, green in b["conf"]:
                if tt > 1.5:
                    break
                px, py = x + vx * tt, y + vy * tt + 380 * tt * tt
                p.save()
                p.translate(px, py)
                p.rotate(rot + vr * tt)
                cc = QColor("#4ade80") if green else QColor("#ffffff")
                cc.setAlphaF(max(0.0, 1 - tt / 1.5))
                p.fillRect(QRectF(-sz / 2, -sz / 4, sz, sz / 2), cc)
                p.restore()
            if tt > 0.03:
                u = tt - 0.03
                s = 0.35 + 0.85 * _ease_out(u / 0.25) - 0.2 * _ease_out(max(0.0, u - 0.25) / 0.3)
                fade = max(0.0, min(1.0, (b["dur"] - t) / 0.45))
                f = QFont("Segoe UI")
                f.setPixelSize(int(max(28, min(w * 0.17, 70))))
                f.setWeight(QFont.Weight.Black)
                f.setItalic(True)
                path = QPainterPath()
                path.addText(0, 0, f, b.get("label") or "GOAL!")
                br = path.boundingRect()
                path.translate(-br.center())
                ty = max(br.height() * 0.8, min(h - br.height() * 0.8, y - 70 if y > h * 0.4 else y + 70))
                p.save()
                p.translate(w / 2, ty)
                p.scale(s, s)
                p.setOpacity(fade)
                p.setBrush(Qt.BrushStyle.NoBrush)
                for wdt, col in ((16, QColor(74, 222, 128, 70)), (8, QColor("#0b3d12"))):
                    p.setPen(QPen(col, wdt, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    p.drawPath(path)
                g = QLinearGradient(0, br.top() - br.center().y(), 0, br.bottom() - br.center().y())
                g.setColorAt(0, QColor("#ffffff"))
                g.setColorAt(1, QColor("#d6ffd9"))
                p.fillPath(path, QBrush(g))
                p.restore()
    elif fx == "valorant":
        if t < 0.14:
            p.fillRect(full, _rgba(c1, 0.20 * (1 - t / 0.14)))
        ang = b["ang"]
        grow = _ease_out(t / 0.16)
        thick = 10 * max(0.0, 1 - max(0.0, t - 0.16) / 0.55)
        if thick > 0.2:
            for a in (ang, -ang):
                ln = max(w, h) * 1.6 * grow
                p.save()
                p.translate(x, y)
                p.rotate(a)
                for wd, col in ((thick * 2.6, _rgba(c1, 0.35)), (thick, QColor("#ece8e1"))):
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(col)
                    p.drawPolygon(QPolygonF([QPointF(-ln / 2, 0), QPointF(-ln / 2 + 30, -wd / 2),
                                             QPointF(ln / 2, 0), QPointF(ln / 2 - 30, wd / 2)]))
                p.restore()
        dk = min(1.0, t / 0.6)                        # angular ring
        if dk < 1:
            r_ = 12 + 170 * _ease_out(dk)
            p.save()
            p.translate(x, y)
            p.rotate(45)
            p.setPen(QPen(_rgba(c1, 0.9 * (1 - dk)), 3 * (1 - dk) + 0.5, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(-r_ / 2, -r_ / 2, r_, r_))
            p.restore()
        p.setPen(Qt.PenStyle.NoPen)
        for a, sp, sz, rot, vr, col, life in b["shards"]:
            lk = t / (b["dur"] * life)
            if lk >= 1:
                continue
            d = sp * t * (1 - 0.35 * lk)
            p.save()
            p.translate(x + math.cos(a) * d, y + math.sin(a) * d)
            p.rotate(rot + vr * t)
            p.setBrush(_rgba(QColor(col), 1 - lk))
            p.drawPolygon(QPolygonF([QPointF(0, -sz), QPointF(sz * 0.35, sz * 0.5), QPointF(-sz * 0.35, sz * 0.5)]))
            p.restore()
    elif fx == "cs":
        if b["kind"] == "flash":                      # flashbang: blinding white, slowly clearing
            a = (t / 0.06) if t < 0.06 else 1.0 if t < 0.28 else max(0.0, 1 - (t - 0.28) / (b["dur"] - 0.28)) ** 1.6
            p.fillRect(full, QColor(255, 255, 255, int(235 * a)))
            g = QRadialGradient(QPointF(x, y), 140)
            g.setColorAt(0, _rgba(QColor("#fff2c0"), 0.6 * a))
            g.setColorAt(1, _rgba(QColor("#fff2c0"), 0))
            p.fillRect(full, QBrush(g))
        else:                                         # smoke grenade: grey cloud blooming out
            p.setPen(Qt.PenStyle.NoPen)
            for a, dist, rr, delay, shade in b["puffs"]:
                lt = t - delay
                if lt <= 0:
                    continue
                kk = min(1.0, lt / (b["dur"] - delay))
                grow = _ease_out(lt / 0.9)
                px, py = x + math.cos(a) * dist * grow, y + math.sin(a) * dist * grow * 0.7 - 20 * lt
                r_ = 12 + rr * grow
                al = 0.62 * (1 - kk ** 2)
                cc = QColor(int(200 * shade), int(200 * shade), int(192 * shade))
                g = QRadialGradient(QPointF(px, py), r_)
                g.setColorAt(0, _rgba(cc, al))
                g.setColorAt(0.7, _rgba(cc, al * 0.6))
                g.setColorAt(1, _rgba(cc, 0))
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(px, py), r_, r_)
    elif fx == "fortnite":
        T_IN = 0.7
        if t < T_IN + 0.25:                           # the storm wall closes in on the message
            u = min(1.0, t / T_IN)
            r_ = b["rmax"] - (b["rmax"] - 60) * (1 - (1 - u) ** 2)
            fade = 1.0 if t < T_IN else max(0.0, 1 - (t - T_IN) / 0.25)
            outside = QPainterPath()
            outside.addRect(full)
            hole = QPainterPath()
            hole.addEllipse(QPointF(x, y), r_, r_)
            p.fillPath(outside.subtracted(hole), _rgba(c2, 0.26 * fade))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for wd, al, col in ((18, 0.18, c2), (8, 0.45, c2), (2.5, 0.95, _mix(c2, WHITE, 0.6))):
                p.setPen(QPen(_rgba(col, al * fade), wd))
                p.drawEllipse(QPointF(x, y), r_, r_)
        if t >= T_IN:                                 # …then pops into stars
            tt = t - T_IN
            if tt < 0.25:
                g = QRadialGradient(QPointF(x, y), 120)
                g.setColorAt(0, _rgba(WHITE, 0.7 * (1 - tt / 0.25)))
                g.setColorAt(1, _rgba(c1, 0))
                p.fillRect(full, QBrush(g))
            p.setPen(Qt.PenStyle.NoPen)
            life = b["dur"] - T_IN
            for a, sp, sz, rot, vr, col in b["stars"]:
                kk = tt / life
                d = sp * _ease_out(kk) * 0.9
                p.setBrush(_rgba(QColor(col), 1 - kk))
                p.drawPolygon(_star(x + math.cos(a) * d, y + math.sin(a) * d + 60 * tt * tt, sz * (1 - 0.4 * kk), rot + vr * tt))
    elif fx == "dota":                                # golden rune circle + light pillar + sparks
        gold, ember = c1, QColor("#ff5a1f")
        fade = max(0.0, min(1.0, (b["dur"] - t) / 0.5))
        if t < 0.6:                                   # pillar of light from above
            a = math.sin(math.pi * t / 0.6)
            g = QLinearGradient(x - 26, 0, x + 26, 0)
            g.setColorAt(0, _rgba(gold, 0))
            g.setColorAt(0.5, _rgba(_mix(gold, WHITE, 0.5), 0.55 * a))
            g.setColorAt(1, _rgba(gold, 0))
            p.fillRect(QRectF(x - 26, 0, 52, y), QBrush(g))
        grow = _ease_out(t / 0.45)
        R = 26 + 64 * grow
        p.save()
        p.translate(x, y)
        p.scale(1.0, 0.55)                            # lying on the floor
        p.setOpacity(fade)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for wd, al in ((7, 0.25), (2, 0.95)):
            p.setPen(QPen(_rgba(gold, al), wd))
            p.drawEllipse(QPointF(0, 0), R, R)
            p.drawEllipse(QPointF(0, 0), R * 0.78, R * 0.78)
        p.rotate(b["rot"] + t * 90)
        p.setPen(QPen(_rgba(_mix(gold, WHITE, 0.3), 0.9), 1.6))
        p.drawPolygon(_pentagon(0, 0, R * 0.76, 0))
        star = _pentagon(0, 0, R * 0.76, 0)
        p.drawPolyline(QPolygonF([star[i % 5] for i in (0, 2, 4, 1, 3, 0)]))
        p.setPen(QPen(_rgba(gold, 0.8), 1.2))
        for i in range(16):
            a = i * math.pi / 8
            p.drawLine(QPointF(math.cos(a) * R * 0.82, math.sin(a) * R * 0.82),
                       QPointF(math.cos(a + 0.1) * R * 0.96, math.sin(a + 0.1) * R * 0.96))
        p.restore()
        if t < 0.25:
            gl = QRadialGradient(QPointF(x, y), 110)
            gl.setColorAt(0, _rgba(_mix(gold, WHITE, 0.4), 0.5 * (1 - t / 0.25)))
            gl.setColorAt(1, _rgba(gold, 0))
            p.fillRect(full, QBrush(gl))
        p.setPen(Qt.PenStyle.NoPen)
        for a, sp, sz, life in b["sparks"]:
            lk = t / (b["dur"] * life)
            if lk >= 1:
                continue
            d = sp * _ease_out(lk)
            p.setBrush(_rgba(_mix(QColor("#ffe7a8"), ember, lk), 1 - lk))
            p.drawEllipse(QPointF(x + math.cos(a) * d, y + math.sin(a) * d * 0.55 - 70 * t), sz, sz)
    elif fx == "gta":                                 # police lights + wanted stars popping in
        fade = max(0.0, min(1.0, (b["dur"] - t) / 0.4))
        if t < 1.3:
            ph = int(t / 0.16) % 2
            a = 0.22 * (1 - t / 1.3)
            red, blue = QColor(255, 40, 60), QColor(40, 110, 255)
            left, right = (red, blue) if ph == 0 else (blue, red)
            for col, x0 in ((left, 0.0), (right, w / 2)):
                g = QRadialGradient(QPointF(x0 + w / 4, 0), max(w, h) * 0.7)
                g.setColorAt(0, _rgba(col, a))
                g.setColorAt(1, _rgba(col, 0))
                p.fillRect(QRectF(x0, 0, w / 2, h), QBrush(g))
        n = 5
        sz = max(11.0, min(20.0, w / 22))
        gap = sz * 2.3
        sy = b["stars_y"]
        for i in range(n):
            ti = t - 0.12 - i * 0.12
            sx = w / 2 + (i - (n - 1) / 2) * gap
            p.setPen(QPen(QColor(0, 0, 0, int(200 * fade)), 2.2))
            p.setBrush(QColor(20, 20, 24, int(120 * fade)))
            p.drawPolygon(_star(sx, sy, sz, 0))
            if ti > 0:
                pop = 1 + 0.6 * math.exp(-ti * 9) * math.cos(ti * 18)
                blink = 0.75 + 0.25 * math.sin(t * 16) if t > 1.0 else 1.0
                p.setPen(QPen(QColor(0, 0, 0, int(220 * fade)), 2.0))
                p.setBrush(_rgba(QColor("#ffffff"), fade * blink))
                p.drawPolygon(_star(sx, sy, sz * pop, 0))
                if ti < 0.3:
                    gl = QRadialGradient(QPointF(sx, sy), sz * 2.4)
                    gl.setColorAt(0, _rgba(QColor("#ffe9a0"), 0.6 * (1 - ti / 0.3)))
                    gl.setColorAt(1, _rgba(QColor("#ffe9a0"), 0))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QBrush(gl))
                    p.drawEllipse(QPointF(sx, sy), sz * 2.4, sz * 2.4)
    elif fx == "pubg":
        T_LAND = 1.15
        u = min(1.0, t / T_LAND)
        cy_ = -70 + (y + 70) * _ease_out(u * 0.92 + 0.08 * u * u)
        sw = 0.0 if t >= T_LAND else 14 * math.sin(b["sw"] + t * 4.5) * (1 - u)
        cx_ = x + sw
        if t >= T_LAND:                               # red smoke plume after landing
            tt = t - T_LAND
            p.setPen(Qt.PenStyle.NoPen)
            for delay, dx, rise, rr in b["smoke"]:
                lt = tt - delay
                if lt <= 0:
                    continue
                kk = min(1.0, lt / 1.25)
                px, py = x + dx + 18 * lt, y - 10 - rise * lt * 1.6
                r_ = rr * (0.5 + kk)
                g = QRadialGradient(QPointF(px, py), r_)
                g.setColorAt(0, _rgba(QColor("#e8402a"), 0.72 * (1 - kk)))
                g.setColorAt(1, _rgba(QColor("#e8402a"), 0))
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(px, py), r_, r_)
            if tt < 0.5:                              # dust ring
                dk = tt / 0.5
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(_rgba(QColor("#d8c79a"), 0.6 * (1 - dk)), 3))
                p.drawEllipse(QPointF(x, y + 12), 20 + 70 * dk, (20 + 70 * dk) * 0.3)
        land = max(0.0, t - T_LAND)
        chute_op = 1.0 if t < T_LAND else max(0.0, 1 - land / 0.5)
        if chute_op > 0:
            draw_chute(p, cx_ + land * 60, cy_ - 62 + land * 20, 58, 50, chute_op)
        bounce = 6 * math.sin(min(1.0, land / 0.25) * math.pi) if land > 0 else 0
        fade = max(0.0, min(1.0, (b["dur"] - t) / 0.4))
        p.save()
        p.setOpacity(fade)
        draw_crate(p, cx_, cy_ - bounce, 34)
        p.restore()
