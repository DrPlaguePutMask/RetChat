"""The lettering "sausage" (media_names.LETTERINGS): every letter is laid out of grilled sausages.

font/sausage.ttf is RetChat's bold font (font/names.ttf) with round strokes instead of its shapes; font/sausage.json holds the
centre lines of the same strokes, letter by letter.  :func:`words` places them for one line of text – Persian letters that are
joined become one long sausage – and works out the grill marks, the light on top and the tied tips.  Its result is plain numbers
in 1/1000 of the letters' size, so the window (:func:`draw`) and the OBS page (obs_names.py) draw exactly the same picture.

They can be soft: then a name wobbles like jelly when it lands and goes on dancing a little (:func:`move`).  For that every piece is
drawn once, and only its picture is bent in thin strips (:class:`Soft`)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QTextLayout, QTransform

R = 72                                                            # half a sausage's thickness (font/sausage.json is made for it)
LIGHT = (-0.32, -0.95)                                            # where the light comes from
# the round body: from the dark edge to the bright top – (how wide, how far towards the light, colour), in parts of R
BODY = [(1.0, 0.0, "#741b07"), (0.94, 0.02, "#8d260a"), (0.87, 0.05, "#a8330f"), (0.79, 0.09, "#c04216"), (0.70, 0.13, "#d2501c"),
        (0.60, 0.17, "#e05d23"), (0.50, 0.21, "#ea6a2b"), (0.40, 0.25, "#f27836"), (0.30, 0.29, "#f88746"), (0.20, 0.32, "#fc9759"),
        (0.11, 0.34, "#ffa96f")]
def _between(a: tuple, b: tuple) -> tuple:
    mix = (round((int(a[2][i:i + 2], 16) + int(b[2][i:i + 2], 16)) / 2) for i in (1, 3, 5))
    return round((a[0] + b[0]) / 2, 3), round((a[1] + b[1]) / 2, 3), "#%02x%02x%02x" % tuple(mix)


FINE = [s for a, b in zip(BODY, BODY[1:]) for s in (a, _between(a, b))] + BODY[-1:]         # twice the shades, for big letters
MARKS = [(0.70, "rgba(70,18,4,0.26)"), (0.48, "rgba(48,13,5,0.55)"), (0.28, "rgba(32,8,4,0.60)")]
SHINE = [(0.42, "rgba(255,226,196,0.28)"), (0.21, "rgba(255,250,240,0.90)")]
GAP = (0.12, "#360d04")                                           # the thin dark line where one sausage lies on another
SLICE = [(1.0, "#5a1405"), (0.88, "#b23a13"), (0.74, "#ee8a5a"), (0.62, "#f6a67c")]       # dots: a slice, from the skin inwards
FAT = [(25, 0.36, 0.12), (150, 0.34, 0.10), (262, 0.38, 0.13), (90, 0.08, 0.08)]          # its spots: angle, distance, size
SPOT = "#ffd3b4"
KNOT = (0.36, 1.13)                                               # a tied tip: its size, how far from the end

_table: Optional[dict] = None


def _strokes(folder: Path) -> dict:
    global _table
    if _table is None:
        try:
            _table = json.loads((folder / "sausage.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _table = {}
    return _table


# ── one line of text → sausages ───────────────────────────────────────────────
def words(text: str, font, folder: Path, rtl: bool = False) -> Optional[dict]:
    """{"box": [left, top, right, bottom], "p": [pieces in reading order]} around the middle of the words on their line.
    A piece is a letter, or Persian letters that are joined: {"box": …, "layers": [{"b": bodies, "k": tips, "m": marks,
    "g": shine}], "d": slices, "s": other shapes}.  None = the strokes are missing (then: the font's plain letters)."""
    table = _strokes(folder)
    if not table:
        return None
    lay = QTextLayout(text, font)
    lay.beginLayout()
    line = lay.createLine()
    lay.endLayout()
    k, up = 1000 / font.pixelSize(), line.ascent()
    mid = line.horizontalAdvance() * k / 2
    found = []                                                    # letter by letter: [strokes, slices, other shapes]
    for run in lay.glyphRuns():
        raw = run.rawFont()
        ours = raw.familyName() == font.family()
        for g, at, wide in zip(run.glyphIndexes(), run.positions(), raw.advancesForGlyphIndexes(run.glyphIndexes())):
            x, y = at.x() * k - mid, (at.y() - up) * k
            strokes, new = table.get(str(g)) if ours else None, [[], [], []]
            if strokes is None:                                   # a letter from another font: its own shape
                path = QTransform().translate(x, y).scale(k, k).map(raw.pathForGlyph(g))
                new[2] = [[round(v) for q in p for v in (q.x(), q.y())] for p in path.toSubpathPolygons() if p.count() > 2]
            for s in strokes or []:
                pts = [(s[i] + x, s[i + 1] + y) for i in range(1, len(s) - 1, 2)]
                if s[0] == "d":
                    new[1].append((*pts[0], s[3]))
                else:
                    new[0].append((s[0], pts))
            if any(new):
                found.append((new, _box(*new), wide.x() < 0.5))
    pieces = _pieces(found)
    dense = [[q for _kind, p in lines for q in _dense(p)] for (lines, _d, _s), _b in pieces]
    out = []
    for n, ((lines, dots, shapes), box) in enumerate(pieces):
        others = [q for m, (_new, b) in enumerate(pieces) if m != n and _boxes(b, box, R) for q in dense[m]]
        layers = []
        for level in _levels(lines, dots, others):
            L = {"b": [], "k": [], "m": [], "g": []}
            for kind, p, tips in level:
                _sausage(L, kind, p, tips)
            layers.append(L)
        out.append({"box": [round(v) for v in box], "layers": layers, "d": [[round(v) for v in d] for d in dots], "s": shapes})
    out.sort(key=lambda w: w["box"][0] + w["box"][2], reverse=rtl)
    return {"box": [f(w["box"][i] for w in out) if out else 0 for i, f in enumerate((min, min, max, max))], "p": out}


def _box(lines, dots, shapes) -> list:
    xs = [v for _k, p in lines for x, _y in p for v in (x - R, x + R)] + [v for x, _y, r in dots for v in (x - r, x + r)]
    ys = [v for _k, p in lines for _x, y in p for v in (y - R, y + R)] + [v for _x, y, r in dots for v in (y - r, y + r)]
    for p in shapes:
        xs, ys = xs + p[::2], ys + p[1::2]
    return [min(xs), min(ys), max(xs), max(ys)]


def _pieces(found: list) -> list:
    """Letters that are joined, and accents with their letter, belong together: [([strokes, slices, shapes], box)…]"""
    ends = [[p[-e] for kind, p in new[0] if len(kind) == 2 for e in (0, 1) if kind[e] == "E"] for new, _b, _m in found]
    home = list(range(len(found)))

    def top(i: int) -> int:
        while home[i] != i:
            i = home[i]
        return i
    for i, (_new, box, mark) in enumerate(found):
        if mark:
            letters = [j for j, f in enumerate(found) if not f[2]]
            if letters:
                home[top(i)] = top(min(letters, key=lambda j: abs(found[j][1][0] + found[j][1][2] - box[0] - box[2])))
            continue
        for j in range(i + 1, len(found)):
            if ends[i] and ends[j] and any(_meet(a, b) for a in ends[i] for b in ends[j]):
                home[top(j)] = top(i)
    out: dict = {}
    for i, (new, _b, _m) in enumerate(found):
        old = out.setdefault(top(i), [[], [], []])
        for a, b in zip(old, new):
            a += b
    return [([_join(lines), dots, shapes], _box(lines, dots, shapes)) for lines, dots, shapes in out.values()]


def _meet(a, b) -> bool:
    return abs(a[0] - b[0]) < 30 and abs(a[1] - b[1]) < 40


def _join(lines: list) -> list:
    """Persian letters that are joined: their strokes meet at the letters' edges and become one."""
    out = []
    for kind, p in lines:
        while "E" in kind:
            for i, (kind2, q) in enumerate(out):
                ends = [(a, b) for a in (0, 1) if kind[a] == "E" for b in (0, 1) if kind2[b] == "E"
                        and _meet(p[-a], q[-b])]
                if ends:
                    a, b = ends[0]
                    p = (p if a else p[::-1])[:-1] + (q[::-1] if b else q)[1:]
                    kind = kind[1 - a] + kind2[1 - b]
                    del out[i]
                    break
            else:
                break
        out.append((kind, p))
    return out


def _levels(lines: list, dots: list, others: list) -> list:
    """Sausages that touch lie on different levels, so each level is drawn in one go.  A stroke that ends on another one
    ("J") lies under it.  *others*: points of the letters around, where a tied tip has no room."""
    near, items = 2 * R + 20, []
    for kind, p in sorted(lines, key=lambda s: "J" not in s[0]):
        xs, ys = [q[0] for q in p], [q[1] for q in p]
        items.append((kind, p, (min(xs), min(ys), max(xs), max(ys)), _dense(p)))
    levels, at = [], []
    for n, (kind, p, box, dense) in enumerate(items):
        close = [i for i in range(len(items)) if i != n and _boxes(items[i][2], box, near)]
        least, taken = 0, set()
        for i in close:
            if i < n and _touch(items[i][3], dense, near):
                taken.add(at[i])
                if "J" in items[i][0] and "J" not in kind:
                    least = max(least, at[i] + 1)
        level = next(v for v in range(least, len(items) + 1) if v not in taken)
        at.append(level)
        while len(levels) <= level:
            levels.append([])
        tips = []
        for e in (0, 1):
            if kind != "o" and kind[e] == "F":
                (x, y), (x2, y2) = (p[0], p[1]) if e == 0 else (p[-1], p[-2])
                d = math.hypot(x - x2, y - y2) or 1
                kx, ky = x + (x - x2) / d * R * KNOT[1], y + (y - y2) / d * R * KNOT[1]
                room = others + [q for i in close for q in items[i][3]] + [q for q in dense if math.hypot(q[0] - x, q[1] - y) > 2.2 * R]
                if (all(abs(q[0] - kx) > 1.9 * R or math.hypot(q[0] - kx, q[1] - ky) > 1.9 * R for q in room)
                        and all(math.hypot(q[0] - kx, q[1] - ky) > q[2] + 0.8 * R for q in dots)):
                    tips.append((kx, ky))
        levels[level].append((kind, p, tips))
    return [v for v in levels if v]


def _boxes(a, b, near) -> bool:
    return a[0] - near < b[2] and b[0] - near < a[2] and a[1] - near < b[3] and b[1] - near < a[3]


def _touch(a, b, near) -> bool:
    return any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < near * near for p in a for q in b)


def _dense(p: list) -> list:
    out = []
    for (x, y), (u, v) in zip(p, p[1:]):
        n = max(1, int(math.hypot(u - x, v - y) / 90))
        out += [(x + (u - x) * i / n, y + (v - y) * i / n) for i in range(n)]
    return out + [p[-1]]


def _sausage(L: dict, kind: str, p: list, tips: list):
    """The body, tips, grill marks and shine of one sausage."""
    d = [0.0]
    for a, b in zip(p, p[1:]):
        d.append(d[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total, i = d[-1], 0

    def at(s: float) -> Tuple[float, float, float, float]:
        nonlocal i
        i = 0 if s < d[i] else i
        while i < len(d) - 2 and d[i + 1] < s:
            i += 1
        (x, y), (u, v), n = p[i], p[i + 1], (d[i + 1] - d[i]) or 1
        f = (s - d[i]) / n
        return x + (u - x) * f, y + (v - y) * f, (u - x) / n, (v - y) / n

    L["b"].append(_flat(p))
    L["k"] += [[round(x), round(y)] for x, y in tips]
    n = max(1, round((total + 0.5 * R) / (2.75 * R)))
    for m in range(n):                                            # they run slanted around the sausage
        x, y, tx, ty = at((m + 0.5) * total / n)
        L["m"].append(_flat([(x + (tx * a - ty * b) * R, y + (ty * a + tx * b) * R) for a, b in ((-0.42, -0.72), (0.2, 0), (0.42, 0.72))]))
    if total < 0.8 * R:
        return
    # the light: beside the middle where the sausage lies across it, broken once in a while
    parts = max(1, round(total / (10 * R)))
    for m in range(parts):
        a, b = total * (m + 0.1) / parts, total * (m + 0.9) / parts
        for s, e in ((a, a + (b - a) * 0.66), (a + (b - a) * 0.86, b)):
            steps = max(1, round((e - s) / 60))
            L["g"].append(_flat([(q[0] + LIGHT[0] * 0.45 * R, q[1] + LIGHT[1] * 0.45 * R)
                                 for q in (at(s + (e - s) * j / steps) for j in range(steps + 1))]))


def _flat(p: list) -> List[int]:
    return [round(v) for q in p for v in q]


# ── drawing in the window (the same in obs_names.py: nmSausage) ───────────────
def curve(paths: List[List[int]]) -> QPainterPath:
    """Smooth lines through the points."""
    out = QPainterPath()
    for p in paths:
        out.moveTo(p[0], p[1])
        for i in range(2, len(p) - 4, 2):
            out.quadTo(p[i], p[i + 1], (p[i] + p[i + 2]) / 2, (p[i + 1] + p[i + 3]) / 2)
        if len(p) > 4:
            out.quadTo(p[-4], p[-3], p[-2], p[-1])
        else:
            out.lineTo(p[2], p[3])
    return out


def _pen(color, width: float) -> QPen:
    return QPen(color if isinstance(color, QColor) else _color(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin)


def _strokes_of(p: QPainter, paths: List[QPainterPath], color: str, width: float, up: float = 0.0):
    """*up*: moved that far towards the light."""
    p.setPen(_pen(color, width))
    p.translate(LIGHT[0] * up, LIGHT[1] * up)
    for path in paths:
        p.drawPath(path)
    p.translate(-LIGHT[0] * up, -LIGHT[1] * up)


def _color(s: str) -> QColor:
    if s.startswith("#"):
        return QColor(s)
    r, g, b, a = s[5:-1].split(",")
    c = QColor(int(r), int(g), int(b))
    c.setAlphaF(float(a))
    return c


def _round(p: QPainter, x: float, y: float, r: float, color):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color if isinstance(color, QColor) else _color(color))
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(Qt.BrushStyle.NoBrush)


def outside(w: dict, wide: float) -> QPainterPath:
    """Everything the words cover, *wide* bigger all around: for the edges and the glow."""
    from PyQt6.QtGui import QPainterPathStroker
    s = QPainterPathStroker()
    s.setCapStyle(Qt.PenCapStyle.RoundCap)
    s.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    s.setWidth(2 * (R + wide))
    layers = [L for q in w["p"] for L in q["layers"]]
    out = s.createStroke(curve([b for L in layers for b in L["b"]]))
    out.setFillRule(Qt.FillRule.WindingFill)
    for r, rounds in ((KNOT[0] * R + wide, [k for L in layers for k in L["k"]]), (wide, [d for q in w["p"] for d in q["d"]])):
        for q in rounds:
            out.addEllipse(QPointF(q[0], q[1]), r + (q[2] if len(q) > 2 else 0), r + (q[2] if len(q) > 2 else 0))
    shapes = [v for q in w["p"] for v in q["s"]]
    if shapes:
        shape = _shape(shapes)
        s.setWidth(2 * wide)
        out.addPath(s.createStroke(shape).united(shape))
    return out


def _shape(polygons: list) -> QPainterPath:
    out = QPainterPath()
    out.setFillRule(Qt.FillRule.WindingFill)
    for p in polygons:
        out.moveTo(p[0], p[1])
        for i in range(2, len(p), 2):
            out.lineTo(p[i], p[i + 1])
        out.closeSubpath()
    return out


def body(px: float) -> list:
    """Small sausages need fewer shades (*px*: half a sausage in pixels)."""
    return FINE if px >= 16 else BODY if px >= 9 else BODY[::2] if px >= 3.5 else BODY[::5]


def draw(p: QPainter, w: dict, px: float):
    """The sausages of *w*, without their edges; *p* counts in 1/1000 of the letters' size."""
    for piece in w["p"]:
        _draw(p, piece, px)


def _draw(p: QPainter, w: dict, px: float):
    p.setBrush(Qt.BrushStyle.NoBrush)
    if w["s"]:
        shape = _shape(w["s"])
        p.save()
        p.setClipPath(shape)
        p.fillPath(shape, _color(BODY[-3][2]))
        for i in range(7, -1, -2):
            p.setPen(_pen(BODY[i][2], 14 + 14 * i))
            p.drawPath(shape)
        p.restore()
    for L in w["layers"]:
        lines, marks, shine = ([curve([q]) for q in L[key]] for key in "bmg")      # one by one: Qt is much slower with all in one
        for x, y in L["k"]:
            _round(p, x, y, (KNOT[0] + GAP[0]) * R, GAP[1])
        _strokes_of(p, lines, GAP[1], 2 * R * (1 + GAP[0]))
        for x, y in L["k"]:
            for k, c in ((1, BODY[2][2]), (0.7, BODY[6][2])):
                _round(p, x + LIGHT[0] * (1 - k) * 0.3 * R, y + LIGHT[1] * (1 - k) * 0.3 * R, KNOT[0] * R * k, c)
        for wide, off, c in body(px):
            _strokes_of(p, lines, c, 2 * R * wide, off * R)
        for wide, c in MARKS:
            _strokes_of(p, marks, c, R * wide)
        for wide, c in SHINE:
            _strokes_of(p, shine, c, R * wide)
    for x, y, r in w["d"]:
        for k, c in SLICE:
            _round(p, x, y, r * k, c)
        for a, far, big in FAT:
            _round(p, x + r * far * math.cos(math.radians(a)), y - r * far * math.sin(math.radians(a)), r * big, SPOT)
        p.setPen(_pen(SHINE[1][1], r * 0.13))
        p.drawArc(QRectF(x - r * 0.8, y - r * 0.8, r * 1.6, r * 1.6), 95 * 16, 60 * 16)


# ── how they move (the same in obs_names.py: nmMove, nmSoft) ──────────────────
MOST = 24                                                         # a line of more pieces stands still: too much to bend, and to read


def moves(w: Optional[dict]) -> bool:
    """Only when the style asks for it ("move": "jelly", see media_names.build)."""
    return bool(w) and bool(w.get("move")) and 0 < len(w["p"]) <= MOST


def move(i: int, u: float) -> Tuple[float, float, float, float, float]:
    """Piece number *i*, *u* seconds after the words have landed → how far it bends, how flat it is, how high it hops, how many
    degrees it turns, and where the wave in a long piece is."""
    if u <= 0:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    a, dance = u * 5.6 - i * 0.75, max(0.0, min(1.0, (u - 0.25) / 0.9))
    jelly = math.exp(-u * 3.2) * math.sin(u * 17 - i * 0.55) * min(1.0, u / 0.05)
    flat = 0.30 * math.exp(-u * 4) * math.cos(u * 19 - i * 0.3) * min(1.0, u / 0.05)
    return (0.55 * jelly + 0.30 * dance * math.sin(a), flat + 0.035 * dance * math.cos(2 * a), 0.022 * dance * abs(math.sin(a)),
            2.5 * jelly + 2.6 * dance * math.sin(a), a)


class Soft:
    """The pieces of one line, ready to be bent."""

    def __init__(self, w: dict, size: float, edges: list):
        """*size*: of the letters, in pixels.  *edges*: [(how wide, how far down, colour)…] in parts of the size, the outer first."""
        self.size, self.pieces = size, []
        k, pad = size / 1000, size * 0.12
        for q in w["p"]:
            a, b, c, d = (v * k for v in q["box"])
            left, top = math.floor(a - pad), math.floor(b - pad)
            wide, high = math.ceil(c + pad) - left, math.ceil(d + pad) - top
            pics = []
            for body_ in (False, True):
                img = QImage(wide, high, QImage.Format.Format_ARGB32_Premultiplied)
                img.fill(Qt.GlobalColor.transparent)
                p = QPainter(img)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.translate(-left, -top)
                p.scale(k, k)
                if body_:
                    _draw(p, q, R * k)
                else:
                    for out, down, colour in edges:
                        p.fillPath(outside({"p": [q]}, out * 1000).translated(0, down * 1000), colour)
                p.end()
                pics.append(img)
            self.pieces.append((pics, left, top, wide, high, (a + c) / 2, c - a > 1.45 * (d - b)))

    def paint(self, p: QPainter, u: float):
        """*p* stands in the middle of the words, on their line."""
        z, base, plans = self.size, p.transform(), []
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)  # the strips stand side by side: soft edges would show
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for i, (_pics, left, top, wide, high, mid, rope) in enumerate(self.pieces):
            bend, flat, hop, turn, wave = move(i, u)
            t = QTransform().translate(mid, -hop * z).rotate(turn).scale(1 + flat * 0.7, 1 - flat)
            strips = []
            if rope:                                              # a long piece: a wave runs through it
                n = max(4, min(14, round(wide / z * 7)))
                f = [bend * z * 0.21 * math.sin(wave + math.pi * 1.2 * j / n) for j in range(n + 1)]
                for j in range(n):
                    x, w = wide * j / n, wide / n
                    strips.append((QTransform(1, (f[j + 1] - f[j]) / w, 0, 1, left - mid + x, top + f[j]) * t * base, QRectF(x, 0, w, high)))
            else:                                                 # a tall one bends over, its foot stays
                n = max(2, min(9, math.ceil(abs(bend) * 14 * high / z)))
                f = [bend * z * 0.62 * -(v := (top + high * j / n) / z) * abs(v) for j in range(n + 1)]
                for j in range(n):
                    y, h = high * j / n, high / n
                    strips.append((QTransform(1, 0, (f[j + 1] - f[j]) / h, 1, left - mid + f[j], top + y) * t * base, QRectF(0, y, wide, h)))
            plans.append(strips)
        for body_ in (0, 1):                                      # all edges first, so no edge covers the next letter
            for (pics, *_), strips in zip(self.pieces, plans):
                for t, r in strips:
                    p.setTransform(t)
                    p.drawImage(QRectF(0, 0, r.width(), r.height()), pics[body_], r)
        p.setTransform(base)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
