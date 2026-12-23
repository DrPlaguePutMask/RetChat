"""Drawn characters shared by the streamer themes and the special messages (all drawn here with QPainter).

* the hot dog (R3sTivE): a cartoon sausage in a bun with a mustard zigzag, googly eyes and stick arms / legs,
  with a long routine of moves (walk, thumbs up, dance, run, float, backflip, rolling laughing, wave);
* hamid_scorpion: his own animated character (blindfolded chibi with green fire) cut out of his stream
  overlay video into logo/hamid_sprite.png, with a green glow and crackling arcs that flare up now and then;
* a little scorpion, green lightning and a rotating rune circle (hamid_scorpion's theme).

Characters are drawn in a 100 × 130 box (feet / bottom edge at y = 128); callers scale and place the box.
"""

from __future__ import annotations

import math
import random
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient


def _c(hex_: str, a: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def ease(k: float) -> float:
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def in_box(p: QPainter, cx: float, base: float, sc: float, mirror: bool, draw):
    """Run *draw* in the 100 × 130 character box, bottom-centre at (cx, base)."""
    p.save()
    p.translate(cx, base)
    p.scale(-sc if mirror else sc, sc)
    p.translate(-50, -130)
    draw()
    p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# Hot dog
# ══════════════════════════════════════════════════════════════════════════════

# the routine (about 19 s, then it starts again): (move, seconds)
HOTDOG_SEQ = (("walk", 3.2), ("thumbs", 1.8), ("dance", 2.6), ("run", 3.6), ("float", 2.2), ("flip", 1.3),
              ("rofl", 2.4), ("wave", 1.8))
HOTDOG_LEN = sum(d for _, d in HOTDOG_SEQ)

INK = QColor("#2a1608")
LIMB = QColor("#2b1a12")


def hotdog_move(now: float, seed: float):
    t = (now + seed * HOTDOG_LEN) % HOTDOG_LEN
    for name, d in HOTDOG_SEQ:
        if t < d:
            return name, t / d
        t -= d
    return "walk", 0.0


def hotdog_run(now: float, seed: float):
    """During the run: (how far out 0..1, how high up 0..1, heading), else None."""
    name, k = hotdog_move(now, seed)
    if name != "run":
        return None
    up = ease(k / 0.12) if k < 0.5 else ease((1 - k) / 0.12)
    out = ease((k - 0.1) / 0.38) if k < 0.5 else ease((0.9 - k) / 0.38)
    return out, up, (-1 if k < 0.5 else 1)


def hotdog_pose(now: float, seed: float, toward: int = -1, move: Optional[str] = None, k: float = 0.0) -> dict:
    """Pose for the current move.  *toward*: −1 if the text is on the left, +1 on the right."""
    if move is None:
        move, k = hotdog_move(now, seed)
    beat = now * math.pi * 1.9 + seed * 6
    po = {"move": move, "hop": 0.0, "rot": 0.0, "sx": 1.0, "sy": 1.0, "dx": 0.0, "lie": 0.0, "face": "happy",
          "arms": None, "legs": None, "fd": 0, "look": 0.0, "thumb": False, "spark": 0.0, "mouth": 1.0}
    if move == "walk":                                 # strolls one way, turns, strolls back
        w = now * 8.5 + seed * 3
        heading = toward if k < 0.5 else -toward
        po["fd"] = heading
        po["look"] = heading
        po["dx"] = toward * 14 * math.sin(math.pi * k)
        po["hop"] = abs(math.sin(w)) * 3
        po["rot"] = 4 * heading
        po["legs"] = ((math.sin(w) * 9, max(0.0, math.sin(w)) * 5), (-math.sin(w) * 9, max(0.0, -math.sin(w)) * 5))
        po["arms"] = (math.radians(110 + 25 * math.sin(w)), math.radians(70 + 25 * math.sin(w)))
    elif move == "thumbs":                             # thumbs up + wink + sparkle
        pop = math.sin(min(1.0, k * 4) * math.pi / 2)
        po["thumb"] = True
        po["face"] = "wink"
        po["rot"] = -6 * toward * pop
        po["sx"] = po["sy"] = 1 + 0.05 * math.sin(min(1.0, k * 3) * math.pi)
        po["arms"] = (math.radians(105), math.radians(-35)) if toward > 0 else (math.radians(-145), math.radians(75))
        po["spark"] = max(0.0, math.sin(k * math.pi))
        po["look"] = toward
    elif move == "dance":                              # raise the roof, hips wiggle
        po["hop"] = abs(math.sin(beat)) * 9
        po["rot"] = 12 * math.sin(beat)
        q = 1.0 - 0.07 * math.cos(2 * beat)
        po["sx"], po["sy"] = 1 / q, q
        up = math.sin(beat * 2)
        po["arms"] = (math.radians(-125 + 25 * up), math.radians(-55 - 25 * up))
        po["face"] = "laugh"
    elif move == "run":                                # runs along the box and back
        r = math.sin(now * 22)
        heading = toward if k < 0.5 else -toward
        po["fd"] = heading
        po["look"] = heading
        po["hop"] = abs(r) * 4
        po["rot"] = 14 * heading
        po["legs"] = ((r * 12, max(0.0, r) * 10), (-r * 12, max(0.0, -r) * 10))
        po["arms"] = (math.radians(-90 - 70 * r), math.radians(-90 + 70 * r))
        po["face"] = "laugh"
    elif move == "float":                              # floats up, googly eyes wobbling
        lift = ease(k / 0.2) if k < 0.5 else ease((1 - k) / 0.2)
        po["hop"] = lift * (14 + 5 * math.sin(now * 4))
        po["rot"] = 6 * math.sin(now * 3)
        po["arms"] = (math.radians(170 + 18 * math.sin(now * 6)), math.radians(10 - 18 * math.sin(now * 6)))
        po["legs"] = ((-3, 0.0), (3, 0.0))
        po["face"] = "o"
        po["look"] = math.sin(now * 9) * 0.8
    elif move == "flip":                               # big backflip
        e = ease(k)
        mid = math.sin(math.pi * k)
        po["hop"] = mid * 30
        po["rot"] = -360 * e * toward
        po["sx"], po["sy"] = 1 + 0.08 * mid, 1 - 0.14 * mid
        po["legs"] = ((0, 9 * mid), (0, 9 * mid))
        po["arms"] = (math.radians(-120), math.radians(-60))
        po["face"] = "o"
    elif move == "rofl":                               # rolling on the floor laughing
        lie = ease(k / 0.15) if k < 0.5 else ease((1 - k) / 0.15)
        po["lie"] = lie
        po["rot"] = 90 * lie * toward
        po["dx"] = 1.6 * math.sin(now * 32) * lie
        po["legs"] = ((math.sin(now * 18) * 6, abs(math.sin(now * 18)) * 12 * lie),
                      (math.sin(now * 18 + 1.5) * 6, abs(math.sin(now * 18 + 1.5)) * 12 * lie))
        po["arms"] = (math.radians(40 + 25 * math.sin(now * 20)), math.radians(140 - 25 * math.sin(now * 20)))
        po["face"] = "laugh"
        po["mouth"] = 1.5
    elif move == "wave":                               # waves at chat
        po["arms"] = (math.radians(120), math.radians(-70 + 30 * math.sin(now * 13))) if toward < 0 else \
            (math.radians(-110 - 30 * math.sin(now * 13)), math.radians(60))
        po["face"] = "laugh"
        po["hop"] = abs(math.sin(beat)) * 3
        po["rot"] = 4 * math.sin(now * 3)
    if po["arms"] is None:
        po["arms"] = (math.radians(-130 + 50 * math.sin(beat * 2)), math.radians(-50 - 50 * math.sin(beat * 2 + math.pi)))
    if po["legs"] is None:
        po["legs"] = ((0, max(0.0, math.sin(beat)) * 9), (0, max(0.0, math.sin(beat + math.pi)) * 9))
    return po


def _arm(p: QPainter, sx: float, sy: float, ang: float, side: int, thumb: bool = False):
    ex, ey = sx + 21 * math.cos(ang), sy + 21 * math.sin(ang)
    mx, my = sx + side * 7 + 4 * math.cos(ang), sy + 7
    arm = QPainterPath()
    arm.moveTo(sx, sy)
    arm.quadTo(mx, my, ex, ey)
    p.setPen(QPen(LIMB, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(arm)
    p.setPen(QPen(QColor("#1a0e08"), 0.8))
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(ex, ey), 4.6, 4.3)            # cartoon glove
    if thumb:                                          # thumb sticking up
        p.drawRoundedRect(QRectF(ex - 1.8, ey - 10, 3.8, 8), 1.8, 1.8)
    return ex, ey


def draw_hotdog(p: QPainter, po: dict, now: float, shadow: bool = True):
    """The hot dog in its 100 × 130 box, in pose *po* (from hotdog_pose)."""
    hop, lie = po["hop"], po["lie"]
    p.setPen(Qt.PenStyle.NoPen)
    if shadow:
        p.setBrush(_c("#000000", max(0.05, 0.25 - hop / 100)))
        p.drawEllipse(QPointF(50 + po["dx"], 127), 21 + 18 * lie - hop / 2, 3)
    p.save()
    py = 112 - 40 * lie                                # pivot: feet when standing, the middle when lying
    p.translate(50 + po["dx"], py - hop + 38 * lie)
    p.rotate(po["rot"])
    p.scale(po["sx"], po["sy"])
    p.translate(-50, -py)
    fd = po["fd"]
    # legs (behind the bun)
    for side, (stride, lift) in ((-1, po["legs"][0]), (1, po["legs"][1])):
        hx = 50 + side * 7
        foot = QPointF(hx + side * 3 + stride, 124 - lift)
        knee = QPointF((hx + foot.x()) / 2 + (fd * 3 if fd else side * 2), (112 + foot.y()) / 2)
        leg = QPainterPath()
        leg.moveTo(hx, 108)
        leg.quadTo(knee, foot)
        p.setPen(QPen(LIMB, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(leg)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#c8282b"))                  # little red sneakers
        toe = fd if fd else side
        p.drawRoundedRect(QRectF(foot.x() - 4 + toe * 2, foot.y() - 1.5, 9, 4.6), 2.3, 2.3)
        p.setBrush(QColor("#ffffff"))
        p.drawRect(QRectF(foot.x() - 4 + toe * 2, foot.y() + 2.2, 9, 1.0))
    # arms behind the bun edges (the thumbs-up arm in front later)
    thumb_side = None
    if po["thumb"]:
        thumb_side = 1 if po["arms"][1] < 0 else -1
    for side, ang in ((-1, po["arms"][0]), (1, po["arms"][1])):
        if side != thumb_side:
            _arm(p, 50 + side * 22, 76, ang, side)
    # bun (back), sausage, bun (front halves)
    p.setPen(QPen(QColor("#8a4b17"), 1.3))
    g = QLinearGradient(QPointF(0, 46), QPointF(0, 114))
    g.setColorAt(0, QColor("#eaa451"))
    g.setColorAt(1, QColor("#c3712a"))
    p.setBrush(QBrush(g))
    p.drawRoundedRect(QRectF(27, 48, 46, 66), 20, 20)
    sg = QLinearGradient(QPointF(38, 0), QPointF(62, 0))
    sg.setColorAt(0, QColor("#ff7a55"))
    sg.setColorAt(0.5, QColor("#dd3f27"))
    sg.setColorAt(1, QColor("#a52a18"))
    p.setPen(QPen(QColor("#7a1e10"), 1.2))
    p.setBrush(QBrush(sg))
    p.drawRoundedRect(QRectF(38, 14, 24, 106), 12, 12)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ffffff", 0.35))
    p.drawRoundedRect(QRectF(41.5, 22, 3.6, 26), 1.8, 1.8)
    fg = QLinearGradient(QPointF(0, 52), QPointF(0, 114))
    fg.setColorAt(0, QColor("#ffc46a"))
    fg.setColorAt(1, QColor("#df8a35"))
    p.setPen(QPen(QColor("#8a4b17"), 1.2))
    p.setBrush(QBrush(fg))
    p.drawRoundedRect(QRectF(26, 54, 16, 60), 8, 8)
    p.drawRoundedRect(QRectF(58, 54, 16, 60), 8, 8)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#fff3cf", 0.45))
    p.drawRoundedRect(QRectF(29, 58, 3.4, 22), 1.7, 1.7)
    p.drawRoundedRect(QRectF(61, 58, 3.4, 22), 1.7, 1.7)
    # mustard zigzag
    mus = QPainterPath()
    mus.moveTo(43, 58)
    for i in range(1, 11):
        mus.lineTo(43 + (14 if i % 2 else 0), 58 + i * 5)
    p.setPen(QPen(QColor("#b8860b"), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(mus)
    p.setPen(QPen(QColor("#ffd23f"), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(mus)
    # face: googly eyes, cheeks, mouth
    face = po["face"]
    look = po["look"]
    jig = math.sin(now * 17) * 0.6
    for i, ex in enumerate((43.5, 56.5)):
        wink = face == "wink" and i == 0
        if face == "laugh" or wink:
            p.setPen(QPen(INK, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            e = QPainterPath()
            e.moveTo(ex - 4.5, 31.5)
            e.quadTo(ex, 24.5, ex + 4.5, 31.5)
            p.drawPath(e)
            continue
        p.setPen(QPen(INK, 1.2))
        p.setBrush(QColor("#ffffff"))
        r = 7.4 if face == "o" else 7.0
        p.drawEllipse(QPointF(ex, 29), r, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(INK)
        pr = 2.4 if face == "o" else 3.1
        p.drawEllipse(QPointF(ex + look * 2.6 + jig * (face == "o"), 30 + jig * 0.5), pr, pr)
        p.setBrush(_c("#ffffff", 0.9))
        p.drawEllipse(QPointF(ex + look * 2.6 - 1, 28.6), 0.9, 0.9)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ff9aa8", 0.75))
    p.drawEllipse(QPointF(41, 40), 2.6, 1.8)
    p.drawEllipse(QPointF(59, 40), 2.6, 1.8)
    if face == "o":
        p.setBrush(QColor("#4a0f0a"))
        p.drawEllipse(QPointF(50, 42.5), 2.8, 3.4 + math.sin(now * 14))
    else:
        laugh = face == "laugh"
        open_ = (2.5 + 3.5 * abs(math.sin(now * math.pi * (5 if po["mouth"] > 1 else 3.6)))) if laugh else 2.0
        open_ *= po["mouth"]
        mouth = QPainterPath()
        mouth.moveTo(44, 38.5)
        mouth.lineTo(56, 38.5)
        mouth.cubicTo(56, 38.5 + open_ * 1.5, 44, 38.5 + open_ * 1.5, 44, 38.5)
        p.setBrush(QColor("#4a0f0a"))
        p.setPen(QPen(INK, 0.9))
        p.drawPath(mouth)
        if open_ > 3:
            p.save()
            p.setClipPath(mouth)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ff6f7d"))
            p.drawEllipse(QPointF(50, 38.5 + open_ * 1.25), 4, 2.4)
            p.restore()
    if thumb_side is not None:                         # the thumbs-up arm in front of the bun
        ang = po["arms"][1] if thumb_side > 0 else po["arms"][0]
        ex, ey = _arm(p, 50 + thumb_side * 22, 76, ang, thumb_side, thumb=True)
        if po["spark"] > 0.05:
            _sparkle(p, ex + thumb_side * 8, ey - 12, 6 * po["spark"], po["spark"])
    p.restore()


def _sparkle(p: QPainter, x: float, y: float, r: float, a: float):
    s = QPainterPath()
    s.moveTo(x, y - r)
    s.quadTo(x, y, x + r, y)
    s.quadTo(x, y, x, y + r)
    s.quadTo(x, y, x - r, y)
    s.quadTo(x, y, x, y - r)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#fff6a8", a))
    p.drawPath(s)


def hotdog_sprite(p: QPainter, cx: float, base: float, h: float, now: float, seed: float, move: str = "walk",
                  k: float = 0.0, face_dir: int = 1):
    """A small hot dog for backgrounds / effects: *h* px tall, walking (or *move*) toward *face_dir*."""
    po = hotdog_pose(now, seed, face_dir, move, k)
    if move == "walk":
        po["dx"] = 0.0
        po["fd"] = face_dir
        po["look"] = face_dir
    in_box(p, cx, base, h / 130.0, False, lambda: draw_hotdog(p, po, now))


# ══════════════════════════════════════════════════════════════════════════════
# hamid_scorpion
# ══════════════════════════════════════════════════════════════════════════════

GREEN = QColor("#39ff6a")


def scorpion_power(now: float, seed: float) -> float:
    """0 normally, up to 1 while the aura flares (about every 5.5 s)."""
    t = (now + seed * 5.5) % 5.5
    if t < 1.1:
        return math.sin(math.pi * t / 1.1)
    return 0.0


def _flame(p: QPainter, x: float, base: float, w: float, h: float, lean: float, a: float):
    f = QPainterPath()
    f.moveTo(x - w / 2, base)
    f.cubicTo(x - w * 0.6, base - h * 0.45, x + lean * 0.4 - w * 0.2, base - h * 0.7, x + lean, base - h)
    f.cubicTo(x + lean * 0.5 + w * 0.3, base - h * 0.6, x + w * 0.65, base - h * 0.35, x + w / 2, base)
    f.closeSubpath()
    g = QLinearGradient(QPointF(0, base), QPointF(0, base - h))
    g.setColorAt(0, _c("#1fbf2a", 0.95 * a))
    g.setColorAt(0.55, _c("#5dff5a", 0.85 * a))
    g.setColorAt(1, _c("#d9ff9a", 0.0))
    p.setBrush(QBrush(g))
    p.drawPath(f)


def lightning(p: QPainter, x0: float, y0: float, x1: float, y1: float, rnd: random.Random, col: QColor,
              wdt: float = 1.6, jag: float = 6.0, a: float = 1.0):
    n = max(4, int(math.hypot(x1 - x0, y1 - y0) / 9))
    path = QPainterPath(QPointF(x0, y0))
    for i in range(1, n):
        t = i / n
        nx, ny = -(y1 - y0), (x1 - x0)
        ln = max(1.0, math.hypot(nx, ny))
        d = rnd.uniform(-jag, jag)
        path.lineTo(x0 + (x1 - x0) * t + nx / ln * d, y0 + (y1 - y0) * t + ny / ln * d)
    path.lineTo(x1, y1)
    p.setBrush(Qt.BrushStyle.NoBrush)
    g = QColor(col)
    g.setAlphaF(0.35 * a)
    p.setPen(QPen(g, wdt * 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(path)
    p.setPen(QPen(_c("#eaffea", a), wdt, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(path)


# his own animated character, cut out of his stream overlay video (logo/hamid_sprite.png):
# blindfolded chibi with the green fire around him, background removed
HAMID_SPRITE = {"file": "hamid_sprite.png", "w": 120, "h": 139, "cols": 12, "n": 103, "ms": 80}
_HAMID_PM: list = []


def _hamid_sheet():
    if not _HAMID_PM:
        import sys
        from pathlib import Path
        from PyQt6.QtGui import QPixmap
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        _HAMID_PM.append(QPixmap(str(base / "logo" / HAMID_SPRITE["file"])))
    return _HAMID_PM[0]


def draw_hamid(p: QPainter, rect: QRectF, now: float, seed: float, power: Optional[float] = None):
    """His animated character standing on the bottom of *rect* (as tall as *rect*, centred)."""
    pw = scorpion_power(now, seed) if power is None else power
    sh = HAMID_SPRITE
    h = rect.height()
    w = h * sh["w"] / sh["h"]
    cx = rect.center().x()
    x0, y0 = cx - w / 2, rect.bottom() - h
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    rg = QRadialGradient(QPointF(cx, y0 + h * 0.55), w * (0.75 + 0.25 * pw))
    rg.setColorAt(0, _c("#39ff6a", 0.18 + 0.3 * pw))
    rg.setColorAt(1, _c("#39ff6a", 0.0))
    p.setBrush(QBrush(rg))
    p.drawEllipse(QPointF(cx, y0 + h * 0.55), w * (0.75 + 0.25 * pw), h * (0.6 + 0.2 * pw))
    pm = _hamid_sheet()
    if not pm.isNull():
        i = int((now * 1000 + seed * sh["n"] * sh["ms"]) / sh["ms"]) % sh["n"]
        src = QRectF((i % sh["cols"]) * sh["w"], (i // sh["cols"]) * sh["h"], sh["w"], sh["h"])
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        jolt = 1.0 * math.sin(now * 60) * pw
        p.drawPixmap(QRectF(x0 + jolt, y0, w, h), pm, src)
    if pw > 0.15:                                             # green arcs crackle around him now and then
        rnd = random.Random(int(now * 24))
        for _ in range(2):
            a0 = rnd.uniform(3.4, 6.0)
            r0 = w * 0.45
            lightning(p, cx + r0 * math.cos(a0), y0 + h * 0.5 + r0 * math.sin(a0), cx + r0 * 1.5 * math.cos(a0 + 0.4),
                      y0 + h * 0.5 + r0 * 1.5 * math.sin(a0 + 0.4), rnd, GREEN, 1.1, 4, pw)
    p.restore()


def draw_scorpion(p: QPainter, x: float, y: float, s: float, face: int, now: float, strike: float = 0.0,
                  col: QColor = QColor("#0d140d"), glow: QColor = GREEN):
    """Little scorpion standing on (x, y), about 3·s long, head toward *face* (+1 right / −1 left).
    *strike* 0..1 swings the tail forward."""
    p.save()
    p.translate(x, y)
    p.scale(face * s / 10.0, s / 10.0)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    walk = now * 14
    p.setPen(QPen(glow, 0.9))
    for i in range(4):                                  # legs
        lx = -4 + i * 3.2
        k = math.sin(walk + i * 1.4) * 1.6
        p.drawLine(QPointF(lx, -3), QPointF(lx - 2 + k, 0))
        p.drawLine(QPointF(lx, -3), QPointF(lx + 1 + k, 0.2))
    p.setPen(QPen(glow, 0.7))
    p.setBrush(col)
    for i in range(4):                                  # body segments
        p.drawEllipse(QPointF(-3 + i * 3.4, -4), 2.6, 2.1)
    p.drawEllipse(QPointF(9.5, -4.2), 2.6, 2.2)         # head
    for d in (-1, 1):                                   # pincers
        cl = QPainterPath()
        cl.moveTo(11, -4 + d * 0.8)
        cl.quadTo(15, -4 + d * 3.2, 17, -4 + d * 1.2)
        cl.lineTo(15.2, -4 + d * 0.4)
        cl.lineTo(16.8, -4 - d * 0.6)
        cl.quadTo(14, -4 - d * 0.3, 11, -4 + d * 0.8)
        p.drawPath(cl)
    # tail: segments curling up over the back
    ang = math.radians(-110 + 25 * math.sin(now * 3) * (1 - strike) - 60 * strike)
    px_, py_ = -5.0, -4.5
    a = ang
    for i in range(5):
        nx, ny = px_ + 2.8 * math.cos(a), py_ + 2.8 * math.sin(a)
        p.drawEllipse(QPointF(nx, ny), 1.7 - i * 0.12, 1.7 - i * 0.12)
        px_, py_ = nx, ny
        a += math.radians(32 + 10 * strike)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#b6ff9a", 1))
    st = QPainterPath()
    st.moveTo(px_, py_)
    st.lineTo(px_ + 2.6 * math.cos(a), py_ + 2.6 * math.sin(a))
    st.lineTo(px_ + 1.2 * math.cos(a + 1.6), py_ + 1.2 * math.sin(a + 1.6))
    st.closeSubpath()
    p.drawPath(st)
    p.restore()


def rune_ring(p: QPainter, cx: float, cy: float, r: float, rot: float, col: QColor, a: float):
    """A glowing magic circle: two rings, ticks, a hexagram and little glyphs."""
    p.save()
    p.translate(cx, cy)
    p.rotate(rot)
    c = QColor(col)
    c.setAlphaF(a)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(c, max(1.0, r / 60)))
    p.drawEllipse(QPointF(0, 0), r, r)
    p.drawEllipse(QPointF(0, 0), r * 0.82, r * 0.82)
    p.drawEllipse(QPointF(0, 0), r * 0.35, r * 0.35)
    for i in range(36):
        t = i * math.pi / 18
        r0 = r * (0.86 if i % 3 else 0.84)
        p.drawLine(QPointF(r0 * math.cos(t), r0 * math.sin(t)), QPointF(r * 0.97 * math.cos(t), r * 0.97 * math.sin(t)))
    for k in (0, 1):                                    # hexagram
        tri = QPainterPath()
        for i in range(4):
            t = k * math.pi / 3 + i * 2 * math.pi / 3 - math.pi / 2
            pt = QPointF(r * 0.8 * math.cos(t), r * 0.8 * math.sin(t))
            if i == 0:
                tri.moveTo(pt)
            else:
                tri.lineTo(pt)
        p.drawPath(tri)
    p.setPen(QPen(c, max(0.8, r / 90)))
    for i in range(12):                                 # glyphs between the outer rings
        t = i * math.pi / 6 + math.pi / 12
        gx, gy = r * 0.91 * math.cos(t), r * 0.91 * math.sin(t)
        s = r * 0.04
        p.drawLine(QPointF(gx - s, gy - s), QPointF(gx + s, gy + s))
        p.drawLine(QPointF(gx, gy - s * 1.4), QPointF(gx, gy + s * 1.4))
    p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# Spinning gaming chair (SandaligamingR3sTive & co.): black + red racing style, no brand
# ══════════════════════════════════════════════════════════════════════════════

def chair_angle(now: float, seed: float) -> float:
    """Swivel angle (radians): spins round and round, faster now and then (someone giving it a push)."""
    t = now + seed * 9.0
    push = ease(min(1.0, (t % 6.0) / 1.4))           # every 6 s: 2.6 extra turns in 1.4 s
    return 2 * math.pi * (0.42 * t + 2.6 * (t // 6.0) + 2.6 * push)


def chair_speed(now: float, seed: float) -> float:
    """0..1: how fast it is spinning right now (for the speed lines)."""
    push = (now + seed * 9.0) % 6.0
    return 1.0 if push < 1.4 else 0.35


# the chair is a small 3D model (chair3d.py) pre-rendered from 48 angles into logo/chair_sprite.png
CHAIR_SPRITE = {"file": "chair_sprite.png", "w": 120, "h": 156, "cols": 12, "n": 48}
_CHAIR_PM: list = []


def _chair_sheet():
    if not _CHAIR_PM:
        import sys
        from pathlib import Path
        from PyQt6.QtGui import QPixmap
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        _CHAIR_PM.append(QPixmap(str(base / "logo" / CHAIR_SPRITE["file"])))
    return _CHAIR_PM[0]


def draw_chair(p: QPainter, now: float, seed: float):
    """The 3D gaming chair spinning on its base, in the 100 × 130 box."""
    p.setPen(Qt.PenStyle.NoPen)
    sg = QRadialGradient(QPointF(50, 62), 62)          # spotlight, so the black chair stands out
    sg.setColorAt(0, _c("#ffffff", 0.20))
    sg.setColorAt(0.55, _c("#ff3a46", 0.13))
    sg.setColorAt(1, _c("#ff3a46", 0.0))
    p.setBrush(QBrush(sg))
    p.drawEllipse(QPointF(50, 62), 62, 66)
    sh = CHAIR_SPRITE
    pm = _chair_sheet()
    if not pm.isNull():
        a = chair_angle(now, seed) % (2 * math.pi)
        i = int(round(a / (2 * math.pi) * sh["n"])) % sh["n"]
        src = QRectF((i % sh["cols"]) * sh["w"], (i // sh["cols"]) * sh["h"], sh["w"], sh["h"])
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QRectF(0, 0, 100, 130), pm, src)
    sp = chair_speed(now, seed)                         # speed lines while it spins fast
    if sp > 0.5:
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k, (y, w) in enumerate(((40, 36), (66, 40), (90, 36))):
            ph = (now * 3 + k * 0.33) % 1.0
            al = 0.55 * math.sin(math.pi * ph)
            p.setPen(QPen(_c("#ffffff", al), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(QRectF(50 - w - 6, y - 6, 2 * w + 12, 12), (200 + int(ph * 120)) * 16, 70 * 16)


# ══════════════════════════════════════════════════════════════════════════════
# lolitadiary: her own animated picture (anime, fawn ears, a strawberry) – 15 frames made with an
# image generator, green screen removed, in logo/lolita_girl.png
# ══════════════════════════════════════════════════════════════════════════════

LOLITA_SPRITE = {"file": "lolita_girl.png", "w": 180, "h": 234, "cols": 5, "fps": 12}
# frames: 0 base, 1 eyes closed, 2 ⅓ closed, 3 ⅔ closed, 4-6 ear twitch, 7-11 eats the strawberry, 12-14 happy smile
LOLITA_SEQ = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 3, 1, 1, 1, 3, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 5, 6, 6, 6, 6, 5, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 7, 7, 8, 8, 9, 9, 10, 10, 10, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 12, 12, 13, 13, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 14, 13, 12, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 3, 1, 1, 1, 3, 2, 0, 0, 0, 0, 0, 0, 0, 0]
_LOLITA_PM: list = []


def _lolita_sheet():
    if not _LOLITA_PM:
        import sys
        from pathlib import Path
        from PyQt6.QtGui import QPixmap
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        _LOLITA_PM.append(QPixmap(str(base / "logo" / LOLITA_SPRITE["file"])))
    return _LOLITA_PM[0]


def lolita_frame(now: float, seed: float) -> int:
    return LOLITA_SEQ[int((now + seed * 37.0) * LOLITA_SPRITE["fps"]) % len(LOLITA_SEQ)]


def draw_lolita(p: QPainter, now: float, seed: float):
    """Her picture in the 100 × 130 box, with a soft pink glow behind it."""
    p.setPen(Qt.PenStyle.NoPen)
    g = QRadialGradient(QPointF(50, 66), 58)            # a soft light behind her, so the pink picture stands out
    g.setColorAt(0, _c("#fff8f2", 0.75))
    g.setColorAt(0.6, _c("#ffe4ec", 0.45))
    g.setColorAt(1, _c("#ffd3e0", 0.0))
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(50, 66), 58, 62)
    sh = LOLITA_SPRITE
    pm = _lolita_sheet()
    if pm.isNull():
        return
    i = lolita_frame(now, seed)
    src = QRectF((i % sh["cols"]) * sh["w"], (i // sh["cols"]) * sh["h"], sh["w"], sh["h"])
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawPixmap(QRectF(0, 0, 100, 130), pm, src)


# ══════════════════════════════════════════════════════════════════════════════
# otokex: a chibi of an adorable, streamer who smiles a lot and gets angry in between (own drawing) – black hoodie, white cat-ear headphones,
# sunglasses on her head; 96 frames in logo/otokex_girl.png
# ══════════════════════════════════════════════════════════════════════════════

OTOKEX_SPRITE = {"file": "otokex_girl.png", "w": 180, "h": 234, "cols": 8, "fps": 12}
# frames: 0-11 glares (breathing), 12-13 blinks, 14-29 her cheeks fill up, 30-37 shouts, 38-49 looks away ("hmph", a
# tiny heart escapes), 50-63 puts the sunglasses on and smirks, 64-75 smiles (breathing), 76-77 a happy blink,
# 78-85 laughs with hearts, 86-95 waves
OTOKEX_SEQ = [64, 64, 65, 65, 66, 66, 67, 67, 68, 68, 69, 69, 70, 70, 71, 71, 72, 72, 73, 73, 74, 74, 75, 75,
              76, 77, 77, 76, 64, 64, 65, 65, 66, 66, 67, 67, 68, 68, 69, 69, 86, 86, 87, 87, 88, 88, 89, 89,
              90, 90, 91, 91, 92, 92, 93, 93, 94, 94, 95, 95, 86, 86, 87, 87, 88, 88, 89, 89, 90, 90, 91, 91,
              92, 92, 93, 93, 94, 94, 95, 95, 64, 64, 65, 65, 66, 66, 67, 67, 68, 68, 69, 69, 70, 70, 71, 71,
              72, 72, 73, 73, 74, 74, 75, 75, 76, 77, 76, 78, 78, 79, 79, 80, 80, 81, 81, 82, 82, 83, 83, 84,
              84, 85, 85, 78, 78, 79, 79, 80, 80, 81, 81, 82, 82, 83, 83, 84, 84, 85, 85, 78, 78, 79, 79, 80,
              80, 81, 81, 82, 82, 83, 83, 84, 84, 85, 85, 64, 64, 65, 65, 66, 66, 67, 67, 68, 68, 69, 69, 70,
              70, 71, 71, 72, 72, 73, 73, 74, 74, 75, 75, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8,
              9, 9, 10, 10, 11, 11, 12, 13, 12, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29,
              28, 29, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41,
              41, 42, 42, 43, 43, 44, 44, 45, 45, 46, 46, 47, 47, 48, 48, 49, 49, 64, 64, 65, 65, 66, 66, 67,
              67, 68, 68, 69, 69, 70, 70, 71, 71, 72, 72, 73, 73, 74, 74, 75, 75, 76, 77, 76, 64, 64, 65, 65,
              66, 66, 67, 67, 68, 68, 69, 69, 78, 78, 79, 79, 80, 80, 81, 81, 82, 82, 83, 83, 84, 84, 85, 85,
              78, 78, 79, 79, 80, 80, 81, 81, 82, 82, 83, 83, 84, 84, 85, 85, 64, 64, 65, 65, 66, 66, 67, 67,
              68, 68, 69, 69, 70, 70, 71, 71, 72, 72, 73, 73, 74, 74, 75, 75, 50, 51, 52, 53, 54, 55, 56, 57,
              58, 59, 60, 61, 62, 63, 63, 63, 63, 63, 63, 63, 63, 63, 63, 63, 63, 63, 63, 63, 63, 63, 54, 53,
              52, 51, 50, 64, 64, 65, 65, 66, 66, 67, 67, 68, 68, 69, 69, 70, 70, 71, 71, 72, 72, 73, 73, 74,
              74, 75, 75]
OTOKEX_SHOUT = OTOKEX_SEQ.index(30)                       # the step where she bursts (the claw marks appear)
_OTOKEX_PM: list = []


# ══════════════════════════════════════════════════════════════════════════════
# R3sTivE's cowboy sausage: a 3D figure made for him, logo/cowboy_sausage.png.  Frames 0-71 he stands, tips his hat and looks
# over his glasses (4.8 s, endless), 72-89 he walks (endless).  He faces right.
# ══════════════════════════════════════════════════════════════════════════════
COWBOY_SPRITE = {"file": "cowboy_sausage.png", "w": 140, "h": 234, "cols": 10, "rows": 9, "fps": 15}
COWBOY_STAND, COWBOY_WALK = 72, 18
COWBOY_TRIP = 108                                         # steps of his walk along the message, there and back
COWBOY_LEN = 2 * COWBOY_STAND + COWBOY_TRIP
_COWBOY_PM: list = []


def cowboy_step(now: float, seed: float, walks: bool = True) -> tuple:
    """(frame, how far out 0..1, how high up 0..1, facing: 1 = the text, -1 = away).  The same in obs_streamer.COWBOY_JS."""
    t = ((now + seed * 60.0) * COWBOY_SPRITE["fps"]) % (COWBOY_LEN if walks else COWBOY_STAND)
    k = (t - 2 * COWBOY_STAND) / COWBOY_TRIP
    if k < 0:
        return int(t) % COWBOY_STAND, 0.0, 0.0, 1
    near = min(k, 1 - k)
    out = max(0.0, min(1.0, (near - 0.07) / 0.41))
    return COWBOY_STAND + int((t - 2 * COWBOY_STAND) * 1.5) % COWBOY_WALK, out, ease(near / 0.07), 1 if k < 0.5 else -1


def draw_cowboy(p: QPainter, frame: int):
    """One picture of him in a 78 × 130 box."""
    if not _COWBOY_PM:
        import sys
        from pathlib import Path
        from PyQt6.QtGui import QPixmap
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        _COWBOY_PM.append(QPixmap(str(base / "logo" / COWBOY_SPRITE["file"])))
    sh, pm = COWBOY_SPRITE, _COWBOY_PM[0]
    if pm.isNull():
        return
    src = QRectF((frame % sh["cols"]) * sh["w"], (frame // sh["cols"]) * sh["h"], sh["w"], sh["h"])
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawPixmap(QRectF(0, 0, 78, 130), pm, src)


# ══════════════════════════════════════════════════════════════════════════════
# Miss Dawn: an elegant portrait of her (drawn for RetChat), 100 frames, logo/dawn_girl.png
# ══════════════════════════════════════════════════════════════════════════════
DAWN_SPRITE = {"file": "dawn_girl.png", "w": 180, "h": 234, "cols": 10, "fps": 12}


def _dawn_seq() -> list:
    """0-15 calm (breathing), 16-17 a blink, 18-41 her butterfly comes to her finger, 42-57 it sits there, 58-75 it flies
    off, 76-91 eyes closed, with the music, 92-99 a wink."""
    def two(a, b):
        return [i for i in range(a, b) for _ in (0, 1)]
    calm, blink = two(0, 16), [16, 17, 17, 16]
    return (calm + blink + calm + two(92, 96) + [96] * 4 + two(97, 100) + calm + blink
            + two(18, 42) + two(42, 58) * 3 + two(58, 76)
            + calm + blink + [16, 17, 17] + two(76, 92) * 3 + [17, 16] + calm + blink)


DAWN_SEQ = _dawn_seq()
_DAWN_PM: list = []


def draw_dawn(p: QPainter, now: float, seed: float):
    """Her picture in the 100 × 130 box."""
    if not _DAWN_PM:
        import sys
        from pathlib import Path
        from PyQt6.QtGui import QPixmap
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        _DAWN_PM.append(QPixmap(str(base / "logo" / DAWN_SPRITE["file"])))
    sh, pm = DAWN_SPRITE, _DAWN_PM[0]
    if pm.isNull():
        return
    i = DAWN_SEQ[int((now + seed * 43.0) * sh["fps"]) % len(DAWN_SEQ)]
    src = QRectF((i % sh["cols"]) * sh["w"], (i // sh["cols"]) * sh["h"], sh["w"], sh["h"])
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawPixmap(QRectF(0, 0, 100, 130), pm, src)


def otokex_step(now: float, seed: float) -> float:
    """Where she is in her routine, in steps (frames of OTOKEX_SEQ, with a fraction)."""
    return ((now + seed * 41.0) * OTOKEX_SPRITE["fps"]) % len(OTOKEX_SEQ)


def otokex_mood(step: float) -> str:
    i = OTOKEX_SEQ[int(step)]
    return "glare" if i < 14 else "puff" if i < 30 else "shout" if i < 38 else "hmph" if i < 50 else "cool" if i < 64 else \
        "smile" if i < 78 else "laugh" if i < 86 else "wave"


def otokex_heat(step: float) -> float:
    """How red the message is right now, 0–1: rises while her cheeks fill up, cools down after she shouted."""
    a = OTOKEX_SEQ.index(14)
    if step < a:
        return 0.0
    if step < OTOKEX_SHOUT:
        return (step - a) / (OTOKEX_SHOUT - a) * 0.8
    k = (step - OTOKEX_SHOUT) / 30.0
    return 1.0 if k < 0.5 else max(0.0, 1.0 - (k - 0.5) * 2.0)


def draw_otokex(p: QPainter, now: float, seed: float):
    """Her picture in the 100 × 130 box."""
    if not _OTOKEX_PM:
        import sys
        from pathlib import Path
        from PyQt6.QtGui import QPixmap
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        _OTOKEX_PM.append(QPixmap(str(base / "logo" / OTOKEX_SPRITE["file"])))
    sh, pm = OTOKEX_SPRITE, _OTOKEX_PM[0]
    if pm.isNull():
        return
    i = OTOKEX_SEQ[int(otokex_step(now, seed))]
    src = QRectF((i % sh["cols"]) * sh["w"], (i // sh["cols"]) * sh["h"], sh["w"], sh["h"])
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawPixmap(QRectF(0, 0, 100, 130), pm, src)
