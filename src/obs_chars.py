"""Routine characters on the OBS page – the browser twin of characters.py (same steps, same rules).

They live in #pkfront, a layer placed exactly over the chat area (in front of the messages); front movers of a
pack theme go there too.
"""

CHAR_CSS = r"""
#pkfront{position:fixed;left:0;top:0;width:0;height:0;pointer-events:none;z-index:14;overflow:hidden;display:none}
body.tfx-pack #pkfront{display:block}
body.rainonly #pkfront,body.viewersonly #pkfront{display:none!important}
#pkfront img,#pkfront div{position:absolute;left:0;top:0;will-change:transform}
"""

CHAR_JS = r"""
const CHR=[];
const CH_DEF={go:'walk',jump:'jump',stay:'sit',walk_top:'walk',hop_messages:'jump',peek:'idle',free:'walk',wait:'idle'};
const CH_FB={run:'walk',fall:'jump',land:'idle',sit:'idle',react:'idle',jump:'walk'};
const CH_NEED=['stay','walk_top','hop_messages','peek'];
function chFront(){let L=document.getElementById('pkfront');if(!L){L=document.createElement('div');L.id='pkfront';document.body.append(L)}return L}
function chFit(){const L=chFront(),c=document.getElementById('chat');if(!c)return;const r=c.getBoundingClientRect();
  L.style.left=r.left+'px';L.style.top=r.top+'px';L.style.width=r.width+'px';L.style.height=r.height+'px'}
function chArt(m,state){const S=m.states||{},seen=new Set();let s=state;
  while(s&&!seen.has(s)){if(S[s])return [s,S[s]];seen.add(s);s=CH_FB[s]}return S.idle?['idle',S.idle]:['_art',m.art]}
function chReset(){for(const r of CHR)for(const k in r.els)r.els[k].remove();CHR.length=0;
  if(!PK||!PK.theme)return;chFront();
  PK.theme.background.movers.forEach((m,i)=>{if(m.path!=='routine'||!m.routine)return;
    CHR.push({m,R:m.routine,size:m.size[0],seed:(i*.618+.13)%1,active:false,steps:[],si:0,st0:0,sx:0,sy:0,dx:0,dy:0,dur:0,
      x:null,y:0,face:1,state:'idle',stT0:0,target:null,cool:0,hops:0,hitI:0,clip:null,leftOff:false,skip:false,els:{}})})}
function chBoxes(){const c=document.getElementById('chat');if(!c)return [];const cr=c.getBoundingClientRect(),out=[];
  const rows=[...c.children].filter(r=>r._mo&&!r._mo.leave);
  for(let i=rows.length-1;i>=0;i--){const row=rows[i],msg=row.querySelector('.msg')||row;
    const box=document.body.classList.contains('bubbles')?(msg.querySelector('.box')||msg):msg;
    const r=msg.getBoundingClientRect(),b=box.getBoundingClientRect();
    if(b.bottom<cr.top-40||b.top>cr.bottom+240)continue;      // a new message may still be rising in from below
    out.push({id:row,x:r.left-cr.left,y:b.top-cr.top,w:r.width,h:b.bottom-b.top,kinds:row._kinds||new Set()})}
  return out}
function chPick(C,msgId,boxes){const rule=C.R.target;if(!boxes.length)return null;
  if(rule==='self')return boxes.some(b=>b.id===msgId)?msgId:null;
  if(rule==='newest')return boxes[0].id;if(rule==='random')return boxes[Math.floor(Math.random()*boxes.length)].id;
  const key={newest_special:'special',trigger:'trigger',event:'event'}[rule];const b=boxes.find(b=>b.kinds.has(key));return b?b.id:null}
function chBox(C,boxes){return boxes.find(b=>b.id===C.target)||null}
function chAt(C,st){return C.rat!=null?C.rat:st.at}
const CH_HOPS=['target','next','up','down','random'];
// one message up or down from where it stands (never skipping any), inside the routine's reach (characters._hop)
function chHop(C,boxes,mode){const ids=boxes.map(b=>b.id);let i=ids.indexOf(C.target);if(i<0)i=0;
  const top=Math.min(C.R.reach||30,ids.length)-1,ways=[];
  if((mode==='up'||mode==='random')&&i+1<=top&&boxes[i+1].y>C.size*.9)ways.push(i+1);
  if((mode==='down'||mode==='random')&&i-1>=0)ways.push(i-1);
  if(ways.length)C.target=ids[ways[Math.floor(Math.random()*ways.length)]];else if(ids.length)C.target=ids[Math.min(i,ids.length-1)];
  C.rat=.2+Math.random()*.65}
function chTop(C,b,at){const s=C.size;return [b.x+Math.max(s/2,Math.min(b.w-s/2,b.w*at)),b.y]}
function chNextHop(C,boxes){const i=boxes.findIndex(b=>b.id===C.target);
  if(i>=0)C.target=i+1<boxes.length?boxes[i+1].id:null;else if(boxes.length)C.target=boxes[0].id}
function chBegin(C,now,boxes,W,H){C.st0=now;C.sx=C.x;C.sy=C.y;C.clip=null;C.skip=false;C.hitI=0;if(C.si>=C.steps.length)return;
  let st=C.steps[C.si],k=st.kind;const floor=H-2;
  if(k==='go'||k==='jump'||k==='hop_messages')C.rat=null;
  if((st.chance??1)<1&&Math.random()>=st.chance){C.skip=true;C.dur=0;return}      // left out this time
  if((C.R.reach||30)<30&&(k==='go'||k==='jump')&&st.arg==='target'&&boxes.length){   // with a reach: from the floor only onto the bottom message
    const j=boxes.findIndex(b=>b.id===C.target);if(!(j>=0&&Math.abs(C.y-boxes[j].y)<4))C.target=boxes[0].id}
  if(k==='jump'&&st.arg==='floor'&&C.target!==null){const ids=boxes.map(b=>b.id),i=Math.max(0,ids.indexOf(C.target));
    if(i>0&&Math.abs(C.y-boxes[i].y)<4){                 // standing high up: hop down one message at a time
      const dn={kind:'jump',arg:'down',height:st.height,duration:st.duration,at:st.at,state:null,chance:1};
      C.steps.splice(C.si,0,...Array.from({length:i},()=>Object.assign({},dn)));st=C.steps[C.si];k=st.kind}}
  if(k==='jump'&&(st.arg==='up'||st.arg==='down'||st.arg==='random'))chHop(C,boxes,st.arg);
  if(k==='hop_messages'){C.hops=st.arg|0;chNextHop(C,boxes)}else if(k==='jump'&&st.arg==='next')chNextHop(C,boxes);
  const b=chBox(C,boxes);
  if(k==='go'){if(st.arg==='target'&&b){C.dx=chTop(C,b,st.at)[0];C.dy=floor}
    else if(st.arg==='offscreen'){C.dx=C.x<W/2?-C.size*1.2:W+C.size*1.2;C.dy=floor}else{C.dx=C.x;C.dy=floor}
    C.dur=Math.max(.05,Math.hypot(C.dx-C.x,C.dy-C.y)/Math.max(1,st.speed))}
  else if(k==='jump'||k==='hop_messages')C.dur=st.duration;else C.dur=typeof st.arg==='number'?st.arg:1;
  const needs=CH_NEED.includes(k)||((k==='go'||k==='jump')&&CH_HOPS.includes(st.arg));C.skip=needs&&!b}
function chStart(C,tgt,now,W,H,boxes){C.active=true;C.target=tgt;C.si=0;C.rat=null;C.steps=C.R.steps.slice();C.leftOff=false;
  if(C.x===null||C.x<-C.size||C.x>W+C.size){C.x=Math.random()<.5?-C.size:W+C.size;C.y=H-2}chBegin(C,now,boxes,W,H)}
// the target left: hop onto the nearest message below (then down one by one), or drop to the floor when there is none
function chAbort(C,now,W,H,boxes){boxes=boxes||[];
  if(C.R.leave==="last"){C.steps=[C.R.steps[C.R.steps.length-1]];C.target=null;C.si=0;chBegin(C,now,boxes,W,H);return}   // "leave": by its own last step
  const below=boxes.filter(b=>b.y>C.y+2);
  C.steps=[{kind:'jump',arg:'floor',height:20,duration:.5,at:.5,state:null},{kind:'go',arg:'offscreen',speed:160,at:.5,state:null}];C.target=null;
  if(below.length){const n=below.reduce((a,b)=>b.y<a.y?b:a);C.target=n.id;C.steps.unshift({kind:'jump',arg:'target',height:16,duration:.5,at:.5,state:null})}
  C.si=0;chBegin(C,now,boxes,W,H)}
function chTrigger(kinds,msgId){if(!CHR.length)return;const c=document.getElementById('chat');if(!c)return;
  const W=c.clientWidth,H=c.clientHeight,boxes=chBoxes(),now=moNow();
  for(const C of CHR){if(C.active||now<C.cool||!C.R.when.some(w=>kinds.has(w)))continue;if(Math.random()>C.R.chance)continue;
    const tgt=chPick(C,msgId,boxes);
    if(tgt===null&&C.R.steps.some(s=>CH_NEED.includes(s.kind)||s.arg==='target'))continue;chStart(C,tgt,now,W,H,boxes)}}
function chStep(C,now,boxes,W,H){
  if(!C.active&&C.R.when.includes('always')&&now>=C.cool&&boxes.length)chStart(C,C.R.target!=='self'?chPick(C,boxes[0].id,boxes):boxes[0].id,now,W,H,boxes);
  if(!C.active)return null;
  for(let n=0;n<10;n++){
    if(C.si>=C.steps.length){if(!C.leftOff&&C.x>-C.size&&C.x<W+C.size){C.leftOff=true;
        C.steps.push({kind:'go',arg:'offscreen',speed:140,at:.5,state:null});chBegin(C,now,boxes,W,H);continue}
      C.active=false;C.cool=now+C.R.cooldown;return null}
    const st=C.steps[C.si],k=st.kind;
    if(C.skip){if(C.target!==null&&!chBox(C,boxes)&&k!=='hop_messages')chAbort(C,now,W,H,boxes);else{C.si++;chBegin(C,now,boxes,W,H)}continue}
    const b=chBox(C,boxes),needs=CH_NEED.includes(k)||((k==='go'||k==='jump')&&CH_HOPS.includes(st.arg));
    if(needs&&!b){chAbort(C,now,W,H,boxes);continue}
    const t=now-C.st0,p=C.dur>0?Math.min(1,t/C.dur):1,px=C.x,floor=H-2;let state=st.state||CH_DEF[k];
    if(k==='go'){C.x=C.sx+(C.dx-C.sx)*p;C.y=C.sy+(C.dy-C.sy)*p;if(!st.state&&st.speed>200)state='run'}
    else if(k==='jump'||k==='hop_messages'){const [ex,ey]=(k==='jump'&&st.arg==='floor')?[C.sx,floor]:chTop(C,b,chAt(C,st));
      const hg=st.height*(ey>C.sy+4?.45:1);C.x=C.sx+(ex-C.sx)*p;C.y=C.sy+(ey-C.sy)*p-hg*4*p*(1-p);if(!st.state)state=p<.5?'jump':'fall'}
    else if(k==='stay'){[C.x,C.y]=chTop(C,b,chAt(C,st))}
    else if(k==='walk_top'){const s=C.size,lo=b.x+s/2,hi=b.x+Math.max(s/2,b.w-s/2),span=Math.max(1,hi-lo);
      const u0=Math.max(0,Math.min(1,(C.sx-lo)/span)),u=(u0+t*st.speed/span)%2;C.x=lo+span*(u<=1?u:2-u);C.y=b.y}
    else if(k==='peek'){const [tx,ty]=chTop(C,b,chAt(C,st));C.x=tx;C.y=ty+C.size*(1-Math.sin(Math.PI*p));C.clip=ty}
    else if(k==='free'){const V={t,p,d:C.dur,W,H,dir:C.face,seed:C.seed,x:C.sx,y:C.sy,size:C.size};
      if(b)Object.assign(V,{mx:b.x,my:b.y,mw:b.w,mh:b.h});
      if(st.x_js){C._fx=C._fx||{};const f=C._fx[st.x_js]||(C._fx[st.x_js]=mkF(st.x_js));C.x=f(V)}
      if(st.y_js){C._fx=C._fx||{};const f=C._fx[st.y_js]||(C._fx[st.y_js]=mkF(st.y_js));C.y=f(V)}}
    else if(k==='wait'){if(b&&Math.abs(C.sy-b.y)<3)C.y=b.y}
    if(Math.abs(C.x-px)>.3)C.face=C.x>px?1:-1;
    if(state!==C.state)C.stT0=now;C.state=state;
    for(const h=st.hit||[];C.hitI<h.length&&t>=h[C.hitI];){C.hitI++;if(b)moReact(b.id,new Set(['hit']))}   // a stomp / paw swipe shakes the message
    if(p>=1){if(k==='hop_messages'&&C.hops>1){C.hops--;chNextHop(C,boxes);
        if(chBox(C,boxes)){C.st0=now;C.sx=C.x;C.sy=C.y;return [C.x,C.y,C.state,C.face,C.clip]}}
      C.si++;chBegin(C,now,boxes,W,H);continue}
    return [C.x,C.y,C.state,C.face,C.clip]}
  return [C.x,C.y,C.state,C.face,C.clip]}
function chTick(){if(!CHR.length||!PK)return;chFit();const c=document.getElementById('chat');if(!c)return;
  const W=c.clientWidth,H=c.clientHeight,boxes=chBoxes(),now=moNow(),L=chFront();
  for(const C of CHR){const res=chStep(C,now,boxes,W,H);
    for(const k in C.els)C.els[k].style.visibility='hidden';
    if(!res)continue;const [x,y,state,face,clip]=res,m=C.m,[key,art]=chArt(m,state);
    let el=C.els[key];if(!el){el=pkArtEl(PK.id,art,C.size);L.append(el);C.els[key]=el}
    const tt=art.loop===false?Math.min(now-C.stT0,((art.frames?art.frames.length:(art.count||1))-.5)/(art.fps||8)):pkNow()+C.seed*3;
    pkArtTick(el,tt);const [dx,dy,rot,sc,o]=pkMotion(m.motion,pkNow(),C.seed);
    const mir=m.flip&&((face<0)===(m.face==='right'));
    el.style.visibility='visible';el.style.clipPath=clip!==null?`inset(-400px -400px ${Math.max(0,y-C.size/2+dy+C.size/2-clip)}px -400px)`:'';
    pkPlace(el,x+dx,y-C.size/2+dy,C.size,C.size,mir,rot,sc,m.opacity*o)}}
"""
