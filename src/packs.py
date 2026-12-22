"""Theme / user-effect packs: themes and special-user looks that live OUTSIDE the app, as files.

A pack is a folder ``<id>/`` with ``pack.json`` and its pictures (SVG, PNG, GIF, WEBP).  Packs are DATA ONLY –
no code is ever loaded from them.  They come from three places (a later one wins for the same id):

* ``packs/`` next to the app (examples shipped with RetChat),
* ``%LOCALAPPDATA%\\RetChat\\packs\\`` (downloaded with "Get new themes", or installed from a file).

The format is described for people and AI models in ``packs/README.md`` and ``packs/schema.json``.
This module loads and checks packs and turns them into what the rest of RetChat already understands:
a theme gets ``theme_fx = "pack:<id>"`` (drawn by pack_render.py through the game-theme hooks), a user look
gets the special-user kind ``"pack:<id>#<n>"`` (drawn by pack_render.py through special_users.py).
"""

from __future__ import annotations

import motion
import motion_math as mm
import msg_shape
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

FORMAT = 1
PREFIX = "pack:"
ALLOWED_EXT = {".svg", ".png", ".gif", ".webp"}
MAX_PACK = 20 * 1024 * 1024                         # long animations (100+ frames) need room
MAX_FILE = 6 * 1024 * 1024
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")          # picture file names: no folders, no ".."
COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
SVG_BAD = re.compile(r"<\s*script|<\s*foreignObject|\bon[a-z]+\s*=|javascript:|(?:xlink:)?href\s*=\s*[\"']\s*(?:https?:|//|file:)",
                     re.IGNORECASE)
MOTIONS = ("none", "drift", "bob", "float", "spin", "pulse", "parallax")
DIRECTIONS = ("up", "down", "left", "right", "float")
PLATFORMS = ("kick", "twitch", "youtube", "aparat", "onefa")
DEFAULT_COLORS = {"text": "#e6e8ef", "name": "#7cc4ff", "box": "#1d2130", "tab": "#2a3046", "border": "#3a4158",
                  "background": "#12131a", "box_opacity": 0.9}


# ══════════════════════════════════════════════════════════════════════════════
# Folders
# ══════════════════════════════════════════════════════════════════════════════

def packs_dir() -> Path:
    """Where downloaded / installed packs live (%LOCALAPPDATA%\\RetChat\\packs)."""
    if os.environ.get("RETCHAT_PACKS_DIR"):
        return Path(os.environ["RETCHAT_PACKS_DIR"])
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "RetChat" / "packs"


def bundled_dir() -> Path:
    """Example packs shipped next to the app."""
    # from source: packs/ lies next to src/ – it must stay at the top of the repository, every RetChat downloads from there
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "packs"


def parse_version(text) -> Tuple[int, ...]:
    nums = re.findall(r"\d+", str(text or ""))
    return tuple(int(n) for n in nums[:4]) or (0,)


# ══════════════════════════════════════════════════════════════════════════════
# Checking values (bad values become defaults instead of breaking the app)
# ══════════════════════════════════════════════════════════════════════════════

def image_size(path: Path) -> Optional[Tuple[int, int]]:
    """Width × height from a PNG / GIF / WEBP header (no decoding), or None."""
    try:
        with open(path, "rb") as f:
            b = f.read(32)
    except OSError:
        return None
    le = lambda o, n: int.from_bytes(b[o:o + n], "little")     # noqa: E731
    if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) >= 24:
        return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return le(6, 2), le(8, 2)
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP" and len(b) >= 30:
        kind = b[12:16]
        if kind == b"VP8 ":
            return le(26, 2) & 0x3FFF, le(28, 2) & 0x3FFF
        if kind == b"VP8L":
            v = le(21, 4)
            return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
        if kind == b"VP8X":
            return le(24, 3) + 1, le(27, 3) + 1
    return None


def _sheet_cut(path: Path, cols: int, rows: int) -> List[str]:
    """Grid lines that the pictures cross (art cut between two frames).  Decodes the picture – pack_tool only."""
    try:
        from PyQt6.QtGui import QImage
    except ImportError:
        return []
    img = QImage(str(path))
    if img.isNull() or not img.hasAlphaChannel():
        return []
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    W, H = img.width(), img.height()
    fw, fh = W / cols, H / rows
    a = lambda x, y: img.pixelColor(x, y).alpha() > 40               # noqa: E731
    out = []
    for k in range(1, cols):
        x = int(round(k * fw))
        hit = sum(1 for y in range(0, H, 2) if a(x - 1, y) and a(x, y))
        if hit * 2 > H * 0.03:
            out.append(f"column line {k}")
    for k in range(1, rows):
        y = int(round(k * fh))
        hit = sum(1 for x in range(0, W, 2) if a(x, y - 1) and a(x, y))
        if hit * 2 > W * 0.03:
            out.append(f"row line {k}")
    return out


class _Check:
    def __init__(self, folder: Path, deep: bool = False):
        self.folder = folder
        self.deep = deep                       # also decode sprite sheets (pack_tool validate)
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.files: set = set()
        self.files_cut: set = set()            # sheets already checked for art crossing the grid

    def color(self, v, default: str, where: str) -> str:
        if v is None:
            return default
        if isinstance(v, str) and COLOR_RE.match(v.strip()):
            return v.strip()
        self.warnings.append(f"{where}: '{v}' is not a colour like #ff6bd6 – using {default}")
        return default

    def num(self, v, lo: float, hi: float, default: float, where: str) -> float:
        if v is None:
            return default
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            self.warnings.append(f"{where}: '{v}' is not a number – using {default}")
            return default
        if v < lo or v > hi:
            self.warnings.append(f"{where}: {v} is outside {lo}…{hi} – clamped")
        return float(max(lo, min(hi, v)))

    def pair(self, v, lo: float, hi: float, default: Tuple[float, float], where: str) -> Tuple[float, float]:
        if v is None:
            return default
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            x = self.num(v, lo, hi, default[0], where)
            return (x, x)
        if isinstance(v, list) and len(v) == 2:
            a = self.num(v[0], lo, hi, default[0], where)
            b = self.num(v[1], lo, hi, default[1], where)
            return (min(a, b), max(a, b))
        self.warnings.append(f"{where}: use a number or [min, max] – using {list(default)}")
        return default

    def choice(self, v, options, default: str, where: str) -> str:
        if v is None:
            return default
        if v in options:
            return v
        self.warnings.append(f"{where}: '{v}' is not one of {', '.join(options)} – using '{default}'")
        return default

    def text(self, v, where: str, limit: int = 120) -> Dict[str, str]:
        """A text in one language ("Hi") or several ({"en": "Hi", "fa": "سلام"}) → {"en": …, "fa": …}."""
        if v is None:
            return {}
        if isinstance(v, str):
            return {"en": v[:limit]}
        if isinstance(v, dict):
            out = {k: str(t)[:limit] for k, t in v.items() if k in ("en", "fa") and isinstance(t, str) and t.strip()}
            if out:
                return out
        self.warnings.append(f"{where}: text must be a string or {{\"en\": …, \"fa\": …}}")
        return {}

    def image(self, v, where: str, required: bool = False) -> Optional[str]:
        """A picture file of this pack (checked: name, type, size, SVG without scripts)."""
        if v is None:
            if required:
                self.errors.append(f"{where}: a picture is required")
            return None
        if not isinstance(v, str) or not NAME_RE.match(v) or ".." in v:
            self.errors.append(f"{where}: '{v}' – use a plain file name like 'cat.svg' (no folders)")
            return None
        if Path(v).suffix.lower() not in ALLOWED_EXT:
            self.errors.append(f"{where}: '{v}' – pictures must be .svg, .png, .gif or .webp")
            return None
        f = self.folder / v
        if not f.is_file():
            self.errors.append(f"{where}: '{v}' is not in the pack folder")
            return None
        if f.stat().st_size > MAX_FILE:
            self.errors.append(f"{where}: '{v}' is bigger than {MAX_FILE // (1024 * 1024)} MB")
            return None
        if f.suffix.lower() == ".svg":
            try:
                body = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                body = ""
            if SVG_BAD.search(body):
                self.errors.append(f"{where}: '{v}' contains scripts, event handlers or links to the internet – "
                                   "SVG pictures must be plain drawings")
                return None
        self.files.add(v)
        return v


def _motion(c: _Check, v, where: str) -> dict:
    """{"type": drift|bob|float|spin|pulse|parallax, "speed": …, "amount": …} or keyframes [{t, x, y, rotate, scale, opacity}]."""
    if isinstance(v, list):
        frames = []
        for i, k in enumerate(v[:24]):
            if not isinstance(k, dict):
                continue
            frames.append({"t": c.num(k.get("t"), 0, 1, i / max(1, len(v) - 1), f"{where}[{i}].t"),
                           "x": c.num(k.get("x"), -500, 500, 0, f"{where}[{i}].x"),
                           "y": c.num(k.get("y"), -500, 500, 0, f"{where}[{i}].y"),
                           "rotate": c.num(k.get("rotate"), -720, 720, 0, f"{where}[{i}].rotate"),
                           "scale": c.num(k.get("scale"), 0.05, 5, 1, f"{where}[{i}].scale"),
                           "opacity": c.num(k.get("opacity"), 0, 1, 1, f"{where}[{i}].opacity")})
        frames.sort(key=lambda k: k["t"])
        return {"type": "keys", "keys": frames} if frames else {"type": "none"}
    if isinstance(v, str):
        v = {"type": v}
    if not isinstance(v, dict):
        return {"type": "none"}
    return {"type": c.choice(v.get("type"), MOTIONS, "none", f"{where}.type"),
            "speed": c.num(v.get("speed"), 0, 400, 10, f"{where}.speed"),
            "amount": c.num(v.get("amount"), 0, 200, 6, f"{where}.amount")}


def _particles(c: _Check, v, where: str) -> List[dict]:
    out = []
    for i, p in enumerate((v or [])[:6] if isinstance(v, list) else []):
        if not isinstance(p, dict):
            continue
        w = f"{where}[{i}]"
        emoji = p.get("emoji") if isinstance(p.get("emoji"), str) and 0 < len(p["emoji"]) <= 8 else None
        img = c.image(p.get("image"), f"{w}.image") if p.get("image") is not None else None
        if not emoji and not img:
            c.warnings.append(f"{w}: give an 'emoji' or an 'image' – skipped")
            continue
        out.append({"emoji": emoji, "image": img,
                    "count": int(c.num(p.get("count"), 1, 60, 12, f"{w}.count")),
                    "size": c.pair(p.get("size"), 4, 160, (10.0, 22.0), f"{w}.size"),
                    "speed": c.pair(p.get("speed"), 0, 600, (20.0, 60.0), f"{w}.speed"),
                    "direction": c.choice(p.get("direction"), DIRECTIONS, "up", f"{w}.direction"),
                    "spin": c.num(p.get("spin"), -720, 720, 0, f"{w}.spin"),
                    "fade": bool(p.get("fade", True)),
                    "opacity": c.num(p.get("opacity"), 0, 1, 0.8, f"{w}.opacity"),
                    "around": c.choice(p.get("around"), ("area", "box"), "area", f"{w}.around")})
    return out


PATHS = ("walk", "bounce", "float", "orbit", "points", "fall", "rise", "routine")


def _bounds(c: _Check, v, where: str, default=((0.0, 1.0), (0.0, 1.0))) -> dict:
    """The area an object may move in, as parts of the chat area: {"x": [0, 1], "y": [0.75, 1]}."""
    v = v if isinstance(v, dict) else {}
    return {"x": c.pair(v.get("x"), 0, 1, default[0], f"{where}.x"),
            "y": c.pair(v.get("y"), 0, 1, default[1], f"{where}.y")}


def _movers(c: _Check, v, where: str) -> List[dict]:
    """Moving objects: a picture (or animation) that moves along a path inside its bounds."""
    out = []
    for i, m in enumerate((v or [])[:8] if isinstance(v, list) else []):
        if not isinstance(m, dict):
            continue
        w = f"{where}[{i}]"
        art = _art(c, m.get("art", {k: m[k] for k in ("image", "frames", "sheet", "fps", "columns") if k in m}),
                   f"{w}.art", required=True)
        if not art:
            continue
        pts = []
        for j, pt in enumerate((m.get("points") or [])[:16] if isinstance(m.get("points"), list) else []):
            if isinstance(pt, list) and len(pt) == 2:
                pts.append((c.num(pt[0], 0, 1, 0.5, f"{w}.points[{j}]"), c.num(pt[1], 0, 1, 0.5, f"{w}.points[{j}]")))
        path = c.choice(m.get("path"), PATHS, "walk", f"{w}.path")
        routine = _routine(c, m.get("routine"), f"{w}.routine") if path == "routine" else None
        if path == "routine" and routine is None:
            c.warnings.append(f"{w}: path 'routine' needs a 'routine' with steps – using 'walk'")
            path = "walk"
        if path == "points" and len(pts) < 2:
            c.warnings.append(f"{w}: path 'points' needs at least 2 points – using 'walk'")
            path = "walk"
        out.append({"art": art, "count": int(c.num(m.get("count"), 1, 12, 1, f"{w}.count")),
                    "size": c.pair(m.get("size"), 8, 300, (48.0, 48.0), f"{w}.size"),
                    "bounds": _bounds(c, m.get("bounds"), f"{w}.bounds",
                                      ((0.0, 1.0), (0.82, 1.0)) if path == "walk" else ((0.0, 1.0), (0.0, 1.0))),
                    "path": path, "points": pts,
                    "speed": c.pair(m.get("speed"), 1, 800, (60.0, 60.0), f"{w}.speed"),
                    "every": c.num(m.get("every"), 0, 120, 0, f"{w}.every"),
                    "flip": bool(m.get("flip", True)),
                    "face": c.choice(m.get("face"), ("right", "left"), "right", f"{w}.face"),
                    "motion": _motion(c, m.get("motion"), f"{w}.motion"),
                    "opacity": c.num(m.get("opacity"), 0, 1, 0.9, f"{w}.opacity"),
                    "front": bool(m.get("front", path == "routine")),
                    "states": _states(c, m.get("states"), f"{w}.states"),
                    "routine": routine})
        if path == "routine":
            out[-1]["count"] = 1
    return out


STATE_RE = re.compile(r"^[a-z][a-z0-9_]{0,19}$")
BADGE_STYLES = ("plain", "pill", "ring", "glow")
BADGE_KINDS = ("broadcaster", "moderator", "vip", "subscriber", "founder", "og", "staff", "verified", "partner", "friend",
               "sub_gifter", "*") + PLATFORMS


def badge_kind(b: dict) -> str:
    """moderator / vip / subscriber … for a message badge (Kick's own kinds lose their "kick_")."""
    k = str(b.get("icon") or "").lower()
    if k.startswith("kick_"):
        k = k[5:]
    if not k:
        k = re.sub(r"[^a-z0-9]+", "_", str(b.get("title") or "").lower()).strip("_")
    return k


EVENT_PATTERNS = ("none", "stripes", "grid", "scan", "dots", "hatch", "checks", "pixel", "wave")
EVENT_KINDS = ("donate", "sub", "gift", "redeem", "follow", "raid", "notice")


def _events(c: _Check, v, where: str) -> Optional[dict]:
    """How event cards (donation, sub, gift …) look in this theme – only the keys given (theme_look fills the rest)."""
    if v is None:
        return None
    if not isinstance(v, dict):
        c.warnings.append(f"{where}: must be an object")
        return None
    out = {}
    for k in ("box", "box2", "border", "text", "pattern_color"):
        if v.get(k) is not None:
            out[k] = c.color(v.get(k), "#000000", f"{where}.{k}")
    for k in ("name", "accent", "glow_color"):              # a colour, or "kind" = the event's own colour
        if v.get(k) is not None:
            out[k] = "kind" if v.get(k) == "kind" else c.color(v.get(k), "#ffffff", f"{where}.{k}")
    for k, lo, hi in (("border_width", 0, 6), ("radius", 0, 30), ("glow", 0, 1.5), ("bar_width", 0, 12),
                      ("texture_opacity", 0, 1)):
        if v.get(k) is not None:
            out[k] = c.num(v.get(k), lo, hi, lo, f"{where}.{k}")
    for k, opts, dflt in (("corners", ("round", "cut", "square", "ticket"), "round"), ("pattern", EVENT_PATTERNS, "none"),
                          ("bar", ("start", "top", "bottom", "none"), "start")):
        if v.get(k) is not None:
            out[k] = c.choice(v.get(k), opts, dflt, f"{where}.{k}")
    if v.get("font") is not None:
        out["font"] = str(v.get("font"))[:60]
    if v.get("caps") is not None:
        out["caps"] = bool(v.get("caps"))
    if v.get("texture") is not None:
        img = c.image(v.get("texture"), f"{where}.texture")
        if img:
            out["texture"] = img
    if isinstance(v.get("kinds"), dict):
        out["kinds"] = {}
        for k, col in v["kinds"].items():
            if k not in EVENT_KINDS:
                c.warnings.append(f"{where}.kinds.{k}: unknown – use {', '.join(EVENT_KINDS)}")
                continue
            out["kinds"][k] = c.color(col, "#ffffff", f"{where}.kinds.{k}")
    known = {"box", "box2", "border", "text", "pattern_color", "name", "accent", "glow_color", "border_width", "radius",
             "glow", "bar_width", "texture_opacity", "corners", "pattern", "bar", "font", "caps", "texture", "kinds"}
    for k in v:
        if k not in known:
            c.warnings.append(f"{where}.{k}: unknown key – use {', '.join(sorted(known))}")
    return out


BAR_SHAPES = ("round", "soft", "square", "cut", "slant", "pixel")


def _bars(c: _Check, v, where: str) -> Optional[dict]:
    """How trigger progress bars look in this theme ("Bars follow the chat theme") – only the keys given."""
    if v is None:
        return None
    if not isinstance(v, dict):
        c.warnings.append(f"{where}: must be an object")
        return None
    out = {}
    for k in ("track", "fill", "fill2", "border", "label", "glow_color"):
        if v.get(k) is not None:
            out[k] = c.color(v.get(k), "#ffffff", f"{where}.{k}")
    if v.get("palette") is not None:
        if isinstance(v["palette"], list):
            out["palette"] = [c.color(x, "#ffffff", f"{where}.palette") for x in v["palette"][:6]]
        else:
            c.warnings.append(f"{where}.palette: must be a list of colours")
    for k, lo, hi in (("border_width", 0, 6), ("glow", 0, 1.5), ("texture_opacity", 0, 1), ("segments", 0, 40)):
        if v.get(k) is not None:
            out[k] = c.num(v.get(k), lo, hi, lo, f"{where}.{k}")
    if "segments" in out:
        out["segments"] = int(out["segments"])
    if v.get("shape") is not None:
        out["shape"] = c.choice(v.get("shape"), BAR_SHAPES, "round", f"{where}.shape")
    if v.get("font") is not None:
        out["font"] = str(v.get("font"))[:60]
    for k in ("caps", "gloss"):
        if v.get(k) is not None:
            out[k] = bool(v.get(k))
    for k in ("texture", "complete_image"):
        if v.get(k) is not None:
            img = c.image(v.get(k), f"{where}.{k}")
            if img:
                out[k] = img
    if v.get("complete") is not None:
        import bar_fx
        out["complete"] = c.choice(v.get("complete"), bar_fx.NAMES, "shine", f"{where}.complete")
    known = {"track", "fill", "fill2", "border", "label", "glow_color", "palette", "border_width", "glow",
             "texture_opacity", "segments", "shape", "font", "caps", "gloss", "texture", "complete", "complete_image"}
    for k in v:
        if k not in known:
            c.warnings.append(f"{where}.{k}: unknown key – use {', '.join(sorted(known))}")
    return out


def _games(c: _Check, v, where: str) -> Optional[dict]:
    """How the chat games' box (poll / raffle) looks in this theme ("Games ▸ Follow the chat theme") – game_look.py."""
    if v is None:
        return None
    if not isinstance(v, dict):
        c.warnings.append(f"{where}: must be an object")
        return None
    out = {}
    for k in ("poll", "raffle", "win", "box", "box2", "border", "text", "muted", "pattern_color"):
        if v.get(k) is not None:
            out[k] = c.color(v.get(k), "#ffffff", f"{where}.{k}")
    if v.get("options") is not None:
        if isinstance(v["options"], list):
            out["options"] = [c.color(x, "#ffffff", f"{where}.options") for x in v["options"][:6]]
        else:
            c.warnings.append(f"{where}.options: must be a list of colours")
    for k, lo, hi in (("border_width", 0, 6), ("texture_opacity", 0, 1)):
        if v.get(k) is not None:
            out[k] = c.num(v.get(k), lo, hi, lo, f"{where}.{k}")
    if v.get("pattern") is not None:
        import theme_look
        out["pattern"] = c.choice(v.get("pattern"), theme_look.PATTERNS, "none", f"{where}.pattern")
    if v.get("tint") is not None:
        out["tint"] = bool(v.get("tint"))
    if v.get("texture") is not None:
        img = c.image(v.get("texture"), f"{where}.texture")
        if img:
            out["texture"] = img
    known = {"poll", "raffle", "win", "box", "box2", "border", "text", "muted", "pattern_color", "options",
             "border_width", "texture_opacity", "pattern", "tint", "texture"}
    for k in v:
        if k not in known:
            c.warnings.append(f"{where}.{k}: unknown key – use {', '.join(sorted(known))}")
    return out


def _counters(c: _Check, v, where: str) -> Optional[dict]:
    """Viewer counter colours: site chips (outline / fill / text) and the total chip (accent → accent2, its text)."""
    if v is None:
        return None
    if not isinstance(v, dict):
        c.warnings.append(f"{where}: must be an object")
        return None
    out = {k: c.color(v.get(k), "", f"{where}.{k}") if v.get(k) else ""
           for k in ("outline", "fill", "text", "accent", "accent2", "accent_text", "total_outline")}
    out["radius"] = c.num(v.get("radius"), 0, 30, 0, f"{where}.radius") if v.get("radius") is not None else None
    out["glow"] = bool(v["glow"]) if isinstance(v.get("glow"), bool) else None
    return out


def _badges(c: _Check, v, where: str) -> Optional[dict]:
    """How a theme shows badges: size, place, a frame style, and its own (maybe animated) pictures per kind."""
    if v is None:
        return None
    if not isinstance(v, dict):
        c.warnings.append(f"{where}: must be an object")
        return None
    imgs = {}
    raw = v.get("images") if isinstance(v.get("images"), dict) else {}
    for k, art in list(raw.items())[:24]:
        if k not in BADGE_KINDS:
            c.warnings.append(f"{where}.images.{k}: unknown – use {', '.join(BADGE_KINDS)}")
            continue
        a = _art(c, art, f"{where}.images.{k}")
        if a:
            imgs[k] = a
    return {"show": bool(v.get("show", True)), "platform": bool(v.get("platform", True)),
            "size": c.num(v.get("size"), 0.5, 2.5, 1.0, f"{where}.size"),
            "position": c.choice(v.get("position"), ("before", "after"), "before", f"{where}.position"),
            "style": c.choice(v.get("style"), BADGE_STYLES, "plain", f"{where}.style"),
            "bg": c.color(v.get("bg"), "#000000aa", f"{where}.bg") if v.get("bg") else "#000000aa",
            "ring": c.color(v.get("ring"), "", f"{where}.ring") if v.get("ring") else "",
            "motion": _badge_motion(c, v.get("motion"), f"{where}.motion"), "images": imgs}


def _badge_motion(c: _Check, v, where: str) -> dict:
    m = _motion(c, v, where)
    if m.get("type") not in ("none", "pulse", "bob", "spin", "float"):
        c.warnings.append(f"{where}: badges use a named motion – pulse, bob, spin or float")
        return {"type": "none"}
    return m


def _states(c: _Check, v, where: str) -> Dict[str, dict]:
    """Named animations of one character: {"walk": art, "jump": art, "sit": art, …}."""
    out: Dict[str, dict] = {}
    if v is None:
        return out
    if not isinstance(v, dict):
        c.warnings.append(f"{where}: must be an object like {{\"walk\": {{…}}, \"sit\": {{…}}}}")
        return out
    for name, art in list(v.items())[:12]:
        if not STATE_RE.match(str(name)):
            c.warnings.append(f"{where}.{name}: state names are lower-case words (walk, run, jump, sit …)")
            continue
        a = _art(c, art, f"{where}.{name}")
        if a:
            out[name] = a
    return out


def _routine(c: _Check, v, where: str) -> Optional[dict]:
    """What a character does when something happens in chat (see characters.py)."""
    import characters as ch
    if not isinstance(v, dict) or not isinstance(v.get("steps"), list) or not v["steps"]:
        return None
    when = v.get("when", ["special"])
    when = [when] if isinstance(when, str) else (when if isinstance(when, list) else [])
    bad = [x for x in when if x not in ch.WHEN]
    if bad:
        c.warnings.append(f"{where}.when: unknown {bad} – use some of {', '.join(ch.WHEN)}")
    when = [x for x in when if x in ch.WHEN] or ["special"]
    steps = []
    for i, st in enumerate(v["steps"][:16]):
        w = f"{where}.steps[{i}]"
        if not isinstance(st, dict):
            continue
        kinds = [k for k in ch.STEP_KINDS if k in st]
        kind = kinds[0] if kinds else None
        if kind is None:
            c.warnings.append(f"{w}: needs one of {', '.join(ch.STEP_KINDS)}")
            continue
        if len(kinds) > 1:
            c.warnings.append(f"{w}: one step does one thing – {kinds} found, using '{kind}' (make a step for each)")
        arg = st[kind]
        if kind == "go":
            arg = c.choice(arg, ("target", "offscreen", "floor"), "target", f"{w}.go")
        elif kind == "jump":
            arg = c.choice(arg, ("target", "floor", "next", "up", "down", "random"), "target", f"{w}.jump")
        elif kind == "hop_messages":
            arg = int(c.num(arg, 1, 10, 2, f"{w}.hop_messages"))
        else:
            arg = c.num(arg, 0.1, 60, 2, f"{w}.{kind}")
        step = {"kind": kind, "arg": arg,
                "state": str(st["state"]) if isinstance(st.get("state"), str) and STATE_RE.match(st["state"]) else None,
                "speed": c.num(st.get("speed"), 5, 900, 140 if kind == "go" else 60, f"{w}.speed"),
                "height": c.num(st.get("height"), 0, 400, 50 if kind == "jump" else 40, f"{w}.height"),
                "duration": c.num(st.get("duration"), 0.1, 5, 0.6 if kind == "jump" else 0.55, f"{w}.duration"),
                "at": c.num(st.get("at"), 0, 1, 0.7, f"{w}.at"), "x": None, "y": None,
                "chance": c.num(st.get("chance"), 0, 1, 1, f"{w}.chance")}
        if st.get("hit") is not None:                        # 5.4: when (s) this step shakes the message under it
            hits = st["hit"] if isinstance(st["hit"], list) else [st["hit"]]
            step["hit"] = sorted(c.num(x, 0, 60, 0, f"{w}.hit") for x in hits[:8])
        if kind == "free":
            for key in ("x", "y"):
                if st.get(key) is not None:
                    e = mm.check(st[key], mm.CHAR_VARS)
                    if e:
                        c.warnings.append(f"{w}.{key}: {e}")
                    else:
                        step[key] = str(st[key])
                        step[key + "_js"] = mm.compile_formula(st[key], mm.CHAR_VARS).js()   # for the OBS page
        steps.append(step)
    if not steps:
        return None
    return {"when": when, "target": c.choice(v.get("target"), ch.TARGETS, "self", f"{where}.target"),
            "cooldown": c.num(v.get("cooldown"), 0, 600, 6, f"{where}.cooldown"),
            "chance": c.num(v.get("chance"), 0, 1, 1, f"{where}.chance"),
            "reach": int(c.num(v.get("reach"), 1, 30, 30, f"{where}.reach")), "steps": steps,
            "leave": "last" if v.get("leave") == "last" else "floor"}   # when its message is gone: by its own last step / over the floor


MAX_DECOR = 14                                      # a message shows one per "group", so many can take turns


def _decor(c: _Check, v, where: str) -> List[dict]:
    """Pictures stuck to the message box or name tab (corner flames, a mustard zigzag…)."""
    out = []
    if isinstance(v, list) and len(v) > MAX_DECOR:
        c.warnings.append(f"{where}: only the first {MAX_DECOR} are used")
    for i, d in enumerate((v or [])[:MAX_DECOR] if isinstance(v, list) else []):
        if not isinstance(d, dict):
            continue
        w = f"{where}[{i}]"
        art = _art(c, d.get("art", {k: d[k] for k in ("image", "frames", "sheet", "fps", "columns") if k in d}),
                   f"{w}.art", required=True)
        if not art:
            continue
        out.append({"art": art, "on": c.choice(d.get("on"), ("box", "tab"), "box", f"{w}.on"),
                    "anchor": c.choice(d.get("anchor"), ("top-left", "top-right", "bottom-left", "bottom-right", "top",
                                                         "bottom", "left", "right", "center", "stretch-bottom", "stretch-top"),
                                       "top-right", f"{w}.anchor"),
                    "size": c.num(d.get("size"), 4, 200, 24, f"{w}.size"),
                    "opacity": c.num(d.get("opacity"), 0, 1, 0.85, f"{w}.opacity"),
                    "inside": bool(d.get("inside", True)),
                    "mirror_rtl": bool(d.get("mirror_rtl", True)),
                    "motion": _motion(c, d.get("motion"), f"{w}.motion"),
                    # variety (5.2): so the messages don't all look the same
                    "group": str(d.get("group") or "")[:24],          # one of the decors with this group per message
                    "chance": c.num(d.get("chance"), 0, 1, 1, f"{w}.chance"),     # share of messages that show it
                    "slide": c.num(d.get("slide"), 0, 1, 0, f"{w}.slide"),        # random spot along its edge
                    "fill": bool(d.get("fill", False)),        # stretch-…: the OBS page stretches the whole picture too
                    "phase": c.choice(d.get("phase"), ("same", "random"), "same", f"{w}.phase"),
                    "special": d.get("special") is not False})        # 5.4: false = not on messages with their own character
    return out


def _art(c: _Check, v, where: str, required: bool = False) -> Optional[dict]:
    """A picture that may move: {"image": …} | {"frames": [...], "fps": …} | {"sheet": …, "frames": n, "columns": m}."""
    if v is None:
        if required:
            c.errors.append(f"{where}: a picture is required")
        return None
    if isinstance(v, str):
        v = {"image": v}
    if not isinstance(v, dict):
        c.errors.append(f"{where}: must be a picture name or an object")
        return None
    out = {"fps": c.num(v.get("fps"), 1, 60, 8, f"{where}.fps"), "loop": bool(v.get("loop", True))}
    if isinstance(v.get("frames"), list):
        if len(v["frames"]) > 240:
            c.warnings.append(f"{where}.frames: more than 240 files – use a sprite sheet for long animations")
        frames = [c.image(f, f"{where}.frames[{i}]") for i, f in enumerate(v["frames"][:240])]
        frames = [f for f in frames if f]
        if not frames:
            return None
        out["frames"] = frames
    elif v.get("sheet") is not None:
        sheet = c.image(v.get("sheet"), f"{where}.sheet")
        if not sheet:
            return None
        out["sheet"] = sheet
        out["count"] = int(c.num(v.get("frames"), 1, 512, 1, f"{where}.frames"))
        out["columns"] = int(c.num(v.get("columns"), 1, 64, min(out["count"], 64), f"{where}.columns"))
        cols = out["columns"]
        rows = -(-out["count"] // cols)
        size = image_size(c.folder / sheet)
        if size and (size[0] % cols or size[1] % rows):
            c.warnings.append(f"{where}.sheet: '{sheet}' is {size[0]}×{size[1]} px, which does not divide into "
                              f"{cols} columns × {rows} rows – frames drift or get cut; make it a multiple of the grid")
        elif size and c.deep and sheet.lower().endswith((".png", ".webp")) and (sheet, cols, rows) not in c.files_cut:
            c.files_cut.add((sheet, cols, rows))
            lines = _sheet_cut(c.folder / sheet, cols, rows)
            if lines:
                c.warnings.append(f"{where}.sheet: in '{sheet}' the pictures cross the grid ({', '.join(lines[:4])}"
                                  f"{' …' if len(lines) > 4 else ''}) – parts of one frame show in the next; draw each "
                                  f"frame inside its own {size[0] // cols}×{size[1] // rows} px cell")
    else:
        img = c.image(v.get("image"), f"{where}.image", required=True)
        if not img:
            return None
        out["image"] = img
    return out


# ══════════════════════════════════════════════════════════════════════════════
# A whole pack
# ══════════════════════════════════════════════════════════════════════════════

def _theme(c: _Check, t: dict) -> dict:
    col = t.get("colors") if isinstance(t.get("colors"), dict) else {}
    colors = {k: c.color(col.get(k), DEFAULT_COLORS[k], f"theme.colors.{k}") for k in DEFAULT_COLORS if k != "box_opacity"}
    colors["box_opacity"] = c.num(col.get("box_opacity"), 0, 1, DEFAULT_COLORS["box_opacity"], "theme.colors.box_opacity")
    shape = t.get("shape") if isinstance(t.get("shape"), dict) else {}
    glow = shape.get("glow") if isinstance(shape.get("glow"), dict) else {}
    nf = t.get("name_font") if isinstance(t.get("name_font"), dict) else {}
    tex = t.get("textures") if isinstance(t.get("textures"), dict) else {}
    bg = t.get("background") if isinstance(t.get("background"), dict) else {}
    out = {
        "colors": colors,
        "radius": c.num(shape.get("radius"), 0, 30, 14, "theme.shape.radius"),
        "border_width": c.num(shape.get("border_width"), 0, 6, 1.5, "theme.shape.border_width"),
        "outline": c.color(shape.get("outline"), "", "theme.shape.outline") if shape.get("outline") else "",
        "glow": {"color": c.color(glow.get("color"), colors["border"], "theme.shape.glow.color"),
                 "strength": c.num(glow.get("strength"), 0, 1.5, 0.45, "theme.shape.glow.strength"),
                 "pulse": c.num(glow.get("pulse"), 0, 10, 0, "theme.shape.glow.pulse")},
        "name_font": {"family": str(nf.get("family") or "")[:40],
                      "weight": int(c.num(nf.get("weight"), 100, 900, 700, "theme.name_font.weight")),
                      "italic": bool(nf.get("italic", False)), "caps": bool(nf.get("caps", False)),
                      "spacing": c.num(nf.get("spacing"), -10, 40, 0, "theme.name_font.spacing")},
        "textures": {"box": c.image(tex.get("box"), "theme.textures.box"),
                     "tab": c.image(tex.get("tab"), "theme.textures.tab"),
                     "opacity": c.num(tex.get("opacity"), 0, 1, 0.5, "theme.textures.opacity"),
                     # 5.2: the box texture slowly moves, [x, y] px per second
                     "drift": list(c.pair(tex.get("drift"), -40, 40, (0.0, 0.0), "theme.textures.drift")),
                     # 5.2: each message starts at its own random spot of the box tile (no two look alike)
                     "scatter": bool(tex.get("scatter", False))},
        "icon": c.image(t.get("icon"), "theme.icon"),
        "background": {"gradient": [c.color(g, "#000000", "theme.background.gradient") for g in
                                    (bg.get("gradient") or [])[:4]] if isinstance(bg.get("gradient"), list) else [],
                       "layers": [], "particles": _particles(c, bg.get("particles"), "theme.background.particles"),
                       "movers": _movers(c, bg.get("movers"), "theme.background.movers")},
        "decor": _decor(c, t.get("decor"), "theme.decor"),
        "big_effects": [],
        "rain": None,
        "motion": None,
        "badges": _badges(c, t.get("badges"), "theme.badges"),
        "counters": _counters(c, t.get("counters"), "theme.counters"),
        "events": _events(c, t.get("events"), "theme.events"),
        "bars": _bars(c, t.get("bars"), "theme.bars"),
        "games": _games(c, t.get("games"), "theme.games"),
        "shape_spec": msg_shape.parse(shape, c.num(shape.get("radius"), 0, 30, 14, "theme.shape.radius"), c.warnings,
                                      c.color, c.image),
    }
    if t.get("motion") is not None:                   # message motion (formulas) – checked here, run by motion.py
        _m, problems = motion.parse(t.get("motion"), "theme.motion")
        c.warnings.extend(problems)
        if isinstance(t.get("motion"), dict):
            out["motion"] = t["motion"]
    for i, L in enumerate((bg.get("layers") or [])[:5] if isinstance(bg.get("layers"), list) else []):
        if not isinstance(L, dict):
            continue
        img = c.image(L.get("image"), f"theme.background.layers[{i}].image", required=True)
        if img:
            out["background"]["layers"].append({
                "image": img,
                "anchor": c.choice(L.get("anchor"), ("bottom", "top", "center", "fill", "tile"), "bottom",
                                   f"theme.background.layers[{i}].anchor"),
                "opacity": c.num(L.get("opacity"), 0, 1, 0.6, f"theme.background.layers[{i}].opacity"),
                "height": c.num(L.get("height"), 0.05, 1, 0.35, f"theme.background.layers[{i}].height"),
                "repeat": bool(L.get("repeat", False)),   # keeps its proportions and repeats sideways (never stretched)
                "motion": _motion(c, L.get("motion"), f"theme.background.layers[{i}].motion")})
    for i, fx in enumerate((t.get("big_effects") or [])[:4] if isinstance(t.get("big_effects"), list) else []):
        if not isinstance(fx, dict):
            continue
        steps = _steps(c, fx.get("steps"), f"theme.big_effects[{i}].steps")
        dur = c.num(fx.get("duration"), 0.4, 5, 1.8, f"theme.big_effects[{i}].duration")
        for j, stp in enumerate(steps):
            end = stp.get("at", 0) + stp.get("length", 1) + stp.get("stagger", 0) * max(0, stp.get("count", 1) - 1)
            if end > dur + 0.01:
                c.warnings.append(f"theme.big_effects[{i}].steps[{j}]: ends at {end:.2f} s but the effect is cut at "
                                  f"duration {dur:g} s – the end won't show")
        if steps:
            out["big_effects"].append({"name": c.text(fx.get("name"), f"theme.big_effects[{i}].name"),
                                       "duration": c.num(fx.get("duration"), 0.4, 5, 1.8, f"theme.big_effects[{i}].duration"),
                                       "steps": steps})
    if isinstance(t.get("rain"), dict):
        img = c.image(t["rain"].get("image"), "theme.rain.image")
        emoji = t["rain"].get("emoji") if isinstance(t["rain"].get("emoji"), str) else None
        if img or emoji:
            out["rain"] = {"image": img, "emoji": emoji, "size": c.num(t["rain"].get("size"), 12, 96, 32, "theme.rain.size")}
    return out


STEP_KINDS = ("flash", "burst", "sprite", "ring", "text")


def _steps(c: _Check, v, where: str) -> List[dict]:
    out = []
    for i, s in enumerate((v or [])[:8] if isinstance(v, list) else []):
        if not isinstance(s, dict) or len(s) != 1:
            c.warnings.append(f"{where}[{i}]: each step is one of {', '.join(STEP_KINDS)} – skipped")
            continue
        kind, d = next(iter(s.items()))
        if kind not in STEP_KINDS or not isinstance(d, dict):
            c.warnings.append(f"{where}[{i}]: unknown step '{kind}' – skipped")
            continue
        w = f"{where}[{i}].{kind}"
        st = {"kind": kind, "at": c.num(d.get("at"), 0, 5, 0, f"{w}.at"),
              "length": c.num(d.get("length"), 0.05, 5, 1.0, f"{w}.length"),
              "color": c.color(d.get("color"), "#ffffff", f"{w}.color")}
        if kind == "flash":
            st["strength"] = c.num(d.get("strength"), 0, 1, 0.35, f"{w}.strength")
        elif kind == "burst":
            st["emoji"] = d.get("emoji") if isinstance(d.get("emoji"), str) and len(d["emoji"]) <= 8 else None
            st["image"] = c.image(d.get("image"), f"{w}.image") if d.get("image") is not None else None
            if not st["emoji"] and not st["image"]:
                st["emoji"] = "✨"
            st["count"] = int(c.num(d.get("count"), 1, 60, 16, f"{w}.count"))
            st["speed"] = c.pair(d.get("speed"), 0, 900, (180.0, 420.0), f"{w}.speed")
            st["size"] = c.pair(d.get("size"), 6, 160, (16.0, 30.0), f"{w}.size")
            st["spin"] = c.num(d.get("spin"), -1440, 1440, 240, f"{w}.spin")
            st["gravity"] = c.num(d.get("gravity"), -1200, 1200, 260, f"{w}.gravity")
        elif kind == "sprite":
            st["art"] = _art(c, d.get("image") if "image" in d and not isinstance(d.get("image"), dict) else
                             {k: d[k] for k in ("image", "frames", "sheet", "fps", "columns", "loop") if k in d}, f"{w}", required=True)
            if not st["art"]:
                continue
            ends = ("left", "right", "top", "bottom", "message", "center", "random-side")
            st["from"] = c.choice(d.get("from"), ends, "left", f"{w}.from")
            st["to"] = c.choice(d.get("to"), ends, "right", f"{w}.to")
            st["y"] = c.num(d.get("y"), 0, 1, 0.6, f"{w}.y")
            st["size"] = c.num(d.get("size"), 16, 400, 100, f"{w}.size")
            st["count"] = int(c.num(d.get("count"), 1, 12, 1, f"{w}.count"))
            st["stagger"] = c.num(d.get("stagger"), 0, 2, 0.15, f"{w}.stagger")
            st["spread"] = c.num(d.get("spread"), 0, 200, 20, f"{w}.spread")
            st["route"] = c.choice(d.get("route"), ("line", "arc", "hop"), "line", f"{w}.route")
            st["flip"] = bool(d.get("flip", True))
            st["face"] = c.choice(d.get("face"), ("right", "left"), "right", f"{w}.face")
            st["motion"] = _motion(c, d.get("motion"), f"{w}.motion")
        elif kind == "ring":
            st["max_radius"] = c.num(d.get("max_radius"), 20, 800, 220, f"{w}.max_radius")
            st["width"] = c.num(d.get("width"), 1, 20, 3, f"{w}.width")
        elif kind == "text":
            st["text"] = c.text(d.get("text"), f"{w}.text", 40) or {"en": "WOW!"}
            st["size"] = c.num(d.get("size"), 12, 120, 44, f"{w}.size")
            st["outline"] = c.color(d.get("outline"), "#000000", f"{w}.outline")
            st["pop"] = bool(d.get("pop", True))
            st["font"] = str(d.get("font") or "Arial Black")[:60]
            st["y"] = None if d.get("y") is None else c.num(d.get("y"), 0, 1, 0.5, f"{w}.y")      # given: middle of the chat at y
        out.append(st)
    return out


def _look(c: _Check, v, where: str) -> dict:
    v = v if isinstance(v, dict) else {}
    col = v.get("colors") if isinstance(v.get("colors"), dict) else {}
    glow = v.get("glow") if isinstance(v.get("glow"), dict) else {}
    say = v.get("say") if isinstance(v.get("say"), dict) else {}
    lines = say.get("lines")
    if isinstance(lines, list):
        lines = {"en": lines}
    lines = lines if isinstance(lines, dict) else {}
    ch = v.get("character")
    char = None
    if isinstance(ch, dict):
        art = _art(c, {k: ch[k] for k in ("image", "frames", "sheet", "fps", "columns") if k in ch}, f"{where}.character")
        if art:
            char = {"art": art, "size": c.num(ch.get("size"), 0.3, 2.0, 1.0, f"{where}.character.size"),
                    "side": c.choice(ch.get("side"), ("end", "start"), "end", f"{where}.character.side"),
                    # stand: in its corner · walk: back and forth along the message's bottom edge ·
                    # orbit: flies around the message · peek: pops up from behind the box now and then ·
                    # bounce: hops in its corner
                    "path": c.choice(ch.get("path"), ("stand", "walk", "orbit", "peek", "bounce"), "stand",
                                     f"{where}.character.path"),
                    "speed": c.num(ch.get("speed"), 5, 400, 40, f"{where}.character.speed"),
                    "face": c.choice(ch.get("face"), ("right", "left"), "right", f"{where}.character.face"),
                    "motion": _motion(c, ch.get("motion"), f"{where}.character.motion"),
                    "loop": c.num(ch.get("loop"), 0.3, 30, 2.0, f"{where}.character.loop"),
                    "flip_rtl": bool(ch.get("flip_rtl", True))}
    return {
        "colors": {k: c.color(col.get(k), "", f"{where}.colors.{k}") if col.get(k) else ""
                   for k in ("box", "border", "name", "text", "tab")},
        "glow": {"color": c.color(glow.get("color"), "#ffffff", f"{where}.glow.color") if glow else "",
                 "strength": c.num(glow.get("strength"), 0, 1.5, 0.6, f"{where}.glow.strength"),
                 "pulse": c.num(glow.get("pulse"), 0, 10, 0, f"{where}.glow.pulse")},
        "texture": c.image(v.get("texture"), f"{where}.texture"),
        "texture_opacity": c.num(v.get("texture_opacity"), 0, 1, 0.45, f"{where}.texture_opacity"),
        "character": char,
        "say": {"lines": {k: [str(x)[:40] for x in ls if isinstance(x, str)][:12]
                          for k, ls in lines.items() if k in ("en", "fa") and isinstance(ls, list)},
                "every": c.num(say.get("every"), 2, 60, 7, f"{where}.say.every")},
        "particles": _particles(c, v.get("particles"), f"{where}.particles"),
    }


def validate(folder, app_version: Optional[str] = None, deep: bool = False) -> Tuple[Optional[dict], List[str], List[str]]:
    """Check a pack folder → (pack, errors, warnings).  *pack* is None when it can't be used.
    *deep* also decodes sprite sheets to find art cut by the grid (slower – used by pack_tool)."""
    folder = Path(folder)
    c = _Check(folder, deep)
    pj = folder / "pack.json"
    if not pj.is_file():
        return None, [f"{folder.name}: pack.json is missing"], []
    try:
        if pj.stat().st_size > 256 * 1024:
            return None, ["pack.json is bigger than 256 KB"], []
        raw = json.loads(pj.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        return None, [f"pack.json is not valid JSON: {e}"], []
    if not isinstance(raw, dict):
        return None, ["pack.json must be a JSON object { … }"], []
    if raw.get("format") != FORMAT:
        c.errors.append(f"'format' must be {FORMAT}")
    pid = raw.get("id")
    if not isinstance(pid, str) or not ID_RE.match(pid):
        c.errors.append("'id' must be 2–40 lower-case letters, digits, '_' or '-' (e.g. \"neon_cat\")")
        pid = None
    if app_version and raw.get("min_app") and parse_version(raw["min_app"]) > parse_version(app_version):
        c.errors.append(f"needs RetChat {raw['min_app']} or newer")
    total = sum(f.stat().st_size for f in folder.iterdir() if f.is_file())
    if total > MAX_PACK:
        c.errors.append(f"the pack folder is bigger than {MAX_PACK // (1024 * 1024)} MB")
    name = c.text(raw.get("name"), "name", 40) or ({"en": pid} if pid else {})
    pack = {"id": pid, "version": str(raw.get("version") or "1.0.0")[:20], "name": name,
            "author": str(raw.get("author") or "")[:60], "folder": str(folder), "theme": None, "users": [],
            "category": c.choice(raw.get("category"), ("downloaded", "game", "streamer"), "downloaded", "category")}
    if isinstance(raw.get("theme"), dict):
        pack["theme"] = _theme(c, raw["theme"])
    for i, u in enumerate((raw.get("users") or [])[:20] if isinstance(raw.get("users"), list) else []):
        if not isinstance(u, dict):
            continue
        names = [str(n).strip().lstrip("@").lower() for n in (u.get("names") or []) if isinstance(n, str) and n.strip()]
        if not names:
            c.warnings.append(f"users[{i}]: no 'names' – skipped")
            continue
        plats = [p for p in (u.get("platforms") or ["*"]) if p == "*" or p in PLATFORMS] or ["*"]
        pack["users"].append({"names": names[:20], "platforms": plats, "override": bool(u.get("override", False)),
                              "look": _look(c, u.get("look"), f"users[{i}].look")})
    new46 = isinstance(raw.get("theme"), dict) and (
        any(k in raw["theme"] for k in ("motion", "badges", "counters", "events", "bars"))
        or any(k in (raw["theme"].get("shape") or {}) for k in ("box", "tab", "avatar", "gap", "compact_radius"))
        or any(isinstance(m, dict) and ("states" in m or m.get("path") == "routine")
               for m in ((raw["theme"].get("background") or {}).get("movers") or [])))
    if new46 and parse_version(raw.get("min_app") or "0") < parse_version("4.6"):
        c.warnings.append("the pack uses 4.6 features (motion, shape box/tab/avatar, badges, counters, states or a "
                          "routine) – set \"min_app\": \"4.6\", or RetChat 4.5 shows it without them")
    if not pack["theme"] and not pack["users"]:
        c.errors.append("the pack has neither a 'theme' nor 'users'")
    pack["files"] = sorted(c.files)
    if c.errors:
        return None, c.errors, c.warnings
    return pack, c.errors, c.warnings


# ══════════════════════════════════════════════════════════════════════════════
# Registry (what is loaded now)
# ══════════════════════════════════════════════════════════════════════════════

_PACKS: Dict[str, dict] = {}                          # id → pack
_USERS: Dict[str, List[Tuple[str, int]]] = {}         # lower-case name → [(pack id, user index)]
PROBLEMS: Dict[str, List[str]] = {}                   # folder → errors of packs that could not be loaded
_APP_VERSION = ""


def refresh(app_version: Optional[str] = None) -> Dict[str, dict]:
    """(Re)load every pack; later folders win; register themes with game_themes."""
    global _APP_VERSION
    if app_version:
        _APP_VERSION = app_version
    found: Dict[str, dict] = {}
    PROBLEMS.clear()
    for src, root in (("bundled", bundled_dir()), ("installed", packs_dir())):
        try:
            folders = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
        except OSError:
            continue
        for folder in folders:
            pack, errors, _warn = validate(folder, _APP_VERSION or None)
            if pack is None:
                PROBLEMS[str(folder)] = errors
                continue
            pack["source"] = src
            found[pack["id"]] = pack
    _PACKS.clear()
    _PACKS.update(found)
    _USERS.clear()
    for pid, pack in _PACKS.items():
        for i, u in enumerate(pack["users"]):
            for n in u["names"]:
                _USERS.setdefault(n, []).append((pid, i))
    _register_with_game_themes()
    return _PACKS


_MOTIONS: Dict[str, "motion.Motion"] = {}


def motion_of(pid: str):
    """The checked motion of a pack's theme (None when it has none)."""
    pack = _PACKS.get(pid)
    raw = pack["theme"].get("motion") if pack and pack.get("theme") else None
    if not raw:
        return None
    m = _MOTIONS.get(pid)
    if m is None or m.src is not raw:
        m = _MOTIONS[pid] = motion.parse(raw, f"{pid}: theme.motion")[0]
    return m


def all_packs() -> List[dict]:
    return sorted(_PACKS.values(), key=lambda p: p["id"])


def get(pid: str) -> Optional[dict]:
    return _PACKS.get(pid)


def is_pack_fx(fx) -> bool:
    return isinstance(fx, str) and fx.startswith(PREFIX)


def fx_of(pid: str) -> str:
    return PREFIX + pid


def pack_of_fx(fx) -> Optional[dict]:
    if not is_pack_fx(fx):
        return None
    return _PACKS.get(fx[len(PREFIX):].split("#", 1)[0])


def theme_of_fx(fx) -> Optional[dict]:
    p = pack_of_fx(fx)
    return p["theme"] if p else None


def label(text: Dict[str, str], lang: str = "en", default: str = "") -> str:
    return text.get(lang) or text.get("en") or next(iter(text.values()), default) if text else default


def picture(pack: dict, name: Optional[str]) -> Optional[Path]:
    return Path(pack["folder"]) / name if name else None


def solid(v: str) -> str:
    """#rrggbb from #rrggbbaa (RetChat's own colour settings have no alpha); other colours unchanged."""
    v = str(v or "")
    return v[:7] if len(v) == 9 and v.startswith("#") else v


def _alpha(v: str) -> float:
    v = str(v or "")
    try:
        return int(v[7:9], 16) / 255.0 if len(v) == 9 and v.startswith("#") else 1.0
    except ValueError:
        return 1.0


def app_theme(pack: dict) -> dict:
    """The pack's theme in RetChat's own theme keys (what apply_theme() sets).
    An alpha in the box colour (#rrggbbaa) becomes part of the box opacity."""
    c = pack["theme"]["colors"]
    return {"color_text": solid(c["text"]), "color_user": solid(c["name"]), "bubble_bg": solid(c["box"]),
            "name_bg": solid(c["tab"]), "border_color": solid(c["border"]), "bg": solid(c["background"]),
            "bubble_alpha": round(c["box_opacity"] * _alpha(c["box"]), 3),
            "theme_fx": fx_of(pack["id"]), "theme_font": "", "bg_alpha": 0.8}


# built-in themes that are drawn by a pack now: old theme_fx → the colours it used to set.  Saved settings and exports
# still say the old name; without the pack the old drawing (streamer_themes.py) is used.
REPLACED = {
    "r3stive": {"color_text": "#fff4e8", "color_user": "#ffd23f", "bubble_bg": "#150b09", "name_bg": "#c4161c",
                "border_color": "#ff7a1a", "bg": "#0a0505", "bubble_alpha": 0.93},
}


def replacement(fx: str) -> Optional[dict]:
    """The new theme (app_theme keys) for a built-in theme that moved into a pack, or None."""
    pack = _PACKS.get(fx) if fx in REPLACED else None
    return app_theme(pack) if pack and pack.get("theme") else None


def upgrade_style(style) -> None:
    """A saved style that still uses the old built-in theme gets its pack; colours the user changed stay."""
    old = getattr(style, "theme_fx", "")
    new = replacement(old)
    if not new:
        return
    for k, v in REPLACED[old].items():
        now = getattr(style, k, None)
        if (now.lower() == v if isinstance(v, str) and isinstance(now, str) else now == v):
            setattr(style, k, new[k])
    style.theme_fx = new["theme_fx"]


def theme_list(lang: str = "en", category: Optional[str] = None) -> List[Tuple[str, dict]]:
    """(name, theme) for every pack that has a theme – the "Downloaded themes" row; category="game" gives the packs
    that asked to sit with the game themes ("category": "game"), "streamer" those of the "Streamer themes" row,
    "downloaded" the others."""
    return [(label(p["name"], lang, p["id"]), app_theme(p)) for p in all_packs()
            if p["theme"] and (category is None or p.get("category", "downloaded") == category)]


# ── user looks ───────────────────────────────────────────────────────────────
def user_kind(name, platform: str = "") -> Optional[Tuple[str, bool]]:
    """("pack:<id>#<n>", override) for a chat name that has a pack look, else None."""
    k = str(name or "").strip().lstrip("@").lower()
    for pid, i in _USERS.get(k, []):
        u = _PACKS[pid]["users"][i]
        if "*" in u["platforms"] or not platform or platform in u["platforms"]:
            return f"{PREFIX}{pid}#{i}", u["override"]
    return None


def look_of(kind) -> Optional[Tuple[dict, dict]]:
    """(pack, look) for a "pack:<id>#<n>" special-user kind."""
    if not is_pack_fx(kind) or "#" not in kind:
        return None
    pid, _, n = kind[len(PREFIX):].partition("#")
    pack = _PACKS.get(pid)
    try:
        return pack, pack["users"][int(n)]["look"]
    except (TypeError, ValueError, IndexError, KeyError):
        return None


# ── hooking pack themes into game_themes' tables ─────────────────────────────
def _register_with_game_themes():
    try:
        import game_themes as gt
    except Exception:
        return
    for table in (gt.GAME_RAIN, gt.BURST_DUR, gt.VARIANTS):
        for k in [k for k in table if is_pack_fx(k)]:
            del table[k]
    for k in [k for k in gt.VARIANT_DUR if is_pack_fx(k)]:
        del gt.VARIANT_DUR[k]
    for pack in _PACKS.values():
        th = pack["theme"]
        if not th:
            continue
        fx = fx_of(pack["id"])
        if th["rain"]:
            gt.GAME_RAIN[fx] = fx
        effects = th["big_effects"]
        if effects:
            names = tuple(f"{fx}#{i}" for i in range(len(effects)))
            gt.VARIANTS[fx] = names
            gt.BURST_DUR[fx] = effects[0]["duration"]
            for n, e in zip(names, effects):
                gt.VARIANT_DUR[n] = e["duration"]
