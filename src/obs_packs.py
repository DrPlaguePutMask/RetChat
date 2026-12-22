"""OBS page parts for packs (packs.py): the same drawing rules as pack_render.py, in the browser.

Pictures are loaded only as <img> / CSS background images from /packs/<id>/<file> (the server checks every
name against the pack), so SVG files can never run anything.  Everything moves with one requestAnimationFrame
loop: background layers / particles / movers, user-look characters and big-effect steps.
"""

PACK_CSS = r"""
/* ── packs: themes and user looks from files (packs.py) ── */
/* the pack background sits exactly under the chat area (like the app and the built-in game themes): the chat's own
   colour first, then the pack's gradient / layers / particles / movers faded by "Chat area opacity" */
#pkbg{position:fixed;left:0;top:0;width:0;height:0;pointer-events:none;z-index:0;overflow:hidden;display:none;
      border-radius:10px;background:var(--bg)}
#pkin{position:absolute;inset:0;opacity:var(--bga,1)}
#pkanim{position:absolute;inset:0;opacity:var(--fxa,.8)}      /* particles + movers: "Animation opacity", not background */
#pkanim>img{object-fit:contain}     /* a tall / wide particle picture keeps its proportions (like the app) */
body.tfx-pack #pkbg{display:block}
body.tfx-pack #chat{background:transparent!important}
body.rainonly #pkbg,body.viewersonly #pkbg{display:none!important}
#pkbg .pkl{position:absolute;left:0;width:100%;background-repeat:repeat-x;background-size:auto 100%}
#pkbg img,.pkfx img,.pkfx .pkt,.pkdec{position:absolute;left:0;top:0;will-change:transform;user-select:none}
#pkbg .pke{position:absolute;left:0;top:0;line-height:1;will-change:transform}
body.tfx-pack #wrap{z-index:1}      /* stays position:fixed – a relative #wrap grew past the page with long chats */
body.tfx-pack.bubbles .msg .box,body.tfx-pack.bubbles .msg .head{position:relative;isolation:isolate;border-radius:var(--pkr,var(--radius))}
body.tfx-pack.bubbles .msg .box::after,body.tfx-pack.bubbles .msg .head::after{content:"";position:absolute;inset:0;
  border-radius:inherit;pointer-events:none;background:var(--pktex) repeat;opacity:calc(var(--pktexo,0) * var(--ma,1));z-index:-2}   /* under the text, like the app */
body.tfx-pack.shp.bubbles .msg .box::after,body.tfx-pack.shp.bubbles .msg .head::after{inset:calc(-1*var(--bw,0px))}   /* also under the (see-through) border */
.msg .pkdec.pkin{z-index:-1}   /* inside the box: behind the text, like the app */
body.tfx-pack.bubbles .msg .head::after{background:var(--pktex2,none) repeat}
body.tfx-pack.bubbles .msg .box::after{background-position:var(--pktexp,0 0)}   /* textures.scatter: a random spot per message */
body.pkdrift.tfx-pack.bubbles .msg .box::after{background-position:var(--pkoff,0 0)}   /* textures.drift: the dots move */
body.tfx-pack .msg{filter:drop-shadow(0 0 var(--pkgs,6px) var(--pkglow,transparent))}
body.tfx-pack.pkol.bubbles .msg .box,body.tfx-pack.pkol.bubbles .msg .head{box-shadow:0 0 0 2.5px var(--pkolc)}
body.tfx-pack .msg .name{font-family:var(--pkff,inherit);font-weight:var(--pkfw,700);font-style:var(--pkfs,normal);
  text-transform:var(--pkft,none);letter-spacing:var(--pkls,normal)}
/* Compact: a filled strip like in the app, for packs that ask for it (shape.compact_fill); the others are an outline here */
body.tfx-pack.cfill:not(.bubbles) .msg:not(.trig){background:color-mix(in srgb,var(--bubble) var(--shcf,55%),transparent)}
body.tfx-pack.cfill:not(.bubbles) .msg .name{overflow:clip;vertical-align:baseline}
.pkdec{pointer-events:none;z-index:1}
.pkfx{position:fixed;inset:0;pointer-events:none;overflow:hidden;z-index:16}
.pkfx .pkt{font-family:'Arial Black',sans-serif;white-space:nowrap;transform-origin:50% 50%}
.msg.pk .pkbox{position:absolute;inset:0;border-radius:inherit;pointer-events:none;box-sizing:border-box;background-repeat:repeat}
.msg.pk .pkchar{position:absolute;pointer-events:none;z-index:4;will-change:transform}
.msg.pk .pksay{position:absolute;z-index:5;background:#fff;color:#1a1d2b;border-radius:99px;padding:1px .6em;font-size:.72em;
  font-weight:700;white-space:nowrap;box-shadow:0 1px 3px rgba(0,0,0,.4);opacity:0;transition:opacity .3s}
.msg.pk .pkspark{position:absolute;pointer-events:none;z-index:4}
/* theme badges (packs._badges): size, frame style, own pictures, motion */
body.tfx-pack .msg .head img.badge,body.tfx-pack .msg .head img.plat{height:calc(1.45em * var(--bdsz,1))}
.msg .pkb{position:relative!important;display:inline-block!important;vertical-align:middle;margin:0 2px;
  width:calc(1.45em * var(--bdsz,1))!important;height:calc(1.45em * var(--bdsz,1))!important;transform:none!important}
.msg .bd{display:inline-flex;align-items:center;justify-content:center;vertical-align:middle;margin:0 2px;
  width:calc(1.45em * var(--bdsz,1));height:calc(1.45em * var(--bdsz,1));box-sizing:border-box}
.msg .bd>img,.msg .bd>.pkb{margin:0!important;height:100%!important;width:100%!important;object-fit:contain}
.msg .bd-pill{background:var(--bdbg,#000a);border-radius:30%}.msg .bd-pill>*{height:74%!important;width:74%!important}
.msg .bd-ring{border-radius:50%;box-shadow:inset 0 0 0 max(1.2px,.09em) var(--bdring,var(--bcraw,var(--bc)))}.msg .bd-ring>*{height:80%!important;width:80%!important}
.msg .bd-glow{filter:drop-shadow(0 0 .25em var(--bdring,var(--bcraw,var(--bc))))}
@keyframes bdpulse{0%,100%{scale:1}50%{scale:var(--bda,1.08)}}@keyframes bdbob{0%,100%{translate:0 0}50%{translate:0 calc(-.08em * var(--bdam,6) / 6)}}
@keyframes bdspin{to{rotate:360deg}}@keyframes bdfloat{0%,100%{translate:0 0}25%{translate:.04em -.05em}75%{translate:-.04em .05em}}
.msg .pkb.bdm-pulse{animation:bdpulse var(--bdd,1.2s) ease-in-out infinite}.msg .pkb.bdm-bob{animation:bdbob var(--bdd,1.2s) ease-in-out infinite}
.msg .pkb.bdm-spin{animation:bdspin var(--bdd,3s) linear infinite}.msg .pkb.bdm-float{animation:bdfloat var(--bdd,3s) ease-in-out infinite}
"""

PACK_JS = r"""
// ── packs: themes and user looks from files (packs.py / pack_render.py) ──
let PK=null, PKST=null; const PKT0=performance.now()/1000;
const pkSrc=(id,f)=>'/packs/'+encodeURIComponent(id)+'/'+encodeURIComponent(f);
const pkNow=()=>performance.now()/1000-PKT0;
function pkFrame(art,t){const fps=art.fps||8;
  if(art.frames)return {f:art.frames[Math.floor(t*fps)%art.frames.length],i:-1};
  if(art.sheet)return {f:art.sheet,i:Math.floor(t*fps)%Math.max(1,art.count||1)};
  return {f:art.image,i:-1}}
function pkArtEl(id,art,size){                      // an <img> (or a sprite-sheet <div>) for an art spec
  if(art.sheet){const d=document.createElement('div'),sh=document.createElement('div'),src=pkSrc(id,art.sheet),
      cols=art.columns||1,rows=Math.ceil((art.count||1)/cols);
    d.style.cssText=`position:absolute;width:${size}px;height:${size}px`;
    sh.style.cssText=`position:absolute;left:0;top:0;width:100%;height:100%;background:url('${src}') no-repeat;`+
      `background-size:${cols*100}% ${rows*100}%`;
    const im=new Image();im.onload=()=>{const ar=(im.naturalWidth/cols)/(im.naturalHeight/rows);    // keep the frame's shape (like the app)
      if(ar>=1){sh.style.height=100/ar+'%';sh.style.top=(100-100/ar)/2+'%'}else{sh.style.width=100*ar+'%';sh.style.left=(100-100*ar)/2+'%'}};
    im.src=src;d.append(sh);d._sh=sh;d._art=art;d._id=id;return d}
  const i=new Image();i.alt='';i.style.width=size+'px';i.style.height=size+'px';i.style.objectFit='contain';
  i.src=pkSrc(id,pkFrame(art,0).f);i._art=art;i._id=id;return i}
function pkArtTick(el,t){const a=el._art;if(!a)return;const fr=pkFrame(a,t);
  if(a.sheet){const cols=a.columns||1,rows=Math.ceil((a.count||1)/cols),c=fr.i%cols,r=Math.floor(fr.i/cols);
    (el._sh||el).style.backgroundPosition=`${cols>1?c/(cols-1)*100:0}% ${rows>1?r/(rows-1)*100:0}%`;return}
  if(a.frames){const s=pkSrc(el._id,fr.f);if(el._cur!==s){el._cur=s;el.src=s}}}
function pkMotion(m,t,seed,loop){seed=seed||0;loop=loop||2;const ty=(m&&m.type)||'none';
  if(ty==='keys'){const K=m.keys,u=((t/Math.max(.05,loop))+seed)%1;let a=K[0],b=K[K.length-1];
    for(let i=0;i<K.length-1;i++)if(K[i].t<=u&&u<=K[i+1].t){a=K[i];b=K[i+1];break}
    let k=b===a?0:Math.max(0,Math.min(1,(u-a.t)/Math.max(1e-6,b.t-a.t)));k=k*k*(3-2*k);
    const f=n=>a[n]+(b[n]-a[n])*k;return [f('x'),f('y'),f('rotate'),f('scale'),f('opacity')]}
  const sp=m.speed??10,am=m.amount??6,ph=seed*6.283;
  if(ty==='bob')return [0,-am*Math.abs(Math.sin(t*sp*.6+ph)),0,1,1];
  if(ty==='float')return [am*Math.sin(t*sp*.21+ph),am*.7*Math.cos(t*sp*.33+ph),0,1,1];
  if(ty==='spin')return [0,0,(t*sp*6+seed*360)%360,1,1];
  if(ty==='pulse')return [0,0,0,1+(am/100)*Math.sin(t*sp*.6+ph),1];
  return [0,0,0,1,1]}
function pkPlace(el,x,y,w,h,mirror,rot,sc,op){
  el.style.transform=`translate(${x-w/2}px,${y-h/2}px) rotate(${rot||0}deg) scale(${(mirror?-1:1)*(sc||1)},${sc||1})`;
  el.style.opacity=op}
const pkR=(a)=>a[0]+Math.random()*(a[1]-a[0]);

// theme badges: own (animated) picture per kind + frame style
const PKB=new Set();
function bdKind(b){let k=String(b.icon||'').toLowerCase();if(k.startsWith('kick_'))k=k.slice(5);
  if(!k)k=String(b.title||'').toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'');return k}
function bdEl(BS,kind,el){const plat=['kick','twitch','youtube','aparat','onefa'].includes(kind);
  const art=BS.images[kind]||(!plat?BS.images['*']:null);
  if(art){el=pkArtEl(PK.id,art,18);el.classList.add('pkb');PKB.add(el);
    const mt=(BS.motion&&BS.motion.type)||'none';if(['pulse','bob','spin','float'].includes(mt))el.classList.add('bdm-'+mt)}
  if(!el)return null;if(BS.style==='plain')return el;
  const w=document.createElement('span');w.className='bd bd-'+BS.style;w.append(el);return w}
function bdTick(t){for(const e of PKB){if(!e.isConnected){PKB.delete(e);continue}pkArtTick(e,t)}}

// theme: colours / outline / glow / font come as CSS variables; the background is built in #pkbg
function packApply(pk){
  const r=document.documentElement.style,on=!!(pk&&pk.theme);
  document.body.classList.toggle('tfx-pack',on);PK=on?pk:null;PKST=null;
  let box=document.getElementById('pkbg');
  if(!box){box=document.createElement('div');box.id='pkbg';document.body.prepend(box)}
  box.innerHTML='';if(!on){chReset();for(const el of document.querySelectorAll('#pkfront>.pkfm'))el.remove();return}
  const bg=document.createElement('div');bg.id='pkin';box.append(bg);
  const fxl=document.createElement('div');fxl.id='pkanim';box.append(fxl);pkFitBg();
  const th=pk.theme,id=pk.id,BS=th.badges;
  if(BS){r.setProperty('--bdsz',BS.size);r.setProperty('--bdbg',BS.bg||'#000a');if(BS.ring)r.setProperty('--bdring',BS.ring);else r.removeProperty('--bdring');
    const mo=BS.motion||{};r.setProperty('--bdd',(mo.type==='spin'?Math.max(.5,60/Math.max(1,mo.speed||10)):Math.max(.3,12/Math.max(1,mo.speed||10)))+'s');
    r.setProperty('--bda',1+(mo.amount??6)/100);r.setProperty('--bdam',mo.amount??6)}
  else ['--bdsz','--bdbg','--bdring'].forEach(k=>r.removeProperty(k));
  r.setProperty('--pkr',th.radius+'px');
  r.setProperty('--pkglow',maC(th.glow.color));r.setProperty('--pkgs',(4+th.glow.strength*10).toFixed(1)+'px');
  r.setProperty('--pktex',th.textures.box?`url('${pkSrc(id,th.textures.box)}')`:'none');
  r.setProperty('--pktex2',th.textures.tab?`url('${pkSrc(id,th.textures.tab)}')`:'none');
  r.setProperty('--pktexo',(th.textures.box||th.textures.tab)?th.textures.opacity:0);
  const dr=th.textures.drift||[0,0];PKDRIFT=(th.textures.box&&(dr[0]||dr[1]))?dr:null;document.body.classList.toggle('pkdrift',!!PKDRIFT);
  document.body.classList.toggle('pkol',!!th.outline);if(th.outline)r.setProperty('--pkolc',maC(th.outline));
  const nf=th.name_font;r.setProperty('--pkff',nf.family?`'${nf.family}',var(--font)`:'inherit');
  r.setProperty('--pkfw',nf.weight);r.setProperty('--pkfs',nf.italic?'italic':'normal');
  r.setProperty('--pkft',nf.caps?'uppercase':'none');r.setProperty('--pkls',(nf.spacing/100)+'em');
  const g=th.background.gradient;
  if(g&&g.length)bg.style.background=g.length>1?`linear-gradient(180deg,${g.join(',')})`:g[0];else bg.style.background='';
  const W=box.clientWidth||innerWidth,H=box.clientHeight||innerHeight;
  PKST={layers:[],parts:[],movers:[],last:pkNow()};
  for(const L of th.background.layers){const d=document.createElement('div');d.className='pkl';
    const src=`url('${pkSrc(id,L.image)}')`;
    if(L.anchor==='fill'){d.style.cssText+=`top:0;height:100%;background:${src} center/cover no-repeat`}
    else if(L.anchor==='tile'){d.style.cssText+=`top:0;height:100%;background:${src} repeat`}
    else{const hh=(L.height*100).toFixed(1)+'%';d.style.height=hh;
      d.style[L.anchor==='top'?'top':(L.anchor==='center'?'top':'bottom')]=L.anchor==='center'?((1-L.height)*50)+'%':'0';
      d.style.backgroundImage=src;
      if(L.repeat)d.style.backgroundRepeat='repeat-x',d.style.backgroundSize='auto 100%',d.style.backgroundPosition='50% 0';   // own proportions, side by side
      else if(!['drift','parallax'].includes(L.motion.type))d.style.backgroundRepeat='no-repeat',d.style.backgroundSize='100% 100%'}
    d.style.opacity=L.opacity;bg.append(d);PKST.layers.push({L,d})}
  th.background.particles.forEach(cfg=>{const list=[];
    for(let i=0;i<cfg.count;i++){const s=pkR(cfg.size);let el;
      if(cfg.image){el=new Image();el.src=pkSrc(id,cfg.image);el.style.width=el.style.height=s+'px'}
      else{el=document.createElement('div');el.className='pke';el.textContent=cfg.emoji;el.style.fontSize=s+'px'}
      fxl.append(el);list.push({el,x:Math.random()*W,y:Math.random()*H,s,v:pkR(cfg.speed),r:cfg.spin?Math.random()*360:0,ph:Math.random()*6.283})}
    PKST.parts.push({cfg,list})});
  for(const el of document.querySelectorAll('#pkfront>.pkfm'))el.remove();
  th.background.movers.forEach(m=>{const ents=[];const b=m.bounds;
    if(m.path==='routine'){PKST.movers.push({m,ents});return}               // characters.py / obs_chars.js
    for(let i=0;i<m.count;i++){const s=pkR(m.size),sp=pkR(m.speed),a=Math.random()*6.283;
      const el=pkArtEl(id,m.art,s);fxl.append(el);
      if(m.front){el.classList.add('pkfm');chFront().append(el)}             // in front of the messages
      ents.push({el,s,sp,i,seed:Math.random(),x:(b.x[0]+(b.x[1]-b.x[0])*Math.random())*W,y:(b.y[0]+(b.y[1]-b.y[0])*Math.random())*H,
                 vx:Math.cos(a)*sp,vy:Math.sin(a)*sp})}
    PKST.movers.push({m,ents})});
  chReset()}
function pkMoverPos(m,e,t,dt,W,H){const b=m.bounds,x0=b.x[0]*W,x1=b.x[1]*W,y0=b.y[0]*H,y1=b.y[1]*H,s=e.s,sp=e.sp;
  if(m.path==='walk'){const span=(x1-x0)+s,cross=span/Math.max(1,sp),cyc=cross+m.every,tt=t+e.i*cyc/Math.max(1,m.count),
      lap=Math.floor(tt/cyc),k=(tt%cyc)/cross;if(k>1)return null;const left=lap%2===1;let x=x0-s/2+k*span;if(left)x=x0+x1-x;
    return [x,y1-s/2,left]}
  if(m.path==='bounce'){e.x+=e.vx*dt;e.y+=e.vy*dt;const lx=x0+s/2,hx=Math.max(lx,x1-s/2),ly=y0+s/2,hy=Math.max(ly,y1-s/2);
    if(e.x<lx||e.x>hx){e.vx=-e.vx;e.x=Math.max(lx,Math.min(hx,e.x))}if(e.y<ly||e.y>hy){e.vy=-e.vy;e.y=Math.max(ly,Math.min(hy,e.y))}
    return [e.x,e.y,e.vx<0]}
  if(m.path==='float'){const cx=(x0+x1)/2,cy=(y0+y1)/2,ax=Math.max(0,(x1-x0-s)/2),ay=Math.max(0,(y1-y0-s)/2),f=sp/60,ph=e.seed*6.283;
    return [cx+ax*Math.sin(t*.31*f+ph),cy+ay*Math.sin(t*.43*f+ph*1.7),Math.cos(t*.31*f+ph)<0]}
  if(m.path==='orbit'){const cx=(x0+x1)/2,cy=(y0+y1)/2,rx=Math.max(1,(x1-x0-s)/2),ry=Math.max(1,(y1-y0-s)/2),
      a=t*sp/Math.max(20,(rx+ry)/2)+e.seed*6.283+e.i*6.283/Math.max(1,m.count);return [cx+rx*Math.cos(a),cy+ry*Math.sin(a),Math.sin(a)>0]}
  if(m.path==='points'){const P=m.points.map(p=>[p[0]*W,p[1]*H]);P.push(P[0]);const L=[];let tot=0;
    for(let i=0;i<P.length-1;i++){const l=Math.hypot(P[i+1][0]-P[i][0],P[i+1][1]-P[i][1]);L.push(l);tot+=l}
    let d=(t*sp+e.seed*tot)%(tot||1);for(let i=0;i<L.length;i++){if(d<=L[i]||i===L.length-1){const k=d/Math.max(1e-6,L[i]);
      return [P[i][0]+(P[i+1][0]-P[i][0])*k,P[i][1]+(P[i+1][1]-P[i][1])*k,P[i+1][0]<P[i][0]]}d-=L[i]}}
  if(m.path==='fall'||m.path==='rise'){const span=(y1-y0)+s,q=(t*sp/span)+e.seed,k=q%1;let y=y0-s/2+k*span;if(m.path==='rise')y=y0+y1-y;
    const x=x0+s/2+((e.seed*7.31+Math.floor(q)*.618)%1)*Math.max(0,x1-x0-s);return [x,y,false]}
  return [e.x,e.y,false]}
// keep the background exactly over the chat area (bars above it, window resizes)
function pkFitBg(){const box=document.getElementById('pkbg'),c=document.getElementById('chat');if(!box||!c)return;
  const r=c.getBoundingClientRect(),st=box.style;
  st.left=r.left+'px';st.top=r.top+'px';st.width=r.width+'px';st.height=r.height+'px'}
function pkTickBg(t){if(!PKST||!PK)return;pkFitBg();const B=document.getElementById('pkbg'),W=(B&&B.clientWidth)||innerWidth,H=(B&&B.clientHeight)||innerHeight,dt=Math.min(.1,t-PKST.last);PKST.last=t;
  for(const {L,d} of PKST.layers){const ty=L.motion.type;
    if(ty==='drift'||ty==='parallax')d.style.backgroundPosition=`${(t*L.motion.speed*(ty==='parallax'?.5:1)).toFixed(1)}px 0`;
    else if(ty!=='none'){const [dx,dy,rot,sc,o]=pkMotion(L.motion,t);d.style.transform=`translate(${dx}px,${dy}px) rotate(${rot}deg) scale(${sc})`}}
  for(const {cfg,list} of PKST.parts)for(const q of list){const dir=cfg.direction;
    if(dir==='up'){q.y-=q.v*dt;q.x+=Math.sin(t*1.3+q.ph)*8*dt}else if(dir==='down'){q.y+=q.v*dt;q.x+=Math.sin(t*1.1+q.ph)*8*dt}
    else if(dir==='left')q.x-=q.v*dt;else if(dir==='right')q.x+=q.v*dt;
    else{q.x+=Math.cos(t*.4+q.ph)*q.v*dt;q.y+=Math.sin(t*.3+q.ph*1.3)*q.v*dt}
    const s=q.s;if(q.y<-s||q.y>H+s||q.x<-s||q.x>W+s){
      if(dir==='up'){q.x=Math.random()*W;q.y=H+s}else if(dir==='down'){q.x=Math.random()*W;q.y=-s}
      else if(dir==='left'){q.x=W+s;q.y=Math.random()*H}else if(dir==='right'){q.x=-s;q.y=Math.random()*H}else{q.x=Math.random()*W;q.y=Math.random()*H}}
    q.r+=cfg.spin*dt;let op=cfg.opacity;
    if(cfg.fade&&dir!=='float'){const life=dir==='up'?(H-q.y)/H:(dir==='down'?q.y/H:1);op*=Math.max(0,Math.min(1,1.4-Math.abs(life-.5)*2.4))}
    pkPlace(q.el,q.x,q.y,s,s,false,q.r,1,op)}
  for(const {m,ents} of PKST.movers)for(const e of ents){const p=pkMoverPos(m,e,t,dt,W,H);
    if(!p){e.el.style.opacity=0;continue}
    const [dx,dy,rot,sc,o]=pkMotion(m.motion,t,e.seed);const mir=m.flip&&(p[2]===(m.face==='right'));
    pkArtTick(e.el,t+e.seed*3);pkPlace(e.el,p[0]+dx,p[1]+dy,e.s,e.s,mir,rot,sc,m.opacity*o)}}

// decorations on each message box / name tab
// which decor a message shows (like pack_render.decor_for): a group shows one of its pictures, chance leaves some
// messages without, slide moves it along its edge, phase "random" starts its animation at another moment
function pkDecorFor(list){const out=[],grp={};
  list.forEach((dc,i)=>{if(dc.group)(grp[dc.group]=grp[dc.group]||[]).push(i)});
  for(const g in grp)grp[g]=grp[g][Math.floor(Math.random()*grp[g].length)];
  list.forEach((dc,i)=>{if(dc.group&&grp[dc.group]!==i)return;if(Math.random()>=(dc.chance??1))return;
    out.push([dc,Math.random()*(dc.slide||0),dc.phase==='random'?Math.random():0])});return out}
const PKDEC=new Set();let PKDRIFT=null;
function driftTick(t){if(PKDRIFT)document.documentElement.style.setProperty('--pkoff',`${(t*PKDRIFT[0]).toFixed(1)}px ${(t*PKDRIFT[1]).toFixed(1)}px`)}
function pkDecTf(el,mo){const m=mo||[0,0,0,1,1];
  el.style.transform=`translate(${((el._off||0)+m[0]).toFixed(1)}px,${m[1].toFixed(1)}px) rotate(${m[2].toFixed(1)}deg) scale(${m[3]})`+(el._mir?' scaleX(-1)':'');
  if(mo)el.style.opacity=(el._op*m[4]).toFixed(3)}
function decTick(t){for(const el of PKDEC){if(!el.isConnected){if(el._seen)PKDEC.delete(el);continue}el._seen=1;
  const tt=t+el._ph*7;pkArtTick(el,tt);pkDecTf(el,el._mo?pkMotion(el._mo,tt,el._ph):null)}}
function packDecor(d,box,head,bubbles,rtl,special){if(!PK||!bubbles)return;
  for(const [dc,slide,ph] of pkDecorFor(PK.theme.decor)){if(special&&dc.special===false)continue;const host=dc.on==='tab'?head:box;if(!host)continue;
    const el=pkArtEl(PK.id,dc.art,dc.size);el.className=dc.inside?'pkdec pkin':'pkdec';el.style.opacity=dc.opacity;let dw=dc.size;       // dw = its real width (size is the height)
    let a=dc.anchor;if(rtl)a=a.replace('left','§').replace('right','left').replace('§','right');
    el._mir=!!(rtl&&dc.mirror_rtl);el._op=dc.opacity;el._ph=ph;el._mo=(dc.motion&&dc.motion.type&&dc.motion.type!=='none')?dc.motion:null;
    el._k=a.startsWith('stretch')?0:a.includes('left')?slide:a.includes('right')?-slide:(slide-.5*(dc.slide||0))*.9;pkDecTf(el,null);
    if(el._mo||dc.art.sheet||dc.art.frames)PKDEC.add(el);
    if(el._k){const meas=()=>{el._off=el._k*Math.max(0,host.offsetWidth-(el.offsetWidth||dw));if(!PKDEC.has(el))pkDecTf(el,null)};
      requestAnimationFrame(meas);setTimeout(meas,400);setTimeout(meas,1500)}
    const o=dc.inside?'0':(-dc.size/2)+'px';
    if(a.startsWith('stretch')){el.style.left='4px';if(dc.fill)el.style.width='calc(100% - 8px)';else{el.style.right='4px';el.style.width='auto'}el.style.height=dc.size+'px';
      el.style.objectFit='fill';el.style[a==='stretch-bottom'?'bottom':'top']='0';el.style.top=a==='stretch-bottom'?'auto':'0'}
    else{el.style.top='auto';el.style.left='auto';
      if(a.includes('top'))el.style.top=o;else if(a.includes('bottom'))el.style.bottom=o;else el.style.top=`calc(50% - ${dc.size/2}px)`;
      if(a.includes('left'))el.style.left=dc.inside?'0':(-dw/2)+'px';else if(a.includes('right'))el.style.right=dc.inside?'0':(-dw/2)+'px';else el.style.left=`calc(50% - ${dw/2}px)`;
      const ar=dc.art,im=new Image();im.onload=()=>{const r=ar.sheet?(im.naturalWidth/(ar.columns||1))/(im.naturalHeight/Math.ceil((ar.count||1)/(ar.columns||1))):im.naturalWidth/Math.max(1,im.naturalHeight);
        if(!(r>0))return;dw=dc.size*r;el.style.width=dw+'px';if(el._sh)el._sh.style.cssText+=';left:0;top:0;width:100%;height:100%';if(!a.includes('left')&&!a.includes('right')&&dc.inside)el.style.left=`calc(50% - ${dw/2}px)`;if(el._place)el._place()};
      im.src=pkSrc(PK.id,ar.sheet||pkFrame(ar,0).f)}
    if(dc.inside||a.startsWith('stretch')){if(dc.inside)host.style.overflow='hidden';host.append(el);continue}
    // sticks out: put it on the message's row – the box / tab are cut by their clip-path (shape) and the tab by
    // overflow:hidden, which hid everything outside them (the app lets it stick out); the row is not outlined
    // by the shape's drop-shadows on .msg, and motion / slices move the row as a whole
    d.append(el);                                       // moved onto the row once the message is in it
    const place=()=>{const R=d.parentElement||d;
      for(const e of [R,d])if(getComputedStyle(e).position==='static')e.style.position='relative';
      if(el.parentElement!==R)R.append(el);
      const s=dc.size,ox=host.offsetLeft+(R!==d?d.offsetLeft:0),oy=host.offsetTop+(R!==d?d.offsetTop:0),
        w=host.offsetWidth,h=host.offsetHeight;
      el.style.left=(a.includes('left')?ox-dw/2:a.includes('right')?ox+w-dw/2:ox+w/2-dw/2)+'px';
      el.style.top=(a.includes('top')?oy-s/2:a.includes('bottom')?oy+h-s/2:oy+h/2-s/2)+'px';el.style.right=el.style.bottom='auto'};
    el._place=place;requestAnimationFrame(place);setTimeout(place,400);setTimeout(place,1500)}}      // again when emotes have loaded

// user looks: tint / texture / glow + a character on its path + speech bubble + sparks
function packLook(m,d,box,bubbles){const L=m.sp_look,id=m.sp_pack;if(!L||!id)return;
  d.classList.add('pk');const host=bubbles?box:d;host.style.position='relative';
  const t=document.createElement('div');t.className='pkbox';
  if(L.colors.box)t.style.background=L.colors.box;
  if(L.texture){t.style.backgroundImage=`url('${pkSrc(id,L.texture)}')`;t.style.backgroundBlendMode='normal'}
  if(L.colors.border)t.style.border='1.6px solid '+L.colors.border;
  if(L.glow.color)t.style.boxShadow=`0 0 ${(6+L.glow.strength*10).toFixed(0)}px ${L.glow.color}`;
  host.prepend(t);if(L.texture&&L.colors.box){const tt=t.cloneNode();tt.style.background=`url('${pkSrc(id,L.texture)}')`;
    tt.style.opacity=L.texture_opacity;tt.style.border='none';tt.style.boxShadow='none';host.insertBefore(tt,t.nextSibling)}
  if(L.colors.name){const n=d.querySelector('.name');if(n)n.style.color=L.colors.name}
  const ch=L.character;
  if(ch&&ch.path!=='orbit'){const k=(ch.path==='walk'?1.9:1)*ch.size;d.classList.add('sp');d.style.setProperty('--spw',(bubbles?3.9:2.8)*k+'em')}
  d._pk={L,id,seed:Math.random(),bubbles};
  if(ch){const el=pkArtEl(id,ch.art,10);el.classList.add('pkchar');el.style.width=el.style.height='auto';d.append(el);d._pk.char=el}
  if(L.say.lines.en||L.say.lines.fa){const s=document.createElement('div');s.className='pksay';d.append(s);d._pk.say=s}
  d._pk.sparks=[];for(const cfg of L.particles)for(let i=0;i<cfg.count;i++){let el;
    if(cfg.image){el=new Image();el.src=pkSrc(id,cfg.image)}else{el=document.createElement('div');el.textContent=cfg.emoji}
    el.className='pkspark';const s=pkR(cfg.size);el.style.width=el.style.height=s+'px';el.style.fontSize=s+'px';d.append(el);
    d._pk.sparks.push({el,cfg,i,s,sd:Math.random()})}}
function pkTickLooks(t){for(const d of document.querySelectorAll('.msg.pk')){const P=d._pk;if(!P)continue;
  const L=P.L,ch=L.character,W=d.clientWidth,H=d.clientHeight,rtl=d.dir==='rtl',fs=parseFloat(getComputedStyle(d).fontSize)||16;
  const box=(P.bubbles?d.querySelector('.box'):d)||d,br={l:box.offsetLeft,t:box.offsetTop,w:box.offsetWidth,h:box.offsetHeight};
  const tt=t+P.seed*10;
  for(const s of P.sparks){const per=2*(br.w+br.h),sp=s.cfg.speed[0]+(s.cfg.speed[1]-s.cfg.speed[0])*s.sd,
      dd=((s.sd+tt*sp/Math.max(1,per))%1)*per;let x,y;
    if(dd<br.w){x=br.l+dd;y=br.t}else if(dd<br.w+br.h){x=br.l+br.w;y=br.t+dd-br.w}
    else if(dd<2*br.w+br.h){x=br.l+br.w-(dd-br.w-br.h);y=br.t+br.h}else{x=br.l;y=br.t+br.h-(dd-2*br.w-br.h)}
    pkPlace(s.el,x,y,s.s,s.s,false,tt*s.cfg.spin+s.i*40,1,s.cfg.opacity*(.5+.5*Math.sin(tt*4+s.i*1.7)))}
  if(ch&&P.char){const el=P.char;pkArtTick(el,tt);const ar=(el.naturalWidth&&el.naturalHeight)?el.naturalWidth/el.naturalHeight:100/130;
    let h,cx,cy,mir;
    if(ch.path==='orbit'){h=fs*1.9*ch.size;const a=tt*ch.speed/Math.max(40,(br.w+br.h)/2),rx=br.w/2+h*.2,ry=br.h/2+h*.35;
      cx=br.l+br.w/2+rx*Math.cos(a);cy=br.t+br.h/2+ry*Math.sin(a);mir=(Math.sin(a)>0)===(ch.face==='right')}
    else{const spw=parseFloat(getComputedStyle(d).getPropertyValue('--spw'))*fs||fs*3.9;h=Math.min(H-2,fs*4.2*ch.size)*.95;
      const w=h*ar,left0=rtl?2:W-spw-2;let base=H-1;cx=left0+spw/2;
      if(ch.path==='walk'){const span=Math.max(0,spw-w),per=span>1?2*span/Math.max(5,ch.speed):1,k=(tt%per)/per,tri=k<.5?k*2:2-k*2;
        cx=left0+w/2+span*tri;mir=(k>=.5)===(ch.face==='right')}
      else{if(ch.path==='bounce')base-=Math.abs(Math.sin(tt*ch.speed/12))*h*.18;
        if(ch.path==='peek'){const k=(tt%5)/5,show=k<.55?0:(k<.85?Math.min(1,(k-.55)/.1):Math.max(0,1-(k-.85)/.1));base+=h*(1-show)}
        const wantR=ch.flip_rtl?rtl:false;mir=(ch.face==='right')!==wantR}
      cy=base-h/2}
    const [dx,dy,rot,sc,o]=pkMotion(ch.motion,tt,P.seed,ch.loop);el.style.height=h+'px';el.style.width=(h*ar)+'px';
    pkPlace(el,cx+dx,cy+dy,h*ar,h,mir,rot,sc,o);
    if(P.say){const lines=L.say.lines[document.documentElement.lang==='fa'?'fa':'en']||L.say.lines.en||L.say.lines.fa||[];
      if(lines.length){const ev=L.say.every,k=(tt%ev)/ev;P.say.textContent=lines[Math.floor(tt/ev)%lines.length];
        P.say.style.opacity=k<.42?1:0;const sw=P.say.offsetWidth;
        P.say.style.left=(rtl?cx+h*.35:cx-h*.35-sw)+'px';P.say.style.top=(cy-h/2-14)+'px'}}}}}

// big effects: flash / burst / sprite / ring / text steps
function packBurst(b,x,y){const e=b.pack_effect,id=b.pack_id;if(!e||!id)return;
  const L=document.createElement('div');L.className='pkfx';document.body.append(L);
  const W=innerWidth,H=innerHeight,T0=pkNow(),steps=[];y=Math.max(30,Math.min(H-20,y));   // like the app: a message still rising in from below
  for(const s of e.steps){const S={...s,els:[]};
    if(s.kind==='flash'){const f=document.createElement('div');f.style.cssText=`position:absolute;inset:0;background:${s.color};opacity:0`;L.append(f);S.els=[f]}
    else if(s.kind==='ring'){const r=document.createElement('div');r.style.cssText=`position:absolute;border-radius:50%;border:${s.width}px solid ${s.color};opacity:0`;L.append(r);S.els=[r]}
    else if(s.kind==='burst'){for(let i=0;i<s.count;i++){const sz=pkR(s.size);let el;
        if(s.image){el=new Image();el.src=pkSrc(id,s.image);el.style.width=el.style.height=sz+'px'}
        else{el=document.createElement('div');el.textContent=s.emoji;el.style.cssText=`position:absolute;font-size:${sz}px;line-height:1`}
        el.style.opacity=0;L.append(el);S.els.push({el,a:Math.random()*6.283,sp:pkR(s.speed),sz,spin:Math.random()*2-1})}}
    else if(s.kind==='sprite'){let fr=s.from,to=s.to;if(fr==='random-side'){fr=Math.random()<.5?'left':'right';
        if(['left','right','random-side'].includes(to))to=fr==='left'?'right':'left'}S.ends=[fr,to];
      for(let i=0;i<s.count;i++){const el=pkArtEl(id,s.art,s.size);el.style.opacity=0;L.append(el);
        S.els.push({el,t0:i*s.stagger,jit:(Math.random()*2-1)*s.spread,sd:Math.random()})}}
    else if(s.kind==='text'){const el=document.createElement('div');el.className='pkt';el.dir='auto';
      el.textContent=(s.text[document.documentElement.lang==='fa'?'fa':'en']||s.text.en||Object.values(s.text)[0]);
      el.style.cssText+=`font-family:'${(s.font||'Arial Black').replace(/['\\;]/g,'')}','Arial Black',sans-serif;font-weight:${s.font&&s.font!=='Arial Black'?700:400};font-size:${s.size}px;color:${s.color};-webkit-text-stroke:${Math.max(3,s.size/8)/2}px ${s.outline};paint-order:stroke fill;opacity:0`;
      L.append(el);S.els=[el]}
    steps.push(S)}
  const end=(name,s,sz,dy)=>{const yy=s.y*H+dy;return {left:[-sz,yy],right:[W+sz,yy],top:[x,-sz],bottom:[x,H+sz],message:[x,y],center:[W/2,yy]}[name]||[-sz,yy]};
  function frame(){const t=pkNow()-T0;
    for(const S of steps){const lt=t-S.at,Lg=S.length,u=Math.max(0,Math.min(1,lt/Lg));const live=lt>=0&&lt<=Lg;
      if(S.kind==='flash')S.els[0].style.opacity=live?S.strength*(1-u):0;
      else if(S.kind==='ring'){const r=10+S.max_radius*(1-Math.pow(1-u,3)),el=S.els[0];
        el.style.width=el.style.height=(2*r)+'px';el.style.left=(x-r)+'px';el.style.top=(y-r)+'px';el.style.opacity=live?1-u:0}
      else if(S.kind==='burst'){const fade=u<.6?1:Math.max(0,1-(u-.6)/.4);
        for(const q of S.els){const px=x+Math.cos(q.a)*q.sp*lt,py=y+Math.sin(q.a)*q.sp*lt+.5*S.gravity*lt*lt;
          pkPlace(q.el,px,py,q.sz,q.sz,false,q.spin*S.spin*lt,1,live?fade:0)}}
      else if(S.kind==='sprite'){for(const q of S.els){const uu=(lt-q.t0)/Lg;if(uu<0||uu>1){q.el.style.opacity=0;continue}
          const a=end(S.ends[0],S,S.size,q.jit),bb=end(S.ends[1],S,S.size,q.jit);let px=a[0]+(bb[0]-a[0])*uu,py=a[1]+(bb[1]-a[1])*uu;
          if(S.route==='hop')py-=Math.abs(Math.sin(uu*Math.PI*5))*S.size*.25;else if(S.route==='arc')py-=Math.sin(uu*Math.PI)*H*.25;
          const [dx,dy,rot,sc,o]=pkMotion(S.motion,lt+q.sd*2,q.sd),left=bb[0]<a[0];const ar=S.art,once=ar.loop===false;
          pkArtTick(q.el,once?Math.min(Math.max(0,lt-q.t0),((ar.frames?ar.frames.length:(ar.count||1))-.5)/(ar.fps||8)):lt+q.sd);
          pkPlace(q.el,px+dx,py+dy,S.size,S.size,S.flip&&(left===(S.face==='right')),rot,sc,o)}}
      else if(S.kind==='text'){const el=S.els[0],sc=S.pop?(u<.15?.6+.5*(u/.15):(u<.25?1.1-.1*(u-.15)/.1:1)):1;
        const mid=S.y!=null,ly=mid?S.y*H:y>S.size*2?Math.max(S.size,y-S.size*1.4):y+S.size*1.5;
        const ow=el.offsetWidth,fit=Math.min(1,W*.92/Math.max(1,ow)),hw=ow*fit*Math.max(1,sc)/2+4,cx=mid?W/2:Math.min(Math.max(x,hw),W-hw);el.style.transform=`translate(${cx-ow/2}px,${ly-el.offsetHeight/2}px) scale(${sc*fit})`;
        el.style.opacity=live?(u<.7?1:Math.max(0,1-(u-.7)/.3)):0}}
    if(t<e.duration+2.5)requestAnimationFrame(frame);else L.remove()}
  requestAnimationFrame(frame)}
(function pkLoop(){const t=pkNow();try{pkTickBg(t);pkTickLooks(t)}catch(e){}try{chTick()}catch(e){}try{bdTick(t)}catch(e){}try{decTick(t)}catch(e){}try{driftTick(t)}catch(e){}requestAnimationFrame(pkLoop)})();
"""
