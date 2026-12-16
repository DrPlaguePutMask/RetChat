"""Streamer themes: R3sTivE and hamid_scorpion.

They plug into the game-theme machinery (game_themes.py calls in here for these two `theme_fx` values), so
they get everything a game theme has: textured message boxes and name tabs, a live chat-area background,
big effects with random variants, theme rain (hot dogs for R3sTivE) and an icon (the streamer's avatar).

* ``r3stive`` – sausage world: black + red + orange/yellow fire with comic halftone dots, a thick ink outline,
  mustard zigzags, fire streaks; hot dogs stroll across the background; big effects: grill marks,
  ketchup + mustard squirt ("SOSIS!"), fire burst.
* ``scorpion`` – green energy on black: neon green outline, lightning texture, a rotating magic circle, green
  arcs and motes, a scorpion on patrol; big effects: magic circle, green lightning strike, giant scorpion sting.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from typing import Dict, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QPolygonF, QRadialGradient)

import streamer_art as art
from i18n import T

STREAMER_FX = ("r3stive", "scorpion")
# (name, theme) – app.py shows these in the "Streamer themes" row
STREAMER_THEMES = [
    ("R3sTivE", {"color_text": "#fff4e8", "color_user": "#ffd23f", "bubble_bg": "#150b09", "name_bg": "#c4161c",
                 "border_color": "#ff7a1a", "bg": "#0a0505", "bubble_alpha": 0.93, "theme_fx": "r3stive",
                 "theme_font": "", "bg_alpha": 0.8}),
    ("hamid_scorpion", {"color_text": "#e9ffe9", "color_user": "#7dff8a", "bubble_bg": "#040904", "name_bg": "#1d8f27",
                        "border_color": "#39ff6a", "bg": "#010401", "bubble_alpha": 0.93, "theme_fx": "scorpion",
                        "theme_font": "", "bg_alpha": 0.8}),
]
ICON_FILE = {"r3stive": "r3stive.png", "scorpion": "hamid_scorpion.png"}
VARIANTS = {"r3stive": ("grill", "squirt", "fire"), "scorpion": ("venom", "lightning", "sting")}
BURST_DUR = {"r3stive": 2.4, "scorpion": 1.8}
VARIANT_DUR = {"grill": 2.2, "squirt": 2.0, "fire": 1.6, "venom": 2.0, "lightning": 1.3, "sting": 1.8}
RAIN = {"r3stive": "hotdog"}
NAME_FONT = {   # family, capitalisation, letter spacing (%), weight, italic (see game_themes.NAME_FONT)
    "r3stive": ("Arial Black", None, 100.0, QFont.Weight.Black, False),
    "scorpion": ("Bahnschrift", QFont.Capitalization.AllUppercase, 110.0, QFont.Weight.Bold, False),
}
GLOW = {"r3stive": ("#ff6a00", 0.42), "scorpion": ("#39ff6a", 0.6)}
GREEN = QColor("#39ff6a")


def _rgba(c, a: float) -> QColor:
    q = QColor(c)
    q.setAlphaF(max(0.0, min(1.0, a)))
    return q


def radius(fx: str, rad: float) -> float:
    return min(rad, 8.0) if fx == "scorpion" else rad


def glow(fx: str):
    c, s = GLOW[fx]
    return QColor(c), s


# ── texture tiles ─────────────────────────────────────────────────────────────
def _r_body(p, w, h):                         # comic halftone dots
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 106, 0, 40))
    for x, y in ((3, 3), (9, 9)):
        p.drawEllipse(QPointF(x, y), 1.15, 1.15)


def _r_tab(p, w, h):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 60))
    for x, y in ((2, 2), (6, 6)):
        p.drawEllipse(QPointF(x, y), 0.95, 0.95)


def _s_body(p, w, h):                         # faint energy cracks + specks
    rng = random.Random(7)
    for _ in range(5):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        path = QPainterPath(QPointF(x, y))
        for _ in range(rng.randint(3, 6)):
            x += rng.uniform(-14, 14)
            y += rng.uniform(4, 14)
            path.lineTo(x, y)
        p.setPen(QPen(QColor(57, 255, 106, 26), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    for _ in range(26):
        p.setBrush(QColor(125, 255, 138, rng.randint(10, 30)))
        p.drawEllipse(QPointF(rng.uniform(0, w), rng.uniform(0, h)), 0.7, 0.7)


def _s_tab(p, w, h):                          # lightning streaks across the green tab
    rng = random.Random(11)
    for i in range(4):
        x, y = rng.uniform(-10, w), rng.uniform(0, h)
        path = QPainterPath(QPointF(x, y))
        for _ in range(6):
            x += rng.uniform(6, 14)
            y += rng.uniform(-6, 6)
            path.lineTo(x, y)
        p.setPen(QPen(QColor(0, 0, 0, 55) if i % 2 else QColor(210, 255, 200, 60), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)


TILES = {("r3stive", "body"): (12, 12, _r_body), ("r3stive", "tab"): (8, 8, _r_tab),
         ("scorpion", "body"): (120, 120, _s_body), ("scorpion", "tab"): (90, 30, _s_tab)}


# ── message box details ───────────────────────────────────────────────────────
def paint_bubble(p: QPainter, fx: str, st, shape: QPainterPath, tab_path: QPainterPath, body_path: QPainterPath,
                 tab: QRectF, body: QRectF, rtl: bool, tex: float):
    border = QColor(st.border_color)
    bw = float(st.border_width)
    if fx == "r3stive":
        p.save()
        p.setClipPath(body_path)
        # fire streaks in the far top corner (like the flames in his avatar)
        x0 = body.left() + 4 if rtl else body.right() - 4
        sg = -1 if rtl else 1
        for i, (ln, wd, off) in enumerate(((46, 6, 0), (34, 4, 9), (26, 3, 17))):
            path = QPainterPath()
            bx, by = x0 - sg * off, body.top() + 1
            path.moveTo(bx, by)
            path.lineTo(bx - sg * ln * 0.75, by + ln * 0.5)
            path.lineTo(bx - sg * (ln * 0.75 - wd), by + ln * 0.5 - wd * 0.4)
            path.closeSubpath()
            g = QLinearGradient(QPointF(bx, by), QPointF(bx - sg * ln * 0.75, by + ln * 0.5))
            g.setColorAt(0, _rgba("#ffe066", 0.75 * tex))
            g.setColorAt(0.6, _rgba("#ff7a1a", 0.55 * tex))
            g.setColorAt(1, _rgba("#c4161c", 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawPath(path)
        # warm glow rising from the bottom
        g = QLinearGradient(QPointF(0, body.bottom()), QPointF(0, body.top()))
        g.setColorAt(0, _rgba("#c4161c", 0.22 * tex))
        g.setColorAt(1, _rgba("#c4161c", 0.0))
        p.fillRect(body, QBrush(g))
        p.restore()
        # mustard zigzag along the bottom of the name tab
        p.save()
        p.setClipPath(tab_path)
        zz = QPainterPath()
        y = tab.bottom() - 4
        x = tab.left() + 5
        zz.moveTo(x, y)
        i = 0
        while x < tab.right() - 5:
            x += 4
            i += 1
            zz.lineTo(x, y - (2.2 if i % 2 else 0))
        p.setPen(QPen(_rgba("#ffd23f", 0.85), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(zz)
        p.restore()
        # comic ink outline + orange line inside it
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 235), max(3.0, bw + 2), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(shape)
        p.setPen(QPen(_rgba(border, 0.98), max(1.3, bw), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(shape)
    else:                                              # scorpion
        p.save()
        p.setClipPath(tab_path)
        g = QLinearGradient(QPointF(0, tab.top()), QPointF(0, tab.bottom()))
        g.setColorAt(0, _rgba("#b6ff9a", 0.30 * tex))
        g.setColorAt(1, _rgba("#000000", 0.25 * tex))
        p.fillRect(tab, QBrush(g))
        p.restore()
        p.save()
        p.setClipPath(body_path)
        rg = QRadialGradient(QPointF(body.center().x(), body.bottom() + body.height() * 0.3), body.width() * 0.6)
        rg.setColorAt(0, _rgba("#39ff6a", 0.16 * tex))
        rg.setColorAt(1, _rgba("#39ff6a", 0.0))
        p.fillRect(body, QBrush(rg))
        # a scorpion watermark in the far bottom corner
        sx = body.left() + 18 if rtl else body.right() - 18
        if body.height() > 20 and body.width() > 80:
            art.draw_scorpion(p, sx, body.bottom() - 4, 5.0, 1 if rtl else -1, 0.0, 0.0,
                              QColor(57, 255, 106, 40), QColor(57, 255, 106, 60))
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_rgba("#0a2a10", 0.9), max(3.0, bw + 2)))
        p.drawPath(shape)
        p.setPen(QPen(_rgba(border, 0.98), max(1.5, bw), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(shape)
        p.setPen(QPen(_rgba("#d9ffcc", 0.9), 1.5))      # techy corner brackets
        L = min(9.0, body.height() * 0.3)
        for (x, y, dx, dy) in ((body.left() + 3, body.bottom() - 3, 1, -1), (body.right() - 3, body.bottom() - 3, -1, -1)):
            p.drawLine(QPointF(x, y), QPointF(x + dx * L, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy * L))


# ── icons ─────────────────────────────────────────────────────────────────────
_icons: Dict[tuple, QPixmap] = {}


def icon(fx: str, size: int = 24) -> Optional[QPixmap]:
    """The streamer's avatar as a round theme-button icon."""
    key = (fx, size)
    if key in _icons:
        return _icons[key]
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    src = QPixmap(str(base / "logo" / ICON_FILE.get(fx, "")))
    if src.isNull():
        return None
    dpr = 2.0
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    c = QPainterPath()
    c.addEllipse(QRectF(0.5, 0.5, size - 1, size - 1))
    p.setClipPath(c)
    p.drawPixmap(QRectF(0, 0, size, size), src, QRectF(src.rect()))
    p.setClipping(False)
    p.setPen(QPen(QColor("#ff7a1a" if fx == "r3stive" else "#39ff6a"), 1.3))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QRectF(0.8, 0.8, size - 1.6, size - 1.6))
    p.end()
    _icons[key] = pm
    return pm


def rain_draw(kind: str, p: QPainter, w: float, h: float):
    if kind == "hotdog":
        po = art.hotdog_pose(0.0, 0.0, -1, "float", 0.5)
        po["hop"] = 0.0
        art.in_box(p, w / 2, h - 1, h / 130.0, False, lambda: art.draw_hotdog(p, po, 0.0, shadow=False))


# ══════════════════════════════════════════════════════════════════════════════
# Chat-area backgrounds
# ══════════════════════════════════════════════════════════════════════════════

def make_bg(p: QPainter, fx: str, w: int, h: int, st):
    """The still part of the background (cached by game_themes)."""
    rng = random.Random(5 if fx == "r3stive" else 9)
    if fx == "r3stive":
        g = QRadialGradient(QPointF(w * 0.2, h * 1.05), max(w, h) * 0.9)
        g.setColorAt(0, QColor(196, 22, 28, 120))
        g.setColorAt(0.5, QColor(120, 10, 10, 50))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(QRectF(0, 0, w, h), QBrush(g))
        p.setPen(Qt.PenStyle.NoPen)                     # halftone dots, bigger toward the bottom-left
        step = 11
        for yy in range(0, h + step, step):
            for xx in range(0, w + step, step):
                ox = step / 2 if (yy // step) % 2 else 0
                d = math.hypot((xx + ox) / max(1, w), 1 - yy / max(1, h))
                r = max(0.0, 3.4 * (1 - d * 1.15))
                if r > 0.3:
                    p.setBrush(QColor(255, 90, 20, 46))
                    p.drawEllipse(QPointF(xx + ox, yy), r, r)
        for i in range(5):                              # still fire streaks from the top right
            x0 = w * (0.55 + 0.1 * i) + rng.uniform(-20, 20)
            ln = h * rng.uniform(0.25, 0.45)
            path = QPainterPath()
            path.moveTo(x0, -5)
            path.lineTo(x0 - ln * 0.55, ln)
            path.lineTo(x0 - ln * 0.55 + rng.uniform(5, 10), ln - 6)
            path.closeSubpath()
            gg = QLinearGradient(QPointF(x0, 0), QPointF(x0 - ln * 0.55, ln))
            gg.setColorAt(0, QColor(255, 224, 102, 70))
            gg.setColorAt(0.5, QColor(255, 122, 26, 50))
            gg.setColorAt(1, QColor(196, 22, 28, 0))
            p.setBrush(QBrush(gg))
            p.drawPath(path)
    else:
        g = QRadialGradient(QPointF(w * 0.5, h * 0.95), max(w, h) * 0.85)
        g.setColorAt(0, QColor(20, 120, 30, 90))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(QRectF(0, 0, w, h), QBrush(g))
        for _ in range(int(w * h / 9000) + 4):          # cracks of energy
            x, y = rng.uniform(0, w), rng.uniform(0, h)
            path = QPainterPath(QPointF(x, y))
            for _ in range(rng.randint(4, 8)):
                x += rng.uniform(-22, 22)
                y += rng.uniform(6, 20)
                path.lineTo(x, y)
            p.setPen(QPen(QColor(57, 255, 106, rng.randint(14, 30)), 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)


def paint_bg(p: QPainter, fx: str, now: float, st, op: float, dt: float, w: int, h: int, s: dict):
    """The moving part of the background."""
    t = now - s["t0"]
    if fx == "r3stive":
        p.save()
        for i in range(4):                              # flickering fire streaks sweeping down from the top
            ph = ((t * 0.35 + i * 0.27) % 1.0)
            x0 = w * (0.3 + 0.18 * i) + 30 * math.sin(t * 0.7 + i)
            ln = h * (0.25 + 0.15 * math.sin(t * 1.3 + i * 2))
            a = 0.18 * op * math.sin(math.pi * ph)
            path = QPainterPath()
            path.moveTo(x0, -5)
            path.lineTo(x0 - ln * 0.55, ln)
            path.lineTo(x0 - ln * 0.55 + 7, ln - 5)
            path.closeSubpath()
            gg = QLinearGradient(QPointF(x0, 0), QPointF(x0 - ln * 0.55, ln))
            gg.setColorAt(0, _rgba("#ffe066", a * 2))
            gg.setColorAt(1, _rgba("#ff3a00", 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(gg))
            p.drawPath(path)
        rnd = random.Random(3)                          # embers rising
        for i in range(18):
            sp = rnd.uniform(20, 45)
            x = rnd.uniform(0, w) + 10 * math.sin(t * 1.5 + i)
            y = h - ((t * sp + rnd.uniform(0, h)) % (h + 20))
            p.setBrush(_rgba("#ffb43a" if i % 3 else "#ff4a1a", 0.5 * op))
            p.drawEllipse(QPointF(x, y), 1.4, 1.4)
        # a hot dog strolls along the bottom every ~10 s (left→right, then right→left)
        period = 10.0
        k = (t % period) / 7.0
        if k < 1.0:
            lap = int(t // period) % 2
            hh = max(30.0, min(64.0, h * 0.13))
            x = -hh + k * (w + 2 * hh)
            if lap:
                x = w - x
            p.setOpacity(p.opacity() * 0.85 * op)
            art.hotdog_sprite(p, x, h - 3, hh, now, 0.1, "walk", 0.0, -1 if lap else 1)
        p.restore()
    else:
        p.save()
        rnd = random.Random(4)                          # motes rising
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(22):
            sp = rnd.uniform(14, 34)
            x = rnd.uniform(0, w) + 8 * math.sin(t * 1.2 + i)
            y = h - ((t * sp + rnd.uniform(0, h)) % (h + 20))
            p.setBrush(_rgba("#7dff8a", 0.45 * op))
            p.drawEllipse(QPointF(x, y), 1.2, 1.2)
        ph = t % 3.1                                    # a green arc flickers down now and then
        if ph < 0.28 and (ph < 0.08 or 0.14 < ph < 0.22):
            rr = random.Random(int(t / 3.1))
            x0 = rr.uniform(w * 0.1, w * 0.9)
            art.lightning(p, x0, 0, x0 + rr.uniform(-80, 80), rr.uniform(h * 0.3, h * 0.7), rr, GREEN, 1.4, 12, 0.5 * op)
        period = 13.0                                   # the scorpion crosses the bottom now and then
        k = (t % period) / 8.0
        if k < 1.0:
            lap = int(t // period) % 2
            x = -30 + k * (w + 60)
            if lap:
                x = w - x
            strike = max(0.0, math.sin((k * 8 % 1.0) * math.pi)) if 0.45 < k < 0.58 else 0.0
            art.draw_scorpion(p, x, h - 4, max(8.0, min(14.0, h * 0.03)), -1 if lap else 1, now, strike,
                              QColor("#0d140d"), QColor(57, 255, 106, int(200 * op)))
        p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# Big effects
# ══════════════════════════════════════════════════════════════════════════════

def burst_init(b: dict, w: float, h: float):
    rnd = random.uniform
    v = b["v"]
    b["dur"] = VARIANT_DUR.get(v, b.get("dur", 1.8))
    if v == "grill":
        b["bw"] = rnd(150, 230)
        b["steam"] = [(rnd(-1, 1), rnd(0, 0.6), rnd(0, 6.28)) for _ in range(9)]
    elif v == "squirt":
        b["label"] = T("SOSIS!")
        b["drops"] = [(rnd(-1, 1), rnd(0, 1), rnd(3, 6)) for _ in range(24)]
    elif v == "fire":
        b["streaks"] = [(rnd(0, 6.283), rnd(120, 300), rnd(10, 20), rnd(0, 0.15)) for _ in range(16)]
        b["embers"] = [(rnd(0, 6.283), rnd(80, 260), rnd(1.5, 3.5)) for _ in range(30)]
    elif v == "venom":
        b["drops"] = [(rnd(-0.5, 0.5), rnd(0, 0.9), rnd(3, 6)) for _ in range(12)]
    elif v == "lightning":
        b["seed"] = random.randint(0, 99999)
        b["xs"] = [b["x"] + rnd(-120, 120) for _ in range(3)]
    elif v == "sting":
        b["side"] = random.choice((-1, 1))


def _ring(p, x, y, r, col, a, wdt=3.0):
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_rgba(col, a), wdt))
    p.drawEllipse(QPointF(x, y), r, r)


def burst_paint(p: QPainter, b: dict, t: float, k: float, w: float, h: float):
    x, y, v = b["x"], b["y"], b["v"]
    if v == "grill":                                   # grill marks sear across the message, steam rises
        bw = b["bw"]
        fade = 1.0 if t < b["dur"] - 0.5 else max(0.0, (b["dur"] - t) / 0.5)
        for i in range(5):
            u = max(0.0, min(1.0, (t - i * 0.08) / 0.25))
            if u <= 0:
                continue
            cx = x - bw / 2 + bw * (i + 0.5) / 5
            hot = max(0.0, 1 - t / 0.9)
            for wd, col, al in ((9, "#ff7a1a", 0.35 * hot), (5, "#1a0a04", 0.85)):
                p.setPen(QPen(_rgba(col, al * fade), wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(cx - 12 * u, y - 16 * u), QPointF(cx + 12 * u, y + 16 * u))
        p.setPen(Qt.PenStyle.NoPen)
        for dx, delay, ph in b["steam"]:                # sizzling steam puffs going up
            lt = t - 0.2 - delay
            if lt <= 0:
                continue
            kk = min(1.0, lt / 1.2)
            sx = x + dx * bw * 0.5 + math.sin(lt * 4 + ph) * 8
            sy = y - 10 - 70 * kk
            r = 5 + 10 * kk
            g = QRadialGradient(QPointF(sx, sy), r)
            g.setColorAt(0, _rgba("#f2e8dc", 0.45 * (1 - kk) * fade))
            g.setColorAt(1, _rgba("#f2e8dc", 0.0))
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(sx, sy), r, r)
    elif v == "squirt":                                # ketchup + mustard zigzags squirt across the message
        for j, (col, off) in enumerate((("#d9261c", -10), ("#ffd23f", 8))):
            u = max(0.0, min(1.0, (t - j * 0.12) / 0.6))
            if u <= 0:
                continue
            span = min(w * 0.8, 420)
            x0 = x - span / 2
            path = QPainterPath(QPointF(x0, y + off))
            n = 14
            for i in range(1, int(n * u) + 1):
                path.lineTo(x0 + span * i / n, y + off + (9 if i % 2 else -9))
            a = 1.0 if t < b["dur"] - 0.5 else max(0.0, (b["dur"] - t) / 0.5)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(_rgba("#000000", 0.5 * a), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)
            p.setPen(QPen(_rgba(col, a), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)
        if t > 0.5:                                    # drips + the word
            tt = t - 0.5
            p.setPen(Qt.PenStyle.NoPen)
            for dx_, s0, r in b["drops"]:
                p.setBrush(_rgba("#d9261c" if s0 > 0.5 else "#ffd23f", max(0.0, 1 - tt / 1.4)))
                p.drawEllipse(QPointF(x + dx_ * 200, y + 12 + tt * tt * 260 * (0.5 + s0)), r, r * 1.3)
            sc = min(1.0, tt / 0.25)
            f = QFont("Arial Black")
            f.setPixelSize(int(38 * (0.6 + 0.4 * sc)))
            p.setFont(f)
            ly = max(46.0, y - 56) if y > 100 else y + 60
            txt = b.get("label", "SOSIS!")
            a = max(0.0, min(1.0, (b["dur"] - t) / 0.4))
            r = QRectF(x - 200, ly - 30, 400, 60)
            path = QPainterPath()
            path.addText(r.center().x() - p.fontMetrics().horizontalAdvance(txt) / 2, r.center().y() + 13, f, txt)
            p.setPen(QPen(_rgba("#000000", a), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            g = QLinearGradient(QPointF(0, ly - 20), QPointF(0, ly + 16))
            g.setColorAt(0, _rgba("#ffe066", a))
            g.setColorAt(1, _rgba("#ff5a1a", a))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawPath(path)
    elif v == "fire":                                  # fire streaks burst out + halftone shockwave
        for a0, ln, wd, t0 in b["streaks"]:
            u = max(0.0, min(1.0, (t - t0) / 0.5))
            if u <= 0:
                continue
            fade = 1.0 if t < 0.9 else max(0.0, 1 - (t - 0.9) / 0.6)
            r0, r1 = 14 + ln * 0.25 * u, 14 + ln * u
            ca, sa = math.cos(a0), math.sin(a0)
            path = QPainterPath()
            path.moveTo(x + ca * r0 - sa * wd / 2, y + sa * r0 + ca * wd / 2)
            path.lineTo(x + ca * r1, y + sa * r1)
            path.lineTo(x + ca * r0 + sa * wd / 2, y + sa * r0 - ca * wd / 2)
            path.closeSubpath()
            g = QLinearGradient(QPointF(x + ca * r0, y + sa * r0), QPointF(x + ca * r1, y + sa * r1))
            g.setColorAt(0, _rgba("#fff3a0", fade))
            g.setColorAt(0.5, _rgba("#ff8a1a", fade))
            g.setColorAt(1, _rgba("#c4161c", 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawPath(path)
        if t < 0.8:                                    # halftone ring
            rr = 20 + t * 320
            a = 0.8 * (1 - t / 0.8)
            p.setBrush(_rgba("#ff5a1a", a))
            for i in range(48):
                tt = i * math.pi / 24
                p.drawEllipse(QPointF(x + rr * math.cos(tt), y + rr * math.sin(tt)), 3.2, 3.2)
        for a0, sp, r in b["embers"]:
            d = sp * min(1.0, t / 1.2)
            p.setBrush(_rgba("#ffb43a", max(0.0, 1 - t / b["dur"])))
            p.drawEllipse(QPointF(x + math.cos(a0) * d, y + math.sin(a0) * d - t * 40), r, r)
    elif v == "venom":                                 # green venom drips off the message and splashes below
        if t < 0.3:
            p.fillRect(QRectF(0, 0, w, h), _rgba("#39ff6a", 0.12 * (1 - t / 0.3)))
        fade = 1.0 if t < b["dur"] - 0.4 else max(0.0, (b["dur"] - t) / 0.4)
        p.setPen(Qt.PenStyle.NoPen)
        for dx, delay, r in b["drops"]:
            lt = t - delay
            if lt <= 0:
                continue
            px = x + dx * 200
            stretch = min(1.0, lt / 0.35)                   # the drop grows from the edge, then falls
            py = y + 14 + (0 if lt < 0.35 else 260 * (lt - 0.35) ** 2)
            path = QPainterPath(QPointF(px, py - r * 2.2 * stretch))
            path.cubicTo(px + r, py - r * 0.4, px + r, py + r, px, py + r)
            path.cubicTo(px - r, py + r, px - r, py - r * 0.4, px, py - r * 2.2 * stretch)
            g = QRadialGradient(QPointF(px - r * 0.3, py), r * 1.6)
            g.setColorAt(0, _rgba("#c8ff9a", 0.95 * fade))
            g.setColorAt(1, _rgba("#1d8f27", 0.85 * fade))
            p.setBrush(QBrush(g))
            p.drawPath(path)
    elif v == "lightning":                             # green bolts strike the message
        rnd = random.Random(b["seed"] + int(t * 20))
        f = 1.0 if t < 0.12 or 0.2 < t < 0.36 or 0.5 < t < 0.6 else 0.25
        a = f * max(0.0, 1 - t / b["dur"])
        if t < 0.6:
            p.fillRect(QRectF(0, 0, w, h), _rgba("#39ff6a", 0.12 * a))
        for i, sx in enumerate(b["xs"]):
            if t < i * 0.1:
                continue
            art.lightning(p, sx, 0, x + (i - 1) * 12, y, rnd, GREEN, 2.6 - i * 0.5, 22, a)
    elif v == "sting":                                 # a giant scorpion tail swings down and stings the message
        side = b["side"]
        ax, ay = (w + 30) if side > 0 else -30, -30
        if t < 0.55:
            u = 1 - (1 - t / 0.55) ** 3
        elif t < 0.95:
            u = 1.0
        else:
            u = max(0.0, 1 - (t - 0.95) / 0.7)
        tx, ty = ax + (x - ax) * u, ay + (y - 22 - ay) * u
        segs = 9
        pts = []
        for i in range(segs + 1):                      # a curling chain from the corner to the tip
            s = i / segs
            bend = math.sin(s * math.pi) * 90 * (1 - 0.5 * u)
            px = ax + (tx - ax) * s - side * bend * 0.4
            py = ay + (ty - ay) * s - bend * 0.3
            pts.append(QPointF(px, py))
        for i, pt in enumerate(pts):
            r = 17 - i * 1.0
            g = QRadialGradient(QPointF(pt.x() - r * 0.3, pt.y() - r * 0.3), r * 1.3)
            g.setColorAt(0, QColor("#2f7a3a"))
            g.setColorAt(1, QColor("#08120a"))
            p.setPen(QPen(GREEN, 2.2))
            p.setBrush(QBrush(g))
            p.drawEllipse(pt, r, r * 0.86)
        tip = pts[-1]
        prev = pts[-2]
        ang = math.atan2(tip.y() - prev.y(), tip.x() - prev.x())
        st_ = QPainterPath()
        st_.moveTo(tip.x() + 30 * math.cos(ang), tip.y() + 30 * math.sin(ang))
        st_.lineTo(tip.x() + 9 * math.cos(ang + 1.6), tip.y() + 9 * math.sin(ang + 1.6))
        st_.lineTo(tip.x() + 9 * math.cos(ang - 1.6), tip.y() + 9 * math.sin(ang - 1.6))
        st_.closeSubpath()
        p.setPen(QPen(QColor("#0d140d"), 1.5))
        p.setBrush(QColor("#b6ff9a"))
        p.drawPath(st_)
        if 0.5 < t < 0.7:                              # the hit: a green flash
            p.fillRect(QRectF(0, 0, w, h), _rgba("#39ff6a", 0.22 * (1 - (t - 0.5) / 0.2)))
