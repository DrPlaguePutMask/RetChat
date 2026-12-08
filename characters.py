"""Characters that act on messages: a theme mover with "path": "routine" runs a list of steps when something
happens in chat (a special message, a trigger, a donation …) – e.g. run to the message, jump on top, sit there
while it scrolls, then walk away.  Data only; the OBS page runs the same rules (obs_chars.CHAR_JS).

Steps (each may also give "state": which animation to show, else a sensible one is picked):
    {"go": "target" | "offscreen" | "floor", "speed": 140}         walk on the floor (bottom of the chat)
    {"jump": "target" | "floor" | "next", "height": 50, "duration": 0.6, "at": 0.7}
    {"stay": 4, "at": 0.7}                                          sit on the target, following it as chat scrolls
    {"walk_top": 3, "speed": 60}                                    walk back and forth on top of the target
    {"hop_messages": 3, "height": 40, "duration": 0.55}             jump up from message to message
    {"peek": 2, "at": 0.8}                                          pop up from behind the target and sink again
    {"free": 2, "x": "mx + mw*p", "y": "my - sin(p*pi)*40"}         any path from formulas
    {"wait": 1}
A character that is still on screen at the end walks off; then it waits "cooldown" seconds.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Tuple

import motion_math as mm

STEP_KINDS = ("go", "jump", "stay", "walk_top", "hop_messages", "peek", "free", "wait")
TARGETS = ("self", "newest", "newest_special", "trigger", "event", "random")
WHEN = ("always", "new_message", "trigger", "event", "redeem", "follow", "sub", "gift", "donate", "raid", "notice",
        "special", "mod", "vip", "first", "me", "burst")
STATES_DEFAULT = {"go": "walk", "jump": "jump", "stay": "sit", "walk_top": "walk", "hop_messages": "jump",
                  "peek": "idle", "free": "walk", "wait": "idle"}
FALLBACK = {"run": "walk", "fall": "jump", "land": "idle", "sit": "idle", "react": "idle", "jump": "walk"}
NEEDS_TARGET = ("stay", "walk_top", "hop_messages", "peek")


def state_art(mover: dict, state: str) -> dict:
    """The art for a state, falling back run→walk, fall→jump, sit→idle … → the mover's own art."""
    states = mover.get("states") or {}
    seen = set()
    s = state
    while s and s not in seen:
        if s in states:
            return states[s]
        seen.add(s)
        s = FALLBACK.get(s)
    return states.get("idle") or mover["art"]


class Box:
    __slots__ = ("id", "x", "y", "w", "h", "kinds")

    def __init__(self, id_, x, y, w, h, kinds):
        self.id, self.x, self.y, self.w, self.h, self.kinds = id_, x, y, w, h, kinds


class Runner:
    """One routine character."""

    def __init__(self, mover: dict, seed: float):
        self.m = mover
        self.r = mover["routine"]
        self.size = float(mover["size"][0])
        self.seed = seed
        self.rnd = random.Random(int(seed * 1e6))
        self.active = False
        self.steps: List[dict] = []
        self.si = 0
        self.st0 = 0.0
        self.sx = self.sy = 0.0
        self.dx = self.dy = 0.0                           # destination of a go
        self.dur = 0.0
        self.x: Optional[float] = None
        self.y = 0.0
        self.face = 1.0
        self.state = "idle"
        self.target: Optional[object] = None
        self.cool = 0.0
        self.hops = 0
        self.clip: Optional[float] = None                 # peek: hide below this y
        self.left_off = False
        self.skip = False
        self.state_t0 = 0.0                               # when the current animation state began

    # ── starting ──────────────────────────────────────────────────────────────
    def trigger(self, kinds: set, msg_id, boxes: List[Box], now: float, W: float, H: float) -> bool:
        if self.active or now < self.cool or not (set(self.r["when"]) & kinds):
            return False
        if self.rnd.random() > self.r["chance"]:
            return False
        tgt = self._pick(msg_id, boxes)
        if tgt is None and any(st["kind"] in NEEDS_TARGET or st.get("arg") == "target" for st in self.r["steps"]):
            return False
        self._start(tgt, now, W, H, boxes)
        return True

    def _pick(self, msg_id, boxes: List[Box]):
        rule = self.r["target"]
        if not boxes:
            return None
        if rule == "self":
            return msg_id if any(b.id == msg_id for b in boxes) else None
        if rule == "newest":
            return boxes[0].id
        if rule == "random":
            return self.rnd.choice(boxes).id
        key = {"newest_special": "special", "trigger": "trigger", "event": "event"}[rule]
        return next((b.id for b in boxes if key in b.kinds), None)

    def _start(self, tgt, now, W, H, boxes=()):
        self.active, self.target, self.si = True, tgt, 0
        self.steps = list(self.r["steps"])
        self.left_off = False
        if self.x is None or self.x < -self.size or self.x > W + self.size:
            self.x = -self.size if self.rnd.random() < 0.5 else W + self.size
            self.y = H - 2
        self._begin(now, list(boxes), W, H)

    # ── helpers ───────────────────────────────────────────────────────────────
    def _box(self, boxes: List[Box]) -> Optional[Box]:
        return next((b for b in boxes if b.id == self.target), None)

    def _top(self, b: Box, at: float) -> Tuple[float, float]:
        s = self.size
        return b.x + max(s / 2, min(b.w - s / 2, b.w * at)), b.y

    def _begin(self, now: float, boxes: List[Box], W: float, H: float):
        """Start step si (pick its target, work out how long it takes)."""
        self.st0, self.sx, self.sy = now, self.x, self.y
        self.clip = None
        self.skip = False
        if self.si >= len(self.steps):
            return
        st = self.steps[self.si]
        k = st["kind"]
        floor = H - 2
        if k == "hop_messages":
            self.hops = int(st["arg"])
            self._next_hop(boxes)
        elif k == "jump" and st["arg"] == "next":
            self._next_hop(boxes)
        b = self._box(boxes)
        if k == "go":
            if st["arg"] == "target" and b is not None:
                self.dx, self.dy = self._top(b, st["at"])[0], floor
            elif st["arg"] == "offscreen":
                self.dx, self.dy = (-self.size * 1.2 if self.x < W / 2 else W + self.size * 1.2), floor
            else:
                self.dx, self.dy = self.x, floor
            self.dur = max(0.05, math.hypot(self.dx - self.x, self.dy - self.y) / max(1.0, st["speed"]))
        elif k in ("jump", "hop_messages"):
            self.dur = st["duration"]
        else:
            self.dur = float(st["arg"]) if isinstance(st["arg"], (int, float)) else 1.0
        needs = k in NEEDS_TARGET or (k in ("go", "jump") and st["arg"] in ("target", "next"))
        self.skip = needs and b is None

    def _abort(self, now, W, H):
        """The target left the chat: drop to the floor and walk off."""
        self.steps = [{"kind": "jump", "arg": "floor", "height": 20.0, "duration": 0.45, "at": 0.5, "state": "fall"},
                      {"kind": "go", "arg": "offscreen", "speed": 160.0, "at": 0.5, "state": None}]
        self.si = 0
        self.target = None
        self._begin(now, [], W, H)

    def _next(self, now, boxes, W, H):
        self.si += 1
        self._begin(now, boxes, W, H)

    # ── every frame ───────────────────────────────────────────────────────────
    def tick(self, now: float, boxes: List[Box], W: float, H: float):
        """→ (x, y_feet, state, face, clip_y) or None when off stage."""
        if not self.active and "always" in self.r["when"] and now >= self.cool and boxes:
            self._start(self._pick(boxes[0].id, boxes) if self.r["target"] != "self" else boxes[0].id, now, W, H, boxes)
        if not self.active:
            return None
        for _ in range(10):                                    # quick / skipped steps finish in one frame
            if self.si >= len(self.steps):
                if not self.left_off and -self.size < self.x < W + self.size:
                    self.left_off = True
                    self.steps.append({"kind": "go", "arg": "offscreen", "speed": 140.0, "at": 0.5, "state": None})
                    self._begin(now, boxes, W, H)
                    continue
                self.active = False
                self.cool = now + self.r["cooldown"]
                return None
            st = self.steps[self.si]
            k = st["kind"]
            if self.skip:                                      # its message isn't there (yet / any more)
                if self.target is not None and self._box(boxes) is None and k != "hop_messages":
                    self._abort(now, W, H)
                else:
                    self._next(now, boxes, W, H)
                continue
            b = self._box(boxes)
            needs = k in NEEDS_TARGET or (k in ("go", "jump") and st["arg"] in ("target", "next"))
            if needs and b is None:                            # it scrolled away / was deleted meanwhile
                self._abort(now, W, H)
                continue
            t = now - self.st0
            p = min(1.0, t / self.dur) if self.dur > 0 else 1.0
            prev_x = self.x
            state = st.get("state") or STATES_DEFAULT[k]
            floor = H - 2
            if k == "go":
                self.x = self.sx + (self.dx - self.sx) * p
                self.y = self.sy + (self.dy - self.sy) * p
                if not st.get("state") and st["speed"] > 200:
                    state = "run"
            elif k in ("jump", "hop_messages"):
                ex, ey = (self.sx, floor) if (k == "jump" and st["arg"] == "floor") else self._top(b, st["at"])
                self.x = self.sx + (ex - self.sx) * p
                self.y = self.sy + (ey - self.sy) * p - st["height"] * 4 * p * (1 - p)
                if not st.get("state"):
                    state = "jump" if p < 0.5 else "fall"
            elif k == "stay":
                self.x, self.y = self._top(b, st["at"])
            elif k == "walk_top":
                s = self.size
                lo, hi = b.x + s / 2, b.x + max(s / 2, b.w - s / 2)
                span = max(1.0, hi - lo)
                u0 = max(0.0, min(1.0, (self.sx - lo) / span))
                u = (u0 + t * st["speed"] / span) % 2.0
                self.x = lo + span * (u if u <= 1 else 2 - u)
                self.y = b.y
            elif k == "peek":
                tx, ty = self._top(b, st["at"])
                self.x, self.y = tx, ty + self.size * (1 - math.sin(math.pi * p))
                self.clip = ty
            elif k == "free":
                env = mm.Env(t=t, p=p, d=self.dur, W=W, H=H, dir=self.face, seed=self.seed, x=self.sx, y=self.sy,
                             size=self.size)
                if b is not None:
                    env.update(mx=b.x, my=b.y, mw=b.w, mh=b.h)
                if st.get("x"):
                    self.x = mm.compile_formula(st["x"], mm.CHAR_VARS)(env)
                if st.get("y"):
                    self.y = mm.compile_formula(st["y"], mm.CHAR_VARS)(env)
            elif k == "wait":
                if b is not None and abs(self.sy - b.y) < 3:          # standing on a message: ride along with it
                    self.y = b.y
            if abs(self.x - prev_x) > 0.3:
                self.face = 1.0 if self.x > prev_x else -1.0
            if state != self.state:
                self.state_t0 = now
            self.state = state
            if p >= 1.0:
                if k == "hop_messages" and self.hops > 1:
                    self.hops -= 1
                    self._next_hop(boxes)
                    if self._box(boxes) is not None:
                        self.st0, self.sx, self.sy = now, self.x, self.y
                        return self.x, self.y, self.state, self.face, self.clip
                self._next(now, boxes, W, H)
                continue
            return self.x, self.y, self.state, self.face, self.clip
        return self.x, self.y, self.state, self.face, self.clip

    def _next_hop(self, boxes: List[Box]):
        """Make the next older message (above the current one) the target."""
        ids = [b.id for b in boxes]
        if self.target in ids:
            i = ids.index(self.target)
            self.target = ids[i + 1] if i + 1 < len(ids) else None
        elif boxes:
            self.target = boxes[0].id
