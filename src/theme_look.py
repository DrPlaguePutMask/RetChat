"""The built-in themes' own message look: motion, message shape and a themed event card.

Packs bring these as data (theme.motion / theme.shape / theme.events); the built-in themes – the colour themes,
the effect themes, the game themes and the streamer themes – get theirs here, in the same formats, so the app
(chat_view) and the OBS page (app._obs_config → obs_server) use one path for both.

* ``motion(style)``  – a motion.Motion for the theme, or None (then motion.resolve falls back to "Animate in").
* ``shape(style)``   – a msg_shape spec for the colour / effect themes (game and streamer themes draw their own).
* ``event_spec(style)`` – how event cards (donation, sub, gift, redeem, follow, raid, notice) look in this theme;
  ``css(spec)`` turns it into CSS for the OBS page, ``paint_pattern`` draws its pattern in the app.

A colour theme is told apart by ``style.theme_key`` (its name, set when the theme button is pressed); old settings
without it simply keep the old behaviour.
"""

from __future__ import annotations

import re
from typing import Dict, Optional
from urllib.parse import quote

import motion as mo
import msg_shape
import packs

# ══════════════════════════════════════════════════════════════════════════════
# Motion
# ══════════════════════════════════════════════════════════════════════════════

REACT = [{"on": ["donate", "sub", "gift", "raid"], "target": "all", "duration": 0.7, "x": "sin(p*44+i)*5*(1-p)"},
         {"on": ["trigger"], "target": "self", "duration": 0.8, "scale": "1+sin(p*pi)*0.08"}]
EV_POP = {"enter": {"duration": 0.6, "scale": "0.7+back(p)*0.3", "opacity": "clamp(p*3)"}}


def _m(enter, exit_, idle=None, event=None, stack=None):
    d = {"enter": enter, "exit": exit_, "react": REACT, "stack": stack or {"duration": 0.34, "ease": "ease_out(p)"},
         "for": {"event": event or EV_POP}}
    if idle:
        d["idle"] = idle
    return d


GLIDE = _m({"duration": 0.45, "x": "(1-ease_out(p))*-46*dir", "opacity": "clamp(p*2.5)"},
           {"duration": 0.45, "x": "ease_in(p)*-40*dir", "opacity": "1-p"})
NEON = _m({"duration": 0.55, "opacity": "pulse(t*24,0.35+p*0.65)*clamp(p*3)", "scale": "0.96+ease_out(p)*0.04"},
          {"duration": 0.45, "opacity": "(1-p)*pulse(t*30,0.6)", "sx": "1+p*0.06"})
WAVE = _m({"duration": 0.7, "slices": {"count": 8, "dir": "h", "x": "(1-ease_out(clamp(p*1.6-k*0.6)))*-70*dir",
                                       "opacity": "clamp(p*2.4-k*0.8)"}},
          {"duration": 0.6, "y": "ease_in(p)*36", "opacity": "1-ease_in(p)",
           "slices": {"count": 6, "dir": "h", "x": "sin(p*6+k*3)*10*p"}},
          idle={"y": "sin(age*2.2-i*0.7)*1.6"})
LEAF = _m({"duration": 0.7, "y": "(1-bounce(p))*-34", "rotate": "(1-ease_out(p))*-6*dir", "opacity": "clamp(p*3)"},
          {"duration": 0.7, "y": "p*p*120", "x": "sin(p*5)*14", "rotate": "p*24*dir", "opacity": "1-ease_in(p)"})
EMBER = _m({"duration": 0.6, "y": "(1-ease_out(p))*26", "opacity": "clamp(p*2.2)", "scale": "0.97+ease_out(p)*0.03"},
           {"duration": 0.6, "y": "-ease_in(p)*40", "opacity": "1-p", "scale": "1-p*0.05"})
PETAL = _m({"duration": 0.65, "scale": "back(p)", "rotate": "(1-ease_out(p))*-10*dir", "opacity": "clamp(p*3)"},
           {"duration": 0.6, "scale": "1-ease_in(p)*0.6", "rotate": "p*-40*dir", "opacity": "1-p"},
           stack={"duration": 0.4, "ease": "back(p)"})
SLASH = _m({"duration": 0.45, "clip": {"end": "1-ease_out(p)"}, "skew_x": "(1-ease_out(p))*-14*dir"},
           {"duration": 0.4, "clip": {"start": "ease_in(p)"}})

# iOS-style glass: a drop that lands, squashes and settles; leaving, it thins out and sinks back
LIQUID = _m({"duration": 0.7, "y": "(1-ease_out(p))*22", "sx": "1+(1-elastic(p))*0.10", "sy": "1-(1-elastic(p))*0.16",
             "opacity": "clamp(p*3.2)"},
            {"duration": 0.45, "scale": "1-ease_in(p)*0.12", "y": "ease_in(p)*10", "opacity": "1-ease_in(p)"},
            stack={"duration": 0.5, "ease": "back(p)"})

MOTIONS: Dict[str, dict] = {
    "Liquid Glass": LIQUID, "Liquid Glass frosted": LIQUID,
    # colour themes (by name)
    "Midnight": GLIDE, "Neon": NEON, "Ocean": WAVE, "Forest": LEAF, "Sunset": EMBER, "Rose": PETAL, "Gold": EMBER,
    "Light": GLIDE, "Glass": GLIDE, "Pink": PETAL, "Bubblegum": PETAL, "Lavender": PETAL, "Crimson": SLASH,
    "Teal": WAVE, "Aqua": WAVE, "Lime": LEAF, "Mono": GLIDE, "Coral": EMBER,
    # effect themes
    "matrix": _m({"duration": 0.8, "clip": {"bottom": "1-ease_out(p)"},
                  "slices": {"count": 10, "dir": "v", "y": "(1-ease_out(clamp(p*1.5-rand(k*7)*0.5)))*-40",
                             "opacity": "clamp(p*2-rand(k*7)*0.6)"}},
                 {"duration": 0.8, "slices": {"count": 10, "dir": "v", "y": "ease_in(clamp(p*1.4-rand(k*5)*0.4))*160",
                                              "opacity": "1-ease_in(clamp(p*1.3-rand(k*5)*0.3))"}}),
    "thunder": _m({"duration": 0.5, "x": "(1-p)*(rand(floor(t*40))-0.5)*30",
                   "opacity": "clamp(p*1.5)*(0.6+0.4*pulse(t*25))", "skew_x": "(1-ease_out(p))*10"},
                  {"duration": 0.4, "sy": "1-ease_in(p)", "sx": "1+p*0.2", "opacity": "1-p"}),
    "fire": _m({"duration": 0.6, "y": "(1-ease_out(p))*30", "sy": "0.8+back(p)*0.2", "opacity": "clamp(p*2.5)"},
               {"duration": 0.8, "slices": {"count": 8, "dir": "v", "y": "-ease_in(clamp(p*1.4-rand(k*3)*0.4))*80",
                                            "opacity": "1-ease_in(clamp(p*1.3-rand(k*3)*0.3))", "scale": "1-p*0.3"}}),
    "aurora": _m({"duration": 0.9, "slices": {"count": 8, "dir": "h",
                                              "y": "(1-ease_out(clamp(p*1.5-k*0.5)))*sin(k*6)*20",
                                              "opacity": "clamp(p*2-k*0.6)"}},
                 {"duration": 0.7, "opacity": "1-p", "y": "-p*20", "sx": "1+p*0.05"},
                 idle={"y": "sin(age*1.4+i*0.6)*1.4"}),
    "Cyberpunk": _m({"duration": 0.5, "x": "(1-p)*(rand(floor(t*30)+seed*50)-0.5)*40",
                     "opacity": "pulse(t*20,0.3+p*0.7)"},
                    {"duration": 0.4, "x": "p*(rand(floor(t*30)+seed*50)-0.5)*40", "opacity": "(1-p)*pulse(t*20,0.7)"}),
    "Synthwave": _m({"duration": 0.7, "x": "(1-ease_out(p))*120*dir", "skew_x": "(1-ease_out(p))*-20*dir",
                     "opacity": "clamp(p*2)"},
                    {"duration": 0.5, "x": "-ease_in(p)*140*dir", "skew_x": "p*20*dir", "opacity": "1-p"}),
    "Toxic": _m({"duration": 0.7, "sy": "elastic(p)", "sx": "1+(1-elastic(p))*0.3", "opacity": "clamp(p*3)"},
                {"duration": 0.6, "sy": "1-ease_in(p)", "y": "p*20", "opacity": "1-p"}),
    # game themes
    "football": _m({"duration": 0.6, "x": "(1-ease_out(p))*-90*dir", "rotate": "(1-ease_out(p))*-12*dir",
                    "y": "-sin(p*pi)*10"},
                   {"duration": 0.55, "x": "ease_in(p)*160*dir", "y": "-sin(p*pi)*30", "rotate": "p*40*dir",
                    "opacity": "1-ease_in(p)"},
                   event={"enter": {"duration": 0.6, "sx": "ease_out(clamp(p*1.4))", "rotate": "(1-ease_out(p))*-8",
                                    "opacity": "clamp(p*3)"}}),
    "valorant": _m({"duration": 0.45, "clip": {"end": "1-ease_out(p)"}, "skew_x": "(1-ease_out(p))*-16*dir",
                    "x": "(1-ease_out(p))*-20*dir"},
                   {"duration": 0.5, "opacity": "1-ease_in(p)",
                    "slices": {"count": 6, "dir": "h", "x": "ease_in(clamp(p*1.5-k*0.5))*(k<0.5?-1:1)*120"}}),
    "cs": _m({"duration": 0.5, "clip": {"top": "1-ease_out(p)"}, "y": "(1-ease_out(p))*-8"},
             {"duration": 0.7, "opacity": "1-ease_in(p)",
              "slices": {"count": 8, "dir": "v", "y": "ease_in(clamp(p*1.3-rand(k*9)*0.3))*120",
                         "rotate": "(rand(k*4)-0.5)*30*p"}}),
    "fortnite": _m({"duration": 0.7, "sy": "elastic(p)", "sx": "back(p)", "opacity": "clamp(p*3)"},
                   {"duration": 0.6, "scale": "1-ease_in(p)", "rotate": "p*90*dir", "opacity": "1-p"}),
    "pubg": _m({"duration": 0.8, "y": "(1-bounce(p))*-60", "opacity": "clamp(p*3)"},
               {"duration": 0.6, "y": "p*p*150", "opacity": "1-ease_in(p)"}),
    "dota": _m({"duration": 0.8, "scale": "0.7+ease_out(p)*0.3", "opacity": "clamp(p*2)", "rotate": "(1-ease_out(p))*4"},
               {"duration": 0.8, "slices": {"count": 8, "dir": "v", "y": "-ease_in(clamp(p*1.4-k*0.4))*60",
                                            "opacity": "1-ease_in(clamp(p*1.3-k*0.3))"}}),
    "gta": _m({"duration": 0.5, "x": "(1-ease_out(p))*200*dir", "skew_x": "(1-ease_out(p))*-25*dir",
               "opacity": "clamp(p*2)"},
              {"duration": 0.45, "x": "-ease_in(p)*220*dir", "skew_x": "p*20*dir", "opacity": "1-p"}),
    "minecraft": _m({"duration": 0.7, "slices": {"count": 8, "dir": "v", "y": "(1-step(rand(k*13+seed)*0.7,p))*-30",
                                                 "opacity": "step(rand(k*13+seed)*0.7,p)"}},
                    {"duration": 0.7, "slices": {"count": 8, "dir": "v",
                                                 "y": "ease_in(clamp(p*1.5-rand(k*7)*0.5))*100",
                                                 "opacity": "1-step(0.85,clamp(p*1.5-rand(k*7)*0.5))"}}),
    # streamer themes
    "r3stive": _m({"duration": 0.65, "y": "(1-bounce(p))*-40", "sy": "1+(1-bounce(p))*0.15", "opacity": "clamp(p*3)"},
                  {"duration": 0.6, "y": "p*p*120", "rotate": "p*25*dir", "opacity": "1-ease_in(p)"}),
    "scorpion": _m({"duration": 0.55, "x": "(1-back(p))*-60*dir", "rotate": "(1-ease_out(p))*-8*dir",
                    "opacity": "clamp(p*3)"},
                   {"duration": 0.6, "opacity": "1-ease_in(p)",
                    "slices": {"count": 6, "dir": "h", "x": "ease_in(clamp(p*1.5-k*0.5))*-90*dir"}}),
}
MOTIONS["neon"] = MOTIONS["Cyberpunk"]
for _k in ("Matrix", "Thunder", "Fire", "Lava", "Aurora"):          # effect themes by name use their fx's motion
    MOTIONS.setdefault(_k, MOTIONS[{"Lava": "fire"}.get(_k, _k.lower())])
_PARSED: Dict[str, mo.Motion] = {}


def key_of(style) -> str:
    """Which built-in look applies: a theme name for colour / neon themes, else the effect / game / streamer fx."""
    fx = getattr(style, "theme_fx", "none") or "none"
    name = getattr(style, "theme_key", "") or ""
    if fx in ("none", "neon") or (fx == "fire" and name == "Lava"):
        return name or fx
    return fx


def motion(style) -> Optional[mo.Motion]:
    if packs.is_pack_fx(getattr(style, "theme_fx", "")):
        return None
    k = key_of(style)
    d = MOTIONS.get(k)
    if d is None:
        return None
    m = _PARSED.get(k)
    if m is None:
        m = _PARSED[k] = mo.parse(d, f"built-in motion {k}")[0]
    return m


# ══════════════════════════════════════════════════════════════════════════════
# Message shape (colour + effect themes; game / streamer themes keep their own drawn shapes)
# ══════════════════════════════════════════════════════════════════════════════

def _sh(radius, corners=None, tab=None, accent=None, avatar="circle", slant=0, pad=None):
    d = {"radius": radius, "box": {"corners": corners or {"all": radius}}, "avatar": {"shape": avatar, "size": 1.0,
                                                                                      "ring": 1.5}}
    if tab:
        d["tab"] = {"corners": tab}
    if accent:
        side, wd, col = accent
        d["box"]["accent"] = {"side": side, "width": wd, "color": col}
    if slant:
        d["box"]["slant"] = slant
    if pad:
        d["box"]["padding"] = pad
    return d


SHAPES: Dict[str, dict] = {
    "Midnight": _sh(12, accent=("start", 3, "$user")),
    "Neon": _sh(6, {"top-end": {"cut": 9}, "bottom-start": {"cut": 9}, "bottom-end": 6}, accent=("start", 3, "$border"),
                avatar="hexagon"),
    "Ocean": _sh(16, tab={"top-end": "scoop"}),
    "Forest": _sh(18, {"all": 18, "bottom-end": {"scoop": 10}}, avatar="rounded"),
    "Sunset": _sh(8, accent=("bottom", 3, "$user"), slant=6),
    "Rose": _sh(18, {"all": 18, "bottom-start": "square"}),
    "Gold": _sh(6, {"all": {"notch": 6}}, accent=("top", 2, "$user"), avatar="octagon"),
    "Light": _sh(10, accent=("start", 4, "$user")),
    "Glass": _sh(14),
    "Pink": _sh(20),
    "Bubblegum": _sh(24, tab={"all": 12}),
    "Lavender": _sh(14, {"all": 14, "bottom-start": {"scoop": 9}}, avatar="rounded"),
    "Crimson": _sh(4, {"top-end": {"cut": 10}, "bottom-end": {"cut": 10}}, accent=("start", 4, "$border"), slant=4,
                   avatar="diamond"),
    "Teal": _sh(10, accent=("bottom", 2, "$user")),
    "Aqua": _sh(16, tab={"top-end": "scoop"}),
    "Lime": _sh(5, {"all": {"notch": 5}}, avatar="square"),
    "Mono": _sh(2, {"all": "square"}, accent=("start", 2, "$user"), avatar="square"),
    "Coral": _sh(12, slant=-5),
    "matrix": _sh(0, {"all": "square"}, tab={"all": "square"}, accent=("start", 3, "$user"), avatar="square"),
    "thunder": _sh(6, {"top-end": {"cut": 10}, "bottom-start": {"cut": 10}, "bottom-end": 6}, accent=("start", 3, "$user"),
                   avatar="hexagon"),
    "fire": _sh(6, {"top-end": {"cut": 10}, "bottom-end": 6, "bottom-start": 6}, accent=("bottom", 3, "$border"), slant=5),
    "Lava": _sh(6, {"top-end": {"cut": 10}, "bottom-end": 6, "bottom-start": 6}, accent=("bottom", 3, "$border"), slant=5),
    "aurora": _sh(18, accent=("top", 2, "$user")),
    "Cyberpunk": _sh(4, {"top-end": {"cut": 12}, "bottom-end": {"cut": 12}}, accent=("start", 4, "$user"),
                     avatar="octagon"),
    "Synthwave": _sh(6, accent=("bottom", 3, "$border"), slant=-8),
    "Toxic": _sh(20, {"all": 20, "top-end": "scoop"}, accent=("start", 3, "$user")),
}
SHAPES["neon"] = SHAPES["Cyberpunk"]
for _k in ("Matrix", "Thunder", "Fire", "Aurora"):
    SHAPES.setdefault(_k, SHAPES[_k.lower()])
_SHAPED: Dict[tuple, Optional[dict]] = {}


def shape(style) -> Optional[dict]:
    fx = getattr(style, "theme_fx", "none") or "none"
    if packs.is_pack_fx(fx) or fx not in ("none", "neon", "matrix", "thunder", "fire", "aurora"):
        return None
    k = key_of(style)
    d = SHAPES.get(k)
    if d is None:
        return None
    sub = {"$user": style.color_user, "$border": style.border_color, "$tab": style.name_bg}
    key = (k, style.color_user, style.border_color, style.name_bg)
    if key not in _SHAPED:
        dd = {**d, "box": dict(d["box"])}
        acc = dd["box"].get("accent")
        if acc:
            dd["box"]["accent"] = {**acc, "color": sub.get(acc["color"], acc["color"])}
        _SHAPED[key] = msg_shape.parse(dd, float(d["radius"]), [])
    return _SHAPED[key]


# ══════════════════════════════════════════════════════════════════════════════
# Event cards
# ══════════════════════════════════════════════════════════════════════════════

PATTERNS = ("none", "stripes", "grid", "scan", "dots", "hatch", "checks", "pixel", "wave")
CORNERS = ("round", "cut", "square", "ticket")
BARS = ("start", "top", "bottom", "none")
DEFAULT_EVENT = {"box": "#1d2130", "box2": "", "border": "#3a4158", "border_width": 1.2, "text": "#e6e8ef",
                 "name": "kind", "accent": "kind", "radius": 12, "corners": "round", "pattern": "none",
                 "pattern_color": "#ffffff14", "glow": 0.55, "glow_color": "kind", "bar": "start", "bar_width": 4,
                 "font": "", "caps": False, "kinds": {}, "texture": "", "texture_opacity": 0.5}
KINDS = ("donate", "sub", "gift", "redeem", "follow", "raid", "notice")

# per theme: only what differs from the palette-based card
EVENTS: Dict[str, dict] = {
    # colour themes – their own palette (base) plus a little texture / shape of their own
    "Midnight": {"pattern": "dots"}, "Neon": {"pattern": "scan", "glow": 1.0, "glow_color": "$border",
                                              "corners": "cut", "radius": 10},
    "Ocean": {"pattern": "wave", "radius": 16}, "Forest": {"pattern": "hatch", "radius": 18},
    "Sunset": {"pattern": "stripes", "bar": "bottom"}, "Rose": {"pattern": "dots", "radius": 18},
    "Gold": {"pattern": "checks", "corners": "ticket", "border_width": 1.6}, "Light": {"pattern": "dots"},
    "Glass": {"pattern": "none", "glow": 0.3}, "Pink": {"pattern": "dots", "radius": 20},
    "Bubblegum": {"pattern": "dots", "radius": 22}, "Lavender": {"pattern": "hatch"},
    "Crimson": {"pattern": "stripes", "corners": "cut", "radius": 10}, "Teal": {"pattern": "grid"},
    "Aqua": {"pattern": "wave", "radius": 16}, "Lime": {"pattern": "pixel", "corners": "square"},
    "Mono": {"pattern": "scan", "corners": "square", "glow": 0.2}, "Coral": {"pattern": "stripes"},
    # effect themes
    "matrix": {"box": "#000000ee", "box2": "#021a08ee", "border": "#00ff41", "text": "#b6ffb0", "name": "#00ff41",
               "accent": "#00ff41", "corners": "square", "pattern": "scan", "pattern_color": "#00ff4126",
               "glow": 0.8, "glow_color": "#00ff41", "font": "Consolas", "caps": True},
    "thunder": {"box2": "$tab", "corners": "cut", "radius": 10, "pattern": "stripes", "pattern_color": "#5ad1ff1c",
                "glow": 1.0, "glow_color": "$user", "name": "#ffffff"},
    "fire": {"box2": "$tab", "corners": "cut", "radius": 10, "pattern": "hatch", "pattern_color": "#ffb04018",
             "glow": 0.9, "glow_color": "$border", "name": "$user", "bar": "bottom"},
    "aurora": {"box2": "#0d2a3acc", "pattern": "wave", "pattern_color": "#7cffcb1c", "glow": 0.8, "glow_color": "$user",
               "name": "$user", "radius": 18},
    "neon": {"box2": "$tab", "corners": "cut", "radius": 12, "pattern": "scan", "pattern_color": "#ffffff12",
             "glow": 1.1, "glow_color": "$border", "name": "$user"},
    # game themes
    "football": {"box": "#f2c81eee", "box2": "#d9a90cee", "border": "#ffffff", "border_width": 2, "text": "#1d1a0e",
                 "name": "#0b2914", "radius": 7, "pattern": "none", "glow": 0.5, "glow_color": "#f2c81e",
                 "font": "Bahnschrift", "caps": True},
    "valorant": {"box": "#ece8e1f2", "box2": "#d6d0c6f2", "border": "#ff4655", "border_width": 1.6, "text": "#0f1923",
                 "name": "#ff4655", "corners": "cut", "radius": 12, "pattern": "hatch", "pattern_color": "#0f19230f",
                 "glow": 0.6, "glow_color": "#ff4655", "font": "Bahnschrift", "caps": True},
    "cs": {"box": "#1c1f1aee", "box2": "#2b2f24ee", "border": "#f5a623", "text": "#e8e2d0", "name": "#f5a623",
           "corners": "cut", "radius": 6, "pattern": "stripes", "pattern_color": "#f5a62314", "glow": 0.5,
           "glow_color": "#f5a623", "font": "Bahnschrift", "caps": True},
    "fortnite": {"box": "#2d6cf0ee", "box2": "#6a3cffee", "border": "#ffffff", "border_width": 2.5, "text": "#ffffff",
                 "name": "#ffe23d", "radius": 14, "pattern": "grid", "pattern_color": "#ffffff1a", "glow": 0.9,
                 "glow_color": "#b44dff"},
    "pubg": {"box": "#3a3b26ee", "box2": "#262a1cee", "border": "#e8b84a", "text": "#efe6cf", "name": "#e8b84a",
             "radius": 3, "pattern": "hatch", "pattern_color": "#e8dcb412", "glow": 0.4, "glow_color": "#e8b84a",
             "font": "Bahnschrift", "caps": True},
    "dota": {"box": "#2a0e0aee", "box2": "#120705ee", "border": "#d9a441", "border_width": 2, "text": "#ece3d0",
             "name": "#ffd27a", "radius": 4, "corners": "ticket", "pattern": "dots", "pattern_color": "#d9a44118",
             "glow": 0.6, "glow_color": "#ff5a1f", "font": "Georgia"},
    "gta": {"box": "#251243ee", "box2": "#5a1a5eee", "border": "#ff5fa2", "text": "#fff4f0", "name": "#2de2e6",
            "radius": 10, "pattern": "scan", "pattern_color": "#ffffff10", "glow": 0.9, "glow_color": "#ff5fa2"},
    "minecraft": {"box": "#3c3c3cf2", "box2": "#2c2c2cf2", "border": "#111111", "border_width": 3, "text": "#ffffff",
                  "name": "#ffff55", "corners": "square", "pattern": "pixel", "pattern_color": "#ffffff14",
                  "glow": 0.35, "glow_color": "#000000", "font": "Consolas"},
    # streamer themes
    "r3stive": {"box": "#150b09ee", "box2": "#3a0d08ee", "border": "#ff7a1a", "border_width": 2, "text": "#fff4e8",
                "name": "#ffd23f", "radius": 14, "pattern": "dots", "pattern_color": "#ffd23f18", "glow": 0.8,
                "glow_color": "#ff6a00", "font": "Arial Black"},
    "scorpion": {"box": "#040904ee", "box2": "#0d2a10ee", "border": "#39ff6a", "text": "#e9ffe9", "name": "#7dff8a",
                 "corners": "cut", "radius": 10, "pattern": "scan", "pattern_color": "#39ff6a14", "glow": 0.8,
                 "glow_color": "#39ff6a", "font": "Bahnschrift", "caps": True},
}
for _k, _f in (("Matrix", "matrix"), ("Thunder", "thunder"), ("Fire", "fire"), ("Lava", "fire"), ("Aurora", "aurora"),
               ("Cyberpunk", "neon"), ("Synthwave", "neon"), ("Toxic", "neon")):
    EVENTS.setdefault(_k, EVENTS[_f])
EVENTS["Synthwave"] = {**EVENTS["neon"], "corners": "round", "pattern": "grid", "pattern_color": "#ff7edb18"}
EVENTS["Toxic"] = {**EVENTS["neon"], "corners": "round", "radius": 18, "pattern": "dots", "pattern_color": "#b6ff0018"}

# the chat games' box (poll / raffle) – a theme's own touches on top of its event card (read by game_look.spec);
# the texture comes from theme_tex.gamebox_image.  Keys: poll, raffle, win, options (6), box, box2, border,
# border_width, text, muted, pattern, pattern_color, texture_opacity, tint.
_IOS = ["#0a84ff", "#30d158", "#ff9f0a", "#ff375f", "#bf5af2", "#64d2ff"]
EVENTS["Liquid Glass"] = {"box": "#232b3cc0", "box2": "#141a28c0", "border": "#ffffffb0", "border_width": 1.2, "radius": 18,
                          "text": "#ffffff", "name": "#ffffff", "pattern": "none", "glow": 0.0, "bar_width": 3}
EVENTS["Liquid Glass frosted"] = {**EVENTS["Liquid Glass"], "box": "#161b28e0", "box2": "#0a0d16e0"}
GAMES: Dict[str, dict] = {
    "Liquid Glass": {"poll": "#64d2ff", "raffle": "#ffd60a", "win": "#ffd60a", "options": _IOS},
    "Liquid Glass frosted": {"poll": "#64d2ff", "raffle": "#ffd60a", "win": "#ffd60a", "options": _IOS},
    # effect themes
    "matrix": {"poll": "#00ff41", "raffle": "#c8ff5a", "options": ["#00ff41", "#7dff9a", "#c8ff5a", "#00b830", "#5affc8", "#b6ffb0"],
               "texture_opacity": 0.3},
    "thunder": {"poll": "#5fd8ff", "raffle": "#ffe066", "options": ["#5fd8ff", "#c8f4ff", "#7a8cff", "#ffe066", "#a78bfa", "#22c3ee"]},
    "fire": {"poll": "#ff9a3c", "raffle": "#ffd23f", "options": ["#ff6a00", "#ffd23f", "#ff3d1a", "#ffb347", "#ff8a5c", "#ffe27a"]},
    "Lava": {"poll": "#ff7a1a", "raffle": "#ffc247", "options": ["#ff3b0a", "#ff9a1a", "#ffc247", "#c41608", "#ff6a3c", "#ffd27a"]},
    "aurora": {"poll": "#3ee6a0", "raffle": "#c38bff", "options": ["#3ee6a0", "#9b7bff", "#3ec8ff", "#c38bff", "#7affd4", "#ff9ad5"]},
    "Cyberpunk": {"poll": "#fff36b", "raffle": "#05d9e8", "options": ["#fff36b", "#ff2a6d", "#05d9e8", "#b967ff", "#01ffc3", "#ff9a3c"]},
    "Synthwave": {"poll": "#ff7edb", "raffle": "#36f9f6", "options": ["#ff7edb", "#36f9f6", "#fede5d", "#b967ff", "#ff8b39", "#72f1b8"]},
    "Toxic": {"poll": "#b6ff00", "raffle": "#39ff6a", "options": ["#b6ff00", "#39ff6a", "#e8ff5a", "#00e5a0", "#d4ff8a", "#7dff3a"]},
    # game themes
    "football": {"box": "#0f4a24f0", "box2": "#0b3a1cf0", "border": "#ffffff", "border_width": 2, "text": "#ffffff",
                 "muted": "#b9dcbf", "poll": "#f2c81e", "raffle": "#ffffff", "win": "#f2c81e",
                 "options": ["#f2c81e", "#ffffff", "#e8343c", "#38bdf8", "#a3e635", "#f97316"]},
    "valorant": {"box": "#0f1923f0", "box2": "#1b2733f0", "border": "#ff4655", "text": "#ece8e1", "muted": "#9aa3ab",
                 "poll": "#ff4655", "raffle": "#3ee6c1", "win": "#f5b942",
                 "options": ["#ff4655", "#3ee6c1", "#ece8e1", "#f5b942", "#8b5cf6", "#22c3ee"]},
    "cs": {"poll": "#de9b35", "raffle": "#5d79ae", "win": "#f2c06b", "options": ["#de9b35", "#5d79ae", "#c9c2b0", "#8fbf4a", "#d8584a", "#4fb0c6"]},
    "fortnite": {"poll": "#38c8ff", "raffle": "#ffd23f", "win": "#ffd23f",
                 "options": ["#ffd23f", "#4fd65a", "#38c8ff", "#ff8a2b", "#ff5fa2", "#c792ff"], "texture_opacity": 0.25},  # rarity colours
    "pubg": {"poll": "#f2a900", "raffle": "#a9b35a", "options": ["#f2a900", "#a9b35a", "#d8cfb0", "#6b8fb3", "#c96a3a", "#8fbf8f"]},
    "dota": {"poll": "#c9a04a", "raffle": "#3a7bd5", "win": "#ffd27a",
             "options": ["#2fa84f", "#c23c2a", "#c9a04a", "#3a7bd5", "#9b59b6", "#e67e22"]},          # radiant / dire / gold …
    "gta": {"poll": "#ff5fa2", "raffle": "#2de2e6", "options": ["#ff5fa2", "#2de2e6", "#ffb347", "#b967ff", "#7dff9a", "#ffe066"]},
    "minecraft": {"poll": "#80ff20", "raffle": "#5ad8ff", "win": "#ffd23f",
                  "options": ["#80ff20", "#5ad8ff", "#ff5555", "#ffd23f", "#3f5fff", "#17dd62"]},       # xp, diamond, redstone …
    # streamer themes
    "r3stive": {"poll": "#ff7a1a", "raffle": "#ffd23f", "win": "#ffd23f",
                "options": ["#ff7a1a", "#ffd23f", "#c4161c", "#ffb347", "#7a3b1a", "#ff5a3c"]},
    "scorpion": {"poll": "#39ff6a", "raffle": "#ffd23f", "options": ["#39ff6a", "#b6ff9a", "#ffd23f", "#00c853", "#e9ffe9", "#7dff3a"]},
}

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def _alpha_hex(c: str, a: float) -> str:
    c = (c or "#000000").strip()
    if len(c) == 4:
        c = "#" + "".join(ch * 2 for ch in c[1:])
    return c[:7] + f"{int(max(0, min(1, a)) * 255):02x}"


def _base(style) -> dict:
    a = 1.0              # "Message opacity" fades the whole card (app: chat_view, OBS: its .evbg layer)
    return {**DEFAULT_EVENT, "box": _alpha_hex(style.bubble_bg, a), "box2": _alpha_hex(style.name_bg, a * 0.9),
            "border": style.border_color, "text": style.color_text, "name": style.color_user,
            "radius": max(0.0, min(20.0, float(getattr(style, "radius", 12)))), "glow_color": style.border_color}


def event_spec(style) -> dict:
    """The event card of the current theme (a pack's theme.events, else the built-in one), fully filled in."""
    fx = getattr(style, "theme_fx", "none") or "none"
    spec = _base(style)
    pack_id = ""
    if packs.is_pack_fx(fx):
        th = packs.theme_of_fx(fx) or {}
        pk = packs.pack_of_fx(fx) or {}
        pack_id = pk.get("id") or ""
        over = th.get("events") or {}
    else:
        over = EVENTS.get(key_of(style)) or {}
    sub = {"$user": style.color_user, "$border": style.border_color, "$tab": _alpha_hex(style.name_bg, 0.9),
           "$box": style.bubble_bg, "$text": style.color_text}
    for k, v in over.items():
        spec[k] = sub.get(v, v) if isinstance(v, str) else v
    spec["kinds"] = dict(spec.get("kinds") or {})
    spec["pack"] = pack_id
    return spec


def kind_color(spec: dict, kind: str, default: str) -> str:
    """The accent of one event kind (the theme may recolour kinds; "kind" = the usual colour per kind)."""
    if spec.get("kinds", {}).get(kind):
        return spec["kinds"][kind]
    acc = spec.get("accent", "kind")
    return default if acc == "kind" or not acc else acc


# ── OBS page ──
def _rgba(c: str) -> str:
    c = (c or "").strip()
    if not _HEX.match(c):
        return "transparent"
    if len(c) == 4:
        c = "#" + "".join(ch * 2 for ch in c[1:])
    r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    a = int(c[7:9], 16) / 255 if len(c) == 9 else 1.0
    return f"rgba({r},{g},{b},{a:.3f})"


def pattern_css(pat: str, col: str) -> str:
    c = _rgba(col)
    return {
        "stripes": f"repeating-linear-gradient(135deg,{c} 0 6px,transparent 6px 14px)",
        "grid": f"linear-gradient({c} 1px,transparent 1px) 0 0/18px 18px,linear-gradient(90deg,{c} 1px,transparent 1px) 0 0/18px 18px",
        "scan": f"repeating-linear-gradient(0deg,{c} 0 1px,transparent 1px 3px)",
        "dots": f"radial-gradient({c} 1.3px,transparent 1.6px) 0 0/9px 9px",
        "hatch": f"repeating-linear-gradient(45deg,{c} 0 1px,transparent 1px 7px)",
        "checks": f"conic-gradient({c} 25%,transparent 0 50%,{c} 0 75%,transparent 0) 0 0/14px 14px",
        "pixel": f"conic-gradient({c} 25%,transparent 0 50%,{c} 0 75%,transparent 0) 0 0/8px 8px",
        "wave": f"radial-gradient(circle at 50% 120%,transparent 8px,{c} 8.5px,{c} 9.5px,transparent 10px) 0 0/22px 12px",
    }.get(pat, "")


def css(spec: dict, own_tex: str = "") -> dict:
    """CSS custom properties + classes for the OBS event cards (*own_tex*: the theme's message texture as CSS)."""
    layers = []
    tex = (f"url('/packs/{quote(spec['pack'])}/{quote(spec['texture'])}')" if spec.get("texture") and spec.get("pack")
           else "")
    texo = float(spec.get("texture_opacity", 0.5))
    if not tex and own_tex:                     # the theme's own texture instead of a plain pattern (like the app)
        tex, texo = own_tex, 0.9
    pc = "" if (own_tex and tex == own_tex) else pattern_css(spec.get("pattern", "none"), spec.get("pattern_color", "#ffffff14"))
    if pc:
        layers.append(pc)
    box2 = spec.get("box2") or spec["box"]
    layers.append(f"linear-gradient(180deg,{_rgba(spec['box'])},{_rgba(box2)})")
    return {"vars": {"--evbg": ",".join(layers), "--evbd": _rgba(spec["border"]),
                     "--evbw": f"{float(spec.get('border_width', 1.2)):.1f}px", "--evtx": _rgba(spec["text"]),
                     "--evname": "" if spec.get("name") == "kind" else _rgba(spec["name"]),
                     "--evrad": f"{float(spec.get('radius', 12)):.0f}px",
                     "--evglow": f"{6 + 10 * float(spec.get('glow', 0.55)):.0f}px",
                     "--evglowc": "" if spec.get("glow_color") == "kind" else _rgba(spec["glow_color"]),
                     "--evbarw": f"{float(spec.get('bar_width', 4)):.0f}px",
                     "--evfont": f"'{spec['font']}',var(--font)" if spec.get("font") else "var(--font)",
                     "--evtex": tex, "--evtexo": f"{texo:.2f}"},
            "corners": spec.get("corners", "round"), "bar": spec.get("bar", "start"), "caps": bool(spec.get("caps"))}


# ── app ──
def paint_pattern(p, rect, pat: str, col):
    """Draw an event-card pattern (same set as the OBS page) inside *rect* (caller clips to the card)."""
    from PyQt6.QtCore import QPointF, QRectF
    from PyQt6.QtGui import QPen
    from PyQt6.QtCore import Qt
    if pat in ("none", "", None):
        return
    x0, y0, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    p.save()
    if pat in ("stripes", "hatch"):
        step, wd, sgn = (14, 6, -1) if pat == "stripes" else (7, 1, 1)
        p.setPen(QPen(col, wd))
        x = -h
        while x < w + h:
            if sgn < 0:
                p.drawLine(QPointF(x0 + x, y0), QPointF(x0 + x + h, y0 + h))
            else:
                p.drawLine(QPointF(x0 + x, y0 + h), QPointF(x0 + x + h, y0))
            x += step
    elif pat == "grid":
        p.setPen(QPen(col, 1))
        for xx in range(0, int(w) + 1, 18):
            p.drawLine(QPointF(x0 + xx + 0.5, y0), QPointF(x0 + xx + 0.5, y0 + h))
        for yy in range(0, int(h) + 1, 18):
            p.drawLine(QPointF(x0, y0 + yy + 0.5), QPointF(x0 + w, y0 + yy + 0.5))
    elif pat == "scan":
        p.setPen(QPen(col, 1))
        for yy in range(0, int(h) + 1, 3):
            p.drawLine(QPointF(x0, y0 + yy + 0.5), QPointF(x0 + w, y0 + yy + 0.5))
    elif pat == "dots":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        for yy in range(0, int(h) + 9, 9):
            for xx in range(0, int(w) + 9, 9):
                p.drawEllipse(QPointF(x0 + xx + 4.5, y0 + yy + 4.5), 1.3, 1.3)
    elif pat in ("checks", "pixel"):
        s = 7 if pat == "checks" else 4
        p.setPen(Qt.PenStyle.NoPen)
        for j, yy in enumerate(range(0, int(h) + s, s)):
            for i, xx in enumerate(range(0, int(w) + s, s)):
                if (i + j) % 2 == 0:
                    p.fillRect(QRectF(x0 + xx, y0 + yy, s, s), col)
    elif pat == "wave":
        p.setPen(QPen(col, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for yy in range(0, int(h) + 12, 12):
            for xx in range(0, int(w) + 22, 22):
                p.drawArc(QRectF(x0 + xx + 2, y0 + yy + 2, 18, 18), 30 * 16, 120 * 16)
    p.restore()
