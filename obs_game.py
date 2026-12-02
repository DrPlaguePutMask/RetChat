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
    pr = r * 0.36
    seams = "".join(
        f"<line x1='{_f(cx + pr * math.cos(a))}' y1='{_f(cy + pr * math.sin(a))}' "
        f"x2='{_f(cx + r * .72 * math.cos(a))}' y2='{_f(cy + r * .72 * math.sin(a))}'/>"
        for a in (i * 2 * math.pi / 5 - math.pi / 2 for i in range(5)))
    outer = "".join(
        f"<polygon points='{_pent(cx + r * .92 * math.cos(a), cy + r * .92 * math.sin(a), pr * .95, a + math.pi / 2)}'/>"
        for a in (i * 2 * math.pi / 5 - math.pi / 2 + math.pi / 5 for i in range(5)))
    return _svg(100, 100,
                "<defs><radialGradient id='g' cx='.35' cy='.3' r='.8'><stop offset='0' stop-color='#fff'/>"
                "<stop offset='.55' stop-color='#eceff1'/><stop offset='1' stop-color='#9aa3aa'/></radialGradient>"
                f"<clipPath id='c'><circle cx='50' cy='50' r='{r}'/></clipPath></defs>"
                f"<circle cx='50' cy='50' r='{r}' fill='url(#g)'/>"
                f"<g clip-path='url(#c)'><g stroke='#2a2e34' stroke-width='2.2'>{seams}</g>"
                f"<g fill='#16181c'><polygon points='{_pent(cx, cy, pr, 0)}'/>{outer}</g></g>"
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
}
GLOW = {"football": "rgba(93,255,122,.35)", "valorant": "var(--bc)", "cs": "color-mix(in srgb,var(--user) 45%,transparent)",
        "fortnite": "var(--bc)", "pubg": "color-mix(in srgb,var(--user) 30%,transparent)", "dota": "rgba(255,90,31,.6)",
        "gta": "var(--bc)"}

STAR = "polygon(50% 0,61% 35%,98% 35%,68% 57%,79% 91%,50% 70%,21% 91%,32% 57%,2% 35%,39% 35%)"

_css = []
A = _css.append
_VARS = {"tgrass": T_GRASS, "tgrassb": T_GRASS_BODY, "tshards": T_SHARDS, "tdust": T_DUST, "tcamo": T_CAMO,
         "tstone": T_STONE, "bgshards": BG_SHARDS, "bgdust": BG_DUST, "bgcamo": BG_CAMO, "bgstone": BG_STONE,
         "bgsunset": BG_SUNSET, "pitcht": PITCH_TOP, "pitchb": PITCH_BOT, "gchute": CHUTE, "gcrate": CRATE, "gplane": PLANE}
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
const GBALL=__BALL__;
const GDRAWN={football:GBALL};
const GRUNE=__RUNE__;
function gbits(L,add,x,y,n,o){for(let i=0;i<n;i++){const d=document.createElement('div');d.className='gbit'+(o.cls?' '+o.cls:'');
  const a=Math.random()*6.283,sp=o.min+Math.random()*(o.max-o.min);const s=o.s0+Math.random()*o.s1;
  d.style.left=(x-s/2)+'px';d.style.top=(y-s/2)+'px';d.style.setProperty('--s',s+'px');
  d.style.setProperty('--c',o.cols[Math.floor(Math.random()*o.cols.length)]);
  d.style.setProperty('--dx',(Math.cos(a)*sp)+'px');d.style.setProperty('--dy',(Math.sin(a)*sp+(o.fall||0))+'px');
  d.style.setProperty('--r',(Math.random()*900-450)+'deg');d.style.setProperty('--d',(o.d0+Math.random()*o.d1)+'s');add(d,(o.d0+o.d1)*1000+100)}}
function gameBurst(b,x,y,L,add,flash,user,bc){
  const W=innerWidth,H=innerHeight;const div=(c)=>{const d=document.createElement('div');d.className=c;return d};
  const at=(d,px,py)=>{d.style.left=px+'px';d.style.top=py+'px';return d};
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
    add(at(div('vring'),x,y),650);
    gbits(L,add,x,y,18,{cls:'tri',min:160,max:420,s0:6,s1:10,cols:[user,'#ece8e1','#3ee6c1'],d0:.6,d1:.5})}
  else if(b.fx==='cs'){if(Math.random()<.6){const f=div('csflash');f.style.setProperty('--x',x+'px');f.style.setProperty('--y',y+'px');add(f,1700)}
    else for(let i=0;i<14;i++){const p=at(div('cspuff'),x,y);const a=Math.random()*6.283,d=20+Math.random()*80;const s=110+Math.random()*110;
      p.style.setProperty('--s',s+'px');p.style.setProperty('--dx',Math.cos(a)*d+'px');p.style.setProperty('--dy',(Math.sin(a)*d*.7-40)+'px');
      p.style.setProperty('--dl',(Math.random()*.4)+'s');add(p,2900)}}
  else if(b.fx==='fortnite'){add(at(div('fstorm'),x,y),1000);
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
    const r=at(div('drune'),x,y);r.innerHTML=GRUNE.replaceAll('COL',user);add(r,1750);
    flash(`radial-gradient(circle at ${x}px ${y}px,color-mix(in srgb,${user} 50%,#fff),transparent 22%)`,350);
    gbits(L,add,x,y,30,{cls:'dot',min:70,max:240,s0:3,s1:3,cols:['#ffe7a8','#ff5a1f',user],fall:-80,d0:.9,d1:.7})}
  else if(b.fx==='gta'){add(div('glight l'),1350);add(div('glight r'),1350);
    const s=div('gstars');const st=Math.max(20,Math.min(36,W/12));s.style.setProperty('--st',st+'px');
    s.style.top=(y>80?Math.max(30,y-46):y+46)+'px';
    for(let i=0;i<5;i++){const e=document.createElement('i');e.style.setProperty('--dl',(0.12+i*0.12)+'s');s.append(e)}add(s,1950)}
}
"""
GAME_JS = GAME_JS.replace("__BALL__", '"' + BALL[5:-2].replace('"', '\\"') + '"').replace(
    "__RUNE__", repr(_RUNE))
