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
import streamer_themes as sth
import packs
import pack_render as pr          # R3sTivE + hamid_scorpion themes plug in here (theme_fx "r3stive" / "scorpion")

GAME_FX = ("football", "valorant", "cs", "fortnite", "pubg", "dota", "gta", "minecraft")
GAME_BG_ANIMATED = {"valorant", "cs", "fortnite", "pubg", "dota", "gta", "minecraft"}   # the football pitch does not move
GAME_RAIN = {"football": "football"}                            # theme rain now and then: drawn footballs
BURST_DUR = {"football": 2.1, "valorant": 1.15, "cs": 1.6, "fortnite": 1.7, "pubg": 2.4, "dota": 1.7, "gta": 1.9, "minecraft": 1.9}
# several big effects per game theme – one is picked at random each time (the first is the original one)
VARIANTS = {
    "football": ("goal", "redcard", "volley"),
    "valorant": ("slash", "wall", "dash"),
    "cs": ("flash", "smoke", "spray"),
    "fortnite": ("storm", "build", "rays"),
    "pubg": ("airdrop", "bombard", "pan"),
    "dota": ("rune", "meteor", "arcane"),
    "gta": ("stars", "cash", "speed"),
    "minecraft": ("tnt", "blockbreak", "xp"),
}
VARIANT_DUR = {"smoke": 2.4, "redcard": 1.7, "volley": 1.4, "wall": 1.5, "dash": 0.95, "spray": 1.4, "build": 1.5,
               "rays": 1.6, "bombard": 2.2, "pan": 1.5, "meteor": 1.6, "arcane": 1.6, "cash": 2.1, "speed": 1.2,
               "tnt": 1.9, "blockbreak": 1.6, "xp": 1.8}
FORCE_VARIANT: Optional[str] = None     # tests only: always play this variant
# streamer themes use the same machinery
class PlusPacks(frozenset):
    """A set of theme ids that also holds every pack theme ("pack:<id>") – optionally only those *test* accepts."""
    def __new__(cls, items=(), test=None):
        obj = super().__new__(cls, items)
        obj._test = test
        return obj

    def __contains__(self, fx):
        if frozenset.__contains__(self, fx):
            return True
        return packs.is_pack_fx(fx) and packs.pack_of_fx(fx) is not None and packs.theme_of_fx(fx) is not None \
            and (self._test is None or bool(self._test(fx)))

    def __or__(self, other):
        return PlusPacks(frozenset(self) | frozenset(other), self._test)

    __ror__ = __or__


def plus_packs(items, test=None) -> PlusPacks:
    return PlusPacks(items, test)


GAME_FX = PlusPacks(GAME_FX + sth.STREAMER_FX)
GAME_BG_ANIMATED = PlusPacks(set(GAME_BG_ANIMATED) | set(sth.STREAMER_FX), pr.has_motion)
GAME_RAIN.update(sth.RAIN)
BURST_DUR.update(sth.BURST_DUR)
VARIANTS.update(sth.VARIANTS)
VARIANT_DUR.update(sth.VARIANT_DUR)

# more game themes; app.py appends these to its GAME_THEMES list
EXTRA_GAME_THEMES = [
    ("Minecraft style", {"color_text": "#ffffff", "color_user": "#ffff55", "bubble_bg": "#3c3c3c", "name_bg": "#7a5634",
                         "border_color": "#111111", "bg": "#5f8fd8", "bubble_alpha": 0.94, "theme_fx": "minecraft",
                         "theme_font": "", "bg_alpha": 0.8}),
]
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


def _pixels(p, w, h, rng, size, cols, chance):
    """Blocky pixel noise: squares of *size* px in one of *cols* (QColor with alpha)."""
    p.setPen(Qt.PenStyle.NoPen)
    for yy in range(0, h, size):
        for xx in range(0, w, size):
            if rng.random() < chance:
                p.setBrush(rng.choice(cols))
                p.drawRect(QRectF(xx, yy, size, size))


def _mc_body(p, w, h):                          # cobble-ish stone pixels
    rng = random.Random(61)
    _pixels(p, w, h, rng, 2, [QColor(255, 255, 255, 22), QColor(255, 255, 255, 36), QColor(0, 0, 0, 40),
                              QColor(0, 0, 0, 64)], 0.55)


def _mc_tab(p, w, h):                           # dirt pixels
    rng = random.Random(67)
    _pixels(p, w, h, rng, 2, [QColor(255, 220, 170, 30), QColor(60, 30, 10, 70), QColor(40, 20, 5, 100),
                              QColor(150, 110, 70, 50)], 0.6)


_TILE = {
    ("minecraft", "body"): (32, 32, _mc_body), ("minecraft", "tab"): (32, 32, _mc_tab),
    ("dota", "body"): (96, 96, _dota_body), ("dota", "tab"): (40, 40, _dota_tab),
    ("gta", "body"): (8, 4, _gta_body), ("gta", "tab"): (10, 10, _gta_tab),
    ("football", "body"): (44, 44, _football_body), ("football", "tab"): (44, 44, _football_tab),
    ("valorant", "body"): (120, 120, _valorant_body), ("valorant", "tab"): (12, 12, _valorant_tab),
    ("cs", "body"): (160, 48, _cs_body), ("cs", "tab"): (8, 8, _cs_tab),
    ("fortnite", "body"): (28, 28, _fortnite_body), ("fortnite", "tab"): (6, 6, _fortnite_tab),
    ("pubg", "body"): (150, 150, _pubg_body), ("pubg", "tab"): (96, 32, _pubg_tab),
}
_TILE.update(sth.TILES)
try:                                  # newer game tiles: GTA city print, Fortnite storm grid, R3sTivE grill
    import theme_tex as _tt
    _TILE.update(_tt.GAME_TILES)
except ImportError:
    pass


def tile(fx: str, part: str) -> Optional[QPixmap]:
    if packs.is_pack_fx(fx):
        return pr.tile(fx, part)
    spec = _TILE.get((fx, part))
    if spec is None:
        return None
    w, h, draw = spec
    return _tile(("tile", fx, part), w, h, draw)


def _texture(p: QPainter, path: QPainterPath, rect: QRectF, pm: Optional[QPixmap], op: float, shift: float = -1.0):
    """shift 0–1: start at that spot of the tile (a pack's textures.scatter), -1: the tile's own grid."""
    if pm is None or op <= 0.01:
        return
    p.save()
    p.setClipPath(path, Qt.ClipOperation.IntersectClip)
    p.setOpacity(p.opacity() * op)
    br = QBrush(pm)
    if shift >= 0:
        sz = pm.deviceIndependentSize()
        br.setTransform(QTransform.fromTranslate(rect.left() - shift * sz.width(),
                                                 rect.top() - ((shift * 7.31) % 1.0) * sz.height()))
    p.fillRect(rect, br)
    p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# Message shape, decoration, glow, name font
# ══════════════════════════════════════════════════════════════════════════════

def radius(fx: str, rad: float) -> float:
    if packs.is_pack_fx(fx):
        return pr.radius(fx, rad)
    if fx in sth.STREAMER_FX:
        return sth.radius(fx, rad)
    if fx == "pubg":
        return min(rad, 5.0)
    if fx == "fortnite":
        return max(rad, 10.0)
    if fx == "dota":
        return min(rad, 6.0)
    if fx == "minecraft":
        return 0.0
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
    if packs.is_pack_fx(fx):
        return pr.glow(fx)
    if fx in sth.STREAMER_FX:
        return sth.glow(fx)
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
    if fx == "minecraft":
        return QColor("#000000"), 0.32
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
    "minecraft": ("Consolas", None, 100.0, QFont.Weight.Bold, False),
}
NAME_FONT.update(sth.NAME_FONT)
# the same for the OBS page (CSS)
NAME_CSS = {
    "football": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.04em",
    "valorant": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.08em;font-weight:600",
    "cs": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.07em",
    "fortnite": "font-weight:900",
    "pubg": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.06em",
    "dota": "font-family:Georgia,var(--font);font-variant:small-caps;letter-spacing:.04em",
    "gta": "font-weight:900;font-style:italic",
    "minecraft": "font-family:Consolas,var(--font);font-weight:700",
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
    spec = pr.name_font(fx) if packs.is_pack_fx(fx) else NAME_FONT.get(fx)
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
                 tab: QRectF, body: QRectF, rtl: bool, seed: float = 0.0, special: bool = False):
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
    top = pr.texture_opacity(fx) / 0.5 if packs.is_pack_fx(fx) else 1.0   # packs set their own texture strength
    if not (packs.is_pack_fx(fx) and pr.texture_drift(fx)):         # a moving pack texture is drawn live
        _texture(p, body_path, body, tile(fx, "body"), min(1.0, tex * top),
                 seed if packs.is_pack_fx(fx) and pr.texture_scatter(fx) else -1.0)
    _texture(p, tab_path, tab, tile(fx, "tab"), min(1.0, tex * top))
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
    elif fx == "minecraft":
        p.save()                                      # grass on top of the dirt name tab, dripping down
        p.setClipPath(tab_path)
        p.setPen(Qt.PenStyle.NoPen)
        p.fillRect(QRectF(tab.left(), tab.top(), tab.width(), 4), QColor("#5fa83a"))
        rng = random.Random(int(tab.width() * 7 + tab.height()))
        xx = tab.left()
        while xx < tab.right():
            d = rng.choice((0, 2, 2, 4, 6))
            if d:
                p.fillRect(QRectF(xx, tab.top() + 4, 2, d), QColor("#4f9230"))
            if rng.random() < 0.5:
                p.fillRect(QRectF(xx, tab.top() + rng.choice((0, 2)), 2, 2), QColor("#79c24a"))
            xx += 2
        p.restore()
        p.save()                                      # block bevel: light top/left, dark bottom/right
        p.setClipPath(body_path)
        p.setPen(QPen(QColor(255, 255, 255, int(60 * tex)), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawLine(QPointF(body.left() + 2, body.top() + 3), QPointF(body.right() - 2, body.top() + 3))
        p.drawLine(QPointF(body.left() + 3, body.top() + 2), QPointF(body.left() + 3, body.bottom() - 2))
        p.setPen(QPen(QColor(0, 0, 0, int(90 * tex)), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawLine(QPointF(body.left() + 2, body.bottom() - 3), QPointF(body.right() - 2, body.bottom() - 3))
        p.drawLine(QPointF(body.right() - 3, body.top() + 2), QPointF(body.right() - 3, body.bottom() - 2))
        p.restore()
        stroke(QColor(17, 17, 17, 240), max(2.0, bw + 1), Qt.PenJoinStyle.MiterJoin)
        p.drawPath(shape)
    elif fx in sth.STREAMER_FX:
        sth.paint_bubble(p, fx, st, shape, tab_path, body_path, tab, body, rtl, tex)
    elif packs.is_pack_fx(fx):
        pr.paint_bubble(p, fx, st, shape, tab_path, body_path, tab, body, rtl, tex, seed, special)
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
    fill = (pr.shape(fx) or {}).get("compact_fill") if packs.is_pack_fx(fx) else None
    fill = 0.55 if fill is None else float(fill)
    a = max(0.0, min(1.0, st.bubble_alpha)) * fill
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
    """A classic black-and-white football: white panels, black pentagons, seams – drawn from scratch."""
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
    pr = r * 0.33
    centre = _pentagon(cx, cy, pr, 0)
    outer = []
    for i in range(5):                                 # five pentagons around, near the edge
        a = i * 2 * math.pi / 5 - math.pi / 2 + math.pi / 5
        outer.append((cx + r * 0.84 * math.cos(a), cy + r * 0.84 * math.sin(a), a))
    p.setPen(QPen(QColor(60, 64, 70, 220), max(0.7, r * 0.06)))
    for i in range(5):                                 # seams: centre patch → outer patches, and around
        a = i * 2 * math.pi / 5 - math.pi / 2
        mid = (cx + r * 0.62 * math.cos(a), cy + r * 0.62 * math.sin(a))
        p.drawLine(QPointF(cx + pr * math.cos(a), cy + pr * math.sin(a)), QPointF(*mid))
        for ox, oy, _ in (outer[i - 1], outer[i]):
            p.drawLine(QPointF(*mid), QPointF(ox, oy))
        p.drawLine(QPointF(*mid), QPointF(cx + r * 1.1 * math.cos(a), cy + r * 1.1 * math.sin(a)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(dark)
    p.drawPolygon(centre)
    for ox, oy, a in outer:
        p.drawPolygon(_pentagon(ox, oy, pr * 0.8, a + math.pi / 2))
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
    """Pixmap for a drawn rain drop (footballs, R3sTivE's hot dogs)."""
    def draw(p, w, h):
        if kind == "hotdog":
            sth.rain_draw(kind, p, w, h)
            return
        if packs.is_pack_fx(kind):
            pr.rain_draw(kind, p, w, h)
            return
        draw_ball(p, w / 2, h / 2, w / 2 - 1.5)
    return _tile(("rain", kind, size, dpr), size, size, draw, dpr)


def _P(*pts) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _icon(key, draw, bg_draw, ring: QColor, size: int = 24) -> QPixmap:
    """Round 24 px icon (drawn at 2× for sharp edges): background, picture, coloured ring."""
    def full(p, w, h):
        c = QPainterPath()
        c.addEllipse(QRectF(0.5, 0.5, w - 1, h - 1))
        p.save()
        p.setClipPath(c)
        bg_draw(p, w, h)
        draw(p, w, h)
        p.restore()
        p.setPen(QPen(ring, 1.3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(0.8, 0.8, w - 1.6, h - 1.6))
    return _tile(("icon",) + tuple(key) + (size,), size, size, full, 2.0)


def _radial_bg(c0, c1):
    def f(p, w, h):
        g = QRadialGradient(QPointF(w / 2, h / 2), w * 0.7)
        g.setColorAt(0, QColor(c0))
        g.setColorAt(1, QColor(c1))
        p.fillRect(QRectF(0, 0, w, h), QBrush(g))
    return f


def _lin_bg(c0, c1, vertical=True):
    def f(p, w, h):
        g = QLinearGradient(0, 0, 0, h) if vertical else QLinearGradient(0, 0, w, h)
        g.setColorAt(0, QColor(c0))
        g.setColorAt(1, QColor(c1))
        p.fillRect(QRectF(0, 0, w, h), QBrush(g))
    return f


def _ink(p, c="#120c08", wdt=0.9):
    p.setPen(QPen(QColor(c), wdt, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))


# ── game themes: the game's most iconic object, in its colours ──
def _ic_football(p, w, h):
    draw_ball(p, w / 2, h / 2, w * 0.36)


def _ic_minecraft(p, w, h):                      # isometric grass block
    rng = random.Random(5)
    top = _P((12, 4), (19.5, 7.8), (12, 11.6), (4.5, 7.8))
    left = _P((4.5, 7.8), (12, 11.6), (12, 20.5), (4.5, 16.7))
    right = _P((12, 11.6), (19.5, 7.8), (19.5, 16.7), (12, 20.5))
    p.setPen(Qt.PenStyle.NoPen)
    for poly, col in ((top, "#6cbb3c"), (left, "#8b5a2b"), (right, "#6a4220")):
        p.setBrush(QColor(col))
        p.drawPolygon(poly)
    p.setBrush(QColor("#5aa332"))                  # grass hanging over the sides
    p.drawPolygon(_P((4.5, 7.8), (12, 11.6), (12, 13.8), (4.5, 10.0)))
    p.setBrush(QColor("#4a8a2a"))
    p.drawPolygon(_P((12, 11.6), (19.5, 7.8), (19.5, 10.0), (12, 13.8)))
    for _ in range(14):                            # pixel speckles
        u, v = rng.random(), rng.random()
        side = rng.random() < 0.5
        if side:
            x, y = 4.5 + 7.5 * u, 7.8 + 3.8 * u + 3 + 6 * v
        else:
            x, y = 12 + 7.5 * u, 11.6 - 3.8 * u + 3 + 6 * v
        p.setBrush(QColor(0, 0, 0, 60) if rng.random() < 0.6 else QColor(255, 230, 180, 40))
        p.drawRect(QRectF(x, y, 1.2, 1.2))
    for _ in range(8):
        u, v = rng.random(), rng.random()
        p.setBrush(QColor("#7fd04a") if rng.random() < 0.5 else QColor("#4f9a2c"))
        p.drawRect(QRectF(6 + 11 * u, 6 + 3.5 * v + 1.5 * math.sin(u * 3), 1.2, 1.2))
    _ink(p, "#1c1208", 0.7)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for poly in (top, left, right):
        p.drawPolygon(poly)


def _ic_pubg(p, w, h):                           # the frying pan
    p.save()
    p.translate(w / 2, h / 2)
    p.rotate(-35)
    _ink(p, "#141414", 0.8)
    p.setBrush(QColor("#6b4a2a"))
    p.drawRoundedRect(QRectF(1, -1.4, 11, 2.8), 1.2, 1.2)
    g = QRadialGradient(QPointF(-5.5, -1.5), 7)
    g.setColorAt(0, QColor("#80868f"))
    g.setColorAt(1, QColor("#2a2d32"))
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(-4, 0), 6.6, 6.6)
    p.setPen(QPen(QColor(220, 225, 232, 170), 0.9))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(-4, 0), 5.3, 5.3)
    p.setPen(QPen(QColor(255, 255, 255, 140), 1.0))
    p.drawArc(QRectF(-8.4, -4.4, 6, 6), 100 * 16, 70 * 16)
    p.restore()


def _ic_fortnite(p, w, h):                       # the loot llama
    body = QPainterPath()
    body.addRoundedRect(QRectF(4.5, 11.5, 11.5, 6.5), 2.5, 2.5)
    neck = QPainterPath()
    neck.addRoundedRect(QRectF(12.8, 5.5, 3.8, 9), 1.5, 1.5)
    head = QPainterPath()
    head.addRoundedRect(QRectF(12.8, 4.6, 7.2, 3.9), 1.8, 1.8)
    shape = body.united(neck).united(head)
    for lx in (5.6, 8.2, 11.6, 14.0):
        leg = QPainterPath()
        leg.addRoundedRect(QRectF(lx, 16.5, 1.9, 4.4), 0.8, 0.8)
        shape = shape.united(leg)
    for ex in (13.3, 15.4):
        ear = QPainterPath()
        ear.addPolygon(_P((ex, 5.2), (ex + 0.8, 1.8), (ex + 1.7, 5.2)))
        shape = shape.united(ear)
    p.fillPath(shape, QColor("#c26bff"))
    p.save()                                       # piñata stripes
    p.setClipPath(shape)
    for i, col in enumerate(("#ff7ad9", "#42d4ff", "#ffe23d", "#ff7ad9")):
        p.fillRect(QRectF(0, 12.2 + i * 1.6, w, 0.8), QColor(col))
    p.fillRect(QRectF(12.8, 8.5, 4, 0.8), QColor("#42d4ff"))
    p.fillRect(QRectF(12.8, 10.6, 4, 0.8), QColor("#ffe23d"))
    p.restore()
    _ink(p, "#2a0f5a", 0.8)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(shape)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#1a0838"))
    p.drawEllipse(QPointF(17.6, 6.3), 0.7, 0.7)
    p.setBrush(QColor("#ff7ad9"))                  # tail
    p.drawEllipse(QPointF(4.3, 12.4), 1.2, 1.2)


def _ic_cs(p, w, h):                             # the planted bomb with an orange glow
    g = QRadialGradient(QPointF(12, 13), 11)
    g.setColorAt(0, QColor(255, 150, 40, 200))
    g.setColorAt(1, QColor(255, 120, 20, 0))
    p.fillRect(QRectF(0, 0, w, h), QBrush(g))
    _ink(p, "#141210", 0.7)
    for i in range(4):                             # explosive bricks
        p.setBrush(QColor("#cdb67c") if i % 2 == 0 else QColor("#b9a066"))
        p.drawRoundedRect(QRectF(4 + i * 4, 9, 4, 9.5), 0.8, 0.8)
    p.setBrush(QColor("#1a1a1a"))
    p.drawRect(QRectF(3.6, 11.6, 16.8, 1.6))       # tape
    p.drawRect(QRectF(3.6, 15.0, 16.8, 1.6))
    p.setBrush(QColor("#2b2f2a"))
    p.drawRoundedRect(QRectF(7.5, 5.2, 9, 5.6), 0.8, 0.8)   # timer / keypad
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ff3a2a"))
    p.drawRect(QRectF(8.6, 6.2, 6.8, 1.8))
    p.setBrush(QColor("#9aa092"))
    for i in range(3):
        p.drawRect(QRectF(8.8 + i * 2.3, 8.7, 1.5, 1.2))
    p.setPen(QPen(QColor("#e8352a"), 0.9))
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath(QPointF(16.5, 7))
    path.cubicTo(20, 6, 21, 10, 19, 12)
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 60, 40, 230))
    p.drawEllipse(QPointF(16.2, 8.9), 0.9, 0.9)


def _ic_valorant(p, w, h):                       # the spike, between sharp red/off-white fangs
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ff4655"))
    p.drawPolygon(_P((2.5, 20), (7.5, 5), (8.5, 12), (6, 21)))
    p.drawPolygon(_P((21.5, 20), (16.5, 5), (15.5, 12), (18, 21)))
    p.setBrush(QColor("#ece8e1"))
    p.drawPolygon(_P((4, 22), (8.5, 14), (7.5, 22)))
    p.drawPolygon(_P((20, 22), (15.5, 14), (16.5, 22)))
    cap = _P((12, 2.5), (15.6, 6.5), (15.6, 17.5), (12, 21.5), (8.4, 17.5), (8.4, 6.5))
    g = QLinearGradient(8.4, 0, 15.6, 0)
    g.setColorAt(0, QColor("#2c3946"))
    g.setColorAt(0.5, QColor("#4a5a68"))
    g.setColorAt(1, QColor("#1c2630"))
    p.setBrush(QBrush(g))
    _ink(p, "#ece8e1", 0.7)
    p.drawPolygon(cap)
    gl = QRadialGradient(QPointF(12, 12), 5)
    gl.setColorAt(0, QColor(255, 70, 85, 230))
    gl.setColorAt(1, QColor(255, 70, 85, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(gl))
    p.drawEllipse(QPointF(12, 12), 5, 5)
    p.setBrush(QColor("#ff8a94"))
    p.drawRect(QRectF(11.3, 6.5, 1.4, 11))
    p.setBrush(QColor("#3ee6c1"))
    p.drawRect(QRectF(9.4, 8.2, 5.2, 0.8))
    p.drawRect(QRectF(9.4, 15.0, 5.2, 0.8))


def _ic_dota(p, w, h):                           # a golden aegis-style shield with a red gem
    shield = QPainterPath(QPointF(6, 5))
    shield.quadTo(12, 7.5, 18, 5)
    shield.lineTo(18.4, 11)
    shield.quadTo(17.5, 17.5, 12, 21)
    shield.quadTo(6.5, 17.5, 5.6, 11)
    shield.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#d9a441"))                  # wing flares
    p.drawPolygon(_P((6, 5.5), (1.8, 3.2), (4.2, 8.6)))
    p.drawPolygon(_P((18, 5.5), (22.2, 3.2), (19.8, 8.6)))
    g = QLinearGradient(6, 5, 18, 21)
    g.setColorAt(0, QColor("#ffe7a0"))
    g.setColorAt(0.5, QColor("#e0ae4a"))
    g.setColorAt(1, QColor("#8a5a1c"))
    p.setBrush(QBrush(g))
    _ink(p, "#2a1606", 0.8)
    p.drawPath(shield)
    p.setPen(QPen(QColor(120, 70, 20, 200), 0.7))
    p.setBrush(Qt.BrushStyle.NoBrush)
    inner = QPainterPath(QPointF(8, 7.6))
    inner.quadTo(12, 9.4, 16, 7.6)
    inner.lineTo(16.2, 11.4)
    inner.quadTo(15.4, 16, 12, 18.6)
    inner.quadTo(8.6, 16, 7.8, 11.4)
    inner.closeSubpath()
    p.drawPath(inner)
    gem = QRadialGradient(QPointF(11.4, 11.4), 3.6)
    gem.setColorAt(0, QColor("#ff9a7a"))
    gem.setColorAt(1, QColor("#b3160e"))
    p.setBrush(QBrush(gem))
    _ink(p, "#3a0a04", 0.6)
    p.drawPolygon(_P((12, 8.8), (14.6, 12.2), (12, 15.8), (9.4, 12.2)))


def _ic_gta(p, w, h):                            # sunset, palm, wanted stars
    g = QLinearGradient(0, 9, 0, 15)
    g.setColorAt(0, QColor("#ffb347"))
    g.setColorAt(1, QColor("#ff5fa2"))
    sun = QPainterPath()
    sun.addEllipse(QPointF(13, 15), 6, 6)
    cut = QPainterPath()
    cut.addRect(QRectF(0, 16, w, h))
    for yy in (12.6, 14.4):
        cut.addRect(QRectF(0, yy, w, 0.7))
    p.fillPath(sun.subtracted(cut), QBrush(g))
    p.setPen(QPen(QColor("#2de2e6"), 0.8))
    for yy in (17.5, 19.3, 21.1):
        p.drawLine(QPointF(3, yy), QPointF(21, yy))
    _palm(p, 7, 21.5, 12.5, QColor(12, 4, 26), 0.22)
    for i, sx in enumerate((7.5, 12, 16.5)):
        p.setPen(QPen(QColor(20, 8, 30), 0.7))
        p.setBrush(QColor("#ffffff"))
        p.drawPolygon(_star(sx, 5.0, 2.5, 0))


_GAME_ICON = {
    "football": (_ic_football, _radial_bg("#3aa64a", "#1e6b2a"), "#f4fff6"),
    "minecraft": (_ic_minecraft, _lin_bg("#8cc0ff", "#5f8fd8"), "#5fa83a"),
    "pubg": (_ic_pubg, _radial_bg("#c2b27a", "#7d7048"), "#e8b84a"),
    "fortnite": (_ic_fortnite, _lin_bg("#3a8bff", "#6a3cff"), "#b44dff"),
    "cs": (_ic_cs, _radial_bg("#3a3326", "#141210"), "#f5a623"),
    "valorant": (_ic_valorant, _radial_bg("#1b2733", "#0b121a"), "#ff4655"),
    "dota": (_ic_dota, _radial_bg("#7a2218", "#2a0a06"), "#e8b25a"),
    "gta": (_ic_gta, _lin_bg("#2a1050", "#6a2070"), "#ff5fa2"),
}


def button_icon(fx: str, th: dict, size: int = 24) -> QPixmap:
    """Round theme-button picture that says which game it is (drawn by RetChat, no logos)."""
    if packs.is_pack_fx(fx):
        pm = pr.icon(fx, size)
        if pm is not None:
            return pm
    if fx in sth.STREAMER_FX:
        pm = sth.icon(fx, size)
        if pm is not None:
            return pm
    spec = _GAME_ICON.get(fx)
    if spec is None:
        return _icon((fx, "plain"), lambda p, w, h: None, _lin_bg(th.get("bubble_bg", "#222"), th.get("bg", "#111")),
                     QColor(th.get("border_color", "#888")), size)
    draw, bg, ring = spec
    return _icon((fx,), draw, bg, QColor(ring), size)


# ── effect themes ──
def _ic_matrix(p, w, h):
    rng = random.Random(3)
    p.setPen(Qt.PenStyle.NoPen)
    for cx in (4.5, 8.5, 12.5, 16.5, 20.0):
        head = rng.uniform(8, 20)
        for j in range(7):
            y = head - j * 2.6
            if y < 0:
                break
            p.setBrush(QColor("#d8ffd8") if j == 0 else QColor(0, 255, 65, int(230 * (1 - j / 7))))
            if rng.random() < 0.5:
                p.drawRect(QRectF(cx - 1, y - 1, 2, 2))
            else:
                p.drawRect(QRectF(cx - 0.4, y - 1.2, 0.8, 2.4))
                p.drawRect(QRectF(cx - 1.1, y - 0.4, 2.2, 0.8))


def _ic_thunder(p, w, h):
    bolt = _P((13.5, 2.5), (6.5, 13.2), (11.4, 13.2), (8.8, 21.5), (17.5, 9.8), (12.6, 9.8), (15.6, 2.5))
    for wd, a in ((4.5, 60), (2.4, 120)):
        p.setPen(QPen(QColor(90, 209, 255, a), wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolygon(bolt)
    g = QLinearGradient(8, 3, 16, 21)
    g.setColorAt(0, QColor("#ffffff"))
    g.setColorAt(1, QColor("#5ad1ff"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawPolygon(bolt)


def _flame(p, cx, base, wdt, hgt, c0, c1):
    f = QPainterPath(QPointF(cx, base))
    f.cubicTo(cx - wdt, base - 1, cx - wdt * 0.9, base - hgt * 0.55, cx - wdt * 0.15, base - hgt * 0.75)
    f.cubicTo(cx - wdt * 0.25, base - hgt * 0.95, cx + wdt * 0.1, base - hgt, cx, base - hgt)
    f.cubicTo(cx + wdt * 0.7, base - hgt * 0.7, cx + wdt * 1.0, base - hgt * 0.3, cx, base)
    g = QLinearGradient(0, base, 0, base - hgt)
    g.setColorAt(0, QColor(c0))
    g.setColorAt(1, QColor(c1))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(f)


def _ic_fire(p, w, h):
    _flame(p, 12, 21, 7.5, 18, "#ff3b00", "#ffb000")
    _flame(p, 12, 21, 4.4, 11, "#ffcf3a", "#fff6c8")


def _ic_lava(p, w, h):
    rng = random.Random(8)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(9):                             # dark crust plates
        cx, cy, r = rng.uniform(2, 22), rng.uniform(2, 16), rng.uniform(3, 5)
        p.setBrush(QColor(40 + rng.randint(0, 20), 14, 10))
        p.drawPolygon(_P(*[(cx + math.cos(a) * r * rng.uniform(0.7, 1), cy + math.sin(a) * r * rng.uniform(0.7, 1))
                           for a in (0, 1.3, 2.5, 3.7, 5.0)]))
    g = QLinearGradient(0, 14, 0, 24)
    g.setColorAt(0, QColor("#ff6b1a"))
    g.setColorAt(1, QColor("#ffd23a"))
    wave = QPainterPath(QPointF(0, 16))
    for i in range(7):
        wave.quadTo(i * 4 + 2, 13.5 if i % 2 else 18, i * 4 + 4, 16)
    wave.lineTo(24, 24)
    wave.lineTo(0, 24)
    wave.closeSubpath()
    p.setBrush(QBrush(g))
    p.drawPath(wave)
    p.setPen(QPen(QColor("#ff5a1f"), 0.9))
    p.drawPolyline(_P((5, 2), (7, 6), (6, 10), (9, 13)))
    p.drawPolyline(_P((17, 3), (15, 7), (17, 11)))


def _ic_aurora(p, w, h):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 180))
    for sx, sy in ((5, 4), (18, 3), (14, 6.5), (8, 7)):
        p.drawEllipse(QPointF(sx, sy), 0.5, 0.5)
    for i, (col, y0) in enumerate((("#7cffcb", 11), ("#4dd8ff", 14), ("#a77bff", 17))):
        path = QPainterPath(QPointF(0, y0))
        path.cubicTo(6, y0 - 5, 12, y0 + 4, 24, y0 - 3)
        c = QColor(col)
        for wd, a in ((4.5, 70), (2.2, 200)):
            c.setAlpha(a)
            p.setPen(QPen(c, wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)


def _ic_cyberpunk(p, w, h):                      # yellow, cyan glitch slices, red accent
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#0a0a12"))
    p.drawPolygon(_P((3, 7), (17, 7), (21, 11), (21, 17), (7, 17), (3, 13)))
    p.setBrush(QColor("#fcee0a"))
    p.drawPolygon(_P((5, 9), (16, 9), (19, 12), (19, 15), (8, 15), (5, 12)))
    p.setBrush(QColor("#00f0ff"))
    p.drawRect(QRectF(2, 10.2, 9, 1.4))
    p.drawRect(QRectF(13, 13.4, 9, 1.2))
    p.setBrush(QColor("#ff2a6d"))
    p.drawRect(QRectF(16.5, 4.5, 4, 1.6))
    p.drawRect(QRectF(3.5, 18.4, 2.6, 1.6))
    p.setBrush(QColor("#0a0a12"))
    p.drawRect(QRectF(9, 11.2, 6.5, 1.0))


def _ic_synthwave(p, w, h):                      # sunset over a neon grid
    g = QLinearGradient(0, 5, 0, 13)
    g.setColorAt(0, QColor("#ffe66b"))
    g.setColorAt(1, QColor("#ff3fb4"))
    sun = QPainterPath()
    sun.addEllipse(QPointF(12, 12), 6.6, 6.6)
    cut = QPainterPath()
    cut.addRect(QRectF(0, 13, w, h))
    for yy in (9.2, 11.2):
        cut.addRect(QRectF(0, yy, w, 0.8))
    p.fillPath(sun.subtracted(cut), QBrush(g))
    p.fillRect(QRectF(0, 13, w, 11), QColor("#1a0630"))
    p.setPen(QPen(QColor("#ff2fd6"), 0.7))
    for i, yy in enumerate((13.2, 14.4, 16.0, 18.3, 21.4)):
        p.drawLine(QPointF(0, yy), QPointF(w, yy))
    for xb in range(-30, 55, 6):
        p.drawLine(QPointF(12 + (xb - 12) * 0.12, 13.2), QPointF(xb, 24))
    p.setPen(QPen(QColor("#36f9f6"), 0.8))
    p.drawLine(QPointF(0, 13.1), QPointF(w, 13.1))


def _ic_glass(p, w, h):                          # a clear glass pill with a bright rim over colours
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 226, 120, 190))
    p.drawEllipse(QPointF(7, 17.5), 4.2, 4.2)
    pill = QPainterPath()
    pill.addRoundedRect(QRectF(4, 7.6, 16, 9), 4.5, 4.5)
    p.fillPath(pill, QColor(255, 255, 255, 80))
    g = QLinearGradient(4, 7.6, 20, 16.6)
    for at, al in ((0.0, 255), (0.45, 70), (1.0, 235)):
        g.setColorAt(at, QColor(255, 255, 255, al))
    p.setPen(QPen(QBrush(g), 1.2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(pill)
    p.setPen(QPen(QColor(255, 255, 255, 230), 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(7.5, 12.1), QPointF(13.5, 12.1))


def _ic_toxic(p, w, h):                          # hazard trefoil in lime
    cx, cy = 12.0, 12.4
    g = QRadialGradient(QPointF(cx, cy), 11)
    g.setColorAt(0, QColor(182, 255, 0, 70))
    g.setColorAt(1, QColor(182, 255, 0, 0))
    p.fillRect(QRectF(0, 0, w, h), QBrush(g))
    lime = QColor("#b6ff00")
    for k in range(3):
        a0 = -90 - 30 + k * 120                    # three 60° blades
        blade = QPainterPath()
        outer = QRectF(cx - 9, cy - 9, 18, 18)
        inner = QRectF(cx - 3.2, cy - 3.2, 6.4, 6.4)
        blade.arcMoveTo(outer, -a0)
        blade.arcTo(outer, -a0, -60)
        blade.arcTo(inner, -(a0 + 60), 60)
        blade.closeSubpath()
        p.fillPath(blade, lime)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(lime)
    p.drawEllipse(QPointF(cx, cy), 2.0, 2.0)


_FX_ICON = {
    "Matrix": (_ic_matrix, _radial_bg("#04140a", "#000000"), "#00ff41"),
    "Thunder": (_ic_thunder, _radial_bg("#0c1d3a", "#020610"), "#5ad1ff"),
    "Fire": (_ic_fire, _radial_bg("#3a1004", "#0a0200"), "#ff6a00"),
    "Lava": (_ic_lava, _radial_bg("#2a0805", "#0a0201"), "#e0220b"),
    "Aurora": (_ic_aurora, _lin_bg("#0a1830", "#03070b"), "#7cffcb"),
    "Cyberpunk": (_ic_cyberpunk, _lin_bg("#fff36b", "#e6d200"), "#ff2a6d"),
    "Synthwave": (_ic_synthwave, _lin_bg("#2d0a52", "#7a1a6a"), "#ff7edb"),
    "Liquid Glass": (_ic_glass, _lin_bg("#ff9a8b", "#5b7cfa", False), "#ffffff"),
    "Liquid Glass frosted": (_ic_glass, _lin_bg("#3a2a6e", "#0a1a3a", False), "#b8c4dc"),
    "Toxic": (_ic_toxic, _radial_bg("#102208", "#020500"), "#b6ff00"),
}


def theme_icon(name: str, th: dict) -> Optional[QPixmap]:
    """Icon for a theme button by theme name (effect themes) or game (game themes); None if unknown."""
    spec = _FX_ICON.get(name)
    if spec is not None:
        draw, bg, ring = spec
        return _icon(("fx", name), draw, bg, QColor(ring))
    fx = (th or {}).get("theme_fx")
    if fx in _GAME_ICON or fx in sth.STREAMER_FX or packs.is_pack_fx(fx):
        return button_icon(fx, th)
    if fx in (None, "none") and th and th.get("bubble_bg"):
        return _motif_icon(name, th) if name in _COLOR_ICON else _card_icon(name, th)
    return None


# ── colour themes: the motif of the theme's own message texture (theme_tex), in its colours ──
def _ci_pen(p, c, w=1.2):
    p.setPen(QPen(QColor(c), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)


def _ci_star(cx, cy, r, n=5, inner=0.45):
    return _P(*[(cx + math.cos(math.radians(-90 + i * 180 / n)) * (r if i % 2 == 0 else r * inner),
                 cy + math.sin(math.radians(-90 + i * 180 / n)) * (r if i % 2 == 0 else r * inner)) for i in range(n * 2)])


def _ci_midnight(p, w, h, u, b, t):                  # crescent moon + stars
    moon = QPainterPath()
    moon.addEllipse(QPointF(10, 12), 6, 6)
    cut = QPainterPath()
    cut.addEllipse(QPointF(13, 10), 5.2, 5.2)
    p.fillPath(moon.subtracted(cut), QColor(t))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(u))
    for x, y, r in ((17, 7, 1.8), (18.5, 15, 1.2), (14, 18, 0.9)):
        p.drawPolygon(_ci_star(x, y, r * 1.6, 4, 0.35))


def _ci_neon(p, w, h, u, b, t):                      # a bent neon tube with a glow
    path = QPainterPath(QPointF(5, 16))
    path.lineTo(9, 8)
    path.lineTo(13, 16)
    path.lineTo(17, 8)
    path.lineTo(19, 12)
    for wd, a in ((4.5, 70), (2.5, 140), (1.1, 255)):
        c = QColor(u if wd < 2 else b)
        c.setAlpha(a)
        _ci_pen(p, c, wd)
        p.drawPath(path)


def _ci_ocean(p, w, h, u, b, t):                     # rolling waves
    for k, (y, c) in enumerate(((9, t), (13.5, u), (18, b))):
        path = QPainterPath(QPointF(2, y))
        for x in range(2, 24, 5):
            path.cubicTo(x + 1.2, y - 2.6, x + 3.8, y - 2.6, x + 5, y)
        _ci_pen(p, c, 1.6)
        p.drawPath(path)


def _ci_forest(p, w, h, u, b, t):                    # a leaf with its midrib and veins
    leaf = QPainterPath(QPointF(5, 19))
    leaf.cubicTo(5, 8, 12, 4, 19, 5)
    leaf.cubicTo(19, 13, 14, 19, 5, 19)
    p.fillPath(leaf, QColor(u))
    _ci_pen(p, b, 0.9)
    p.drawLine(QPointF(5, 19), QPointF(16, 8))
    for k in range(3):
        x, y = 8 + k * 3, 16 - k * 3
        p.drawLine(QPointF(x, y), QPointF(x + 2.5, y + 1.5))
        p.drawLine(QPointF(x, y), QPointF(x - 1.2, y - 2.4))


def _ci_sunset(p, w, h, u, b, t):                    # a striped sun on the horizon + a bird
    sun = QPainterPath()
    sun.addEllipse(QPointF(12, 15), 7, 7)
    clip = QPainterPath()
    clip.addRect(QRectF(0, 0, 24, 16.5))
    p.save()
    p.setClipPath(clip)
    g = QLinearGradient(0, 8, 0, 16)
    g.setColorAt(0, QColor(u))
    g.setColorAt(1, QColor(b))
    p.fillPath(sun, QBrush(g))
    for y in (12.5, 14.5):
        p.fillRect(QRectF(0, y, 24, 0.9), QColor(0, 0, 0, 120))
    p.restore()
    _ci_pen(p, t, 1.0)
    p.drawLine(QPointF(3, 17), QPointF(21, 17))
    p.drawPolyline(_P((14, 6), (15.5, 5), (17, 6), (18.5, 5), (20, 6)))


def _ci_rose(p, w, h, u, b, t):                      # a five-petal flower
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(u))
    for i in range(5):
        a = math.radians(-90 + i * 72)
        p.drawEllipse(QPointF(12 + math.cos(a) * 3.6, 11 + math.sin(a) * 3.6), 3.4, 3.4)
    p.setBrush(QColor(b))
    p.drawEllipse(QPointF(12, 11), 2, 2)
    _ci_pen(p, "#4caf50", 1.2)
    p.drawLine(QPointF(12, 15), QPointF(12, 21))


def _ci_gold(p, w, h, u, b, t):                      # an art-deco fan
    for k in range(4):
        r = 9 - k * 2.2
        _ci_pen(p, u if k % 2 == 0 else b, 1.1)
        p.drawArc(QRectF(12 - r, 18 - r, 2 * r, 2 * r), 0, 180 * 16)
    for a in (30, 60, 90, 120, 150):
        ra = math.radians(a)
        p.drawLine(QPointF(12, 18), QPointF(12 + math.cos(ra) * 9, 18 - math.sin(ra) * 9))


def _ci_light(p, w, h, u, b, t):                     # a ruled notebook page with a margin line
    p.fillRect(QRectF(6, 4, 12, 16), QColor("#ffffff"))
    _ci_pen(p, "#9cc3e6", 0.8)
    for y in (8, 11, 14, 17):
        p.drawLine(QPointF(6, y), QPointF(18, y))
    _ci_pen(p, "#e57373", 0.8)
    p.drawLine(QPointF(8.5, 4), QPointF(8.5, 20))
    _ci_pen(p, b, 0.9)
    p.drawRect(QRectF(6, 4, 12, 16))


def _ci_glass(p, w, h, u, b, t):                     # a frosted pane with light streaks
    c = QColor(t)
    c.setAlpha(60)
    p.fillRect(QRectF(5, 5, 14, 14), c)
    _ci_pen(p, t, 0.9)
    p.drawRect(QRectF(5, 5, 14, 14))
    _ci_pen(p, "#ffffff", 1.4)
    p.drawLine(QPointF(7, 14), QPointF(13, 8))
    p.drawLine(QPointF(10, 16), QPointF(16, 10))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 200))
    for x, y in ((15, 7), (8, 17), (17, 16)):
        p.drawEllipse(QPointF(x, y), 0.6, 0.6)


def _ci_pink(p, w, h, u, b, t):                      # two hearts
    for cx, cy, s, c in ((10, 11, 4.4, u), (16, 15, 2.8, b)):
        path = QPainterPath(QPointF(cx, cy + s * 0.9))
        path.cubicTo(cx - s * 1.4, cy - s * 0.1, cx - s * 0.6, cy - s * 1.1, cx, cy - s * 0.35)
        path.cubicTo(cx + s * 0.6, cy - s * 1.1, cx + s * 1.4, cy - s * 0.1, cx, cy + s * 0.9)
        p.fillPath(path, QColor(c))


def _ci_bubblegum(p, w, h, u, b, t):                 # bubbles with highlights
    for x, y, r, c in ((10, 13, 5.5, u), (16.5, 8, 3, b), (17, 16.5, 2.2, t)):
        _ci_pen(p, c, 1.2)
        p.drawEllipse(QPointF(x, y), r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 200))
        p.drawEllipse(QPointF(x - r * 0.4, y - r * 0.4), r * 0.22, r * 0.22)


def _ci_lavender(p, w, h, u, b, t):                  # a lavender sprig
    _ci_pen(p, "#7cb36b", 1.1)
    p.drawLine(QPointF(12, 21), QPointF(12, 6))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(u))
    for k in range(5):
        y = 6 + k * 2.6
        p.drawEllipse(QPointF(10.6, y), 1.5, 1.1)
        p.drawEllipse(QPointF(13.4, y + 1.2), 1.5, 1.1)


def _ci_crimson(p, w, h, u, b, t):                   # three claw slashes
    for k in range(3):
        path = QPainterPath(QPointF(7 + k * 4, 4))
        path.quadTo(9 + k * 4, 12, 6 + k * 4, 20)
        path.quadTo(10 + k * 4, 12, 7 + k * 4, 4)
        p.fillPath(path, QColor(u))
        _ci_pen(p, b, 0.5)
        p.drawPath(path)


def _ci_teal(p, w, h, u, b, t):                      # honeycomb cells
    for cx, cy, c in ((9, 9, u), (15, 9, b), (12, 14.2, u), (6, 14.2, b), (18, 14.2, b)):
        hexp = _P(*[(cx + math.cos(math.radians(30 + i * 60)) * 3.3, cy + math.sin(math.radians(30 + i * 60)) * 3.3)
                    for i in range(6)])
        _ci_pen(p, c, 1.0)
        p.drawPolygon(hexp)


def _ci_aqua(p, w, h, u, b, t):                      # a water drop over caustic lines
    _ci_pen(p, b, 0.8)
    for y in (16, 19):
        path = QPainterPath(QPointF(3, y))
        path.cubicTo(8, y - 2, 14, y + 2, 21, y - 1)
        p.drawPath(path)
    drop = QPainterPath(QPointF(12, 3))
    drop.cubicTo(14, 7, 17, 10, 17, 13)
    drop.cubicTo(17, 17, 7, 17, 7, 13)
    drop.cubicTo(7, 10, 10, 7, 12, 3)
    p.fillPath(drop, QColor(u))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 190))
    p.drawEllipse(QPointF(10, 12), 1.1, 1.8)


def _ci_lime(p, w, h, u, b, t):                      # zig-zag chevrons
    for k, c in enumerate((u, b, u)):
        y = 7 + k * 5
        _ci_pen(p, c, 1.8)
        p.drawPolyline(_P((4, y + 3), (8, y), (12, y + 3), (16, y), (20, y + 3)))


def _ci_mono(p, w, h, u, b, t):                      # halftone dots getting bigger to one corner
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(t))
    for i in range(5):
        for j in range(5):
            r = 0.35 + (i + j) * 0.22
            p.drawEllipse(QPointF(5 + i * 3.5, 5 + j * 3.5), r, r)


def _ci_coral(p, w, h, u, b, t):                     # branching coral
    _ci_pen(p, u, 1.8)
    p.drawLine(QPointF(12, 21), QPointF(12, 11))
    p.drawPolyline(_P((12, 15), (8, 11), (7, 6)))
    p.drawPolyline(_P((12, 13), (16, 9), (16, 5)))
    p.drawPolyline(_P((8, 11), (5, 9)))
    p.drawPolyline(_P((16, 9), (19, 8)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(b))
    for x, y in ((7, 6), (16, 5), (5, 9), (19, 8), (12, 11)):
        p.drawEllipse(QPointF(x, y), 1.1, 1.1)


_COLOR_ICON = {"Midnight": _ci_midnight, "Neon": _ci_neon, "Ocean": _ci_ocean, "Forest": _ci_forest,
               "Sunset": _ci_sunset, "Rose": _ci_rose, "Gold": _ci_gold, "Light": _ci_light, "Glass": _ci_glass,
               "Pink": _ci_pink, "Bubblegum": _ci_bubblegum, "Lavender": _ci_lavender, "Crimson": _ci_crimson,
               "Teal": _ci_teal, "Aqua": _ci_aqua, "Lime": _ci_lime, "Mono": _ci_mono, "Coral": _ci_coral}


def _motif_icon(name: str, th: dict) -> QPixmap:
    fn = _COLOR_ICON[name]
    u, b, t = th["color_user"], th["border_color"], th["color_text"]
    return _icon(("motif", name, u, b, t, th["bubble_bg"]), lambda p, w, h: fn(p, w, h, u, b, t),
                 _radial_bg(th["bubble_bg"], th["bg"]), QColor(b))


def _card_icon(name: str, th: dict) -> QPixmap:
    """Colour themes: a tiny message card in the theme's colours and its own shape (theme_look.SHAPES)."""
    import theme_look as tl
    d = tl.SHAPES.get(name) or {}
    box = d.get("box") or {}
    corners = box.get("corners") or {}
    acc = box.get("accent")
    sub = {"$user": th["color_user"], "$border": th["border_color"], "$tab": th["name_bg"]}

    def draw(p, w, h):
        rad = float(d.get("radius", 8)) * 0.35
        cut = any(isinstance(v, dict) and "cut" in v for v in corners.values())
        sq = corners.get("all") == "square" or float(d.get("radius", 8)) <= 2
        sl = float(box.get("slant", 0)) * 0.3
        tab = QRectF(4.5, 6, 9, 4.6)
        body = QRectF(4.5, 10, 15, 8.5)
        tp, bp = QPainterPath(), QPainterPath()
        tp.addRoundedRect(tab, 0 if sq else min(rad, 2.2), 0 if sq else min(rad, 2.2))
        if cut:
            c = 2.6
            bp.addPolygon(_P((body.left() + sl, body.top()), (body.right() - c + sl, body.top()),
                             (body.right(), body.top() + c), (body.right(), body.bottom()),
                             (body.left() + c, body.bottom()), (body.left(), body.bottom() - c)))
            bp.closeSubpath()
        elif sl:
            bp.addPolygon(_P((body.left() + sl, body.top()), (body.right() + sl, body.top()),
                             (body.right(), body.bottom()), (body.left(), body.bottom())))
            bp.closeSubpath()
        else:
            r_ = 0 if sq else min(rad, 4.0)
            bp.addRoundedRect(body, r_, r_)
        a_ = max(0.75, float(th.get("bubble_alpha", 0.9)))
        p.fillPath(tp, _rgba(th["name_bg"], a_))
        p.fillPath(bp, _rgba(th["bubble_bg"], a_))
        p.setPen(QPen(QColor(th["border_color"]), 0.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(tp.united(bp))
        if acc:
            col = QColor(sub.get(acc["color"], acc["color"]))
            side = acc.get("side", "start")
            r2 = {"start": QRectF(body.left(), body.top(), 1.4, body.height()),
                  "top": QRectF(body.left(), body.top(), body.width(), 1.2),
                  "bottom": QRectF(body.left(), body.bottom() - 1.2, body.width(), 1.2)}.get(side)
            if r2 is not None:
                p.save()
                p.setClipPath(bp)
                p.fillRect(r2, col)
                p.restore()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(th["color_user"]))
        p.drawRoundedRect(QRectF(6, 7.4, 5.5, 1.6), 0.8, 0.8)          # the name
        p.setBrush(QColor(th["color_text"]))
        p.drawRoundedRect(QRectF(7, 12.6, 10, 1.3), 0.6, 0.6)           # two lines of text
        p.drawRoundedRect(QRectF(7, 15.2, 6.5, 1.3), 0.6, 0.6)

    return _icon(("card", name, th["bubble_bg"], th["name_bg"], th["border_color"], th["color_user"]), draw,
                 _lin_bg(th["bg"], th["bg"]), QColor(th["border_color"]))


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
    if fx in sth.STREAMER_FX:
        sth.make_bg(p, fx, w, h, st)
        p.end()
        return pm
    if packs.is_pack_fx(fx):
        pr.make_bg(p, fx, w, h, st)
        p.end()
        return pm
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
    elif fx == "minecraft":                           # blocky landscape: banded sky, square sun, terrain, trees
        B = 16
        bands = 8
        for i in range(bands):
            c = _mix(QColor("#3f6fc0"), QColor("#a9c8ff"), i / (bands - 1))
            c.setAlpha(110)
            p.fillRect(QRectF(0, h * 0.62 * i / bands, w, h * 0.62 / bands + 1), c)
        p.fillRect(QRectF(w - 70, 28, 34, 34), QColor(255, 244, 150, 170))
        p.fillRect(QRectF(w - 64, 34, 22, 22), QColor(255, 255, 220, 190))
        cols = w // B + 2
        base = h // B - 4
        hgt = []
        y_ = base
        for _ in range(cols):
            y_ = max(base - 4, min(base + 1, y_ + rng.choice((-1, 0, 0, 0, 1))))
            hgt.append(y_)
        for ci, top in enumerate(hgt):
            x0 = ci * B
            for row in range(top, h // B + 2):
                y0 = row * B
                if row == top:
                    col = QColor("#6a4528")
                    p.fillRect(QRectF(x0, y0, B, B), _rgba(col, 0.75))
                    p.fillRect(QRectF(x0, y0, B, 5), QColor(95, 168, 58, 200))
                    for k in range(0, B, 2):
                        if rng.random() < 0.45:
                            p.fillRect(QRectF(x0 + k, y0 + 5, 2, rng.choice((2, 4))), QColor(79, 146, 48, 190))
                elif row < top + 3:
                    p.fillRect(QRectF(x0, y0, B, B), QColor(106, 69, 40, 190))
                else:
                    p.fillRect(QRectF(x0, y0, B, B), QColor(110, 110, 110, 190))
                for _ in range(5):                    # pixel noise per block
                    p.fillRect(QRectF(x0 + rng.randrange(0, B, 2), y0 + rng.randrange(0, B, 2), 2, 2),
                               QColor(0, 0, 0, rng.randint(25, 60)) if rng.random() < 0.6 else QColor(255, 255, 255, 25))
                p.fillRect(QRectF(x0, y0 + B - 1, B, 1), QColor(0, 0, 0, 40))
            if rng.random() < 0.12 and 1 < ci < cols - 2:          # a tree
                tx = x0 + B / 2 - 3
                for k in range(1, 4):
                    p.fillRect(QRectF(tx, (top - k) * B, 6, B), QColor(102, 74, 42, 200))
                for lx in (-1, 0, 1):
                    for ly in (4, 5):
                        p.fillRect(QRectF(x0 + lx * B, (top - ly) * B, B, B), QColor(58, 120, 40, 190))
                p.fillRect(QRectF(x0, (top - 6) * B, B, B), QColor(58, 120, 40, 190))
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


def paint_bg(view, p: QPainter, fx: str, now: float, st, op: float, dt: float, fxop: Optional[float] = None):
    """The static background picture at *op* (background opacity), then the moving parts at *fxop*
    (animation opacity; defaults to *op*)."""
    w, h = view.width(), view.height()
    if w < 4 or h < 4:
        return
    fxop = op if fxop is None else fxop
    dpr = view.devicePixelRatioF() or 1.0
    key = (fx, w, h, dpr, st.color_user, st.border_color)
    pm = _bgs.get(key)
    if pm is None:
        if len(_bgs) > 6:
            _bgs.clear()
        pm = _bgs[key] = _make_bg(fx, w, h, dpr, st)
    if op > 0.005:
        p.save()
        p.setOpacity(op)
        p.drawPixmap(0, 0, pm)
        p.restore()
    bg_op, op = op, fxop                              # from here on: moving parts → the animation opacity
    s = getattr(view, "_gstate", None)
    if s is None or s.get("fx") != fx:
        s = view._gstate = {"fx": fx, "t0": now}
    rng = random
    user, border = QColor(st.color_user), QColor(st.border_color)
    if fx in sth.STREAMER_FX:
        sth.paint_bg(p, fx, now, st, op, dt, w, h, s)
        return
    if packs.is_pack_fx(fx):
        pr.paint_bg(p, fx, now, st, bg_op, dt, w, h, s, fxop=op)
        return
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
    elif fx == "minecraft":                           # blocky clouds drifting by
        cl = s.setdefault("clouds", [[rng.uniform(0, w), rng.uniform(16, h * 0.3), rng.uniform(6, 14),
                                      rng.randint(4, 7)] for _ in range(4)])
        p.setPen(Qt.PenStyle.NoPen)
        for q in cl:
            q[0] += q[2] * dt
            if q[0] > w + 120:
                q[0], q[1] = -q[3] * 16 - 20, rng.uniform(16, h * 0.3)
            n = q[3]
            p.setBrush(QColor(255, 255, 255, int(255 * 0.55 * op)))
            p.drawRect(QRectF(q[0], q[1], n * 16, 12))
            p.drawRect(QRectF(q[0] + 16, q[1] - 8, (n - 2) * 16, 8))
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

def _original(b: dict) -> bool:
    if b["fx"] == "minecraft":
        return False
    v = b.get("v")
    return v is None or v == VARIANTS[b["fx"]][0] or (b["fx"] == "cs" and v == "smoke")


def burst_init(b: dict, w: float, h: float):
    fx, x, y = b["fx"], b["x"], b["y"]
    rnd = random.uniform
    vs = VARIANTS.get(fx, ("",))
    b["v"] = FORCE_VARIANT if FORCE_VARIANT in vs else random.choice(vs)
    if b["v"] in VARIANT_DUR:
        b["dur"] = VARIANT_DUR[b["v"]]
    if fx in sth.STREAMER_FX:
        sth.burst_init(b, w, h)
        return
    if packs.is_pack_fx(fx):
        pr.burst_init(b, w, h)
        return
    if not _original(b):
        _init_extra(b, w, h)
        return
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
        b["kind"] = b["v"]
        b["puffs"] = [(rnd(0, 6.283), rnd(20, 90), rnd(50, 105), rnd(0, 0.5), rnd(0.75, 1.0)) for _ in range(14)]
    elif fx == "fortnite":
        b["stars"] = [(rnd(0, 6.283), rnd(160, 420), rnd(6, 13), rnd(0, 6.28), rnd(-6, 6),
                       random.choice(("#ffe23d", "#3df2ff", "#ff5ad7", "#ffffff"))) for _ in range(16)]
        b["rmax"] = math.hypot(max(x, w - x), max(y, h - y)) + 40
        b["from_left"] = random.random() < 0.5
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
    if fx in sth.STREAMER_FX:
        sth.burst_paint(p, b, t, k, w, h)
        return
    if packs.is_pack_fx(fx):
        pr.burst_paint(p, b, t, k, w, h)
        return
    c1, c2 = b["c1"], b["c2"]
    full = QRectF(0, 0, w, h)
    if not _original(b):
        _paint_extra(p, b, t, k, w, h)
        return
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
        if t < T_IN + 0.25:                           # a purple storm wall sweeps across the whole chat
            u = min(1.0, t / T_IN)
            fade = 1.0 if t < T_IN else max(0.0, 1 - (t - T_IN) / 0.25)
            left = b.get("from_left", True)
            front = (-60 + (w + 120) * _ease_out(u)) if left else (w + 60 - (w + 120) * _ease_out(u))
            band = QRectF(min(front, front - 70) if left else front, 0, 70, h)
            g = QLinearGradient(band.left(), 0, band.right(), 0)
            g.setColorAt(0 if left else 1, _rgba(c2, 0.0))
            g.setColorAt(1 if left else 0, _rgba(c2, 0.55 * fade))
            p.fillRect(band, QBrush(g))
            done = QRectF(0, 0, max(0.0, front - 70), h) if left else QRectF(front + 70, 0, max(0.0, w - front - 70), h)
            p.fillRect(done, _rgba(c2, 0.14 * fade))
            rnd = random.Random(int(t * 12))
            p.setPen(QPen(_rgba(_mix(c2, WHITE, 0.6), 0.9 * fade), 1.4))
            for _ in range(2):                        # crackling lightning inside the wall
                lx, ly = front + rnd.uniform(-20, 20), rnd.uniform(0, h * 0.6)
                pts = [QPointF(lx, ly)]
                for _ in range(5):
                    lx, ly = lx + rnd.uniform(-8, 8), ly + rnd.uniform(8, 18)
                    pts.append(QPointF(lx, ly))
                p.drawPolyline(QPolygonF(pts))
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
        _runes(p, x, y, t, gold, int(b.get("rot", 0)))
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


# ══════════════════════════════════════════════════════════════════════════════
# More big effects (the extra variants)
# ══════════════════════════════════════════════════════════════════════════════

def _init_extra(b: dict, w: float, h: float):
    v, x, y = b["v"], b["x"], b["y"]
    rnd = random.uniform
    if v == "redcard":
        b["rot"] = rnd(-14, -4) * random.choice((1, -1))
    elif v == "volley":
        b["bits"] = [(rnd(0, 6.283), rnd(160, 460), rnd(3, 6), rnd(0, 360), random.random() < 0.7) for _ in range(34)]
    elif v == "wall":
        b["n"] = 5
    elif v == "dash":
        b["dir"] = random.choice((1, -1))
        b["rows"] = [(rnd(-26, 26), rnd(0, 0.25), random.random() < 0.6) for _ in range(5)]
    elif v == "spray":
        side = random.choice((0.0, w))
        b["shots"] = [(i * 0.075, side, y + rnd(-40, 40), x + rnd(-70, 70), y + rnd(-22, 22)) for i in range(9)]
    elif v == "build":
        s_ = 34.0
        cells = [(-2, -1), (-1, -1), (0, -1), (1, -1), (-2, 0), (1, 0), (-2, 1), (-1, 1), (0, 1), (1, 1)]
        b["tiles"] = [((cx + 0.5) * s_, cy * s_, i * 0.045) for i, (cx, cy) in enumerate(cells)]
        b["shards"] = [(rnd(0, 6.283), rnd(120, 320), rnd(5, 10), rnd(0, 360)) for _ in range(24)]
    elif v == "rays":
        b["rot"] = rnd(0, 360)
        b["stars"] = [(rnd(0, 6.283), rnd(140, 380), rnd(6, 12), rnd(0, 6.28), rnd(-6, 6),
                       random.choice(("#ffe23d", "#3df2ff", "#ff5ad7", "#ffffff"))) for _ in range(14)]
    elif v == "bombard":
        pts = [(x + rnd(-30, 30), y + rnd(-10, 10))] + [(rnd(w * 0.1, w * 0.9), rnd(h * 0.15, h * 0.9)) for _ in range(4)]
        b["booms"] = [(px, py, i * 0.22 + rnd(0, 0.1), rnd(46, 72)) for i, (px, py) in enumerate(random.sample(pts, len(pts)))]
    elif v == "pan":
        b["side"] = random.choice((1, -1))
    elif v == "meteor":
        side = random.choice((1, -1))
        b["sx"], b["sy"] = x - side * (w * 0.6 + 60), -80.0
        b["sparks"] = [(rnd(0, 6.283), rnd(80, 280), rnd(1.5, 3.4), rnd(0.5, 1.0)) for _ in range(34)]
    elif v == "arcane":
        b["orbs"] = [(i * 6.283 / 6, random.choice(("#8a5cff", "#4dd8ff", "#c9a7ff"))) for i in range(6)]
    elif v == "cash":
        b["bills"] = [(rnd(-200, 200), rnd(-520, -220), rnd(0, 6.28), rnd(2, 5), rnd(0, 0.25)) for _ in range(28)]
    elif v == "tnt":
        b["bits"] = [(rnd(0, 6.283), rnd(110, 420), rnd(5, 12), random.choice(("#6f6f6f", "#9a9a9a", "#ff9a2a", "#fff1a0", "#3a3a3a")))
                     for _ in range(64)]
        b["smoke"] = [(rnd(-50, 50), rnd(-36, 12), rnd(14, 26), rnd(0, 0.3)) for _ in range(16)]
    elif v == "blockbreak":
        b["bits"] = [(rnd(-1, 1), rnd(-1, 0.2), rnd(4, 8), random.choice(("#86603a", "#6b4a2a", "#5fa83a", "#4f9230")))
                     for _ in range(42)]
    elif v == "xp":
        b["orbs"] = [(rnd(0, 6.283), rnd(50, 150), rnd(0, 6.28), rnd(4, 7)) for _ in range(18)]
    elif v == "speed":
        b["lines"] = [(y + rnd(-90, 90), rnd(40, 160), rnd(0, 0.35), random.random() < 0.5, rnd(1.2, 3.0)) for _ in range(16)]


def draw_block(p: QPainter, cx: float, cy: float, s: float, kind: str = "grass"):
    """Front face of a block: grass (green top over dirt) or TNT (red with a white band)."""
    r = QRectF(cx - s / 2, cy - s / 2, s, s)
    px = s / 8
    rng = random.Random(7 if kind == "grass" else 9)
    p.setPen(Qt.PenStyle.NoPen)
    if kind == "tnt":
        p.fillRect(r, QColor("#d4321e"))
        for i in range(8):
            p.fillRect(QRectF(r.left() + i * px, r.top(), px * 0.5, s), QColor(150, 20, 10, 120))
        p.fillRect(QRectF(r.left(), cy - s * 0.18, s, s * 0.36), QColor("#f2f2f2"))
        f = QFont("Consolas")
        f.setPixelSize(max(6, int(s * 0.26)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#111111"))
        p.drawText(QRectF(r.left(), cy - s * 0.18, s, s * 0.36), Qt.AlignmentFlag.AlignCenter, "TNT")
        p.setPen(Qt.PenStyle.NoPen)
    else:
        p.fillRect(r, QColor("#86603a"))
        for i in range(8):
            for j in range(8):
                if rng.random() < 0.4:
                    p.fillRect(QRectF(r.left() + i * px, r.top() + j * px, px, px),
                               QColor("#6b4a2a") if rng.random() < 0.6 else QColor("#a07a4c"))
        p.fillRect(QRectF(r.left(), r.top(), s, px * 2), QColor("#5fa83a"))
        for i in range(8):
            d = rng.choice((0, 1, 1, 2))
            if d:
                p.fillRect(QRectF(r.left() + i * px, r.top() + px * 2, px, px * d), QColor("#4f9230"))
    p.setPen(QPen(QColor(0, 0, 0, 200), max(1.0, s / 24)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(r)


def _spray(p: QPainter, x, y, t, w):
    """Football: the referee's vanishing-spray line drawn under the message, dot by dot, then fading."""
    k, fade = min(1.0, t / 0.45), max(0.0, 1 - max(0.0, t - 0.9) / 0.6)
    p.setPen(Qt.PenStyle.NoPen)
    n = 22
    for i in range(int(n * k)):
        u = i / (n - 1)
        px = x - 90 + 180 * u
        py = y + 30 + math.sin(u * math.pi) * 8
        p.setBrush(_rgba(WHITE, 0.85 * fade))
        p.drawEllipse(QPointF(px, py), 2.6, 1.6)


def _speedlines(p: QPainter, x, y, t, col: QColor, life=0.5, n=18, reach=260.0):
    """Lines shooting out from the hit (a motion burst, not a circle)."""
    k = t / life
    if not 0 <= k < 1:
        return
    for i in range(n):
        a = i / n * math.tau + 0.17 * (i % 3)
        r0, r1 = 20 + reach * 0.5 * k, 34 + reach * k
        p.setPen(QPen(_rgba(col, 0.85 * (1 - k)), 2.4 * (1 - k) + 0.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x + math.cos(a) * r0, y + math.sin(a) * r0), QPointF(x + math.cos(a) * r1, y + math.sin(a) * r1))


def _starburst(p: QPainter, x, y, t, fill: QColor, life=0.55, r=46.0):
    """A jagged comic impact star ("CLANG!") that pops and fades."""
    k = t / life
    if not 0 <= k < 1:
        return
    sc = 0.4 + 0.8 * _ease_out(min(1.0, k * 2.2))
    pts = []
    for i in range(24):
        a = i / 24 * math.tau
        rr = r * sc * (1.0 if i % 2 == 0 else 0.55 + 0.08 * ((i * 7) % 3))
        pts.append(QPointF(x + math.cos(a) * rr, y + math.sin(a) * rr * 0.8))
    p.setPen(QPen(_rgba(QColor("#1a1206"), 0.9 * (1 - k)), 2.5))
    p.setBrush(_rgba(fill, 0.85 * (1 - k)))
    p.drawPolygon(QPolygonF(pts))


def _cracks_burst(p: QPainter, x, y, t, col: QColor, seed=0, life=0.9):
    """A crater: jagged glowing cracks running out from the impact."""
    k = t / life
    if not 0 <= k < 1:
        return
    rnd = random.Random(seed)
    grow = _ease_out(min(1.0, k * 2.5))
    for i in range(9):
        a = i / 9 * math.tau + rnd.uniform(-0.2, 0.2)
        pts = [QPointF(x, y)]
        px, py = x, y
        for j in range(5):
            step = (14 + rnd.uniform(0, 12)) * grow
            a += rnd.uniform(-0.45, 0.45)
            px, py = px + math.cos(a) * step, py + math.sin(a) * step * 0.6
            pts.append(QPointF(px, py))
        for wd, al in ((5, 0.25), (1.6, 0.95)):
            p.setPen(QPen(_rgba(col, al * (1 - k)), wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline(QPolygonF(pts))


def _plus_rise(p: QPainter, x, y, t, col: QColor, n=9, life=0.9):
    """Minecraft: little pixel pluses float up from the message (experience gained)."""
    k = t / life
    if not 0 <= k < 1:
        return
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(n):
        px = x - 60 + 120 * (i / (n - 1)) + math.sin(i * 2.3) * 8
        py = y - 10 - 70 * k * (0.7 + 0.3 * ((i * 5) % 3) / 2)
        s_ = 3.0
        p.setBrush(_rgba(col, 1 - k))
        p.drawRect(QRectF(px - s_ * 1.5, py - s_ / 2, s_ * 3, s_))
        p.drawRect(QRectF(px - s_ / 2, py - s_ * 1.5, s_, s_ * 3))


def _sparkle4(p: QPainter, x, y, t, col: QColor, life=0.8, r=60.0):
    """A four-point sparkle that flashes, turns and fades."""
    k = t / life
    if not 0 <= k < 1:
        return
    rr = r * (0.3 + 0.9 * _ease_out(min(1.0, k * 2)))
    p.save()
    p.translate(x, y)
    p.rotate(k * 60)
    path = QPainterPath(QPointF(0, -rr))
    for a in (90, 180, 270, 360):
        c = math.radians(a - 45)
        e = math.radians(a)
        path.quadTo(math.sin(c) * rr * 0.12, -math.cos(c) * rr * 0.12, math.sin(e) * rr, -math.cos(e) * rr)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_rgba(_mix(col, WHITE, 0.4), 0.9 * (1 - k)))
    p.drawPath(path)
    p.restore()


RUNES = "ᚠᚢᚦᚨᚱᚲᛃᛇᛉᛟ"


def _runes(p: QPainter, x, y, t, col: QColor, seed=0, life=1.5):
    """Dota style: golden runes rise from the message and fade."""
    rnd = random.Random(seed)
    f = QFont("Segoe UI Symbol")
    f.setPixelSize(18)
    p.setFont(f)
    for i in range(7):
        delay = i * 0.08
        k = (t - delay) / life
        if not 0 <= k < 1:
            continue
        px = x - 70 + 140 * (i / 6) + rnd.uniform(-8, 8)
        py = y - 8 - 90 * _ease_out(k)
        a = math.sin(math.pi * min(1.0, k * 1.4))
        p.setPen(_rgba(_mix(col, WHITE, 0.35), 0.95 * a))
        p.drawText(QPointF(px - 6, py), RUNES[(i + seed) % len(RUNES)])


def _rings(p: QPainter, x, y, t, col: QColor, n=3, gap=0.1, life=0.6, rmax=150.0, wdt=3.0):
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(n):
        kk = (t - i * gap) / life
        if 0 < kk < 1:
            p.setPen(QPen(_rgba(col, 0.9 * (1 - kk)), wdt * (1 - kk) + 0.5))
            r_ = 10 + rmax * _ease_out(kk)
            p.drawEllipse(QPointF(x, y), r_, r_)


def _flash(p: QPainter, full: QRectF, col: QColor, t: float, length: float, a: float):
    if t < length:
        p.fillRect(full, _rgba(col, a * (1 - t / length)))


def _draw_pan(p: QPainter, s: float):
    """Frying pan lying along +x from the origin (the handle end)."""
    p.setPen(QPen(QColor(20, 20, 22), 1.2))
    p.setBrush(QColor("#5a3a22"))
    p.drawRoundedRect(QRectF(0, -s * 0.09, s * 0.9, s * 0.18), s * 0.06, s * 0.06)
    g = QRadialGradient(QPointF(s * 1.35, -s * 0.12), s * 0.6)
    g.setColorAt(0, QColor("#7b8088"))
    g.setColorAt(1, QColor("#2b2e33"))
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(s * 1.4, 0), s * 0.5, s * 0.5)
    p.setPen(QPen(QColor(200, 205, 212, 160), 1.4))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(s * 1.4, 0), s * 0.42, s * 0.42)


def _draw_bill(p: QPainter, wdt: float):
    hgt = wdt * 0.48
    r = QRectF(-wdt / 2, -hgt / 2, wdt, hgt)
    p.setPen(QPen(QColor("#0f4d24"), 1.0))
    p.setBrush(QColor("#5fbf6b"))
    p.drawRect(r)
    p.setPen(QPen(QColor(255, 255, 255, 90), 0.8))
    p.drawRect(r.adjusted(2, 2, -2, -2))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#2e8a43"))
    p.drawEllipse(QPointF(0, 0), hgt * 0.32, hgt * 0.32)


def _paint_extra(p: QPainter, b: dict, t: float, k: float, w: float, h: float):
    v, x, y, c1, c2 = b["v"], b["x"], b["y"], b["c1"], b["c2"]
    full = QRectF(0, 0, w, h)
    fade = max(0.0, min(1.0, (b["dur"] - t) / 0.4))
    if v == "redcard":                                # whistle rings + a red card pops up
        _flash(p, full, QColor(255, 40, 40), t, 0.25, 0.18)
        _spray(p, x, y, t, w)
        u = _ease_out(min(1.0, t / 0.35))
        pop = 1 + 0.25 * math.exp(-max(0.0, t - 0.35) * 8) * math.sin(max(0.0, t - 0.35) * 20)
        cx_, cy_ = w / 2 + (x - w / 2) * 0.3, h + 60 - (h + 60 - max(70.0, y - 80)) * u
        p.save()
        p.translate(cx_, cy_)
        p.rotate(b["rot"] * (2 - u))
        p.scale(pop, pop)
        p.setOpacity(fade)
        cw, ch = 48.0, 66.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(QRectF(-cw / 2 + 4, -ch / 2 + 5, cw, ch), 6, 6)
        g = QLinearGradient(-cw / 2, -ch / 2, cw / 2, ch / 2)
        g.setColorAt(0, QColor("#ff4a4a"))
        g.setColorAt(1, QColor("#c41422"))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor(255, 255, 255, 220), 1.6))
        p.drawRoundedRect(QRectF(-cw / 2, -ch / 2, cw, ch), 6, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 60))
        p.drawPolygon(QPolygonF([QPointF(-cw / 2 + 3, -ch / 2 + 3), QPointF(cw / 2 - 8, -ch / 2 + 3),
                                 QPointF(-cw / 2 + 3, ch * 0.1)]))
        p.restore()
    elif v == "volley":                               # the ball flies at the camera
        T_ = 0.6
        if t < T_ + 0.25:
            u = min(1.0, t / T_)
            r = 8 + (min(w, h) * 0.32) * u ** 2.2
            op = 1.0 if t < T_ else max(0.0, 1 - (t - T_) / 0.25)
            p.setPen(QPen(QColor(255, 255, 255, int(150 * op)), 2))
            for i in range(18):                       # speed lines
                a = i * 6.283 / 18 + 0.15
                p.drawLine(QPointF(x + math.cos(a) * (r + 10), y + math.sin(a) * (r + 10)),
                           QPointF(x + math.cos(a) * (r + 30 + 80 * u), y + math.sin(a) * (r + 30 + 80 * u)))
            p.save()
            p.setOpacity(op)
            p.translate(x, y)
            p.rotate(t * 520)
            draw_ball(p, 0, 0, r)
            p.restore()
        if t >= T_:
            tt = t - T_
            _flash(p, full, WHITE, tt, 0.2, 0.35)
            _speedlines(p, x, y, tt, WHITE)
            p.setPen(Qt.PenStyle.NoPen)
            for a, sp, sz, rot, green in b["bits"]:
                kk = tt / (b["dur"] - T_)
                p.save()
                p.translate(x + math.cos(a) * sp * tt, y + math.sin(a) * sp * tt + 200 * tt * tt)
                p.rotate(rot + 400 * tt)
                p.fillRect(QRectF(-sz / 2, -sz / 4, sz, sz / 2), _rgba(QColor("#4ade80" if green else "#ffffff"), 1 - kk))
                p.restore()
    elif v == "wall":                                 # angular barrier panels rise up and shatter
        teal, n = QColor("#3ee6c1"), b["n"]
        pw = min(w * 0.82, 360.0) / n
        x0 = x - pw * n / 2
        for i in range(n):
            u = _ease_out((t - i * 0.06) / 0.3)
            if u <= 0:
                continue
            hh = 74 * u
            px = x0 + i * pw
            br = 1.0 if t < 1.0 else max(0.0, 1 - (t - 1.0) / 0.45)
            poly = QPolygonF([QPointF(px + 4, y + 24), QPointF(px + pw - 2, y + 24), QPointF(px + pw + 4, y + 24 - hh),
                              QPointF(px + 10, y + 24 - hh)])
            g = QLinearGradient(0, y + 24, 0, y + 24 - hh)
            g.setColorAt(0, _rgba(teal, 0.42 * br))
            g.setColorAt(1, _rgba(teal, 0.10 * br))
            p.setBrush(QBrush(g))
            p.setPen(QPen(_rgba(_mix(teal, WHITE, 0.4), 0.95 * br), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap,
                          Qt.PenJoinStyle.MiterJoin))
            p.drawPolygon(poly)
            p.setPen(QPen(_rgba(WHITE, 0.18 * br), 1))
            yy = y + 20 - ((t * 60) % 8)
            while yy > y + 24 - hh:
                p.drawLine(QPointF(px + 6 + (y + 24 - yy) * 0.08, yy), QPointF(px + pw - 2 + (y + 24 - yy) * 0.08, yy))
                yy -= 8
        if t > 1.0:                                   # shards
            tt = t - 1.0
            p.setPen(Qt.PenStyle.NoPen)
            rng = random.Random(int(b["t0"] * 1000))
            for _ in range(22):
                a, sp, sz = rng.uniform(3.4, 6.0), rng.uniform(80, 260), rng.uniform(4, 9)
                p.setBrush(_rgba(teal, max(0.0, 1 - tt / 0.5)))
                px, py = x + rng.uniform(-pw * 2.5, pw * 2.5) + math.cos(a) * sp * tt, y - rng.uniform(0, 60) + math.sin(a) * sp * tt + 300 * tt * tt
                p.drawPolygon(QPolygonF([QPointF(px, py - sz), QPointF(px + sz * 0.6, py + sz * 0.5), QPointF(px - sz * 0.6, py + sz * 0.5)]))
    elif v == "dash":                                 # chevrons streaking past
        d = b["dir"]
        _flash(p, full, c1, max(0.0, t - 0.45), 0.15, 0.15)
        for dy, delay, red, in b["rows"]:
            u = (t - delay) / 0.55
            if not 0 < u < 1:
                continue
            hx = (-60 + (w + 120) * _ease_out(u)) if d > 0 else (w + 60 - (w + 120) * _ease_out(u))
            col = c1 if red else QColor("#ece8e1")
            g = QLinearGradient(hx - d * 220, 0, hx, 0)
            g.setColorAt(0, _rgba(col, 0))
            g.setColorAt(1, _rgba(col, 0.6))
            p.fillRect(QRectF(min(hx, hx - d * 220), y + dy - 2, 220, 4), QBrush(g))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            for j in range(3):
                cx_ = hx - d * j * 16
                s_ = 12 - j * 2
                p.setOpacity(1 - j * 0.3)
                p.drawPolygon(QPolygonF([QPointF(cx_ - d * s_, y + dy - s_), QPointF(cx_ - d * s_ + d * 6, y + dy - s_),
                                         QPointF(cx_ + d * 6, y + dy), QPointF(cx_ - d * s_ + d * 6, y + dy + s_),
                                         QPointF(cx_ - d * s_, y + dy + s_), QPointF(cx_, y + dy)]))
            p.setOpacity(1.0)
    elif v == "spray":                                # tracers, muzzle flashes, sparks and bullet holes
        for t0, ox, oy, ix, iy in b["shots"]:
            lt = t - t0
            if lt < 0:
                continue
            if lt < 0.07:                             # tracer + muzzle flash
                u = lt / 0.07
                hx, hy = ox + (ix - ox) * u, oy + (iy - oy) * u
                g = QLinearGradient(ox, oy, hx, hy)
                g.setColorAt(0, QColor(255, 220, 120, 0))
                g.setColorAt(1, QColor(255, 245, 200, 230))
                p.setPen(QPen(QBrush(g), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(ox + (ix - ox) * max(0.0, u - 0.4), oy + (iy - oy) * max(0.0, u - 0.4)), QPointF(hx, hy))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 210, 90, 220))
                p.drawPolygon(_star(ox + (14 if ox == 0 else -14), oy, 16, lt * 40))
            if lt > 0.07:
                il = lt - 0.07
                if il < 0.18:                         # sparks
                    p.setPen(QPen(QColor(255, 220, 140, int(255 * (1 - il / 0.18))), 1.4))
                    for j in range(6):
                        a = j * 1.05 + t0 * 7
                        p.drawLine(QPointF(ix + math.cos(a) * 3, iy + math.sin(a) * 3),
                                   QPointF(ix + math.cos(a) * (6 + 40 * il), iy + math.sin(a) * (6 + 40 * il)))
                p.setPen(QPen(QColor(0, 0, 0, int(150 * fade)), 0.8))
                for j in range(3):
                    a = j * 2.1 + t0 * 11
                    p.drawLine(QPointF(ix, iy), QPointF(ix + math.cos(a) * 9, iy + math.sin(a) * 9))
                p.setPen(QPen(QColor(200, 200, 190, int(200 * fade)), 1.0))
                p.setBrush(QColor(10, 10, 10, int(230 * fade)))
                p.drawEllipse(QPointF(ix, iy), 3.2, 3.2)
    elif v == "build":                                # building tiles pop up around the message, then break
        blue = QColor("#3a8bff")
        for dx, dy, delay in b["tiles"]:
            u = (t - delay) / 0.22
            if u <= 0 or t > 1.05:
                continue
            sc = min(1.0, u) * (1 + 0.2 * math.exp(-max(0.0, u - 1) * 6) * (1 if u > 1 else 0))
            r_ = QRectF(-16 * sc, -16 * sc, 32 * sc, 32 * sc)
            p.save()
            p.translate(x + dx, y + dy)
            p.setBrush(_rgba(blue, 0.38))
            p.setPen(QPen(_rgba(QColor("#9fd2ff"), 0.95), 2))
            p.drawRect(r_)
            p.setPen(QPen(_rgba(QColor("#9fd2ff"), 0.45), 1))
            p.drawLine(QPointF(r_.left(), r_.bottom()), QPointF(r_.right(), r_.top()))
            p.drawLine(QPointF(0, r_.top()), QPointF(0, r_.bottom()))
            p.restore()
        if t > 1.05:
            tt = t - 1.05
            p.setPen(Qt.PenStyle.NoPen)
            for a, sp, sz, rot in b["shards"]:
                p.save()
                p.translate(x + math.cos(a) * sp * tt, y + math.sin(a) * sp * tt + 260 * tt * tt)
                p.rotate(rot + 500 * tt)
                p.setBrush(_rgba(blue if sz > 7 else QColor("#9fd2ff"), max(0.0, 1 - tt / 0.45)))
                p.drawRect(QRectF(-sz / 2, -sz / 2, sz, sz))
                p.restore()
    elif v == "rays":                                 # victory sunburst + stars
        grow = _ease_out(t / 0.35)
        R = max(w, h) * 0.9 * grow
        p.save()
        p.translate(x, y)
        p.rotate(b["rot"] + t * 40)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(14):
            a0 = i * 360 / 14
            col = QColor("#ffe23d") if i % 2 == 0 else c2
            g = QRadialGradient(QPointF(0, 0), max(1.0, R))
            g.setColorAt(0, _rgba(col, 0.28 * fade))
            g.setColorAt(1, _rgba(col, 0))
            p.setBrush(QBrush(g))
            p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(math.cos(math.radians(a0)) * R, math.sin(math.radians(a0)) * R),
                                     QPointF(math.cos(math.radians(a0 + 12)) * R, math.sin(math.radians(a0 + 12)) * R)]))
        p.restore()
        for a, sp, sz, rot, vr, col in b["stars"]:
            kk = t / b["dur"]
            d = sp * _ease_out(kk)
            p.setBrush(_rgba(QColor(col), 1 - kk))
            p.drawPolygon(_star(x + math.cos(a) * d, y + math.sin(a) * d + 50 * t * t, sz, rot + vr * t))
    elif v == "bombard":                              # explosions around the chat
        _flash(p, full, QColor(255, 60, 30), t, b["dur"], 0.07)
        for bx, by, delay, size in b["booms"]:
            lt = t - delay
            if lt <= 0:
                continue
            if lt < 0.12:
                p.fillRect(full, QColor(255, 230, 180, int(60 * (1 - lt / 0.12))))
            kk = min(1.0, lt / 1.1)
            r_ = size * (0.3 + 1.2 * _ease_out(lt / 0.4))
            g = QRadialGradient(QPointF(bx, by), r_)
            hot = 1 - min(1.0, lt / 0.5)
            g.setColorAt(0, _rgba(_mix(QColor("#fff2b0"), QColor("#3a3532"), 1 - hot), 0.9 * (1 - kk)))
            g.setColorAt(0.5, _rgba(_mix(QColor("#ff7a1a"), QColor("#4a4440"), 1 - hot), 0.7 * (1 - kk)))
            g.setColorAt(1, _rgba(QColor("#4a4440"), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(bx, by - lt * 20), r_, r_)
            if lt < 0.5:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(255, 230, 180, int(200 * (1 - lt / 0.5))), 2))
                p.drawEllipse(QPointF(bx, by), size * 2.2 * lt / 0.5, size * 0.8 * lt / 0.5)
    elif v == "pan":                                  # a frying pan swings in: CLANG + dizzy stars
        sd = b["side"]
        T_HIT = 0.32
        s_ = 46.0
        piv = QPointF(x - sd * s_ * 1.4, y)          # the pan head lands right on the message
        if t < T_HIT:
            ang = -120 + 120 * _ease_out(t / T_HIT) ** 0.6
        else:
            tt = t - T_HIT
            ang = -14 * math.exp(-tt * 9) * math.sin(tt * 30) + max(0.0, tt - 0.5) * 120
        p.save()
        p.translate(piv)
        if sd < 0:
            p.scale(-1, 1)
        p.rotate(ang)
        p.setOpacity(fade)
        _draw_pan(p, s_)
        p.restore()
        if t >= T_HIT:
            tt = t - T_HIT
            _flash(p, full, WHITE, tt, 0.12, 0.4)
            _starburst(p, x, y, tt, QColor("#ffe23d"))
            p.setPen(QPen(QColor(30, 20, 0, int(200 * fade)), 1.2))
            for i in range(5):
                a = tt * 5 + i * 6.283 / 5
                p.setBrush(_rgba(QColor("#ffe23d"), fade))
                p.drawPolygon(_star(x + math.cos(a) * 34, y - 30 + math.sin(a) * 10, 7, a))
    elif v == "meteor":                               # a burning rock crashes into the message
        T_ = 0.5
        if t < T_:
            u = (t / T_) ** 1.6
            mx, my = b["sx"] + (x - b["sx"]) * u, b["sy"] + (y - b["sy"]) * u
            dx, dy = x - b["sx"], y - b["sy"]
            ln = math.hypot(dx, dy) or 1
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(10, 0, -1):                # fiery tail
                tx, ty = mx - dx / ln * i * 12, my - dy / ln * i * 12
                g = QRadialGradient(QPointF(tx, ty), 16 - i)
                g.setColorAt(0, _rgba(_mix(QColor("#ffe7a8"), QColor("#ff3a10"), i / 10), 0.8 * (1 - i / 11)))
                g.setColorAt(1, _rgba(QColor("#ff3a10"), 0))
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(tx, ty), 16 - i, 16 - i)
            p.setBrush(QColor("#3a2a22"))
            p.setPen(QPen(QColor("#ff8a3a"), 2))
            p.drawEllipse(QPointF(mx, my), 9, 9)
        else:
            tt = t - T_
            _flash(p, full, QColor("#ffb060"), tt, 0.25, 0.4)
            _cracks_burst(p, x, y, tt, QColor("#ff6a20"), int(b["t0"] * 10) % 997)
            g = QRadialGradient(QPointF(x, y), 90)
            g.setColorAt(0, _rgba(QColor("#ffd27a"), 0.7 * max(0.0, 1 - tt / 0.6)))
            g.setColorAt(1, _rgba(QColor("#ff3a10"), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(x, y), 90, 90)
            for a, sp, sz, life in b["sparks"]:
                lk = tt / ((b["dur"] - T_) * life)
                if lk >= 1:
                    continue
                d = sp * _ease_out(lk)
                p.setBrush(_rgba(_mix(QColor("#ffe7a8"), QColor("#ff3a10"), lk), 1 - lk))
                p.drawEllipse(QPointF(x + math.cos(a) * d, y + math.sin(a) * d * 0.6 - 40 * tt), sz, sz)
    elif v == "arcane":                               # orbs spiral in and burst into a glyph ring
        T_ = 0.8
        if t < T_:
            u = t / T_
            R = 130 * (1 - u ** 1.5) + 4
            p.setPen(Qt.PenStyle.NoPen)
            for a0, col in b["orbs"]:
                for j in range(6, -1, -1):            # trail
                    a = a0 + (t - j * 0.025) * 9
                    rr = 130 * (1 - max(0.0, (t - j * 0.025) / T_) ** 1.5) + 4
                    g = QRadialGradient(QPointF(x + math.cos(a) * rr, y + math.sin(a) * rr * 0.6), 9 - j)
                    g.setColorAt(0, _rgba(_mix(QColor(col), WHITE, 0.5 if j == 0 else 0), 0.9 * (1 - j / 7)))
                    g.setColorAt(1, _rgba(QColor(col), 0))
                    p.setBrush(QBrush(g))
                    p.drawEllipse(QPointF(x + math.cos(a) * rr, y + math.sin(a) * rr * 0.6), 9 - j, 9 - j)
        else:
            tt = t - T_
            g = QRadialGradient(QPointF(x, y), 120)
            g.setColorAt(0, _rgba(QColor("#e6dcff"), 0.75 * max(0.0, 1 - tt / 0.3)))
            g.setColorAt(1, _rgba(QColor("#8a5cff"), 0))
            p.fillRect(full, QBrush(g))
            _sparkle4(p, x, y, tt, QColor("#b49bff"))
    elif v == "cash":                                 # banknotes burst up and flutter down
        _flash(p, full, QColor("#5fbf6b"), t, 0.2, 0.15)
        for vx, vy, ph, spin, delay in b["bills"]:
            lt = t - delay
            if lt <= 0:
                continue
            px = x + vx * lt + 18 * math.sin(lt * spin + ph)
            py = y + (vy * (1 - math.exp(-lt * 1.2)) / 1.2) + 160 * lt * lt
            p.save()
            p.translate(px, py)
            p.rotate(25 * math.sin(lt * spin * 1.3 + ph))
            p.scale(1, 0.4 + 0.6 * abs(math.cos(lt * spin + ph)))
            p.setOpacity(fade)
            _draw_bill(p, 28)
            p.restore()
    elif v == "tnt":                                  # a TNT block blinks… and goes off
        T_ = 0.9
        if t < T_:
            sc = 1 + 0.18 * (t / T_) ** 2
            p.save()
            p.translate(x, y)
            p.scale(sc, sc)
            draw_block(p, 0, 0, 44, "tnt")
            if int(t / 0.15) % 2 == 1:
                p.fillRect(QRectF(-22, -22, 44, 44), QColor(255, 255, 255, 170))
            p.restore()
        else:
            tt = t - T_
            _flash(p, full, WHITE, tt, 0.22, 0.55)
            p.setPen(Qt.PenStyle.NoPen)
            for dx, dy, sz, delay in b["smoke"]:          # chunky grey smoke
                lt = tt - delay
                if lt <= 0:
                    continue
                kk = min(1.0, lt / (b["dur"] - T_ - delay))
                q = sz * (1 + 1.5 * kk)
                p.fillRect(QRectF(x + dx * (1 + kk) - q / 2, y + dy - 40 * lt - q / 2, q, q), QColor(120, 120, 120, int(160 * (1 - kk))))
            for a, sp, sz, col in b["bits"]:
                kk = tt / (b["dur"] - T_)
                px_, py_ = x + math.cos(a) * sp * tt, y + math.sin(a) * sp * tt + 300 * tt * tt
                p.fillRect(QRectF(px_ - sz / 2, py_ - sz / 2, sz, sz), _rgba(QColor(col), 1 - kk))
    elif v == "blockbreak":                           # a block cracks and breaks into pixels
        T_ = 0.8
        if t < T_:
            pop = 1 + 0.25 * math.exp(-t * 10)
            p.save()
            p.translate(x, y - 6)
            p.scale(pop, pop)
            draw_block(p, 0, 0, 44, "grass")
            stage = int(t / T_ * 5)
            p.setPen(Qt.PenStyle.NoPen)
            rng = random.Random(3)
            cracks = [(rng.randrange(-22, 20, 3), rng.randrange(-22, 20, 3)) for _ in range(50)]
            for i, (cx_, cy_) in enumerate(cracks[:stage * 10]):
                p.fillRect(QRectF(cx_, cy_, 3, 3), QColor(0, 0, 0, 170))
            p.restore()
        else:
            tt = t - T_
            p.setPen(Qt.PenStyle.NoPen)
            for vx, vy, sz, col in b["bits"]:
                kk = tt / (b["dur"] - T_)
                px_, py_ = x + vx * 120 * tt, y - 6 + vy * 160 * tt + 420 * tt * tt
                p.fillRect(QRectF(px_ - sz / 2, py_ - sz / 2, sz, sz), _rgba(QColor(col), 1 - kk))
    elif v == "xp":                                   # experience orbs float in and are soaked up
        T_ = 1.25
        for a, r0, ph, sz in b["orbs"]:
            if t < T_:
                u = max(0.0, (t - 0.45) / (T_ - 0.45))
                rr = r0 * (1 - u ** 1.6)
                ox, oy = x + math.cos(a) * rr, y + math.sin(a) * rr * 0.7 - 6 * math.sin(t * 6 + ph)
                g = QRadialGradient(QPointF(ox, oy), sz * 2.2)
                g.setColorAt(0, QColor(220, 255, 110, 160))
                g.setColorAt(1, QColor(150, 230, 40, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(ox, oy), sz * 2.2, sz * 2.2)
                p.setBrush(QColor("#b8f03a"))
                p.drawRect(QRectF(ox - sz / 2, oy - sz / 2, sz, sz))
                p.setBrush(QColor("#f4ff9a"))
                p.drawRect(QRectF(ox - sz / 2, oy - sz / 2, sz / 2, sz / 2))
        if t >= T_:
            tt = t - T_
            g = QRadialGradient(QPointF(x, y), 110)
            g.setColorAt(0, QColor(200, 255, 90, int(170 * max(0.0, 1 - tt / 0.3))))
            g.setColorAt(1, QColor(200, 255, 90, 0))
            p.fillRect(full, QBrush(g))
            _plus_rise(p, x, y, tt, QColor("#c8ff5a"))
    elif v == "speed":                                # neon speed streaks + a headlight sweep
        for ly, ln, delay, pink, sp in b["lines"]:
            u = (t - delay) / (1.0 / sp + 0.3)
            if not 0 < u < 1:
                continue
            hx = w + ln - (w + 2 * ln) * u
            col = QColor("#ff5fa2") if pink else QColor("#2de2e6")
            g = QLinearGradient(hx, 0, hx + ln, 0)
            g.setColorAt(0, _rgba(col, 0.95))
            g.setColorAt(1, _rgba(col, 0))
            p.fillRect(QRectF(hx, ly - 1.5, ln, 3), QBrush(g))
        sx = -150 + (w + 300) * _ease_out(t / b["dur"])
        for dy in (-14, 14):
            g = QRadialGradient(QPointF(sx, y + dy), 80)
            g.setColorAt(0, QColor(255, 250, 230, int(170 * fade)))
            g.setColorAt(1, QColor(255, 250, 230, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(sx, y + dy), 80, 80)
