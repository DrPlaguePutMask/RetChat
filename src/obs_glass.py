"""The "Liquid Glass" themes on the OBS page – the browser twin of glass.py (same numbers).

The page cannot see the OBS sources under it, so it fetches small pictures of that source from RetChat
(``/backdrop``, see obs_link.py), draws the right piece into every message and bends it with an SVG displacement map.
Without pictures the messages keep their lit edge and a light sheen (``body.gflat``).

``glProfile`` and ``glMap`` are adapted from archisvaze/liquid-glass (https://github.com/archisvaze/liquid-glass):
MIT License, Copyright (c) 2026 Archis Vaze.  Permission is hereby granted, free of charge, to any person obtaining a
copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following
conditions: The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.  THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN
ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
"""

import json

import glass

_RIM = ",".join(f"rgba(255,255,255,{a}) {at * 100:g}%" for at, a in glass.RIM)

GLASS_CSS = r"""
body.glass .msg,body.glass .evt{position:relative;isolation:isolate;--glr:__R__px}
body.glass:not(.bubbles) .msg{--glr:__L__px}
body.glass .gl{position:absolute;inset:0;z-index:-1;pointer-events:none;border-radius:var(--glr);overflow:hidden;
  box-shadow:0 8px 26px rgba(0,0,0,.16),0 1px 3px rgba(0,0,0,.10)}
body.glass .gl>*{position:absolute;inset:0;display:block;border-radius:inherit}
body.gflat .gl canvas{display:none}
.gl .gd{background:#000;opacity:0;transition:opacity .5s}
body.gflat .gl .gd{opacity:__F3__!important}
body.gflat .gl .gs{background:linear-gradient(rgba(255,255,255,__F0__),rgba(255,255,255,__F1__) 45%,rgba(255,255,255,__F2__))}
.gl .gt{background:var(--bubble)}
.evt>.gl .gk{background:linear-gradient(90deg,color-mix(in srgb,var(--ec) 42%,transparent),transparent 66%)}
.evt[dir=rtl]>.gl .gk{background:linear-gradient(270deg,color-mix(in srgb,var(--ec) 42%,transparent),transparent 66%)}
.gl .gr{box-shadow:inset 0 0 9px rgba(255,255,255,.28),inset 1px 2px 3px -1px rgba(255,255,255,.65),inset -1px -2px 3px -1px rgba(255,255,255,.45)}
.gl .gr::before{content:"";position:absolute;inset:0;border-radius:inherit;padding:1.4px;background:conic-gradient(from -50deg,__RIM__);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}
.msg.trig>.gl .gr::before{background:var(--tc);padding:2px}
.msg.fx-glow>.gl .gr::before,.msg.fx-pulse>.gl .gr::before,.msg.fx-rainbow>.gl .gr::before{background:var(--fxc);padding:1.8px}
.gl .gg{inset:0 auto 0 0!important;width:var(--glb);border-radius:0!important;opacity:var(--fxa,.8);
  background:linear-gradient(115deg,transparent 18%,rgba(255,255,255,.40) 50%,transparent 82%);animation:glglint 9s linear infinite}
@keyframes glglint{0%{transform:translateX(-110%);animation-timing-function:cubic-bezier(.45,0,.55,1)}11.1%,100%{transform:translateX(var(--glx))}}
body.glass.bubbles .msg .head{background:none!important;border-color:transparent!important;box-shadow:none;margin-inline-end:0;padding:8px 17px 2px}
body.glass.bubbles .msg .box{background:none!important;border-color:transparent!important;box-shadow:none;padding:3px 17px 9px}
body.glass:not(.bubbles) .msg{background:none!important;border-color:transparent!important;padding:2px 9px}
body.glass .msg,body.glass .evt{text-shadow:0 0 2px rgba(0,0,0,.32),0 1px 4px rgba(0,0,0,.34)!important}
body.glass .row.evrow{filter:none}
body.glass .evt{overflow:visible;animation:none;border-color:transparent!important;border-radius:var(--glr);background:none;
  padding:.55em 1.2em .6em 1.3em}
body.glass .evt[dir=rtl]{background:none;padding:.55em 1.3em .6em 1.2em}
body.glass .evt::before{inset-block:26%;inset-inline-start:8px;width:3px;border-radius:2px}
#gldefs{position:absolute;width:0;height:0}
"""
for _k, _v in (("__RIM__", _RIM), ("__R__", f"{glass.RADIUS:g}"), ("__L__", f"{glass.LINE_R:g}"),
               *((f"__F{_i}__", str(_a)) for _i, _a in enumerate(glass.FLAT))):
    GLASS_CSS = GLASS_CSS.replace(_k, _v)

GLASS_JS = r"""
// Liquid Glass (glass.py): the picture behind the chat, bent inside every message
const GL=__GL__,GLS=new Set();let GLON=null,GLPIC=null,GLMAP=null,GLLUM=null,GLSEQ=0,GLN=0,GLRUN=0,GLRAF=0,GLSHOWN=-1;
function glProfile(bezel,thick){const S=128,eta=1/GL.ior,H=x=>Math.pow(1-Math.pow(1-x,4),.25),o=[];           // (c) Archis Vaze, MIT
  for(let i=0;i<S;i++){const x=i/S,y=H(x),d=(H(x+1e-4)-y)/1e-4,m=Math.hypot(d,1),nx=-d/m,ny=-1/m,k=1-eta*eta*(1-ny*ny);
    if(k<0){o.push(0);continue}const s=Math.sqrt(k),rx=-(eta*ny+s)*nx,ry=eta-(eta*ny+s)*ny;o.push(rx*((y*bezel+thick)/ry))}return o}
function glMap(w,h,r,bezel,prof,max){const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d'),im=g.createImageData(w,h),d=im.data;
  for(let i=0;i<d.length;i+=4){d[i]=d[i+1]=128;d[i+3]=255}                                                       // (c) Archis Vaze, MIT
  const in2=Math.max(r-bezel,0)**2,out2=(r+1)**2;
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){const x=i<r?i-r:i>=w-r?i-w+r:0,y=j<r?j-r:j>=h-r?j-h+r:0,q=x*x+y*y;if(q>out2||q<in2)continue;
    const s=Math.sqrt(q);if(!s)continue;const a=s<r?1:1-(s-r),v=(prof[Math.max(0,Math.min(127,((r-s)/bezel*128)|0))]||0)/max*127*a,n=(j*w+i)*4;
    d[n]=(128-x/s*v+.5)|0;d[n+1]=(128-y/s*v+.5)|0}
  g.putImageData(im,0,0);return c.toDataURL()}
function glDefs(){let s=document.getElementById('gldefs');if(!s){s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.id='gldefs';document.body.append(s)}return s}
function glLens(e,w,h){const r=Math.floor(Math.min(parseFloat(getComputedStyle(e).borderTopLeftRadius)||0,w/2,h/2)),bz=Math.max(2,Math.min(GL.bezel,r-1,h/2-1)),
    pr=glProfile(bz,Math.min(GL.thick,h*1.1)),mx=Math.max(...pr.map(Math.abs))||1,id=e._id||(e._id='glf'+(++GLN)),old=document.getElementById(id);if(old)old.remove();
  const one=(k,n)=>`<feDisplacementMap in="SourceGraphic" in2="m" scale="${(mx*k).toFixed(1)}" xChannelSelector="R" yChannelSelector="G" result="d${n}"/>`+
    `<feColorMatrix in="d${n}" values="${[0,1,2].map(i=>[0,1,2,3,4].map(j=>i===n&&j===n?1:0).join(' ')).join(' ')} 0 0 0 1 0" result="c${n}"/>`;
  const t=document.createElement('template');t.innerHTML=`<svg xmlns="http://www.w3.org/2000/svg"><filter id="${id}" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">`+
    `<feImage href="${glMap(w,h,r,bz,pr,mx)}" x="0" y="0" width="${w}" height="${h}" result="m"/>${one(1.1,0)}${one(1,1)}${one(.9,2)}`+
    `<feBlend in="c0" in2="c1" mode="screen" result="s"/><feBlend in="s" in2="c2" mode="screen" result="t"/><feColorMatrix in="t" type="saturate" values="${GL.sat[GLON]}"/></filter></svg>`;
  glDefs().append(t.content.firstChild.firstChild);e._cv.style.filter=`url(#${id})`}
function glOne(e,fresh){const b=e.parentElement,w=b.offsetWidth,h=b.offsetHeight;if(!w||!h)return;
  if(e._w!==w||e._h!==h){e._w=w;e._h=h;e._lens=0;e._cv.width=w;e._cv.height=h;e.style.setProperty('--glb',Math.max(40,h*1.6)+'px');e.style.setProperty('--glx',w+'px');fresh=true}
  if(!GLPIC||!GLMAP)return;const q=b.getBoundingClientRect();if(q.bottom<0||q.top>innerHeight)return;
  if(!fresh&&Math.abs(q.left-e._x)<.3&&Math.abs(q.top-e._y)<.3)return;e._x=q.left;e._y=q.top;
  if(!e._lens){glLens(e,w,h);e._lens=1}
  const [u0,ku,v0,kv]=GLMAP,W=GLPIC.width,H=GLPIC.height,g=e._cv.getContext('2d');g.clearRect(0,0,w,h);
  g.drawImage(GLPIC,(u0+q.left*ku)*W,(v0+q.top*kv)*H,w*ku*W,h*kv*H,0,0,w,h);
  if(GLLUM){let t=0,n=0;const [lw,lh,ld]=GLLUM,c=(v,m)=>Math.max(0,Math.min(m-1,Math.floor(v*m)));       // bright picture → a little darker behind the text
    for(let j=c(v0+q.top*kv,lh),J=c(v0+q.bottom*kv,lh);j<=J;j++)for(let i=c(u0+q.left*ku,lw),I=c(u0+q.right*ku,lw);i<=I;i++){const k=(j*lw+i)*4;t+=(Math.max(ld[k],ld[k+1],ld[k+2])+Math.min(ld[k],ld[k+1],ld[k+2]))/2;n++}
    e._dm.style.opacity=Math.max(0,Math.min(GL.dim[2],(t/Math.max(1,n)/255-GL.dim[0])*GL.dim[1])).toFixed(3)}}
function glTick(){GLRAF=0;if(!GLON)return;const fresh=GLSHOWN!==GLSEQ;GLSHOWN=GLSEQ;
  for(const e of GLS){if(!e.isConnected){GLS.delete(e);const f=e._id&&document.getElementById(e._id);if(f)f.remove();continue}glOne(e,fresh)}
  GLRAF=requestAnimationFrame(glTick)}
async function glPoll(run){const wait=ms=>new Promise(r=>setTimeout(r,ms)),cv=document.createElement('canvas'),lm=document.createElement('canvas');
  while(run===GLRUN){try{const r=await fetch('/backdrop?n='+GLSEQ,{cache:'no-store'});if(run!==GLRUN)return;const n=+r.headers.get('X-Seq')||0;
      if(r.status===200){const bm=await createImageBitmap(await r.blob()),m=JSON.parse(r.headers.get('X-Map'));if(run!==GLRUN)return;
        cv.width=bm.width;cv.height=bm.height;const g=cv.getContext('2d'),b=GL.blur[GLON]*m[1]*bm.width;g.drawImage(bm,0,0);if(b>.3){g.filter=`blur(${b.toFixed(1)}px)`;g.drawImage(bm,0,0);g.filter='none'}
        lm.width=64;lm.height=36;const l=lm.getContext('2d',{willReadFrequently:true});l.drawImage(bm,0,0,64,36);GLLUM=[64,36,l.getImageData(0,0,64,36).data];
        bm.close();GLPIC=cv;GLMAP=m;GLSEQ=n;document.body.classList.remove('gflat')}
      else if(r.status===204){GLSEQ=n;if(r.headers.get('X-None')){GLPIC=null;document.body.classList.add('gflat')}}
      else{GLPIC=null;document.body.classList.add('gflat');await wait(5000)}}
    catch(e){GLPIC=null;document.body.classList.add('gflat');await wait(3000)}}}
function glWatch(d){if(!GLON||!d)return;if(d.querySelector(':scope>.gl'))return;const e=document.createElement('div');e.className='gl';
  e.innerHTML='<canvas></canvas><i class="gd"></i><i class="gs"></i><i class="gt"></i>'+(d.classList.contains('evt')?'<i class="gk"></i>':'')+'<i class="gr"></i><i class="gg"></i>';
  e._cv=e.firstChild;e._dm=e.children[1];d.prepend(e);GLS.add(e);glOne(e,true)}
function glSet(mode){mode=mode||null;const b=document.body.classList;if(mode===GLON&&!!mode===b.contains('glass'))return;GLON=mode;GLRUN++;b.toggle('glass',!!mode);
  for(const e of document.querySelectorAll('.gl'))e.remove();GLS.clear();const s=document.getElementById('gldefs');if(s)s.remove();GLPIC=null;GLSEQ=0;
  if(!mode||RAINONLY||VIEWERS){b.remove('gflat');return}
  b.add('gflat');for(const d of document.querySelectorAll('#chat .msg,#chat .evt'))glWatch(d);glPoll(GLRUN);if(!GLRAF)GLRAF=requestAnimationFrame(glTick)}
""".replace("__GL__", json.dumps({"bezel": glass.BEZEL, "thick": glass.THICK, "ior": glass.IOR, "blur": glass.BLUR,
                                  "sat": {"clear": 1.2, "frost": 1.5}, "dim": [glass.DIM_FROM, glass.DIM_BY, glass.DIM_MAX]}))
