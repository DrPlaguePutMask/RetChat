"""OBS page: the donor's name and amount over a gift donation's media – the same drawing as media_names.NamePainter.

The data comes checked, with finished words, from media_names.build(); here they are only drawn on a canvas (fillText),
so a name can never become HTML."""

import json

import sausage
from media_names import LETTERINGS

FACES = {"": ["RetChat Names", "/names.ttf", 1],
         **{k: ["RetChat " + k, f"/names-{k}.ttf", v["edge"]] for k, v in LETTERINGS.items()}}

SAUSAGE = {k.lower(): getattr(sausage, k) for k in ("R", "LIGHT", "BODY", "FINE", "MARKS", "SHINE", "GAP", "SLICE", "FAT", "SPOT", "KNOT", "MOST")}

NAMES_JS = r"""
// ── donor's name and amount over the media (media_names.py) ──
const nmFonts={},NM_FACES=__FACES__;                              // lettering → [font, address, how thick its edges are]
function nmLoad(N){const need=new Set(['']);for(const L of N.lines){const k=N.styles[L.style].lettering;if(NM_FACES[k])need.add(k)}
  return Promise.all([...need].map(k=>nmFonts[k]||(nmFonts[k]=new FontFace(NM_FACES[k][0],`url(${NM_FACES[k][1]})`).load().then(f=>{document.fonts.add(f)}).catch(()=>{}))))}
function nmAuto(lines,r,W,H){const[x,y,w,h]=r,size=Math.max(H*.034,Math.min(H*.085,h*.12)),most=Math.max(w*.94,W*.3),sizes=lines.map(L=>L.wide?Math.min(size*L.k,most/L.wide):size*L.k),
    tall=sizes.reduce((a,s)=>a+s*1.15,0);
  let top=h>=size*4.5&&tall<=h*.6?y+h-tall-size*.25:y+h+tall+size*.2<=H?y+h+size*.1:Math.max(0,y-tall-size*.1);
  return lines.map((L,i)=>{const s=sizes[i];top+=s*1.15;return{...L,x:x+w/2,y:top-s*.25,size:s,max_width:most}})}
// ── the lettering "sausage" (sausage.py: outside(), draw(), move() and Soft); L.sausage: its words(), already placed, in 1/1000 of the size ──
const NS=__SAUSAGE__;
// one picture of some pieces: what = [show the glow, the edges, the sausages]; k: pixels per 1/1000, [left,top,right,bottom] in 1/1000
function nmGrill(P,[left,top,right,bottom],k,z,S,what){const R=NS.r,[lx,ly]=NS.light,e=1000*NM_FACES.sausage[2],make=()=>{const c=document.createElement('canvas');c.width=Math.ceil((right-left)*k)+2;c.height=Math.ceil((bottom-top)*k)+2;return c},
    curve=p=>{const o=new Path2D,n=p.length;o.moveTo(p[0],p[1]);for(let i=2;i<n-4;i+=2)o.quadraticCurveTo(p[i],p[i+1],(p[i]+p[i+2])/2,(p[i+1]+p[i+3])/2);n>4?o.quadraticCurveTo(p[n-4],p[n-3],p[n-2],p[n-1]):o.lineTo(p[2],p[3]);return o},
    ready=(g,down=0)=>{g.setTransform(k,0,0,k,-left*k,(-top+down)*k);g.lineCap=g.lineJoin='round'},dot=(g,x,y,r,c)=>{g.fillStyle=c;g.beginPath();g.arc(x,y,r,0,7);g.fill()},
    lines=(g,P,c,wd,up=0)=>{g.strokeStyle=c;g.lineWidth=wd;g.translate(lx*up,ly*up);for(const p of P)g.stroke(p);g.translate(-lx*up,-ly*up)},
    all=P.map(w=>{const shape=new Path2D;for(const p of w.s){shape.moveTo(p[0],p[1]);for(let i=2;i<p.length;i+=2)shape.lineTo(p[i],p[i+1]);shape.closePath()}
      return{shape,s:w.s.length,d:w.d,layers:w.layers.map(l=>({b:l.b.map(curve),m:l.m.map(curve),g:l.g.map(curve),k:l.k}))}}),
    c=make(),g=c.getContext('2d'),t=make(),h=t.getContext('2d');
  const edge=(out,down,color)=>{h.setTransform(1,0,0,1,0,0);h.globalCompositeOperation='source-over';h.clearRect(0,0,t.width,t.height);ready(h,down);   // one solid shape, then its colour: see-through edges stay even
    for(const w of all){for(const l of w.layers){lines(h,l.b,'#000',2*(R+out));for(const[x,y]of l.k)dot(h,x,y,NS.knot[0]*R+out,'#000')}
      for(const[x,y,r]of w.d)dot(h,x,y,r+out,'#000');if(w.s){h.fillStyle=h.strokeStyle='#000';h.fill(w.shape);h.lineWidth=2*out;h.stroke(w.shape)}}
    if(color){h.setTransform(1,0,0,1,0,0);h.globalCompositeOperation='source-in';h.fillStyle=color;h.fillRect(0,0,t.width,t.height);g.setTransform(1,0,0,1,0,0);g.drawImage(t,0,0)}};
  if(what[0]){const far=c.width*2;edge(e*.115,e*.03,'');g.shadowColor=S.glow;g.shadowBlur=380*k;g.shadowOffsetX=far;g.drawImage(t,-far,0);g.shadowColor='transparent';g.shadowOffsetX=g.shadowBlur=0}
  if(what[1]){edge(e*.115,e*.03,S.outline2);edge(e*.06,e*.045,S.outline)}
  if(!what[2])return c;
  const px=R*k,body=px>=16?NS.fine:px>=9?NS.body:NS.body.filter((_,i)=>i%(px>=3.5?2:5)===0);ready(g);
  for(const w of all){
    if(w.s){g.save();g.clip(w.shape);g.fillStyle=NS.body[NS.body.length-3][2];g.fill(w.shape);for(let i=7;i>=0;i-=2){g.strokeStyle=NS.body[i][2];g.lineWidth=14+14*i;g.stroke(w.shape)}g.restore()}
    for(const l of w.layers){for(const[x,y]of l.k)dot(g,x,y,(NS.knot[0]+NS.gap[0])*R,NS.gap[1]);
      lines(g,l.b,NS.gap[1],2*R*(1+NS.gap[0]));
      for(const[x,y]of l.k)for(const[q,i]of[[1,2],[.7,6]])dot(g,x+lx*(1-q)*.3*R,y+ly*(1-q)*.3*R,NS.knot[0]*R*q,NS.body[i][2]);
      for(const[wd,off,col]of body)lines(g,l.b,col,2*R*wd,off*R);
      for(const[wd,col]of NS.marks)lines(g,l.m,col,R*wd);for(const[wd,col]of NS.shine)lines(g,l.g,col,R*wd)}
    for(const[x,y,r]of w.d){for(const[q,col]of NS.slice)dot(g,x,y,r*q,col);
      for(const[a,d,b]of NS.fat)dot(g,x+r*d*Math.cos(a*Math.PI/180),y-r*d*Math.sin(a*Math.PI/180),r*b,NS.spot);
      g.strokeStyle=NS.shine[1][1];g.lineWidth=r*.13;g.beginPath();g.arc(x,y,r*.8,-155*Math.PI/180,-95*Math.PI/180);g.stroke()}}
  return c}
function nmSausage(L,S,dpr){const w=L.sausage,z=L.size,[bl,bt,br,bb]=w.box,wide=Math.max(1,2*Math.max(-bl,br)*z/1000),f=Math.min(1,L.max_width/wide,L.fit||1),Z=z*f,k=Z*dpr/1000,moves=!!w.move&&w.p.length>0&&w.p.length<=NS.most,
    c=nmGrill(w.p,[bl-620,bt-620,br+620,bb+620],k,z,S,[1,!moves,!moves]),pic={c,dx:(bl-620)*Z/1000,dy:(bt-620+330)*Z/1000,w:c.width/dpr,h:c.height/dpr,half:wide*f/2};
  if(moves)pic.soft={z:Z,dpr,p:w.p.map(q=>{const[a,b,c,d]=q.box,B=[a-120,b-120,c+120,d+120];
    return{pics:[[0,1,0],[0,0,1]].map(what=>nmGrill([q],B,k,z,S,what)),left:B[0]*Z/1000,top:B[1]*Z/1000,wide:(B[2]-B[0])*Z/1000,high:(B[3]-B[1])*Z/1000,mid:(a+c)/2*Z/1000,rope:c-a>1.45*(d-b)}})};
  return pic}
function nmMove(i,u){if(u<=0)return[0,0,0,0,0];const a=u*5.6-i*.75,dance=Math.max(0,Math.min(1,(u-.25)/.9)),on=Math.min(1,u/.05),
    jelly=Math.exp(-u*3.2)*Math.sin(u*17-i*.55)*on,flat=.3*Math.exp(-u*4)*Math.cos(u*19-i*.3)*on;
  return[.55*jelly+.3*dance*Math.sin(a),flat+.035*dance*Math.cos(2*a),.022*dance*Math.abs(Math.sin(a)),2.5*jelly+2.6*dance*Math.sin(a),a]}
// g stands in the middle of the words, on their line
function nmSoft(g,{z,dpr,p},u){const plans=p.map((q,i)=>{const[bend,flat,hop,turn,wave]=nmMove(i,u),cut=[];let n,f;
    if(q.rope){n=Math.max(4,Math.min(14,Math.round(q.wide/z*7)));f=j=>bend*z*.21*Math.sin(wave+Math.PI*1.2*j/n);const w=q.wide/n;
      for(let j=0;j<n;j++)cut.push([[1,(f(j+1)-f(j))/w,0,1,q.left-q.mid+w*j,q.top+f(j)],w*j,0,w,q.high])}
    else{n=Math.max(2,Math.min(9,Math.ceil(Math.abs(bend)*14*q.high/z)));f=j=>{const v=(q.top+q.high*j/n)/z;return-bend*z*.62*v*Math.abs(v)};const h=q.high/n;
      for(let j=0;j<n;j++)cut.push([[1,0,(f(j+1)-f(j))/h,1,q.left-q.mid+f(j),q.top+h*j],0,h*j,q.wide,h])}
    return{flat,hop,turn,cut}});
  for(const b of[0,1])p.forEach((q,i)=>{const{flat,hop,turn,cut}=plans[i],c=q.pics[b];g.save();g.translate(q.mid,-hop*z);g.rotate(turn*Math.PI/180);g.scale(1+flat*.7,1-flat);
    for(const[m,x,y,w,h]of cut){const w2=Math.min(w+1/dpr,q.wide-x),h2=Math.min(h+1/dpr,q.high-y);                 // one pixel over the next strip: no gaps
      g.save();g.transform(...m);g.drawImage(c,x*dpr,y*dpr,w2*dpr,h2*dpr,0,0,w2,h2);g.restore()}g.restore()})}
function nmPic(L,S,dpr){if(L.sausage)return nmSausage(L,S,dpr);
  const z=L.size,c=document.createElement('canvas'),g=c.getContext('2d'),face=NM_FACES[S.lettering]||NM_FACES[''],e=z*face[2],font=`${z}px '${face[0]}','RetChat Names','Segoe UI Emoji','Segoe UI',sans-serif`;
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
      g.setTransform(dpr*k,0,0,dpr*k,x*dpr,(l.y-l.size*.33)*dpr);g.globalAlpha=a;g.drawImage(p.c,p.dx,p.dy,p.w,p.h);drawn=true;
      if(p.soft){g.translate(0,p.soft.z*.33);nmSoft(g,p.soft,t-l.start-(l.enter==='slam'||l.enter==='grow'?l.secs:0))}})};
  nmLoad(N).then(()=>{if(live)frame()});requestAnimationFrame(()=>requestAnimationFrame(()=>c.classList.add('on')));
  return()=>{c.classList.remove('on');c.classList.add('off');setTimeout(()=>{live=false;c.remove()},480)}}
""".replace("__FACES__", json.dumps(FACES)).replace("__SAUSAGE__", json.dumps(SAUSAGE))
