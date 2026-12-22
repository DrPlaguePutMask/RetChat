"""Message motion written as maths: how a message appears, moves while it sits in the chat, how the stack
moves, how it leaves and how it reacts to things.  Used by the app (chat_view) and, as JavaScript, by the OBS
page (obs_motion) – the formulas are the same, only the drawing differs.

A motion is a dict (from a pack's theme.motion, the user's own animation or a preset):

    {"enter": {"duration": 0.45, "x": "(1-ease_out(p))*-80*dir", "opacity": "p",
               "clip": {"end": "1-ease_out(p)"}, "slices": {"count": 8, "dir": "h", "x": "…k…"}},
     "idle":  {"y": "sin(age*2+seed*6)*2"},
     "stack": {"duration": 0.3, "ease": "back(p)"},
     "exit":  {"duration": 0.5, "y": "p*p*120", "opacity": "1-p"},
     "react": [{"on": ["donate", "sub"], "target": "all", "duration": 0.6, "x": "sin(p*40)*6*(1-p)"}],
     "for":   {"event": {"enter": {…}}, "special": {"idle": {…}}}}

Outputs: x y (px), scale sx sy, rotate skew_x skew_y (degrees), opacity (0–1); clip sides left right top bottom
start end (0–1 = how much is cut off); slices: the message cut into strips that move on their own (k = 0…1).
Positions add up between phases, scales and opacity multiply, clips take the biggest cut.
"""
from __future__ import annotations

import math
import zlib
from typing import Callable, Dict, List, Optional, Tuple

import motion_math as mm

OUTS = ("x", "y", "scale", "sx", "sy", "rotate", "skew_x", "skew_y", "opacity")
MULT = ("scale", "sx", "sy", "opacity")
CLIP_SIDES = ("left", "right", "top", "bottom", "start", "end")
SLICE_OUTS = ("x", "y", "opacity", "scale", "rotate")
PHASES = ("enter", "idle", "stack", "exit")
KINDS = ("event", "trigger", "special", "sub", "mod", "vip", "first", "bot", "me")       # "for" variants, first wins
REACT_ON = ("new_message", "trigger", "event", "redeem", "follow", "sub", "gift", "donate", "raid", "notice",
            "special", "mod", "vip", "first", "me", "burst", "hit")
TARGETS = ("self", "all", "others")
LIMITS = {"enter": (0.0, 5.0), "exit": (0.0, 5.0), "stack": (0.0, 3.0), "react": (0.05, 10.0)}


# ── presets (the old "Animate in" choices + new ones) – plain motion dicts ─────
def _ent(d=0.38, **o):
    return {"duration": d, **o}


FADE_EXIT = {"duration": 0.8, "opacity": "1-p"}
STACK = {"duration": 0.26, "ease": "ease_out(p)"}
PRESETS: Dict[str, dict] = {
    "side": {"enter": _ent(x="(1-ease_out(p))*-80*dir", opacity="ease_out(p)"), "stack": STACK, "exit": FADE_EXIT},
    "left": {"enter": _ent(x="(1-ease_out(p))*-80", opacity="ease_out(p)"), "stack": STACK, "exit": FADE_EXIT},
    "right": {"enter": _ent(x="(1-ease_out(p))*80", opacity="ease_out(p)"), "stack": STACK, "exit": FADE_EXIT},
    "fade": {"enter": _ent(opacity="ease_out(p)"), "stack": STACK, "exit": FADE_EXIT},
    "none": {"enter": _ent(0), "stack": {"duration": 0, "ease": "1"}, "exit": FADE_EXIT},
    "pop": {"enter": _ent(0.42, scale="back(p)", opacity="clamp(p*3)"), "stack": {"duration": 0.3, "ease": "back(p)"},
            "exit": {"duration": 0.35, "scale": "1-ease_in(p)", "opacity": "1-p"}},
    "cut": {"enter": _ent(0.5, clip={"end": "1-ease_out(p)"}, x="(1-ease_out(p))*-12*dir"), "stack": STACK,
            "exit": {"duration": 0.45, "clip": {"start": "ease_in(p)"}}},
    "slices": {"enter": _ent(0.6, slices={"count": 8, "dir": "h",
                                           "x": "(1-ease_out(clamp(p*1.7-k*0.7)))*-140*dir",
                                           "opacity": "clamp(p*1.7-k*0.7)*1.5"}),
               "stack": STACK, "exit": {"duration": 0.5, "slices": {"count": 6, "dir": "v",
                                                                     "y": "ease_in(clamp(p*1.6-k*0.6))*60",
                                                                     "opacity": "1-clamp(p*1.6-k*0.6)"}}},
    "drop": {"enter": _ent(0.55, y="(1-bounce(p))*-60", opacity="clamp(p*4)"), "stack": STACK,
             "exit": {"duration": 0.5, "y": "ease_in(p)*80", "opacity": "1-p"}},
    "glitch": {"enter": _ent(0.45, x="(1-p)*(rand(floor(t*30)+seed*50)-0.5)*40", skew_x="(1-p)*(rand(floor(t*24))-0.5)*30",
                             opacity="pulse(t*20, 0.3+p*0.7)"), "stack": STACK,
               "exit": {"duration": 0.35, "x": "(rand(floor(t*30))-0.5)*30*p", "opacity": "pulse(t*25, 1-p)"}},
    "typewriter": {"enter": _ent(0.8, clip={"end": "1-p"}), "stack": STACK, "exit": FADE_EXIT},
    "bounce": {"enter": _ent(0.6, sy="elastic(p)", sx="1+(1-elastic(p))*0.3", opacity="clamp(p*4)"),
               "stack": {"duration": 0.35, "ease": "back(p)"}, "exit": FADE_EXIT},
    "float": {"enter": _ent(0.5, y="(1-ease_out(p))*30", opacity="ease_out(p)"), "idle": {"y": "sin(age*1.6+seed*6.3)*2.2"},
              "stack": {"duration": 0.4, "ease": "ease_inout(p)"}, "exit": {"duration": 0.6, "y": "-p*30", "opacity": "1-p"}},
}
PRESET_ORDER = ("side", "left", "right", "fade", "none", "pop", "cut", "slices", "drop", "glitch", "typewriter",
                "bounce", "float")


# ── parsed motion ─────────────────────────────────────────────────────────────
class Phase:
    __slots__ = ("duration", "outs", "clip", "slices", "ease", "on", "target", "live")

    def __init__(self):
        self.duration = 0.0
        self.outs: Dict[str, mm.Formula] = {}
        self.clip: Dict[str, mm.Formula] = {}
        self.slices: Optional[dict] = None              # {"count", "dir", "outs": {key: Formula}}
        self.ease: Optional[mm.Formula] = None
        self.on: Tuple[str, ...] = ()
        self.target = "self"
        self.live = False                               # changes with time (needs frames)

    def empty(self) -> bool:
        return not (self.outs or self.clip or self.slices)


class Motion:
    __slots__ = ("src", "enter", "idle", "stack", "exit", "react", "variants", "_cache")

    def __init__(self, src: dict):
        self.src = src
        self.enter = self.idle = self.stack = self.exit = None     # Phase or None
        self.react: List[Phase] = []
        self.variants: Dict[str, dict] = {}            # kind → raw phase overrides
        self._cache: Dict[str, "Motion"] = {}

    def for_kind(self, kind: Optional[str]) -> "Motion":
        """This motion with a "for" variant applied (kind = first matching of KINDS)."""
        if not kind or kind not in self.variants:
            return self
        m = self._cache.get(kind)
        if m is None:
            merged = {k: v for k, v in self.src.items() if k != "for"}
            merged.update(self.variants[kind])
            m = parse(merged)[0]
            self._cache[kind] = m
        return m

    def idle_live(self) -> bool:
        return bool(self.idle and self.idle.live) or any(v.get("idle") for v in self.variants.values())


def _num(v, lo, hi, default, where, errs):
    if v is None:
        return default
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        errs.append(f"{where}: '{v}' is not a number – using {default}")
        return default
    return float(max(lo, min(hi, v)))


NO_K = mm.MOTION_VARS - {"k"}                    # k (strip number) only exists inside slices
PHASE_KEYS = {"duration", "clip", "slices", "ease", "on", "target"} | set(OUTS)
TOP_KEYS = set(PHASES) | {"react", "for"}


def _formula(v, where, errs, allowed=NO_K) -> Optional[mm.Formula]:
    try:
        return mm.compile_formula(v, allowed)
    except mm.FormulaError as e:
        hint = " (k is the strip number – it only exists inside slices)" if "'k'" in str(e) and "k" not in allowed else ""
        errs.append(f"{where}: {e}{hint}")
        return None


def _phase(d, name, where, errs) -> Optional[Phase]:
    if d is None:
        return None
    if not isinstance(d, dict):
        errs.append(f"{where}: must be an object {{…}}")
        return None
    ph = Phase()
    unknown = sorted(str(k) for k in d if k not in PHASE_KEYS)
    if unknown:
        errs.append(f"{where}: unknown {unknown} – ignored")
    lo, hi = LIMITS.get(name, (0.0, 5.0))
    default = {"enter": 0.4, "exit": 0.5, "stack": 0.26, "react": 0.6}.get(name, 0.0)
    ph.duration = _num(d.get("duration"), lo, hi, default, f"{where}.duration", errs) if name != "idle" else 0.0
    for k in OUTS:
        if k in d:
            f = _formula(d[k], f"{where}.{k}", errs)
            if f:
                ph.outs[k] = f
    c = d.get("clip")
    if isinstance(c, dict):
        for k in CLIP_SIDES:
            if k in c:
                f = _formula(c[k], f"{where}.clip.{k}", errs)
                if f:
                    ph.clip[k] = f
    elif c is not None:
        errs.append(f"{where}.clip: must be an object like {{\"end\": \"1-p\"}}")
    s = d.get("slices")
    if isinstance(s, dict):
        outs = {}
        for k in SLICE_OUTS:
            if k in s:
                f = _formula(s[k], f"{where}.slices.{k}", errs, mm.MOTION_VARS)
                if f:
                    outs[k] = f
        sdir = s.get("dir", "h")
        if sdir not in ("h", "v"):
            errs.append(f"{where}.slices.dir: '{sdir}' – use \"h\" (horizontal strips) or \"v\" – using h")
            sdir = "h"
        ph.slices = {"count": int(_num(s.get("count"), 2, 24, 6, f"{where}.slices.count", errs)), "dir": sdir,
                     "outs": outs}
    elif s is not None:
        errs.append(f"{where}.slices: must be an object")
    if name == "stack":
        ph.ease = _formula(d.get("ease", "ease_out(p)"), f"{where}.ease", errs) or mm.compile_formula("ease_out(p)")
    if name == "react":
        on = d.get("on", ["new_message"])
        on = [on] if isinstance(on, str) else (on if isinstance(on, list) else [])
        bad = [o for o in on if o not in REACT_ON]
        if bad:
            errs.append(f"{where}.on: unknown {bad} – use some of {', '.join(REACT_ON)}")
        ph.on = tuple(o for o in on if o in REACT_ON)
        t = d.get("target", "self")
        if t not in TARGETS:
            errs.append(f"{where}.target: '{t}' – use self, all or others – using self")
            t = "self"
        ph.target = t
    fs = list(ph.outs.values()) + list(ph.clip.values()) + list((ph.slices or {}).get("outs", {}).values())
    ph.live = any(not f.used <= {"seed", "i", "n", "w", "h", "W", "H", "dir"} | set(mm.KIND_VARS) for f in fs)
    return ph


def parse(d, where: str = "motion") -> Tuple[Motion, List[str]]:
    """(Motion, problems) – problems are human messages; broken parts are left out, never crash."""
    errs: List[str] = []
    if not isinstance(d, dict):
        d = {}
        errs.append(f"{where}: must be an object {{…}}")
    m = Motion(d)
    unknown = sorted(str(k) for k in d if k not in TOP_KEYS)
    if unknown:
        errs.append(f"{where}: unknown {unknown} – use {', '.join(sorted(TOP_KEYS))}")
    for name in PHASES:
        setattr(m, name, _phase(d.get(name), name, f"{where}.{name}", errs))
    r = d.get("react")
    if r is not None:
        rl = r if isinstance(r, list) else [r]
        if len(rl) > 8:
            errs.append(f"{where}.react: {len(rl)} reactions – only the first 8 are used")
        for i, x in enumerate(rl[:8]):
            ph = _phase(x, "react", f"{where}.react[{i}]", errs)
            if ph:
                m.react.append(ph)
    v = d.get("for")
    if isinstance(v, dict):
        for kind, ov in v.items():
            if kind not in KINDS:
                errs.append(f"{where}.for.{kind}: unknown – use some of {', '.join(KINDS)}")
            elif isinstance(ov, dict):
                errs.extend(parse({**{k: x for k, x in d.items() if k != "for"}, **ov}, f"{where}.for.{kind}")[1])
                m.variants[kind] = ov
    elif v is not None:
        errs.append(f"{where}.for: must be an object")
    return m, errs


_PRESET_CACHE: Dict[str, Motion] = {}


def preset(name: str) -> Motion:
    name = name if name in PRESETS else "side"
    m = _PRESET_CACHE.get(name)
    if m is None:
        m = _PRESET_CACHE[name] = parse(PRESETS[name], f"preset {name}")[0]
    return m


# ── poses ─────────────────────────────────────────────────────────────────────
class Pose:
    __slots__ = ("x", "y", "scale", "sx", "sy", "rotate", "skew_x", "skew_y", "opacity", "clip", "slices",
                 "slice_env")

    def __init__(self):
        self.x = self.y = self.rotate = self.skew_x = self.skew_y = 0.0
        self.scale = self.sx = self.sy = self.opacity = 1.0
        self.clip = [0.0, 0.0, 0.0, 0.0]              # left, right, top, bottom (fractions cut)
        self.slices = None                            # slices spec while a cut-in / cut-out runs
        self.slice_env = None

    def moved(self) -> bool:
        return bool(self.x or self.y or self.rotate or self.skew_x or self.skew_y or self.scale != 1
                    or self.sx != 1 or self.sy != 1)

    def clipped(self) -> bool:
        return any(c > 0.0005 for c in self.clip)


def seed_of(key: str) -> float:
    return (zlib.crc32(str(key).encode("utf-8")) % 100000) / 100000.0


def apply_phase(pose: Pose, ph: Phase, env: mm.Env, rtl: bool):
    for k, f in ph.outs.items():
        v = f(env)
        if k in MULT:
            setattr(pose, k, getattr(pose, k) * (max(0.0, min(1.0, v)) if k == "opacity" else v))
        else:
            setattr(pose, k, getattr(pose, k) + v)
    for k, f in ph.clip.items():
        v = max(0.0, min(1.0, f(env)))
        side = k
        if k == "start":
            side = "right" if rtl else "left"
        elif k == "end":
            side = "left" if rtl else "right"
        i = ("left", "right", "top", "bottom").index(side)
        pose.clip[i] = max(pose.clip[i], v)


def slice_pose(spec: dict, env: mm.Env, j: int) -> Tuple[float, float, float, float, float]:
    """(dx, dy, opacity, scale, rotate) of strip j."""
    n = spec["count"]
    env["k"] = j / (n - 1) if n > 1 else 0.0
    o = spec["outs"]
    return (o["x"](env) if "x" in o else 0.0, o["y"](env) if "y" in o else 0.0,
            max(0.0, min(1.0, o["opacity"](env))) if "opacity" in o else 1.0,
            o["scale"](env) if "scale" in o else 1.0, o["rotate"](env) if "rotate" in o else 0.0)


def flags_of(msg: dict, glow: bool, special: bool) -> Dict[str, float]:
    roles = set(msg.get("role") or [])
    return {"sub": float("subscription" in roles), "mod": float("moderator" in roles), "vip": float("vip" in roles),
            "trigger": float(glow), "special": float(special), "event": float(bool(msg.get("event"))),
            "first": float(bool(msg.get("first"))), "bot": float(bool(msg.get("bot"))),
            "me": float(bool(msg.get("me") or msg.get("self")))}


def kind_of(flags: Dict[str, float]) -> Optional[str]:
    return next((k for k in KINDS if flags.get(k)), None)


def react_kinds(msg: dict, flags: Dict[str, float]) -> set:
    """What a new message can set off (matched against react "on")."""
    ks = {"new_message"}
    ks |= {k for k in ("trigger", "event", "special", "mod", "vip", "first", "me") if flags.get(k)}
    if flags.get("sub"):
        ks.add("sub")
    ev = msg.get("event")
    if ev:
        ks.add(str(ev))
    return ks


# ── which motion is in use ────────────────────────────────────────────────────
def resolve(style, pack_motion: Optional[Motion] = None) -> Motion:
    """The motion for a ChatStyle: the user's own, a chosen preset, the theme's, or the old "Animate in"."""
    src = getattr(style, "motion_source", "auto") or "auto"
    if src == "custom" and getattr(style, "motion", None):
        key = repr(sorted(style.motion.items())) if isinstance(style.motion, dict) else ""
        m = _CUSTOM.get(key)
        if m is None:
            if len(_CUSTOM) > 20:
                _CUSTOM.clear()
            m = _CUSTOM[key] = parse(style.motion, "my animation")[0]
        return m
    if src.startswith("preset:"):
        return preset(src[7:])
    if pack_motion is not None:
        return pack_motion
    return preset(getattr(style, "anim_in", "side") or "side")


_CUSTOM: Dict[str, Motion] = {}


# ── JavaScript form for the OBS page ──────────────────────────────────────────
def _js_phase(ph: Optional[Phase]) -> Optional[dict]:
    if ph is None:
        return None
    d = {"d": ph.duration, "o": {k: f.js() for k, f in ph.outs.items()},
         "c": {k: f.js() for k, f in ph.clip.items()}, "live": ph.live}
    if ph.slices:
        d["s"] = {"n": ph.slices["count"], "dir": ph.slices["dir"],
                  "o": {k: f.js() for k, f in ph.slices["outs"].items()}}
    if ph.ease is not None:
        d["e"] = ph.ease.js()
    if ph.on:
        d["on"], d["tg"] = list(ph.on), ph.target
    return d


def to_js(m: Motion) -> dict:
    """A motion as checked JavaScript sources (the page wraps each with mkF)."""
    out = {k: _js_phase(getattr(m, k)) for k in PHASES}
    out["react"] = [_js_phase(r) for r in m.react]
    out["for"] = {k: to_js(m.for_kind(k)) for k in m.variants}
    return out
