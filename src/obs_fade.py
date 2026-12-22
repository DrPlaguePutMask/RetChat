""""Message opacity" on the OBS page for the colours written straight into theme CSS.

The settings' colours are faded by the page itself (obs_server maC); the built-in themes' own rules, though, have
fixed colours in them – an ink outline, a fire glow, a halftone pattern.  ``fade(css)`` rewrites every rule that
styles a message (its box, name tab or outline) so those colours carry ``var(--ma)`` as well, and points the
pictures such rules use (``var(--zigzag)`` …) at a faded copy the page makes (``--zigzag-ma``, see MA_IMG_JS).

Left alone: text colours, badges, names, profile pictures, reply cards, and the layers that already fade as a whole
(special looks, pack layers, event cards, glass).

Outline and glow: they are drop-shadows of the whole message, and a drop-shadow also lies BEHIND the message – a
see-through box showed it as a box full of the border colour.  Below 100 % they are therefore drawn by a layer of
their own (.msil, OUTLINE_JS): a solid copy of the message's shape with the same filters, and that shape cut out of
it.  ``fade`` gives the layer a copy of every filter / animation rule a message has, so themes need nothing extra.
"""
from __future__ import annotations

import re
from typing import List, Tuple

_MSG = re.compile(r"\.msg\b|\.box\b|\.head\b")
_SKIP_SEL = re.compile(r"\.name|badge|\.bd-|\.bd\b|avatar|emote|\.plat|\.reply|\.rn\b|\.rt\b|\.time|\.e[uin]\b|\.eimg|"
                       r"\.sp|\.pk|\.lf|\.gl\b|\.gk\b|#chat|body\.glass|\.evt|\.evrow|\.ss[a-z]?\b")
_SKIP_PROP = {"color", "text-shadow", "-webkit-text-stroke", "-webkit-text-stroke-color", "-webkit-text-fill-color",
              "text-decoration-color", "caret-color", "font", "font-family", "content", "opacity"}
_HEX = re.compile(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})\b")
_RGB = re.compile(r"rgba?\(\s*([\d.]+%?)\s*,\s*([\d.]+%?)\s*,\s*([\d.]+%?)\s*(?:,\s*([\d.]+%?)\s*)?\)")
_URL = re.compile(r"url\((?:\"[^\"]*\"|'[^']*'|[^)]*)\)")
_IMGVAR = re.compile(r"--([\w-]+)\s*:\s*url\(\s*[\"']?data:image/(svg\+xml|png|webp|gif|jpeg)")


def _alpha(a: str) -> float:
    return float(a[:-1]) / 100 if a.endswith("%") else float(a)


def _hex(m: re.Match) -> str:
    h = m.group(1)
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
    return f"rgb({r} {g} {b}/calc({a:.3g} * var(--ma,1)))"


def _rgb(m: re.Match) -> str:
    a = _alpha(m.group(4)) if m.group(4) else 1.0
    return f"rgb({m.group(1)} {m.group(2)} {m.group(3)}/calc({a:.3g} * var(--ma,1)))"


def _value(v: str, imgs: set) -> str:
    out, last = [], 0
    for u in _URL.finditer(v):                      # never inside url(…): data URIs have '#' and 'rgb(' in them
        out.append(_colours(v[last:u.start()], imgs))
        out.append(u.group(0))
        last = u.end()
    out.append(_colours(v[last:], imgs))
    return "".join(out)


def _colours(s: str, imgs: set) -> str:
    s = _RGB.sub(_rgb, s)
    s = _HEX.sub(_hex, s)
    s = s.replace("var(--user)", "var(--userma,var(--user))")     # the name colour, when a glow uses it (maRefresh)
    return re.sub(r"var\(--([\w-]+)\)", lambda m: f"var(--{m.group(1)}-ma,var(--{m.group(1)}))" if m.group(1) in imgs
                  else m.group(0), s)


def _decls(body: str, imgs: set) -> str:
    parts = []
    for d in re.split(r";(?![^(]*\))", body):        # not the ';' inside url(data:…;base64)
        if ":" not in d:
            parts.append(d)
            continue
        k, v = d.split(":", 1)
        parts.append(d if k.strip().lower() in _SKIP_PROP or k.strip().startswith("--") else f"{k}:{_value(v, imgs)}")
    return ";".join(parts)


_ANIM = re.compile(r"animation(?:-name)?\s*:\s*([^;}]*)")


def fade(css: str) -> Tuple[str, List[str]]:
    """→ (the CSS with faded message colours, names of the picture variables those rules use)."""
    frames = set()                                  # animations of message rules: their keyframes fade as well
    for m in re.finditer(r"([^{}]*)\{([^{}]*)\}", css):
        if _MSG.search(m.group(1)) and not _SKIP_SEL.search(m.group(1)):
            for a in _ANIM.findall(m.group(2)):
                frames |= set(re.findall(r"[A-Za-z_][\w-]*", a))
    return _fade(css, frames)


def _fade(css: str, frames: set) -> Tuple[str, List[str]]:
    imgs = set(m.group(1) for m in _IMGVAR.finditer(css))
    used: set = set()
    out, i, n = [], 0, len(css)
    depth_at = []                                    # inside @keyframes / @media: their inner "selectors" are kept
    while i < n:
        j = css.find("{", i)
        if j < 0:
            out.append(css[i:])
            break
        k = css.find("}", i)
        if 0 <= k < j:                               # the end of an @-block
            out.append(css[i:k + 1])
            if depth_at:
                depth_at.pop()
            i = k + 1
            continue
        sel = css[i:j]
        if sel.strip().startswith("@"):
            out.append(css[i:j + 1])
            depth_at.append(sel)
            i = j + 1
            continue
        k = css.find("}", j)
        if k < 0:
            out.append(css[i:])
            break
        body = css[j + 1:k]
        kf = next((a for a in depth_at if "keyframes" in a), None)
        mine = kf is not None and kf.split()[-1] in frames
        if (mine or kf is None) and (mine or (_MSG.search(sel) and not _SKIP_SEL.search(sel))):
            new = _decls(body, imgs)
            used |= {v for v in imgs if f"var(--{v}-ma," in new}
            body = new
        out.append(sel + "{" + body + "}" + ("" if kf is not None else _outline_rule(sel, body)))
        i = k + 1
    return "".join(out), sorted(used)


def _outline_rule(sel: str, body: str) -> str:
    """The rule for the outline layer (.msil) of a message rule with a filter or an animation, or ""."""
    keep = [d for d in re.split(r";(?![^(]*\))", body)
            if re.match(r"\s*(?:filter|animation(?:-[a-z]+)?)\s*:", re.sub(r"/\*.*?\*/", "", d, flags=re.S))]
    if not keep:
        return ""
    sels = []
    for s in re.split(r",(?![^(]*\))", re.sub(r"/\*.*?\*/", "", sel, flags=re.S)):
        plain = re.sub(r"\[[^\]]*\]", "", s)
        while re.search(r"\([^()]*\)", plain):
            plain = re.sub(r"\([^()]*\)", "", plain)
        last = re.split(r"[\s>+~]+", plain.strip())[-1]
        if re.search(r"\.(?:msg|evrow)(?![\w-])", last) and "::" not in last:
            sels.append(s.strip() + " .msil")
    return "\n" + ",".join(sels) + "{" + ";".join(keep) + "}" if sels else ""


OUTLINE_CSS = """
.msg.mal,.row.evrow.mal{filter:none!important;position:relative;isolation:isolate}
.mscut,.msil,.msil i{position:absolute!important;pointer-events:none}
.mscut,.msil{inset:0;z-index:-1}
.msil{transform:none!important;opacity:1!important}
.msil i{background:var(--bcraw,#000)}      /* cut away; only its soft edge pixels are left */
.evrow .msil i{background:var(--evbd,var(--ec))}
"""

# msSil(d): d = a message (.msg) or the row of an event card. Its outline layer, only while "Message opacity" is < 100 %.
OUTLINE_JS = r"""
const MS_ALL='M-600 -600H6000V6000H-600Z';
const msLen=(v,full)=>{let n=0;for(const m of v.matchAll(/([+-]?)\s*([\d.]+)(px|%)/g))n+=(m[1]==='-'?-1:1)*m[2]*(m[3]==='%'?full/100:1);return n};
// the element's visible shape (polygon or rounded box) as an svg path, moved by x, y
function msPath(el,w,h,x,y){const cs=getComputedStyle(el),P=(a,b)=>(a+x).toFixed(2)+' '+(b+y).toFixed(2),pg=/^polygon\((.*)\)$/.exec(cs.clipPath);
  if(pg)return 'M'+pg[1].replace(/^\s*(evenodd|nonzero)\s*,/,'').split(/,(?![^(]*\))/).map(p=>{const c=p.match(/calc\([^)]*\)|\S+/g);return P(msLen(c[0],w),msLen(c[1],h))}).join('L')+'Z';
  if(el.classList.contains('evt')&&document.body.classList.contains('evc-ticket')){const m=h/2,k=7.2;   // a ticket: a round bite on both sides
    return `M${P(0,0)}L${P(w,0)}L${P(w,m-k)}A${k} ${k} 0 0 0 ${P(w,m+k)}L${P(w,h)}L${P(0,h)}L${P(0,m+k)}A${k} ${k} 0 0 0 ${P(0,m-k)}Z`}
  let r=['TopLeft','TopRight','BottomRight','BottomLeft'].map(c=>{const v=cs['border'+c+'Radius'].split(' ');return [msLen(v[0],w),msLen(v[1]||v[0],h)]});
  const f=Math.min(1,w/((r[0][0]+r[1][0])||1),w/((r[2][0]+r[3][0])||1),h/((r[0][1]+r[3][1])||1),h/((r[1][1]+r[2][1])||1));r=r.map(q=>[q[0]*f,q[1]*f]);
  const A=(q,a,b)=>q[0]&&q[1]?`A${q[0]} ${q[1]} 0 0 1 ${P(a,b)}`:`L${P(a,b)}`;
  return `M${P(r[0][0],0)}L${P(w-r[1][0],0)}${A(r[1],w,r[1][1])}L${P(w,h-r[2][1])}${A(r[2],w-r[2][0],h)}L${P(r[3][0],h)}${A(r[3],0,h-r[3][1])}L${P(0,r[0][1])}${A(r[0],r[0][0],0)}Z`}
function msDrop(d){if(d._ms){d._ms.remove();d._ms=null}d.classList.remove('mal')}
function msSil(d){if(!d.isConnected)return;const B=document.body.classList,ev=d.classList.contains('evrow');
  if(MA>=0.999||MA<0.004||B.contains('glass'))return msDrop(d);                                          // 0 %: every colour is gone anyway
  let els=ev?[d.querySelector('.evt')]:B.contains('bubbles')?[d.querySelector('.head'),d.querySelector('.box')]:[d];
  if(els.length>1&&els[1]&&B.contains('shfull')&&!B.contains('shbar'))els=[els[1]];                                             // one card: the box is behind the name too
  if(els.some(e=>!e))return msDrop(d);
  if(els[0]===d){const m=/[\/,]\s*([\d.]+%?)\s*\)$/.exec(getComputedStyle(d).backgroundColor);           // Compact without a filled strip: nothing to shine through
    if(m&&parseFloat(m[1])<.004&&/^(rgba|color)/.test(getComputedStyle(d).backgroundColor))return msDrop(d)}
  d.classList.add('mal');let c=d._ms;
  if(!c||c.parentNode!==d){c=d._ms=document.createElement('span');c.className='mscut';c.setAttribute('aria-hidden','true');
    const s=document.createElement('span');s.className='msil';c.append(s);d.append(c)}
  const s=c.firstChild,cut=[c,s];while(s.children.length<els.length)s.append(document.createElement('i'));while(s.children.length>els.length)s.lastChild.remove();
  c.style.clipPath=s.style.clipPath='';
  els.forEach((e,k)=>{const w=e.offsetWidth,h=e.offsetHeight,x=e===d?-d.clientLeft:e.offsetLeft,y=e===d?-d.clientTop:e.offsetTop,i=s.children[k];
    i.style.cssText=`left:${x}px;top:${y}px;width:${w}px;height:${h}px;clip-path:path("${msPath(e,w,h,0,0)}")`;
    cut[k].style.clipPath=`path(evenodd,"${MS_ALL}${msPath(e,w,h,x,y)}")`})}
const MS_RO=new ResizeObserver(es=>{for(const d of new Set(es.map(e=>e.target.closest('.msg,.evrow'))))if(d)msSil(d)});
function msWatch(d){msSil(d);if(MA>=0.999)return;MS_RO.observe(d);for(const e of d.querySelectorAll('.head,.box,.evt'))MS_RO.observe(e)}
function msAll(){MS_RO.disconnect();for(const d of document.querySelectorAll('#chat .msg,#chat .row.evrow'))msWatch(d)}
"""


# The page keeps a faded copy of each such picture in --<name>-ma (svg: an opacity on its root, others: a canvas).
MA_IMG_JS = r"""
const MA_IMG={};
function maImgs(){const rs=getComputedStyle(document.documentElement),r=document.documentElement.style;
  for(const k of MA_IMGVARS){let o=MA_IMG[k];if(o===undefined)o=MA_IMG[k]=rs.getPropertyValue('--'+k).trim();
    if(!o||MA>=0.999){r.removeProperty('--'+k+'-ma');continue}
    const m=/url\(\s*["']?(data:image\/[^"')]+)["']?\s*\)/.exec(o);if(!m)continue;const src=m[1];
    if(src.startsWith('data:image/svg+xml')){let s=src,pre=s.slice(0,s.indexOf(',')+1),body=s.slice(pre.length),b64=/;base64,$/.test(pre);
      let xml=b64?atob(body):decodeURIComponent(body);xml=xml.replace(/<svg\b/,`<svg opacity="${MA.toFixed(3)}"`);
      r.setProperty('--'+k+'-ma',`url("data:image/svg+xml,${encodeURIComponent(xml)}")`);continue}
    const im=new Image(),want=MA;im.onload=()=>{if(want!==MA)return;const c=document.createElement('canvas');c.width=im.naturalWidth;c.height=im.naturalHeight;
      const g=c.getContext('2d');g.globalAlpha=want;g.drawImage(im,0,0);r.setProperty('--'+k+'-ma',`url("${c.toDataURL()}")`)};im.src=src}}
"""
