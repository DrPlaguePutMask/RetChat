"""JavaScript for the OBS page: the maths helpers formulas call (the browser twin of motion_math.PY_FUNCS).

Formulas reach the page already checked and turned into JS by motion_math.to_js(); the page only wraps them with
mkF().  Keep every function here identical to motion_math.py – tests/t_math_parity compares both.
"""

MATH_JS = r"""
const MF=(()=>{const L=1e6,c01=p=>p<0?0:(p>1?1:p),fl=Math.floor;
  const hash=i=>{const v=Math.sin(i*127.1+311.7)*43758.5453;return v-fl(v)};
  const clamp=(x,a=0,b=1)=>{const lo=Math.min(a,b),hi=Math.max(a,b);return x<lo?lo:(x>hi?hi:x)};
  const F={
    fin:x=>{x=+x;if(x!==x)return 0;return x>L?L:(x<-L?-L:x)},
    _div:(a,b)=>b===0?0:a/b, _mod:(a,b)=>b===0?0:a-b*fl(a/b),
    sin:Math.sin,cos:Math.cos,tan:Math.tan,asin:x=>Math.asin(clamp(x,-1,1)),acos:x=>Math.acos(clamp(x,-1,1)),
    atan:Math.atan,atan2:Math.atan2,abs:Math.abs,min:Math.min,max:Math.max,clamp,
    floor:fl,ceil:Math.ceil,round:x=>fl(x+.5),frac:x=>x-fl(x),sqrt:x=>x>0?Math.sqrt(x):0,
    pow:(a,b)=>Math.pow(a,b),exp:Math.exp,log:x=>x>0?Math.log(x):0,sign:x=>(x>0)-(x<0),
    step:(e,x)=>x>=e?1:0,hypot:Math.hypot,lerp:(a,b,t)=>a+(b-a)*t,mix:(a,b,t)=>a+(b-a)*t,
    smooth:(a,b,x)=>{if(b===undefined){x=a;a=0;b=1}else if(x===undefined){x=b;b=a;a=0}
      if(b===a)return x<a?0:1;const t=c01((x-a)/(b-a));return t*t*(3-2*t)},
    ease_in:p=>c01(p)**3,ease_out:p=>1-(1-c01(p))**3,
    ease_inout:p=>{p=c01(p);return p<.5?4*p**3:1-(-2*p+2)**3/2},
    back:p=>{p=c01(p);const c1=1.70158,c3=c1+1;return 1+c3*(p-1)**3+c1*(p-1)**2},
    elastic:p=>{p=c01(p);if(p===0||p===1)return p;return 2**(-10*p)*Math.sin((p*10-.75)*(2*Math.PI/3))+1},
    bounce:p=>{p=c01(p);const n1=7.5625,d1=2.75;
      if(p<1/d1)return n1*p*p;if(p<2/d1){p-=1.5/d1;return n1*p*p+.75}
      if(p<2.5/d1){p-=2.25/d1;return n1*p*p+.9375}p-=2.625/d1;return n1*p*p+.984375},
    tri:x=>1-Math.abs((x-fl(x))*2-1),saw:x=>x-fl(x),pulse:(x,d=.5)=>(x-fl(x))<d?1:0,
    noise:x=>{const i=fl(x),f=x-i,u=f*f*(3-2*f);return hash(i)*(1-u)+hash(i+1)*u},rand:hash};
  return F})();
// a checked formula (JS source from motion_math.to_js) -> function(V); numbers stay numbers
function mkF(src){if(src===undefined||src===null||src==='')return null;if(typeof src==='number')return()=>src;
  try{const f=new Function('V','F','return F.fin('+src+')');return V=>{try{return f(V,MF)}catch(e){return 0}}}
  catch(e){return null}}
"""

# Message motion on the page – the twin of ChatView._pose / _frame_tick (motion.py has the rules).
MOTION_CSS = r"""
#chat .row{animation:none!important}
#moSl{position:fixed;inset:0;pointer-events:none;z-index:6}
#moSl>.row{position:absolute;margin:0!important;transform-origin:50% 50%}
"""

MOTION_JS = r"""
let MO=null,MOSRC='';const REACTS=[];
const moNow=()=>performance.now()/1000;
function moPh(p){if(!p)return null;const o={},c={};for(const k in p.o||{}){const f=mkF(p.o[k]);if(f)o[k]=f}
  for(const k in p.c||{}){const f=mkF(p.c[k]);if(f)c[k]=f}
  let s=null;if(p.s){s={n:p.s.n,dir:p.s.dir,o:{}};for(const k in p.s.o||{}){const f=mkF(p.s.o[k]);if(f)s.o[k]=f}}
  return {d:+p.d||0,o,c,s,e:p.e?mkF(p.e):null,on:p.on||[],tg:p.tg||'self',live:!!p.live,
          empty:!Object.keys(o).length&&!Object.keys(c).length&&!s}}
function moBuild(js){if(!js)return null;
  const m={enter:moPh(js.enter),idle:moPh(js.idle),stack:moPh(js.stack),exit:moPh(js.exit),react:(js.react||[]).map(moPh).filter(Boolean),for:{}};
  for(const k in js.for||{})m.for[k]=moBuild(js.for[k]);return m}
function moSet(js){const k=JSON.stringify(js||null);if(k===MOSRC)return;MOSRC=k;MO=moBuild(js)}
const MULT={scale:1,sx:1,sy:1,opacity:1};
function moApply(P,ph,V,rtl){for(const k in ph.o){let v=ph.o[k](V);
    if(k in MULT)P[k]*=(k==='opacity'?Math.max(0,Math.min(1,v)):v);else P[k]+=v}
  for(const k in ph.c){const v=Math.max(0,Math.min(1,ph.c[k](V)));let s=k;
    if(k==='start')s=rtl?'right':'left';else if(k==='end')s=rtl?'left':'right';
    const i=['left','right','top','bottom'].indexOf(s);if(i>=0)P.clip[i]=Math.max(P.clip[i],v)}}
function moStackD(){return MO&&MO.stack?MO.stack.d:0}
function moExitD(){return MO&&MO.exit&&!MO.exit.empty?MO.exit.d:0}
// a new row: its state, then glide the others (and it) with the stack formula
function moPlace(row,m,before){const S={born:moNow(),seed:m.seed??Math.random(),f:m.mf||{},kind:m.mk||null,rtl:!!m.rtl,
    anim:!m.old,leave:null,mv:null,st:''};row._mo=S;
  const sd=moStackD();let rise=0;
  if(!m.old&&sd>0)for(const [k,top] of before){if(!k.isConnected||!k._mo)continue;
    const dy=top-k.getBoundingClientRect().top;if(Math.abs(dy)>0.5){const cur=moStackOff(k);k._mo.mv={from:dy+cur,t0:moNow()};rise=Math.max(rise,dy)}}
  if(rise>0.5)S.mv={from:rise,t0:moNow()};
  S.w=row.offsetWidth;S.h=row.offsetHeight}
function moStackOff(row){const S=row._mo;if(!S||!S.mv)return 0;const sd=moStackD();if(sd<=0){S.mv=null;return 0}
  const p=(moNow()-S.mv.t0)/sd;if(p>=1){S.mv=null;return 0}
  const e=MO.stack.e?MO.stack.e({p,t:p*sd,d:sd}):1-(1-p)**3;return S.mv.from*(1-e)}
function moLeave(row,speed){const d=moExitD()*speed;if(!row._mo||d<=0.02||RAINONLY){row.remove();return}
  if(row._mo.leave)return;row._mo.leave={t0:moNow(),d};setTimeout(()=>{moUnslice(row);row.remove()},d*1000+60)}
function moReact(row,kinds){if(!MO)return;const t0=moNow();
  for(const ph of MO.react)if(ph.on.some(k=>kinds.has(k)))REACTS.push({ph,t0,row,tg:ph.tg});
  if(REACTS.length>40)REACTS.splice(0,REACTS.length-40)}
function moKinds(m){const f=m.mf||{},ks=new Set(['new_message']);
  for(const k of ['trigger','event','special','mod','vip','first','me','sub'])if(f[k])ks.add(k);
  if(m.ev_kind)ks.add(m.ev_kind);return ks}
function moPose(row,now,i,n){const S=row._mo,m=(MO.for&&S.kind&&MO.for[S.kind])||MO;
  const P={x:0,y:0,scale:1,sx:1,sy:1,rotate:0,skew_x:0,skew_y:0,opacity:1,clip:[0,0,0,0],sl:null,slV:null};
  const age=now-S.born;let V=null;const env=()=>Object.assign({},S.f,{age,i,n,w:S.w||0,h:S.h||0,W:innerWidth,H:innerHeight,
    dir:S.rtl?-1:1,seed:S.seed,ev:999});
  const en=m.enter;
  if(S.anim&&en&&en.d>0&&age<en.d&&!en.empty){V=env();Object.assign(V,{t:age,p:Math.max(0,age/en.d),d:en.d});
    moApply(P,en,V,S.rtl);if(en.s){P.sl=en.s;P.slV=Object.assign({},V)}}   // own copy: idle / reactions change V
  if(m.idle&&!m.idle.empty){V=V||env();Object.assign(V,{t:age,p:0,d:0});moApply(P,m.idle,V,S.rtl)}
  for(const r of REACTS){const lt=now-r.t0;if(lt<0||lt>=r.ph.d)continue;
    if((r.tg==='self'&&r.row!==row)||(r.tg==='others'&&r.row===row))continue;
    V=V||env();Object.assign(V,{t:lt,p:lt/r.ph.d,d:r.ph.d,ev:Math.min(V.ev,lt)});moApply(P,r.ph,V,S.rtl)}
  const ex=m.exit;let lt=null,d=ex?ex.d:0;
  if(S.leave){lt=now-S.leave.t0;d=S.leave.d}
  else{const fs=fadeSecs();if(fs>0&&S.fadeAt!==undefined&&now>S.fadeAt)lt=now-S.fadeAt}
  if(lt!==null){if(!ex||ex.empty||d<=0)P.opacity=0;
    else{V=V||env();Object.assign(V,{t:lt,p:Math.min(1,lt/d),d});moApply(P,ex,V,S.rtl);if(ex.s){P.sl=ex.s;P.slV=Object.assign({},V)}
      if(lt>=d)P.opacity=0}}
  P.y+=moStackOff(row);return P}
function moTf(P){return `translate(${P.x.toFixed(2)}px,${P.y.toFixed(2)}px) rotate(${P.rotate.toFixed(2)}deg) `+
  `skew(${Math.max(-80,Math.min(80,P.skew_x)).toFixed(2)}deg,${Math.max(-80,Math.min(80,P.skew_y)).toFixed(2)}deg) `+
  `scale(${(P.scale*P.sx).toFixed(4)},${(P.scale*P.sy).toFixed(4)})`}
function moClip(c){if(!c.some(v=>v>0.0005))return '';const g='-18px',pc=v=>(v*100).toFixed(2)+'%';
  return `inset(${c[2]>0?pc(c[2]):g} ${c[1]>0?pc(c[1]):g} ${c[3]>0?pc(c[3]):g} ${c[0]>0?pc(c[0]):g})`}
function moUnslice(row){if(row._sl){for(const c of row._sl)c.remove();row._sl=null;row.style.visibility=''}}
function moSlice(row,P){const sp=P.sl,n=sp.n;let L=document.getElementById('moSl');
  if(!L){L=document.createElement('div');L.id='moSl';document.body.append(L)}
  if(!row._sl||row._sl.length!==n){moUnslice(row);row._sl=[];for(let j=0;j<n;j++){const c=row.cloneNode(true);c._mo=null;
      c.removeAttribute('data-mid');L.append(c);row._sl.push(c)}}
  const r=row.getBoundingClientRect(),base=P.opacity;row.style.visibility='hidden';
  for(let j=0;j<n;j++){const c=row._sl[j],V=Object.assign({},P.slV,{k:n>1?j/(n-1):0}),o=sp.o;
    const dx=o.x?o.x(V):0,dy=o.y?o.y(V):0,op=o.opacity?Math.max(0,Math.min(1,o.opacity(V))):1,sc=o.scale?o.scale(V):1,rot=o.rotate?o.rotate(V):0;
    const a=(j/n*100).toFixed(3),b=(100-(j+1)/n*100).toFixed(3);
    c.style.cssText=`left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px;visibility:visible;opacity:${(base*op).toFixed(3)};`+
      `clip-path:${sp.dir==='h'?`inset(${a}% -22px ${b}% -22px)`:`inset(-22px ${b}% -22px ${a}%)`};`+
      `transform:translate(${(P.x+dx).toFixed(2)}px,${(P.y+dy).toFixed(2)}px) rotate(${(P.rotate+rot).toFixed(2)}deg) scale(${(P.scale*sc).toFixed(4)})`}}
function moTick(){if(!MO)return;const now=moNow(),rows=[...chat.children].filter(r=>r._mo);
  const live=rows.filter(r=>!r._mo.leave),n=live.length;
  for(let k=REACTS.length-1;k>=0;k--)if(now-REACTS[k].t0>=REACTS[k].ph.d)REACTS.splice(k,1);
  rows.forEach(row=>{const S=row._mo,i=S.leave?n:n-1-live.indexOf(row);const P=moPose(row,now,i,n);
    if(P.sl&&P.opacity>0.01){moSlice(row,P);return}
    moUnslice(row);
    const tf=moTf(P),op=P.opacity.toFixed(3),cp=moClip(P.clip),key=tf+op+cp;if(key===S.st)return;S.st=key;
    row.style.transform=tf;row.style.opacity=op;row.style.clipPath=cp})}
(function moLoop(){try{moTick()}catch(e){}try{if(typeof shTick==='function')shTick()}catch(e){}requestAnimationFrame(moLoop)})();
addEventListener('resize',()=>{for(const r of chat.children)if(r._mo){r._mo.w=r.offsetWidth;r._mo.h=r.offsetHeight}});
"""
