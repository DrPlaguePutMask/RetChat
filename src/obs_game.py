"""Game themes on the OBS page: CSS textures, backgrounds and the big effects (JavaScript).

Same looks as in the app (game_themes.py), redone with CSS gradients and small SVG pictures that
are generated here – original drawings, no game artwork.  ``GAME_CSS`` and ``GAME_JS`` are
pasted into the OBS page.
"""

from __future__ import annotations

import math
import random


def _uri(svg: str) -> str:
    # quoted CSS url(): only % # and the quote need escaping (keeps the page small)
    return "url(\"data:image/svg+xml," + svg.replace("%", "%25").replace("#", "%23").replace('"', "'") + "\")"


def _svg(w, h, body, extra="") -> str:
    return f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}' {extra}>{body}</svg>"


def _f(v):
    return f"{v:.1f}"


def _pent(cx, cy, r, rot):
    return " ".join(f"{_f(cx + r * math.cos(rot + i * 2 * math.pi / 5 - math.pi / 2))},"
                    f"{_f(cy + r * math.sin(rot + i * 2 * math.pi / 5 - math.pi / 2))}" for i in range(5))


# ── sprites ──
def ball_svg() -> str:
    cx = cy = 50
    r = 46
    pr = r * 0.33
    outer = [(cx + r * .84 * math.cos(a), cy + r * .84 * math.sin(a), a)
             for a in (i * 2 * math.pi / 5 - math.pi / 2 + math.pi / 5 for i in range(5))]
    seams = []
    for i in range(5):
        a = i * 2 * math.pi / 5 - math.pi / 2
        mx, my = cx + r * .62 * math.cos(a), cy + r * .62 * math.sin(a)
        seams.append(f"<line x1='{_f(cx + pr * math.cos(a))}' y1='{_f(cy + pr * math.sin(a))}' x2='{_f(mx)}' y2='{_f(my)}'/>")
        for ox, oy, _ in (outer[i - 1], outer[i]):
            seams.append(f"<line x1='{_f(mx)}' y1='{_f(my)}' x2='{_f(ox)}' y2='{_f(oy)}'/>")
        seams.append(f"<line x1='{_f(mx)}' y1='{_f(my)}' x2='{_f(cx + r * 1.1 * math.cos(a))}' y2='{_f(cy + r * 1.1 * math.sin(a))}'/>")
    pents = "".join(f"<polygon points='{_pent(ox, oy, pr * .8, a + math.pi / 2)}'/>" for ox, oy, a in outer)
    return _svg(100, 100,
                "<defs><radialGradient id='g' cx='.35' cy='.3' r='.8'><stop offset='0' stop-color='#fff'/>"
                "<stop offset='.55' stop-color='#eceff1'/><stop offset='1' stop-color='#9aa3aa'/></radialGradient>"
                f"<clipPath id='c'><circle cx='50' cy='50' r='{r}'/></clipPath></defs>"
                f"<circle cx='50' cy='50' r='{r}' fill='url(#g)'/>"
                f"<g clip-path='url(#c)'><g stroke='#3c4046' stroke-width='2.8'>{''.join(seams)}</g>"
                f"<g fill='#16181c'><polygon points='{_pent(cx, cy, pr, 0)}'/>{pents}</g></g>"
                f"<circle cx='50' cy='50' r='{r}' fill='none' stroke='#14161a' stroke-width='2.4'/>")


def crate_svg() -> str:
    return _svg(60, 48,
                "<defs><linearGradient id='w' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='#a8793e'/>"
                "<stop offset='1' stop-color='#6e4a22'/></linearGradient></defs>"
                "<rect width='60' height='48' fill='url(#w)'/>"
                "<g stroke='#321e0a' stroke-opacity='.45' stroke-width='1'><line x1='0' y1='12' x2='60' y2='12'/>"
                "<line x1='0' y1='24' x2='60' y2='24'/><line x1='0' y1='36' x2='60' y2='36'/></g>"
                "<g fill='none' stroke='#4a3015' stroke-width='6'><rect x='3' y='3' width='54' height='42'/>"
                "<line x1='6' y1='6' x2='54' y2='42'/></g>")


def chute_svg() -> str:
    stripes = "".join(f"<rect x='{i * 20}' y='0' width='20.5' height='44' fill='{'#e04a2f' if i % 2 == 0 else '#f3ede0'}'/>"
                      for i in range(5))
    lines = "".join(f"<line x1='{i * 25}' y1='40' x2='50' y2='96'/>" for i in range(5))
    return _svg(100, 100,
                "<defs><clipPath id='k'><path d='M0 40 C0 -4 100 -4 100 40 Q90 30 80 40 Q70 30 60 40 Q50 30 40 40 "
                "Q30 30 20 40 Q10 30 0 40Z'/></clipPath></defs>"
                f"<g stroke='#e6e1d2' stroke-opacity='.75' stroke-width='1.2'>{lines}</g>"
                f"<g clip-path='url(#k)'>{stripes}</g>"
                "<path d='M0 40 C0 -4 100 -4 100 40 Q90 30 80 40 Q70 30 60 40 Q50 30 40 40 Q30 30 20 40 Q10 30 0 40Z' "
                "fill='none' stroke='#28140a' stroke-width='1.5'/>")


def pan_svg() -> str:
    return _svg(100, 40, "<defs><radialGradient id='p' cx='.4' cy='.35' r='.7'><stop offset='0' stop-color='#7b8088'/>"
                         "<stop offset='1' stop-color='#2b2e33'/></radialGradient></defs>"
                         "<rect x='0' y='16' width='44' height='8' rx='3' fill='#5a3a22' stroke='#141416'/>"
                         "<circle cx='70' cy='20' r='19' fill='url(#p)' stroke='#141416' stroke-width='1.2'/>"
                         "<circle cx='70' cy='20' r='15.5' fill='none' stroke='#c8cdd4' stroke-opacity='.6' stroke-width='1.4'/>")


def plane_svg() -> str:
    return _svg(40, 30, "<g fill='#e8dcb4'><rect x='4' y='13' width='32' height='4' rx='2'/>"
                        "<polygon points='18,14 24,14 19,1 15,1'/><polygon points='18,16 24,16 19,29 15,29'/>"
                        "<polygon points='4,14 8,14 6,8 3,8'/><polygon points='4,16 8,16 6,22 3,22'/></g>")


# ── texture tiles ──
def _grass(w, h, n, seed, light, dark, amin, amax):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        x, y, ln, a = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(2, 5), rng.uniform(-.45, .45)
        c = light if rng.random() < .5 else dark
        out.append(f"<line x1='{_f(x)}' y1='{_f(y)}' x2='{_f(x + math.sin(a) * ln)}' y2='{_f(y - math.cos(a) * ln)}' "
                   f"stroke='{c}' stroke-opacity='{rng.uniform(amin, amax):.2f}'/>")
    return _svg(w, h, "<g stroke-linecap='round'>" + "".join(out) + "</g>")


def _shards(w, h, n, seed, red, amin, amax):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        cx, cy, s, a0 = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(16, 54), rng.uniform(0, 6.28)
        pts = " ".join(f"{_f(cx + math.cos(a0 + i * 2.1 + rng.uniform(-.45, .45)) * s * rng.uniform(.45, 1))},"
                       f"{_f(cy + math.sin(a0 + i * 2.1 + rng.uniform(-.45, .45)) * s * rng.uniform(.45, 1))}"
                       for i in range(3))
        c = red if rng.random() < .35 else "#ece8e1"
        out.append(f"<polygon points='{pts}' fill='{c}' fill-opacity='{rng.uniform(amin, amax):.3f}'/>")
    return _svg(w, h, "".join(out))


def _specks(w, h, n, seed, cols, amin, amax, rmax=1.4):
    rng = random.Random(seed)
    return _svg(w, h, "".join(
        f"<circle cx='{_f(rng.uniform(0, w))}' cy='{_f(rng.uniform(0, h))}' r='{rng.uniform(.4, rmax):.2f}' "
        f"fill='{rng.choice(cols)}' fill-opacity='{rng.uniform(amin, amax):.2f}'/>" for _ in range(n)))


def _camo(w, h, n, seed, amin, amax, scale=1.0):
    rng = random.Random(seed)
    cols = ("#6b7a3a", "#a8996a", "#3b2f1e", "#16180f")
    out = []
    for i in range(n):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        op = rng.uniform(amin, amax)
        ells = "".join(f"<ellipse cx='{_f(cx + rng.uniform(-16, 16) * scale)}' cy='{_f(cy + rng.uniform(-10, 10) * scale)}' "
                       f"rx='{_f(rng.uniform(8, 24) * scale)}' ry='{_f(rng.uniform(6, 15) * scale)}'/>"
                       for _ in range(rng.randint(3, 5)))
        near = 40 * scale                          # wrap blobs at the edges so the tile repeats without seams
        for dx in [0] + ([w] if cx < near else []) + ([-w] if cx > w - near else []):
            for dy in [0] + ([h] if cy < near else []) + ([-h] if cy > h - near else []):
                out.append(f"<g fill='{cols[i % 4]}' fill-opacity='{op:.2f}' transform='translate({dx} {dy})'>{ells}</g>")
    return _svg(w, h, "".join(out))


def _cracks(w, h, n, seed, op):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        x, y, a = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0, 6.28)
        pts = [f"{_f(x)},{_f(y)}"]
        for _ in range(rng.randint(5, 12)):
            a += rng.uniform(-.8, .8)
            x, y = x + math.cos(a) * rng.uniform(3, 9), y + math.sin(a) * rng.uniform(3, 9)
            pts.append(f"{_f(x)},{_f(y)}")
        out.append(f"<polyline points='{' '.join(pts)}' fill='none' stroke='#000' stroke-opacity='{op}' stroke-width='1.1'/>")
    return out


def _stone(w, h, seed):
    s = _specks(w, h, 170, seed, ("#ffe1b4", "#000000", "#000000"), .05, .2, 1.8)
    return s.replace("</svg>", "".join(_cracks(w, h, 4, seed + 1, .22)) + "</svg>")


def _sunset() -> str:
    """Sunset over the sea with palms, for the GTA-style chat background (slices to fit)."""
    sun_cut = "".join(f"<rect x='0' y='{_f(196 + i * 9)}' width='200' height='{_f(2 + i * 1.4)}' fill='#000'/>" for i in range(5))
    return _svg(200, 300,
                "<defs><linearGradient id='s' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#1e0a3c' stop-opacity='0'/>"
                "<stop offset='.55' stop-color='#8c2896' stop-opacity='.25'/><stop offset='1' stop-color='#ff785a' stop-opacity='.45'/></linearGradient>"
                "<linearGradient id='u' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#ffc85a'/><stop offset='1' stop-color='#ff5096'/></linearGradient>"
                "<linearGradient id='o' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#ff5fa2' stop-opacity='.25'/>"
                "<stop offset='1' stop-color='#140a32' stop-opacity='.15'/></linearGradient>"
                f"<mask id='m'><rect width='200' height='300' fill='#fff'/>{sun_cut}<rect y='222' width='200' height='80' fill='#000'/></mask></defs>"
                "<rect width='200' height='222' fill='url(#s)'/>"
                "<circle cx='100' cy='205' r='46' fill='url(#u)' fill-opacity='.5' mask='url(#m)'/>"
                "<rect y='222' width='200' height='78' fill='url(#o)'/>"
                "<line x1='0' y1='222' x2='200' y2='222' stroke='#2de2e6' stroke-opacity='.3'/>"
                "<g fill='#080314' fill-opacity='.6'>"
                "<path d='M12 300 Q16 250 30 205 L33 205 Q22 250 18 300Z'/>"
                "<path d='M31 205 Q10 196 -4 214 Q14 202 31 207Z M31 205 Q16 186 2 188 Q20 192 31 207Z "
                "M31 205 Q38 184 54 182 Q42 192 32 207Z M31 205 Q52 196 64 210 Q48 202 32 207Z M31 205 Q30 188 34 176 Q34 192 33 207Z'/>"
                "<path d='M186 300 Q182 260 170 228 L167 228 Q178 260 180 300Z'/>"
                "<path d='M168 228 Q188 220 200 236 Q186 226 168 230Z M168 228 Q182 212 196 212 Q180 218 168 230Z "
                "M168 228 Q160 210 146 208 Q158 218 167 230Z M168 228 Q148 220 138 234 Q152 226 167 230Z'/></g>",
                "preserveAspectRatio='xMidYMax slice'")


BALL, CRATE, CHUTE, PLANE = (_uri(f()) for f in (ball_svg, crate_svg, chute_svg, plane_svg))


def _pixel_tile(seed, cols, chance, w=32, h=32, px=2):
    rng = random.Random(seed)
    out = []
    for yy in range(0, h, px):
        for xx in range(0, w, px):
            if rng.random() < chance:
                c, o = rng.choice(cols)
                out.append(f"<rect x='{xx}' y='{yy}' width='{px}' height='{px}' fill='{c}' fill-opacity='{o}'/>")
    return _svg(w, h, "".join(out), "shape-rendering='crispEdges'")


def _mc_land() -> str:
    """Blocky landscape for the chat background (slices to fit, anchored to the bottom)."""
    rng = random.Random(5)
    B, W, H = 16, 480, 480
    out = []
    cols = W // B
    base = H // B - 4
    y_ = base
    for ci in range(cols):
        y_ = max(base - 4, min(base + 1, y_ + rng.choice((-1, 0, 0, 0, 1))))
        x0 = ci * B
        top = y_ * B
        out.append(f"<rect x='{x0}' y='{top}' width='{B}' height='{3 * B}' fill='#6a4528' fill-opacity='.8'/>"
                   f"<rect x='{x0}' y='{top + 3 * B}' width='{B}' height='{H}' fill='#6e6e6e' fill-opacity='.8'/>"
                   f"<rect x='{x0}' y='{top}' width='{B}' height='{H}' fill='url(#n)'/>")
        out.append(f"<rect x='{x0}' y='{y_ * B}' width='{B}' height='5' fill='#5fa83a'/>")
        for k in range(0, B, 2):
            if rng.random() < 0.45:
                out.append(f"<rect x='{x0 + k}' y='{y_ * B + 5}' width='2' height='{rng.choice((2, 4))}' fill='#4f9230'/>")
        if rng.random() < 0.12 and 1 < ci < cols - 2:
            out.append(f"<rect x='{x0 + 5}' y='{(y_ - 3) * B}' width='6' height='{3 * B}' fill='#664a2a'/>")
            out.append(f"<rect x='{x0 - B}' y='{(y_ - 5) * B}' width='{3 * B}' height='{2 * B}' fill='#3a7828'/>")
            out.append(f"<rect x='{x0}' y='{(y_ - 6) * B}' width='{B}' height='{B}' fill='#3a7828'/>")
    out.append("<rect x='400' y='30' width='34' height='34' fill='#fff496' fill-opacity='.7'/>"
               "<rect x='406' y='36' width='22' height='22' fill='#ffffdc' fill-opacity='.8'/>")
    nz = random.Random(9)
    dots = "".join(f"<rect x='{nz.randrange(0, B, 2)}' y='{nz.randrange(0, B, 2)}' width='2' height='2'/>" for _ in range(6))
    pat = (f"<defs><pattern id='n' width='{B}' height='{B}' patternUnits='userSpaceOnUse'>"
           f"<g fill='#000' fill-opacity='.25'>{dots}</g><rect y='{B - 1}' width='{B}' height='1' fill='#000' fill-opacity='.15'/>"
           "</pattern></defs>")
    return _svg(W, H, pat + "".join(out), "preserveAspectRatio='xMidYMax slice' shape-rendering='crispEdges'")


def _mc_clouds() -> str:
    return _svg(600, 120, "<g fill='#fff' fill-opacity='.55'><rect x='20' y='30' width='96' height='12'/>"
                          "<rect x='36' y='22' width='64' height='8'/><rect x='260' y='70' width='128' height='12'/>"
                          "<rect x='276' y='62' width='80' height='8'/><rect x='470' y='16' width='80' height='12'/></g>",
                "shape-rendering='crispEdges'")


T_MCSTONE = _uri(_pixel_tile(61, (("#fff", .09), ("#fff", .14), ("#000", .16), ("#000", .25)), .55))
T_MCDIRT = _uri(_pixel_tile(67, (("#ffdcaa", .12), ("#3c1e0a", .28), ("#281405", .4), ("#966e46", .2)), .6))
T_MCDRIP = _uri(_svg(32, 10, "".join(
    f"<rect x='{x}' y='4' width='2' height='{random.Random(x).choice((0, 2, 2, 4, 6))}' fill='#4f9230'/>" for x in range(0, 32, 2))
    + "<rect width='32' height='4' fill='#5fa83a'/>", "shape-rendering='crispEdges'"))
BG_MCLAND = _uri(_mc_land())
BG_MCCLOUDS = _uri(_mc_clouds())

T_GRASS = _uri(_grass(44, 44, 230, 11, "#c8ffb0", "#06300c", .1, .25))
T_GRASS_BODY = _uri(_grass(44, 44, 80, 7, "#ffffff", "#000000", .03, .08))
T_SHARDS = _uri(_shards(120, 120, 10, 23, "#ff4655", .025, .07))
T_DUST = _uri(_specks(160, 48, 55, 31, ("#d9c39a",), .06, .14, 1.2))
T_CAMO = _uri(_camo(150, 150, 16, 41, .09, .15))
T_STONE = _uri(_stone(96, 96, 53))
BG_SHARDS = _uri(_shards(260, 260, 9, 61, "#ff4655", .03, .08))
BG_DUST = _uri(_specks(240, 240, 260, 71, ("#d9c39a", "#d9c39a", "#000000"), .03, .1, 1.6))
BG_CAMO = _uri(_camo(420, 420, 14, 81, .04, .08, 3.0))
BG_STONE = _uri(_stone(240, 240, 91))
BG_SUNSET = _uri(_sunset())
PITCH_TOP = _uri(_svg(100, 40, "<path d='M0 0V40H100V0M30 0V15H70V0' fill='none' stroke='#fff' stroke-opacity='.2' "
                              "stroke-width='2' vector-effect='non-scaling-stroke'/>", "preserveAspectRatio='none'"))
PITCH_BOT = _uri(_svg(100, 40, "<path d='M0 40V0H100V40M30 40V25H70V40' fill='none' stroke='#fff' stroke-opacity='.2' "
                              "stroke-width='2' vector-effect='non-scaling-stroke'/>", "preserveAspectRatio='none'"))

NAME_CSS = {
    "football": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.04em",
    "valorant": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.08em;font-weight:600",
    "cs": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.07em",
    "fortnite": "font-weight:900",
    "pubg": "font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.06em",
    "dota": "font-family:Georgia,var(--font);font-variant:small-caps;letter-spacing:.04em",
    "gta": "font-weight:900;font-style:italic",
    "minecraft": "font-family:Consolas,var(--font);font-weight:700",
}
GLOW = {"football": "rgba(93,255,122,.35)", "valorant": "var(--bc)", "cs": "color-mix(in srgb,var(--user) 45%,transparent)",
        "fortnite": "var(--bc)", "pubg": "color-mix(in srgb,var(--user) 30%,transparent)", "dota": "rgba(255,90,31,.6)",
        "gta": "var(--bc)", "minecraft": "rgba(0,0,0,.55)"}

STAR = "polygon(50% 0,61% 35%,98% 35%,68% 57%,79% 91%,50% 70%,21% 91%,32% 57%,2% 35%,39% 35%)"

_css = []
A = _css.append
_VARS = {"tgrass": T_GRASS, "tgrassb": T_GRASS_BODY, "tshards": T_SHARDS, "tdust": T_DUST, "tcamo": T_CAMO,
         "tstone": T_STONE, "bgshards": BG_SHARDS, "bgdust": BG_DUST, "bgcamo": BG_CAMO, "bgstone": BG_STONE,
         "bgsunset": BG_SUNSET, "mcstone": T_MCSTONE, "mcdirt": T_MCDIRT, "mcdrip": T_MCDRIP, "mcland": BG_MCLAND,
         "mcclouds": BG_MCCLOUDS, "pitcht": PITCH_TOP, "pitchb": PITCH_BOT, "gchute": CHUTE, "gcrate": CRATE, "gplane": PLANE}
A(":root{" + ";".join(f"--{k}:{v}" for k, v in _VARS.items()) + "}")
M = '.msg:not(.trig):not([class*=" fx-"])'
for fx, g in GLOW.items():
    A(f"body.tfx-{fx} {M}{{filter:drop-shadow(0 0 3px {g}) drop-shadow(0 0 8px {g})}}")
    A(f"body.tfx-{fx} .name{{{NAME_CSS[fx]}}}")
A("body.tfx-valorant .msg:not(.trig):not([class*=\" fx-\"]){filter:drop-shadow(0 0 2px var(--bc)) drop-shadow(0 0 6px var(--bc))}")
# chat-area background layers (opacity follows "Chat area opacity")
A('body[class*="tfx-"].gbg #chat{position:relative;isolation:isolate}')
A('body.gbg #chat::before,body.gbg #chat::after{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;'
  'opacity:var(--bga,0);border-radius:10px}')
# the moving layer (storm, plane, clouds, embers, smoke, sweeps, the streamer runners) is an animation, not background:
# it follows "Animation opacity"; Football's ::after is a still vignette, so it stays with the background
A('body.gbg #chat::after{opacity:var(--fxa,.8)}')
A('body.gbg.tfx-football #chat::after{opacity:var(--bga,0)}')
A(f"""
/* Football: grass name tab, mowing stripes, white chalk line, corner arc; the pitch behind */
body.tfx-football{{--bw:2px}}
body.tfx-football.bubbles .msg .head{{background-image:var(--tgrass),repeating-linear-gradient(90deg,rgba(255,255,255,.12) 0 22px,rgba(0,0,0,.07) 22px 44px)}}
body.tfx-football.bubbles .msg .box{{background-image:radial-gradient(circle at calc(100% - 3px) calc(100% - 3px),transparent 8.5px,rgba(255,255,255,.5) 9px,rgba(255,255,255,.5) 10.2px,transparent 10.8px),var(--tgrassb),repeating-linear-gradient(90deg,rgba(255,255,255,.05) 0 22px,transparent 22px 44px)}}
body.tfx-football.bubbles .msg[dir=rtl] .box{{background-image:radial-gradient(circle at 3px calc(100% - 3px),transparent 8.5px,rgba(255,255,255,.5) 9px,rgba(255,255,255,.5) 10.2px,transparent 10.8px),var(--tgrassb),repeating-linear-gradient(90deg,rgba(255,255,255,.05) 0 22px,transparent 22px 44px)}}
body.tfx-football #chat::before{{inset:8px;border:2px solid rgba(255,255,255,.18);border-radius:0;background:
  radial-gradient(circle closest-side at 50% 50%,transparent calc(34% - 1px),rgba(255,255,255,.18) 34%,rgba(255,255,255,.18) calc(34% + 1.5px),transparent calc(34% + 2.5px)),
  radial-gradient(circle at 50% 50%,rgba(255,255,255,.25) 0 3px,transparent 3.5px),
  linear-gradient(transparent calc(50% - 1px),rgba(255,255,255,.18) calc(50% - 1px),rgba(255,255,255,.18) calc(50% + 1px),transparent calc(50% + 1px)),
  var(--pitcht) no-repeat 50% 0/58% min(15%,100px),var(--pitchb) no-repeat 50% 100%/58% min(15%,100px),
  repeating-linear-gradient(0deg,rgba(255,255,255,.04) 0 34px,transparent 34px 68px)}}
body.tfx-football #chat::after{{background:radial-gradient(ellipse at 50% 50%,rgba(255,255,230,.06),transparent 60%,rgba(0,0,0,.35))}}
/* Valorant style: cut corners, shards, red bar */
body.tfx-valorant.bubbles .msg .head{{border-radius:0;border-inline-start:3px solid var(--user);padding-inline-end:18px;
  clip-path:polygon(0 0,calc(100% - 9px) 0,100% 9px,100% 100%,0 100%);background-image:repeating-linear-gradient(45deg,rgba(236,232,225,.06) 0 1px,transparent 1px 6px)}}
body.tfx-valorant.bubbles .msg[dir=rtl] .head{{clip-path:polygon(9px 0,100% 0,100% 100%,0 100%,0 9px)}}
body.tfx-valorant.bubbles .msg .box{{border-radius:0;clip-path:polygon(0 0,100% 0,100% calc(100% - 12px),calc(100% - 12px) 100%,0 100%);
  background-image:linear-gradient(135deg,transparent calc(100% - 17px),#ece8e1 calc(100% - 17px),#ece8e1 calc(100% - 15px),transparent calc(100% - 15px)),var(--tshards)}}
body.tfx-valorant.bubbles .msg[dir=rtl] .box{{clip-path:polygon(0 0,100% 0,100% 100%,12px 100%,0 calc(100% - 12px));
  background-image:linear-gradient(-135deg,transparent calc(100% - 17px),#ece8e1 calc(100% - 17px),#ece8e1 calc(100% - 15px),transparent calc(100% - 15px)),var(--tshards)}}
body.tfx-valorant #chat::before{{background:linear-gradient(135deg,rgba(62,230,193,.10) 0 38px,transparent 38px),
  linear-gradient(-45deg,color-mix(in srgb,var(--user) 12%,transparent) 0 64px,transparent 64px),var(--bgshards)}}
body.tfx-valorant #chat::after{{background:linear-gradient(110deg,transparent 40%,color-mix(in srgb,var(--user) 10%,transparent) 50%,transparent 60%) no-repeat;
  background-size:300% 100%;animation:gvsweep 6s linear infinite}}
@keyframes gvsweep{{0%{{background-position:150% 0}}17%,100%{{background-position:-50% 0}}}}
/* Counter-Strike style: chamfers, brushed steel, hazard stripes */
body.tfx-cs.bubbles .msg .head{{border-radius:0;padding-inline-end:26px;clip-path:polygon(5px 0,calc(100% - 5px) 0,100% 5px,100% 100%,0 100%,0 5px);
  background-image:repeating-linear-gradient(-45deg,#111 0 4px,var(--user) 4px 8px),repeating-linear-gradient(45deg,rgba(0,0,0,.1) 0 1px,transparent 1px 8px);
  background-size:14px 100%,auto;background-position:right top,0 0;background-repeat:no-repeat,repeat}}
body.tfx-cs.bubbles .msg[dir=rtl] .head{{background-position:left top,0 0}}
body.tfx-cs.bubbles .msg .box{{border-radius:0;clip-path:polygon(0 0,calc(100% - 5px) 0,100% 5px,100% calc(100% - 5px),calc(100% - 5px) 100%,5px 100%,0 calc(100% - 5px));
  background-image:radial-gradient(circle at 6px calc(100% - 6px),#c8cabb 0 1.4px,#3a3c34 1.9px,transparent 2.4px),
  radial-gradient(circle at calc(100% - 6px) calc(100% - 6px),#c8cabb 0 1.4px,#3a3c34 1.9px,transparent 2.4px),var(--tdust),
  repeating-linear-gradient(0deg,rgba(255,255,255,.025) 0 1px,rgba(0,0,0,.05) 1px 2px,transparent 2px 4px)}}
body.tfx-cs.bubbles .msg[dir=rtl] .box{{clip-path:polygon(5px 0,100% 0,100% calc(100% - 5px),calc(100% - 5px) 100%,5px 100%,0 calc(100% - 5px),0 5px)}}
body.tfx-cs #chat::before{{background:linear-gradient(0deg,rgba(160,120,60,.14),transparent 45%),
  repeating-linear-gradient(90deg,transparent 0 119px,rgba(0,0,0,.16) 119px 120px),repeating-linear-gradient(0deg,transparent 0 139px,rgba(0,0,0,.16) 139px 140px),var(--bgdust)}}
body.tfx-cs #chat::after{{background:radial-gradient(circle at 20% 80%,rgba(170,170,160,.10),transparent 30%),radial-gradient(circle at 75% 60%,rgba(170,170,160,.08),transparent 28%),
  radial-gradient(circle at 50% 100%,rgba(170,170,160,.10),transparent 35%);background-size:200% 200%;animation:gsmoke 30s ease-in-out infinite alternate}}
@keyframes gsmoke{{from{{background-position:0 0}}to{{background-position:100% 60%}}}}
/* Fortnite style: cartoon double outline, glossy tab, building grid, storm swirl */
body.tfx-fortnite{{--bw:2.5px}}
body.tfx-fortnite.bubbles .msg .head{{background-image:linear-gradient(180deg,rgba(255,255,255,.28),transparent 50%,rgba(0,0,0,.25));box-shadow:0 0 0 2px #0b0630}}
body.tfx-fortnite.bubbles .msg .box{{border-radius:max(var(--radius),10px);border-top-left-radius:0;box-shadow:0 0 0 2px #0b0630;
  background-image:linear-gradient(180deg,rgba(255,255,255,.10),transparent 45%),linear-gradient(rgba(159,210,255,.12) 1px,transparent 1px),
  linear-gradient(90deg,rgba(159,210,255,.12) 1px,transparent 1px);background-size:auto,28px 28px,28px 28px}}
body.tfx-fortnite.bubbles .msg[dir=rtl] .box{{border-top-left-radius:max(var(--radius),10px);border-top-right-radius:0}}
body.tfx-fortnite #chat::before{{background:radial-gradient(circle at 50% 55%,transparent 30%,color-mix(in srgb,var(--bc) 25%,transparent)),
  linear-gradient(rgba(159,210,255,.06) 1px,transparent 1px) 0 0/36px 36px,linear-gradient(90deg,rgba(159,210,255,.06) 1px,transparent 1px) 0 0/36px 36px}}
body.tfx-fortnite #chat::after{{inset:-60%;border-radius:0;animation:gspin 26s linear infinite;
  background:repeating-conic-gradient(from 0deg at 50% 50%,color-mix(in srgb,var(--bc) 9%,transparent) 0 22deg,transparent 22deg 45deg)}}
@keyframes gspin{{to{{transform:rotate(360deg)}}}}
/* PUBG style: camo, crate-wood name tab, stitching, map grid, a plane now and then */
body.tfx-pubg.bubbles .msg .head{{border-radius:4px 4px 0 0;background-image:radial-gradient(circle at 5px 5px,#d6c8a0 0 1.1px,transparent 1.5px),
  radial-gradient(circle at calc(100% - 5px) 5px,#d6c8a0 0 1.1px,transparent 1.5px),repeating-linear-gradient(90deg,transparent 0 94px,rgba(20,10,2,.4) 94px 96px),
  repeating-linear-gradient(0deg,rgba(30,18,6,.18) 0 1px,transparent 1px 4px),repeating-linear-gradient(0deg,transparent 0 15px,rgba(20,10,2,.3) 15px 16px);
  box-shadow:inset 0 0 0 1.5px rgba(28,16,4,.6)}}
body.tfx-pubg.bubbles .msg .box{{border-radius:min(var(--radius),5px);border-top-left-radius:0;background-image:var(--tcamo);outline:1px dashed color-mix(in srgb,var(--bc) 35%,transparent);outline-offset:-5px}}
body.tfx-pubg.bubbles .msg[dir=rtl] .box{{border-top-left-radius:min(var(--radius),5px);border-top-right-radius:0}}
body.tfx-pubg #chat::before{{background:linear-gradient(rgba(232,220,180,.07) 1px,transparent 1px) 0 0/64px 64px,
  linear-gradient(90deg,rgba(232,220,180,.07) 1px,transparent 1px) 0 0/64px 64px,var(--bgcamo)}}
body.tfx-pubg #chat::after{{background:var(--gplane) no-repeat;background-size:30px;animation:gplane 18s linear infinite}}
@keyframes gplane{{0%{{background-position:-12% 8%}}40%,100%{{background-position:112% 22%}}}}
/* Dota 2 style: dark stone, crimson leather tab, bronze rim, gold studs, rune ring + embers */
body.tfx-dota.bubbles .msg .head{{border-radius:min(var(--radius),6px) min(var(--radius),6px) 0 0;box-shadow:0 0 0 2px rgba(16,9,4,.85);
  background-image:linear-gradient(180deg,rgba(255,210,150,.16),transparent 50%,rgba(0,0,0,.2))}}
body.tfx-dota.bubbles .msg .box{{border-radius:min(var(--radius),6px);border-top-left-radius:0;box-shadow:0 0 0 2px rgba(16,9,4,.85);
  background-image:radial-gradient(circle at 4px calc(100% - 4px),var(--user) 0 2px,transparent 2.6px),
  radial-gradient(circle at calc(100% - 4px) calc(100% - 4px),var(--user) 0 2px,transparent 2.6px),var(--tstone)}}
body.tfx-dota.bubbles .msg[dir=rtl] .box{{border-top-left-radius:min(var(--radius),6px);border-top-right-radius:0}}
body.tfx-dota #chat::before{{background:radial-gradient(ellipse at 50% 50%,transparent 50%,rgba(0,0,0,.45)),
  radial-gradient(circle closest-side at 50% 72%,transparent 86%,color-mix(in srgb,var(--user) 14%,transparent) 88%,transparent 90%,transparent 96%,color-mix(in srgb,var(--user) 12%,transparent) 97%,transparent 99%),var(--bgstone)}}
body.tfx-dota #chat::after{{background:radial-gradient(circle at 12% 30%,rgba(255,120,40,.8) 0 1.6px,transparent 2.2px),radial-gradient(circle at 37% 70%,rgba(255,170,80,.7) 0 1.3px,transparent 2px),
  radial-gradient(circle at 63% 15%,rgba(255,90,31,.8) 0 1.8px,transparent 2.4px),radial-gradient(circle at 85% 55%,rgba(255,200,120,.6) 0 1.2px,transparent 1.8px),
  radial-gradient(circle at 50% 90%,rgba(255,120,40,.7) 0 1.5px,transparent 2.1px);background-size:100% 240px;animation:gember 9s linear infinite}}
@keyframes gember{{to{{background-position:0 -240px}}}}
/* GTA 6 style: neon sunset, scanlines, pink + teal double line */
body.tfx-gta.bubbles .msg .head{{background-image:linear-gradient(90deg,#ffb347,#ff5fa2,#8a5cff),repeating-linear-gradient(45deg,rgba(255,255,255,.05) 0 1px,transparent 1px 10px);
  background-size:100% 3px,auto;background-repeat:no-repeat,repeat;box-shadow:1.5px 1.5px 0 rgba(45,226,230,.6)}}
body.tfx-gta.bubbles .msg .box{{box-shadow:1.5px 1.5px 0 rgba(45,226,230,.6);background-image:linear-gradient(0deg,rgba(255,95,162,.18),transparent 70%),
  repeating-linear-gradient(0deg,rgba(255,255,255,.05) 0 1px,transparent 1px 2px,rgba(0,0,0,.09) 2px 3px,transparent 3px 4px)}}
body.tfx-gta #chat::before{{background:var(--bgsunset) no-repeat 50% 100%/cover}}
body.tfx-gta #chat::after{{top:74%;background:repeating-linear-gradient(90deg,transparent 0 30px,rgba(255,190,220,.35) 30px 42px,transparent 42px 75px) 0 30%/100% 1px no-repeat,
  repeating-linear-gradient(90deg,transparent 0 50px,rgba(255,190,220,.25) 50px 58px,transparent 58px 110px) 0 65%/100% 1px no-repeat;animation:gglint 7s linear infinite}}
@keyframes gglint{{to{{background-position:220px 30%,-180px 65%}}}}
/* Minecraft style: dirt name tab with dripping grass, stone box, square pixel edges, blocky landscape */
body.tfx-minecraft{{--bw:2px}}
body.tfx-minecraft.bubbles .msg .head{{border-radius:0;background-image:var(--mcdrip),var(--mcdirt);background-repeat:repeat-x,repeat;
  background-position:0 0,0 0;padding-top:5px;image-rendering:pixelated}}
body.tfx-minecraft.bubbles .msg .box{{border-radius:0;background-image:var(--mcstone);image-rendering:pixelated;
  box-shadow:inset 2px 2px 0 rgba(255,255,255,.22),inset -2px -2px 0 rgba(0,0,0,.35)}}
body.tfx-minecraft #chat::before{{background:var(--mcland) no-repeat 50% 100%/cover,
  linear-gradient(180deg,rgba(63,111,192,.5),rgba(169,200,255,.45) 62%,transparent 62%);border-radius:0}}
body.tfx-minecraft #chat::after{{bottom:auto;height:40%;background:var(--mcclouds) repeat-x 0 0/600px 120px;animation:gmcloud 60s linear infinite}}
@keyframes gmcloud{{to{{background-position:600px 0}}}}
.gbit.sq{{height:var(--s)}}
/* compact layout: textured strip + accent bar */
body[class*="tfx-"].gbg:not(.bubbles) .msg{{background:color-mix(in srgb,var(--bubble) 55%,transparent);border-inline-start:3px solid var(--bc)}}
/* big game effects */
.gball{{position:absolute;left:0;top:0;width:36px;height:36px}}
.gnet{{position:absolute;width:190px;height:190px;background:repeating-linear-gradient(0deg,rgba(255,255,255,.75) 0 1px,transparent 1px 13px),
  repeating-linear-gradient(90deg,rgba(255,255,255,.75) 0 1px,transparent 1px 13px);-webkit-mask:radial-gradient(circle,#000 25%,transparent 68%);
  mask:radial-gradient(circle,#000 25%,transparent 68%);animation:gnet .8s ease-out forwards}}
@keyframes gnet{{0%{{transform:translate(-50%,-50%) scale(.6);opacity:.9}}30%{{transform:translate(-50%,-50%) scale(1.25)}}100%{{transform:translate(-50%,-50%) scale(1);opacity:0}}}}
.ggoal{{position:absolute;left:50%;font:italic 900 min(17vw,70px) 'Segoe UI',sans-serif;color:#fff;-webkit-text-stroke:4px #0b3d12;paint-order:stroke fill;
  text-shadow:0 0 18px rgba(74,222,128,.75);white-space:nowrap;animation:ggoal 1.65s ease-out forwards}}
@keyframes ggoal{{0%{{transform:translate(-50%,-50%) scale(.3);opacity:0}}14%{{opacity:1;transform:translate(-50%,-50%) scale(1.18)}}
  28%{{transform:translate(-50%,-50%) scale(1)}}75%{{opacity:1}}100%{{opacity:0;transform:translate(-50%,-50%) scale(1)}}}}
.gbit{{position:absolute;width:var(--s);height:calc(var(--s)/2);background:var(--c);animation:gbit var(--d) cubic-bezier(.2,.6,.6,1) forwards}}
.gbit.tri{{height:var(--s);clip-path:polygon(50% 0,100% 100%,0 100%)}} .gbit.star{{height:var(--s);clip-path:{STAR}}} .gbit.dot{{height:var(--s);border-radius:50%}}
@keyframes gbit{{to{{transform:translate(var(--dx),var(--dy)) rotate(var(--r));opacity:0}}}}
.vblade{{position:absolute;width:160vmax;height:10px;background:linear-gradient(90deg,transparent,#ece8e1 35%,#ece8e1 65%,transparent);
  box-shadow:0 0 16px var(--user);animation:vblade .75s ease-out forwards}}
@keyframes vblade{{0%{{transform:translate(-50%,-50%) rotate(var(--a)) scale(0,1)}}20%{{transform:translate(-50%,-50%) rotate(var(--a)) scale(1,1)}}
  100%{{transform:translate(-50%,-50%) rotate(var(--a)) scale(1,0)}}}}
.vring{{position:absolute;border:3px solid var(--user);animation:vring .6s ease-out forwards}}
@keyframes vring{{from{{width:14px;height:14px;transform:translate(-50%,-50%) rotate(45deg);opacity:1}}to{{width:170px;height:170px;transform:translate(-50%,-50%) rotate(45deg);opacity:0}}}}
.csflash{{position:absolute;inset:0;background:radial-gradient(circle at var(--x) var(--y),#fff6d0,#fff 30%);animation:csflash 1.6s ease-in forwards}}
@keyframes csflash{{0%{{opacity:0}}4%,17%{{opacity:.93}}100%{{opacity:0}}}}
.cspuff{{position:absolute;width:var(--s);height:var(--s);border-radius:50%;background:radial-gradient(circle,rgba(200,200,192,.65),rgba(200,200,192,.35) 60%,transparent 70%);
  animation:cspuff 2.4s ease-out forwards;animation-delay:var(--dl)}}
@keyframes cspuff{{0%{{transform:translate(-50%,-50%) scale(.15);opacity:0}}10%{{opacity:1}}100%{{transform:translate(calc(-50% + var(--dx)),calc(-50% + var(--dy))) scale(1);opacity:0}}}}
.fstorm{{position:absolute;border-radius:50%;border:6px solid color-mix(in srgb,var(--bc) 55%,#fff);
  box-shadow:0 0 0 250vmax color-mix(in srgb,var(--bc) 26%,transparent),0 0 24px var(--bc),inset 0 0 24px var(--bc);animation:fstorm .95s cubic-bezier(.3,.6,.4,1) forwards}}
@keyframes fstorm{{0%{{width:300vmax;height:300vmax;transform:translate(-50%,-50%)}}74%{{width:120px;height:120px;opacity:1;transform:translate(-50%,-50%)}}
  100%{{width:120px;height:120px;opacity:0;transform:translate(-50%,-50%)}}}}
.pdrop{{position:absolute;left:0;top:0;width:60px;height:110px}}
.pdrop .pc{{position:absolute;left:0;top:0;width:60px;height:60px;background:var(--gchute) 0 0/100% 100%}}
.pdrop .pk{{position:absolute;left:13px;top:57px;width:34px;height:27px;background:var(--gcrate) 0 0/100% 100%}}
.ppuff{{position:absolute;width:var(--s);height:var(--s);border-radius:50%;background:radial-gradient(circle,rgba(232,64,42,.85),rgba(232,64,42,.4) 45%,transparent 70%);
  animation:ppuff 1.3s ease-out forwards;animation-delay:var(--dl);opacity:0}}
@keyframes ppuff{{0%{{transform:translate(-50%,-50%) scale(.4);opacity:.9}}100%{{transform:translate(calc(-50% + var(--dx)),calc(-50% + var(--dy))) scale(1.6);opacity:0}}}}
.pdust{{position:absolute;border:3px solid rgba(216,199,154,.6);border-radius:50%;animation:pdust .5s ease-out forwards}}
@keyframes pdust{{from{{width:40px;height:12px;transform:translate(-50%,-50%);opacity:1}}to{{width:180px;height:54px;transform:translate(-50%,-50%);opacity:0}}}}
.dpillar{{position:absolute;top:0;width:52px;background:linear-gradient(90deg,transparent,color-mix(in srgb,var(--user) 55%,#fff),transparent);
  transform:translateX(-50%);animation:dpillar .6s ease-out forwards}}
@keyframes dpillar{{0%{{opacity:0}}40%{{opacity:.75}}100%{{opacity:0}}}}
.drune{{position:absolute;width:190px;height:190px;animation:drune 1.7s ease-out forwards}}
.drune svg{{width:100%;height:100%;animation:dspin 1.7s linear forwards}}
@keyframes drune{{0%{{transform:translate(-50%,-50%) scale(.3,.165);opacity:1}}26%{{transform:translate(-50%,-50%) scale(1,.55)}}70%{{opacity:1}}
  100%{{transform:translate(-50%,-50%) scale(1,.55);opacity:0}}}}
@keyframes dspin{{to{{transform:rotate(150deg)}}}}
.glight{{position:absolute;top:0;bottom:0;width:50%;animation:glight .32s steps(1) 4,gfade 1.3s ease-out forwards}}
.glight.l{{left:0;--c1:rgba(255,40,60,.5);--c2:rgba(40,110,255,.5)}} .glight.r{{right:0;--c1:rgba(40,110,255,.5);--c2:rgba(255,40,60,.5)}}
@keyframes glight{{0%{{background:radial-gradient(farthest-corner at 50% 0,var(--c1),transparent 75%)}}50%{{background:radial-gradient(farthest-corner at 50% 0,var(--c2),transparent 75%)}}}}
@keyframes gfade{{to{{opacity:0}}}}
.gstars{{position:absolute;left:50%;transform:translate(-50%,-50%);display:flex;gap:calc(var(--st)*1.3);animation:gfade .4s ease-in 1.5s forwards}}
.gstars i{{position:relative;width:var(--st);height:var(--st);clip-path:{STAR};background:rgba(20,20,24,.55)}}
.gstars i::after{{content:"";position:absolute;inset:0;background:#fff;clip-path:{STAR};transform:scale(0);animation:gpop .45s cubic-bezier(.3,1.8,.5,1) forwards;animation-delay:var(--dl)}}
@keyframes gpop{{to{{transform:scale(1)}}}}
.vdash b{{position:absolute;left:0;top:10px;width:220px;height:4px;background:linear-gradient(90deg,transparent,var(--c))}}
.vdash i{{position:absolute;top:0;width:18px;height:24px;background:var(--c);clip-path:polygon(0 0,40% 0,100% 50%,40% 100%,0 100%,60% 50%)}}
.vdash i:nth-of-type(1){{left:238px}} .vdash i:nth-of-type(2){{left:220px;opacity:.7}} .vdash i:nth-of-type(3){{left:202px;opacity:.4}}
""")
GAME_CSS = "\n".join(_css)

_RUNE = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='-100 -100 200 200'><g fill='none' stroke='COL'>"
         "<circle r='92' stroke-width='7' stroke-opacity='.25'/><circle r='92' stroke-width='2.4'/><circle r='72' stroke-width='2'/>"
         f"<polygon points='{_pent(0, 0, 70, 0)}' stroke-width='1.8'/>"
         "<polyline points='" + " ".join(f"{_f(70 * math.cos(i * 4 * math.pi / 5 - math.pi / 2))},"
                                        f"{_f(70 * math.sin(i * 4 * math.pi / 5 - math.pi / 2))}" for i in range(6)) +
         "' stroke-width='1.6'/>" +
         "".join(f"<line x1='{_f(76 * math.cos(i * math.pi / 8))}' y1='{_f(76 * math.sin(i * math.pi / 8))}' "
                 f"x2='{_f(88 * math.cos(i * math.pi / 8 + .1))}' y2='{_f(88 * math.sin(i * math.pi / 8 + .1))}' stroke-width='1.6'/>"
                 for i in range(16)) + "</g></svg>")

GAME_JS = r"""
if(!GAMEFX.includes('minecraft'))GAMEFX.push('minecraft');
const GBALL=__BALL__;
const GDRAWN={football:GBALL};
const GRUNE=__RUNE__;
const GPAN=__PAN__;
function gbits(L,add,x,y,n,o){for(let i=0;i<n;i++){const d=document.createElement('div');d.className='gbit'+(o.cls?' '+o.cls:'');
  const a=Math.random()*6.283,sp=o.min+Math.random()*(o.max-o.min);const s=o.s0+Math.random()*o.s1;
  d.style.left=(x-s/2)+'px';d.style.top=(y-s/2)+'px';d.style.setProperty('--s',s+'px');
  d.style.setProperty('--c',o.cols[Math.floor(Math.random()*o.cols.length)]);
  d.style.setProperty('--dx',(Math.cos(a)*sp)+'px');d.style.setProperty('--dy',(Math.sin(a)*sp+(o.fall||0))+'px');
  d.style.setProperty('--r',(Math.random()*900-450)+'deg');d.style.setProperty('--d',(o.d0+Math.random()*o.d1)+'s');add(d,(o.d0+o.d1)*1000+100)}}
// theme-specific hits (no generic rings): spray line, speed lines, comic starburst, cracks, pixel pluses,
// sparkle, rising runes, a storm wall – the same as the app (game_themes.py)
function gxEl(add,css,ms){const d=document.createElement('div');d.style.cssText='position:absolute;pointer-events:none;'+css;add(d,ms);return d}
function gxSpray(add,x,y){for(let i=0;i<22;i++){const u=i/21,d=gxEl(add,`left:${x-90+180*u-2.6}px;top:${y+30+Math.sin(u*Math.PI)*8-1.6}px;width:5.2px;height:3.2px;border-radius:50%;background:#fff;opacity:0`,1600+u*450);
  d.animate([{opacity:0},{opacity:.85,offset:.05},{opacity:.85,offset:.6},{opacity:0}],{duration:1500,delay:u*450,fill:'both'})}}
function gxLines(add,x,y,c,n,reach,ms){n=n||18;reach=reach||260;ms=ms||500;for(let i=0;i<n;i++){const a=i/n*360+(i%3)*10;
  const d=gxEl(add,`left:${x}px;top:${y}px;width:${reach}px;height:2.4px;transform-origin:0 50%;background:linear-gradient(90deg,transparent 15%,${c});opacity:0`,ms+60);
  d.animate([{transform:`rotate(${a}deg) translateX(20px) scaleX(.1)`,opacity:.9},{transform:`rotate(${a}deg) translateX(40px) scaleX(1)`,opacity:0}],{duration:ms,fill:'both'})}}
function gxStarburst(add,x,y,c){const pts=[];for(let i=0;i<24;i++){const a=i/24*2*Math.PI,r=i%2?.55+.08*((i*7)%3):1;
    pts.push(`${(50+Math.cos(a)*50*r).toFixed(1)}% ${(50+Math.sin(a)*40*r).toFixed(1)}%`)}
  const o=gxEl(add,`left:${x-49}px;top:${y-49}px;width:98px;height:98px;background:#1a1206;clip-path:polygon(${pts.join(',')})`,650);
  const d=gxEl(add,`left:${x-46}px;top:${y-46}px;width:92px;height:92px;background:${c};clip-path:polygon(${pts.join(',')})`,650);
  for(const e of [o,d])e.animate([{transform:'scale(.4)',opacity:.9},{transform:'scale(1.2)',opacity:.85,offset:.45},{transform:'scale(1.2)',opacity:0}],{duration:550,fill:'both'})}
function gxCracks(add,x,y,c){for(let i=0;i<9;i++){const a=i/9*360+Math.random()*20,ln=60+Math.random()*50;
  const d=gxEl(add,`left:${x}px;top:${y}px;width:${ln}px;height:2px;transform-origin:0 50%;background:${c};box-shadow:0 0 6px ${c};opacity:0`,950);
  d.animate([{transform:`rotate(${a}deg) scaleX(0)`,opacity:1},{transform:`rotate(${a}deg) scaleX(1)`,opacity:1,offset:.35},{transform:`rotate(${a}deg) scaleX(1)`,opacity:0}],{duration:900,fill:'both'})}}
function gxPlus(add,x,y,c){for(let i=0;i<9;i++){const px=x-60+120*i/8;
  const d=gxEl(add,`left:${px-4.5}px;top:${y-14}px;width:9px;height:9px;background:linear-gradient(${c},${c}) center/9px 3px no-repeat,linear-gradient(${c},${c}) center/3px 9px no-repeat;opacity:0`,950);
  d.animate([{transform:'translateY(0)',opacity:1},{transform:`translateY(-${60+(i%3)*10}px)`,opacity:0}],{duration:900,fill:'both'})}}
function gxSparkle(add,x,y,c){const d=gxEl(add,`left:${x-60}px;top:${y-60}px;width:120px;height:120px;background:${c};clip-path:polygon(50% 0,56% 44%,100% 50%,56% 56%,50% 100%,44% 56%,0 50%,44% 44%)`,850);
  d.animate([{transform:'scale(.3) rotate(0)',opacity:.95},{transform:'scale(1.2) rotate(60deg)',opacity:0}],{duration:800,fill:'both'})}
function gxRunes(add,x,y,c){const R='ᚠᚢᚦᚨᚱᚲᛃᛇᛉᛟ';for(let i=0;i<7;i++){
  const d=gxEl(add,`left:${x-70+140*i/6-6}px;top:${y-24}px;font:18px 'Segoe UI Symbol';color:${c};text-shadow:0 0 6px ${c};opacity:0`,1650+i*80);
  d.textContent=R[(i*3)%R.length];
  d.animate([{transform:'translateY(0)',opacity:0},{transform:'translateY(-30px)',opacity:1,offset:.35},{transform:'translateY(-90px)',opacity:0}],{duration:1500,delay:i*80,fill:'both'})}}
function gxStormWall(add,c){const W=innerWidth,H=innerHeight,left=Math.random()<.5;
  const d=gxEl(add,`top:0;left:0;width:70px;height:${H}px;background:linear-gradient(${left?90:270}deg,transparent,color-mix(in srgb,${c} 60%,transparent));opacity:0`,1000);
  d.animate([{transform:`translateX(${left?-70:W}px)`,opacity:1},{transform:`translateX(${left?W:-70}px)`,opacity:1,offset:.95},{opacity:0}],{duration:900,easing:'ease-out',fill:'both'})}
function gameBurst(b,x,y,L,add,flash,user,bc){
  const W=innerWidth,H=innerHeight;const div=(c)=>{const d=document.createElement('div');d.className=c;return d};
  const at=(d,px,py)=>{d.style.left=px+'px';d.style.top=py+'px';return d};
  const VARS={football:['goal','redcard','volley'],valorant:['slash','wall','dash'],cs:['flash','smoke','spray'],
    fortnite:['storm','build','rays'],pubg:['airdrop','bombard','pan'],dota:['rune','meteor','arcane'],gta:['stars','cash','speed'],minecraft:['tnt','blockbreak','xp']};
  const vs=VARS[b.fx]||[''];const v=vs.includes(b.v)?b.v:vs[Math.floor(Math.random()*vs.length)];
  if(gameExtra(v,b,x,y,add,flash,user,bc))return;
  if(b.fx==='football'){const ball=document.createElement('img');ball.src=GBALL;ball.className='gball';
    const sx=Math.random()<.5?-40:W+40,sy=H+40,cx=(sx+x)/2,cy=Math.min(y,H)-H*.45-40,kf=[];
    for(let i=0;i<=12;i++){const u=i/12,bx=(1-u)**2*sx+2*(1-u)*u*cx+u*u*x,by=(1-u)**2*sy+2*(1-u)*u*cy+u*u*y;
      kf.push({transform:`translate(${bx-18}px,${by-18}px) rotate(${u*400}deg) scale(${1-u*.35})`})}
    ball.animate(kf,{duration:420,fill:'forwards'});ball.animate([{opacity:1},{opacity:0}],{duration:300,delay:450,fill:'forwards'});add(ball,900);
    setTimeout(()=>{flash('rgba(255,255,255,.28)',400);add(at(div('gnet'),x,y),900);
      gbits(L,add,x,y,44,{min:90,max:300,s0:4,s1:5,cols:['#ffffff','#4ade80'],fall:140,d0:1,d1:.6});
      const g=div('ggoal');g.textContent=b.label||'GOAL!';g.style.top=(y>H*.4?Math.max(50,y-70):y+70)+'px';add(g,1750)},420)}
  else if(b.fx==='valorant'){flash(`color-mix(in srgb,${user} 30%,transparent)`,300);const ang=18+Math.random()*16;
    for(const a of [ang,-ang]){const bl=at(div('vblade'),x,y);bl.style.setProperty('--a',a+'deg');add(bl,800)}
    gbits(L,add,x,y,18,{cls:'tri',min:160,max:420,s0:6,s1:10,cols:[user,'#ece8e1','#3ee6c1'],d0:.6,d1:.5})}
  else if(b.fx==='cs'){if(v==='flash'){const f=div('csflash');f.style.setProperty('--x',x+'px');f.style.setProperty('--y',y+'px');add(f,1700)}
    else for(let i=0;i<14;i++){const p=at(div('cspuff'),x,y);const a=Math.random()*6.283,d=20+Math.random()*80;const s=110+Math.random()*110;
      p.style.setProperty('--s',s+'px');p.style.setProperty('--dx',Math.cos(a)*d+'px');p.style.setProperty('--dy',(Math.sin(a)*d*.7-40)+'px');
      p.style.setProperty('--dl',(Math.random()*.4)+'s');add(p,2900)}}
  else if(b.fx==='fortnite'){gxStormWall(add,bc);
    setTimeout(()=>{flash(`radial-gradient(circle at ${x}px ${y}px,rgba(255,255,255,.7),transparent 25%)`,300);
      gbits(L,add,x,y,16,{cls:'star',min:140,max:380,s0:12,s1:14,cols:['#ffe23d','#3df2ff','#ff5ad7','#ffffff'],fall:40,d0:.7,d1:.3})},700)}
  else if(b.fx==='pubg'){const d=div('pdrop');d.innerHTML='<div class="pc"></div><div class="pk"></div>';
    const ox=x-30,oy=y-84,sw=Math.random()*6;
    const kf=[];for(let i=0;i<=10;i++){const u=i/10,e=1-Math.pow(1-u,3);kf.push({transform:`translate(${ox+14*Math.sin(sw+u*5)*(1-u)}px,${-130+(oy+130)*e}px)`})}
    d.animate(kf,{duration:1150,fill:'forwards'});add(d,2400);
    setTimeout(()=>{d.querySelector('.pc').animate([{opacity:1,transform:'none'},{opacity:0,transform:'translate(30px,12px) rotate(25deg)'}],{duration:500,fill:'forwards'});
      add(at(div('pdust'),x,y+12),550);
      for(let i=0;i<16;i++){const p=at(div('ppuff'),x+(Math.random()-.5)*28,y-8);const s=40+Math.random()*36;p.style.setProperty('--s',s+'px');
        p.style.setProperty('--dx',(10+Math.random()*30)+'px');p.style.setProperty('--dy',(-60-Math.random()*90)+'px');
        p.style.setProperty('--dl',(Math.random()*.9)+'s');add(p,2400)}
      d.animate([{opacity:1},{opacity:0}],{duration:400,delay:850,fill:'forwards'})},1150)}
  else if(b.fx==='dota'){const pl=div('dpillar');pl.style.left=x+'px';pl.style.height=y+'px';add(pl,650);
    gxRunes(add,x,y,user);
    flash(`radial-gradient(circle at ${x}px ${y}px,color-mix(in srgb,${user} 50%,#fff),transparent 22%)`,350);
    gbits(L,add,x,y,30,{cls:'dot',min:70,max:240,s0:3,s1:3,cols:['#ffe7a8','#ff5a1f',user],fall:-80,d0:.9,d1:.7})}
  else if(b.fx==='gta'){add(div('glight l'),1350);add(div('glight r'),1350);
    const s=div('gstars');const st=Math.max(20,Math.min(36,W/12));s.style.setProperty('--st',st+'px');
    s.style.top=(y>80?Math.max(30,y-46):y+46)+'px';
    for(let i=0;i<5;i++){const e=document.createElement('i');e.style.setProperty('--dl',(0.12+i*0.12)+'s');s.append(e)}add(s,1950)}
}
"""
GAME_JS += r"""
function gameExtra(v,b,x,y,add,flash,user,bc){
  const W=innerWidth,H=innerHeight,R=Math.random;
  const el=(css,html)=>{const d=document.createElement('div');d.style.cssText='position:absolute;left:0;top:0;pointer-events:none;'+css;
    if(html)d.innerHTML=html;return d};
  const go=(d,kf,o,ms)=>{d.animate(kf,Object.assign({fill:'both'},o));add(d,ms);return d};
  const T=(px,py,extra)=>`translate(${px}px,${py}px) ${extra||''}`;
  const ring=(c,delay,rmax,w,dur)=>go(el(`width:20px;height:20px;border-radius:50%;border:${w||3}px solid ${c};box-sizing:border-box`),
    [{transform:T(x-10,y-10,'scale(1)'),opacity:1},{transform:T(x-10,y-10,`scale(${rmax/10})`),opacity:0}],
    {duration:dur||600,delay:delay||0,easing:'ease-out'},(dur||600)+(delay||0)+100);
  const later=(ms,f)=>setTimeout(f,ms);
  const block=(kind,s)=>el(`width:${s}px;height:${s}px;box-sizing:border-box;border:1px solid rgba(0,0,0,.8);image-rendering:pixelated;`+
    (kind==='tnt'?`background:linear-gradient(transparent 32%,#f2f2f2 32% 68%,transparent 68%),repeating-linear-gradient(90deg,#d4321e 0 ${s/8}px,#b0281a ${s/8}px ${s/4}px);`+
      `font:bold ${Math.round(s*.26)}px Consolas,monospace;color:#111;display:flex;align-items:center;justify-content:center`
     :`background:linear-gradient(#5fa83a 0 25%,transparent 25%),var(--mcdirt),#86603a;background-size:auto,${s}px ${s}px,auto`),kind==='tnt'?'TNT':'');
  if(v==='tnt'){const b0=go(block('tnt',44),[{transform:T(x-22,y-22,'scale(1)'),filter:'brightness(1)'},{transform:T(x-22,y-22,'scale(1.08)'),filter:'brightness(2.4)',offset:.17},
      {transform:T(x-22,y-22,'scale(1.08)'),filter:'brightness(1)',offset:.34},{transform:T(x-22,y-22,'scale(1.14)'),filter:'brightness(2.4)',offset:.5},
      {transform:T(x-22,y-22,'scale(1.14)'),filter:'brightness(1)',offset:.67},{transform:T(x-22,y-22,'scale(1.2)'),filter:'brightness(2.6)'}],{duration:900},900);
    later(900,()=>{flash('rgba(255,255,255,.55)',250);
      gbits(null,add,x,y,64,{cls:'sq',min:110,max:420,s0:5,s1:7,cols:['#6f6f6f','#9a9a9a','#ff9a2a','#fff1a0','#3a3a3a'],fall:180,d0:.7,d1:.3});
      gbits(null,add,x,y-20,12,{cls:'sq',min:10,max:60,s0:10,s1:10,cols:['rgba(120,120,120,.7)'],fall:-70,d0:.8,d1:.2})});return true}
  if(v==='blockbreak'){const k=go(block('grass',44),[{transform:T(x-22,y-28,'scale(1.25)')},{transform:T(x-22,y-28,'scale(1)'),offset:.2},{transform:T(x-22,y-28,'scale(1)')}],{duration:800},800);
    const cr=el('position:absolute;inset:0;background:'+
      'linear-gradient(45deg,transparent 46%,rgba(0,0,0,.7) 47% 53%,transparent 54%),linear-gradient(-30deg,transparent 46%,rgba(0,0,0,.6) 47% 52%,transparent 53%)');
    cr.style.left='0';cr.style.top='0';k.append(cr);cr.animate([{opacity:0},{opacity:.4,offset:.4},{opacity:.7,offset:.7},{opacity:1}],{duration:800,easing:'steps(4)',fill:'forwards'});
    later(800,()=>gbits(null,add,x,y-6,42,{cls:'sq',min:50,max:180,s0:4,s1:4,cols:['#86603a','#6b4a2a','#5fa83a','#4f9230'],fall:220,d0:.6,d1:.2}));return true}
  if(v==='xp'){for(let i=0;i<18;i++){const a=R()*6.283,r0=50+R()*100,ph=R()*6.28,sz=4+R()*3,kf=[];
      for(let j=0;j<=14;j++){const t=j/14*1.25,u=Math.max(0,(t-.45)/.8),rr=r0*(1-Math.pow(u,1.6));
        kf.push({transform:T(x+Math.cos(a)*rr-sz/2,y+Math.sin(a)*rr*.7-6*Math.sin(t*6+ph)-sz/2),opacity:j===14?0:1})}
      go(el(`width:${sz}px;height:${sz}px;background:linear-gradient(135deg,#f4ff9a 0 45%,#b8f03a 45%);box-shadow:0 0 8px 3px rgba(200,255,90,.6)`),kf,{duration:1250},1300)}
    later(1250,()=>{flash(`radial-gradient(circle at ${x}px ${y}px,rgba(200,255,90,.65),transparent 22%)`,300);gxPlus(add,x,y,'#c8ff5a')});
    return true}
  if(v==='redcard'){flash('rgba(255,40,40,.18)',300);gxSpray(add,x,y);
    const rot=(4+R()*10)*(R()<.5?1:-1),sx=W/2+(x-W/2)*.3-24,ty=Math.max(70,y-80)-33;
    const c=go(el('width:48px;height:66px;border-radius:6px;background:linear-gradient(135deg,#ff4a4a,#c41422);'+
      'border:2px solid rgba(255,255,255,.9);box-shadow:4px 5px 0 rgba(0,0,0,.35);box-sizing:border-box'),
      [{transform:T(sx,H+60,`rotate(${rot*2}deg)`)},{transform:T(sx,ty,`rotate(${rot}deg)`)}],{duration:450,easing:'cubic-bezier(.2,1.5,.4,1)'},1800);
    c.animate([{opacity:1},{opacity:0}],{duration:400,delay:1300,fill:'forwards'});return true}
  if(v==='volley'){const big=Math.min(W,H)*.64/36;const ball=document.createElement('img');ball.src=GBALL;
    ball.style.cssText='position:absolute;left:0;top:0;width:36px;height:36px';
    go(ball,[{transform:T(x-18,y-18,'scale(.45) rotate(0)')},{transform:T(x-18,y-18,`scale(${big}) rotate(560deg)`),offset:.8,opacity:1},
      {transform:T(x-18,y-18,`scale(${big*1.08}) rotate(620deg)`),opacity:0}],{duration:780,easing:'ease-in'},900);
    later(600,()=>{flash('rgba(255,255,255,.35)',250);gxLines(add,x,y,'#fff',18,260,500);
      gbits(null,add,x,y,34,{min:160,max:420,s0:3,s1:4,cols:['#4ade80','#4ade80','#ffffff'],fall:120,d0:.6,d1:.3})});return true}
  if(v==='wall'){const n=5,pw=Math.min(W*.82,360)/n,x0=x-pw*n/2;
    for(let i=0;i<n;i++){const p=go(el(`width:${pw-4}px;height:74px;transform-origin:50% 100%;background:linear-gradient(0deg,rgba(62,230,193,.45),rgba(62,230,193,.1)),`+
      `repeating-linear-gradient(0deg,rgba(255,255,255,.18) 0 1px,transparent 1px 8px);box-shadow:inset 0 0 0 1.6px #9ff3e2;clip-path:polygon(0 100%,calc(100% - 6px) 100%,100% 0,6px 0)`),
      [{transform:T(x0+i*pw,y-50,'scaleY(0)')},{transform:T(x0+i*pw,y-50,'scaleY(1)')}],{duration:300,delay:i*60,easing:'ease-out'},1500);
      p.animate([{opacity:1},{opacity:0}],{duration:400,delay:1000,fill:'forwards'})}
    later(1000,()=>gbits(null,add,x,y-20,22,{cls:'tri',min:80,max:260,s0:5,s1:5,cols:['#3ee6c1','#9ff3e2'],fall:160,d0:.45,d1:.1}));return true}
  if(v==='dash'){const d=R()<.5?1:-1;later(450,()=>flash(`color-mix(in srgb,${user} 25%,transparent)`,200));
    for(let i=0;i<5;i++){const col=R()<.6?user:'#ece8e1',dy=R()*52-26;
      const r=el(`width:260px;height:24px;--c:${col};${d<0?'':''}`,'<b></b><i></i><i></i><i></i>');r.className='vdash';
      const a=d>0?-280:W+20,bq=d>0?W+20:-280;
      go(r,[{transform:T(a,y+dy-12,d<0?'scaleX(-1)':'')},{transform:T(bq,y+dy-12,d<0?'scaleX(-1)':'')}],{duration:550,delay:R()*250,easing:'cubic-bezier(.3,.7,.4,1)'},950)}
    return true}
  if(v==='spray'){const side=R()<.5?0:W;
    for(let i=0;i<9;i++){const dl=i*75,oy=y+R()*80-40,ix=x+R()*140-70,iy=y+R()*44-22,dx=ix-side,dy=iy-oy,len=Math.hypot(dx,dy),ang=Math.atan2(dy,dx)*180/Math.PI;
      go(el(`width:${len}px;height:2px;transform-origin:0 50%;background:linear-gradient(90deg,transparent,#fff5c8)`),
        [{transform:T(side,oy,`rotate(${ang}deg) scaleX(0)`),opacity:1},{transform:T(side,oy,`rotate(${ang}deg) scaleX(1)`),opacity:1,offset:.55},
         {transform:T(side,oy,`rotate(${ang}deg) scaleX(1)`),opacity:0}],{duration:130,delay:dl},dl+200);
      go(el(`width:30px;height:30px;background:#ffd25a;clip-path:${'STARCLIP'}`),[{transform:T(side-15+(side?-14:14),oy-15),opacity:1},{transform:T(side-15+(side?-14:14),oy-15,'scale(.4)'),opacity:0}],
        {duration:90,delay:dl},dl+150);
      const hole=go(el('width:8px;height:8px;border-radius:50%;background:radial-gradient(circle,#0a0a0a 50%,#c8c8be 58%,transparent 72%)'),
        [{transform:T(ix-4,iy-4),opacity:0},{transform:T(ix-4,iy-4),opacity:1}],{duration:10,delay:dl+70},1450);
      hole.animate([{opacity:1},{opacity:0}],{duration:300,delay:1100,fill:'forwards'});
      later(dl+70,()=>gbits(null,add,ix,iy,6,{cls:'dot',min:20,max:50,s0:2,s1:1,cols:['#ffe08a','#fff'],d0:.15,d1:.1}))}
    return true}
  if(v==='build'){const cells=[[-2,-1],[-1,-1],[0,-1],[1,-1],[-2,0],[1,0],[-2,1],[-1,1],[0,1],[1,1]];
    cells.forEach(([cx,cy],i)=>{const t=go(el('width:32px;height:32px;box-sizing:border-box;border:2px solid #9fd2ff;background:'+
      'linear-gradient(45deg,transparent 48%,rgba(159,210,255,.5) 49% 51%,transparent 52%),rgba(58,139,255,.4)'),
      [{transform:T(x+(cx+.5)*34-16,y+cy*34-16,'scale(0)')},{transform:T(x+(cx+.5)*34-16,y+cy*34-16,'scale(1.2)'),offset:.7},
       {transform:T(x+(cx+.5)*34-16,y+cy*34-16,'scale(1)')}],{duration:220,delay:i*45},1150);
      t.animate([{opacity:1},{opacity:0}],{duration:80,delay:1050,fill:'forwards'})});
    later(1050,()=>gbits(null,add,x,y,26,{min:120,max:320,s0:5,s1:5,cols:['#3a8bff','#9fd2ff'],fall:150,d0:.45,d1:.1}));return true}
  if(v==='rays'){go(el(`width:200vmax;height:200vmax;border-radius:50%;background:repeating-conic-gradient(#ffe23d4d 0 12deg,transparent 12deg 25.7deg);`+
      `-webkit-mask:radial-gradient(circle,#000,transparent 60%);mask:radial-gradient(circle,#000,transparent 60%)`),
      [{transform:`translate(${x}px,${y}px) translate(-50%,-50%) scale(.05) rotate(0)`,opacity:1},
       {transform:`translate(${x}px,${y}px) translate(-50%,-50%) scale(1) rotate(40deg)`,opacity:.9,offset:.7},
       {transform:`translate(${x}px,${y}px) translate(-50%,-50%) scale(1) rotate(64deg)`,opacity:0}],{duration:1600,easing:'ease-out'},1700);
    gbits(null,add,x,y,14,{cls:'star',min:140,max:380,s0:12,s1:12,cols:['#ffe23d','#3df2ff','#ff5ad7','#fff'],fall:60,d0:1.1,d1:.4});return true}
  if(v==='bombard'){flash('rgba(255,60,30,.08)',2100);const pts=[[x,y]];for(let i=0;i<4;i++)pts.push([W*(.1+R()*.8),H*(.15+R()*.75)]);
    pts.sort(()=>R()-.5).forEach(([bx,by],i)=>{const dl=i*220+R()*100,s=80+R()*50;
      later(dl,()=>flash('rgba(255,230,180,.22)',130));
      go(el(`width:${s*2}px;height:${s*2}px;border-radius:50%;background:radial-gradient(circle,#fff2b0,#ff7a1a 40%,rgba(74,68,64,.65) 62%,transparent 70%)`),
        [{transform:T(bx-s,by-s,'scale(.25)'),opacity:1,filter:'none'},{transform:T(bx-s,by-s-8,'scale(1)'),opacity:.9,offset:.35},
         {transform:T(bx-s,by-s-24,'scale(1.25)'),opacity:0,filter:'grayscale(1) brightness(.6)'}],{duration:1100,delay:dl,easing:'ease-out'},dl+1200)});
    return true}
  if(v==='pan'){const sd=R()<.5?1:-1,px=x-sd*90,py=y;
    const pan=document.createElement('img');pan.src=GPAN;pan.style.cssText='position:absolute;left:0;top:0;width:128px;height:51px;transform-origin:0 50%';
    const m=sd<0?'scaleX(-1)':'';
    go(pan,[{transform:T(px,py-25,`${m} rotate(-120deg)`)},{transform:T(px,py-25,`${m} rotate(0deg)`),offset:.3},
      {transform:T(px,py-25,`${m} rotate(-12deg)`),offset:.42},{transform:T(px,py-25,`${m} rotate(4deg)`),offset:.6,opacity:1},
      {transform:T(px,py+40,`${m} rotate(50deg)`),opacity:0}],{duration:1100},1200);
    later(320,()=>{flash('rgba(255,255,255,.4)',150);gxStarburst(add,x,y,'#ffe23d');
      for(let i=0;i<5;i++){const s=el(`width:15px;height:15px;background:#ffe23d;clip-path:${'STARCLIP'}`),kf=[];
        for(let j=0;j<=12;j++){const a=i*1.2566+j/12*6.283;kf.push({transform:T(x-7+Math.cos(a)*34,y-37+Math.sin(a)*10,`rotate(${a}rad)`)})}
        go(s,kf,{duration:600,iterations:2},1200);s.animate([{opacity:1},{opacity:0}],{duration:300,delay:850,fill:'forwards'})}});return true}
  if(v==='meteor'){const sd=R()<.5?1:-1,sx=x-sd*(W*.6+60),sy=-80,ang=Math.atan2(y-sy,x-sx)*180/Math.PI;
    go(el('width:0;height:0','<div style="position:absolute;left:-150px;top:-7px;width:150px;height:14px;border-radius:7px;'+
      'background:linear-gradient(90deg,transparent,rgba(255,58,16,.75),#ffe7a8)"></div><div style="position:absolute;left:-10px;top:-10px;width:20px;'+
      'height:20px;border-radius:50%;background:#3a2a22;border:2px solid #ff8a3a;box-shadow:0 0 14px 6px rgba(255,106,32,.8);box-sizing:border-box"></div>'),
      [{transform:T(sx,sy,`rotate(${ang}deg)`)},{transform:T(x,y,`rotate(${ang}deg)`)}],{duration:500,easing:'ease-in'},520);
    later(500,()=>{flash(`radial-gradient(circle at ${x}px ${y}px,rgba(255,210,122,.75),rgba(255,176,96,.25) 30%,transparent 55%)`,600);
      gxCracks(add,x,y,'#ff6a20');
      gbits(null,add,x,y,34,{cls:'dot',min:80,max:280,s0:2,s1:3,cols:['#ffe7a8','#ff8a3a','#ff3a10'],fall:-50,d0:.6,d1:.5})});return true}
  if(v==='arcane'){const cols=['#8a5cff','#4dd8ff','#c9a7ff'];
    for(let i=0;i<6;i++){const a0=i*1.0472,c=cols[i%3],kf=[];
      for(let j=0;j<=16;j++){const u=j/16,t=u*.8,a=a0+t*9,r=130*(1-Math.pow(u,1.5))+4;kf.push({transform:T(x+Math.cos(a)*r-9,y+Math.sin(a)*r*.6-9)})}
      go(el(`width:18px;height:18px;border-radius:50%;background:radial-gradient(circle,#fff,${c} 45%,transparent 70%);box-shadow:0 0 10px ${c}`),kf,{duration:800},820)}
    later(800,()=>{flash(`radial-gradient(circle at ${x}px ${y}px,rgba(230,220,255,.75),transparent 25%)`,300);
      gxSparkle(add,x,y,'#b49bff')});return true}
  if(v==='cash'){flash('rgba(95,191,107,.15)',200);
    for(let i=0;i<28;i++){const vx=R()*400-200,vy=-220-R()*300,ph=R()*6.28,sp=2+R()*3,dl=R()*250,kf=[];
      for(let j=0;j<=14;j++){const t=j/14*1.85,px=x+vx*t+18*Math.sin(t*sp+ph),py=y+vy*(1-Math.exp(-t*1.2))/1.2+160*t*t;
        kf.push({transform:T(px-14,py-7,`rotate(${25*Math.sin(t*sp*1.3+ph)}deg) scaleY(${.4+.6*Math.abs(Math.cos(t*sp+ph))})`),opacity:j>11?Math.max(0,(14-j)/3):1})}
      go(el('width:28px;height:13px;box-sizing:border-box;border:1px solid #0f4d24;background:radial-gradient(circle,#2e8a43 0 3px,transparent 3.5px),#5fbf6b;'+
        'box-shadow:inset 0 0 0 2px rgba(255,255,255,.3)'),kf,{duration:1850,delay:dl},2150)}
    return true}
  if(v==='speed'){for(let i=0;i<16;i++){const ly=y+R()*180-90,ln=40+R()*120,c=R()<.5?'#ff5fa2':'#2de2e6',d=(1/(1.2+R()*1.8)+.3)*1000,dl=R()*350;
      go(el(`width:${ln}px;height:3px;background:linear-gradient(90deg,${c},transparent)`),[{transform:T(W+ln,ly)},{transform:T(-ln,ly)}],{duration:d,delay:dl},d+dl+50)}
    for(const dy of [-14,14])go(el('width:160px;height:160px;border-radius:50%;background:radial-gradient(circle,rgba(255,250,230,.7),transparent 70%)'),
      [{transform:T(-230,y+dy-80),opacity:1},{transform:T(W+70,y+dy-80),opacity:.4}],{duration:1200,easing:'ease-out'},1250);
    return true}
  return false}
"""
GAME_JS = GAME_JS.replace("__BALL__", '"' + BALL[5:-2].replace('"', '\\"') + '"').replace(
    "__RUNE__", repr(_RUNE)).replace("__PAN__", '"' + _uri(pan_svg())[5:-2] + '"').replace("'STARCLIP'", "'" + STAR + "'")
