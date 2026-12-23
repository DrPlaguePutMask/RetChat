"""Moving and sizing a video on the stream with the mouse (the picture at the top of a gift donation's window).

The own place of a video (media_pos "custom") is its middle, as parts of the screen (0 … 1), and its size: % of the
biggest that fits on the screen, up to MOST (then its edges are off the screen).  Everything here is counted on a screen
of any size, the caller chooses it.  Only geometry, no windows: easy to test."""

from __future__ import annotations

from typing import List, Tuple

from PyQt6.QtCore import QPointF, QRectF

LEAST, MOST = 5, 200
SNAP = 0.014                                             # so near (part of the screen's width) it sticks to an edge or the middle


def fitting(full: QRectF, w: float, h: float) -> float:
    """The scale with which a w × h picture just fits."""
    return min(full.width() / w, full.height() / h)


def middle(full: QRectF, r: QRectF) -> Tuple[float, float]:
    c = r.center()
    return (max(0.0, min(1.0, (c.x() - full.x()) / full.width())), max(0.0, min(1.0, (c.y() - full.y()) / full.height())))


def _stick(lo: float, hi: float, a: float, b: float, near: float) -> Tuple[float, list]:
    """How far to push lo … hi so that an edge or its middle lies on that of a … b."""
    best, lines = near, []
    push = 0.0
    for have, want in (((lo + hi) / 2, (a + b) / 2), (lo, a), (hi, b)):
        if abs(want - have) < best:
            best, push, lines = abs(want - have), want - have, [want]
    return push, lines


def moved(full: QRectF, r: QRectF, d: QPointF, stick: bool = True) -> Tuple[Tuple[float, float], List[tuple]]:
    """*r* pulled by *d* → (its new middle, the lines it sticks to: ("x" / "y", where)).  The middle stays on the screen."""
    n, lines = r.translated(d), []
    if stick:
        near = full.width() * SNAP
        dx, xs = _stick(n.left(), n.right(), full.left(), full.right(), near)
        dy, ys = _stick(n.top(), n.bottom(), full.top(), full.bottom(), near)
        n.translate(dx, dy)
        lines = [("x", x) for x in xs] + [("y", y) for y in ys]
    return middle(full, n), lines


def resized(full: QRectF, r: QRectF, corner: str, to: QPointF, w: float, h: float,
            stick: bool = True) -> Tuple[int, Tuple[float, float]]:
    """The *corner* ("tl", "tr", "bl", "br") of *r* is pulled to *to*; the opposite corner stays → (size, middle)."""
    sx, sy = (1 if "r" in corner else -1), (1 if "b" in corner else -1)
    ax, ay = (r.left() if sx > 0 else r.right()), (r.top() if sy > 0 else r.bottom())
    k, near = fitting(full, w, h), full.width() * SNAP
    x, y = to.x(), to.y()
    if stick:
        for edge in (full.left(), full.right()):
            x = edge if abs(x - edge) < near else x
        for edge in (full.top(), full.bottom()):
            y = edge if abs(y - edge) < near else y
    s = max((x - ax) * sx / w, (y - ay) * sy / h) / k * 100
    size = max(LEAST, min(MOST, round(s)))
    nw, nh = w * k * size / 100, h * k * size / 100
    return size, middle(full, QRectF(ax if sx > 0 else ax - nw, ay if sy > 0 else ay - nh, nw, nh))
