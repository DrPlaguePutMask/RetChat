"""The bigger chat games on the OBS page (wheel, boss, site against site, race, word, predictions, best players).

Joined to obs_games.py: ``chatGame(d)`` there hands every kind listed in ``CGX`` to ``cgPlay`` here.  Each kind writes
its box as HTML from the state; ``cgMorph`` changes only what is different, so bars glide and canvases stay.  The app
draws the same things in game_draw.py."""

PLAY_CSS = r"""
.cg.wheel{--ac:#ec4899}.cg.boss{--ac:#ef5350}.cg.war{--ac:#22c3ee}.cg.race{--ac:#22c55e}.cg.word{--ac:#a78bfa}
.cg.predict{--ac:#f97316}.cg.board{--ac:#ffd23f}
.cg{--w:#ffd23f;--mu:#aab0c3}
body.gth .cg{--w:var(--gwin);--mu:var(--gmu)}
body.gth .cg.wheel,body.gth .cg.race,body.gth .cg.predict{--ac:var(--gac2)}
body.gth .cg.boss,body.gth .cg.war,body.gth .cg.word,body.gth .cg.board{--ac:var(--gac)}
.cgp:empty{display:none}
.cgx{text-align:center;overflow-wrap:anywhere}
.cgx p{margin:0;padding:0}
.cgx .b1{font-weight:800;font-size:1.35em;color:var(--w)} .cgx .b2{font-weight:800;font-size:1.1em}
.cgx .b3{font-weight:700;color:var(--ac)} .cgx .t{font-weight:700} .cgx .s{font-size:.82em;color:var(--mu);margin-top:3px}
.cgx .good{color:#37c871;font-weight:700} .cgx .bad{color:#ff6b6b;font-weight:700}
.cgx canvas{display:block;margin:0 auto}
.cgp1{display:flex;align-items:center;justify-content:center;gap:.4em;font-weight:700;margin-top:2px}
.cgp1 img{height:1em} .cgp1.big{font-size:1.45em;font-weight:800}
.cgcols{columns:2;column-gap:6px} .cgcols .cgo{break-inside:avoid;margin:0 0 5px}
.cgwh{position:relative;width:min(100%,17em);aspect-ratio:1;margin:0 auto .6em}
.cgwh canvas{width:100%;height:100%;will-change:transform}
.cgwh::before{content:"";position:absolute;z-index:2;left:50%;top:-.35em;width:1.6em;height:1.7em;transform:translateX(-50%);
  background:#fff;clip-path:polygon(0 0,100% 0,50% 100%);filter:drop-shadow(0 1px 1px #000)}
.cgwh::after{content:"";position:absolute;z-index:2;inset:42.5%;border-radius:50%;background:var(--w);box-shadow:0 0 0 1.5px rgba(0,0,0,.45)}
.cgbo{position:relative;height:8.6em;margin:.2em 0 .5em}
.cgbo img{height:100%;max-width:70%;object-fit:contain;transform-origin:50% 100%}
.cgbo img.hit{animation:cghit .35s ease-out}
.cgbo img.dead{transform:rotate(-14deg);opacity:.55;transition:transform .8s,opacity .8s}
@keyframes cghit{20%{transform:translateX(.5em) scale(1.05,.93)}50%{transform:translateX(-.4em)}75%{transform:translateX(.2em)}}
.cgfl{position:absolute;white-space:nowrap;font-weight:800;pointer-events:none;animation:cgfl 1.2s ease-out forwards;transform:translate(-50%,0)}
.cgfl.g{color:var(--w);font-size:1.12em}
@keyframes cgfl{from{opacity:1}to{opacity:0;transform:translate(-50%,-1.8em)}}
.cghp{position:relative;height:1.5em;border-radius:1em;background:rgba(128,128,128,.28);overflow:hidden;margin-bottom:.45em}
.cghp i,.cghp u{position:absolute;inset-block:0;inset-inline-start:0;border-radius:1em}
.cghp i{background:var(--hp);transition:width .25s} .cghp u{background:rgba(255,255,255,.7);transition:width .9s .15s}
.cghp b{position:absolute;inset:0;display:grid;place-items:center;font-size:.88em;color:#fff;text-shadow:0 1px 2px #000}
.cgsides{display:flex;justify-content:space-between;gap:.6em;font-weight:800;font-size:1.05em}
.cgsides span{display:flex;align-items:center;gap:.4em;min-width:0} .cgsides img{height:1.3em}
.cgsides.s{font-weight:400;font-size:.82em;color:var(--mu);margin:0 0 .4em}
.cgcells{display:flex;flex-wrap:wrap;justify-content:center;gap:.22em;margin:.3em 0 .45em}
.cgcells i{font-style:normal;display:grid;place-items:center;width:1.55em;height:1.8em;font-size:1.25em;font-weight:800;border-radius:.3em;
  background:rgba(128,128,128,.24);box-shadow:inset 0 0 0 1.6px var(--ac)}
.cgcells i.on{box-shadow:inset 0 0 0 1.6px var(--w);animation:cgpop .5s cubic-bezier(.2,1.6,.4,1)} .cgcells i.no{color:#ff6b6b}
.cgcells i.sp{background:none;box-shadow:none;width:.7em}
.cghearts{letter-spacing:.18em;color:#ff4d6d} .cghearts s{text-decoration:none;color:rgba(128,128,128,.5)}
.cgvotes span{display:inline-block;margin:0 .5em;font-weight:800;font-size:1.1em}
"""

PLAY_JS = r"""
// ── the bigger games (see obs_play.py) ──
const cgV=n=>getComputedStyle(CG.firstChild).getPropertyValue(n).trim();
function cgMorph(a,b){if(a.nodeName!==b.nodeName){a.replaceWith(b);return}
  if(a.nodeType===3){if(a.data!==b.data)a.data=b.data;return}
  for(const t of [...a.attributes])if(!b.hasAttribute(t.name)&&t.name!=='width'&&t.name!=='height'&&!(t.name==='style'&&a.nodeName==='CANVAS'))a.removeAttribute(t.name);
  for(const t of b.attributes)if(a.getAttribute(t.name)!==t.value)a.setAttribute(t.name,t.value);
  const x=[...a.childNodes].filter(n=>!(n.classList&&n.classList.contains('cgfl'))),y=[...b.childNodes];
  y.forEach((n,i)=>x[i]?cgMorph(x[i],n):a.append(n));x.slice(y.length).forEach(n=>n.remove())}
const cgS=k=>(o)=>cgEsc(cgNum(cgL(k,o))), cgT=(k,o)=>cgEsc(cgL(k,Object.fromEntries(Object.entries(o||{}).map(([a,v])=>[a,typeof v==='number'?cgNum(v):v]))));
const cgLR=w=>'\u200e'+w+'\u200e';
const cgP=(c,h)=>'<p class="'+c+'">'+h+'</p>';                 // our own words follow the box's direction …
const cgU=t=>'<bdi>'+cgEsc(t)+'</bdi>', cgI=t=>'\u2068'+t+'\u2069';   // … and other people's words have their own
function cgWho(u,cls,a,b){return '<div class="cgp1 '+(cls||'')+'">'+(u.platform?'<img src="/logo/'+cgEsc(u.platform)+'.png" onerror="this.remove()">':'')+
  '<span>'+(a||'')+'<bdi>'+cgEsc(u.user)+'</bdi>'+(b||'')+'</span></div>'}
function cgBars(rows,two){return '<div class="'+(two?'cgcols':'')+'">'+rows.map(r=>'<div class="cgo'+(r.win?' w':'')+'" style="--oc:'+r.c+'"><i style="width:'+
  (r.p>0?Math.max(3,Math.min(100,r.p*100)):0)+'%"></i><span><b>'+r.a+'</b><em>'+r.b+'</em></span></div>').join('')+'</div>'}
const cgClaim=d=>(d.claim||[]).length?d.claim.slice(-2).map(c=>'<div class="cgc" dir="auto">💬 '+cgEsc(c)+'</div>').join(''):
  d.claim_left!=null?'<div class="cgc cgcl"></div>':'';
const CGSITE={twitch:['Twitch','#9146ff'],kick:['Kick','#53fc18'],youtube:['YouTube','#ff3b3b'],aparat:['Aparat','#ed145b'],onefa:['OneFa','#1fa2ff']};
const cgSide=(d,i)=>d.by_site?(CGSITE[d.sides[i].name]||[d.sides[i].name,'#7c5cff']):[d.sides[i].name,['#38a3ff','#ff7a2f'][i%2]];
const cgRC=(i,l)=>'hsl('+(i*137)%360+' 85% '+(l||60)+'%)';
const cgSliceC=(i,n)=>{const k=CGCOL.length;return CGCOL[(n%k===1&&i===n-1?i+2:i)%k]};
function cgOn(c){const m=/^#(..)(..)(..)/.exec(c);return m&&.3*parseInt(m[1],16)+.59*parseInt(m[2],16)+.11*parseInt(m[3],16)>150?'#14121c':'#fff'}
function cgFont(px){return '700 '+px+'px '+getComputedStyle(CG.firstChild).fontFamily}
function cgCanvas(c,w,h){const r=Math.max(1,window.devicePixelRatio||1);const W=Math.round(w*r),H=Math.round(h*r);
  if(c.width!==W||c.height!==H){c.width=W;c.height=H;c.style.width=w+'px';c.style.height=h+'px'}
  const x=c.getContext('2d');x.setTransform(r,0,0,r,0,0);x.clearRect(0,0,w,h);return x}
function cgCut(x,t,w){if(x.measureText(t).width<=w)return t;while(t.length>1&&x.measureText(t+'…').width>w)t=t.slice(0,-1);return t+'…'}
function cgRunner(x,px,py,h,col,ink,step){x.save();x.translate(px,py);x.scale(h/20,h/20);x.strokeStyle=ink;x.lineWidth=1.9;x.lineCap='round';
  for(const s of [0,Math.PI]){x.beginPath();x.moveTo(0,-6);x.lineTo(4.4*Math.sin(step+s),-Math.max(0,2.2*Math.cos(step+s)));x.stroke()}
  x.translate(0,-1.2*Math.abs(Math.sin(step)));x.lineWidth=1.1;x.fillStyle=col;x.beginPath();x.roundRect(-5.4,-19,10.8,14.6,5.2);x.fill();x.stroke();
  x.fillStyle='#fff';x.beginPath();x.ellipse(2.6,-13.6,2.3,2.5,0,0,7);x.fill();x.fillStyle='#101018';x.beginPath();x.ellipse(3.4,-13.4,1.1,1.3,0,0,7);x.fill();x.restore()}
function cgFit(x,t,w,n,fs){let px=0;for(px of n<=7?[1,.93,.86,.8]:[.86,.8,.72]){x.font=cgFont(px*fs);if(x.measureText(t).width<=w)return [px*fs,[t]]}
  const ws=t.split(/\s+/);if(n>9||ws.length<2)return [px*fs,[cgCut(x,t,w)]];let best=1,bw=1e9;
  for(let i=1;i<ws.length;i++){const m=Math.max(x.measureText(ws.slice(0,i).join(' ')).width,x.measureText(ws.slice(i).join(' ')).width);if(m<bw){bw=m;best=i}}
  return [px*fs,[cgCut(x,ws.slice(0,best).join(' '),w),cgCut(x,ws.slice(best).join(' '),w)]]}
let CGWK='',CGROPE=0,CGHITS=0,CGFR='';
const CGX={
 wheel:{html(d){const n=d.slices.length;
   if(d.phase==='open'||d.phase==='closing')return cgP('b2',cgT('wheel_vote'))+cgBars(d.slices.map((t,i)=>({a:cgNum(i+1)+'&nbsp;&nbsp;'+cgU(t),b:d.votes[i]?cgNum(d.votes[i]):'',
     p:d.top?d.votes[i]/d.top:0,c:cgSliceC(i,n)})),n>6)+cgP('s',cgT('wheel_vote_how',{n:d.keep}));
   const who=d.who||cgL('chat');let h='<div class="cgwh"><canvas></canvas></div>';
   if(d.phase==='spin')h+=cgP('b2',cgT('wheel_spins',{who:cgI(who)}));
   else if(d.phase==='land')h+=cgP('b1',cgU(d.slices[d.pick]))+cgP('s',cgT('wheel_by',{who:cgI(who)}));
   else{const l=[];if(d.don)l.push(cgP('t',cgEsc(d.don)));if(d.need)l.push('<p class="t cgrest"></p>');h+=l.join('')||cgP('t',cgT('wheel_ready'))}
   return h+(d.waiting?cgP('s',cgT('wheel_waiting',{n:d.waiting})):'')},
  tick(d){const e=CG.querySelector('.cgrest');if(e){const r=d.rest-cgEl();e.textContent=r>0?cgNum(cgL('wheel_rest',{s:Math.ceil(r)})):cgNum(cgL('wheel_chat',{n:d.have,need:d.need}))}},
  frame(d){const c=CG.querySelector('.cgwh canvas');if(!c)return;const D=c.parentNode.clientWidth,n=d.slices.length;
   const key=D+'|'+d.slices.join('|')+CGCOL.join()+cgV('--w');
   if(key!==CGWK||!c.dataset.ok){CGWK=key;c.dataset.ok=1;const x=cgCanvas(c,D,D),r=D/2-3;c.style.width=c.style.height='100%';x.translate(D/2,D/2);
     const fs=parseFloat(getComputedStyle(c).fontSize);
     d.slices.forEach((t,i)=>{const a=2*Math.PI/n,s=-Math.PI/2+i*a,col=cgSliceC(i,n);x.beginPath();x.moveTo(0,0);x.arc(0,0,r,s,s+a);x.closePath();x.fillStyle=col;x.fill();
       x.strokeStyle='rgba(0,0,0,.35)';x.lineWidth=1.2;x.stroke();x.save();x.rotate(s+a/2);const [px,ls]=cgFit(x,t,r*.71,n,fs);x.font=cgFont(px);x.fillStyle=cgOn(col);
       x.textAlign='right';x.textBaseline='middle';x.direction=/[\u0600-\u06ff]/.test(t)?'rtl':'ltr';ls.forEach((l,k)=>x.fillText(l,r*.94,(k-(ls.length-1)/2)*px*1.25));x.restore()});
     x.beginPath();x.arc(0,0,r-1,0,7);x.strokeStyle=cgV('--w');x.lineWidth=4;x.stroke()}
   let t=d.r1;if(d.phase==='spin'){const k=Math.max(0,Math.min(1,1-(d.spin_left-cgEl())/6));t=d.r0+(d.r1-d.r0)*(1-Math.pow(1-k,3.2))}   // 6 = games_play.WHEEL_SECS
   const tr='rotate('+(t*360).toFixed(2)+'deg)';if(c.style.transform!==tr)c.style.transform=tr}},
 boss:{html(d){const done=d.phase==='done',p=d.hp/d.max;
   let h=done?cgP('b1',cgT(d.beaten?'boss_won':'boss_lost'))+(d.beaten&&d.item?cgP('b2',(d.lab&&d.lab.fa?'← ':'→ ')+cgU(d.item)):''):cgP('b2',d.name?cgU(d.name):cgT('boss'));
   h+='<div class="cgbo"><img src="'+cgEsc(d.art||'')+'"'+(done&&d.beaten?' class="dead"':'')+'></div><div class="cghp" style="--hp:'+(p>.5?'#22c55e':p>.22?'#f59e0b':'#ef4444')+'"><u style="width:'+p*100+
     '%"></u><i style="width:'+p*100+'%"></i><b>♥ '+cgNum(d.hp+' / '+d.max)+'</b></div>';
   if(done)return h+d.top.map((t,i)=>cgWho(t,'',cgNum(i+1)+'. ','&nbsp; · &nbsp;'+cgNum(t.n))).join('');
   return h+cgP('b3',cgT('boss_how',{word:cgLR(d.word)}))+cgP('s',cgT('fighters',{n:d.fighters})+(d.pays?'&nbsp; · &nbsp;'+cgT('boss_don'):''))},
  after(d,fresh){const top=Math.max(0,...d.hits.map(h=>h.i));if(fresh){CGHITS=top;return}
   const box=CG.querySelector('.cgbo'),im=box&&box.querySelector('img');if(!box)return;
   const nw=d.hits.filter(h=>h.i>CGHITS);CGHITS=top;if(!nw.length)return;
   if(!d.beaten){im.classList.remove('hit');void im.offsetWidth;im.classList.add('hit')}
   for(const h of nw){const e=document.createElement('div');e.className='cgfl'+(h.gold?' g':'');e.style.left=(h.i%2?16:84)+'%';e.style.top=(.4+1.9*((h.i>>1)%4))+'em';
     e.innerHTML='−'+cgNum(h.dmg)+' <bdi>'+cgEsc(h.user.length>(h.gold?8:12)?h.user.slice(0,h.gold?7:11)+'…':h.user)+'</bdi>';box.append(e);setTimeout(()=>e.remove(),1300)}},
  win:d=>d.beaten},
 war:{html(d){const done=d.phase==='done';let h='';
   if(done)h+=cgP('b1',d.winner!=null?'🏆 '+cgT('war_won',{who:cgI(cgSide(d,d.winner)[0])}):cgT('war_tie'));
   if(d.sides.length>2)h+=cgBars(d.sides.map((s,i)=>({a:cgEsc(cgSide(d,i)[0]),b:cgNum(s.pct+'%')+'&nbsp; · &nbsp;'+cgNum(s.n),p:s.part,c:cgSide(d,i)[1],win:s.win})));
   else{const im=i=>d.by_site?'<img src="/logo/'+cgEsc(d.sides[i].name)+'.png" onerror="this.remove()">':'';
     const sm=i=>'<span dir="auto">'+(d.by_site?cgT('war_share',{p:cgNum(d.sides[i].pct+'%'),n:d.sides[i].n}):cgT('people',{n:d.sides[i].n}))+'</span>';
     h+='<div class="cgsides" dir="ltr"><span>'+im(0)+'<bdi>'+cgEsc(cgSide(d,0)[0])+'</bdi></span><span><bdi>'+cgEsc(cgSide(d,1)[0])+'</bdi>'+im(1)+'</span></div><canvas class="cgrope"></canvas><div class="cgsides s" dir="ltr">'+sm(0)+sm(1)+'</div>'}
   if(done)return h;
   return h+(d.by_site?cgP('b3',cgT('war_how',{word:cgLR(d.word)}))+cgP('s',cgT('war_fair')):cgP('b3',cgT('war_how_words',{a:cgI(d.sides[0].name),b:cgI(d.sides[1].name)})))},
  after(d,fresh){if(fresh)CGROPE=0;CGFR=''},
  frame(d){const c=CG.querySelector('.cgrope');if(!c)return;if(CGFR==='still'&&Math.abs(CGROPE-d.pos)<.002)return;CGROPE+=(d.pos-CGROPE)*.09;if(Math.abs(CGROPE-d.pos)<.002)CGROPE=d.pos;
   CGFR=CGROPE===d.pos?'still':'';const w=c.parentNode.clientWidth,fs=parseFloat(getComputedStyle(c).fontSize),H=fs*3.4,x=cgCanvas(c,w,H),cy=H*.52,cx=w/2+CGROPE*(w/2-3*fs);
   x.setLineDash([4,3]);x.strokeStyle='rgba(140,140,150,.7)';x.lineWidth=2;x.beginPath();x.moveTo(w/2,2);x.lineTo(w/2,H-2);x.stroke();x.setLineDash([]);
   for(const i of [0,1]){const col=cgSide(d,i)[1];x.strokeStyle=col;x.lineWidth=5;x.lineCap='round';x.beginPath();x.moveTo(cx,cy);x.lineTo(i?w-6:6,cy);x.stroke();
     const k=d.sides[i].n?Math.min(4,1+Math.floor(d.sides[i].n/3)):0;for(let j=0;j<k;j++){const bx=fs+j*fs*1.25;x.save();x.translate(i?w-bx:bx,cy+fs*1.25);x.scale(i?1:-1,1);x.rotate(.16);
       cgRunner(x,0,0,fs*1.95,col,'rgba(0,0,0,.6)',.9+j);x.restore()}}
   x.strokeStyle=getComputedStyle(CG.firstChild).color;x.lineWidth=2.4;x.beginPath();x.moveTo(cx,cy-fs*1.5);x.lineTo(cx,cy+fs*.7);x.stroke();x.fillStyle=cgV('--w');x.beginPath();x.moveTo(cx,cy-fs*1.5);x.lineTo(cx+fs*1.15,cy-fs);x.lineTo(cx,cy-fs*.5);x.fill()},
  win:d=>d.winner!=null},
 race:{html(d){
   if(d.phase==='open'||d.phase==='closing')return '<div class="cgbig">'+cgT('race_how',{word:cgLR(d.word)})+'</div><div class="cgmid">'+cgT('runners',{n:d.entries})+'</div>'+
     (d.prize?cgP('t',cgT('prize',{x:cgI(d.prize)})):'')+((d.recent||[]).length?'<div class="cgrec">'+d.recent.map(r=>cgEsc(r.user)).join('&nbsp;&nbsp; ')+'</div>':'');
   if(d.phase==='race')return '<canvas class="cgtrack"></canvas><p class="t cgtop"></p>';
   if(!d.winner)return cgP('b2',cgT('no_one'));const pl=(d.places&&d.places.length)?d.places:[d.winner];
   return '<div class="cgwl">'+cgT('race_won')+'</div>'+pl.map((p,i)=>cgWho(p,i?'':'big',['🥇 ','🥈 ','🥉 '][i])).join('')+(d.prize?cgP('t',cgT('prize',{x:cgI(d.prize)})):'')+cgClaim(d)},
  frame(d){if(d.phase!=='race')return;const c=CG.querySelector('.cgtrack');if(!c)return;const R=d.runners,n=R.length,t=d.t+cgEl(),w=c.parentNode.clientWidth,fs=parseFloat(getComputedStyle(c).fontSize);
   const lanes=n<=8,lane=fs*(n<=5?1.9:1.6),H=lanes?n*lane+6:fs*11.5,x=cgCanvas(c,w,H),L=fs*.8,E=w-26,ck=6;
   x.fillStyle='rgba(128,128,128,.17)';x.beginPath();x.roundRect(0,0,w,H,8);x.fill();
   for(let k=0;k*ck<H;k++)for(const q of [0,1]){x.fillStyle=(k+q)%2?'#f4f4f4':'#14141c';x.fillRect(E+6+q*ck,k*ck,ck,Math.min(ck,H-k*ck))}
   const pos=R.map(r=>{if(t<=0)return 0;const u=t/r[2];return u>=1?1:u+.085*Math.sin(Math.PI*u)*Math.sin(2*Math.PI*r[3]*u+r[4])});     // = games_play.race_pos
   const ord=R.map((_,i)=>i).sort((a,b)=>pos[b]-pos[a]||R[a][2]-R[b][2]),run=i=>t>0&&pos[i]<1?t*11+i:.6,tx=getComputedStyle(CG.firstChild).color;x.textBaseline='middle';
   if(lanes){x.font=cgFont(fs*.88);R.forEach((r,i)=>{const b=(i+1)*lane;if(i){x.strokeStyle='rgba(128,128,128,.25)';x.lineWidth=1;x.beginPath();x.moveTo(4,b-lane+3);x.lineTo(E,b-lane+3);x.stroke()}
       const px=L+pos[i]*(E-L);cgRunner(x,px,b,lane*.84,cgRC(i),cgRC(i,25),run(i));const nm=cgCut(x,r[0],w*.36),nw=x.measureText(nm).width;x.fillStyle=tx;x.textAlign='left';
       x.fillText(nm,px+fs+nw<E?px+fs*.85:px-fs*.85-nw,b-lane*.42)})}
   else{const top=ord.slice(0,5),sz=fs*(n<=60?1:n<=200?.75:.6),yy=(i,a,b)=>a+((i*.6180339)%1)*(H-b);
     for(let k=ord.length-1;k>=5;k--){const i=ord[k],px=L+pos[i]*(E-L),b=yy(i,fs*1.2,fs*1.5);if(n<=120)cgRunner(x,px,b,sz,cgRC(i),cgRC(i,25),run(i));else{x.fillStyle=cgRC(i);x.fillRect(px-2,b-5,4,5)}}
     x.font=cgFont(fs*.8);const tags=[];for(const i of top.slice().reverse())cgRunner(x,L+pos[i]*(E-L),yy(i,fs*1.6,fs*2.1),fs*1.45,cgRC(i),cgRC(i,25),run(i));
     for(const i of top){const px=L+pos[i]*(E-L),b=yy(i,fs*1.6,fs*2.1);if(t<.4||tags.some(y=>Math.abs(y-b)<fs*1.15))continue;tags.push(b);
       const nm=cgCut(x,R[i][0],fs*7),nw=x.measureText(nm).width,lx=px-fs-nw-6>0?px-fs-nw-3:px+fs*.8;x.fillStyle='rgba(0,0,0,.6)';x.beginPath();x.roundRect(lx,b-fs*1.25,nw+6,fs*1.1,4);x.fill();x.fillStyle='#fff';x.textAlign='left';x.fillText(nm,lx+3,b-fs*.68)}}
   if(t<.8){x.font=cgFont(fs*3.2);x.textAlign='center';const s=t<0?cgNum(Math.ceil(-t)):cgL('race_go');x.fillStyle='rgba(0,0,0,.75)';x.fillText(s,w/2+2,H/2+2);x.fillStyle=cgV('--w');x.fillText(s,w/2,H/2)}
   const e=CG.querySelector('.cgtop'),tt=t>1?ord.slice(0,3).map((i,k)=>cgNum(k+1)+'. '+cgI(R[i][0])).join('\u2003'):cgNum(cgL('runners',{n}));if(e&&e.textContent!==tt&&!(e._at&&performance.now()-e._at<250)){e.textContent=tt;e._at=performance.now()}},
  win:d=>!!d.winner},
 word:{html(d){const done=d.phase==='done',U=c=>cgEsc(c.toUpperCase());let h=d.hint?cgP('b2',cgT('word_hint',{x:cgI(d.hint)})):'';
   h+='<div class="cgcells" dir="'+(d.rtl?'rtl':'ltr')+'">'+d.cells.map((c,i)=>c===' '?'<i class="sp"></i>':'<i class="'+(c!=null?(d.found[i]||d.won?'on':'on no'):'')+'">'+(c!=null?U(c):'')+'</i>').join('')+'</div>';
   h+='<p class="cghearts">'+'♥'.repeat(d.lives)+'<s>'+'♥'.repeat(d.max_lives-d.lives)+'</s></p>';
   if(d.wrong.length)h+=cgP('s',cgT('word_wrong',{x:d.wrong.map(c=>c.toUpperCase()).join('  ')}));
   if(done)return h+cgP(d.won?'b1':'b2',(d.won?'🏆 ':'')+(d.solver?cgT('word_solver',{who:cgI(d.solver)}):cgT(d.won?'word_won':'word_lost')));
   if(d.last)h+=cgP(d.last.hit?'good':'bad',cgT(d.last.hit?'word_hit':'word_miss',{ch:d.last.ch.toUpperCase()}));
   if(d.votes.length)h+='<p class="cgvotes">'+d.votes.map(v=>'<span>'+U(v[0])+' '+cgNum(v[1])+'</span>').join('')+'</p>';
   return h+cgP('s',cgT('word_how'))},win:d=>d.won},
 predict:{html(d){let h=d.question?cgP('b2',cgU(d.question)):'';
   h+=cgBars(d.options.map((o,i)=>({a:(o.win?'🏆 ':'')+cgNum(i+1)+'&nbsp;&nbsp;'+cgU(o.text),b:cgT('pts',{n:o.pts})+'&nbsp; · &nbsp;'+cgNum(o.n),p:o.pct/100,c:CGCOL[i%CGCOL.length],win:o.win})))+'<div style="height:.5em"></div>';
   if(d.phase==='done')return h+(d.best.length?d.best.map(b=>cgWho(b,'','','&nbsp; <bdi dir="ltr">+'+cgNum(b.n)+'</bdi>')).join(''):cgP('s',cgT('predict_none')));
   if(d.phase!=='open')return h+cgP('b3',cgT('predict_wait'));
   return h+cgP('b3',cgT('predict_how',{x:'\u2068'+d.options[0].text+' 50\u2069'}))+cgP('s',cgT('predict_free'))},win:d=>d.best.length>0},
 board:{html(d){if(!d.rows.length)return cgP('t',cgT('board_empty'));const m=Math.max(1,d.rows[0].pts);
   return cgBars(d.rows.map((r,i)=>({a:(['🥇','🥈','🥉'][i]||cgNum(i+1)+'.')+'&nbsp; '+cgU(r.user),b:cgNum(r.pts),p:r.pts/m,c:CGCOL[i%CGCOL.length]})))}}};
const CGEMO={wheel:'🎡',boss:'👹',war:'🚩',race:'🏁',word:'🔤',predict:'🔮',board:'🏆'};
function cgPill(d){const p=d.phase;   // null = as for polls and raffles
  if(d.kind==='board'||(d.kind==='wheel'&&(p==='ready'||p==='spin'||p==='land')))return '';
  if(d.kind==='race'&&p==='race')return cgL(d.secs-d.t-cgEl()>0?'race_on':'race_end');
  if(d.kind==='predict'&&p==='wait')return cgL('closed');return null}
function cgPlay(d,fresh,oldPhase){const X=CGX[d.kind],done=d.phase==='done'||d.phase==='land',fa=d.lab&&d.lab.fa;
  const t=document.createElement('div');t.innerHTML='<div class="cg '+d.kind+(done?' done':'')+(fresh?'':' still')+'" dir="'+(fa?'rtl':'ltr')+'"><div class="cgh"><span class="cgt">'+CGEMO[d.kind]+' '+
    cgEsc(cgL('t_'+d.kind))+'</span><span class="cgp"></span></div><div class="cgx">'+X.html(d)+'</div></div>';
  const old=CG.firstChild;if(fresh||!old||!old.classList.contains(d.kind))CG.replaceChildren(t.firstChild);
  else{const keep=[...old.querySelectorAll('.cgconf')];keep.forEach(e=>e.remove());cgMorph(old,t.firstChild);keep.forEach(e=>old.append(e))}
  if(X.after)X.after(d,fresh);
  if(done&&oldPhase&&oldPhase!==d.phase&&(d.phase==='land'||(X.win&&X.win(d)))){const b=CG.firstChild;b.classList.add('win');if(d.phase==='done')cgConfetti(b)}
  CG.classList.add('on');cgTick()}
(function cgFrame(){if(CGS&&CGX[CGS.kind]&&CGX[CGS.kind].frame&&CG.firstChild)CGX[CGS.kind].frame(CGS);requestAnimationFrame(cgFrame)})();
"""
