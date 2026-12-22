"""Draws packs (see packs.py) in the app.

Themes are drawn through the same hooks game_themes.py uses for its own themes (message box, name tab, texture,
decorations, chat-area background with layers / particles / movers, big effects, rain, icon).  User looks are drawn
through the hooks special_users.py uses for the built-in special users (tint, texture, glow, a character on its
path, a speech bubble, sparks around the message).  Only pictures and numbers from the pack are used – no code.
"""

from __future__ import annotations

import math
import random
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QImageReader, QLinearGradient, QPainter,
                         QPainterPath, QPen, QPixmap, QTransform)
from PyQt6.QtSvg import QSvgRenderer

import i18n
import packs


def counters(fx):
    """A pack theme's viewer counter colours (packs._counters), or None."""
    pack = packs.pack_of_fx(fx) if packs.is_pack_fx(fx) else None
    return (pack.get("theme") or {}).get("counters") if pack else None


def badges(fx):
    """The badge spec of a pack theme (packs._badges), or None."""
    pack = packs.pack_of_fx(fx) if packs.is_pack_fx(fx) else None
    return (pack.get("theme") or {}).get("badges") if pack else None


def badge_pixmap(fx: str, spec: dict, key: Optional[str], base: Optional[QPixmap], size: int, now: float,
                 ring_default: str = "#ffffff") -> Optional[QPixmap]:
    """One badge as the theme wants it: its own picture for *key* (or *base*), framed by the style, moved by motion."""
    pack = packs.pack_of_fx(fx) if packs.is_pack_fx(fx) else None
    art = spec["images"].get(key) or (spec["images"].get("*") if key not in PLATFORM_KEYS else None) if key else None
    inner = size * (0.74 if spec["style"] == "pill" else (0.8 if spec["style"] == "ring" else 1.0))
    src = pixmap(pack, art, now, inner, inner) if (art and pack) else base
    if src is None or src.isNull():
        return None
    dpr = 2.0
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    r = QRectF(0.5, 0.5, size - 1, size - 1)
    ring = _c(spec["ring"] or ring_default)
    if spec["style"] == "pill":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(spec["bg"]))
        p.drawRoundedRect(r, size * 0.3, size * 0.3)
    elif spec["style"] == "glow":
        for k in range(4, 0, -1):
            c = QColor(ring)
            c.setAlphaF(0.12 * k)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            d = size * (0.5 - 0.06 * (4 - k))
            p.drawEllipse(QPointF(size / 2, size / 2), d, d)
    dx, dy, rot, sc, o = motion_at(spec["motion"], now) if art else (0.0, 0.0, 0.0, 1.0, 1.0)
    w, h = src.width() / src.devicePixelRatio(), src.height() / src.devicePixelRatio()
    k = min(inner / max(1.0, w), inner / max(1.0, h))
    p.save()
    p.translate(size / 2 + dx * size / 24, size / 2 + dy * size / 24)
    p.rotate(rot)
    p.scale(k * sc, k * sc)
    p.setOpacity(max(0.0, min(1.0, o)))
    p.drawPixmap(QPointF(-w / 2, -h / 2), src)
    p.restore()
    if spec["style"] == "ring":
        p.setPen(QPen(ring, max(1.2, size / 12)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(r.adjusted(1, 1, -1, -1))
    p.end()
    return pm


PLATFORM_KEYS = ("kick", "twitch", "youtube", "aparat", "onefa")


def badge_animated(spec: dict, key: Optional[str]) -> bool:
    art = spec["images"].get(key) or (spec["images"].get("*") if key not in PLATFORM_KEYS else None) if key else None
    if not art:
        return False
    return bool("frames" in art or "sheet" in art or str(art.get("image", "")).lower().endswith(".gif")
                or (spec["motion"] or {}).get("type", "none") != "none")


def shape(fx):
    """The message shape spec of a pack theme (msg_shape.py), or None."""
    pack = packs.pack_of_fx(fx) if packs.is_pack_fx(fx) else None
    return (pack.get("theme") or {}).get("shape_spec") if pack else None


_frames: Dict[str, QImage] = {}


def paint_frame(p: QPainter, fx: str, fr: dict, r: QRectF):
    """A 9-slice frame picture around the message box: corners stay sharp, edges stretch."""
    pack = packs.pack_of_fx(fx) if packs.is_pack_fx(fx) else None
    if not pack:
        return
    path = _file(pack, fr["image"])
    img = _frames.get(path)
    if img is None:
        if path.lower().endswith(".svg"):
            rd = _svg_of(path)
            if not rd:
                return
            sz = rd.defaultSize()
            img = QImage(max(1, sz.width() * 2), max(1, sz.height() * 2), QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.transparent)
            q = QPainter(img)
            rd.render(q, QRectF(0, 0, img.width(), img.height()))
            q.end()
            img.setDevicePixelRatio(2.0)
        else:
            img = _image_of(path)
            if img is None:
                return
        _frames[path] = img
    dpr = img.devicePixelRatio()
    iw, ih = img.width() / dpr, img.height() / dpr
    t, rr, b, l = [min(v, iw / 2, ih / 2) for v in fr["slice"]]
    t, b = min(t, r.height() / 2), min(b, r.height() / 2)
    l, rr = min(l, r.width() / 2), min(rr, r.width() / 2)
    xs_s, ys_s = (0, l, iw - rr, iw), (0, t, ih - b, ih)
    xs_d, ys_d = (r.left(), r.left() + l, r.right() - rr, r.right()), (r.top(), r.top() + t, r.bottom() - b, r.bottom())
    for i in range(3):
        for j in range(3):
            src = QRectF(xs_s[i] * dpr, ys_s[j] * dpr, (xs_s[i + 1] - xs_s[i]) * dpr, (ys_s[j + 1] - ys_s[j]) * dpr)
            dst = QRectF(xs_d[i], ys_d[j], xs_d[i + 1] - xs_d[i], ys_d[j + 1] - ys_d[j])
            if src.width() > 0 and src.height() > 0 and dst.width() > 0 and dst.height() > 0:
                p.drawImage(dst, img, src)


def motion(fx):
    """The message motion of a pack theme (None for other themes / packs without one)."""
    pack = packs.pack_of_fx(fx) if packs.is_pack_fx(fx) else None
    return packs.motion_of(pack["id"]) if pack else None


def _c(hex_: str, a: float = 1.0) -> QColor:
    h = str(hex_ or "").strip()
    if len(h) == 9 and h.startswith("#"):          # #rrggbbaa (CSS order) – Qt alone would read it as #aarrggbb
        try:
            c = QColor(int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), int(h[7:9], 16))
        except ValueError:
            c = QColor()
    else:
        c = QColor(h)
    if not c.isValid():
        c = QColor("#ffffff")
    c.setAlphaF(max(0.0, min(1.0, a * c.alphaF())))
    return c


# ══════════════════════════════════════════════════════════════════════════════
# Pictures: SVG / PNG / WEBP / GIF / sprite sheets, cached as pixmaps
# ══════════════════════════════════════════════════════════════════════════════

_svg: Dict[str, QSvgRenderer] = {}
_raw: Dict[str, QImage] = {}
_gif: Dict[str, tuple] = {}
_pix: Dict[tuple, QPixmap] = {}


def _file(pack: dict, name: str) -> str:
    return str(Path(pack["folder"]) / name)


def _svg_of(path: str) -> Optional[QSvgRenderer]:
    r = _svg.get(path)
    if r is None:
        r = QSvgRenderer(path)
        _svg[path] = r
    return r if r.isValid() else None


def _gif_of(path: str):
    g = _gif.get(path)
    if g is None:
        rd = QImageReader(path)
        frames, delays = [], []
        while len(frames) < 150:
            img = rd.read()
            if img.isNull():
                break
            frames.append(img)
            delays.append(max(0.02, (rd.nextImageDelay() or 100) / 1000.0))
        g = _gif[path] = (frames, delays, sum(delays) or 1.0)
    return g


MAX_PIXELS = 4096 * 4096                                 # a bigger sheet is scaled down (grid stays the same)


def _image_of(path: str) -> Optional[QImage]:
    img = _raw.get(path)
    if img is None:
        rd = QImageReader(path)
        sz = rd.size()
        if sz.isValid() and sz.width() * sz.height() > MAX_PIXELS:
            k = math.sqrt(MAX_PIXELS / (sz.width() * sz.height()))
            rd.setScaledSize(sz * k)
        img = _raw[path] = rd.read()
    return None if img.isNull() else img


def natural_size(pack: dict, name: str) -> Tuple[float, float]:
    path = _file(pack, name)
    if name.lower().endswith(".svg"):
        r = _svg_of(path)
        if r:
            s = r.defaultSize()
            return float(max(1, s.width())), float(max(1, s.height()))
        return 1.0, 1.0
    if name.lower().endswith(".gif"):
        fr = _gif_of(path)[0]
        return (float(fr[0].width()), float(fr[0].height())) if fr else (1.0, 1.0)
    img = _image_of(path)
    return (float(img.width()), float(img.height())) if img else (1.0, 1.0)


def _pick(art: dict, t: float) -> Tuple[str, int, float]:
    """(file, sheet frame, gif time) to show at time *t* for an art spec."""
    fps = art.get("fps", 8)
    if "frames" in art:
        fr = art["frames"]
        return fr[int(t * fps) % len(fr)], -1, t
    if "sheet" in art:
        return art["sheet"], int(t * fps) % max(1, art.get("count", 1)), t
    return art["image"], -1, t


def art_size(pack: dict, art: dict) -> Tuple[float, float]:
    """Natural size of one frame (aspect ratio)."""
    name, idx, _ = _pick(art, 0.0)
    w, h = natural_size(pack, name)
    if idx >= 0:
        cols = max(1, art.get("columns", 1))
        rows = max(1, math.ceil(art.get("count", 1) / cols))
        w, h = w / cols, h / rows
    return w, h


def pixmap(pack: dict, art, t: float, w: float, h: float, dpr: float = 2.0) -> Optional[QPixmap]:
    """The picture for *art* (a file name or an art spec) at time *t*, fitted into w × h (aspect kept)."""
    if isinstance(art, str):
        art = {"image": art}
    name, idx, gt_ = _pick(art, t)
    path = _file(pack, name)
    nw, nh = art_size(pack, art)
    sc = min(w / nw, h / nh) if nw and nh else 1.0
    pw, ph = max(1, int(round(nw * sc / 2) * 2)), max(1, int(round(nh * sc / 2) * 2))   # 2 px steps → fewer copies
    gframe = 0
    if name.lower().endswith(".gif"):
        frames, delays, total = _gif_of(path)
        if not frames:
            return None
        tt, gframe = gt_ % total, 0
        for i, d in enumerate(delays):
            if tt < d:
                gframe = i
                break
            tt -= d
    key = (path, pw, ph, dpr, idx, gframe)
    pm = _pix.get(key)
    if pm is not None:
        return pm
    if len(_pix) > 700:
        _pix.clear()
    pm = QPixmap(int(pw * dpr), int(ph * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    target = QRectF(0, 0, pw, ph)
    if name.lower().endswith(".svg"):
        r = _svg_of(path)
        if r:
            r.render(p, target)
    elif name.lower().endswith(".gif"):
        p.drawImage(target, _gif_of(path)[0][gframe])
    else:
        img = _image_of(path)
        if img is not None:
            if idx >= 0:
                cols = max(1, art.get("columns", 1))
                fw, fh = nw, nh
                src = QRectF((idx % cols) * fw, (idx // cols) * fh, fw, fh)
                p.drawImage(target, img, src)
            else:
                p.drawImage(target, img)
    p.end()
    _pix[key] = pm
    return pm


def draw_at(p: QPainter, pm: Optional[QPixmap], cx: float, cy: float, mirror: bool = False, rot: float = 0.0,
            scale: float = 1.0, opacity: float = 1.0):
    """Draw *pm* centred on (cx, cy)."""
    if pm is None or opacity <= 0.01:
        return
    w, h = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
    p.save()
    p.translate(cx, cy)
    if rot:
        p.rotate(rot)
    if mirror or scale != 1.0:
        p.scale(-scale if mirror else scale, scale)
    p.setOpacity(p.opacity() * opacity)
    p.drawPixmap(QPointF(-w / 2, -h / 2), pm)
    p.restore()


def _emoji(p: QPainter, text: str, cx: float, cy: float, size: float, rot: float = 0.0, opacity: float = 1.0):
    if opacity <= 0.01:
        return
    f = QFont("Segoe UI Emoji")
    f.setPixelSize(max(4, int(size)))
    p.save()
    p.translate(cx, cy)
    if rot:
        p.rotate(rot)
    p.setOpacity(p.opacity() * opacity)
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(QRectF(-size, -size, size * 2, size * 2), int(Qt.AlignmentFlag.AlignCenter), text)
    p.restore()


# ══════════════════════════════════════════════════════════════════════════════
# Motion (the same rules as obs_packs.py, documented in packs/README.md)
# ══════════════════════════════════════════════════════════════════════════════

def motion_at(m: dict, t: float, seed: float = 0.0, loop: float = 2.0) -> Tuple[float, float, float, float, float]:
    """(dx, dy, rotate°, scale, opacity) of a motion at time *t* seconds."""
    typ = (m or {}).get("type", "none")
    if typ == "keys":
        keys = m["keys"]
        u = ((t / max(0.05, loop)) + seed) % 1.0
        a = keys[0]
        b = keys[-1]
        for i in range(len(keys) - 1):
            if keys[i]["t"] <= u <= keys[i + 1]["t"]:
                a, b = keys[i], keys[i + 1]
                break
        span = max(1e-6, b["t"] - a["t"])
        k = 0.0 if b is a else max(0.0, min(1.0, (u - a["t"]) / span))
        k = k * k * (3 - 2 * k)                                       # smooth step
        return tuple(a[f] + (b[f] - a[f]) * k for f in ("x", "y", "rotate", "scale", "opacity"))
    sp, am = m.get("speed", 10.0), m.get("amount", 6.0)
    ph = seed * 6.283
    if typ == "bob":
        return 0.0, -am * abs(math.sin(t * sp * 0.6 + ph)), 0.0, 1.0, 1.0
    if typ == "float":
        return am * math.sin(t * sp * 0.21 + ph), am * 0.7 * math.cos(t * sp * 0.33 + ph), 0.0, 1.0, 1.0
    if typ == "spin":
        return 0.0, 0.0, (t * sp * 6 + seed * 360) % 360, 1.0, 1.0
    if typ == "pulse":
        return 0.0, 0.0, 0.0, 1.0 + (am / 100.0) * math.sin(t * sp * 0.6 + ph), 1.0
    return 0.0, 0.0, 0.0, 1.0, 1.0                                    # none / drift / parallax (layers)


# ══════════════════════════════════════════════════════════════════════════════
# Theme hooks (called from game_themes.py for theme_fx "pack:<id>")
# ══════════════════════════════════════════════════════════════════════════════

def radius(fx: str, rad: float) -> float:
    th = packs.theme_of_fx(fx)
    return th["radius"] if th else rad


def glow(fx: str):
    th = packs.theme_of_fx(fx)
    if not th:
        return QColor("#ffffff"), 0.2
    g = th["glow"]
    return _c(g["color"]), g["strength"]


def glow_live(fx: str, now: float) -> Optional[Tuple[QColor, float]]:
    """A pulsing glow (when the pack asks for one), else None."""
    th = packs.theme_of_fx(fx)
    if not th or not th["glow"]["pulse"]:
        return None
    g = th["glow"]
    return _c(g["color"]), g["strength"] * (0.75 + 0.25 * math.sin(now * g["pulse"]))


def tile(fx: str, part: str) -> Optional[QPixmap]:
    th = packs.theme_of_fx(fx)
    pack = packs.pack_of_fx(fx)
    if not th:
        return None
    name = th["textures"]["box" if part == "body" else "tab"]
    if not name:
        return None
    w, h = natural_size(pack, name)
    sc = 1.0 if max(w, h) >= 16 else 16.0 / max(w, h)
    return pixmap(pack, name, 0.0, w * sc, h * sc, 1.0)


def texture_drift(fx: str) -> Optional[Tuple[float, float]]:
    """(x, y) px/s when the box texture moves (theme.textures.drift), else None – then it is drawn live."""
    th = packs.theme_of_fx(fx)
    d = th["textures"].get("drift") if th else None
    return (float(d[0]), float(d[1])) if d and (d[0] or d[1]) and th["textures"]["box"] else None


def paint_texture_live(p: QPainter, fx: str, body_path: QPainterPath, body: QRectF, tex: float, seed: float = 0.0):
    """The moving box texture (each message a little out of step, so they don't look stamped)."""
    d = texture_drift(fx)
    pm = tile(fx, "body") if d else None
    if pm is None:
        return
    op = min(1.0, tex * texture_opacity(fx) / 0.5)
    if op <= 0.01:
        return
    t = time.time() % 100000 + seed * 97.0
    b = QBrush(pm)
    b.setTransform(QTransform.fromTranslate(body.left() + (t * d[0]) % pm.width(), body.top() + (t * d[1]) % pm.height()))
    p.save()
    p.setClipPath(body_path, Qt.ClipOperation.IntersectClip)
    p.setOpacity(p.opacity() * op)
    p.fillRect(body, b)
    p.restore()


def texture_scatter(fx: str) -> bool:
    th = packs.theme_of_fx(fx)
    return bool(th and th["textures"].get("scatter"))


def texture_opacity(fx: str) -> float:
    th = packs.theme_of_fx(fx)
    return th["textures"]["opacity"] if th else 0.5


def name_font(fx: str):
    """(family, capitalisation, spacing %, weight, italic) – the game_themes.NAME_FONT format."""
    th = packs.theme_of_fx(fx)
    if not th:
        return None
    nf = th["name_font"]
    caps = QFont.Capitalization.AllUppercase if nf["caps"] else None
    try:
        weight = QFont.Weight(int(round(nf["weight"] / 100.0) * 100))
    except ValueError:
        weight = QFont.Weight.Bold
    return nf["family"], caps, 100.0 + nf["spacing"], weight, nf["italic"]


def _anchor_rect(anchor: str, area: QRectF, w: float, h: float, rtl: bool, inside: bool) -> QRectF:
    if rtl:                                                         # mirror left/right for right-to-left messages
        anchor = {"top-left": "top-right", "top-right": "top-left", "bottom-left": "bottom-right",
                  "bottom-right": "bottom-left", "left": "right", "right": "left"}.get(anchor, anchor)
    if anchor.startswith("stretch"):
        y = area.bottom() - h if anchor == "stretch-bottom" else area.top()
        return QRectF(area.left() + 4, y, area.width() - 8, h)
    ox, oy = (0.0, 0.0) if inside else (w * 0.5, h * 0.5)
    x = {"left": area.left() - ox, "right": area.right() - w + ox}.get(anchor.split("-")[-1], area.center().x() - w / 2)
    if anchor in ("top", "bottom", "center"):
        x = area.center().x() - w / 2
    if anchor.startswith("top"):
        y = area.top() - oy
    elif anchor.startswith("bottom"):
        y = area.bottom() - h + oy
    else:
        y = area.center().y() - h / 2
    return QRectF(x, y, w, h)


def _decor_moves(d: dict) -> bool:
    """A decor picture with frames or a motion (drawn live; the rest is part of the cached message picture)."""
    art = d["art"]
    return ((d["motion"] or {}).get("type", "none") != "none" or "frames" in art or "sheet" in art
            or str(art.get("image", "")).lower().endswith(".gif"))


def decor_live(fx: str) -> bool:
    th = packs.theme_of_fx(fx)
    return bool(th) and any(_decor_moves(d) for d in th["decor"])


def decor_for(decor: list, seed: float) -> list:
    """The decor this message shows → [(decor, slide 0–1, phase 0–1)].  A *group* shows one of its pictures,
    *chance* leaves some messages without, *slide* moves it along its edge, *phase* "random" starts its animation at
    another moment – so the messages don't all look the same (picked once per message from its seed)."""
    if not any(d.get("group") or d.get("chance", 1) < 1 or d.get("slide") or d.get("phase") == "random" for d in decor):
        return [(d, 0.0, 0.0) for d in decor]
    rnd = random.Random(int(seed * 1_000_003) + 17)
    chosen = {}
    for i, d in enumerate(decor):
        if d.get("group"):
            chosen.setdefault(d["group"], []).append(i)
    chosen = {g: rnd.choice(ix) for g, ix in chosen.items()}
    out = []
    for i, d in enumerate(decor):
        r1, r2, r3 = rnd.random(), rnd.random(), rnd.random()      # always three draws: picks stay put
        if d.get("group") and chosen[d["group"]] != i:
            continue
        if r1 >= d.get("chance", 1):
            continue
        out.append((d, r2 * d.get("slide", 0.0), r3 if d.get("phase") == "random" else 0.0))
    return out


def _slid(r: QRectF, anchor: str, area: QRectF, slide: float, rtl: bool) -> QRectF:
    """Move a decor rect along its edge by *slide* (0–1) of the free room, away from its corner."""
    if not slide or anchor.startswith("stretch"):
        return r
    a = anchor
    if rtl:
        a = a.replace("left", "§").replace("right", "left").replace("§", "right")
    free = max(0.0, area.width() - r.width())
    if a.endswith("left"):
        return r.translated(slide * free, 0)
    if a.endswith("right"):
        return r.translated(-slide * free, 0)
    if a in ("top", "bottom", "center"):
        return r.translated((slide - 0.5) * free * 0.9, 0)
    return r


def paint_decor(p: QPainter, fx: str, tab_path: QPainterPath, body_path: QPainterPath, tab: QRectF, body: QRectF,
                rtl: bool, tex: float, moving: bool, seed: float = 0.0, special: bool = False):
    """The pictures stuck to a message: the still ones (moving=False) or the animated ones, behind the text."""
    th = packs.theme_of_fx(fx)
    pack = packs.pack_of_fx(fx)
    if not th:
        return
    now = time.time()
    for d, slide, ph in decor_for(th["decor"], seed):
        if _decor_moves(d) != moving or (special and not d.get("special", True)):
            continue
        area, clip = (tab, tab_path) if d["on"] == "tab" else (body, body_path)
        aw, ah = art_size(pack, d["art"])
        t = now + ph * 7.0
        if d["anchor"].startswith("stretch"):
            r = _anchor_rect(d["anchor"], area, 0, d["size"], rtl, d["inside"])
            pm = pixmap(pack, d["art"], t, r.width(), r.height())
            if pm is None:
                continue
            p.save()
            if d["inside"]:
                p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
            p.setOpacity(p.opacity() * d["opacity"] * tex)
            p.drawPixmap(r, pm, QRectF(pm.rect()))
            p.restore()
            continue
        h = d["size"]
        w = h * aw / max(1.0, ah)
        r = _slid(_anchor_rect(d["anchor"], area, w, h, rtl, d["inside"]), d["anchor"], area, slide, rtl)
        dx, dy, rot, sc, op = motion_at(d["motion"], t, ph)
        p.save()
        if d["inside"]:
            p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        draw_at(p, pixmap(pack, d["art"], t, w, h), r.center().x() + dx, r.center().y() + dy,
                mirror=rtl and d["mirror_rtl"], rot=rot, scale=sc, opacity=d["opacity"] * op * tex)
        p.restore()


def paint_bubble(p: QPainter, fx: str, st, shape: QPainterPath, tab_path: QPainterPath, body_path: QPainterPath,
                 tab: QRectF, body: QRectF, rtl: bool, tex: float, seed: float = 0.0, special: bool = False):
    th = packs.theme_of_fx(fx)
    if not th:
        return
    paint_decor(p, fx, tab_path, body_path, tab, body, rtl, tex, moving=False, seed=seed, special=special)
    bw = max(0.0, float(th["border_width"]))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if th["outline"]:
        p.setPen(QPen(_c(th["outline"], 0.92), bw + 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(shape)
    if bw > 0:
        p.setPen(QPen(_c(st.border_color, 0.98), bw, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(shape)


def icon(fx: str, size: int = 24) -> Optional[QPixmap]:
    """Round theme-button icon from the pack's icon (or its first background picture)."""
    pack = packs.pack_of_fx(fx)
    th = packs.theme_of_fx(fx)
    if not th:
        return None
    src = th["icon"] or next((m["art"] for m in th["background"]["movers"]), None) or \
        next((L["image"] for L in th["background"]["layers"]), None)
    dpr = 2.0
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    circ = QPainterPath()
    circ.addEllipse(QRectF(0.5, 0.5, size - 1, size - 1))
    p.fillPath(circ, _c(th["colors"]["box"]))
    if src:
        p.setClipPath(circ)
        inner = size if th["icon"] else size * 0.8
        img = pixmap(pack, src, 0.0, inner, inner)
        draw_at(p, img, size / 2, size / 2)
        p.setClipping(False)
    p.setPen(QPen(_c(th["colors"]["border"]), 1.3))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QRectF(0.8, 0.8, size - 1.6, size - 1.6))
    p.end()
    return pm


def rain_draw(fx: str, p: QPainter, w: float, h: float):
    th = packs.theme_of_fx(fx)
    pack = packs.pack_of_fx(fx)
    if not th or not th["rain"]:
        return
    r = th["rain"]
    if r["image"]:
        draw_at(p, pixmap(pack, r["image"], 0.0, w, h), w / 2, h / 2)
    elif r["emoji"]:
        _emoji(p, r["emoji"], w / 2, h / 2, h * 0.85)


# ── chat-area background ─────────────────────────────────────────────────────
def _layer_rect(L: dict, pack: dict, w: int, h: int) -> QRectF:
    aw, ah = art_size(pack, {"image": L["image"]})
    if L["anchor"] == "fill":
        return QRectF(0, 0, w, h)
    lh = h * L["height"]
    lw = w if L["anchor"] in ("bottom", "top") and not L.get("repeat") else lh * aw / max(1.0, ah)
    y = {"bottom": h - lh, "top": 0.0, "center": (h - lh) / 2}.get(L["anchor"], 0.0)
    return QRectF((w - lw) / 2, y, lw, lh)


def _draw_layer(p: QPainter, pack: dict, L: dict, w: int, h: int, offset: float, op: float):
    if L["anchor"] == "tile":
        aw, ah = natural_size(pack, L["image"])
        tilep = pixmap(pack, L["image"], 0.0, aw, ah, 1.0)
        if tilep:
            p.save()
            p.setOpacity(p.opacity() * L["opacity"] * op)
            p.translate(offset % max(1.0, aw), 0)
            p.fillRect(QRectF(-aw, 0, w + 2 * aw, h), QBrush(tilep))
            p.restore()
        return
    r = _layer_rect(L, pack, w, h)
    pm = pixmap(pack, L["image"], time.time(), r.width(), r.height())
    if pm is None:
        return
    pw = pm.width() / pm.devicePixelRatio()
    p.save()
    p.setOpacity(p.opacity() * L["opacity"] * op)
    if (L.get("repeat") or L["motion"]["type"] in ("drift", "parallax")) and pw > 0:
        x0 = r.left() + (offset % pw) - pw
        while L.get("repeat") and x0 > -10:                        # a narrow strip in a wide chat starts further left
            x0 -= pw
        if L.get("repeat"):                                        # whole pixels: no hairline between two copies
            x0 = round(x0)
        while x0 < w:                                              # repeat sideways so the drift never shows a gap
            p.drawPixmap(QRectF(x0, r.top(), pw, r.height()), pm, QRectF(pm.rect()))
            x0 += pw
    else:
        p.drawPixmap(r, pm, QRectF(pm.rect()))
    p.restore()


def make_bg(p: QPainter, fx: str, w: int, h: int, st):
    """The still part: gradient + layers that don't move."""
    th = packs.theme_of_fx(fx)
    pack = packs.pack_of_fx(fx)
    if not th:
        return
    bg = th["background"]
    gr = bg["gradient"]
    if gr:
        g = QLinearGradient(QPointF(0, 0), QPointF(0, h))
        for i, col in enumerate(gr):
            g.setColorAt(i / max(1, len(gr) - 1), _c(col))
        p.fillRect(QRectF(0, 0, w, h), QBrush(g))
    for L in bg["layers"]:
        if L["motion"]["type"] == "none":
            _draw_layer(p, pack, L, w, h, 0.0, 1.0)


def _mover_entities(m: dict, w: int, h: int, rnd: random.Random) -> List[dict]:
    b = m["bounds"]
    x0, x1 = b["x"][0] * w, b["x"][1] * w
    y0, y1 = b["y"][0] * h, b["y"][1] * h
    out = []
    for i in range(m["count"]):
        size = rnd.uniform(*m["size"])
        speed = rnd.uniform(*m["speed"])
        ang = rnd.uniform(0, 6.283)
        out.append({"size": size, "speed": speed, "seed": rnd.random(), "i": i,
                    "x": rnd.uniform(x0 + size / 2, max(x0 + size / 2, x1 - size / 2)),
                    "y": rnd.uniform(y0 + size / 2, max(y0 + size / 2, y1 - size / 2)),
                    "vx": math.cos(ang) * speed, "vy": math.sin(ang) * speed, "px": None})
    return out


def _mover_pos(m: dict, e: dict, t: float, dt: float, w: int, h: int):
    """Advance one moving object; → (x, y, moving left?, visible) for its centre."""
    b = m["bounds"]
    x0, x1 = b["x"][0] * w, b["x"][1] * w
    y0, y1 = b["y"][0] * h, b["y"][1] * h
    s, sp = e["size"], e["speed"]
    path = m["path"]
    if path == "walk":                     # crosses the bounds side to side along their bottom, then waits "every" s
        span = (x1 - x0) + s
        cross = span / max(1.0, sp)
        cycle = cross + m["every"]
        tt = t + e["i"] * cycle / max(1, m["count"])
        lap = int(tt // cycle)
        k = (tt % cycle) / cross
        if k > 1.0:
            return 0, 0, False, False
        left = lap % 2 == 1
        x = x0 - s / 2 + k * span
        if left:
            x = x0 + x1 - x
        return x, y1 - s / 2, left, True
    if path == "bounce":                   # moves in a straight line, bouncing off the edges of its bounds
        e["x"] += e["vx"] * dt
        e["y"] += e["vy"] * dt
        lo_x, hi_x, lo_y, hi_y = x0 + s / 2, max(x0 + s / 2, x1 - s / 2), y0 + s / 2, max(y0 + s / 2, y1 - s / 2)
        if e["x"] < lo_x or e["x"] > hi_x:
            e["vx"] = -e["vx"]
            e["x"] = max(lo_x, min(hi_x, e["x"]))
        if e["y"] < lo_y or e["y"] > hi_y:
            e["vy"] = -e["vy"]
            e["y"] = max(lo_y, min(hi_y, e["y"]))
        return e["x"], e["y"], e["vx"] < 0, True
    if path == "float":                    # drifts around a spot inside its bounds
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ax, ay = max(0.0, (x1 - x0 - s) / 2), max(0.0, (y1 - y0 - s) / 2)
        f = sp / 60.0
        ph = e["seed"] * 6.283
        x = cx + ax * math.sin(t * 0.31 * f + ph)
        y = cy + ay * math.sin(t * 0.43 * f + ph * 1.7)
        return x, y, math.cos(t * 0.31 * f + ph) < 0, True
    if path == "orbit":                    # circles around the middle of its bounds
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = max(1.0, (x1 - x0 - s) / 2), max(1.0, (y1 - y0 - s) / 2)
        a = t * sp / max(20.0, (rx + ry) / 2) + e["seed"] * 6.283 + e["i"] * 6.283 / max(1, m["count"])
        return cx + rx * math.cos(a), cy + ry * math.sin(a), math.sin(a) > 0, True
    if path == "points":                   # follows the points (parts of the chat area) in a loop
        pts = [(px * w, py * h) for px, py in m["points"]] + [(m["points"][0][0] * w, m["points"][0][1] * h)]
        lens = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
        total = sum(lens) or 1.0
        d = (t * sp + e["seed"] * total) % total
        for i, ln in enumerate(lens):
            if d <= ln or i == len(lens) - 1:
                k = d / max(1e-6, ln)
                x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k
                y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k
                return x, y, pts[i + 1][0] < pts[i][0], True
            d -= ln
    if path in ("fall", "rise"):           # falls / rises through its bounds and starts again
        span = (y1 - y0) + s
        k = ((t * sp / span) + e["seed"]) % 1.0
        y = y0 - s / 2 + k * span
        if path == "rise":
            y = y0 + y1 - y
        x = x0 + s / 2 + ((e["seed"] * 7.31 + int((t * sp / span) + e["seed"]) * 0.618) % 1.0) * max(0.0, x1 - x0 - s)
        return x, y, False, True
    return e["x"], e["y"], False, True


def _particles_init(cfg: dict, w: int, h: int, rnd: random.Random) -> List[dict]:
    out = []
    for _ in range(cfg["count"]):
        out.append({"x": rnd.uniform(0, w), "y": rnd.uniform(0, h), "s": rnd.uniform(*cfg["size"]),
                    "v": rnd.uniform(*cfg["speed"]),
                    "r": rnd.uniform(0, 360) if cfg.get("spin") else 0.0,     # no spin → upright (drips, rain, snow)
                    "ph": rnd.uniform(0, 6.283)})
    return out


def _particle_step(cfg: dict, q: dict, dt: float, w: int, h: int, t: float, rnd: random.Random) -> float:
    """Move one particle; → its opacity."""
    d = cfg["direction"]
    if d == "up":
        q["y"] -= q["v"] * dt
        q["x"] += math.sin(t * 1.3 + q["ph"]) * 8 * dt
    elif d == "down":
        q["y"] += q["v"] * dt
        q["x"] += math.sin(t * 1.1 + q["ph"]) * 8 * dt
    elif d == "left":
        q["x"] -= q["v"] * dt
    elif d == "right":
        q["x"] += q["v"] * dt
    else:
        q["x"] += math.cos(t * 0.4 + q["ph"]) * q["v"] * dt
        q["y"] += math.sin(t * 0.3 + q["ph"] * 1.3) * q["v"] * dt
    s = q["s"]
    if q["y"] < -s or q["y"] > h + s or q["x"] < -s or q["x"] > w + s:
        if d == "up":
            q["x"], q["y"] = rnd.uniform(0, w), h + s
        elif d == "down":
            q["x"], q["y"] = rnd.uniform(0, w), -s
        elif d == "left":
            q["x"], q["y"] = w + s, rnd.uniform(0, h)
        elif d == "right":
            q["x"], q["y"] = -s, rnd.uniform(0, h)
        else:
            q["x"], q["y"] = rnd.uniform(0, w), rnd.uniform(0, h)
    q["r"] += cfg["spin"] * dt
    if not cfg["fade"] or d == "float":
        return cfg["opacity"]
    life = (h - q["y"]) / max(1.0, h) if d == "up" else (q["y"] / max(1.0, h) if d == "down" else 1.0)
    return cfg["opacity"] * max(0.0, min(1.0, 1.4 - abs(life - 0.5) * 2.4))


def paint_bg(p: QPainter, fx: str, now: float, st, op: float, dt: float, w: int, h: int, s: dict, front: bool = False,
             fxop: Optional[float] = None):
    """The moving part: drifting layers (at *op*, the background opacity – they are pictures), particles and
    movers (at *fxop*, the animation opacity; defaults to *op*) – only *front* movers when front=True."""
    fxop = op if fxop is None else fxop
    th = packs.theme_of_fx(fx)
    pack = packs.pack_of_fx(fx)
    if not th:
        return
    bg = th["background"]
    t = now - s["t0"]
    rnd = s.setdefault("rnd", random.Random(hash(fx) & 0xffff))
    if (s.get("wh") != (w, h)) or "parts" not in s:
        s["wh"] = (w, h)
        s["parts"] = [_particles_init(cfg, w, h, rnd) for cfg in bg["particles"]]
        s["movers"] = [_mover_entities(m, w, h, rnd) for m in bg["movers"]]
    if not front:
        for L in bg["layers"]:
            if L["motion"]["type"] in ("drift", "parallax"):
                sp = L["motion"]["speed"] * (0.5 if L["motion"]["type"] == "parallax" else 1.0)
                _draw_layer(p, pack, L, w, h, t * sp, op)
            elif L["motion"]["type"] != "none":
                dx, dy, rot, sc, o = motion_at(L["motion"], t)
                p.save()
                p.translate(dx, dy)
                _draw_layer(p, pack, L, w, h, 0.0, op * o)
                p.restore()
        for cfg, plist in zip(bg["particles"], s["parts"]):
            for q in plist:
                a = _particle_step(cfg, q, dt, w, h, t, rnd) * fxop
                if cfg["image"]:
                    draw_at(p, pixmap(pack, cfg["image"], t, q["s"], q["s"]), q["x"], q["y"], rot=q["r"], opacity=a)
                else:
                    _emoji(p, cfg["emoji"], q["x"], q["y"], q["s"], q["r"], a)
    for m, ents in zip(bg["movers"], s["movers"]):
        if m["front"] != front or m["path"] == "routine":
            continue
        for e in ents:
            x, y, left, vis = _mover_pos(m, e, t, dt, w, h)
            if not vis:
                continue
            dx, dy, rot, sc, o = motion_at(m["motion"], t, e["seed"])
            mirror = m["flip"] and (left == (m["face"] == "right"))
            draw_at(p, pixmap(pack, m["art"], t + e["seed"] * 3, e["size"], e["size"]), x + dx, y + dy,
                    mirror=mirror, rot=rot, scale=sc, opacity=m["opacity"] * o * fxop)


# ── front layer: movers in front of the chat + characters that act on messages ──
def has_front(fx: str) -> bool:
    th = packs.theme_of_fx(fx)
    return bool(th and any(m["front"] or m["path"] == "routine" for m in th["background"]["movers"]))


def _runners(fx: str, s: dict) -> list:
    import characters as ch
    th = packs.theme_of_fx(fx)
    if s.get("runners_fx") != fx:
        s["runners_fx"] = fx
        s["runners"] = [ch.Runner(m, (i * 0.618 + 0.13) % 1.0) for i, m in enumerate(th["background"]["movers"])
                        if m["path"] == "routine"] if th else []
    return s["runners"]


def trigger_front(fx: str, s: dict, kinds: set, msg_id, boxes, now: float, w: float, h: float):
    for r in _runners(fx, s):
        r.trigger(kinds, msg_id, boxes, now, w, h)


def _art_time(art: dict, t: float) -> float:
    """Animations with "loop": false stop on their last frame."""
    if art.get("loop", True):
        return t
    n = len(art["frames"]) if "frames" in art else art.get("count", 1)
    return min(t, (n - 0.5) / max(1.0, art.get("fps", 8)))


def paint_front(p: QPainter, fx: str, now: float, st, dt: float, w: int, h: int, s: dict, boxes) -> bool:
    """Front movers + routine characters (boxes = characters.Box list, newest first).  → anything drawn."""
    import characters as ch
    th = packs.theme_of_fx(fx)
    pack = packs.pack_of_fx(fx)
    if not th:
        return False
    s.setdefault("t0", now)
    paint_bg(p, fx, now, st, 1.0, dt, w, h, s, front=True)
    drawn = False
    s["hits"] = []                                        # messages a character stomped on / swiped at just now
    for r in _runners(fx, s):
        res = r.tick(now, boxes, w, h)
        s["hits"] += r.hits
        if not res:
            continue
        x, y, state, face, clip = res
        m = r.m
        art = ch.state_art(m, state)
        size = r.size
        tt = _art_time(art, now - r.state_t0) if not art.get("loop", True) else now - s["t0"] + r.seed * 3
        dx, dy, rot, sc, o = motion_at(m["motion"], now - s["t0"], r.seed)
        mirror = m["flip"] and ((face < 0) == (m["face"] == "right"))
        p.save()
        if clip is not None:
            p.setClipRect(QRectF(-w, -h, 3 * w, clip + h))
        draw_at(p, pixmap(pack, art, tt, size, size), x + dx, y - size / 2 + dy, mirror=mirror, rot=rot, scale=sc,
                opacity=m["opacity"] * o)
        p.restore()
        drawn = True
    return drawn or any(m["front"] and m["path"] != "routine" for m in th["background"]["movers"])


def has_motion(fx: str) -> bool:
    th = packs.theme_of_fx(fx)
    if not th:
        return False
    bg = th["background"]
    return bool(bg["particles"] or bg["movers"] or any(L["motion"]["type"] != "none" for L in bg["layers"]))


# ── big effects ──────────────────────────────────────────────────────────────
def burst_init(b: dict, w: float, h: float):
    th = packs.theme_of_fx(b["fx"])
    try:
        eff = th["big_effects"][int(str(b.get("v", "")).rsplit("#", 1)[1])]
    except (TypeError, ValueError, IndexError, KeyError):
        eff = th["big_effects"][0] if th and th["big_effects"] else None
    if not eff:
        b["steps"] = []
        return
    b["dur"] = eff["duration"]
    rnd = random.Random()
    steps = []
    for st_ in eff["steps"]:
        d = dict(st_)
        if d["kind"] == "burst":
            d["parts"] = [(rnd.uniform(0, 6.283), rnd.uniform(*d["speed"]), rnd.uniform(*d["size"]),
                           rnd.uniform(-1, 1), rnd.uniform(0, 1)) for _ in range(d["count"])]
        elif d["kind"] == "sprite":
            fr, to = d["from"], d["to"]
            if fr == "random-side":
                fr = rnd.choice(("left", "right"))
                if to in ("left", "right", "random-side"):
                    to = "right" if fr == "left" else "left"
            d["ends"] = (fr, to)
            d["runners"] = [(i * d["stagger"], rnd.uniform(-1, 1) * d["spread"], rnd.random()) for i in range(d["count"])]
        elif d["kind"] == "text":
            d["label"] = d["text"].get(i18n.LANG) or d["text"].get("en") or next(iter(d["text"].values()))
        steps.append(d)
    b["steps"] = steps


def _end_point(name: str, b: dict, d: dict, w: float, h: float, size: float, dy: float) -> QPointF:
    y = d["y"] * h + dy
    return {"left": QPointF(-size, y), "right": QPointF(w + size, y), "top": QPointF(b["x"], -size),
            "bottom": QPointF(b["x"], h + size), "message": QPointF(b["x"], b["y"]), "center": QPointF(w / 2, y)}.get(name, QPointF(-size, y))


def burst_paint(p: QPainter, b: dict, t: float, k: float, w: float, h: float):
    pack = packs.pack_of_fx(b["fx"])
    x, y = b["x"], b["y"]
    for d in b.get("steps", []):
        lt = t - d["at"]
        L = d["length"]
        if lt < 0 or lt > L + (d.get("stagger", 0) * max(0, d.get("count", 1) - 1) if d["kind"] == "sprite" else 0):
            continue
        u = max(0.0, min(1.0, lt / L))
        if d["kind"] == "flash":
            p.fillRect(QRectF(0, 0, w, h), _c(d["color"], d["strength"] * (1 - u)))
        elif d["kind"] == "ring":
            e = 1 - (1 - u) ** 3
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(_c(d["color"], 1 - u), d["width"]))
            r = 10 + d["max_radius"] * e
            p.drawEllipse(QPointF(x, y), r, r)
        elif d["kind"] == "burst":
            fade = 1.0 if u < 0.6 else max(0.0, 1 - (u - 0.6) / 0.4)
            for ang, sp, size, spin, sd in d["parts"]:
                px = x + math.cos(ang) * sp * lt
                py = y + math.sin(ang) * sp * lt + 0.5 * d["gravity"] * lt * lt
                rot = spin * d["spin"] * lt
                if d["image"]:
                    draw_at(p, pixmap(pack, d["image"], t, size, size), px, py, rot=rot, opacity=fade)
                else:
                    _emoji(p, d["emoji"], px, py, size, rot, fade)
        elif d["kind"] == "sprite":
            fr, to = d["ends"]
            for t0, jit, sd in d["runners"]:
                uu = (lt - t0) / L
                if not 0 <= uu <= 1:
                    continue
                a, bb = _end_point(fr, b, d, w, h, d["size"], jit), _end_point(to, b, d, w, h, d["size"], jit)
                px = a.x() + (bb.x() - a.x()) * uu
                py = a.y() + (bb.y() - a.y()) * uu
                if d["route"] == "hop":
                    py -= abs(math.sin(uu * math.pi * 5)) * d["size"] * 0.25
                elif d["route"] == "arc":
                    py -= math.sin(uu * math.pi) * h * 0.25
                dx, dy, rot, sc, o = motion_at(d["motion"], lt + sd * 2, sd)
                left = bb.x() < a.x()
                mirror = d["flip"] and (left == (d["face"] == "right"))
                at = lt + sd if d["art"].get("loop", True) else _art_time(d["art"], max(0.0, lt - t0))   # one-shot art starts at frame 1
                draw_at(p, pixmap(pack, d["art"], at, d["size"], d["size"]), px + dx, py + dy,
                        mirror=mirror, rot=rot, scale=sc, opacity=o)
        elif d["kind"] == "text":
            sc = (0.6 + 0.5 * (u / 0.15) if u < 0.15 else (1.1 - 0.1 * (u - 0.15) / 0.1 if u < 0.25 else 1.0)) \
                if d["pop"] else 1.0
            a = 1.0 if u < 0.7 else max(0.0, 1 - (u - 0.7) / 0.3)
            f = QFont(d.get("font") or "Arial Black")
            f.setBold(f.family() != "Arial Black")
            f.setPixelSize(max(8, int(d["size"])))
            fit = min(1.0, w * 0.92 / max(1.0, QFontMetricsF(f).horizontalAdvance(d["label"])))   # long words shrink to fit
            f.setPixelSize(max(8, int(d["size"] * fit * sc)))
            fm = QFontMetricsF(f)
            tw = fm.horizontalAdvance(d["label"])
            mid = d.get("y")                                        # a fixed height in the middle of the chat
            cx = w / 2 if mid is not None else min(max(x, tw / 2 + 4), w - tw / 2 - 4)                                       # and stay on screen
            ly = max(d["size"], y - d["size"] * 1.4) if y > d["size"] * 2 else y + d["size"] * 1.5
            ly = mid * h if mid is not None else ly
            path = QPainterPath()
            path.addText(cx - tw / 2, ly + fm.ascent() / 2 - 2, f, d["label"])
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(_c(d["outline"], a), max(3.0, d["size"] / 8), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(d["color"], a))
            p.drawPath(path)


# ══════════════════════════════════════════════════════════════════════════════
# User looks (called from special_users.py for kinds "pack:<id>#<n>")
# ══════════════════════════════════════════════════════════════════════════════

def _look(kind):
    got = packs.look_of(kind)
    return got if got else (None, None)


def strip_width(kind: str, fs: float, bubbles: bool) -> float:
    pack, look = _look(kind)
    ch = look and look["character"]
    if not ch or ch["path"] == "orbit":
        return 0.0
    base = fs * (3.9 if bubbles else 2.8) * ch["size"]
    return float(round(base * (1.9 if ch["path"] == "walk" else 1.0)))


def min_height(kind: str, fs: float, bubbles: bool) -> float:
    pack, look = _look(kind)
    ch = look and look["character"]
    if not ch or ch["path"] == "orbit":
        return 0.0
    return float(round(fs * (5.0 if bubbles else 3.4) * min(1.3, ch["size"])))


def _say_font(fs: float) -> QFont:
    f = QFont("Segoe UI")
    f.setBold(True)
    f.setPixelSize(max(9, int(fs * 0.78)))
    return f


def _lines(look: dict) -> List[str]:
    ls = look["say"]["lines"]
    return ls.get(i18n.LANG) or ls.get("en") or []


def tab_room(kind: str, fs: float) -> float:
    pack, look = _look(kind)
    if not look or not _lines(look) or not look["character"]:
        return 0.0
    fm = QFontMetricsF(_say_font(fs))
    return max(fm.horizontalAdvance(t) for t in _lines(look)) + 18


def name_color(kind: str) -> str:
    pack, look = _look(kind)
    return packs.solid((look or {}).get("colors", {}).get("name", "")) if look else ""


def _soft_glow(p: QPainter, shape: QPainterPath, color: QColor, strength: float):
    if strength <= 0.01:
        return
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    for wdt, a in ((12, 0.10), (7, 0.18), (3.5, 0.32)):
        c = QColor(color)
        c.setAlphaF(max(0.0, min(1.0, a * strength * 1.6)))
        p.setPen(QPen(c, wdt, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(shape)
    p.restore()


def paint_under(p: QPainter, kind: str, shape: QPainterPath, body_path: QPainterPath, body: QRectF,
                now: float, seed: float, fs: float):
    pack, look = _look(kind)
    if not look:
        return
    col = look["colors"]
    g = look["glow"]
    if g["color"]:
        s = g["strength"] * ((0.75 + 0.25 * math.sin(now * g["pulse"] + seed * 6.283)) if g["pulse"] else 1.0)
        _soft_glow(p, shape, _c(g["color"]), s)
    if col["box"]:
        p.fillPath(body_path, _c(col["box"], 0.9))
    if look["texture"]:
        w, h = natural_size(pack, look["texture"])
        sc = 1.0 if max(w, h) >= 16 else 16.0 / max(w, h)
        tpm = pixmap(pack, look["texture"], 0.0, w * sc, h * sc, 1.0)
        if tpm:
            p.save()
            p.setClipPath(body_path)
            p.setOpacity(p.opacity() * look["texture_opacity"])
            p.fillRect(body, QBrush(tpm))
            p.restore()
    if col["border"]:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(col["border"], 0.95), 1.6))
        p.drawPath(shape)


def paint_over(p: QPainter, kind: str, strip: QRectF, body: QRectF, now: float, seed: float, rtl: bool,
               fs: float, laugh: str = ""):
    pack, look = _look(kind)
    if not look:
        return
    t = now + seed * 10
    for cfg in look["particles"]:                                    # sparks around the message
        per = 2 * (body.width() + body.height())
        for i in range(cfg["count"]):
            sd = (seed * 13.7 + i * 0.6180339) % 1.0
            sp = cfg["speed"][0] + (cfg["speed"][1] - cfg["speed"][0]) * sd
            u = (sd + t * sp / max(1.0, per)) % 1.0
            d = u * per
            if d < body.width():
                px, py = body.left() + d, body.top()
            elif d < body.width() + body.height():
                px, py = body.right(), body.top() + d - body.width()
            elif d < 2 * body.width() + body.height():
                px, py = body.right() - (d - body.width() - body.height()), body.bottom()
            else:
                px, py = body.left(), body.bottom() - (d - 2 * body.width() - body.height())
            size = cfg["size"][0] + (cfg["size"][1] - cfg["size"][0]) * ((sd * 3.3) % 1.0)
            tw = 0.5 + 0.5 * math.sin(t * 4 + i * 1.7)
            if cfg["image"]:
                draw_at(p, pixmap(pack, cfg["image"], t, size, size), px, py, rot=t * cfg["spin"] + i * 40,
                        opacity=cfg["opacity"] * tw)
            else:
                _emoji(p, cfg["emoji"], px, py, size, t * cfg["spin"], cfg["opacity"] * tw)
    ch = look["character"]
    if not ch:
        return
    aw, ah = art_size(pack, ch["art"])
    face_right = ch["face"] == "right"
    if ch["path"] == "orbit":                                        # a small character flying around the message
        size = fs * 1.9 * ch["size"]
        a = t * ch["speed"] / max(40.0, (body.width() + body.height()) / 2)
        rx, ry = body.width() / 2 + size * 0.2, body.height() / 2 + size * 0.35
        cx, cy = body.center().x() + rx * math.cos(a), body.center().y() + ry * math.sin(a)
        left = math.sin(a) > 0
        hgt = size
        mirror = left == face_right
    else:
        hgt = min(strip.height(), fs * 4.2 * ch["size"]) * 0.95
        wid = hgt * aw / max(1.0, ah)
        cx = strip.center().x()
        base = strip.bottom() - 1
        left = rtl
        if ch["path"] == "walk":                                    # paces back and forth in its corner area
            span = max(0.0, strip.width() - wid)
            period = 2 * span / max(5.0, ch["speed"]) if span > 1 else 1.0
            k = (t % period) / period
            tri = k * 2 if k < 0.5 else 2 - k * 2
            cx = strip.left() + wid / 2 + span * tri
            left = k >= 0.5
        elif ch["path"] == "bounce":
            base -= abs(math.sin(t * ch["speed"] / 12.0)) * hgt * 0.18
        elif ch["path"] == "peek":                                  # pops up every few seconds, then hides again
            per = 5.0
            k = (t % per) / per
            show = 0.0 if k < 0.55 else (min(1.0, (k - 0.55) / 0.1) if k < 0.85 else max(0.0, 1 - (k - 0.85) / 0.1))
            p.save()
            p.setClipRect(QRectF(strip.left() - 20, -1000, strip.width() + 40, base + 1000))
            base += hgt * (1 - show)
        cy = base - hgt / 2
        if ch["path"] == "walk":
            mirror = left == face_right                     # turn round at each end
        else:                                               # stand / bounce / peek: face the message text
            want_right = rtl if ch["flip_rtl"] else False
            mirror = face_right != want_right
    dx, dy, rot, sc, o = motion_at(ch["motion"], t, seed, ch["loop"])
    draw_at(p, pixmap(pack, ch["art"], t, hgt * aw / max(1.0, ah), hgt), cx + dx, cy + dy, mirror=mirror,
            rot=rot, scale=sc, opacity=o)
    if ch["path"] == "peek":
        p.restore()
    lines = _lines(look)
    if lines:                                                       # a speech bubble now and then
        every = look["say"]["every"]
        k = (t % every) / every
        if k < 0.42:
            txt = lines[int(t // every) % len(lines)]
            f = _say_font(fs)
            fm = QFontMetricsF(f)
            bw, bh = fm.horizontalAdvance(txt) + 14, fm.height() + 6
            bx = (cx + hgt * 0.35) if rtl else (cx - hgt * 0.35 - bw)
            by = cy - hgt / 2 - bh * 0.4
            a = min(1.0, k / 0.05, (0.42 - k) / 0.06)
            r = QRectF(bx, by, bw, bh)
            path = QPainterPath()
            path.addRoundedRect(r, bh / 2, bh / 2)
            p.save()
            p.setOpacity(p.opacity() * max(0.0, a))
            p.fillPath(path, QColor(255, 255, 255, 235))
            p.setPen(QPen(QColor(20, 20, 30, 200), 1.2))
            p.drawPath(path)
            p.setFont(f)
            p.setPen(QColor("#1a1d2b"))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), txt)
            p.restore()
