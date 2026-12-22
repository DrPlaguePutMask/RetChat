"""OBS page: the donor's name and amount over a gift donation's media – the same drawing as media_names.NamePainter.

The data comes checked, with finished words, from media_names.build(); here they are only drawn on a canvas (fillText),
so a name can never become HTML."""

import json

from media_names import LETTERINGS

FACES = {"": ["RetChat Names", "/names.ttf", 1],
         **{k: ["RetChat " + k, f"/names-{k}.ttf", v["edge"]] for k, v in LETTERINGS.items()}}

NAMES_JS = r"""
// ── donor's name and amount over the media (media_names.py) ──
const nmFonts={},NM_FACES=__FACES__;                              // lettering → [font, address, how thick its edges are]
function nmLoad(N){const need=new Set(['']);for(const L of N.lines){const k=N.styles[L.style].lettering;if(NM_FACES[k])need.add(k)}
  return Promise.all([...need].map(k=>nmFonts[k]||(nmFonts[k]=new FontFace(NM_FACES[k][0],`url(${NM_FACES[k][1]})`).load().then(f=>{document.fonts.add(f)}).catch(()=>{}))))}
function nmAuto(lines,r,W,H){const[x,y,w,h]=r,size=Math.max(H*.034,Math.min(H*.085,h*.12)),most=Math.max(w*.94,W*.3),sizes=lines.map(L=>L.wide?Math.min(size*L.k,most/L.wide):size*L.k),
    tall=sizes.reduce((a,s)=>a+s*1.15,0);
  let top=h>=size*4.5&&tall<=h*.6?y+h-tall-size*.25:y+h+tall+size*.2<=H?y+h+size*.1:Math.max(0,y-tall-size*.1);
  return lines.map((L,i)=>{const s=sizes[i];top+=s*1.15;return{...L,x:x+w/2,y:top-s*.25,size:s,max_width:most}})}
function nmPic(L,S,dpr){const z=L.size,c=document.createElement('canvas'),g=c.getContext('2d'),face=NM_FACES[S.lettering]||NM_FACES[''],e=z*face[2],font=`${z}px '${face[0]}','RetChat Names','Segoe UI Emoji','Segoe UI',sans-serif`;
  const set=()=>{g.font=font;g.direction=L.rtl?'rtl':'ltr';g.textAlign='center';g.textBaseline='alphabetic';g.lineJoin='round';g.lineCap='round'};
  set();const m=g.measureText(L.text),wide=Math.max(1,2*Math.max(m.actualBoundingBoxLeft,m.actualBoundingBoxRight)),f=Math.min(1,L.max_width/wide,L.fit||1),
    pad=z*.62,left=-m.actualBoundingBoxLeft-pad,top=-m.actualBoundingBoxAscent-pad,q=f*dpr;
  c.width=Math.ceil((m.actualBoundingBoxRight-left+pad)*q)+2;c.height=Math.ceil((m.actualBoundingBoxDescent-top+pad)*q)+2;
  set();g.scale(q,q);g.translate(-left,-top);
  g.shadowColor=S.glow;g.shadowBlur=z*.38*q;
  if(NM_FACES[S.lettering]){                                       // a see-through edge would weaken the glow: only the shadow of a solid one, drawn outside
    const far=c.width*2;g.shadowOffsetX=far;g.strokeStyle='#000';g.lineWidth=e*.23;g.strokeText(L.text,-far/q,e*.03);g.shadowOffsetX=0;g.shadowColor='transparent'}
  g.strokeStyle=S.outline2;g.lineWidth=e*.23;g.strokeText(L.text,0,e*.03);
  g.shadowColor='transparent';g.strokeStyle=S.outline;g.lineWidth=e*.12;g.strokeText(L.text,0,e*.045);
  const gr=g.createLinearGradient(0,-z*.78,0,z*.16);for(const[a,b]of S.fill)gr.addColorStop(a,b);g.fillStyle=gr;g.fillText(L.text,0,0);
  return{c,dx:left*f,dy:(top+z*.33)*f,w:c.width/dpr,h:c.height/dpr,half:wide*f/2}}
function nmScale(L,t,B){const u=(t-L.start)/L.secs,a=L.from;let k=1;
  if(L.enter==='grow')k=a+(1-a)*Math.max(0,Math.min(1,u));
  else if(L.enter==='slam')k=u<1?a+(1-a)*Math.pow(Math.max(0,u),1.6):1+.07*Math.exp(-(u-1)*.9)*Math.sin((u-1)*2.4);
  if(L.pulse&&t>=B.first)k*=1+L.pulse*Math.exp(-((t-B.first)%B.every)/B.decay);return k}
// el: the picture or video, already placed.  → stop(): fade out with it
function nmShow(el,m){const N=m.names;if(!N||!N.lines||!N.lines.length)return()=>{};
  const W=innerWidth,H=innerHeight,dpr=devicePixelRatio||1,r=['left','top','width','height'].map(k=>parseFloat(el.style[k])||0);
  let L=N.lines;if(N.auto)L=nmAuto(L,r,W,H);else{const[w,h]=N.size,s=Math.min(r[2]/w,r[3]/h),x=r[0]+(r[2]-w*s)/2,y=r[1]+(r[3]-h*s)/2;
    L=L.map(l=>({...l,x:x+l.x*s,y:y+l.y*s,size:l.size*s,max_width:l.max_width*s}))}
  const c=document.createElement('canvas');c.className='mitem mnames';c.width=Math.round(W*dpr);c.height=Math.round(H*dpr);
  Object.assign(c.style,{left:0,top:0,width:W+'px',height:H+'px',transformOrigin:`${r[0]+r[2]/2}px ${r[1]+r[3]/2}px`});
  document.getElementById('media').append(c);const g=c.getContext('2d'),pics=[],t0=performance.now();let live=true,drawn=false,next=0;
  const pic=i=>pics[i]||(pics[i]=nmPic(L[i],N.styles[L[i].style],dpr));
  const frame=()=>{if(!live)return;requestAnimationFrame(frame);
    if(next<L.length)pic(next++);                                 // one picture per frame, before it is needed
    const t=!N.auto&&el.tagName==='VIDEO'?el.currentTime:(performance.now()-t0)/1000;
    if(drawn){g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,c.width,c.height);drawn=false}
    L.forEach((l,i)=>{if(t<l.start||t>=l.end)return;const a=(l.enter==='fade'?Math.max(0,Math.min(1,(t-l.start)/l.secs)):1)*(l.fade_out?Math.max(0,Math.min(1,(l.end-t)/l.fade_out)):1);if(a<=0)return;
      const p=pic(i),k=nmScale(l,t,N.beat);let x=l.x;
      if(N.auto){const e=p.half+l.size*.2;x=2*e<W?Math.max(e,Math.min(W-e,x)):W/2}
      g.setTransform(dpr*k,0,0,dpr*k,x*dpr,(l.y-l.size*.33)*dpr);g.globalAlpha=a;g.drawImage(p.c,p.dx,p.dy,p.w,p.h);drawn=true})};
  nmLoad(N).then(()=>{if(live)frame()});requestAnimationFrame(()=>requestAnimationFrame(()=>c.classList.add('on')));
  return()=>{c.classList.remove('on');c.classList.add('off');setTimeout(()=>{live=false;c.remove()},480)}}
""".replace("__FACES__", json.dumps(FACES))
