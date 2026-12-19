""""Message opacity" on the OBS page for the colours written straight into theme CSS.

The settings' colours are faded by the page itself (obs_server maC); the built-in themes' own rules, though, have
fixed colours in them – an ink outline, a fire glow, a halftone pattern.  ``fade(css)`` rewrites every rule that
styles a message (its box, name tab or outline) so those colours carry ``var(--ma)`` as well, and points the
pictures such rules use (``var(--zigzag)`` …) at a faded copy the page makes (``--zigzag-ma``, see MA_IMG_JS).

Left alone: text colours, badges, names, profile pictures, reply cards, and the layers that already fade as a whole
(special looks, pack layers, event cards, glass).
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
        out.append(sel + "{" + body + "}")
        i = k + 1
    return "".join(out), sorted(used)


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
