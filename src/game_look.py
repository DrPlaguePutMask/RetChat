"""The chat games' box (poll / raffle) in the chat theme's look – "Follow the chat theme" in the Games tab (on by default).

Built from what every theme already has, so each theme (colour, effect, game, streamer and downloaded packs) gets its
own game box without extra data:

* the card: the theme's event card (theme_look.event_spec) – background, border, corner shape, font, capitals;
* a texture: the pack's box texture, or the theme's own message / game tile, tinted so text stays readable;
* colours: the theme's bar colours (bar_look) for the accent and the poll options; the donation colour for the winner.

``spec(style)`` is for the app (games_ui.GamePanel), ``css(style)`` for the OBS page (obs_games.py).
"""

from __future__ import annotations

from typing import Optional

from PyQt6.QtGui import QColor, QImage

import bar_look
import packs
import theme_look as tl

POLL = "#7c5cff"
RAFFLE = "#f5b942"
WIN = "#ffd23f"
OPTIONS = ("#7c5cff", "#22c3ee", "#22c55e", "#f97316", "#ec4899", "#eab308")


def _vivid(c: str) -> bool:
    """Colourful and bright enough to be an accent (the border grey of a plain theme isn't)."""
    import pack_render as pr
    q = pr._c(c)
    return q.isValid() and q.hsvSaturation() >= 60 and q.value() >= 110


def _hue(c: str, deg: int) -> str:
    import pack_render as pr
    q = pr._c(c)
    h, s, v, _a = q.getHsv()
    out = QColor()
    out.setHsv(((h if h >= 0 else 0) + deg) % 360, max(s, 120), max(v, 170))
    return out.name()


def readable(c: str, box: str) -> str:
    """*c*, made darker or lighter until it reads as text on *box* (a yellow title on a yellow card would vanish)."""
    import pack_render as pr
    b = pr._c(box[:7]).lightness()
    q = pr._c(c[:7])
    if abs(q.lightness() - b) >= 95:
        return q.name()
    target = "#000000" if b > 128 else "#ffffff"
    for k in (0.25, 0.4, 0.55, 0.7, 0.85):
        m = bar_look._mix(q.name(), target, k)
        if abs(pr._c(m).lightness() - b) >= 95:
            return m
    return target


def colours(style) -> dict:
    """The accents: poll, raffle, winner, and six option colours – all from the theme."""
    ev = tl.event_spec(style)
    pal = [c[:7] for c in bar_look.theme_palette(style) if isinstance(c, str) and c.startswith("#")]
    pal += [c[:7] for c in (style.color_user, ev.get("name") if ev.get("name") != "kind" else "", style.border_color)
            if isinstance(c, str) and c.startswith("#")]
    import pack_render as pr
    bx = pr._c(ev["box"][:7])

    def far(c):                                 # an option bar the same colour as the card would vanish
        q = pr._c(c)
        return abs(q.red() - bx.red()) + abs(q.green() - bx.green()) + abs(q.blue() - bx.blue()) > 140
    vivid = []
    for c in pal:
        if _vivid(c) and far(c) and c.lower() not in [v.lower() for v in vivid]:
            vivid.append(c)
    if not vivid:
        vivid = [POLL]
    poll = vivid[0]

    def hue_gap(a, b):
        ha, hb = pr._c(a).hsvHue(), pr._c(b).hsvHue()
        d = abs((ha if ha >= 0 else 0) - (hb if hb >= 0 else 0)) % 360
        return min(d, 360 - d)
    # the raffle's accent must look different from the poll's (a plain theme's two blues don't)
    raffle = next((c for c in vivid[1:] if hue_gap(c, poll) >= 45), None) or _hue(poll, 150)
    opts = list(vivid)
    k = 1
    while len(opts) < 6 and k < 12:             # fill up with the accent's neighbours on the colour wheel
        c = _hue(poll, 60 * k)
        if far(c) or k >= 6:
            opts.append(c)
        k += 1
    win = tl.kind_color(ev, "donate", WIN)
    win = win if _vivid(win) else WIN
    box = ev["box"]
    # used as text (titles, "Type !join", "Winner"): keep them readable on the card
    return {"poll": readable(poll, box), "raffle": readable(raffle, box), "win": readable(win, box),
            "options": opts[:6]}


def _texture(style, ev: dict) -> Optional[QImage]:
    fx = getattr(style, "theme_fx", "none") or "none"
    if packs.is_pack_fx(fx):
        th = packs.theme_of_fx(fx) or {}
        pk = packs.pack_of_fx(fx) or {}
        name = ev.get("texture") or (th.get("textures") or {}).get("box")
        return bar_look.pack_image(pk.get("id") or "", name) if name else None
    import theme_tex
    img = theme_tex.image(style)
    if img is None:
        import game_themes as gt
        pm = gt.tile(fx, "body")
        img = pm.toImage() if pm is not None else None
    return img


def spec(style) -> dict:
    """Everything the app needs to draw the game box in the theme's look."""
    ev = tl.event_spec(style)
    out = dict(colours(style))
    import pack_render as pr
    box = ev["box"]
    text = ev.get("text") or style.color_text
    img = _texture(style, ev)
    out.update(ev=ev, box=box, box2=ev.get("box2") or box, border=ev["border"],
               border_width=float(ev.get("border_width", 1.2)), text=text,
               muted=bar_look._mix(text[:7], box[:7], 0.38), font=ev.get("font") or "", caps=bool(ev.get("caps")),
               tex=bar_look.tinted(img, bar_look.ink_on(bar_look._hex(pr._c(box), 1.0)[:7])) if img is not None else None,
               tex_opacity=0.35, pattern=ev.get("pattern", "none"), pattern_color=ev.get("pattern_color", "#ffffff14"))
    # a theme's own touches for its game box: theme_look.GAMES[key] (built-in themes) or a pack's theme.games
    fx = getattr(style, "theme_fx", "none") or "none"
    over = ((packs.theme_of_fx(fx) or {}).get("games") if packs.is_pack_fx(fx) else
            getattr(tl, "GAMES", {}).get(tl.key_of(style))) or {}
    for k in ("poll", "raffle", "win", "box", "box2", "border", "text", "muted", "pattern", "pattern_color"):
        if isinstance(over.get(k), str) and over[k]:
            out[k] = over[k]
    if isinstance(over.get("options"), list) and over["options"]:
        out["options"] = [c for c in over["options"] if isinstance(c, str)][:6] or out["options"]
    if isinstance(over.get("texture_opacity"), (int, float)):
        out["tex_opacity"] = max(0.0, min(1.0, float(over["texture_opacity"])))
    if isinstance(over.get("border_width"), (int, float)):
        out["border_width"] = max(0.0, min(6.0, float(over["border_width"])))
    img2 = None                                           # a texture made for this theme's game box
    if packs.is_pack_fx(fx) and over.get("texture"):
        img2 = bar_look.pack_image((packs.pack_of_fx(fx) or {}).get("id") or "", over["texture"])
    else:
        import theme_tex
        fn = getattr(theme_tex, "gamebox_image", None)    # theme_tex.gamebox_image(style) -> QImage | None
        img2 = fn(style) if fn else None
    if img2 is not None and not img2.isNull():
        out["tex"] = img2 if over.get("tint") is False else bar_look.tinted(
            img2, bar_look.ink_on(bar_look._hex(pr._c(out["box"]), 1.0)[:7]))
    for k in ("poll", "raffle", "win"):                   # whatever the source, keep titles readable on the card
        out[k] = readable(out[k], out["box"])
    return out


def css(style) -> dict:
    """CSS variables + corner class for the OBS page's game box (same look as the app)."""
    s = spec(style)
    import theme_tex
    rg = tl._rgba
    tex = theme_tex.data_uri(s["tex"]) if s.get("tex") is not None else ""
    layers = []
    pc = "" if tex else tl.pattern_css(s["pattern"], s["pattern_color"])
    if pc:
        layers.append(pc)
    layers.append(f"linear-gradient(180deg,{rg(s['box'])},{rg(s['box2'])})")
    return {"vars": {"--gbg": ",".join(layers), "--gbd": rg(s["border"]), "--gbw": f"{s['border_width']:.1f}px",
                     "--gtx": rg(s["text"]), "--gmu": rg(s["muted"]), "--gac": s["poll"], "--gac2": s["raffle"],
                     "--gwin": s["win"], "--grad": f"{float(s['ev'].get('radius', 12)):.0f}px",
                     "--gfont": f"'{s['font']}',var(--font)" if s["font"] else "var(--font)",
                     "--gtex": tex or "none", "--gtexo": f"{s['tex_opacity']:.2f}"},
            "options": s["options"], "corners": s["ev"].get("corners", "round"), "caps": s["caps"],
            "light": QColor(s["box"][:7]).lightness() > 150}
