"""Message shapes on the OBS page – the browser twin of msg_shape.py (same corner maths, same points).

The name tab (.head) and the box (.box) each get a clip-path polygon built from the spec; the outline is drawn
around the cut shape with drop-shadows on .msg (a border would be cut away by the clip-path).
"""

SHAPE_CSS = r"""
body.shp.bubbles .msg .head,body.shp.bubbles .msg .box{border-radius:0!important;border-color:transparent!important;box-shadow:none}
body.shp.bubbles .msg{filter:drop-shadow(var(--shbw) 0 0 var(--bc)) drop-shadow(calc(-1*var(--shbw)) 0 0 var(--bc))
  drop-shadow(0 var(--shbw) 0 var(--bc)) drop-shadow(0 calc(-1*var(--shbw)) 0 var(--bc)) var(--shglow,)}
body.shp.bubbles .msg.trig{--bc:var(--tc)}
body.shp.bubbles .msg .box{padding:var(--shpy,6px) var(--shpx,12px)}
body.shp.bubbles .msg .head{padding:var(--shhy,3px) calc(var(--shhx,10px) + var(--shex,0px)) var(--shhy,4px) var(--shhx,10px)}
body.shp.bubbles .msg[dir=rtl] .head{padding-right:var(--shhx,10px);padding-left:calc(var(--shhx,10px) + var(--shex,0px))}   /* the free room is after the name */
/* tab.full: the box reaches up behind the name, so header and text are one piece */
body.shp.shfull.bubbles .msg .head{align-self:stretch;margin-inline-end:0!important;background:none!important;margin-bottom:calc(-1*var(--shth,0px))}
body.shp.shfull.bubbles .msg .head::after{content:none!important}
body.shp.shfull.shbar.bubbles .msg .head{background:var(--namebg)!important}   /* "bar": the header keeps its own colour */
body.shp.shfull.shbar.bubbles .msg .head::after{content:""!important}
body.shp.shfull.bubbles .msg .box{padding-top:calc(var(--shth,0px) + var(--shpy,6px))}
body.shp .avatar{--av:calc(var(--size) * 2.4 * var(--shav,1))}
body.shp:not(.bubbles) .avatar{--av:calc(var(--size) * 1.6 * var(--shav,1))}
body.shp:not(.bubbles) .msg{border-radius:var(--shcr,6px)}
body.shp.avnone .avatar{display:none}
"""

SHAPE_JS = r"""
let SH=null;
const SH_BASE={ts:180,te:270,be:0,bs:90};
function shCorner(kind,s,which,w,h){const cx=(which==='te'||which==='be')?w:0,cy=(which==='be'||which==='bs')?h:0;
  const ax=(which==='te'||which==='be')?-1:1,ay=(which==='be'||which==='bs')?-1:1;
  if(kind==='square'||s<=0.01)return [[cx,cy]];
  const frm={ts:[0,s],te:[w-s,0],be:[w,h-s],bs:[s,h]}[which],to={ts:[s,0],te:[w,s],be:[w-s,h],bs:[0,h-s]}[which];
  if(kind==='cut')return [frm,to];
  if(kind==='notch')return [frm,[cx+ax*s,cy+ay*s],to];
  const b=SH_BASE[which];let ox,oy,a0,a1;
  if(kind==='round'){ox=cx+ax*s;oy=cy+ay*s;a0=b;a1=b+90}else{ox=cx;oy=cy;a0=b-90;a1=b-180}
  const pts=[];for(let k=0;k<=6;k++){const a=(a0+(a1-a0)*k/6)*Math.PI/180;pts.push([ox+s*Math.cos(a),oy+s*Math.sin(a)])}return pts}
function shRect(c,w,h,lim){let pts=[];for(const wh of ['ts','te','be','bs']){let [kind,s]=c[wh]||['square',0];
    s=Math.min(s,w/2,h/2);if(wh==='te'&&lim!=null){s=Math.min(s,lim);if(s<2)kind='square'}pts=pts.concat(shCorner(kind,s,wh,w,h))}return pts}
function shPath(pj,w,h,t,rtl){const V={w,h,t,dir:rtl?-1:1};return pj.map(([a,b])=>[mkF(a)(V),mkF(b)(V)])}
function shTab(w,h,t,rtl){const tb=SH.tab;if(tb.path_js)return shPath(tb.path_js,w,h,t,rtl);
  const c=Object.assign({},tb.corners,{be:['square',0],bs:['square',0]});return shRect(c,w,h+1,null)}
function shBox(w,hb,tw,t,rtl){const bx=SH.box;if(bx.path_js)return shPath(bx.path_js,w,hb,t,rtl);
  const c=Object.assign({},bx.corners,{ts:['square',0]});return shRect(c,w,hb,w-tw)}
function shPoly(pts,width,rtl,slant,oy,H){return 'polygon('+pts.map(([x,y])=>{if(slant)x+=slant*(1-(y+oy)/H);if(rtl)x=width-x;
  return x.toFixed(2)+'px '+y.toFixed(2)+'px'}).join(',')+')'}
// theme.shape.variants: each message keeps one corner set of its own (msg_shape.variant)
function shApply(d){if(!SH||!d.isConnected)return;const S0=SH,V=SH.variants;
  if(V&&V.length){if(d._shsrc!==S0){if(d._shv==null)d._shv=Math.floor(Math.random()*V.length);const v=V[d._shv%V.length];
      d._shs=Object.assign({},S0,{box:v.box?Object.assign({},S0.box,{corners:Object.assign({},S0.box.corners,v.box)}):S0.box,
        tab:v.tab?Object.assign({},S0.tab,{corners:Object.assign({},S0.tab.corners,v.tab)}):S0.tab});d._shsrc=S0}
    SH=d._shs}
  try{shApply0(d)}finally{SH=S0}
  if(d._ms)msSil(d)}
function shApply0(d){const head=d.querySelector('.head'),box=d.querySelector('.box');if(!head||!box)return;
  const rtl=d.getAttribute('dir')==='rtl',t=performance.now()/1000%3600,tw=head.offsetWidth,th=head.offsetHeight,w=box.offsetWidth,hb=box.offsetHeight;
  if(!tw||!w)return;const H=th-1+hb,sl=SH.box.slant||0;
  if(SH.tab.full){d.style.setProperty('--shth',th+'px');head.style.clipPath=SH.tab.bar?shPoly(shRect(Object.assign({},SH.tab.corners,{be:['square',0],bs:['square',0]}),tw,th,null),tw,rtl,sl,0,H):'';      // one card (its box is behind the name)
    const c=Object.assign({},SH.box.corners,{ts:SH.tab.corners.ts,te:SH.tab.corners.te}),h2=box.offsetHeight;
    box.style.clipPath=shPoly(shRect(c,w,h2,null),w,rtl,sl,0,h2);return}
  head.style.clipPath=shPoly(shTab(tw,th,t,rtl),tw,rtl,sl,0,H);
  box.style.clipPath=shPoly(shBox(w,hb,tw,t,rtl),w,rtl,sl,th-1,H)}
const SH_RO=new ResizeObserver(es=>{for(const d of new Set(es.map(e=>e.target.closest('.msg')||e.target)))shApply(d)});
function shWatch(d){if(SH&&document.body.classList.contains('bubbles')){SH_RO.observe(d);
  const h=d.querySelector('.head');if(h)SH_RO.observe(h);shApply(d)}}      // the tab grows when its icons have loaded
function shSet(s,packId,bw){SH=s||null;const r=document.documentElement.style,b=document.body;b.classList.toggle('shp',!!SH);b.classList.toggle('shfull',!!(SH&&SH.tab&&SH.tab.full));b.classList.toggle('shbar',!!(SH&&SH.tab&&SH.tab.bar));
  let st=document.getElementById('shst');if(!st){st=document.createElement('style');st.id='shst';document.head.append(st)}
  st.textContent='';SH_RO.disconnect();
  for(const el of document.querySelectorAll('.msg .head,.msg .box'))el.style.clipPath='';
  if(!SH){b.classList.remove('cfill');return}
  const px=v=>v+'px';
  r.setProperty('--shbw',px(Math.max(0,+bw||0)));
  r.setProperty('--shglow',b.classList.contains('tfx-pack')?'drop-shadow(0 0 var(--pkgs,6px) var(--pkglow,transparent))':' ');
  if(SH.box.pad){r.setProperty('--shpx',px(SH.box.pad[0]));r.setProperty('--shpy',px(SH.box.pad[1]))}else{r.removeProperty('--shpx');r.removeProperty('--shpy')}
  if(SH.tab.pad){r.setProperty('--shhx',px(SH.tab.pad[0]));r.setProperty('--shhy',px(SH.tab.pad[1]))}else{r.removeProperty('--shhx');r.removeProperty('--shhy')}
  r.setProperty('--shex',px(SH.tab.extra||0));
  if(SH.gap!=null)r.setProperty('--gap',px(SH.gap-6));
  r.setProperty('--shav',SH.avatar.size||1);r.setProperty('--shcr',px(SH.compact_radius??6));b.classList.toggle('cfill',SH.compact_fill!=null);if(SH.compact_fill!=null)r.setProperty('--shcf',(SH.compact_fill*100)+'%');
  b.classList.toggle('avnone',SH.avatar.shape==='none');
  let css='';const av=SH.avatar.shape,ring=SH.avatar.ring??1;
  if(av==='square')css+='body.shp .avatar{border-radius:0}';
  else if(av==='rounded')css+='body.shp .avatar{border-radius:22%}';
  else if(av!=='circle'&&av!=='none'){const P={hexagon:[[.25,.03],[.75,.03],[1,.5],[.75,.97],[.25,.97],[0,.5]],diamond:[[.5,0],[1,.5],[.5,1],[0,.5]],
      octagon:[[.3,0],[.7,0],[1,.3],[1,.7],[.7,1],[.3,1],[0,.7],[0,.3]]}[av];
    css+=`body.shp .avatar{border-radius:0;border:none;clip-path:polygon(${P.map(([x,y])=>(x*100)+'% '+(y*100)+'%').join(',')})}`}
  if(ring!==1&&(av==='circle'||av==='square'||av==='rounded'))css+=`body.shp .avatar{border-width:${ring}px}`;
  if(SH.accent){const a=SH.accent,w=a.width,c=maC(a.color);
    const sh={start:`inset ${w}px 0 0 ${c}`,end:`inset -${w}px 0 0 ${c}`,top:`inset 0 ${w}px 0 ${c}`,bottom:`inset 0 -${w}px 0 ${c}`}[a.side];
    const shr={start:`inset -${w}px 0 0 ${c}`,end:`inset ${w}px 0 0 ${c}`}[a.side]||sh;
    css+=`body.shp.bubbles .msg .box{box-shadow:${sh}!important}body.shp.bubbles .msg[dir=rtl] .box{box-shadow:${shr}!important}`}
  if(SH.frame&&packId){const [t,rr,bb,l]=SH.frame.slice;
    css+=`body.shp.bubbles .msg .box{position:relative}body.shp.bubbles .msg .box::before{content:"";position:absolute;inset:0;z-index:0;pointer-events:none;`+
      `opacity:var(--ma,1);box-sizing:border-box;border-style:solid;border-width:${t}px ${rr}px ${bb}px ${l}px;border-image:url('/packs/${packId}/${SH.frame.image}') ${t} ${rr} ${bb} ${l} fill stretch}`}
  st.textContent=css;
  for(const d of document.querySelectorAll('#chat .msg'))shWatch(d)}
function shTick(){if(SH&&SH.live)for(const d of document.querySelectorAll('#chat .msg'))shApply(d)}
"""
