"""Message shapes and sizes: corners (round / cut / notch / square / scoop), slant, an outline drawn from formulas,
padding, name-tab size, gap, profile-picture shape and size, an accent bar and a 9-slice frame picture.

A *spec* is a plain JSON dict (so the OBS page gets the very same thing):

    {"box": {"corners": {"ts": ["square", 0], "te": ["cut", 6], "be": ["cut", 12], "bs": ["round", 14]},
             "slant": 0, "pad": [12, 7] | None, "path": [["0","0"], ["w-6","0"], …] | None},
     "tab": {"corners": {"ts": ["round", 10], "te": ["cut", 9]}, "pad": [10, 4] | None, "extra": 0, "full": False, "path": None},
     "avatar": {"shape": "circle", "size": 1.0, "ring": 1}, "gap": None, "compact_radius": None,
     "accent": None | {"side": "start", "width": 3, "color": "#ff4655"},
     "frame": None | {"image": "frame.png", "slice": [12, 12, 12, 12]}}

ts / te / be / bs = top-start, top-end, bottom-end, bottom-start (start = left in left-to-right messages; right-to-left
ones are mirrored).  The box's top-start corner sits under the name tab and is always square.
Outlines are polygons; round parts are made of short straight pieces so the app and the page match exactly
(obs_shape.SHAPE_JS has the same maths).
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import motion_math as mm

KINDS = ("square", "round", "cut", "notch", "scoop")
AVATARS = ("circle", "square", "rounded", "hexagon", "diamond", "octagon", "none")
CORNER_KEYS = {"top-start": "ts", "top-end": "te", "bottom-end": "be", "bottom-start": "bs",
               "top-left": "ts", "top-right": "te", "bottom-right": "be", "bottom-left": "bs",
               "ts": "ts", "te": "te", "be": "be", "bs": "bs"}
ARC_STEPS = 6
_BASE = {"ts": 180.0, "te": 270.0, "be": 0.0, "bs": 90.0}


# ── reading a spec (packs + the user's own settings) ─────────────────────────
def _corner(v, radius: float, where: str, warn: list):
    """"cut" | {"cut": 6} | 6 | ["cut", 6]  →  [kind, size]"""
    if isinstance(v, bool):
        v = None
    if isinstance(v, (int, float)):
        return ["round", float(max(0, min(60, v)))]
    if isinstance(v, str):
        if v in KINDS:
            return [v, 0.0 if v == "square" else float(radius)]
    elif isinstance(v, dict) and len(v) == 1:
        k, s = next(iter(v.items()))
        if k in KINDS and isinstance(s, (int, float)) and not isinstance(s, bool):
            return [k, float(max(0, min(60, s)))]
    elif isinstance(v, list) and len(v) == 2 and v[0] in KINDS and isinstance(v[1], (int, float)):
        return [v[0], float(max(0, min(60, v[1])))]
    warn.append(f"{where}: '{v}' – use a kind ({', '.join(KINDS)}), a number (round) or {{\"cut\": 6}}")
    return None


def _corners(d, radius: float, keys, where: str, warn: list) -> Dict[str, list]:
    out = {k: ["round", float(radius)] for k in keys}
    if d is None:
        return out
    if not isinstance(d, dict):
        c = _corner(d, radius, where, warn)            # one value for every corner
        return {k: list(c) for k in keys} if c else out
    if "all" in d:
        c = _corner(d["all"], radius, f"{where}.all", warn)
        if c:
            out = {k: list(c) for k in keys}
    for k, v in d.items():
        if k == "all":
            continue
        kk = CORNER_KEYS.get(k)
        if kk is None or kk not in keys:
            names = {"ts": "top-start", "te": "top-end", "be": "bottom-end", "bs": "bottom-start"}
            warn.append(f"{where}.{k}: unknown corner – use {', '.join(['all'] + [names[x] for x in keys])}")
            continue
        c = _corner(v, radius, f"{where}.{k}", warn)
        if c:
            out[kk] = c
    return out


def _pair(v, lo, hi, where, warn) -> Optional[List[float]]:
    if v is None:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        v = [v, v]
    if isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
        return [float(max(lo, min(hi, v[1]))), float(max(lo, min(hi, v[0])))]      # given as [y, x] → stored [x, y]
    warn.append(f"{where}: use [vertical, horizontal] in px, e.g. [7, 12]")
    return None


def _path(v, where, warn) -> Optional[List[List[str]]]:
    if v is None:
        return None
    if not isinstance(v, list) or not 3 <= len(v) <= 40:
        warn.append(f"{where}: a list of 3–40 points [x, y] (formulas with w, h, t)")
        return None
    out = []
    for i, pt in enumerate(v):
        if not (isinstance(pt, list) and len(pt) == 2):
            warn.append(f"{where}[{i}]: a point is [x, y]")
            return None
        for j, f in enumerate(pt):
            e = mm.check(f, mm.SHAPE_VARS)
            if e:
                warn.append(f"{where}[{i}][{j}]: {e}")
                return None
        out.append([str(pt[0]), str(pt[1])])
    return out


def _num(v, lo, hi, default, where, warn):
    if v is None:
        return default
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        warn.append(f"{where}: '{v}' is not a number – using {default}")
        return default
    return float(max(lo, min(hi, v)))


def parse(d, radius: float, warn: list, color_check=None, image_check=None, where: str = "theme.shape") -> Optional[dict]:
    """A pack's theme.shape → spec, or None when it only has the old keys (radius / border / glow)."""
    if not isinstance(d, dict) or not any(k in d for k in ("box", "tab", "avatar", "gap", "compact_radius")):
        return None
    box = d.get("box") if isinstance(d.get("box"), dict) else {}
    tab = d.get("tab") if isinstance(d.get("tab"), dict) else {}
    av = d.get("avatar") if isinstance(d.get("avatar"), dict) else {}
    spec = {"box": {"corners": _corners(box.get("corners"), radius, ("ts", "te", "be", "bs"), f"{where}.box.corners", warn),
                    "slant": _num(box.get("slant"), -40, 40, 0.0, f"{where}.box.slant", warn),
                    "pad": _pair(box.get("padding"), 0, 40, f"{where}.box.padding", warn),
                    "path": _path(box.get("path"), f"{where}.box.path", warn)},
            "tab": {"corners": _corners(tab.get("corners"), min(radius, 12.0), ("ts", "te"), f"{where}.tab.corners", warn),
                    "pad": _pair(tab.get("padding"), 0, 30, f"{where}.tab.padding", warn),
                    "extra": _num(tab.get("extra"), 0, 60, 0.0, f"{where}.tab.extra", warn),
                    "full": tab.get("full") is True or tab.get("full") == "bar",   # the name is the header of one card (no separate tab)
                    "bar": tab.get("full") == "bar",       # … and that header keeps the tab's own colour and texture
                    "path": _path(tab.get("path"), f"{where}.tab.path", warn)},
            "avatar": {"shape": av.get("shape") if av.get("shape") in AVATARS else "circle",
                       "size": _num(av.get("size"), 0.5, 2.0, 1.0, f"{where}.avatar.size", warn),
                       "ring": _num(av.get("ring"), 0, 6, 1.0, f"{where}.avatar.ring", warn)},
            "gap": _num(d.get("gap"), 0, 40, None, f"{where}.gap", warn) if d.get("gap") is not None else None,
            "compact_radius": _num(d.get("compact_radius"), 0, 20, None, f"{where}.compact_radius", warn)
            if d.get("compact_radius") is not None else None,
            # Compact layout: how solid the line's box is, as a part of the box opacity (None = the usual see-through strip, 0.55)
            "compact_fill": _num(d.get("compact_fill"), 0, 1, None, f"{where}.compact_fill", warn)
            if d.get("compact_fill") is not None else None,
            "accent": None, "frame": None, "variants": None}
    vs = d.get("variants")
    if isinstance(vs, list) and vs:                      # 5.2: each message gets one of these corner sets
        out = []
        for i, v in enumerate(vs[:8]):
            if not isinstance(v, dict):
                continue
            one = {}
            for part, keys, rad in (("box", ("ts", "te", "be", "bs"), radius), ("tab", ("ts", "te"), min(radius, 12.0))):
                pv = v.get(part) if isinstance(v.get(part), dict) else {}
                if "corners" in pv:
                    given = pv["corners"]
                    got = _corners(given, rad, keys, f"{where}.variants[{i}].{part}.corners", warn)
                    if isinstance(given, dict) and "all" not in given:   # only the corners it names
                        named = {CORNER_KEYS.get(k) for k in given}
                        got = {k: c for k, c in got.items() if k in named}
                    one[part] = got
            out.append(one)                          # {} = the theme's own corners
        spec["variants"] = out if any(out) else None
    elif vs is not None:
        warn.append(f"{where}.variants: a list of {{\"box\": {{\"corners\": …}}, \"tab\": {{\"corners\": …}}}}")
    if av.get("shape") is not None and av.get("shape") not in AVATARS:
        warn.append(f"{where}.avatar.shape: '{av.get('shape')}' – use {', '.join(AVATARS)}")
    acc = box.get("accent")
    if isinstance(acc, dict):
        spec["accent"] = {"side": acc.get("side") if acc.get("side") in ("start", "end", "top", "bottom") else "start",
                          "width": _num(acc.get("width"), 1, 12, 3.0, f"{where}.box.accent.width", warn),
                          "color": color_check(acc.get("color"), "#ffffff", f"{where}.box.accent.color")
                          if color_check else str(acc.get("color") or "#ffffff")}
    fr = box.get("frame")
    if isinstance(fr, dict) and image_check:
        img = image_check(fr.get("image"), f"{where}.box.frame.image")
        sl = fr.get("slice", 12)
        sl = [sl] * 4 if isinstance(sl, (int, float)) else sl
        if img and isinstance(sl, list) and len(sl) == 4 and all(isinstance(x, (int, float)) for x in sl):
            spec["frame"] = {"image": img, "slice": [float(max(0, min(200, x))) for x in sl]}
        elif img:
            warn.append(f"{where}.box.frame.slice: one number or [top, right, bottom, left]")
    return spec


def from_style(st) -> dict:
    """The user's own shape (Appearance ▸ Messages ▸ Shape)."""
    kind = st.shape_corner if st.shape_corner in KINDS else "round"
    r = float(st.radius)
    c = [kind, 0.0 if kind == "square" else r]
    tc = [kind, 0.0 if kind == "square" else min(r, 12.0)]
    return {"box": {"corners": {"ts": list(c), "te": list(c), "be": list(c), "bs": list(c)},
                    "slant": float(st.shape_slant), "pad": [12.0 * st.shape_pad, 7.0 * st.shape_pad], "path": None},
            "tab": {"corners": {"ts": list(tc), "te": list(tc)}, "pad": [10.0, 4.0 * st.shape_tab], "extra": 0.0, "path": None},
            "avatar": {"shape": st.avatar_shape if st.avatar_shape in AVATARS else "circle", "size": float(st.avatar_scale),
                       "ring": 1.0},
            "gap": None, "compact_radius": None, "accent": None, "frame": None}


# ── geometry (keep in step with obs_shape.SHAPE_JS) ──────────────────────────
def _corner_pts(kind: str, s: float, which: str, w: float, h: float) -> List[Tuple[float, float]]:
    cx = w if which in ("te", "be") else 0.0
    cy = h if which in ("be", "bs") else 0.0
    ax = -1.0 if which in ("te", "be") else 1.0
    ay = -1.0 if which in ("be", "bs") else 1.0
    if kind == "square" or s <= 0.01:
        return [(cx, cy)]
    frm = {"ts": (0.0, s), "te": (w - s, 0.0), "be": (w, h - s), "bs": (s, h)}[which]
    to = {"ts": (s, 0.0), "te": (w, s), "be": (w - s, h), "bs": (0.0, h - s)}[which]
    if kind == "cut":
        return [frm, to]
    if kind == "notch":
        return [frm, (cx + ax * s, cy + ay * s), to]
    base = _BASE[which]
    if kind == "round":
        ox, oy, a0, a1 = cx + ax * s, cy + ay * s, base, base + 90.0
    else:                                                # scoop: inward arc around the corner itself
        ox, oy, a0, a1 = cx, cy, base - 90.0, base - 180.0
    pts = []
    for k in range(ARC_STEPS + 1):
        a = math.radians(a0 + (a1 - a0) * k / ARC_STEPS)
        pts.append((ox + s * math.cos(a), oy + s * math.sin(a)))
    return pts


def _rect_pts(corners: Dict[str, list], w: float, h: float, limit_te: Optional[float] = None) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for which in ("ts", "te", "be", "bs"):
        kind, s = corners.get(which, ["square", 0.0])
        s = min(float(s), w / 2, h / 2)
        if which == "te" and limit_te is not None:
            s = min(s, limit_te)
            if s < 2:
                kind = "square"
        pts += _corner_pts(kind, s, which, w, h)
    return pts


def _formula_pts(path, w: float, h: float, t: float, rtl: bool):
    env = mm.Env(w=w, h=h, t=t, dir=-1.0 if rtl else 1.0)
    return [(mm.compile_formula(px, mm.SHAPE_VARS)(env), mm.compile_formula(py, mm.SHAPE_VARS)(env)) for px, py in path]


def tab_pts(spec: dict, tw: float, th: float, t: float = 0.0, rtl: bool = False):
    """Name tab outline in tab coordinates (left-to-right; bottom edge 1 px lower so it overlaps the box)."""
    tb = spec["tab"]
    if tb.get("path"):
        return _formula_pts(tb["path"], tw, th, t, rtl)
    c = dict(tb["corners"])
    c["be"] = c["bs"] = ["square", 0.0]
    return _rect_pts(c, tw, th - 1 if tb.get("full") else th + 1)      # one card: header and box only touch


def box_pts(spec: dict, w: float, hb: float, tw: Optional[float], t: float = 0.0, rtl: bool = False):
    """Message box outline in box coordinates (left-to-right).  tw = name tab width (None = no tab)."""
    bx = spec["box"]
    if bx.get("path"):
        return _formula_pts(bx["path"], w, hb, t, rtl)
    c = dict(bx["corners"])
    if tw is not None:
        c["ts"] = ["square", 0.0]
    return _rect_pts(c, w, hb, limit_te=(w - tw) if tw is not None else None)


def card_pts(spec: dict, w: float, h: float):
    """tab.full: header and message box as one outline."""
    return _rect_pts({**spec["box"]["corners"], **{k: spec["tab"]["corners"][k] for k in ("ts", "te")}}, w, h)


def _slant(pts, slant: float, oy: float, h: float):
    if not slant:
        return pts
    return [(x + slant * (1 - (y + oy) / h), y) for x, y in pts]


def live(spec: Optional[dict]) -> bool:
    """True when an outline formula uses t (the shape moves)."""
    if not spec:
        return False
    for part in ("box", "tab"):
        for pt in spec[part].get("path") or []:
            for f in pt:
                if mm.compile_formula(f, mm.SHAPE_VARS).uses("t"):
                    return True
    return False


_VARIANT_CACHE: dict = {}


def variant(spec: dict, seed: float) -> dict:
    """The spec with this message's own corner set (theme.shape.variants), picked by its seed 0–1."""
    vs = spec.get("variants")
    if not vs:
        return spec
    i = int(seed * len(vs)) % len(vs)
    key = (id(spec), i)
    got = _VARIANT_CACHE.get(key)
    if got is None or got[0] is not spec:
        v = vs[i]
        sp = dict(spec)
        for part in ("box", "tab"):
            if v.get(part):
                sp[part] = dict(spec[part])
                sp[part]["corners"] = {**spec[part]["corners"], **v[part]}
        if len(_VARIANT_CACHE) > 256:
            _VARIANT_CACHE.clear()
        got = _VARIANT_CACHE[key] = (spec, sp)
    return got[1]


def paths(spec: dict, x: float, y: float, w: float, h: float, tw: float, th: float, rtl: bool, t: float = 0.0,
          seed: float = 0.0):
    """(tab rect, body rect, outline, tab path, body path) – the same tuple game_themes.shapes() gives."""
    from PyQt6.QtCore import QPointF, QRectF
    from PyQt6.QtGui import QPainterPath, QPolygonF
    spec = variant(spec, seed)
    hb = h - th + 1
    sl = spec["box"].get("slant", 0.0)
    tp = _slant(tab_pts(spec, tw, th, t, rtl), sl, 0.0, h)
    bp = _slant(box_pts(spec, w, hb, tw, t, rtl), sl, th - 1, h)

    def poly(pts, ox, oy, width):
        path = QPainterPath()
        if rtl:
            pts = [(width - px, py) for px, py in pts]
        path.addPolygon(QPolygonF([QPointF(x + ox + px, y + oy + py) for px, py in pts]))
        path.closeSubpath()
        return path

    tab_path = poly(tp, (w - tw) if rtl else 0.0, 0.0, tw)
    body_path = poly(bp, 0.0, th - 1, w)
    tab = QRectF(x + w - tw if rtl else x, y, tw, th)
    body = QRectF(x, y + th - 1, w, hb)
    if spec["tab"].get("full") and not spec["tab"].get("path") and not spec["box"].get("path"):
        return tab, body, poly(_slant(card_pts(spec, w, h), sl, 0.0, h), 0.0, 0.0, w), tab_path, body_path
    return tab, body, tab_path.united(body_path), tab_path, body_path


def avatar_path(kind: str, r):
    """Outline of a profile picture in rect r."""
    from PyQt6.QtCore import QPointF
    from PyQt6.QtGui import QPainterPath, QPolygonF
    p = QPainterPath()
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    if kind == "square":
        p.addRect(r)
    elif kind == "rounded":
        p.addRoundedRect(r, w * 0.22, h * 0.22)
    elif kind in ("hexagon", "diamond", "octagon"):
        pts = AVATAR_PTS[kind]
        p.addPolygon(QPolygonF([QPointF(x + px * w, y + py * h) for px, py in pts]))
        p.closeSubpath()
    else:
        p.addEllipse(r)
    return p


AVATAR_PTS = {"hexagon": [(0.25, 0.03), (0.75, 0.03), (1.0, 0.5), (0.75, 0.97), (0.25, 0.97), (0.0, 0.5)],
              "diamond": [(0.5, 0.0), (1.0, 0.5), (0.5, 1.0), (0.0, 0.5)],
              "octagon": [(0.3, 0.0), (0.7, 0.0), (1.0, 0.3), (1.0, 0.7), (0.7, 1.0), (0.3, 1.0), (0.0, 0.7), (0.0, 0.3)]}


def to_js(spec: Optional[dict]) -> Optional[dict]:
    """The spec for the page: outline formulas as checked JavaScript."""
    if not spec:
        return None
    out = {k: v for k, v in spec.items()}
    out["live"] = live(spec)
    for part in ("box", "tab"):
        d = dict(spec[part])
        if d.get("path"):
            d["path_js"] = [[mm.compile_formula(a, mm.SHAPE_VARS).js(), mm.compile_formula(b, mm.SHAPE_VARS).js()]
                            for a, b in d["path"]]
        out[part] = d
    return out
