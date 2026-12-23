"""OBS page parts for the streamer themes (R3sTivE, hamid_scorpion) and their special messages.

obs_server.py puts STREAMER_CSS / STREAMER_JS into the page and SAUSAGE_CSS / COWBOY_JS for R3sTivE's special message.
Drawn to match streamer_art.py / streamer_themes.py (the app side); hamid_scorpion's character is the sprite
sheet logo/hamid_sprite.png cut out of his stream overlay video.
"""

from __future__ import annotations

import math
import random

import streamer_art as art


def _uri(svg: str) -> str:
    return "url(\"data:image/svg+xml," + svg.replace("#", "%23").replace("\"", "'").replace("<", "%3C").replace(">", "%3E") + "\")"


def _datauri(svg: str) -> str:
    return "data:image/svg+xml," + svg.replace("#", "%23").replace("\"", "'").replace("<", "%3C").replace(">", "%3E")


# ── the hot dog (same drawing as streamer_art.draw_hotdog) ───────────────────────
def _mustard() -> str:
    pts = " ".join(f"{43 + (14 if i % 2 else 0)} {58 + i * 5}" for i in range(11))
    return pts


HOTDOG_DEFS = ('<defs><linearGradient id="hdbun" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#eaa451"/>'
               '<stop offset="1" stop-color="#c3712a"/></linearGradient><linearGradient id="hdsg" x1="0" y1="0" x2="1" y2="0">'
               '<stop offset="0" stop-color="#ff7a55"/><stop offset=".5" stop-color="#dd3f27"/><stop offset="1" stop-color="#a52a18"/>'
               '</linearGradient><linearGradient id="hdbf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffc46a"/>'
               '<stop offset="1" stop-color="#df8a35"/></linearGradient></defs>')


def hotdog_svg(classes: bool = True, shadow: bool = True) -> str:
    c = (lambda n: f' class="{n}"') if classes else (lambda n: "")
    m = _mustard()
    leg = lambda x, sx: (f'<path d="M{x} 108Q{x - 2 * sx} 116 {x - sx} 124" stroke="#2b1a12" stroke-width="3.2" fill="none" stroke-linecap="round"/>'
                         f'<rect x="{x - sx - 4.5 + 2 * sx}" y="122.4" width="9" height="4.6" rx="2.3" fill="#c8282b"/>'
                         f'<rect x="{x - sx - 4.5 + 2 * sx}" y="126" width="9" height="1" fill="#fff"/>')
    arm = lambda x, s: (f'<path d="M{x} 76Q{x + s * 6} 84 {x + s * 16} 70" stroke="#2b1a12" stroke-width="3.2" fill="none" stroke-linecap="round"/>'
                        f'<ellipse cx="{x + s * 16}" cy="70" rx="4.6" ry="4.3" fill="#fff" stroke="#1a0e08" stroke-width=".8"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 130">' + HOTDOG_DEFS +
            ('<ellipse cx="50" cy="127" rx="21" ry="3" fill="#000" fill-opacity=".22"/>' if shadow else '') +
            f'<g{c("ssg")}>'
            f'<g{c("ssl")}>{leg(43, -1)}</g><g{c("ssl b")}>{leg(57, 1)}</g>'
            f'<g{c("ssa")}>{arm(28, -1)}</g>'
            f'<g{c("ssr")}><g{c("ssa b")}>{arm(72, 1)}'
            f'<rect{c("sst")} x="86.2" y="60" width="3.8" height="8" rx="1.8" fill="#fff" stroke="#1a0e08" stroke-width=".8"/></g></g>'
            '<rect x="27" y="48" width="46" height="66" rx="20" fill="url(#hdbun)" stroke="#8a4b17" stroke-width="1.3"/>'
            '<rect x="38" y="14" width="24" height="106" rx="12" fill="url(#hdsg)" stroke="#7a1e10" stroke-width="1.2"/>'
            '<rect x="41.5" y="22" width="3.6" height="26" rx="1.8" fill="#fff" fill-opacity=".35"/>'
            '<rect x="26" y="54" width="16" height="60" rx="8" fill="url(#hdbf)" stroke="#8a4b17" stroke-width="1.2"/>'
            '<rect x="58" y="54" width="16" height="60" rx="8" fill="url(#hdbf)" stroke="#8a4b17" stroke-width="1.2"/>'
            '<rect x="29" y="58" width="3.4" height="22" rx="1.7" fill="#fff3cf" fill-opacity=".45"/>'
            '<rect x="61" y="58" width="3.4" height="22" rx="1.7" fill="#fff3cf" fill-opacity=".45"/>'
            f'<polyline points="{m}" fill="none" stroke="#b8860b" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<polyline points="{m}" fill="none" stroke="#ffd23f" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<g{c("sse")}><circle cx="43.5" cy="29" r="7" fill="#fff" stroke="#2a1608" stroke-width="1.2"/>'
            '<circle cx="56.5" cy="29" r="7" fill="#fff" stroke="#2a1608" stroke-width="1.2"/>'
            f'<g{c("ssp")}><circle cx="44.5" cy="30" r="3.1" fill="#2a1608"/><circle cx="57.5" cy="30" r="3.1" fill="#2a1608"/>'
            '<circle cx="43.5" cy="28.6" r=".9" fill="#fff"/><circle cx="56.5" cy="28.6" r=".9" fill="#fff"/></g></g>'
            f'<path{c("ssx")} d="M39 31.5Q43.5 24.5 48 31.5M52 31.5Q56.5 24.5 61 31.5" stroke="#2a1608" stroke-width="2.2" fill="none" '
            'stroke-linecap="round" opacity="0"/>'
            '<ellipse cx="41" cy="40" rx="2.6" ry="1.8" fill="#ff9aa8" fill-opacity=".75"/>'
            '<ellipse cx="59" cy="40" rx="2.6" ry="1.8" fill="#ff9aa8" fill-opacity=".75"/>'
            f'<g{c("ssm")}><path d="M44 38.5H56C56 46 44 46 44 38.5Z" fill="#4a0f0a" stroke="#2a1608" stroke-width=".9"/>'
            '<ellipse cx="50" cy="43.5" rx="4" ry="2.2" fill="#ff6f7d"/></g>'
            '</g></svg>')


HOTDOG_IMG = _datauri(hotdog_svg(False, False))          # plain picture: rain, parades, the theme background


def _scorpion_svg(col="#0d140d", glow="#39ff6a") -> str:
    """Side view, facing right, viewBox 0 0 40 20 (same shape as streamer_art.draw_scorpion)."""
    seg = "".join(f'<ellipse cx="{12 + i * 3.4:.1f}" cy="12" rx="2.6" ry="2.1"/>' for i in range(4))
    legs = "".join(f'<path d="M{11 + i * 3.2:.1f} 13l-2 3.2M{11 + i * 3.2:.1f} 13l1 3.2"/>' for i in range(4))
    tail = ""
    px, py, a = 10.0, 11.5, math.radians(-110)
    for i in range(5):
        px, py = px + 2.8 * math.cos(a), py + 2.8 * math.sin(a)
        tail += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{1.7 - i * 0.12:.2f}"/>'
        a += math.radians(32)
    sx, sy = px + 2.6 * math.cos(a), py + 2.6 * math.sin(a)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 20">'
            f'<g stroke="{glow}" stroke-width=".9" fill="none">{legs}</g>'
            f'<g fill="{col}" stroke="{glow}" stroke-width=".7">{seg}<ellipse cx="24.5" cy="11.8" rx="2.6" ry="2.2"/>'
            '<path d="M26 11.2Q30 8.8 32 10.8L30.2 11.6 31.8 12.6Q29 12.3 26 11.2Z"/>'
            '<path d="M26 12.8Q30 15.2 32 13.2L30.2 12.4 31.8 11.4Q29 11.7 26 12.8Z"/>'
            f'{tail}</g><path d="M{px:.1f} {py:.1f}L{sx:.1f} {sy:.1f}L{px + 1.2 * math.cos(a + 1.6):.1f} {py + 1.2 * math.sin(a + 1.6):.1f}Z" fill="#b6ff9a"/></svg>')


SCORPION_IMG = _datauri(_scorpion_svg())


def _rune_svg(col="#39ff6a") -> str:
    r = 96
    s = [f'<circle r="{r}"/>', f'<circle r="{r * 0.82:.1f}"/>', f'<circle r="{r * 0.35:.1f}"/>']
    for i in range(36):
        t = i * math.pi / 18
        r0 = r * (0.86 if i % 3 else 0.84)
        s.append(f'<path d="M{r0 * math.cos(t):.1f} {r0 * math.sin(t):.1f}L{r * 0.97 * math.cos(t):.1f} {r * 0.97 * math.sin(t):.1f}"/>')
    for k in (0, 1):
        pts = " ".join(f"{r * 0.8 * math.cos(k * math.pi / 3 + i * 2 * math.pi / 3 - math.pi / 2):.1f},"
                       f"{r * 0.8 * math.sin(k * math.pi / 3 + i * 2 * math.pi / 3 - math.pi / 2):.1f}" for i in range(3))
        s.append(f'<polygon points="{pts}"/>')
    for i in range(12):
        t = i * math.pi / 6 + math.pi / 12
        gx, gy = r * 0.91 * math.cos(t), r * 0.91 * math.sin(t)
        q = r * 0.04
        s.append(f'<path d="M{gx - q:.1f} {gy - q:.1f}L{gx + q:.1f} {gy + q:.1f}M{gx:.1f} {gy - q * 1.4:.1f}V{gy + q * 1.4:.1f}"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-100 -100 200 200">'
            f'<g fill="none" stroke="{col}" stroke-width="1.6">' + "".join(s) + '</g></svg>')


RUNE_IMG = _datauri(_rune_svg())


def _lightning_svg(w=400, h=300, n=5, seed=3, col="#39ff6a", op=.5) -> str:
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        x, y = rnd.uniform(0, w), 0.0
        pts = [(x, y)]
        ln = rnd.uniform(h * 0.3, h * 0.8)
        while y < ln:
            x += rnd.uniform(-16, 16)
            y += rnd.uniform(8, 18)
            pts.append((x, y))
        d = "M" + " L".join(f"{a:.0f} {b:.0f}" for a, b in pts)
        out.append(f'<path d="{d}" stroke="{col}" stroke-opacity="{op * .4}" stroke-width="5" fill="none"/>'
                   f'<path d="{d}" stroke="#eaffea" stroke-opacity="{op}" stroke-width="1.3" fill="none"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="none">' + "".join(out) + '</svg>'


def _cracks_svg(w=120, h=120, seed=7, alpha=.11) -> str:
    rnd = random.Random(seed)
    out = []
    for _ in range(5):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        pts = [(x, y)]
        for _ in range(rnd.randint(3, 6)):
            x += rnd.uniform(-14, 14)
            y += rnd.uniform(4, 14)
            pts.append((x, y))
        out.append('<path d="M' + " L".join(f"{a:.0f} {b:.0f}" for a, b in pts) +
                   f'" stroke="#39ff6a" stroke-opacity="{alpha}" fill="none"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">' + "".join(out) + '</svg>'


def _tab_lightning() -> str:
    rnd = random.Random(11)
    out = []
    for i in range(4):
        x, y = rnd.uniform(-10, 90), rnd.uniform(0, 30)
        pts = [(x, y)]
        for _ in range(6):
            x += rnd.uniform(6, 14)
            y += rnd.uniform(-6, 6)
            pts.append((x, y))
        col = "#000" if i % 2 else "#d2ffc8"
        out.append('<path d="M' + " L".join(f"{a:.0f} {b:.0f}" for a, b in pts) +
                   f'" stroke="{col}" stroke-opacity=".22" fill="none"/>')
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 90 30">' + "".join(out) + '</svg>'


ZIGZAG = _uri('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 4"><path d="M0 3.4L2 1.2L4 3.4L6 1.2L8 3.4" '
              'stroke="#ffd23f" stroke-width="1.2" fill="none" stroke-linejoin="round"/></svg>')

# ══════════════════════════════════════════════════════════════════════════════
# CSS
# ══════════════════════════════════════════════════════════════════════════════
def _gsbg() -> str:
    """One animation for the scorpion background: the scorpion walks across (0–60 %) and green lightning
    flashes a few times (off-screen otherwise) – both move background-position, so they share keyframes."""
    flashes = []
    for p0 in (8.0, 31.0, 55.0, 79.0):
        flashes += [(p0, False), (p0 + 0.05, True), (p0 + 0.6, True), (p0 + 0.65, False), (p0 + 1.0, False),
                    (p0 + 1.05, True), (p0 + 1.5, True), (p0 + 1.55, False)]
    keys = sorted({0.0, 60.0, 100.0} | {p for p, _ in flashes})
    on = dict(flashes)
    out = []
    state = False
    for p in keys:
        state = on.get(p, state)
        x = -10 + 120 * min(1.0, p / 60.0)
        ly = "0" if state else "-400%"
        out.append(f"{p:.2f}%{{{{background-position:{x:.2f}% calc(100% - 4px),50% {ly},0 0,0 0}}}}")
    return "@keyframes gsbg{{" + "".join(out) + "}}"


_GSBG = _gsbg().replace("{{", "{").replace("}}", "}")
_R = "body.tfx-r3stive"
_S = "body.tfx-scorpion"
_M = '.msg:not(.trig):not([class*=" fx-"])'
STREAMER_CSS = f"""
/* ── streamer themes: R3sTivE + hamid_scorpion (see streamer_themes.py) ── */
:root{{--hdimg:url("{HOTDOG_IMG}");--scimg:url("{SCORPION_IMG}");--runeimg:url("{RUNE_IMG}");
  --sclight:{_uri(_lightning_svg())};--sccrack:{_uri(_cracks_svg())};--sctab:{_uri(_tab_lightning())};--zigzag:{ZIGZAG}}}
{_R} {_M}{{filter:drop-shadow(0 0 1.2px #000) drop-shadow(0 0 1.2px #000) drop-shadow(0 0 7px rgba(255,106,0,.45))}}
{_S} {_M}{{filter:drop-shadow(0 0 3px rgba(57,255,106,.6)) drop-shadow(0 0 9px rgba(57,255,106,.45))}}
{_R} .name{{font-family:'Arial Black',var(--font);font-weight:900}}
{_S} .name{{font-family:Bahnschrift,var(--font);text-transform:uppercase;letter-spacing:.1em;font-weight:700}}
{_R}{{--bw:2px}} {_S}{{--bw:2px}}
{_R}.bubbles .msg .head{{background-image:var(--zigzag),radial-gradient(circle,rgba(0,0,0,.24) .95px,transparent 1.3px);
  background-size:8px 4px,8px 8px;background-position:left 5px bottom 2px,0 0;background-repeat:repeat-x,repeat}}
{_R}.bubbles .msg .box{{background-image:linear-gradient(225deg,rgba(255,224,102,.7) 0 4%,transparent 4% 9%,rgba(255,122,26,.5) 9% 12%,
  transparent 12% 17%,rgba(255,90,20,.35) 17% 19%,transparent 19%),linear-gradient(0deg,rgba(196,22,28,.22),transparent 70%),
  radial-gradient(circle,rgba(255,106,0,.16) 1.15px,transparent 1.5px);background-size:70px 50px,auto,12px 12px;
  background-position:right top,0 0,0 0;background-repeat:no-repeat,no-repeat,repeat}}
{_R}.bubbles .msg[dir=rtl] .box{{background-image:linear-gradient(135deg,rgba(255,224,102,.7) 0 4%,transparent 4% 9%,rgba(255,122,26,.5) 9% 12%,
  transparent 12% 17%,rgba(255,90,20,.35) 17% 19%,transparent 19%),linear-gradient(0deg,rgba(196,22,28,.22),transparent 70%),
  radial-gradient(circle,rgba(255,106,0,.16) 1.15px,transparent 1.5px);background-position:left top,0 0,0 0}}
{_S}.bubbles .msg .head{{background-image:linear-gradient(rgba(182,255,154,.3),rgba(0,0,0,.25)),var(--sctab);background-size:auto,90px 30px}}
{_S}.bubbles .msg .box{{border-radius:min(var(--radius),8px);border-top-left-radius:0;
  background-image:linear-gradient(#d9ffcc,#d9ffcc),linear-gradient(#d9ffcc,#d9ffcc),linear-gradient(#d9ffcc,#d9ffcc),linear-gradient(#d9ffcc,#d9ffcc),
  radial-gradient(ellipse at 50% 130%,rgba(57,255,106,.18),transparent 60%),var(--sccrack);
  background-size:9px 1.5px,1.5px 9px,9px 1.5px,1.5px 9px,auto,120px 120px;
  background-position:left 3px bottom 3px,left 3px bottom 3px,right 3px bottom 3px,right 3px bottom 3px,0 0,0 0;
  background-repeat:no-repeat,no-repeat,no-repeat,no-repeat,no-repeat,repeat}}
{_S}.bubbles .msg[dir=rtl] .box{{border-top-left-radius:min(var(--radius),8px);border-top-right-radius:0}}
{_S}.bubbles .msg .head{{border-radius:min(var(--radius),8px) min(var(--radius),8px) 0 0}}
/* chat-area backgrounds (opacity = "Chat area opacity") */
{_R} #chat::before{{background:radial-gradient(circle at 20% 105%,rgba(196,22,28,.5),transparent 60%),
  radial-gradient(circle,rgba(255,90,20,.2) 2.2px,transparent 2.8px) 0 0/11px 11px;
  -webkit-mask:linear-gradient(to top,#000,rgba(0,0,0,.1) 80%)}}
{_R} #chat::after{{background:var(--hdimg) no-repeat,
  repeating-linear-gradient(115deg,transparent 0 70px,rgba(255,224,102,.12) 70px 74px,rgba(255,122,26,.08) 74px 80px,transparent 80px 160px);
  background-size:auto 13%,auto;animation:grbg 10s linear infinite}}
@keyframes grbg{{0%{{background-position:-15% 100%,0 0}}70%{{background-position:115% 100%,0 224px}}100%{{background-position:115% 100%,0 320px}}}}
{_S} #chat::before{{inset:auto;left:50%;top:62%;width:min(84%,84vh);height:auto;aspect-ratio:1;transform:translate(-50%,-50%);
  background:none;display:none}}      /* the rotating magic circle is gone (it did not say anything) */
@keyframes gsrot{{to{{transform:translate(-50%,-50%) rotate(360deg)}}}}
{_S} #chat::after{{background:var(--scimg) no-repeat,var(--sclight) center/100% 100% no-repeat,
  radial-gradient(ellipse at 50% 100%,rgba(20,120,30,.35),transparent 70%),var(--sccrack);
  background-size:42px 21px,100% 70%,auto,120px 120px;background-position:-10% calc(100% - 4px),50% -400%,0 0,0 0;
  animation:gsbg 13s linear infinite}}
{_GSBG}
/* big effects */
.hdrun{{position:absolute;left:0;top:0;height:60px;pointer-events:none}}
.srlabel{{position:absolute;left:0;right:0;text-align:center;font:900 38px 'Arial Black',sans-serif;color:#ffd23f;
  background:linear-gradient(#ffe066,#ff5a1a);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;
  -webkit-text-stroke:2px #000;paint-order:stroke fill;filter:drop-shadow(0 3px 0 #000)}}
/* special message: hamid_scorpion (green energy, his animated character from his stream video, a scorpion on patrol) */
.sp-scorpion .sptint{{overflow:hidden;border:1.6px solid #39ff6a;box-shadow:0 0 7px rgba(57,255,106,.45),inset 0 0 6px rgba(57,255,106,.2);
  background:radial-gradient(ellipse at 50% 120%,rgba(57,255,106,.16),transparent 60%),linear-gradient(180deg,rgba(2,6,2,.62),rgba(6,32,10,.6));
  animation:spscp 2s ease-in-out infinite}}
@keyframes spscp{{50%{{box-shadow:0 0 12px rgba(57,255,106,.75),inset 0 0 8px rgba(57,255,106,.3)}}}}
.sp-scorpion .sptint::before{{content:"";position:absolute;inset:0;background:var(--sclight) center/100% 100% no-repeat;opacity:0;
  animation:spscl 3.3s steps(1) infinite}}
@keyframes spscl{{0%{{opacity:.55}}3%{{opacity:0}}5%{{opacity:.4}}7%,100%{{opacity:0}}}}
.sp-scorpion .sptint::after{{content:"";position:absolute;inset:0;opacity:.7;
  background:radial-gradient(circle,#7dff8a 1px,transparent 1.6px) 10% 0/37px 29px,radial-gradient(circle,#7dff8a .9px,transparent 1.5px) 60% 0/23px 31px;
  animation:spmote 4s linear infinite}}
@keyframes spmote{{to{{background-position:10% -58px,60% -62px}}}}
.hspr{{position:relative;height:100%;aspect-ratio:120/139;flex:none;background:url(/logo/hamid_sprite.png) var(--hsx,0%) var(--hsy,0%)/1200% 900% no-repeat}}
.hspr::before{{content:"";position:absolute;inset:-10% -20%;z-index:-1;border-radius:50%;
  background:radial-gradient(closest-side,rgba(57,255,106,.35),transparent);animation:spscg 5.5s ease-in-out infinite}}
@keyframes spscg{{0%,100%{{opacity:.6}}8%{{opacity:1;transform:scale(1.15)}}20%{{opacity:.6;transform:none}}}}
.sp-scorpion .spx{{width:calc(var(--spw) * 1.2)}}
.spcrawl{{position:absolute;bottom:1px;width:1.6em;height:.8em;pointer-events:none;z-index:3;inset-inline-start:6px;
  background:var(--scimg) center/contain no-repeat;animation:spcrawl 14s ease-in-out infinite}}
@keyframes spcrawl{{0%{{inset-inline-start:6px;transform:none}}46%{{inset-inline-start:calc(100% - var(--spw) - 2.6em);transform:none}}
  50%{{inset-inline-start:calc(100% - var(--spw) - 2.6em);transform:scaleX(-1)}}96%{{inset-inline-start:6px;transform:scaleX(-1)}}100%{{inset-inline-start:6px;transform:none}}}}
[dir=rtl] .spcrawl{{animation-name:spcrawlr}}
@keyframes spcrawlr{{0%{{inset-inline-start:6px;transform:scaleX(-1)}}46%{{inset-inline-start:calc(100% - var(--spw) - 2.6em);transform:scaleX(-1)}}
  50%{{inset-inline-start:calc(100% - var(--spw) - 2.6em);transform:none}}96%{{inset-inline-start:6px;transform:none}}100%{{inset-inline-start:6px;transform:scaleX(-1)}}}}
"""

# R3sTivE's special message: his cowboy sausage (logo/cowboy_sausage.png, 10 × 9 frames), the same look and routine as in the
# app (special_users._under_sausage, streamer_art.cowboy_step)
import streamer_art as _art  # noqa: E402
SAUSAGE_CSS = r"""
.sp-sausage .sptint{overflow:hidden;border:none;background:linear-gradient(rgba(255,179,71,.12),rgba(217,72,15,.30))}
.sp-sausage .sptint::before{content:"";position:absolute;inset:0;background:radial-gradient(circle 7em at var(--cwx) 100%,rgba(255,138,31,.55),transparent)}
.cwsun{position:absolute;width:4.4em;height:4.4em;left:calc(var(--cwx) - 2.2em);bottom:-1.1em;border-radius:50%;background:linear-gradient(rgba(255,224,138,.85),rgba(255,122,26,.65) 75%)}
body:not(.bubbles) .cwsun{width:3.4em;height:3.4em;left:calc(var(--cwx) - 1.7em);bottom:-.85em}
.sp-sausage{--cwx:calc(100% - 2.4em)}[dir=rtl].sp-sausage,[dir=rtl] .sp-sausage{--cwx:2.4em}
.cwst{position:absolute;inset:0;border:4px solid #7a3b12;border-radius:inherit}.cwst::after{content:'';position:absolute;inset:-2.7px;border:1.3px dashed #ffd27a;border-radius:inherit}
.cwdu{position:absolute;width:3px;height:2px;border-radius:50%;background:#ffe2b0;opacity:0;animation:cwdu var(--p) linear infinite}
@keyframes cwdu{0%{inset-inline-end:0;opacity:0}50%{opacity:.5}100%{inset-inline-end:100%;opacity:0}}
.sp-sausage .spc{aspect-ratio:auto;width:100%;display:flex;justify-content:center;align-items:flex-end}
.cwm{height:100%;max-height:calc(var(--spw) * 1.667);aspect-ratio:140/234;flex:none;transform-origin:50% 100%;transition:transform .07s linear}
.cwsp{width:100%;height:100%;background:url(/logo/cowboy_sausage.png) 0% 0%/1000% 900% no-repeat}
.msg.sp.sp-sausage{--spw:4.21em;--sph:6.75em}                       /* special_users.BIGGER and SLIM */
body:not(.bubbles) .msg.sp.sp-sausage{--spw:3.02em;--sph:4.59em}
"""
COWBOY_JS = r"""
// R3sTivE's cowboy: he tips his hat, looks over his glasses, and in bubbles he walks along the top of the box and back
function spCowboy(c,tn,box,d,bubbles,rtl){const m=document.createElement('div'),s=document.createElement('div');m.className='cwm';s.className='cwsp';m.append(s);
  Object.assign(s,{_ph:Math.random()*60,_m:m,_b:bubbles?box:null,_d:d,_r:!!rtl});c.append(m);
  let h='<div class="cwsun"></div><div class="cwst"></div>';for(let i=0;i<9;i++){const p=(7+6*Math.random()).toFixed(2),y=Math.random();
    h+=`<i class="cwdu" style="--p:${p}s;bottom:${(2+42*y*y).toFixed(1)}%;animation-delay:-${(Math.random()*p).toFixed(2)}s"></i>`}
  tn.innerHTML=h}
// how far he can walk without stepping on the name; 0 = no room, he stays
function cwFar(s){if(!s._b)return 0;const b=s._b.getBoundingClientRect(),n=s._d.querySelector('.head .name'),r=n&&n.getBoundingClientRect(),sw=s._m.parentNode.offsetWidth;
  const f=Math.min(b.width*.7,b.width-(r?(s._r?b.right-r.left:r.right-b.left)+10:0)-sw*.8-8);return f>sw*.9?f:0}
setInterval(()=>{const now=performance.now()/1000,ST=__CWST__,WK=__CWWK__,TR=__CWTR__,ez=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x)};
  for(const s of document.querySelectorAll('.cwsp')){if(s._far==null)s._far=cwFar(s);const w=s._far>0,t=((now+s._ph)*15)%(w?2*ST+TR:ST),k=(t-2*ST)/TR;let i=Math.floor(t)%ST,out=0,up=0,face=1;if(!i&&k<0)s._far=null;
    if(k>=0){const n=Math.min(k,1-k);out=Math.max(0,Math.min(1,(n-.07)/.41));up=ez(n/.07);face=k<.5?1:-1;i=ST+Math.floor((t-2*ST)*1.5)%WK}
    s.style.backgroundPosition=(i%10/9*100)+'% '+(Math.floor(i/10)/8*100)+'%';
    s.style.transform=(face>0)===s._r?'':'scaleX(-1)';                       // the picture faces right
    let tr='';if(up){
      tr=`translate(${((s._r?1:-1)*out*s._far).toFixed(1)}px,${((s._b.offsetTop+2-s._d.offsetHeight)*up).toFixed(1)}px) scale(${(1-.52*up).toFixed(3)})`}
    if(s._t!==tr)s._m.style.transform=s._t=tr}},1000/15);
""".replace("__CWST__", str(_art.COWBOY_STAND)).replace("__CWWK__", str(_art.COWBOY_WALK)).replace("__CWTR__", str(_art.COWBOY_TRIP))

STREAMER_JS = r"""
// ── streamer themes (R3sTivE, hamid_scorpion): background flags, big effects, hot-dog rain ──
for(const f of ['r3stive','scorpion'])if(!GAMEFX.includes(f))GAMEFX.push(f);
GDRAWN.hotdog=__HDIMG__;
const SC_IMG=__SCIMG__, RUNE_IMG=__RUNEIMG__;
const _gameBurst0=gameBurst;
gameBurst=function(b,x,y,L,add,flash,user,bc){
  if(b.fx!=='r3stive'&&b.fx!=='scorpion')return _gameBurst0(b,x,y,L,add,flash,user,bc);
  const W=innerWidth,H=innerHeight,R=Math.random;
  const vs=b.fx==='r3stive'?['grill','squirt','fire']:['venom','lightning','sting'];
  const v=vs.includes(b.v)?b.v:vs[Math.floor(R()*vs.length)];
  const el=(css,html)=>{const d=document.createElement('div');d.style.cssText='position:absolute;left:0;top:0;pointer-events:none;'+css;
    if(html)d.innerHTML=html;return d};
  const go=(d,kf,o,ms)=>{d.animate(kf,Object.assign({fill:'both'},o));add(d,ms);return d};
  const T=(px,py,extra)=>`translate(${px}px,${py}px) ${extra||''}`;
  const ring=(c,delay,rmax,w,dur)=>go(el(`width:20px;height:20px;border-radius:50%;border:${w||3}px solid ${c};box-sizing:border-box`),
    [{transform:T(x-10,y-10,'scale(1)'),opacity:1},{transform:T(x-10,y-10,`scale(${rmax/10})`),opacity:0}],{duration:dur||700,delay:delay||0,easing:'ease-out'},(dur||700)+(delay||0)+50);
  if(v==='grill'){const bw=150+R()*80;                       // grill marks sear across the message, steam rises
    for(let i=0;i<5;i++){const cx=x-bw/2+bw*(i+.5)/5;
      go(el('width:5px;height:40px;border-radius:3px;background:#1a0a04;box-shadow:0 0 8px 2px rgba(255,122,26,.55)'),
        [{transform:T(cx-2.5,y-20,'rotate(-37deg) scaleY(0)'),opacity:.9},{transform:T(cx-2.5,y-20,'rotate(-37deg) scaleY(1)'),opacity:.9,offset:.15},
         {transform:T(cx-2.5,y-20,'rotate(-37deg) scaleY(1)'),opacity:.85,offset:.8},{transform:T(cx-2.5,y-20,'rotate(-37deg) scaleY(1)'),opacity:0}],
        {duration:2100,delay:i*80},2250)}
    for(let i=0;i<9;i++){const sx=x+(R()*2-1)*bw*.5,dl=200+R()*600;
      go(el('width:30px;height:30px;border-radius:50%;background:radial-gradient(circle,rgba(242,232,220,.5),transparent 70%)'),
        [{transform:T(sx-15,y-20,'scale(.4)'),opacity:.9},{transform:T(sx-15+(R()*20-10),y-100,'scale(1.4)'),opacity:0}],{duration:1200,delay:dl,easing:'ease-out'},1300+dl)}
    return}
  if(v==='squirt'){const span=Math.min(W*.8,420),x0=x-span/2;
    for(const [c,off,dl] of [['#d9261c',-10,0],['#ffd23f',8,120]]){let pts=`${x0},${y+off}`;
      for(let i=1;i<=14;i++)pts+=` ${x0+span*i/14},${y+off+(i%2?9:-9)}`;
      const s=el(`width:${W}px;height:${H}px`,`<svg width="${W}" height="${H}"><polyline points="${pts}" fill="none" stroke="#000" stroke-opacity=".5" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/><polyline points="${pts}" fill="none" stroke="${c}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></svg>`);
      s.querySelectorAll('polyline').forEach(p=>p.animate([{strokeDashoffset:1},{strokeDashoffset:0}],{duration:600,delay:dl,fill:'forwards'}));
      go(s,[{opacity:1},{opacity:1,offset:.75},{opacity:0}],{duration:2000},2050)}
    setTimeout(()=>{gbits(L,add,x,y+12,24,{cls:'dot',min:20,max:200,s0:4,s1:4,cols:['#d9261c','#ffd23f'],fall:260,d0:1,d1:.5});
      const g=el(''),t=document.createElement('div');t.className='srlabel';t.textContent=b.sosis||'SOSIS!';
      t.style.top=(y>100?Math.max(16,y-86):y+30)+'px';t.style.width=W+'px';g.append(t);
      go(g,[{transform:'scale(.4)',opacity:0},{transform:'scale(1.1)',opacity:1,offset:.15},{transform:'scale(1)',opacity:1,offset:.8},{opacity:0}],
        {duration:1500,easing:'ease-out'},1550);g.style.transformOrigin=`${x}px ${y}px`},500);return}
  if(v==='fire'){for(let i=0;i<16;i++){const a=R()*360,ln=120+R()*180,w=10+R()*10,dl=R()*150;
      go(el(`width:${ln}px;height:${w}px;background:linear-gradient(90deg,#fff3a0,#ff8a1a 50%,transparent);clip-path:polygon(0 0,100% 50%,0 100%);transform-origin:0 50%`),
        [{transform:T(x,y-w/2,`rotate(${a}deg) translateX(14px) scaleX(.1)`),opacity:1},{transform:T(x,y-w/2,`rotate(${a}deg) translateX(14px) scaleX(1)`),opacity:1,offset:.4},
         {transform:T(x,y-w/2,`rotate(${a}deg) translateX(40px) scaleX(1)`),opacity:0}],{duration:1400,delay:dl,easing:'ease-out'},1600)}
    flash('radial-gradient(circle at '+x+'px '+y+'px,rgba(255,160,40,.35),transparent 30%)',300);
    gbits(L,add,x,y,30,{cls:'dot',min:80,max:260,s0:3,s1:3,cols:['#ffb43a','#ff5a1a','#ffe066'],fall:-60,d0:1,d1:.6});return}
  if(v==='venom'){flash('rgba(57,255,106,.12)',300);              // green venom drips off the message
    for(let i=0;i<12;i++){const px=x+(R()-.5)*200,dl=R()*900,r=3+R()*3;
      go(el(`width:${2*r}px;height:${3*r}px;border-radius:50% 50% 50% 50%/60% 60% 40% 40%;background:radial-gradient(circle at 40% 60%,#c8ff9a,#1d8f27);transform-origin:50% 0`),
        [{transform:T(px-r,y+12,'scaleY(.2)'),opacity:1},{transform:T(px-r,y+12,'scaleY(1)'),opacity:1,offset:.3},
         {transform:T(px-r,y+12+H*.5,'scaleY(1.3)'),opacity:0}],{duration:1300,delay:dl,easing:'ease-in'},1350+dl)}
    return}
  if(v==='lightning'){const bolts=[];for(let i=0;i<3;i++){const sx=x+R()*240-120;let px=sx,py=0,d=`M${px} ${py}`;
      while(py<y-10){px+=R()*44-22;py+=18+R()*22;d+=` L${px} ${Math.min(py,y)}`}d+=` L${x+(i-1)*12} ${y}`;bolts.push(d)}
    const s=el(`width:${W}px;height:${H}px`,`<svg width="${W}" height="${H}">`+bolts.map((d,i)=>`<path d="${d}" stroke="#39ff6a" stroke-opacity=".4" stroke-width="${9-i*2}" fill="none"/><path d="${d}" stroke="#eaffea" stroke-width="${2.6-i*.5}" fill="none"/>`).join('')+'</svg>');
    go(s,[{opacity:1},{opacity:.2,offset:.1},{opacity:.9,offset:.18},{opacity:.25,offset:.3},{opacity:.8,offset:.4},{opacity:0}],{duration:1200},1250);
    flash('rgba(57,255,106,.16)',500);return}
  if(v==='sting'){const side=R()<.5?1:-1,ax=side>0?W+30:-30,ay=-30,tx=x,ty=y-20;
    const dx=tx-ax,dy=ty-ay,L2=Math.hypot(dx,dy),ang=Math.atan2(dy,dx)*180/Math.PI,n=10;let segs='';
    for(let i=0;i<n;i++){const r=22-i*1.3,cx=L2*(i+.5)/n;segs+=`<ellipse cx="${cx}" cy="${Math.sin(i/n*Math.PI)*-18}" rx="${r}" ry="${r*.86}" fill="#1b5e28" stroke="#39ff6a" stroke-width="2.4"/><ellipse cx="${cx-r*.3}" cy="${Math.sin(i/n*Math.PI)*-18-r*.3}" rx="${r*.35}" ry="${r*.25}" fill="#5fdc6e" fill-opacity=".5"/>`}
    const svg=`<svg width="${L2+40}" height="80" viewBox="0 -40 ${L2+40} 80" style="overflow:visible"><defs><radialGradient id="scg" cx=".35" cy=".35"><stop offset="0" stop-color="#2f7a3a"/><stop offset="1" stop-color="#08120a"/></radialGradient></defs>${segs}<path d="M${L2-6} -9 L${L2+30} 0 L${L2-6} 9Z" fill="#b6ff9a" stroke="#0d140d" stroke-width="1.5"/></svg>`;
    const t=el(`width:${L2+40}px;height:80px;transform-origin:0 50%`,svg);
    go(t,[{transform:T(ax,ay-40,`rotate(${ang-side*40}deg) scaleX(.2)`)},{transform:T(ax,ay-40,`rotate(${ang}deg) scaleX(1)`),offset:.3},
          {transform:T(ax,ay-40,`rotate(${ang}deg) scaleX(1)`),offset:.55},{transform:T(ax,ay-40,`rotate(${ang-side*40}deg) scaleX(.2)`),opacity:0}],
       {duration:1800,easing:'ease-in-out'},1850);
    setTimeout(()=>flash('rgba(57,255,106,.22)',250),560);return}
};
// hamid_scorpion's animated character: one shared frame for every copy on the page
const HSP={cols:12,n:103,ms:80};let hsi=0;
setInterval(()=>{if(!document.querySelector('.hspr'))return;hsi=(hsi+1)%HSP.n;const rows=Math.ceil(HSP.n/HSP.cols);
  document.documentElement.style.setProperty('--hsx',((hsi%HSP.cols)/(HSP.cols-1)*100)+'%');
  document.documentElement.style.setProperty('--hsy',(Math.floor(hsi/HSP.cols)/(rows-1)*100)+'%')},HSP.ms);
function spScorpion(c,x,tn,d,box,bubbles){
  c.style.aspectRatio='auto';c.style.width='100%';c.style.display='flex';c.style.justifyContent='center';
  const s=document.createElement('div');s.className='hspr';c.append(s);
  const cr=document.createElement('div');cr.className='spcrawl';cr.style.animationDelay=-(Math.random()*14).toFixed(2)+'s';
  (bubbles?box:d).append(cr)}
"""
STREAMER_JS = STREAMER_JS.replace("__HDIMG__", repr(HOTDOG_IMG)).replace("__SCIMG__", repr(SCORPION_IMG)).replace(
    "__RUNEIMG__", repr(RUNE_IMG))


# ── spinning gaming chair (special message of SandaligamingR3sTive & co.) ─────
# a 3D model (chair3d.py) pre-rendered from 48 angles into logo/chair_sprite.png; one shared ticker turns it
CHAIR_SVG = '<div class="chsp"></div>'
CHAIR_CSS = r"""
/* special message: the Sandali gaming chair – carbon fibre, red racing stripes + stitching, a 3D chair spinning round */
.sp-chair .sptint{overflow:hidden;border:1.6px solid #e8252f;box-shadow:0 0 6px rgba(216,30,42,.35);
  background:linear-gradient(115deg,transparent 58%,rgba(216,30,42,.38) 58% 61%,transparent 61% 64%,rgba(216,30,42,.22) 64% 67%,transparent 67%),
  repeating-linear-gradient(45deg,rgba(255,255,255,.05) 0 2px,transparent 2px 4px),repeating-linear-gradient(-45deg,rgba(255,255,255,.03) 0 2px,transparent 2px 4px),
  linear-gradient(#1a1a1d,#0a0a0c);background-color:rgba(10,10,12,.6)}
.sp-chair .sptint::before{content:"";position:absolute;inset:3.5px;border:1px dashed rgba(255,106,112,.55);border-radius:inherit}
.sp-chair .sptint::after{content:"";position:absolute;top:0;bottom:0;width:60px;left:-60px;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.07),transparent);animation:chsweep 4s linear infinite}
@keyframes chsweep{to{left:100%}}
.sp-chair .spc{aspect-ratio:auto;width:100%;display:flex;justify-content:center}
.chsp{position:relative;height:100%;aspect-ratio:120/156;flex:none;
  background:url(/logo/chair_sprite.png) var(--cfx,0%) var(--cfy,0%)/1200% 400% no-repeat}
.chsp::before{content:"";position:absolute;inset:-6% -14%;z-index:-1;border-radius:50%;
  background:radial-gradient(closest-side,rgba(255,255,255,.2),rgba(255,58,70,.13) 55%,transparent)}
"""
CHAIR_JS = r"""
// the 3D chair: same spin as the app (keeps turning, every 6 s someone gives it a 2.6-turn push)
setInterval(()=>{if(!document.querySelector('.chsp'))return;const t=performance.now()/1000,k=Math.min(1,(t%6)/1.4),e=k*k*(3-2*k);
  const turns=0.42*t+2.6*Math.floor(t/6)+2.6*e,i=Math.round((turns%1)*48)%48;
  document.documentElement.style.setProperty('--cfx',((i%12)/11*100)+'%');
  document.documentElement.style.setProperty('--cfy',(Math.floor(i/12)/3*100)+'%')},45);
"""


# ── lolitadiary (Kick): strawberry-milk pink, fawn spots, her animated picture ──────────────────────────────
# 15 frames in logo/lolita_girl.png (5 × 3), played by the same timeline as the app (streamer_art.LOLITA_SEQ)
from streamer_art import LOLITA_SEQ  # noqa: E402
LOLITA_CSS = r"""
/* special message: lolitadiary – strawberry-milk pink with fawn spots, her animated picture */
.sp-lolita .sptint{overflow:hidden;border:1.6px solid #ffd3df;box-shadow:0 0 7px rgba(255,143,177,.45);
  background:radial-gradient(circle at 12px 10px,rgba(255,246,238,.3) 0 2.2px,transparent 2.8px),
    radial-gradient(circle at 34px 27px,rgba(255,246,238,.3) 0 1.8px,transparent 2.4px),
    radial-gradient(circle at 25px 4px,rgba(255,246,238,.26) 0 1.5px,transparent 2px),
    linear-gradient(135deg,rgba(255,143,177,.84),rgba(243,154,92,.76));
  background-size:46px 38px,46px 38px,46px 38px,100% 100%;animation:lfglow 2.9s ease-in-out infinite}
@keyframes lfglow{50%{box-shadow:0 0 11px rgba(255,143,177,.6)}}
.sp-lolita .sptint::after{content:"";position:absolute;top:0;bottom:0;width:80px;left:-80px;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.1),transparent);animation:chsweep 5s linear infinite}
.sp-lolita .spc{aspect-ratio:auto;width:100%;display:flex;justify-content:center}
.lfsp{position:relative;height:100%;aspect-ratio:180/234;flex:none;background:url(/logo/lolita_girl.png) 0% 0%/500% 300% no-repeat}
.lfsp::before{content:"";position:absolute;inset:2% -12% 2%;z-index:-1;border-radius:50%;
  background:radial-gradient(closest-side,rgba(255,248,242,.75),rgba(255,228,236,.45) 60%,transparent)}
.msg.sp.sp-lolita{--spw:5.07em;--sph:6.5em}                       /* a bigger strip: 1.3 × (special_users.BIGGER) */
body:not(.bubbles) .msg.sp.sp-lolita{--spw:3.64em;--sph:4.42em}
"""
LOLITA_JS = r"""
// lolitadiary: her picture (12 fps, each copy at its own moment)
const LF_SEQ=__LFSEQ__;
function spLolita(c,tn){const s=document.createElement('div');s.className='lfsp';s._ph=Math.random()*37;c.append(s)}
setInterval(()=>{const t=performance.now()/1000;for(const s of document.querySelectorAll('.lfsp')){const i=LF_SEQ[Math.floor((t+s._ph)*12)%LF_SEQ.length];
  s.style.backgroundPosition=((i%5)/4*100)+'% '+(Math.floor(i/5)/2*100)+'%'}},1000/12);
""".replace("__LFSEQ__", str(LOLITA_SEQ))


# ── otokex (Kick): raspberry gingham, a stitched edge, her chibi (logo/otokex_girl.png, 8 × 12 frames) ────────
# The same timeline as the app (streamer_art.OTOKEX_SEQ); her mood is a class on the message: ok-puff, ok-shout …
from streamer_art import OTOKEX_SEQ, OTOKEX_SHOUT  # noqa: E402
_CLAW = "".join(f'<path d="M{x} {y}Q{x - l * .08 - 2.6:.1f} {y + l * .5:.1f} {x - l * .32:.1f} {y + l}Q{x - l * .06 + 2.6:.1f} {y + l * .55:.1f} {x} {y}Z"/>'
                for x, y, l in ((14, 4, 32), (27, 1, 38), (40, 3, 31)))
OTOKEX_CSS = r"""
/* special message: otokex – raspberry gingham with stitches; heats up, gets clawed, claims she is not angry */
.sp-otokex .sptint{overflow:hidden;border:none;box-shadow:inset 0 0 0 2.4px #fff0f6,0 0 7px rgba(255,92,158,.5);
  background:linear-gradient(90deg,rgba(255,255,255,.055) 50%,transparent 50%) 0 0/16px 16px,
    linear-gradient(rgba(255,255,255,.055) 50%,transparent 50%) 0 0/16px 16px,
    linear-gradient(135deg,rgba(154,26,85,.78),rgba(216,52,122,.74))}
.sp-otokex .sptint::before{content:"";position:absolute;inset:.6px;z-index:1;border-radius:inherit;border:1.2px dashed #e8356f}   /* stitches */
body.tfx-pack .sp-otokex .sptint{box-shadow:none}body.tfx-pack .sp-otokex .sptint::before{display:none}   /* the theme draws its own outline */
.okheat{position:absolute;inset:0;background:linear-gradient(0deg,rgba(255,18,48,.6),rgba(255,18,48,0));opacity:0}
.ok-puff .okheat{opacity:.8;transition:opacity 1.6s linear}.ok-shout .okheat{opacity:1}
.ok-hmph .okheat,.ok-cool .okheat,.ok-glare .okheat,.ok-smile .okheat{opacity:0;transition:opacity 1.4s ease-out}
.okclaw{position:absolute;top:50%;height:min(46px,90%);aspect-ratio:44/40;transform:translateY(-50%);opacity:0;overflow:visible}
.okclaw path{fill:rgba(74,6,32,.6);stroke:rgba(255,217,232,.75);stroke-width:1}
.ok-claw .okclaw{animation:okclaw 3s ease-out both}.ok-claw .okclaw.b{animation-delay:.36s}
@keyframes okclaw{0%{opacity:1;clip-path:inset(0 -20% 100% -20%)}8%{opacity:1;clip-path:inset(0 -20% -5% -20%)}45%{opacity:1}100%{opacity:0;clip-path:inset(0 -20% -5% -20%)}}
.msg.sp-otokex.ok-shout .body{animation:okshake .11s linear infinite}
@keyframes okshake{25%{transform:translateX(1.4px)}75%{transform:translateX(-1.4px)}}
.sp-otokex .spc{aspect-ratio:auto;width:100%;display:flex;justify-content:center}
.oksp{height:100%;aspect-ratio:180/234;flex:none;background:url(/logo/otokex_girl.png) 0% 0%/800% 1200% no-repeat}
.msg.sp.sp-otokex{--spw:5.07em;--sph:6.5em}                       /* a bigger strip: 1.3 × (special_users.BIGGER) */
body:not(.bubbles) .msg.sp.sp-otokex{--spw:3.64em;--sph:4.42em}
body.bubbles .msg.sp-otokex .head{margin-inline-end:calc(var(--spw) + 9.6em)}
.sp-otokex .spsay span{animation:none;transition:opacity .16s;background:#fff7fa;color:#a3123f;border-color:#ff5c9e}
.sp-otokex .spsay span:is(.cool,.laugh,.wave){color:#3a1428}
.sp-otokex .spsay span::after{border-left-color:#fff7fa}[dir=rtl].sp-otokex .spsay span::after{border-right-color:#fff7fa}
.ok-puff .spsay .puff,.ok-shout .spsay .shout,.ok-hmph .spsay .hmph,.ok-cool .spsay .cool,.ok-laugh .spsay .laugh,.ok-wave .spsay .wave{opacity:1}
"""
OTOKEX_JS = r"""
// otokex: her picture and mood (12 fps, each copy at its own moment)
const OK_SEQ=__OKSEQ__,OK_SHOUT=__OKSHOUT__;
function spOtokex(c,x,tn,d,m){const s=document.createElement('div');s.className='oksp';s._ph=Math.random()*41;s._m=d;c.append(s);
  tn.innerHTML='<div class="okheat"></div>'+['left:26%','left:58%'].map((p,i)=>`<svg class="okclaw${i?' b':''}" style="${p}" viewBox="0 0 44 40">__OKCLAW__</svg>`).join('');
  const L=m.sp_lines||{},say=document.createElement('div');say.className='spsay';
  for(const k in L){const e=document.createElement('span');e.className=k;e.textContent=L[k];e.dir='auto';say.append(e)}x.append(say)}
setInterval(()=>{const t=performance.now()/1000;for(const s of document.querySelectorAll('.oksp')){const n=Math.floor((t+s._ph)*12)%OK_SEQ.length,i=OK_SEQ[n];
  s.style.backgroundPosition=(i%8/7*100)+'% '+(Math.floor(i/8)/11*100)+'%';
  const mood=i<14?'glare':i<30?'puff':i<38?'shout':i<50?'hmph':i<64?'cool':i<78?'smile':i<86?'laugh':'wave',c=s._m.classList;
  if(s._mood!==mood){if(s._mood)c.remove('ok-'+s._mood);c.add('ok-'+mood);s._mood=mood}
  c.toggle('ok-claw',n>=OK_SHOUT&&n<OK_SHOUT+41)}},1000/12);
""".replace("__OKSEQ__", str(OTOKEX_SEQ)).replace("__OKSHOUT__", str(OTOKEX_SHOUT)).replace("__OKCLAW__", _CLAW)


# ── Miss Dawn (Kick): deep violet, a sun rising behind her, a few stars, her portrait (logo/dawn_girl.png, 10 × 10 frames) ──
from streamer_art import DAWN_SEQ  # noqa: E402
DAWN_CSS = r"""
/* special message: Miss Dawn – the same look as special_users._under_dawn */
.msg.sp-dawn{--bw:1.5px;--bcraw:#ff9cc6;--bc:color-mix(in srgb,#ff9cc6 calc(var(--ma,1)*100%),transparent)}
body:not(.dnlow) .msg.sp-dawn{--text:#fff4f9}body:not(.dnlow) .msg.sp-dawn .body{color:#fff4f9}  /* light words on her violet, in light themes too … */
.sp-dawn .reply{--user:#ffc4df}body.dnlow .sp-dawn .reply{--user:#a3205f}body.dnlow .sp-dawn .name{color:#a3205f!important}   /* … until it is mostly see-through */
.sp-dawn .sptint{overflow:hidden;border:none;background:linear-gradient(rgba(42,18,72,.93),rgba(77,26,98,.93));
  box-shadow:0 0 6px rgba(255,127,180,.35)}
.sp-dawn .head .sptint{background:rgba(42,18,72,.93)}
.dnsky,.dnsun{position:absolute;inset-inline-end:2.6em}
.dnsky{bottom:0;width:0;height:100%}
.dnsky::before{content:"";position:absolute;bottom:-92%;left:-80vw;width:160vw;height:184%;opacity:.86;
  background:radial-gradient(closest-side,rgba(255,122,156,.84),rgba(224,72,154,.5) 40%,rgba(160,58,168,0));animation:dnsky 9s ease-in-out infinite;animation-delay:inherit}
.dnsun{bottom:0;width:0;height:0}
.dnsun::before{content:"";position:absolute;width:5em;height:5em;left:-2.5em;bottom:-1.45em;border-radius:50%;
  background:linear-gradient(rgba(255,217,168,.95),rgba(255,154,134,.8) 50%,rgba(255,95,162,.35));animation:dnsun 9s ease-in-out infinite;animation-delay:inherit}
body:not(.bubbles) .dnsun::before{width:3.9em;height:3.9em;left:-1.95em;bottom:-1.13em}
@keyframes dnsky{0%,100%{transform:scale(.9);opacity:.8}50%{transform:scale(1.08);opacity:1}}
@keyframes dnsun{50%{transform:translateY(-12%)}}
.dnst{position:absolute;width:var(--r);height:var(--r);opacity:.15;animation:dnst var(--p) linear infinite}
.dnst path{fill:#fff}.dnst:nth-child(3n) path{fill:#ffd3e6}
@keyframes dnst{0%,50%,100%{opacity:.15;transform:scale(.75)}25%{opacity:.75;transform:scale(1.1)}}
body.tfx-pack .sp-dawn .sptint{box-shadow:none}
.sp-dawn .spc{aspect-ratio:auto;width:100%;display:flex;justify-content:center}
.dnsp{height:100%;aspect-ratio:180/234;flex:none;background:url(/logo/dawn_girl.png) 0% 0%/1000% 1000% no-repeat}
[dir=rtl].sp-dawn .dnsp,[dir=rtl] .sp-dawn .dnsp{transform:scaleX(-1)}      /* she looks toward the text */
.msg.sp.sp-dawn{--spw:5.07em;--sph:6.5em}                         /* a bigger strip: 1.3 × (special_users.BIGGER) */
body:not(.bubbles) .msg.sp.sp-dawn{--spw:3.64em;--sph:4.42em}
body.shp.shfull.bubbles .msg.sp-dawn .head{background:none!important}body.shp.shfull.bubbles .msg.sp-dawn .head::after{content:none!important}
body.shp.shfull.bubbles .sp-dawn .head .sptint{display:none}   /* one card: the box's tint lies under the name too */
body.glass.bubbles .sp-dawn .head .sptint{display:none}body.glass.bubbles .msg.sp-dawn .box{position:static}   /* glass: one pane, the tint fills all of it */
body.glass .msg.sp-dawn .sptint{border-radius:var(--glr)}body.glass.bubbles .msg.sp-dawn .head{margin-inline-end:calc(var(--spw) + 6px)}
body.shp.shfull.bubbles .msg.sp-dawn .head{padding-inline-end:calc(var(--spw) + 8px)!important}   /* … and she never covers it */
"""
DAWN_JS = r"""
// Miss Dawn: her picture (12 fps, each copy at its own moment), the light and the stars behind it.  The stars stay around
// her and along the edges: between Persian letters they would look like dots
const DN_SEQ=__DNSEQ__;
function dnTone(c){const h=/^#([0-9a-f]{6})/i.exec(c.color_text||''),v=h?[0,2,4].map(i=>parseInt(h[1].substr(i,2),16)):[255];     // = special_users.faded_light
  document.body.classList.toggle('dnlow',MA<.55&&!document.body.classList.contains('glass')&&(Math.max(...v)+Math.min(...v))/510<.45)}
function spDawn(c,tn){const s=document.createElement('div');s.className='dnsp';s._ph=Math.random()*43;c.append(s);
  const dl=(-Math.random()*9).toFixed(2)+'s';let h=`<div class="dnsky" style="animation-delay:${dl}"></div><div class="dnsun" style="animation-delay:${dl}"></div>`;
  for(let i=0;i<9;i++){const p=(4.5+Math.random()*4).toFixed(2);
    h+=`<svg class="dnst" viewBox="-1 -1 2 2" style="${i%2?`inset-inline-end:${(.3+6.2*Math.random()).toFixed(1)}em;top:${(10+75*Math.random()).toFixed(1)}%`:`left:${(3+80*Math.random()).toFixed(1)}%;${Math.random()<.5?'top':'bottom'}:${(1+2*Math.random()).toFixed(1)}px`};--r:${(3.4+4*Math.random()).toFixed(1)}px;--p:${p}s;animation-delay:-${(Math.random()*p).toFixed(2)}s"><path d="M0 -1Q.13 -.13 1 0Q.13 .13 0 1Q-.13 .13 -1 0Q-.13 -.13 0 -1Z"/></svg>`}
  tn.innerHTML=h}
setInterval(()=>{const t=performance.now()/1000;for(const s of document.querySelectorAll('.dnsp')){const i=DN_SEQ[Math.floor((t+s._ph)*12)%DN_SEQ.length];
  s.style.backgroundPosition=(i%10/9*100)+'% '+(Math.floor(i/10)/9*100)+'%'}},1000/12);
""".replace("__DNSEQ__", str(DAWN_SEQ))
