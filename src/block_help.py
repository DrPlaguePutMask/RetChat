"""The chat theme's own character helps: it tries to free what is blocked (block_art.py draws that).

It runs in from the left once the lock has landed, pulls at the chain, jumps on the lock or hits it, rests, tries again,
and pulls without a break in the last seconds – then the chain snaps, it tumbles back and both are happy.

Any theme pack with a character that walks messages (a mover with a routine) has a helper; its states (walk, run, jump,
idle, happy, swipe …) are used as far as it has them.  hamid_scorpion's theme sends his own figure with its lightning.
What happens when only depends on the time and the length of the block, so a longer block just goes on."""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen

SIZE = 68.0                      # how tall a helper is, in block_art's units
HOME = -99.0                     # where it stands, left of the blocked thing
COMES, THERE = 0.85, 1.45        # it runs in between these seconds
LAST = 2.6                       # seconds of pulling right before the end
PLAN = (("pull", 2.3), ("hit", 1.15), ("rest", 1.0), ("hit", 1.15), ("pull", 2.0), ("rest", 1.2))


def step_at(t: float, left: float, pulls: bool = True) -> Tuple[str, float, float]:
    """(what it does, seconds into it, how long that takes) at *t* seconds, with *left* seconds to go."""
    if t < COMES:
        return "away", t, COMES
    if t < THERE:
        return "come", t - COMES, THERE - COMES
    if pulls:                                            # from here on it pulls until the end …
        final = max(THERE, t + left - LAST)
    else:                                                # … or tries twice more, and is back on its feet in time
        final = t + left - 1.15 * max(0, min(2, int((t + left - THERE) / 1.15 + 1e-6)))
    if t >= final:
        return ("pull" if pulls else "hit"), (t - final) if pulls else (t - final) % 1.15, 99.0 if pulls else 1.15
    at, i = THERE, 0
    while True:
        what, takes = PLAN[i % len(PLAN)]
        if what == "pull" and not pulls:
            what, takes = "hit", 1.15
        if at + takes > final:                           # no time for this one any more: a breath, then the last pull
            return "rest", t - at, max(0.1, final - at)
        if t < at + takes:
            return what, t - at, takes
        at, i = at + takes, i + 1


class Helper:
    """A theme's character."""
    flies = False
    bolt = False

    def draw(self, p: QPainter, states: tuple, t: float, x: float, foot: float, face: int = 1, rot: float = 0.0,
             sx: float = 1.0, sy: float = 1.0):
        raise NotImplementedError

    def warm(self) -> bool:
        """Load one more of its pictures (called before it is needed). → is there anything left?"""
        return False


class PackHelper(Helper):
    STATES = ("run", "walk", "idle", "jump", "swipe", "stomp", "huff", "sit", "fall", "happy", "dance", "laugh", "thumbs")

    def __init__(self, pack: dict, mover: dict):
        self.pack, self.m = pack, mover
        self.states = mover.get("states") or {}
        art = self.states.get("walk") or mover["art"]
        self.flies = "fly" in str(art.get("sheet") or art.get("image") or (art.get("frames") or [""])[0]).lower()
        self._cold: List[str] = [s for s in self.STATES if s in self.states] or [""]

    def warm(self) -> bool:
        import characters as ch
        import pack_render as pr
        if self._cold:
            pr.pixmap(self.pack, ch.state_art(self.m, self._cold.pop(0) or "idle"), 0.0, SIZE, SIZE)
        return bool(self._cold)

    def draw(self, p, states, t, x, foot, face=1, rot=0.0, sx=1.0, sy=1.0):
        import characters as ch
        import pack_render as pr
        state = next((s for s in states if s in self.states), states[-1])
        art = ch.state_art(self.m, state)
        pm = pr.pixmap(self.pack, art, pr._art_time(art, t) if not art.get("loop", True) else t, SIZE, SIZE)
        if pm is None or pm.isNull():
            return
        w, h = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(x, foot)
        p.rotate(rot)
        if (face < 0) == (self.m.get("face", "right") == "right"):
            p.scale(-1, 1)
        p.scale(sx, sy)
        p.drawPixmap(QPointF(-w / 2, -h), pm)
        p.restore()


class HamidHelper(Helper):
    """hamid_scorpion's figure: it stands there and lets its green lightning do the work."""
    bolt = True

    def draw(self, p, states, t, x, foot, face=1, rot=0.0, sx=1.0, sy=1.0):
        import streamer_art as sa
        strong = 1.0 if states[0] in ("swipe", "run") else 0.25
        p.save()
        p.translate(x, foot)
        p.rotate(rot * 0.4)
        p.scale(-sx if face < 0 else sx, sy)
        sa.draw_hamid(p, QRectF(-SIZE / 2, -SIZE * 1.12, SIZE, SIZE * 1.12), t, 0.3, strong)
        p.restore()


def of_theme(style) -> Optional[Helper]:
    """The helper of the current chat theme, None when it has no character."""
    import packs
    import theme_look
    fx = getattr(style, "theme_fx", "none") or "none"
    if packs.is_pack_fx(fx):
        pk, th = packs.pack_of_fx(fx), packs.theme_of_fx(fx) or {}
        mv = next((m for m in (th.get("background") or {}).get("movers") or [] if m.get("routine")), None)
        return PackHelper(pk, mv) if pk and mv else None
    return HamidHelper() if theme_look.key_of(style) == "scorpion" else None


# ── what it does ──────────────────────────────────────────────────────────────
def _s(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Scene:
    """Where the helper is right now and what the blocked thing feels of it."""

    def __init__(self, helper: Helper, icon: str, t: float, left: float, gone: Optional[float], floor: float, top: float,
                 grip: QPointF):
        """*floor*: y it stands on, *top*: y of the blocked thing's upper edge, *grip*: where it holds the chain."""
        self.h, self.t = helper, t
        self.floor = floor
        self.pull, self.hit = 0.0, 0.0                   # 0…1: tilts the thing / shakes it
        self.rope: Optional[QPointF] = None              # the chain ends here while it pulls
        self.sweat = self.dust = self.spark = 0.0
        self.x, self.y, self.rot, self.face, self.sx, self.sy = HOME, floor, 0.0, 1, 1.0, 1.0
        self.alpha, self.states, self.time = 1.0, ("idle",), t
        self.grip, self.shot = grip, 0.0
        pulls = icon != "power"
        self.spin = 0.0                                  # turning over in the air, around its middle
        if gone is not None:
            if t - gone < THERE:                         # the block was too short, it never got here
                self.alpha = 0.0
            self._end(gone, pulls, t)
            return
        what, s, takes = step_at(t, left, pulls)
        q = min(1.0, s / takes)
        if what == "away":
            self.alpha = 0.0
        elif what == "come":
            self.x = HOME - 78 * (1 - q)
            self.alpha, self.states = _s(q * 2.2), ("run", "walk")
        elif what == "pull":
            on = _s(s / 0.25) * (1 - _s((s - takes + 0.25) / 0.25))
            jerk = 0.5 + 0.5 * math.sin(s * 11)
            hard = 1.0 if takes > 50 else 0.75
            self.pull = on * (0.45 + 0.55 * jerk) * hard
            self.x = HOME - (4 + 5 * jerk) * on
            self.face, self.states = -1, ("run", "walk")
            self.rot = -9 * on * jerk
            self.rope = QPointF(self.x + 15, self.floor - SIZE * (0.40 if not helper.flies else 0.62)) if on > 0.3 else None
            self.dust = 0.0 if helper.flies or helper.bolt else on
            self.sweat = on
            if helper.bolt:                              # it stays where it is and makes the lock glow
                self.x, self.face, self.rot, self.rope = HOME + 4, 1, 0.0, None
                self.shot, self.states = on, ("swipe",)
            self.time = t * 1.35
        elif what == "hit":
            self._hit(s, q, top, helper)
        else:                                            # rest: out of breath
            puff = math.sin(s * 9)
            self.states, self.time = ("huff", "idle", "sit"), s
            self.sx, self.sy = 1 - 0.02 * puff, 1 + 0.035 * puff
            self.sweat = 1.0

    def _hit(self, s: float, q: float, top: float, helper: Helper):
        if helper.bolt:
            self.shot = 1.0 if 0.25 < q < 0.75 else 0.0
            self.hit, self.states = self.shot, ("swipe",)
            return
        own = getattr(helper, "states", {})
        if "swipe" in own or "stomp" in own:             # it has its own way to hit: up close, twice
            near = _s(q / 0.18) * (1 - _s((q - 0.84) / 0.16))
            self.x = HOME + 30 * near
            self.states, self.time = ("swipe", "stomp"), max(0.0, s - 0.12)
            for at in (0.42, 0.70):
                self.hit = max(self.hit, 1 - abs(q - at) / 0.10)
        else:                                            # it leaps on the lock and back
            land = 0.42
            if q < land:
                k = q / land
                self.x = HOME + (0 - HOME) * k
                self.y = self.floor + (top + 8 - self.floor) * k - 62 * math.sin(math.pi * k) * (1 - 0.35 * k)
                self.states, self.time = ("jump", "run"), s
            elif q < 0.58:
                k = (q - land) / 0.16
                self.x, self.y = 0.0, top + 8 + 5 * math.sin(math.pi * k)
                self.sx, self.sy = 1 + 0.16 * math.sin(math.pi * k), 1 - 0.18 * math.sin(math.pi * k)
                self.states = ("sit", "idle")
                self.hit = math.sin(math.pi * min(1.0, k * 1.05))
            else:
                k = (q - 0.58) / 0.42
                self.x = HOME * k
                self.y = top + 8 + (self.floor - top - 8) * k * k - 30 * math.sin(math.pi * k)
                self.states, self.time, self.face = ("fall", "jump", "run"), s, 1
        self.hit = max(0.0, self.hit)
        self.spark = self.hit

    def _end(self, g: float, pulls: bool, t: float):
        self.time = g
        if not pulls:                                    # the PC went to sleep after all
            self.states = ("sit", "idle")
            self.sy = 1 - 0.05 * _s(g / 0.5)
            return
        if g < 0.42 and not self.h.bolt:                 # the chain snaps, it tumbles back
            k = g / 0.42
            self.x = HOME - 26 * math.sin(math.pi * k * 0.5) + 26 * _s((k - 0.6) / 0.4)
            self.y = self.floor - 20 * math.sin(math.pi * k)
            self.spin, self.states, self.face = -360 * _s(k), ("fall", "jump", "run"), -1
            return
        q = g - 0.42
        self.x = HOME + 14 * _s(q / 0.3)
        self.y = self.floor - 17 * abs(math.sin(q * 6.6)) * (0 if self.h.bolt and q < 0 else 1)
        self.states, self.time = ("happy", "dance", "laugh", "thumbs", "idle"), t

    # ── drawing ──
    def paint(self, p: QPainter):
        if self.alpha <= 0.01:
            return
        p.save()
        p.setOpacity(p.opacity() * self.alpha)
        lift = max(0.0, self.floor - self.y)
        hover = 0.0
        if self.h.flies and self.states[0] not in ("sit", "happy"):
            hover = 15 + 4 * math.sin(self.t * 5)
        p.setPen(Qt.PenStyle.NoPen)
        k = 1 - min(0.6, (lift + hover) / 90)
        p.setBrush(QColor(0, 0, 0, int(80 * k)))
        p.drawEllipse(QPointF(self.x, self.floor + 5), 24 * k, 4.4 * k)
        if self.dust > 0.05:                             # little clouds behind its feet
            for i in range(3):
                q = (self.t * 2.3 + i / 3) % 1.0
                p.setBrush(QColor(255, 255, 255, int(150 * (1 - q) * self.dust)))
                p.drawEllipse(QPointF(self.x + 14 + 24 * q, self.floor - 1 - 9 * q), 2.5 + 5 * q, 2.0 + 4 * q)
        if self.spin:
            p.translate(self.x, self.y - hover - SIZE / 2)
            p.rotate(self.spin)
            p.translate(-self.x, -self.y + hover + SIZE / 2)
        self.h.draw(p, self.states, self.time, self.x, self.y - hover, self.face, self.rot, self.sx, self.sy)
        if self.sweat > 0.3 and not self.spin:
            from block_art import _sweat
            _sweat(p, self.x - 22, self.floor - hover - SIZE * 0.92, self.t + 0.3)
        p.restore()

    def paint_shot(self, p: QPainter, target: QPointF):
        """hamid's lightning, from his hand to the lock (over everything)."""
        if self.shot < 0.2:
            return
        import random
        import streamer_art as sa
        rnd = random.Random(int(self.t * 22))
        for _ in range(2):
            sa.lightning(p, self.x + 16, self.floor - SIZE * 0.62, target.x() + rnd.uniform(-7, 7),
                         target.y() + rnd.uniform(-6, 6), rnd, sa.GREEN, 2.0, 6, self.shot)

    def paint_spark(self, p: QPainter, x: float, y: float):
        """Bang: a comic star where it hits."""
        if self.spark < 0.35:
            return
        path = QPainterPath()
        r = 15 * self.spark
        for i in range(16):
            a = i * math.pi / 8 + self.t
            d = r if i % 2 == 0 else r * 0.5
            q = QPointF(x + d * math.cos(a), y + d * math.sin(a))
            path.lineTo(q) if i else path.moveTo(q)
        path.closeSubpath()
        p.setPen(QPen(QColor("#1b1d2a"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor("#ffe45c"))
        p.drawPath(path)
