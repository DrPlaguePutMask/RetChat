"""Trigger progress bars in the chat theme's own look ("Bars follow the chat theme").

One bar spec per theme – track, fill gradient, a palette (bar 1, 2, 3 … take the next colour so several bars stay
easy to tell apart), texture, shape, segments, border, glow and label – used by the app (progress.GlowBar via
``paint``) and by the OBS page (``css`` → CSS variables + classes).  Packs set their own with ``theme.bars``.
Each built-in theme has its own bar texture (bar_tex.py) and its own animations (bar_fx.py): a small one when a bar
moves forward and a bigger one when it fills up.

Shapes: ``round`` (pill), ``soft`` (small radius), ``square``, ``cut`` (angled corners), ``slant`` (parallelogram),
``pixel`` (stepped corners).  ``segments`` > 0 draws the fill as separate blocks (XP / health bars).
"""

from __future__ import annotations

from typing import Dict, List, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF

import packs
import theme_look as tl

SHAPES = ("round", "soft", "square", "cut", "slant", "pixel")
DEFAULT = {"track": "#14161fd9", "fill": "#7c5cff", "fill2": "", "palette": [], "texture": "", "texture_opacity": 0.35,
           "border": "#ffffff33", "border_width": 1.2, "shape": "round", "segments": 0, "glow": 0.5, "glow_color": "",
           "label": "#ffffff", "font": "Segoe UI", "caps": False, "gloss": True}

# built-in looks by theme key (theme_look.key_of): colours may be "$user" / "$border" / "$text" / "$bg" / "$box"
BARS: Dict[str, dict] = {
    "Liquid Glass": {"track": "#1c2333b8", "palette": ["#0a84ff", "#30d158", "#ff9f0a", "#ff375f", "#bf5af2"],
                     "border": "#ffffffa0", "border_width": 1.3, "shape": "round", "glow": 0.25, "glow_color": "#ffffff"},
    "Liquid Glass frosted": {"track": "#0a0d16dc", "palette": ["#0a84ff", "#30d158", "#ff9f0a", "#ff375f", "#bf5af2"],
                          "border": "#ffffff80", "border_width": 1.3, "shape": "round", "glow": 0.2, "glow_color": "#ffffff"},
    # effect themes
    "matrix": {"track": "#000000e6", "palette": ["#00ff41", "#7dff9a", "#00b830"], "border": "#00ff41", "shape": "square",
               "texture_opacity": 0.45, "glow": 0.9, "label": "#d8ffd8", "font": "Consolas", "caps": True, "gloss": False},
    "thunder": {"track": "#050b18e6", "palette": ["#5fd8ff", "#c8f4ff", "#7a8cff"], "border": "#bfefff", "shape": "cut",
                "glow": 0.9, "label": "#ffffff", "font": "Bahnschrift", "caps": True},
    "fire": {"track": "#1a0602e6", "palette": ["#ff6a00", "#ffd23f", "#ff3d1a"], "fill2": "#ffe27a", "border": "#ff9a3c",
             "glow": 0.9, "label": "#fff4e0", "font": "Arial Black"},
    "Lava": {"track": "#120302e6", "palette": ["#ff3b0a", "#ff9a1a", "#c41608"], "fill2": "#ffb347", "border": "#3a0d05",
             "border_width": 2, "shape": "soft", "glow": 0.8, "label": "#fff0e0", "font": "Arial Black"},
    "aurora": {"track": "#04131ae6", "palette": ["#3ee6a0", "#9b7bff", "#3ec8ff"], "fill2": "#c38bff", "border": "#9bf0d4",
               "glow": 0.7, "label": "#ffffff"},
    "Cyberpunk": {"track": "#0d0418e6", "palette": ["#fff36b", "#ff2a6d", "#05d9e8"], "border": "#ff2a6d",
                  "border_width": 1.6, "shape": "cut", "glow": 0.8, "label": "#0d0418", "font": "Bahnschrift",
                  "caps": True, "gloss": False},
    "Synthwave": {"track": "#1a0533e6", "palette": ["#ff7edb", "#36f9f6", "#fede5d"], "fill2": "#ffb3ec",
                  "border": "#ff7edb", "shape": "slant", "glow": 0.9, "label": "#ffffff", "font": "Bahnschrift"},
    "Toxic": {"track": "#071204e6", "palette": ["#b6ff00", "#39ff6a", "#e8ff5a"], "border": "#b6ff00", "shape": "soft",
              "texture_opacity": 0.7, "glow": 0.8, "label": "#0a1404", "font": "Bahnschrift", "caps": True},
    "neon": {"track": "#0a0a14e6", "palette": ["$border", "$user"], "border": "$border", "glow": 1.0},
    # game themes
    "football": {"track": "#0b3d1ae6", "palette": ["#f2c81e", "#ffffff", "#e8343c"], "fill2": "#ffe46b",
                 "border": "#ffffff", "border_width": 1.6, "shape": "soft", "glow": 0.4, "label": "#14210f",
                 "font": "Bahnschrift", "caps": True},
    "valorant": {"track": "#0f1923eb", "palette": ["#ff4655", "#ece8e1", "#3ee6c1"], "fill2": "#ff8a94",
                 "border": "#ece8e1", "border_width": 1.4, "shape": "cut", "glow": 0.5, "label": "#0f1923",
                 "font": "Bahnschrift", "caps": True, "gloss": False},
    "cs": {"track": "#15181ce6", "palette": ["#de9b35", "#5d79ae", "#c9c2b0"], "fill2": "#f2c06b", "border": "#8a7a5a",
           "shape": "square", "glow": 0.3, "label": "#0e0e0e", "font": "Bahnschrift", "caps": True, "gloss": False},
    "fortnite": {"track": "#1a0f3ae6", "palette": ["#9d4dff", "#38c8ff", "#ffd23f"], "fill2": "#4fd2ff",
                 "border": "#ffffff", "border_width": 2, "shape": "round", "glow": 0.6, "label": "#ffffff",
                 "font": "Arial Black"},
    "pubg": {"track": "#1f1e14e6", "palette": ["#f2a900", "#a9b35a", "#d8cfb0"], "fill2": "#ffcc4d", "border": "#6b6449",
             "shape": "square", "glow": 0.3, "label": "#1a1708", "font": "Bahnschrift", "caps": True, "gloss": False},
    "dota": {"track": "#140c08e6", "palette": ["#2fa84f", "#3a7bd5", "#c23c2a"], "fill2": "#6fe08a", "border": "#b8904f",
             "border_width": 1.6, "shape": "soft", "segments": 10, "glow": 0.5, "label": "#fff4dc", "font": "Georgia"},
    "gta": {"track": "#1a0f2ae6", "palette": ["#ff5fa2", "#2de2e6", "#ffb347"], "fill2": "#ffb347", "border": "#ff5fa2",
            "shape": "slant", "glow": 0.7, "label": "#ffffff", "font": "Arial Black"},
    "minecraft": {"track": "#1d1d1de6", "palette": ["#80ff20", "#5ad8ff", "#ff5555"], "fill2": "#c8ff7a",
                  "border": "#000000", "border_width": 2, "shape": "pixel", "texture_opacity": 0.45, "glow": 0.3,
                  "label": "#ffffff", "font": "Lucida Console", "gloss": False},
    # streamer themes
    "r3stive": {"track": "#150b09e6", "palette": ["#ff7a1a", "#ffd23f", "#c4161c"], "fill2": "#ffd23f",
                "border": "#ff7a1a", "border_width": 1.6, "shape": "soft", "glow": 0.8, "label": "#fff4e8",
                "font": "Arial Black"},
    "scorpion": {"track": "#040904e6", "palette": ["#39ff6a", "#b6ff9a", "#e9ffe9"], "fill2": "#b6ff9a",
                 "border": "#39ff6a", "shape": "cut", "glow": 0.9, "label": "#041004", "font": "Bahnschrift",
                 "caps": True},
}
_CORNERS = {"cut": "cut", "square": "square", "ticket": "soft", "round": "round"}
# the fill-up animation (bar_fx.EFFECTS) of each built-in theme – every theme its own recipe
COMPLETE = {"Liquid Glass": "liquid", "Liquid Glass frosted": "liquid", "matrix": "decode", "thunder": "zap", "fire": "ignite", "Lava": "melt", "aurora": "shimmer",
            "Cyberpunk": "glitch", "Synthwave": "retro", "Toxic": "bubble", "neon": "flicker", "football": "goal",
            "valorant": "spike", "cs": "plant", "fortnite": "shield", "pubg": "airdrop", "dota": "levelup",
            "gta": "wanted", "minecraft": "xp", "r3stive": "sizzle", "scorpion": "venom",
            # styled colour themes
            "Midnight": "sparkle", "Neon": "flicker", "Ocean": "splash", "Forest": "petals", "Sunset": "shine",
            "Rose": "petals", "Gold": "sparkle", "Light": "shine", "Glass": "shine", "Pink": "confetti",
            "Bubblegum": "confetti", "Lavender": "petals", "Crimson": "slash", "Teal": "sparkle", "Aqua": "splash",
            "Lime": "confetti", "Mono": "shine", "Coral": "petals"}


def _hex(c: QColor, a: Optional[float] = None) -> str:
    c = QColor(c)
    if a is not None:
        c.setAlphaF(max(0.0, min(1.0, a)))
    return "#%02x%02x%02x%02x" % (c.red(), c.green(), c.blue(), c.alpha())


def _mix(a: str, b: str, k: float) -> str:
    import pack_render as pr
    ca, cb = pr._c(a), pr._c(b)
    return QColor(int(ca.red() + (cb.red() - ca.red()) * k), int(ca.green() + (cb.green() - ca.green()) * k),
                  int(ca.blue() + (cb.blue() - ca.blue()) * k)).name()            # "#rrggbb" (Qt reads 8 digits as ARGB)


def spec(style, force: bool = False) -> Optional[dict]:
    """The bar look of the current theme, or None when "Bars follow the chat theme" is off (force: always)."""
    if not force and not getattr(style, "bars_follow_theme", True):
        return None
    fx = getattr(style, "theme_fx", "none") or "none"
    key = tl.key_of(style)
    sub = {"$user": style.color_user, "$border": style.border_color, "$text": style.color_text, "$bg": style.bg,
           "$box": style.bubble_bg}
    # the plain look from the theme's own colours (simple colour themes use just this)
    s = dict(DEFAULT, track=_hex(QColor(_mix(style.bubble_bg, "#000000", 0.4)), 0.88),
             palette=[style.color_user, style.border_color, _mix(style.color_user, style.color_text, 0.45)],
             border=style.border_color, glow_color="", label="#ffffff")
    s["pack"] = ""
    s["complete"], s["bartex"], s["complete_image"] = "shine", "", ""
    if packs.is_pack_fx(fx):
        pk = packs.pack_of_fx(fx) or {}
        th = packs.theme_of_fx(fx) or {}
        s["pack"] = pk.get("id") or ""
        ev = tl.event_spec(style)
        s.update(track=_hex(QColor(_mix(ev["box"], "#000000", 0.35)), 0.88), border=ev["border"],
                 shape=_CORNERS.get(ev.get("corners", "round"), "round"), font=ev.get("font") or "Segoe UI",
                 caps=bool(ev.get("caps")))
        if (th.get("textures") or {}).get("box"):
            s["texture"] = th["textures"]["box"]
        over = th.get("bars") or {}
    elif key in BARS:
        over = BARS[key]
        s["bartex"] = key
        s["complete"] = COMPLETE.get(key, "shine")
    elif getattr(style, "theme_key", "") and fx == "none":           # styled colour themes: the event card's frame
        ev = tl.event_spec(style)
        s.update(shape=_CORNERS.get(ev.get("corners", "round"), "round"), font=ev.get("font") or "Segoe UI",
                 caps=bool(ev.get("caps")), border=ev["border"], border_width=1.4, glow=0.6, texture_opacity=1.0,
                 gloss=False, complete=COMPLETE.get(key, "sparkle"))
        over = {}
    else:
        over = {}
    for k, v in over.items():
        if k == "palette":
            s[k] = [sub.get(c, c) for c in v]
        else:
            s[k] = sub.get(v, v) if isinstance(v, str) else v
    if over.get("fill") and not over.get("palette"):
        s["palette"] = [s["fill"]] + s["palette"][1:]
    s["palette"] = [c for c in s["palette"] if c] or [s["fill"]]
    s["key"] = key
    return s


def theme_palette(style) -> list:
    """The theme's bar colours – what a trigger set to "the theme's colour" uses, also in the plain bar look."""
    try:
        return list(spec(style, True)["palette"]) or ["#7c5cff"]
    except Exception:
        return ["#7c5cff"]


def own(s: Optional[dict], color: str) -> Optional[dict]:
    """The theme's bar look (shape, texture, animations) filled with one trigger's own colour."""
    if not s:
        return s
    return dict(s, palette=[color], fill2="", glow_color="")


def colors(s: dict, index: int):
    """(fill, fill2) of bar *index*: the palette's next colour, fading to fill2 (or a lighter shade)."""
    base = s["palette"][index % len(s["palette"])]
    f2 = s.get("fill2") if index % len(s["palette"]) == 0 and s.get("fill2") else _mix(base, "#ffffff", 0.35)
    return base, f2


# ── contrast: textures and labels take a colour that stands out from what is under them ──
def _light(c: str) -> bool:
    import pack_render as pr
    return pr._c(c).lightness() >= 140


def ink_on(fill: str) -> str:
    """Marks / text on top of *fill*: a deep shade of it on a light fill, a pale one on a dark fill."""
    return _mix(fill, "#000000", 0.72) if _light(fill) else _mix(fill, "#ffffff", 0.7)


def fill_label(s: dict, index: int) -> str:
    """The label colour over bar *index*'s fill: the theme's label when it stands out, else a related deep / pale one."""
    import pack_render as pr
    f1, f2 = colors(s, index)
    mid = _mix(f1, f2, 0.5)
    lab = s.get("label") or "#ffffff"
    if abs(pr._c(lab).lightness() - pr._c(mid).lightness()) >= 100:
        return lab
    return _mix(mid, "#000000", 0.8) if _light(mid) else "#ffffff"


_TINT: Dict[tuple, QImage] = {}


def tinted(img: Optional[QImage], col: str) -> Optional[QImage]:
    """The tile's shape in one colour (its see-through-ness kept, a little stronger) – so it reads on any fill."""
    if img is None or img.isNull():
        return None
    k = (img.cacheKey(), col)
    out = _TINT.get(k)
    if out is None:
        import pack_render as pr
        a = QImage(img.size(), QImage.Format.Format_ARGB32_Premultiplied)
        a.fill(Qt.GlobalColor.transparent)
        p = QPainter(a)
        p.drawImage(0, 0, img)
        p.drawImage(0, 0, img)                                     # alpha a → a + a(1−a): faint tiles read better
        p.end()
        out = QImage(img.size(), QImage.Format.Format_ARGB32_Premultiplied)
        c = pr._c(col)
        c.setAlpha(255)
        out.fill(c)
        p = QPainter(out)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        p.drawImage(0, 0, a)
        p.end()
        if len(_TINT) > 120:
            _TINT.clear()
        _TINT[k] = out
    return out


# ── textures ──
def texture_image(s: dict, style) -> Optional[QImage]:
    """The fill texture: a pack picture, else the theme's own message tile (styled colour / effect / game themes)."""
    import pack_render as pr
    if s.get("pack"):
        return pack_image(s["pack"], s.get("texture"))
    if s.get("bartex"):                                           # a texture made for this theme's bars
        import bar_tex
        return bar_tex.image(s["bartex"])
    if getattr(style, "theme_key", "") == "" and getattr(style, "theme_fx", "none") == "none":
        return None                                               # simple colour themes: plain
    import theme_tex
    img = theme_tex.image(style)
    if img is None:
        import game_themes as gt
        pm = gt.tile(style.theme_fx, "body")
        img = pm.toImage() if pm is not None else None
    return img


def pack_image(pid: str, name: Optional[str], size: int = 0) -> Optional[QImage]:
    import pack_render as pr
    pk = packs.get(pid) if pid else None
    if not pk or not name:
        return None
    nw, nh = pr.natural_size(pk, name)
    if size and nw:
        k = size / max(nw, nh)
        nw, nh = max(1, int(nw * k)), max(1, int(nh * k))
    pm = pr.pixmap(pk, name, 0.0, nw, nh, 1.0) if nw else None
    return pm.toImage() if pm is not None and not pm.isNull() else None


def fx_image(s: dict) -> Optional[QImage]:
    """The pack's own particle picture for its bar animations (theme.bars.complete_image)."""
    return pack_image(s.get("pack", ""), s.get("complete_image"), 48) if s.get("complete_image") else None


# ── app drawing ──
def shape_path(r: QRectF, shape: str) -> QPainterPath:
    h = r.height()
    path = QPainterPath()
    if shape == "cut":
        c = min(h * 0.45, 10.0)
        path.addPolygon(QPolygonF([QPointF(r.left() + c, r.top()), QPointF(r.right(), r.top()),
                                   QPointF(r.right(), r.bottom() - c), QPointF(r.right() - c, r.bottom()),
                                   QPointF(r.left(), r.bottom()), QPointF(r.left(), r.top() + c)]))
        path.closeSubpath()
    elif shape == "slant":
        k = min(h * 0.5, 12.0)
        path.addPolygon(QPolygonF([QPointF(r.left() + k, r.top()), QPointF(r.right(), r.top()),
                                   QPointF(r.right() - k, r.bottom()), QPointF(r.left(), r.bottom())]))
        path.closeSubpath()
    elif shape == "pixel":
        st = max(2.0, round(h / 6))
        L, T, R, B = r.left(), r.top(), r.right(), r.bottom()
        path.addPolygon(QPolygonF([QPointF(L + st, T), QPointF(R - st, T), QPointF(R - st, T + st), QPointF(R, T + st),
                                   QPointF(R, B - st), QPointF(R - st, B - st), QPointF(R - st, B), QPointF(L + st, B),
                                   QPointF(L + st, B - st), QPointF(L, B - st), QPointF(L, T + st),
                                   QPointF(L + st, T + st)]))
        path.closeSubpath()
    else:
        rad = {"round": h / 2, "soft": min(6.0, h / 3), "square": 1.5}.get(shape, h / 2)
        path.addRoundedRect(r, rad, rad)
    return path


def paint(p: QPainter, r: QRectF, s: dict, index: int, frac: float, glow_t: float, text: str, font_px: int,
          tag: QColor, tex: Optional[QImage], label_alpha: float = 1.0):
    """One themed bar inside *r* (*tag* is unused – bars take only the theme's colours)."""
    import pack_render as pr
    path = shape_path(r, s["shape"])
    p.fillPath(path, pr._c(s["track"]))
    ttex = tinted(tex, ink_on(_hex(pr._c(s["track"]), 1.0)[:7]))
    if ttex is not None:
        p.save()
        p.setClipPath(path)
        p.setOpacity(p.opacity() * float(s.get("texture_opacity", 0.35)) * 0.4)
        p.fillRect(r, QBrush(ttex))
        p.restore()
    f1, f2 = colors(s, index)
    segs = int(s.get("segments") or 0)
    if frac > 0:
        fw = max(r.height() * 0.6, r.width() * frac)
        fill = QPainterPath()
        fill.addRect(QRectF(r.left(), r.top(), fw, r.height()))
        fill = fill.intersected(path)
        g = QLinearGradient(r.left(), 0, r.left() + fw, 0)
        c1, c2 = pr._c(f1), pr._c(f2)
        g.setColorAt(0, c1.darker(118))
        g.setColorAt(1, c2.lighter(100 + int(35 * glow_t)))
        p.fillPath(fill, QBrush(g))
        ftex = tinted(tex, ink_on(_mix(f1, f2, 0.5)))
        if ftex is not None:
            p.save()
            p.setClipPath(fill)
            p.setOpacity(p.opacity() * float(s.get("texture_opacity", 0.35)))
            for _ in range(_passes(s)):
                p.fillRect(r, QBrush(ftex))
            p.restore()
        if s.get("gloss", True):
            p.save()
            p.setClipPath(fill)
            p.fillRect(QRectF(r.left(), r.top(), fw, r.height() * 0.45), QColor(255, 255, 255, 40 + int(40 * glow_t)))
            p.restore()
    if segs:                                                       # faint ticks (a health bar), not separate blocks
        p.save()
        p.setClipPath(path)
        tick = QColor(0, 0, 0, 70)
        for i in range(1, segs):
            x = r.left() + r.width() * i / segs
            p.fillRect(QRectF(x - 0.5, r.top() + r.height() * 0.35, 1.0, r.height() * 0.65), tick)
        p.restore()
    bw = float(s.get("border_width", 1.2))
    if bw > 0:
        bc = pr._c(s["border"])
        bc.setAlpha(min(255, int(bc.alpha() * (0.75 + 0.25 * glow_t))))
        p.setPen(QPen(bc, bw, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
    if text and r.height() >= 12 and label_alpha > 0.01:           # label colour over the fill, a light one over the track
        fw_ = (max(r.height() * 0.6, r.width() * frac) if frac > 0 else 0.0)
        f = QFont(s.get("font") or "Segoe UI")
        f.setPixelSize(min(font_px, int(r.height() * 0.8)))
        f.setBold(True)
        if s.get("caps"):
            f.setCapitalization(QFont.Capitalization.AllUppercase)
        p.setFont(f)
        for lab, clip in ((pr._c(fill_label(s, index)), QRectF(r.left() - 2, r.top() - 2, fw_ + 2, r.height() + 4)),
                          (pr._c(track_label(s)), QRectF(r.left() + fw_, r.top() - 2, r.width() - fw_ + 2, r.height() + 4))):
            if clip.width() <= 0:
                continue
            p.save()
            p.setClipRect(clip)
            p.setOpacity(p.opacity() * label_alpha)
            if lab.lightness() >= 110:                         # a soft shadow under light text only
                p.setPen(QColor(0, 0, 0, 160))
                p.drawText(r.translated(0, 1), Qt.AlignmentFlag.AlignCenter, text)
            p.setPen(lab)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
            p.restore()


def track_label(s: dict) -> str:
    """The label colour over the empty track: light on a dark track, dark on a light one."""
    import pack_render as pr
    return "#141414" if pr._c(s["track"]).lightness() > 150 else "#ffffff"


def _passes(s: dict) -> int:
    """A full-strength texture (texture_opacity 1) is laid on twice so a faint tile still reads on a bright fill."""
    return 2 if float(s.get("texture_opacity", 0.35)) >= 0.95 else 1


def glow_color(s: dict) -> QColor:
    import pack_render as pr
    return pr._c(s.get("glow_color") or colors(s, 0)[0])


# ── OBS page ──
def css(style) -> Optional[dict]:
    """CSS variables + shape / segments for the OBS bars (same look as the app), or None when following is off."""
    s = spec(style)
    if s is None:
        return None
    import bar_fx
    import theme_tex
    import theme_look
    import pack_render as pr
    img = texture_image(s, style)

    def uri(col):
        t = theme_tex.data_uri(tinted(img, col))
        return (t + "," + t) if t and _passes(s) == 2 else (t or "none")
    tex = uri(ink_on(_hex(pr._c(s["track"]), 1.0)[:7])) if img is not None else "none"
    return {"vars": {"--bt": theme_look._rgba(s["track"]), "--bbd": theme_look._rgba(s["border"]),
                     "--bbw": f"{float(s.get('border_width', 1.2)):.1f}px", "--blab": s.get("label") or "#ffffff",
                     "--bfont": f"'{s.get('font') or 'Segoe UI'}',var(--font)", "--bglowc": glow_color(s).name(),
                     "--bglow": f"{float(s.get('glow', 0.5)):.2f}", "--btex": tex, "--btlab": track_label(s),
                     "--btexo": f"{float(s.get('texture_opacity', 0.35)):.2f}",
                     "--bgloss": "0.16" if s.get("gloss", True) else "0"},
            "shape": s["shape"], "segments": int(s.get("segments") or 0), "caps": bool(s.get("caps")),
            "palette": [list(colors(s, i)) + [fill_label(s, i), uri(ink_on(_mix(*colors(s, i), 0.5))) if img is not None else "none",
                         ink_on(_mix(*colors(s, i), 0.5))] for i in range(len(s["palette"]))],
            "fx": {"complete": bar_fx.steps(s, "complete"), "progress": bar_fx.steps(s, "progress")},   # its animations
            "fximg": (f"/packs/{s['pack']}/{s['complete_image']}" if s.get("pack") and s.get("complete_image") else ""),
            "font": s.get("font") or "", "border": s.get("border") or "#ffffff"}


_OWN: Dict[tuple, list] = {}


def own_entry(style, color: str) -> list:
    """One OBS palette entry ([fill, fill2, label, texture, ink] like css()["palette"]) for a bar in the theme's look
    but a trigger's own colour.  Cached – the OBS bars are sent on every counted message."""
    s = spec(style)
    if s is None:
        return [color, color]
    k = (repr(sorted((a, str(b)) for a, b in s.items())), color)
    out = _OWN.get(k)
    if out is None:
        import theme_tex
        o = own(s, color)
        img = texture_image(s, style)
        ink = ink_on(_mix(*colors(o, 0), 0.5))
        t = theme_tex.data_uri(tinted(img, ink)) if img is not None else ""
        tex = ((t + "," + t) if t and _passes(s) == 2 else (t or "none")) if img is not None else "none"
        out = list(colors(o, 0)) + [fill_label(o, 0), tex, ink]
        if len(_OWN) > 64:
            _OWN.clear()
        _OWN[k] = out
    return out

