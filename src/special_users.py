"""Built-in special message styles for a few streamers.

When one of these users writes, that one message gets its own animated look on top of whatever theme
is in use (any platform, both layouts, both directions):

* ``plague``  (drplague / drxplague) – dark plague-doctor style: the streamer's own animated plague-doctor
  figure (logo/drplague.gif) in front of a pale moon, two crows circling the message, smoke, falling feathers.
* ``tvgirl``  (ttvgirl)  – creepy TV-headed girl: static, scanlines, a rolling bar, flicker and glitches,
  and every few seconds a wide smile on the TV screen.
* ``sausage`` (r3stive)  – a cartoon sausage that dances and laughs, with "haha" bubbles and a candy border.
* ``lolita`` (lolitadiary, Kick only) – strawberry-milk pink with fawn spots, a soft light passing over, and
  her own animated anime picture with fawn ears (blinks, twitches an ear, eats a strawberry, smiles).
* ``otokex`` (otokex, Kick only) – raspberry gingham with a stitched edge and a cute chibi: mostly she smiles, waves and laughs;
  now and then she puffs up her cheeks (the message turns red), shouts (it shakes and gets claw marks), sulks, and claims she is not angry.
* ``dawn`` (Miss_Dawn, Kick only) – deep violet with a sun slowly rising behind her and a few quiet stars, and an elegant drawing of
  her (long wine-red hair, white headphones): her butterfly lands on her finger, she closes her eyes to the music, she winks.

The other artwork is drawn here with QPainter paths (the OBS page draws the same characters in SVG/CSS
and shows the same GIF).
The character stands in a strip at the end side of the message (``strip_width``), so it never covers text.
"""

from __future__ import annotations

import math
import os
import random
import sys
from bisect import bisect_right
from pathlib import Path
from typing import List, Optional

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt

import streamer_art as art
from PyQt6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QImageReader, QLinearGradient, QPainter,
                         QPainterPath, QPen, QPixmap, QRadialGradient, QTransform)

import packs
import pack_render as pr
from i18n import T

# lower-case name → style.  Only the exact name counts, upper / lower case ignored (a leading "@" as on
# YouTube and spaces at the ends are not part of the name): "TTVGirl" and "@ttvgirl" count;
# "TTVGirl99", "ttv_girl" or "TTV Girl" do not.
SPECIAL_USERS = {
    "drxplague": "plague",
    "drplague": "plague",
    "ttvgirl": "tvgirl",
    "r3stive": "sausage",
    "mamad1139": "detective",
    "hamid_scorpion": "scorpion",
    "sandaligamingr3stive": "chair",
    "sandaliiiiir3stive": "chair",
    "sandali_gaming_hastam": "chair",
}
# names that only count on one site (the same person has another name there)
SITE_USERS = {
    "aparat": {"ttvgiri": "tvgirl"},              # TTVGirl's Aparat account
    "twitch": {"ttvgirl_": "tvgirl"},             # TTVGirl's Twitch account
    "kick": {"lolitadiary": "lolita",             # LolitaDiary (only her Kick account)
             "otokex": "otokex",                   # otokex (only her Kick account)
             "miss_dawn": "dawn", "miss-dawn": "dawn"},   # Miss_Dawn (only her Kick account; "miss-dawn" is its address)
}
KINDS = ("plague", "tvgirl", "sausage", "detective", "scorpion", "chair", "lolita", "otokex", "dawn")

# a bigger character strip for these looks (a detailed picture needs the room)
BIGGER = {"lolita": 1.3, "otokex": 1.3, "dawn": 1.3}

# the detective's lines – always English (also when RetChat is in Persian)
DETECTIVE_LINES = ("Interesting...", "I already knew.", "Obviously.", "Case closed.", "Hmm... clever.")


# what otokex says in her speech bubble, by mood (translated: T())
OTOKEX_LINES = {"wave": "Hiii!", "laugh": "Hehe!", "puff": "Grrr…", "shout": "Sikim!", "hmph": "Hmph!", "cool": "I'm NOT angry!"}


def say_lines(kind: Optional[str]) -> Optional[dict]:
    """mood → words in the app's language, for the OBS page (None = this look doesn't need them)."""
    return {k: T(v) for k, v in OTOKEX_LINES.items()} if kind == "otokex" else None


def _match(name, platform: str = "") -> Optional[str]:
    k = str(name or "").strip()
    if k.startswith("@"):
        k = k[1:]
    k = k.lower()
    return SPECIAL_USERS.get(k) or SITE_USERS.get(platform or "", {}).get(k)


def special_for(msg: dict) -> Optional[str]:
    """The special style of a chat message's author, or None (system / bot / ordinary users).

    Downloaded packs can add looks for more names ("pack:<id>#<n>"); a built-in look wins unless the pack says
    "override": true."""
    if not msg or msg.get("system") or msg.get("event"):
        return None
    uk = msg.get("user_key") or ""                    # "twitch:login" – the login when the display name differs
    login = uk.split(":", 1)[1] if ":" in uk else ""
    pf = msg.get("platform", "")
    got = packs.user_kind(msg.get("username"), pf) or (packs.user_kind(login, pf) if login else None)
    if got and got[1]:
        return got[0]
    kind = _match(msg.get("username"), pf) or (_match(login, pf) if login else None)
    if kind:
        return kind
    return got[0] if got else None


def faded_light(theme_text: str, alpha: float) -> bool:
    """A light theme (dark words) whose messages are mostly see-through: light words would get lost on it."""
    c = QColor(theme_text)
    return alpha < 0.55 and c.isValid() and c.lightnessF() < 0.45


def name_color(kind: Optional[str], low: bool = False) -> str:
    """A colour for the name of this special user ("" = the normal one).  *low*: faded_light()"""
    if kind == "otokex":                                # white on her raspberry, whatever the theme's name colour is
        return "#fff5f9"
    if kind == "dawn":                                  # soft pink on her deep violet
        return "#a3205f" if low else "#ffc4df"
    return pr.name_color(kind) if packs.is_pack_fx(kind) else ""


def text_color(kind: Optional[str], low: bool = False) -> str:
    """A colour for this special user's own words ("" = the theme's): Miss Dawn's box is dark in light themes too."""
    return "#fff4f9" if kind == "dawn" and not low else ""


# ── sizes ─────────────────────────────────────────────────────────────────────
def strip_width(kind: Optional[str], fs: float, bubbles: bool) -> float:
    """Room kept free at the end side of the message for the character (0 = not special)."""
    if not kind:
        return 0.0
    if packs.is_pack_fx(kind):
        return pr.strip_width(kind, fs, bubbles)
    return float(round(fs * (3.9 if bubbles else 2.8) * BIGGER.get(kind, 1.0)))


def min_height(kind: Optional[str], fs: float, bubbles: bool) -> float:
    if not kind:
        return 0.0
    if packs.is_pack_fx(kind):
        return pr.min_height(kind, fs, bubbles)
    return float(round(fs * (5.0 if bubbles else 3.4) * BIGGER.get(kind, 1.0)))


def _say_font(fs: float) -> QFont:
    f = QFont("Segoe UI")
    f.setBold(True)
    f.setItalic(True)
    f.setPixelSize(max(9, int(fs * 0.78)))
    return f


def tab_room(kind: Optional[str], fs: float) -> float:
    """Extra free width the name-tab row needs beside the character (the detective's speech bubble)."""
    if packs.is_pack_fx(kind):
        return pr.tab_room(kind, fs)
    if kind not in ("detective", "otokex"):
        return 0.0
    fm = QFontMetricsF(_say_font(fs))
    lines = DETECTIVE_LINES if kind == "detective" else [T(t) for t in OTOKEX_LINES.values()]
    return max(fm.horizontalAdvance(t) for t in lines) + 16


def _c(hex_: str, a: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _wave(now: float, period: float, seed: float) -> float:
    return ((now / period) + seed) % 1.0


# ── TV static (a few noise frames made once) ──────────────────────────────────
_NOISE: List[QPixmap] = []


def _noise(i: int) -> QPixmap:
    if not _NOISE:
        w, h = 96, 64
        for _ in range(4):
            img = QImage(os.urandom(w * h), w, h, w, QImage.Format.Format_Grayscale8).copy()
            _NOISE.append(QPixmap.fromImage(img))
    return _NOISE[i % len(_NOISE)]


def _glitch(now: float, seed: float) -> float:
    """0 normally, 1 during a short glitch (about every 3.7 s, two quick hits)."""
    t = ((now + seed * 3.7) % 3.7)
    if t < 0.09 or 0.16 < t < 0.27:
        return 1.0
    return 0.0


def text_offset(kind: Optional[str], now: float, seed: float) -> float:
    """Sideways jolt of the message text (TV glitch)."""
    if kind == "tvgirl" and _glitch(now, seed):
        return 2.0 if int(now * 40) % 2 else -2.0
    if kind == "otokex" and art.otokex_mood(art.otokex_step(now, seed)) == "shout":
        return 1.4 * math.sin(now * 55)
    return 0.0


# ══════════════════════════════════════════════════════════════════════════════
# Under the text: tint / texture / outline of the message box
# ══════════════════════════════════════════════════════════════════════════════

def paint_under(p: QPainter, kind: str, shape: QPainterPath, body_path: QPainterPath, body: QRectF,
                now: float, seed: float, fs: float, rtl: bool = False):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if packs.is_pack_fx(kind):
        pr.paint_under(p, kind, shape, body_path, body, now, seed, fs)
    elif kind == "plague":
        _under_plague(p, shape, body_path, body, now, seed)
    elif kind == "tvgirl":
        _under_tv(p, shape, body_path, body, now, seed)
    elif kind == "sausage":
        _under_sausage(p, shape, body_path, body, now, seed)
    elif kind == "detective":
        _under_detective(p, shape, body_path, body, now, seed)
    elif kind == "scorpion":
        _under_scorpion(p, shape, body_path, body, now, seed)
    elif kind == "chair":
        _under_chair(p, shape, body_path, body, now, seed)
    elif kind == "lolita":
        _under_lolita(p, shape, body_path, body, now, seed)
    elif kind == "otokex":
        _under_otokex(p, shape, body_path, body, now, seed)
    elif kind == "dawn":
        _under_dawn(p, shape, body_path, body, now, seed, fs, rtl)
    p.restore()


def _under_plague(p, shape, body_path, body, now, seed):
    g = QLinearGradient(body.topLeft(), body.bottomLeft())
    g.setColorAt(0, _c("#07050b", 0.62))
    g.setColorAt(1, _c("#1e0f28", 0.55))
    p.fillPath(shape, QBrush(g))
    p.save()
    p.setClipPath(body_path)
    # slow smoke drifting along the bottom of the box
    for i in range(6):
        ph = _wave(now, 9.0 + i * 1.7, seed + i * 0.37)
        x = body.left() - 30 + ph * (body.width() + 60)
        y = body.bottom() - 4 - (i % 3) * body.height() * 0.18 + 3 * math.sin(now * 0.9 + i)
        r = body.height() * (0.55 + 0.12 * (i % 2)) + 6
        rg = QRadialGradient(QPointF(x, y), r)
        a = 0.30 * math.sin(math.pi * ph)
        rg.setColorAt(0, _c("#4a3560" if i % 2 else "#2f3b2a", a))
        rg.setColorAt(1, _c("#000000", 0.0))
        p.fillRect(QRectF(x - r, y - r, 2 * r, 2 * r), QBrush(rg))
    # sickly inner edge
    p.setPen(QPen(_c("#7fbf5a", 0.16 + 0.08 * math.sin(now * 1.7 + seed * 6)), 4))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(body_path)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#7fbf5a", 0.18), 4))
    p.drawPath(shape)
    p.setPen(QPen(_c("#9a6cc4", 0.95), 1.5))
    p.drawPath(shape)


def _under_tv(p, shape, body_path, body, now, seed):
    gl = _glitch(now, seed)
    p.fillPath(shape, _c("#060812", 0.42))
    p.save()
    p.setClipPath(body_path)
    # static
    p.save()
    p.setOpacity(p.opacity() * (0.30 if gl else 0.085 + 0.03 * math.sin(now * 23 + seed * 9)))
    br = QBrush(_noise(int(now * 18)))
    br.setTransform(QTransform.fromTranslate(int(now * 997) % 96, int(now * 613) % 64))
    p.fillRect(body, br)
    p.restore()
    # scanlines
    pen = QPen(_c("#000000", 0.28), 1)
    p.setPen(pen)
    y = body.top() + 1.5
    while y < body.bottom():
        p.drawLine(QPointF(body.left(), y), QPointF(body.right(), y))
        y += 3
    # rolling bright bar
    ph = _wave(now, 3.2, seed)
    by = body.top() - 14 + ph * (body.height() + 28)
    g = QLinearGradient(QPointF(0, by - 10), QPointF(0, by + 10))
    g.setColorAt(0, _c("#ffffff", 0))
    g.setColorAt(0.5, _c("#d8f4ff", 0.10))
    g.setColorAt(1, _c("#ffffff", 0))
    p.fillRect(QRectF(body.left(), by - 10, body.width(), 20), QBrush(g))
    if gl:                                          # torn horizontal slices
        rnd = random.Random(int(now * 30))
        for _ in range(3):
            sy = body.top() + rnd.random() * body.height()
            p.fillRect(QRectF(body.left(), sy, body.width(), 1 + rnd.random() * 3),
                       _c(rnd.choice(("#ff2a6d", "#05d9e8", "#ffffff")), 0.35))
    p.restore()
    flick = 0.75 + 0.25 * math.sin(now * 31 + seed * 5) * math.sin(now * 7.3)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if gl:                                          # colour split outline
        for dx, col in ((-2.5, "#ff2a6d"), (2.5, "#05d9e8")):
            p.setPen(QPen(_c(col, 0.8), 1.4))
            p.drawPath(shape.translated(dx, 0))
    p.setPen(QPen(_c("#ff4fa3", 0.25 * flick), 4))
    p.drawPath(shape)
    p.setPen(QPen(_c("#ff7cc0", flick), 1.4))
    p.drawPath(shape)


_SPRINKLES = ("#ff6b6b", "#ffd93d", "#6bcBff", "#9bff8a", "#ff9ff3")


def _under_sausage(p, shape, body_path, body, now, seed):
    g = QLinearGradient(body.topLeft(), body.bottomRight())
    g.setColorAt(0, _c("#ffcf3f", 0.16))
    g.setColorAt(1, _c("#ff5a3c", 0.18))
    p.fillPath(shape, QBrush(g))
    p.save()
    p.setClipPath(body_path)
    rnd = random.Random(int(seed * 10000))
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(10):                             # a few sprinkles that hop to the beat
        x = body.left() + rnd.random() * body.width()
        y = body.top() + rnd.random() * body.height()
        hop = 1.5 * math.sin(now * 5.6 + i)
        p.save()
        p.translate(x, y + hop)
        p.rotate(rnd.random() * 180)
        p.setBrush(_c(_SPRINKLES[i % len(_SPRINKLES)], 0.33))
        p.drawRoundedRect(QRectF(-3, -1, 6, 2), 1, 1)
        p.restore()
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#ffd23f", 0.95), 2.0))
    p.drawPath(shape)
    pen = QPen(_c("#e8412c", 0.95), 2.0)
    pen.setDashPattern([3.0, 3.0])
    pen.setDashOffset(-now * 6)
    p.setPen(pen)
    p.drawPath(shape)


# ══════════════════════════════════════════════════════════════════════════════
# Over the text: the character and its friends
# ══════════════════════════════════════════════════════════════════════════════

def paint_over(p: QPainter, kind: str, strip: QRectF, body: QRectF, now: float, seed: float, rtl: bool,
               fs: float, laugh: str = "haha"):
    """*strip*: where the character stands; *body*: the message box (both in the painter's coordinates)."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    sc = min(strip.width() / 100.0, strip.height() / 130.0) if strip.width() > 0 else 1.0
    cx, base = strip.center().x(), strip.bottom() - 1
    if packs.is_pack_fx(kind):
        pr.paint_over(p, kind, strip, body, now, seed, rtl, fs, laugh)
    elif kind == "plague":
        _feathers(p, body, now, seed, fs)
        _plague_figure(p, strip, now, seed, rtl)
        _orbit_crow(p, body, now, seed, fs)
        _orbit_crow(p, body, now + 2.6, seed + 0.41, fs * 0.8, reverse=True)
    elif kind == "tvgirl":
        _in_box(p, cx, base, sc, rtl, lambda: _tv_girl(p, now, seed, rtl))
    elif kind == "sausage":
        bubbles = body.top() > 4
        dx, dy, k = _sausage_place(strip, body, now, seed, rtl, bubbles)
        po = art.hotdog_pose(now, seed, 1 if rtl else -1)
        _in_box(p, cx + dx, base + dy, sc * k, False, lambda: art.draw_hotdog(p, po, now))
        _haha(p, strip.translated(dx, dy), body, now, seed, fs, laugh, sc * k)
    elif kind == "detective":
        _in_box(p, cx, base, sc, not rtl, lambda: _detective(p, now, seed))
        _say(p, strip, body, now, seed, fs, rtl, sc)
    elif kind == "scorpion":
        _crawler(p, strip, body, now, seed, fs, rtl)
        art.draw_hamid(p, QRectF(strip.left() - strip.width() * 0.1, strip.top(), strip.width() * 1.2, strip.height()), now, seed)
    elif kind == "chair":
        _in_box(p, cx, base, sc, False, lambda: art.draw_chair(p, now, seed))
    elif kind == "lolita":
        _in_box(p, cx, base, sc, False, lambda: art.draw_lolita(p, now, seed))
    elif kind == "otokex":
        _in_box(p, cx, base, sc, False, lambda: art.draw_otokex(p, now, seed))
        _say_otokex(p, strip, body, now, seed, fs, rtl, sc)
    elif kind == "dawn":                                # she looks toward the text
        _in_box(p, cx, base, sc, rtl, lambda: art.draw_dawn(p, now, seed))
    p.restore()


def _in_box(p, cx, base, sc, mirror, draw):
    """Run *draw* in the 100 × 130 character box, bottom-centre at (cx, base)."""
    p.save()
    p.translate(cx, base)
    p.scale(-sc if mirror else sc, sc)
    p.translate(-50, -130)
    draw()
    p.restore()


# ── crows ─────────────────────────────────────────────────────────────────────
def _crow(p: QPainter, x: float, y: float, s: float, flap: float, face: int, perched: bool = False,
          eye: float = 1.0):
    """A small crow, body centred on (x, y), about 2·s wide, beak toward *face* (+1 right / −1 left)."""
    p.save()
    p.translate(x, y)
    p.scale(face * s / 10.0, s / 10.0)
    black = QColor("#0a090d")
    p.setPen(Qt.PenStyle.NoPen)
    # tail
    tail = QPainterPath()
    tail.moveTo(-5, 0)
    tail.lineTo(-13, 3 if not perched else 7)
    tail.lineTo(-12, -1 if not perched else 9)
    tail.closeSubpath()
    p.setBrush(black)
    p.drawPath(tail)
    if not perched:                                  # far wing (behind the body)
        w = QPainterPath()
        tip = -9 * math.sin(flap)
        w.moveTo(-2, -1)
        w.quadTo(1, tip - 2, 4, tip * 0.9 - 1)
        w.quadTo(3, -1, 2, 0)
        p.setBrush(QColor("#1c1a22"))
        p.drawPath(w)
    body = QPainterPath()
    body.addEllipse(QRectF(-7, -4, 13, 8) if not perched else QRectF(-6, -4, 11, 10))
    p.setBrush(black)
    p.drawPath(body)
    hx, hy = (6, -3) if not perched else (4, -6)
    p.drawEllipse(QPointF(hx, hy), 3.6, 3.4)
    beak = QPainterPath()
    beak.moveTo(hx + 2.6, hy - 1.2)
    beak.lineTo(hx + 8, hy + 0.6)
    beak.lineTo(hx + 2.6, hy + 1.6)
    beak.closeSubpath()
    p.setBrush(QColor("#4a4652"))
    p.drawPath(beak)
    p.setBrush(_c("#ffcc33", eye))
    p.drawEllipse(QPointF(hx + 1.2, hy - 0.8), 0.9, 0.9)
    if perched:
        p.setPen(QPen(QColor("#3a3640"), 1.0))
        p.drawLine(QPointF(-1, 5.5), QPointF(-2, 9))
        p.drawLine(QPointF(2, 5.5), QPointF(2, 9))
        wing = QPainterPath()                        # folded wing, opens a little now and then
        wing.moveTo(-4, -2)
        wing.quadTo(3 - 6 * flap, -4 - 7 * flap, 4, 2)
        wing.quadTo(-1, 4, -6, 3)
        wing.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1d1b24"))
        p.drawPath(wing)
    else:                                            # near wing
        w = QPainterPath()
        tip = -11 * math.sin(flap)
        w.moveTo(-3, 0)
        w.quadTo(-1, tip - 3, 2 + 2 * math.cos(flap), tip)
        w.quadTo(3, 0, 2, 1)
        w.closeSubpath()
        p.setBrush(QColor("#141218"))
        p.drawPath(w)
    p.restore()


def _orbit_crow(p, body: QRectF, now, seed, fs, reverse: bool = False):
    """A crow circling the message box."""
    period = 7.0 if not reverse else 9.5
    a = 2 * math.pi * _wave(now, period, seed)
    if reverse:
        a = -a
    rx, ry = body.width() / 2 + 4, body.height() / 2 + 5
    c = body.center()
    x, y = c.x() + rx * math.cos(a), c.y() + ry * math.sin(a) * 0.95
    face = -1 if math.sin(a) > 0 else 1                 # moving along the ellipse: left on the bottom half
    if reverse:
        face = -face
    flap = 0.35 + 1.0 * abs(math.sin(now * 9 + seed * 7))
    _crow(p, x, y, max(6.0, fs * 0.62), flap, face)


def _feathers(p, body: QRectF, now, seed, fs):
    for i in range(2):
        ph = _wave(now, 5.5 + i * 1.3, seed + i * 0.5)
        x = body.left() + body.width() * (0.25 + 0.45 * i) + 6 * math.sin(now * 2 + i * 2)
        y = body.top() + ph * body.height()
        a = math.sin(math.pi * ph) * 0.7
        p.save()
        p.translate(x, y)
        p.rotate(30 * math.sin(now * 2 + i * 2))
        s = max(4.0, fs * 0.4)
        f = QPainterPath()
        f.moveTo(0, -s)
        f.quadTo(s * 0.45, 0, 0, s)
        f.quadTo(-s * 0.45, 0, 0, -s)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#1a1622", a))
        p.drawPath(f)
        p.setPen(QPen(_c("#6a5c7a", a), 0.6))
        p.drawLine(QPointF(0, -s), QPointF(0, s * 1.2))
        p.restore()


# ── Dr Plague: the streamer's own animated figure (logo/drplague.gif) ────────────
_PLAGUE: Optional[dict] = None


def _plague_frames() -> dict:
    """Frames of logo/drplague.gif, cropped to the figure, loaded once: {"pm": [...], "t": [...], "len": ms}."""
    global _PLAGUE
    if _PLAGUE is None:
        _PLAGUE = {"pm": [], "t": [], "len": 0}
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        r = QImageReader(str(base / "logo" / "drplague.gif"))
        imgs, delays = [], []
        while True:
            d = r.nextImageDelay()
            im = r.read()
            if im.isNull():
                break
            imgs.append(im.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied))
            delays.append(max(20, d or 100))
        if imgs:
            box = QRect()
            for im in imgs[::6]:                       # union of the figure's bounds (alpha > 0)
                box = box.united(_alpha_box(im))
            box = box.adjusted(-2, -2, 2, 2).intersected(imgs[0].rect())
            t = 0
            for im, d in zip(imgs, delays):
                _PLAGUE["pm"].append(QPixmap.fromImage(im.copy(box)))
                _PLAGUE["t"].append(t)
                t += d
            _PLAGUE["len"] = t
    return _PLAGUE


def _alpha_box(im: QImage) -> QRect:
    w, h = im.width(), im.height()
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            if (im.pixel(x, y) >> 24) & 0xFF > 16:
                x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
    return QRect(x0, y0, x1 - x0 + 2, y1 - y0 + 2) if x1 >= 0 else im.rect()


def _plague_figure(p: QPainter, strip: QRectF, now: float, seed: float, rtl: bool):
    """The figure in front of a pale moon; it faces the message text (the GIF faces right)."""
    fr = _plague_frames()
    bob = 1.2 * math.sin(now * 1.6 + seed * 6)
    h = strip.height()
    cx = strip.center().x()
    # moon + mist behind the figure, so the black silhouette stands out on the dark box
    mr = min(strip.width() * 0.46, h * 0.36)
    mc = QPointF(cx, strip.top() + h * 0.40)
    halo = QRadialGradient(mc, mr * 2.0)
    halo.setColorAt(0, _c("#d9f2c4", 0.30))
    halo.setColorAt(0.5, _c("#7fbf5a", 0.12))
    halo.setColorAt(1, _c("#7fbf5a", 0.0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(halo))
    p.drawEllipse(mc, mr * 2.0, mr * 2.0)
    moon = QRadialGradient(QPointF(mc.x() - mr * 0.3, mc.y() - mr * 0.3), mr * 1.3)
    moon.setColorAt(0, _c("#f4f1dc", 0.92))
    moon.setColorAt(1, _c("#b9c7a0", 0.85))
    p.setBrush(QBrush(moon))
    p.drawEllipse(mc, mr, mr)
    p.setBrush(_c("#8f9a7a", 0.35))                    # a few craters
    p.drawEllipse(QPointF(mc.x() + mr * 0.30, mc.y() - mr * 0.25), mr * 0.16, mr * 0.16)
    p.drawEllipse(QPointF(mc.x() - mr * 0.35, mc.y() + mr * 0.30), mr * 0.11, mr * 0.11)
    if not fr["pm"]:
        return
    k = int((now * 1000 + seed * fr["len"]) % fr["len"])
    i = max(0, bisect_right(fr["t"], k) - 1)
    pm = fr["pm"][i]
    sc = min(h / pm.height(), strip.width() * 1.25 / pm.width())
    w, hh = pm.width() * sc, pm.height() * sc
    p.save()
    p.translate(cx, strip.bottom() + bob)
    if not rtl:                                       # LTR: figure on the right, turn it to face left
        p.scale(-1, 1)
    p.drawPixmap(QRectF(-w / 2, -hh, w, hh), pm, QRectF(pm.rect()))
    p.restore()


# ── TV girl (100 × 130 box, facing the viewer) ────────────────────────────────
def _tv_girl(p: QPainter, now: float, seed: float, rtl: bool):
    gl = _glitch(now, seed)
    sway = 2.0 * math.sin(now * 1.3 + seed * 6)
    p.setPen(Qt.PenStyle.NoPen)
    # long hair behind (flows from the TV's sides)
    hair = QPainterPath()
    hair.moveTo(26, 48)
    hair.cubicTo(10, 70, 16, 100, 22 + sway, 122)
    hair.lineTo(36, 112)
    hair.lineTo(40, 70)
    hair.lineTo(60, 70)
    hair.lineTo(64, 112)
    hair.lineTo(78 + sway, 122)
    hair.cubicTo(84, 100, 90, 70, 74, 48)
    hair.closeSubpath()
    hg = QLinearGradient(QPointF(0, 48), QPointF(0, 122))
    hg.setColorAt(0, QColor("#2b1236"))
    hg.setColorAt(1, QColor("#7a2a6a"))
    p.setBrush(QBrush(hg))
    p.drawPath(hair)
    # twin tails with pink bows
    for side in (-1, 1):
        tx = 50 + side * 32
        tail = QPainterPath()
        tail.moveTo(50 + side * 26, 52)
        tail.cubicTo(tx + side * 12, 56 + sway, tx + side * 14, 84, tx + side * 6 + sway, 100)
        tail.cubicTo(tx + side * 2, 86, tx - side * 2, 66, 50 + side * 24, 60)
        tail.closeSubpath()
        p.setBrush(QColor("#3a1846"))
        p.drawPath(tail)
        p.setBrush(QColor("#ff4fa3"))
        bx, by = 50 + side * 27, 52
        p.drawEllipse(QPointF(bx - 3, by), 3.4, 2.4)
        p.drawEllipse(QPointF(bx + 3, by), 3.4, 2.4)
        p.setBrush(QColor("#c2186b"))
        p.drawEllipse(QPointF(bx, by), 1.6, 1.6)
    # body: sailor uniform
    torso = QPainterPath()
    torso.moveTo(36, 97)
    torso.lineTo(64, 97)
    torso.lineTo(76, 131)
    torso.lineTo(24, 131)
    torso.closeSubpath()
    p.setBrush(QColor("#f2f2f6"))
    p.drawPath(torso)
    collar = QPainterPath()
    collar.moveTo(34, 97)
    collar.lineTo(66, 97)
    collar.lineTo(70, 108)
    collar.lineTo(50, 118)
    collar.lineTo(30, 108)
    collar.closeSubpath()
    p.setBrush(QColor("#1d2a55"))
    p.drawPath(collar)
    p.setPen(QPen(QColor("#ffffff"), 1.2))
    p.drawLine(QPointF(33, 104), QPointF(50, 113))
    p.drawLine(QPointF(67, 104), QPointF(50, 113))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#e0263f"))
    bow = QPainterPath()
    bow.moveTo(50, 115)
    bow.lineTo(42, 111)
    bow.lineTo(43, 121)
    bow.closeSubpath()
    bow.moveTo(50, 115)
    bow.lineTo(58, 111)
    bow.lineTo(57, 121)
    bow.closeSubpath()
    p.drawPath(bow)
    p.drawEllipse(QPointF(50, 115), 2.2, 2.2)
    p.setBrush(QColor("#f1d3c0"))                     # neck
    p.drawRect(QRectF(46, 88, 8, 10))
    # the TV head, tilted (creepy), jolting during glitches
    p.save()
    tilt = -9 + 3 * math.sin(now * 0.8 + seed * 3)
    if gl:
        tilt += 6 if int(now * 40) % 2 else -6
    p.translate(50, 90)
    p.rotate(tilt)
    p.translate(-50 + (2 if gl else 0), -90)
    p.setPen(QPen(QColor("#d9d2c2"), 1.4))            # antennae
    p.drawLine(QPointF(44, 42), QPointF(30, 16))
    p.drawLine(QPointF(56, 42), QPointF(72, 14))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ff4fa3"))
    p.drawEllipse(QPointF(30, 16), 2.4, 2.4)
    p.drawEllipse(QPointF(72, 14), 2.4, 2.4)
    case = QRectF(20, 40, 60, 50)
    cg = QLinearGradient(case.topLeft(), case.bottomLeft())
    cg.setColorAt(0, QColor("#e7dcc4"))
    cg.setColorAt(1, QColor("#a4977c"))
    p.setBrush(QBrush(cg))
    p.drawRoundedRect(case, 9, 9)
    p.setBrush(QColor("#6e6452"))
    p.drawRoundedRect(QRectF(22, 86, 56, 4), 2, 2)
    p.drawEllipse(QPointF(72, 54), 3, 3)              # knobs
    p.drawEllipse(QPointF(72, 64), 2.4, 2.4)
    for i in range(3):
        p.drawRect(QRectF(68.5, 72 + i * 3.2, 7, 1.4))
    screen = QPainterPath()
    sr = QRectF(26, 46, 38, 38)
    screen.addRoundedRect(sr, 7, 7)
    p.setBrush(QColor("#0b0e14"))
    p.drawPath(screen)
    p.save()
    p.setClipPath(screen)
    period = 4.6
    t = (now + seed * period) % period
    face = t < 1.8 and not (0.5 < t < 0.56 or 1.1 < t < 1.14)
    static_a = 0.25 if face else (0.75 if gl else 0.55)
    p.save()
    p.setOpacity(p.opacity() * static_a)
    br = QBrush(_noise(int(now * 22) + 1))
    br.setTransform(QTransform.fromTranslate(int(now * 811) % 96, int(now * 389) % 64))
    p.fillRect(sr, br)
    p.restore()
    sg = QRadialGradient(sr.center(), 26)
    sg.setColorAt(0, _c("#8fe9ff", 0.18))
    sg.setColorAt(1, _c("#000000", 0.0))
    p.fillRect(sr, QBrush(sg))
    if face:                                          # hollow eyes + a too-wide smile
        glowc = _c("#e9fbff", 0.95)
        p.setPen(QPen(glowc, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        look = 1.2 * math.sin(now * 1.7)
        for ex in (37, 53):
            p.drawEllipse(QPointF(ex, 58), 4.2, 5.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ff2a6d"))
            p.drawEllipse(QPointF(ex + look, 59), 1.3, 1.3)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(glowc, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        smile = QPainterPath()
        smile.moveTo(30, 68)
        smile.quadTo(45, 82, 60, 68)
        smile.quadTo(45, 76, 30, 68)
        p.setBrush(_c("#e9fbff", 0.9))
        p.setPen(QPen(glowc, 1.2))
        p.drawPath(smile)
        p.setPen(QPen(QColor("#0b0e14"), 0.9))
        for i in range(1, 8):
            x = 30 + i * 30 / 8
            p.drawLine(QPointF(x, 68 + (abs(x - 45) < 12) * 1.0), QPointF(x, 72 + 5 * (1 - abs(x - 45) / 15)))
    # scanlines on the screen
    p.setPen(QPen(_c("#000000", 0.35), 0.8))
    y = sr.top() + 1
    while y < sr.bottom():
        p.drawLine(QPointF(sr.left(), y), QPointF(sr.right(), y))
        y += 2.5
    p.restore()
    p.setPen(QPen(_c("#ffffff", 0.25), 1.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(sr.adjusted(1, 1, -1, -1), 6, 6)
    p.restore()


# ── R3sTivE's hot dog: drawn in streamer_art.py (shared with the R3sTivE theme) ────
def _sausage_run(now: float, seed: float):
    return art.hotdog_run(now, seed)


def _sausage_place(strip: QRectF, body: QRectF, now: float, seed: float, rtl: bool, bubbles: bool):
    """(dx, dy, scale factor) of the whole sausage: it leaves its spot during the run."""
    r = _sausage_run(now, seed)
    if r is None:
        return 0.0, 0.0, 1.0
    out, up, _ = r
    toward = 1 if rtl else -1
    dist = max(0.0, min(body.width() - strip.width() * 1.4, body.width() * 0.7))
    dx = toward * dist * out
    if bubbles:                                      # hop up onto the top edge of the box and run along it
        dy = (body.top() + 2 - strip.bottom()) * up
        return dx, dy, 1 - 0.4 * up
    return dx, 0.0, 1 - 0.25 * up                    # compact: runs along the bottom of the line


def _haha(p, strip: QRectF, body: QRectF, now, seed, fs, text, sc):
    f = QFont("Segoe UI")
    f.setBold(True)
    f.setPixelSize(max(8, int(fs * 0.72)))
    fm = QFontMetricsF(f)
    p.setFont(f)
    top_lim = min(strip.top(), body.top()) + 2
    head_y = strip.bottom() - 100 * sc
    words = (text, text.upper()[:2] if text.isascii() else text, text)
    for i in range(3):
        ph = _wave(now, 2.4, seed + i / 3.0)
        word = words[i]
        w = fm.horizontalAdvance(word) + 8
        h = fm.height() + 2
        x = strip.center().x() + (i - 1) * strip.width() * 0.42 + 3 * math.sin(now * 3 + i) - w / 2
        x = max(strip.left() - w * 0.3, min(strip.right() - w * 0.7, x))
        y = head_y - ph * max(10.0, head_y - top_lim)
        a = math.sin(math.pi * min(1.0, ph * 1.2)) if ph < 0.83 else 0.0
        if a <= 0.02:
            continue
        p.save()
        p.translate(x + w / 2, y)
        p.rotate(-10 + 20 * ((i * 37 + int(seed * 100)) % 10) / 10)
        s_ = 0.7 + 0.3 * min(1.0, ph * 4)
        p.scale(s_, s_)
        r = QRectF(-w / 2, -h / 2, w, h)
        p.setPen(QPen(_c("#7a2c1b", a), 1.0))
        p.setBrush(_c("#ffd23f" if i % 2 else "#ff6b5a", a))
        p.drawRoundedRect(r, h / 2, h / 2)
        p.setPen(_c("#2a0d06", a))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), word)
        p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# Detective (mamad1139): smart, smug, three-piece suit, sipping his coffee
# ══════════════════════════════════════════════════════════════════════════════

def _under_detective(p, shape, body_path, body, now, seed):
    g = QLinearGradient(body.topLeft(), body.bottomLeft())
    g.setColorAt(0, _c("#2a1d12", 0.50))
    g.setColorAt(1, _c("#120d09", 0.55))
    p.fillPath(shape, QBrush(g))
    p.save()
    p.setClipPath(body_path)
    # a faint coffee-cup ring on the paper
    rr = min(body.height() * 0.42, 16.0)
    rc = QPointF(body.left() + rr + 6, body.bottom() - rr * 0.6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#8a5a2b", 0.22), 2.2))
    p.drawEllipse(rc, rr, rr * 0.92)
    p.setPen(QPen(_c("#8a5a2b", 0.12), 1.0))
    p.drawEllipse(rc, rr - 3, rr * 0.92 - 3)
    # now and then a magnifying glass slides over the message, inspecting it
    period = 6.0
    ph = _wave(now, period, seed) * period
    if ph < 2.2:
        k = ph / 2.2
        k = k * k * (3 - 2 * k)
        lr = max(9.0, body.height() * 0.42)
        x = body.left() - lr + k * (body.width() + 2 * lr)
        y = body.center().y() + body.height() * 0.12 * math.sin(k * math.pi * 2)
        lens = QRadialGradient(QPointF(x - lr * 0.3, y - lr * 0.3), lr * 1.2)
        lens.setColorAt(0, _c("#fff6d8", 0.20))
        lens.setColorAt(1, _c("#fff6d8", 0.04))
        p.setPen(QPen(_c("#c9a227", 0.85), 2.0))
        p.setBrush(QBrush(lens))
        p.drawEllipse(QPointF(x, y), lr, lr)
        p.setPen(QPen(_c("#5a3a1e", 0.9), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x + lr * 0.72, y + lr * 0.72), QPointF(x + lr * 1.4, y + lr * 1.4))
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#c9a227", 0.22), 4))
    p.drawPath(shape)
    p.setPen(QPen(_c("#d8b54a", 0.95), 1.4))
    p.drawPath(shape)


def _poly(p, col, *pts):
    path = QPainterPath()
    path.moveTo(*pts[0])
    for pt in pts[1:]:
        path.lineTo(*pt)
    path.closeSubpath()
    p.setBrush(QColor(col))
    p.drawPath(path)


def _sip(now: float, seed: float) -> float:
    """0 = cup at the chest, 1 = at the mouth (a sip every 6.5 s)."""
    t = (now + seed * 6.5) % 6.5
    if t < 0.45:
        k = t / 0.45
    elif t < 1.45:
        k = 1.0
    elif t < 1.9:
        k = 1 - (t - 1.45) / 0.45
    else:
        return 0.0
    return k * k * (3 - 2 * k)


def _detective(p: QPainter, now: float, seed: float):
    """Drawn facing right in the 100 × 130 box, faceted (low-poly) look."""
    sip = _sip(now, seed)
    sway = 0.8 * math.sin(now * 1.4 + seed * 5)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#000000", 0.22))
    p.drawEllipse(QPointF(50, 127), 24, 3)
    # shoes + trousers
    _poly(p, "#3a2a20", (33, 122), (46, 122), (47, 128), (29, 128))
    _poly(p, "#4a372a", (52, 122), (64, 122), (71, 128), (52, 128))
    _poly(p, "#80838a", (36, 96), (50, 96), (47, 123), (35, 123))
    _poly(p, "#6c6f76", (50, 96), (64, 96), (64, 123), (52, 123))
    _poly(p, "#5d6067", (50, 96), (52, 96), (55, 123), (52, 123))
    p.save()
    p.translate(sway * 0.3, 0)
    # arm with the hand in the pocket (behind the jacket edge)
    _poly(p, "#7d8087", (31, 53), (25, 74), (29, 93), (36, 93), (36, 72))
    # jacket, two shaded halves
    _poly(p, "#a2a5ac", (30, 54), (38, 48), (50, 48), (50, 100), (48, 106), (28, 104))
    _poly(p, "#878a92", (50, 48), (62, 48), (70, 54), (72, 104), (52, 106), (50, 100))
    # vest + buttons
    _poly(p, "#4b4e55", (43, 50), (57, 50), (57, 92), (50, 97), (43, 92))
    _poly(p, "#3e4147", (50, 50), (57, 50), (57, 92), (50, 97))
    p.setBrush(QColor("#2a2c30"))
    for y in (64, 72, 80):
        p.drawEllipse(QPointF(50.5, y), 1.1, 1.1)
    # shirt + lapels
    _poly(p, "#f4f4f2", (44, 48), (56, 48), (50, 63))
    _poly(p, "#dcdcd8", (50, 48), (56, 48), (50, 63))
    _poly(p, "#b8bbc1", (38, 48), (44, 48), (50, 66), (41, 60))
    _poly(p, "#9c9fa6", (62, 48), (56, 48), (50, 66), (59, 60))
    p.setPen(QPen(QColor("#5d6067"), 0.9))
    p.drawLine(QPointF(30, 90), QPointF(37, 90))              # pocket flap
    p.setPen(Qt.PenStyle.NoPen)
    # neck + head
    _poly(p, "#d9a77f", (46, 40), (54, 40), (54, 49), (46, 49))
    _poly(p, "#f2c9a3", (41, 22), (57, 19), (62, 29), (60, 39), (52, 46), (44, 43), (40, 33))
    _poly(p, "#dcae86", (57, 19), (62, 29), (60, 39), (52, 46), (55, 31))
    _poly(p, "#e2b28c", (39, 29), (42, 28), (43, 36), (40, 35))       # ear
    # hair: dark brown, swept back in facets
    _poly(p, "#5b3a22", (38, 27), (36, 16), (43, 9), (53, 7), (61, 10), (64, 17), (61, 23), (57, 18), (49, 20),
          (43, 19), (41, 27))
    _poly(p, "#7a4f2e", (43, 9), (53, 7), (61, 10), (55, 13), (47, 14))
    _poly(p, "#4a2f1b", (61, 10), (64, 17), (61, 23), (59, 15))
    # face: smug half-smile, one eyebrow up – eyes shut while he enjoys the sip
    dark = QColor("#3a2416")
    if sip > 0.6:
        p.setPen(QPen(dark, 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for ex in (51.5, 58):
            e = QPainterPath()
            e.moveTo(ex - 2, 29)
            e.quadTo(ex, 31, ex + 2, 29)
            p.drawPath(e)
    else:
        p.setBrush(dark)
        p.drawEllipse(QPointF(52, 29.5), 1.2, 1.4)
        p.drawEllipse(QPointF(58.4, 29), 1.0, 1.3)
        p.setBrush(_c("#ffffff", 0.8))
        p.drawEllipse(QPointF(52.4, 29), 0.4, 0.4)
    p.setPen(QPen(dark, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(49.5, 26.5), QPointF(54, 25.8))
    p.drawLine(QPointF(56.5, 23.6 - 0.6 * math.sin(now * 2.2)), QPointF(60.5, 25))   # the raised brow
    smirk = QPainterPath()
    smirk.moveTo(51, 38.5)
    smirk.quadTo(55.5, 40.5, 59.5, 36)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(smirk)
    p.setPen(Qt.PenStyle.NoPen)
    # arm holding the coffee: upper arm fixed, forearm + cup rise for the sip
    _poly(p, "#878a92", (66, 51), (71, 53), (77, 77), (71, 80))
    elbow = QPointF(74, 78)
    hand = QPointF(64 + (57.5 - 64) * sip, 70 + (45 - 70) * sip)
    p.setPen(QPen(QColor("#80838a"), 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(elbow, hand)
    p.setPen(QPen(QColor("#f4f4f2"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))   # cuff
    d = QPointF(hand.x() - elbow.x(), hand.y() - elbow.y())
    ln = max(1.0, math.hypot(d.x(), d.y()))
    cuff = QPointF(hand.x() - d.x() / ln * 3.5, hand.y() - d.y() / ln * 3.5)
    p.drawLine(QPointF(cuff.x() - d.y() / ln * 3.2, cuff.y() + d.x() / ln * 3.2),
               QPointF(cuff.x() + d.y() / ln * 3.2, cuff.y() - d.x() / ln * 3.2))
    p.setPen(Qt.PenStyle.NoPen)
    p.save()
    p.translate(hand)
    p.rotate(-28 * sip)
    # mug (teal, faceted) with its handle in the hand
    _poly(p, "#2f9f98", (-4, -10), (8, -10), (7, 1), (-3, 1))
    _poly(p, "#46c1b8", (-4, -10), (2, -10), (2, 1), (-3, 1))
    p.setBrush(QColor("#4a2b17"))
    p.drawEllipse(QPointF(2, -10), 6, 1.4)
    p.setPen(QPen(QColor("#2f9f98"), 1.8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(-8, -8, 6, 6), 90 * 16, 180 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#f2c9a3"))
    p.drawEllipse(QPointF(-4, -3), 3.2, 3.0)                  # fingers
    # steam (only while the cup rests)
    if sip < 0.2:
        a = 0.55 * (1 - sip * 5)
        for i in range(3):
            ph = _wave(now, 1.8, seed + i / 3)
            st = QPainterPath()
            x0 = -1 + i * 3.2
            st.moveTo(x0, -12)
            for j in range(1, 5):
                st.lineTo(x0 + 1.4 * math.sin(j * 1.6 + now * 4 + i), -12 - j * 3.2 - ph * 3)
            p.setPen(QPen(_c("#f5efe6", a * math.sin(math.pi * ph)), 1.0, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.drawPath(st)
    p.restore()
    p.restore()


def _say(p, strip: QRectF, body: QRectF, now, seed, fs, rtl, sc):
    """His speech bubble, beside his head on the text side (in the name-tab row); English only."""
    period = 4.5
    t = (now + seed * 40) / period
    line = DETECTIVE_LINES[int(t) % len(DETECTIVE_LINES)]
    ph = t % 1.0
    if ph < 0.08 or ph > 0.82:
        return
    a = min(1.0, (ph - 0.08) / 0.08, (0.82 - ph) / 0.08)
    _bubble(p, strip, body, line, a, fs, rtl, sc, "#c9a227", "#fbf6e9", "#2a1d12")


def _bubble(p, strip: QRectF, body: QRectF, line: str, a: float, fs, rtl, sc, edge: str, fill: str, ink: str):
    """A speech bubble beside the character's head, on the text side (in the name-tab row / above the line)."""
    f = _say_font(fs)
    fm = QFontMetricsF(f)
    w = fm.horizontalAdvance(line) + 12
    h = fm.height() + 4
    head = QPointF(strip.center().x(), strip.bottom() - 108 * sc)
    if body.top() > h * 0.8:                          # bubbles layout: in the free part of the name-tab row
        y = max(0.5, min(body.top() - h - 1, head.y() - h / 2))
    else:                                            # compact: just above the line
        y = -h * 0.7
    x = (head.x() + 30 * sc) if rtl else (head.x() - 30 * sc - w)
    p.save()
    p.setOpacity(p.opacity() * a)
    r = QRectF(x, y, w, h)
    tail = QPainterPath()
    tx = r.left() if rtl else r.right()
    tail.moveTo(tx, r.center().y() - 3)
    tail.lineTo(tx + (-6 if rtl else 6), r.center().y() + 3)
    tail.lineTo(tx, r.center().y() + 3)
    tail.closeSubpath()
    bub = QPainterPath()
    bub.addRoundedRect(r, h / 2, h / 2)
    bub = bub.united(tail)
    p.setPen(QPen(QColor(edge), 1.0))
    p.setBrush(QColor(fill))
    p.drawPath(bub)
    p.setFont(f)
    p.setPen(QColor(ink))
    p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), line)
    p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# hamid_scorpion: green energy on black, his masked chibi with a flame aura, a scorpion on patrol
# ══════════════════════════════════════════════════════════════════════════════

def _under_scorpion(p, shape, body_path, body, now, seed):
    pw = art.scorpion_power(now, seed)
    g = QLinearGradient(body.topLeft(), body.bottomLeft())
    g.setColorAt(0, _c("#020602", 0.62))
    g.setColorAt(1, _c("#06200a", 0.6))
    p.fillPath(shape, QBrush(g))
    p.save()
    p.setClipPath(body_path)
    # energy motes rising through the box
    p.setPen(Qt.PenStyle.NoPen)
    rnd = random.Random(int(seed * 7919))
    for i in range(12):
        ph = _wave(now, 2.6 + rnd.random() * 2.0, rnd.random())
        x = body.left() + rnd.random() * body.width() + 3 * math.sin(now * 2 + i)
        y = body.bottom() - ph * body.height()
        a = math.sin(math.pi * ph) * (0.55 + 0.4 * pw)
        p.setBrush(_c("#7dff8a", a))
        p.drawEllipse(QPointF(x, y), 1.2, 1.2)
    # a faint green lightning crack flickers across now and then (and while he powers up)
    t = (now + seed * 3.3) % 3.3
    if t < 0.22 or pw > 0.3:
        rr = random.Random(int(now * 18))
        art.lightning(p, body.left() + rr.random() * body.width() * 0.3, body.top() + 2,
                      body.left() + body.width() * (0.4 + rr.random() * 0.5), body.bottom() - 2, rr,
                      art.GREEN, 1.0, 7, 0.45 + 0.4 * pw)
    p.restore()
    pulse = 0.55 + 0.25 * math.sin(now * 3.1 + seed * 6) + 0.4 * pw
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#39ff6a", 0.22 * pulse), 5))
    p.drawPath(shape)
    p.setPen(QPen(_c("#39ff6a", min(1.0, 0.65 + 0.35 * pulse)), 1.6))
    p.drawPath(shape)
    # techy corner brackets
    p.setPen(QPen(_c("#b6ff9a", 0.9), 1.6))
    L = min(10.0, body.height() * 0.3)
    for (x, y, dx, dy) in ((body.left() + 3, body.bottom() - 3, 1, -1), (body.right() - 3, body.bottom() - 3, -1, -1)):
        p.drawLine(QPointF(x, y), QPointF(x + dx * L, y))
        p.drawLine(QPointF(x, y), QPointF(x, y + dy * L))


def _crawler(p, strip: QRectF, body: QRectF, now, seed, fs, rtl):
    """A small scorpion patrols the bottom edge of the box and strikes when it turns around."""
    left = body.left() + 8
    right = (strip.left() - 6) if not rtl else body.right() - 8
    if rtl:
        left = strip.right() + 6
    span = max(10.0, right - left)
    period = max(6.0, span / 18.0)
    t = ((now + seed * period) % (2 * period)) / period         # 0..2: there and back
    k = t if t < 1 else 2 - t
    face = 1 if t < 1 else -1
    pause = 0.08
    strike = 0.0
    if k > 1 - pause:                                           # at the end: stop and jab the tail
        strike = math.sin(math.pi * (k - (1 - pause)) / pause)
    elif k < pause and t > 1:
        strike = math.sin(math.pi * k / pause)
    x = left + span * art.ease(k)
    art.draw_scorpion(p, x, body.bottom() - 1.5, max(5.0, fs * 0.45), face, now, strike)


# ══════════════════════════════════════════════════════════════════════════════
# Sandali (gaming chair): carbon-fibre black, red racing stripes and stitching, a spinning chair
# ══════════════════════════════════════════════════════════════════════════════

_CARBON: list = []


def _carbon() -> QPixmap:
    if not _CARBON:
        pm = QPixmap(8, 8)
        pm.fill(QColor(0, 0, 0, 0))
        q = QPainter(pm)
        for x in range(0, 8, 4):
            for y in range(0, 8, 4):
                light = ((x + y) // 4) % 2 == 0
                q.fillRect(QRectF(x, y, 4, 2), QColor(255, 255, 255, 18 if light else 6))
                q.fillRect(QRectF(x, y + 2, 4, 2), QColor(255, 255, 255, 6 if light else 18))
        q.end()
        _CARBON.append(pm)
    return _CARBON[0]


def _under_chair(p, shape, body_path, body, now, seed):
    g = QLinearGradient(body.topLeft(), body.bottomLeft())
    g.setColorAt(0, _c("#1a1a1d", 0.62))
    g.setColorAt(1, _c("#0a0a0c", 0.66))
    p.fillPath(shape, QBrush(g))
    p.save()
    p.setClipPath(body_path)
    p.setOpacity(p.opacity() * 0.9)
    p.fillRect(body, QBrush(_carbon()))                 # carbon-fibre weave
    for i, off in enumerate((0.0, 9.0)):                # two red racing stripes across the box
        path = QPainterPath()
        x0 = body.left() + body.width() * 0.62 + off
        path.moveTo(x0, body.top())
        path.lineTo(x0 + 5, body.top())
        path.lineTo(x0 + 5 - body.height() * 0.6, body.bottom())
        path.lineTo(x0 - body.height() * 0.6, body.bottom())
        path.closeSubpath()
        p.fillPath(path, _c("#d81e2a", 0.38 if i == 0 else 0.22))
    # a light sweep, like a showroom light over leather
    ph = _wave(now, 4.0, seed)
    x = body.left() - 40 + ph * (body.width() + 80)
    lg = QLinearGradient(QPointF(x - 30, 0), QPointF(x + 30, 0))
    lg.setColorAt(0, _c("#ffffff", 0))
    lg.setColorAt(0.5, _c("#ffffff", 0.07))
    lg.setColorAt(1, _c("#ffffff", 0))
    p.fillRect(body, QBrush(lg))
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#d81e2a", 0.3), 4))
    p.drawPath(shape)
    p.setPen(QPen(_c("#e8252f", 0.98), 1.6))
    p.drawPath(shape)
    pen = QPen(_c("#ff6a70", 0.55), 0.9)                # red stitching just inside the edge
    pen.setDashPattern([2.5, 2.0])
    p.setPen(pen)
    p.drawRoundedRect(body.adjusted(3.5, 3.5, -3.5, -3.5), 5, 5)


# ══════════════════════════════════════════════════════════════════════════════
# lolitadiary: strawberry-milk pink with fawn spots, her animated picture (the one strawberry is in her hands)
# ══════════════════════════════════════════════════════════════════════════════

def _under_lolita(p, shape, body_path, body, now, seed):
    g = QLinearGradient(body.topLeft(), body.bottomRight())
    g.setColorAt(0, _c("#ff8fb1", 0.84))
    g.setColorAt(1, _c("#f39a5c", 0.76))
    p.fillPath(shape, QBrush(g))
    p.save()
    p.setClipPath(body_path)
    p.setPen(Qt.PenStyle.NoPen)
    rnd = random.Random(int(seed * 7919))
    n = max(5, min(28, int(body.width() * body.height() / 700)))
    for _ in range(n):                                  # fawn spots
        x = body.left() + rnd.random() * body.width()
        y = body.top() + rnd.random() * body.height()
        r = 1.5 + rnd.random() * 1.8
        p.setBrush(_c("#fff6ee", 0.3))
        p.drawEllipse(QPointF(x, y), r, r * 0.8)
    # a soft light passing over, like milk
    ph = _wave(now, 5.0, seed)
    x = body.left() - 50 + ph * (body.width() + 100)
    lg = QLinearGradient(QPointF(x - 40, 0), QPointF(x + 40, 0))
    lg.setColorAt(0, _c("#ffffff", 0))
    lg.setColorAt(0.5, _c("#ffffff", 0.1))
    lg.setColorAt(1, _c("#ffffff", 0))
    p.fillRect(body, QBrush(lg))
    p.restore()
    pulse = 0.6 + 0.3 * math.sin(now * 2.2 + seed * 6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#ff8fb1", 0.3 * pulse), 5))
    p.drawPath(shape)
    p.setPen(QPen(_c("#ffd3df", 0.95), 1.6))
    p.drawPath(shape)


# ══════════════════════════════════════════════════════════════════════════════
# otokex: raspberry gingham with a stitched edge; it heats up with her cheeks and gets clawed when she shouts
# ══════════════════════════════════════════════════════════════════════════════

def _claw_marks(p, x: float, y: float, h: float, k: float):
    """Three claw marks *h* tall from (x, y): torn open in a flash, then healing (k 0 → 1)."""
    if not 0.0 < k < 1.0:
        return
    grow, gone = min(1.0, k / 0.08), max(0.0, (k - 0.45) / 0.55)
    p.setPen(QPen(_c("#ffd9e8", 0.75 * (1 - gone)), 1.0))
    p.setBrush(_c("#4a0620", 0.6 * (1 - gone)))
    for dx, dy, part in ((-0.32, 0.08, 0.8), (0.0, 0.0, 1.0), (0.32, 0.06, 0.78)):
        ln, w = h * part * grow, h * 0.07 * (1 - gone * 0.8)
        x0, y0 = x + dx * h, y + dy * h
        q = QPainterPath(QPointF(x0, y0))
        q.quadTo(QPointF(x0 - ln * 0.08 - w, y0 + ln * 0.5), QPointF(x0 - ln * 0.32, y0 + ln))
        q.quadTo(QPointF(x0 - ln * 0.06 + w, y0 + ln * 0.55), QPointF(x0, y0))
        p.drawPath(q)


def _under_otokex(p, shape, body_path, body, now, seed):
    step = art.otokex_step(now, seed)
    heat = art.otokex_heat(step)
    g = QLinearGradient(body.topLeft(), body.bottomRight())
    g.setColorAt(0, _c("#9a1a55", 0.78))
    g.setColorAt(1, _c("#d8347a", 0.74))
    p.fillPath(shape, QBrush(g))
    p.save()
    p.setClipPath(shape)
    r = shape.boundingRect()
    x = r.left()
    while x < r.right():                                # gingham: two soft stripes that cross
        p.fillRect(QRectF(x, r.top(), 8, r.height()), _c("#ffffff", 0.055))
        x += 16
    y = r.top()
    while y < r.bottom():
        p.fillRect(QRectF(r.left(), y, r.width(), 8), _c("#ffffff", 0.055))
        y += 16
    if heat > 0.01:                                     # boiling up from the bottom
        hg = QLinearGradient(body.bottomLeft(), QPointF(body.left(), body.bottom() - body.height() * (0.5 + heat)))
        hg.setColorAt(0, _c("#ff1230", 0.6 * heat))
        hg.setColorAt(1, _c("#ff1230", 0.0))
        p.fillRect(body, QBrush(hg))
    p.restore()
    p.save()
    p.setClipPath(body_path)
    k = (step - art.OTOKEX_SHOUT) / 36.0
    h = min(46.0, body.height() * 0.9)
    _claw_marks(p, body.left() + body.width() * 0.3, body.center().y() - h * 0.5, h, k)
    _claw_marks(p, body.left() + body.width() * 0.62, body.center().y() - h * 0.42, h * 0.85, k - 0.12)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#ff2b4a" if heat > 0.5 else "#ff5c9e", 0.2 + 0.3 * heat), 5))
    p.drawPath(shape)
    p.setPen(QPen(_c("#fff0f6", 0.97), 2.4))
    p.drawPath(shape)
    pen = QPen(_c("#e8356f", 0.95), 1.0)                # stitches
    pen.setDashPattern([4.0, 3.4])
    p.setPen(pen)
    p.drawPath(shape)


def _say_otokex(p, strip, body, now, seed, fs, rtl, sc):
    step = art.otokex_step(now, seed)
    mood = art.otokex_mood(step)
    if mood not in OTOKEX_LINES:
        return
    n = int(step)                                       # fade in and out with the mood
    a = b = n
    while a > 0 and art.otokex_mood(a - 1) == mood:
        a -= 1
    while b + 1 < len(art.OTOKEX_SEQ) and art.otokex_mood(b + 1) == mood:
        b += 1
    k = min(1.0, (step - a) / 2.0, (b + 1 - step) / 2.0)
    _bubble(p, strip, body, T(OTOKEX_LINES[mood]), k, fs, rtl, sc, "#ff5c9e", "#fff7fa", "#3a1428" if mood in ("cool", "laugh", "wave") else "#a3123f")


# ══════════════════════════════════════════════════════════════════════════════
# Miss Dawn: deep violet, a sun slowly rising behind her, a few quiet stars, a fine line of dawn light around it
# ══════════════════════════════════════════════════════════════════════════════

def _star4(x: float, y: float, r: float) -> QPainterPath:
    q = QPainterPath(QPointF(x, y - r))
    for dx, dy, ex, ey in ((1, -1, r, 0), (1, 1, 0, r), (-1, 1, -r, 0), (-1, -1, 0, -r)):
        q.quadTo(QPointF(x + dx * r * 0.13, y + dy * r * 0.13), QPointF(x + ex, y + ey))
    return q


def _under_dawn(p, shape, body_path, body, now, seed, fs, rtl):
    g = QLinearGradient(body.topLeft(), body.bottomLeft())
    g.setColorAt(0, _c("#2a1248", 0.93))
    g.setColorAt(1, _c("#4d1a62", 0.93))
    p.fillPath(shape, QBrush(g))
    rise = 0.5 - 0.5 * math.cos(2 * math.pi * _wave(now, 9.0, seed))      # 0 … 1 … 0: the light grows and rests
    r = fs * (2.5 if body.height() > fs * 4.6 else 1.95)
    sx = body.left() + fs * 2.6 if rtl else body.right() - fs * 2.6       # behind her
    p.save()
    p.setClipPath(body_path)
    # the sky: pink light spreading from the horizon behind the words
    p.save()
    p.translate(sx, body.bottom())
    w, h = body.width() * (0.72 + 0.16 * rise), body.height() * (0.84 + 0.14 * rise)
    p.scale(w / 100.0, h / 100.0)
    rg = QRadialGradient(QPointF(0, 0), 100)
    rg.setColorAt(0, _c("#ff7a9c", 0.70 + 0.14 * rise))
    rg.setColorAt(0.4, _c("#e0489a", 0.40 + 0.1 * rise))
    rg.setColorAt(1, _c("#a03aa8", 0.0))
    p.fillRect(QRectF(-400, -200, 800, 200), QBrush(rg))
    p.restore()
    # the sun, half risen
    cy = body.bottom() - r * (0.42 + 0.3 * rise)
    p.setPen(Qt.PenStyle.NoPen)
    sg = QLinearGradient(QPointF(0, cy - r), QPointF(0, cy + r))
    sg.setColorAt(0, _c("#ffd9a8", 0.95))
    sg.setColorAt(0.5, _c("#ff9a86", 0.8))
    sg.setColorAt(1, _c("#ff5fa2", 0.35))
    p.setBrush(QBrush(sg))
    p.drawEllipse(QPointF(sx, cy), r, r)
    # a few four-point stars, each in its own slow rhythm
    rnd = random.Random(int(seed * 7919))
    n = max(4, min(11, int(body.width() / 34)))
    for i in range(n):
        if i % 2:                                        # around her …
            x = sx + (1 if rtl else -1) * fs * (6.2 * rnd.random() - 2.0)
            y = body.top() + body.height() * (0.1 + 0.8 * rnd.random())
        else:                                            # … and along the edges: between Persian letters they would look like dots
            x = body.left() + body.width() * (0.03 + 0.8 * rnd.random())
            y = body.top() + 3.5 + 2 * rnd.random() if rnd.random() < 0.5 else body.bottom() - 3.5 - 2 * rnd.random()
        size, per, off = 1.6 + 2.0 * rnd.random(), 4.5 + 4.0 * rnd.random(), rnd.random()
        k = max(0.0, math.sin(2 * math.pi * (now / per + off)))
        p.setBrush(_c("#ffffff" if i % 3 else "#ffd3e6", 0.15 + 0.6 * k))
        p.drawPath(_star4(x, y, size * (0.75 + 0.35 * k)))
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c("#ff7fb4", 0.16 + 0.12 * rise), 5))
    p.drawPath(shape)
    lg = QLinearGradient(body.topRight() if rtl else body.topLeft(), body.bottomLeft() if rtl else body.bottomRight())
    lg.setColorAt(0, _c("#c79bff", 0.95))
    lg.setColorAt(0.55, _c("#ff8fc0", 0.95))
    lg.setColorAt(1, _c("#ffc9a0", 0.98))
    p.setPen(QPen(QBrush(lg), 1.5))
    p.drawPath(shape)
