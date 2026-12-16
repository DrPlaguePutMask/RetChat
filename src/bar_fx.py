"""Trigger bar animations in the theme's style: a short one each time a bar moves forward ("progress") and a bigger
one when it fills up and the trigger fires ("complete").

An effect is a named recipe of small steps; every theme uses its own recipe (bar_look.BARS["complete"]), packs pick one
by name with ``theme.bars.complete`` (+ ``complete_image`` for their own particle picture).  The same steps run on the
OBS page (obs_bars.py).

Steps: ``flash`` ``sweep`` ``parts`` (particles) ``bolt`` ``scan`` ``text`` ``glitch`` ``scramble`` (label decodes)
``shake`` ``roll`` (an emoji rolls along the bar) ``beacon`` (a blinking light) ``drop`` (an emoji drops onto the bar)
``slash`` ``flicker`` ``edge`` (a light on the fill's front edge).
Colours: a colour, or "$f1" "$f2" (the bar's fill), "$ink" (marks on the fill), "$glow", "$border", "palette".
"""

from __future__ import annotations

import math
import random
from typing import Dict, List, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF

DUR = {"complete": 2.0, "progress": 0.7}


def P(shape, n, frm, d, color, size, speed=40.0, gravity=0.0, **kw):
    return dict(t="parts", shape=shape, n=n, frm=frm, dir=d, color=color, size=size, speed=speed, gravity=gravity, **kw)


EFFECTS: Dict[str, dict] = {
    # effect themes
    "decode": {"complete": [{"t": "scramble"}, {"t": "scan", "color": "$f2", "n": 3},
                            P("glyph", 14, "bar", "down", "#d8ffd8", 9, 35, chars="01ｱｲｳｴｵｶ")],
               "progress": [P("glyph", 3, "edge", "down", "#d8ffd8", 8, 30, chars="01")]},
    "zap": {"complete": [{"t": "bolt", "color": "#ffffff"}, {"t": "flash", "color": "#c8f4ff", "a": 0.45},
                         P("shard", 10, "end", "out", "#bfefff", 4, 160)],
            "progress": [P("shard", 4, "edge", "out", "#e8fbff", 3, 110), {"t": "edge", "color": "#ffffff"}]},
    "ignite": {"complete": [P("flame", 18, "top", "up", "#ffb347", 7, 60), {"t": "flash", "color": "#ff6a00", "a": 0.35},
                            {"t": "sweep", "color": "#ffe27a"}],
               "progress": [P("flame", 3, "edge", "up", "#ffcf5a", 6, 45)]},
    "melt": {"complete": [P("drop", 10, "bottom", "down", "#ff5a1a", 5, 20, 260), {"t": "sweep", "color": "#ffd27a", "a": 0.5}],
             "progress": [P("drop", 2, "edge", "down", "#ff7a2a", 4, 10, 220)]},
    "shimmer": {"complete": [{"t": "sweep", "color": "rainbow"}, {"t": "sweep", "color": "rainbow", "start": 0.35},
                             P("sparkle", 8, "bar", "up", "#d8fff0", 5, 25)],
                "progress": [P("sparkle", 3, "edge", "up", "#e0fff6", 4, 20)]},
    "glitch": {"complete": [{"t": "glitch"}, {"t": "shake"}, {"t": "text", "text": "SYNCED", "color": "#05d9e8", "start": 0.4}],
               "progress": [P("square", 4, "edge", "out", "palette", 3, 90)]},
    "retro": {"complete": [{"t": "scan", "color": "#ff7edb", "n": 5, "up": True}, {"t": "sweep", "color": "#36f9f6"}],
              "progress": [{"t": "edge", "color": "#ff7edb"}]},
    "bubble": {"complete": [P("bubble", 14, "top", "up", "#e8ff8a", 5, 40), {"t": "flash", "color": "#b6ff00", "a": 0.25}],
               "progress": [P("bubble", 3, "edge", "up", "#e8ff8a", 3.5, 30)]},
    "flicker": {"complete": [{"t": "flicker"}, {"t": "flash", "color": "$glow", "a": 0.4, "start": 0.5}],
                "progress": [{"t": "edge", "color": "$glow"}]},
    # game themes
    "goal": {"complete": [{"t": "roll", "char": "⚽"}, {"t": "text", "text": "GOAL!", "color": "#ffffff", "start": 0.55},
                          {"t": "shake", "start": 0.55}],
             "progress": [P("dot", 4, "edge", "up", "#ffffff", 2, 30, 60)]},
    "spike": {"complete": [{"t": "flash", "color": "#ffffff", "a": 0.5}, {"t": "sweep", "color": "#ffffff", "w": 0.35},
                           P("shard", 12, "end", "out", "#ff4655", 5, 170)],
              "progress": [P("shard", 3, "edge", "out", "#ff4655", 3.5, 100)]},
    "plant": {"complete": [{"t": "beacon", "color": "#ff2a2a"}, {"t": "flash", "color": "#ffd27a", "a": 0.4, "start": 0.7},
                           {"t": "text", "text": "DEFUSED", "color": "#de9b35", "start": 0.72}],
              "progress": [P("square", 2, "edge", "up", "#e8c070", 2.5, 60, 300)]},
    "shield": {"complete": [P("hex", 10, "bar", "up", "#7fd8ff", 5, 35), {"t": "sweep", "color": "#ffffff"},
                            {"t": "text", "text": "+50", "color": "#38c8ff", "start": 0.3}],
               "progress": [P("hex", 2, "edge", "up", "#a8e6ff", 4, 30)]},
    "airdrop": {"complete": [{"t": "drop", "char": "📦"}, P("dot", 8, "end", "up", "#d8cfb0", 4, 25, start=0.45)],
                "progress": [P("dot", 3, "edge", "up", "#d8cfb0", 3, 20)]},
    "levelup": {"complete": [P("streak", 10, "bar", "up", "#ffd27a", 7, 70), {"t": "text", "text": "+1", "color": "#ffd27a"},
                             P("sparkle", 6, "end", "out", "#fff0b0", 5, 60)],
                "progress": [P("sparkle", 2, "edge", "up", "#ffd27a", 4, 25)]},
    "wanted": {"complete": [{"t": "text", "text": "★★★★★", "color": "#ffffff", "stagger": True},
                            {"t": "sweep", "color": "#ff5fa2"}],
               "progress": [P("star", 1, "edge", "up", "#ff9ac8", 5, 25)]},
    "xp": {"complete": [P("square", 12, "above", "in", "#a8ff3a", 3.5, 0), {"t": "text", "text": "LEVEL UP", "color": "#80ff20",
                                                                             "start": 0.5}],
           "progress": [P("square", 4, "edge", "up", "#a8ff3a", 2.5, 40, 120)]},
    # streamer themes
    "sizzle": {"complete": [P("puff", 10, "top", "up", "#ffffff", 6, 22), {"t": "sweep", "color": "#ffd23f"},
                            {"t": "flash", "color": "#ff7a1a", "a": 0.3}],
               "progress": [P("dot", 4, "edge", "up", "#ffb347", 2, 60, 200)]},
    "venom": {"complete": [P("drop", 10, "top", "down", "#39ff6a", 5, 30, 200), {"t": "shake"},
                           {"t": "flash", "color": "#39ff6a", "a": 0.3}],
              "progress": [P("drop", 2, "edge", "down", "#7dff8a", 3.5, 10, 160)]},
    # colour themes
    "liquid": {"complete": [{"t": "sweep", "color": "#ffffff", "w": 0.4, "a": 0.7}, {"t": "sweep", "color": "rainbow", "start": 0.25,
                                                                                    "w": 0.3, "a": 0.4},
                            P("drop", 7, "end", "out", "#ffffff", 4, 90, 180), P("drop", 6, "bottom", "down", "$f2", 4, 12, 160)],
               "progress": [{"t": "edge", "color": "#ffffff"}, P("drop", 1, "edge", "up", "#ffffff", 3, 45, 190)]},
    "shine": {"complete": [{"t": "sweep", "color": "#ffffff", "w": 0.25}, {"t": "flash", "color": "$glow", "a": 0.3}],
              "progress": [{"t": "edge", "color": "#ffffff"}]},
    "sparkle": {"complete": [P("sparkle", 10, "bar", "out", "#ffffff", 5, 50), {"t": "sweep", "color": "$f2"}],
                "progress": [P("sparkle", 2, "edge", "up", "#ffffff", 3.5, 25)]},
    "confetti": {"complete": [P("square", 16, "top", "up", "palette", 3.5, 70, 160)],
                 "progress": [P("square", 3, "edge", "up", "palette", 2.5, 50, 140)]},
    "petals": {"complete": [P("petal", 10, "top", "up", "$f2", 5, 35, 30)],
               "progress": [P("petal", 2, "edge", "up", "$f2", 4, 25)]},
    "splash": {"complete": [P("drop", 12, "top", "up", "#bff4ff", 4, 90, 260), {"t": "sweep", "color": "$f2"}],
               "progress": [P("drop", 2, "edge", "up", "#bff4ff", 3, 60, 240)]},
    # pack recipes (packs may also pick any of the above)
    "ink": {"complete": [P("image", 10, "bar", "out", "#1a120c", 8, 60, 120), {"t": "flash", "color": "#c98e3c", "a": 0.3}],
            "progress": [P("drop", 2, "edge", "down", "#c98e3c", 3.5, 10, 200)]},
    "drizzle": {"complete": [P("streak", 14, "above", "down", "#9fd0dc", 8, 160), {"t": "sweep", "color": "#f2b36b", "w": 0.3}],
                "progress": [P("streak", 2, "edge", "down", "#9fd0dc", 6, 120)]},
    "slash": {"complete": [{"t": "slash", "color": "#ffffff"}, {"t": "shake", "start": 0.1},
                           P("image", 8, "bar", "out", "#ffb347", 7, 80)],
              "progress": [P("petal", 2, "edge", "up", "#ffb3a0", 4, 25)]},
    "jelly": {"complete": [P("image", 6, "top", "up", "#ff8ae0", 9, 30), {"t": "sweep", "color": "#5fd8ff", "w": 0.4}],
              "progress": [P("bubble", 2, "edge", "up", "#bff4ff", 3, 25)]},
    "loaded": {"complete": [{"t": "scan", "color": "$f2", "n": 4}, P("image", 7, "end", "out", "#ff8be0", 7, 140, 220),
                            P("square", 10, "top", "up", "palette", 3, 60, 150), {"t": "text", "text": "LOADED!", "color": "#ffffff", "start": 0.3}],
               "progress": [P("square", 4, "edge", "out", "palette", 2.5, 70, 60), {"t": "edge", "color": "#ffffff"}]},
    "gleam": {"complete": [{"t": "sweep", "color": "#fff0dd", "w": 0.16, "a": 0.85}, {"t": "sweep", "color": "#ffd2bd", "w": 0.3, "a": 0.4, "start": 0.3},
                           P("sparkle", 7, "bar", "up", "#ffe9d2", 6, 20), P("petal", 6, "top", "up", "#e23a5c", 5, 34, 40)],
              "progress": [{"t": "edge", "color": "#ffe9d2"}, P("sparkle", 1, "edge", "up", "#ffe9d2", 5, 18)]},
    "squirt": {"complete": [P("image", 8, "end", "out", "#ff3b2a", 8, 150, 300), P("drop", 8, "end", "out", "#ffd23f", 4, 140, 300),
                            {"t": "shake", "start": 0.05}],
               "progress": [P("drop", 2, "edge", "up", "#ffd23f", 3, 50, 260)]},
}
NAMES = tuple(EFFECTS)


def _ease_back(k):
    k = max(0.0, min(1.0, k))
    c = 1.7
    return 1 + (c + 1) * (k - 1) ** 3 + c * (k - 1) ** 2


# ── colours ──
def color(tok: str, ctx: dict, i: int = 0) -> QColor:
    import pack_render as pr
    if tok == "palette":
        pal = ctx["palette"]
        return pr._c(pal[i % len(pal)])
    if tok == "rainbow":
        return QColor.fromHsvF((i * 0.13) % 1.0, 0.6, 1.0)
    return pr._c(ctx.get(tok[1:], "#ffffff") if tok.startswith("$") else tok)


def ctx_for(s: dict, index: int) -> dict:
    import bar_look as bl
    f1, f2 = bl.colors(s, index)
    return {"f1": f1, "f2": f2, "ink": bl.ink_on(bl._mix(f1, f2, 0.5)), "glow": bl.glow_color(s).name(),
            "border": s.get("border") or "#ffffff", "palette": s["palette"], "lab": bl.fill_label(s, index)}


def steps(s: dict, which: str) -> List[dict]:
    return (EFFECTS.get(s.get("complete") or "shine") or EFFECTS["shine"]).get(which, [])


# ── label + shake (asked by the bar before it paints) ──
GLYPHS = "01ｱｲｳｴｵｶｷｸ#$%&"


def label(text: str, s: dict, which: str, t: float, seed: int) -> str:
    """The bar's label during the animation (the matrix one decodes)."""
    if which == "complete" and any(st["t"] == "scramble" for st in steps(s, which)) and t < 0.55 and text:
        rnd = random.Random(seed + int(t * 30))
        keep = int(len(text) * max(0.0, (t - 0.1) / 0.45))
        return "".join(ch if (k < keep or ch == " ") else rnd.choice(GLYPHS) for k, ch in enumerate(text))
    return text


def label_alpha(s: dict, which: str, t: float) -> float:
    for st in steps(s, which):
        if st["t"] == "text" and st.get("start", 0.15) <= t <= 0.85:
            return 0.2
    return 1.0


def shake(s: dict, which: str, t: float) -> float:
    for st in steps(s, which):
        if st["t"] == "shake":
            k = (t - st.get("start", 0.0)) / 0.3
            if 0 <= k < 1:
                return math.sin(k * 40) * 3.0 * (1 - k)
    return 0.0


# ── drawing (app) ──
def _shape(p: QPainter, shape: str, x, y, sz, c: QColor, rot: float, st: dict, img: Optional[QImage], i: int):
    p.save()
    p.translate(x, y)
    p.rotate(rot)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    if shape == "dot" or shape == "puff":
        if shape == "puff":
            g = QColor(c)
            p.setBrush(g)
        p.drawEllipse(QPointF(0, 0), sz / 2, sz / 2)
    elif shape == "square":
        p.drawRect(QRectF(-sz / 2, -sz / 2, sz, sz))
    elif shape in ("star", "sparkle"):
        n, inner = (5, 0.45) if shape == "star" else (4, 0.25)
        p.drawPolygon(QPolygonF([QPointF(math.cos(math.radians(-90 + k * 180 / n)) * (sz / 2 if k % 2 == 0 else sz / 2 * inner),
                                         math.sin(math.radians(-90 + k * 180 / n)) * (sz / 2 if k % 2 == 0 else sz / 2 * inner))
                                 for k in range(n * 2)]))
    elif shape == "drop":
        path = QPainterPath(QPointF(0, -sz * 0.6))
        path.cubicTo(sz * 0.45, 0, sz * 0.45, sz * 0.5, 0, sz * 0.5)
        path.cubicTo(-sz * 0.45, sz * 0.5, -sz * 0.45, 0, 0, -sz * 0.6)
        p.drawPath(path)
    elif shape == "bubble":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(c, 1.0))
        p.drawEllipse(QPointF(0, 0), sz / 2, sz / 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(-sz * 0.18, -sz * 0.18), sz * 0.12, sz * 0.12)
    elif shape == "flame":
        g = QLinearGradient(0, sz * 0.5, 0, -sz * 0.7)
        g.setColorAt(0, QColor(255, 250, 210, c.alpha()))
        g.setColorAt(1, c)
        path = QPainterPath(QPointF(0, -sz * 0.7))
        path.cubicTo(sz * 0.5, -sz * 0.1, sz * 0.4, sz * 0.5, 0, sz * 0.5)
        path.cubicTo(-sz * 0.4, sz * 0.5, -sz * 0.5, -sz * 0.1, 0, -sz * 0.7)
        p.fillPath(path, QBrush(g))
    elif shape == "shard":
        p.drawPolygon(QPolygonF([QPointF(0, -sz * 0.7), QPointF(sz * 0.3, sz * 0.4), QPointF(-sz * 0.25, sz * 0.2)]))
    elif shape == "hex":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(c, 1.2))
        p.drawPolygon(QPolygonF([QPointF(math.cos(math.radians(a)) * sz / 2, math.sin(math.radians(a)) * sz / 2)
                                 for a in range(0, 360, 60)]))
    elif shape == "petal":
        p.drawEllipse(QPointF(0, 0), sz / 2, sz / 4)
    elif shape == "streak":
        p.setPen(QPen(c, 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(0, -sz / 2), QPointF(0, sz / 2))
    elif shape in ("glyph", "char"):
        f = QFont("Consolas" if shape == "glyph" else "Segoe UI Emoji")
        f.setPixelSize(max(6, int(sz)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(c)
        chars = st.get("chars") or "01"
        p.drawText(QRectF(-sz, -sz, sz * 2, sz * 2), Qt.AlignmentFlag.AlignCenter, chars[i % len(chars)])
    elif shape == "image":
        if img is not None and not img.isNull():
            p.setOpacity(p.opacity() * c.alphaF())
            p.drawImage(QRectF(-sz, -sz, sz * 2, sz * 2), img)
        else:                                                    # no picture: an ink / paint drop
            p.drawEllipse(QPointF(0, 0), sz / 2, sz / 2.6)
    p.restore()


def paint(p: QPainter, r: QRectF, s: dict, index: int, which: str, t: float, seed: int, frac: float,
          path: QPainterPath, img: Optional[QImage] = None):
    """Draw *which* ("progress" / "complete") at time t (0…1) over the bar in r (path = the bar's shape)."""
    ctx = ctx_for(s, index)
    dur = DUR[which]
    fw = max(r.height() * 0.6, r.width() * max(0.0, min(1.0, frac)))
    ex = r.left() + fw
    h = r.height()
    for si, st in enumerate(steps(s, which)):
        kind = st["t"]
        t0 = st.get("start", 0.0)
        tt = t - t0
        if tt < 0:
            continue
        rnd = random.Random(seed * 131 + si)
        if kind == "flash":
            k = tt / 0.45
            if k < 1:
                c = color(st["color"], ctx)
                c.setAlphaF(st.get("a", 0.4) * (1 - k) ** 2)
                p.fillPath(path, c)
        elif kind == "sweep":
            k = tt / 0.55
            if k < 1:
                bw = r.width() * st.get("w", 0.22)
                x = r.left() - bw + (r.width() + 2 * bw) * k
                c = color(st["color"], ctx, int(k * 8))
                c.setAlphaF(st.get("a", 0.55))
                c0 = QColor(c)
                c0.setAlpha(0)
                g = QLinearGradient(x - bw, 0, x + bw, 0)
                g.setColorAt(0, c0)
                g.setColorAt(0.5, c)
                g.setColorAt(1, c0)
                p.save()
                p.setClipPath(path)
                p.fillRect(QRectF(x - bw, r.top(), bw * 2, h), QBrush(g))
                p.restore()
        elif kind == "edge":
            k = tt / 0.6
            if k < 1:
                c = color(st["color"], ctx)
                c.setAlphaF(0.9 * (1 - k))
                p.save()
                p.setClipPath(path)
                p.fillRect(QRectF(ex - 2, r.top(), 3, h), c)
                c.setAlphaF(0.3 * (1 - k))
                p.fillRect(QRectF(ex - 7, r.top(), 12, h), c)
                p.restore()
        elif kind == "scan":
            k = tt / 0.7
            if k < 1:
                c = color(st["color"], ctx)
                p.save()
                p.setClipPath(path)
                for j in range(st.get("n", 3)):
                    kk = (k * 1.4 - j * 0.15)
                    if 0 <= kk <= 1:
                        y = (r.bottom() - kk * h) if st.get("up") else (r.top() + kk * h)
                        c.setAlphaF(0.7 * (1 - kk))
                        p.fillRect(QRectF(r.left(), y - 1, r.width(), 2), c)
                p.restore()
        elif kind == "bolt":
            if tt < 0.55 and int(tt * 30) % 3 != 2:
                b = random.Random(seed + int(tt * 14))
                pts = [QPointF(r.left(), r.center().y())]
                x = r.left()
                while x < ex:
                    x += b.uniform(6, 14)
                    pts.append(QPointF(min(x, ex), r.center().y() + b.uniform(-h * 0.4, h * 0.4)))
                c = color(st["color"], ctx)
                for wd, a in ((5, 0.25), (1.6, 1.0)):
                    cc = QColor(c)
                    cc.setAlphaF(a)
                    p.setPen(QPen(cc, wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                    p.drawPolyline(QPolygonF(pts))
        elif kind == "glitch":
            if tt < 0.5:
                b = random.Random(seed + int(tt * 20))
                p.save()
                p.setClipPath(path)
                for j in range(5):
                    y = r.top() + b.uniform(0, h - 3)
                    c = QColor(0, 255, 255) if j % 2 else QColor(255, 0, 170)
                    c.setAlphaF(0.55)
                    p.fillRect(QRectF(r.left() + b.uniform(-20, r.width() * 0.6), y, b.uniform(20, r.width() * 0.5),
                                      b.uniform(1.5, 4)), c)
                p.restore()
        elif kind == "flicker":
            if tt < 0.6 and random.Random(seed + int(tt * 25)).random() < 0.45:
                p.fillPath(path, QColor(0, 0, 0, 150))
        elif kind == "beacon":
            if tt < 0.72:
                period = max(0.06, 0.22 - tt * 0.25)
                on = (tt % period) < period * 0.5
                if on:
                    c = color(st["color"], ctx)
                    cx, cy = r.right() - h * 0.55, r.center().y()
                    for rr, a in ((h * 0.45, 0.25), (h * 0.22, 1.0)):
                        cc = QColor(c)
                        cc.setAlphaF(a)
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(cc)
                        p.drawEllipse(QPointF(cx, cy), rr, rr)
        elif kind == "slash":
            k = tt / 0.5
            if k < 1:
                grow = min(1.0, tt / 0.12)
                x0, y0 = r.left() + r.width() * 0.25, r.bottom() + 3
                x1, y1 = r.right() - r.width() * 0.25, r.top() - 3
                c = color(st["color"], ctx)
                for wd, a in ((6, 0.25), (2, 1.0)):
                    cc = QColor(c)
                    cc.setAlphaF(a * (1 - k))
                    p.setPen(QPen(cc, wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    p.drawLine(QPointF(x0, y0), QPointF(x0 + (x1 - x0) * grow, y0 + (y1 - y0) * grow))
        elif kind == "roll":
            k = tt / 0.55
            if k < 1.4:
                kk = min(1.0, k)
                x = r.left() + h * 0.5 + (r.right() - r.left() - h) * (1 - (1 - kk) ** 2)
                a = 1.0 if k < 1 else max(0.0, 1 - (k - 1) / 0.4)
                c = QColor(255, 255, 255)
                c.setAlphaF(a)
                _shape(p, "char", x, r.center().y(), h * 0.85, c, kk * 720, {"chars": st.get("char", "⚽")}, None, 0)
        elif kind == "drop":
            k = tt / 0.45
            if k < 2.0:
                kk = min(1.0, k)
                y_end = r.center().y()
                y = (r.top() - 14) + (y_end - r.top() + 14) * kk * kk
                if k >= 1:
                    y = y_end - abs(math.sin((k - 1) * math.pi * 2)) * 4 * (2 - k)
                a = 1.0 if k < 1.6 else max(0.0, 1 - (k - 1.6) / 0.4)
                c = QColor(255, 255, 255)
                c.setAlphaF(a)
                _shape(p, "char", r.right() - h * 0.7, y, h * 0.9, c, 0, {"chars": st.get("char", "📦")}, None, 0)
        elif kind == "text":
            k = tt / 0.7
            if k < 1:
                c = color(st["color"], ctx)
                text = st.get("text", "")
                f = QFont(s.get("font") or "Segoe UI")
                f.setPixelSize(max(9, int(h * 0.8)))
                f.setBold(True)
                p.setFont(f)
                sc = _ease_back(min(1.0, k / 0.3))
                a = 1.0 if k < 0.75 else max(0.0, 1 - (k - 0.75) / 0.25)
                if st.get("stagger"):                                  # characters pop one by one
                    fm = p.fontMetrics()
                    tw = fm.horizontalAdvance(text)
                    x = r.center().x() - tw / 2
                    for j, ch in enumerate(text):
                        kj = (k - j * 0.08) / 0.25
                        if kj > 0:
                            s_ = _ease_back(min(1.0, kj))
                            p.save()
                            cw = fm.horizontalAdvance(ch)
                            p.translate(x + cw / 2, r.center().y())
                            p.scale(s_, s_)
                            cc = QColor(c)
                            cc.setAlphaF(a)
                            p.setPen(QColor(0, 0, 0, int(160 * a)))
                            p.drawText(QRectF(-cw, -h / 2 + 1, cw * 2, h), Qt.AlignmentFlag.AlignCenter, ch)
                            p.setPen(cc)
                            p.drawText(QRectF(-cw, -h / 2, cw * 2, h), Qt.AlignmentFlag.AlignCenter, ch)
                            p.restore()
                        x += fm.horizontalAdvance(ch)
                else:
                    p.save()
                    p.translate(r.center())
                    p.scale(sc, sc)
                    rr = QRectF(-r.width() / 2, -h / 2, r.width(), h)
                    p.setPen(QColor(0, 0, 0, int(170 * a)))
                    p.drawText(rr.translated(1, 1), Qt.AlignmentFlag.AlignCenter, text)
                    c.setAlphaF(a)
                    p.setPen(c)
                    p.drawText(rr, Qt.AlignmentFlag.AlignCenter, text)
                    p.restore()
        elif kind == "parts":
            life = dur * (0.8 if which == "complete" else 0.9)
            for i in range(int(st["n"])):
                b = random.Random(seed * 977 + si * 31 + i)
                delay = b.uniform(0, 0.25) * dur
                ts = tt * dur - delay
                if ts < 0 or ts > life:
                    continue
                k = ts / life
                frm, d = st["frm"], st["dir"]
                if frm == "edge":
                    x0, y0 = ex, b.uniform(r.top() + 2, r.bottom() - 2)
                elif frm == "end":
                    x0, y0 = r.right() - h * 0.4, r.center().y()
                elif frm == "top":
                    x0, y0 = b.uniform(r.left(), ex), r.top()
                elif frm == "bottom":
                    x0, y0 = b.uniform(r.left(), ex), r.bottom()
                elif frm == "above":
                    x0, y0 = b.uniform(r.left(), r.right()), r.top() - 12
                else:
                    x0, y0 = b.uniform(r.left(), ex), b.uniform(r.top(), r.bottom())
                sp = st["speed"] * b.uniform(0.6, 1.0)
                if d == "up":
                    vx, vy = b.uniform(-15, 15), -sp
                elif d == "down":
                    vx, vy = b.uniform(-8, 8), sp
                elif d == "in":
                    tx, ty = ex, r.center().y()
                    x = x0 + (tx - x0) * (k ** 1.6)
                    y = y0 + (ty - y0) * (k ** 1.6)
                    vx = vy = None
                else:
                    a = b.uniform(0, math.tau)
                    vx, vy = math.cos(a) * sp, math.sin(a) * sp * 0.7
                if vx is not None:
                    x = x0 + vx * ts
                    y = y0 + vy * ts + 0.5 * st["gravity"] * ts * ts
                c = color(st["color"], ctx, i)
                c.setAlphaF(c.alphaF() * (1 - k ** 1.5) * (0.45 if st["shape"] == "puff" else 1.0))
                sz = st["size"] * (1 + (1.2 * k if st["shape"] == "puff" else 0.0))
                rot = b.uniform(0, 360) + (b.uniform(-200, 200) * ts if st["shape"] in ("shard", "square", "petal") else 0)
                if st["shape"] in ("flame", "drop", "streak"):
                    rot = 0 if d != "up" or st["shape"] == "flame" else 180
                    if st["shape"] == "drop" and d == "up" and st["gravity"]:
                        rot = 180 if (vy + st["gravity"] * ts) < 0 else 0
                _shape(p, st["shape"], x, y, sz, c, rot, st, img, i)
