"""Chat games on the OBS page: the game box, polls and raffles.  The bigger games are drawn by obs_play.py.

The app sends the game box as a ``chatgame`` event (the same dict as :meth:`games.Game.state`, plus ``lab``
with the words in the app's language).  ``{"kind": null}`` hides it.

* The normal page shows the box above the trigger bars (``?game=0`` hides it).
* ``?game=only`` is a page with just the box, for its own OBS Browser source.

Timers count down on the page itself, so the app sends only when something changes.
"""

from obs_play import PLAY_CSS, PLAY_JS

CHATGAME_CSS = r"""
#cgame{display:none;margin-bottom:8px;font-family:var(--font,'Segoe UI'),'Segoe UI',sans-serif}
#cgame.on{display:block}
body.gameonly{background:transparent!important} body.gameonly #wrap{display:none!important}
body.gameonly #cgame{position:fixed;left:10px;right:10px;top:10px;margin:0;font-size:1.15em}
.cg{--ac:#7c5cff;position:relative;border-radius:14px;padding:12px 14px 12px;background:rgba(18,20,30,.9);
  border:1.6px solid var(--ac);box-shadow:0 8px 26px rgba(0,0,0,.4);color:#e6e8ef;line-height:1.35;
  animation:cgin .45s cubic-bezier(.2,.8,.2,1) both}
.cg.raffle{--ac:#f5b942}
.cg.still{animation:none}
.cg.win{animation:cgglow .8s ease-in-out 3}
@keyframes cgin{from{opacity:0;transform:translateY(-10px) scale(.97)}to{opacity:1;transform:none}}
@keyframes cgglow{50%{box-shadow:0 0 22px 6px rgba(255,210,63,.6),0 8px 26px rgba(0,0,0,.4);border-color:#ffd23f}}
.cgh{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}
.cgt{font-weight:800;font-size:.85em;letter-spacing:.06em;color:var(--ac)}
.cgp{font-weight:700;font-size:.8em;padding:.15em .75em;border-radius:1em;background:rgba(255,255,255,.09);
  font-variant-numeric:tabular-nums;white-space:nowrap}
.cgp.hot{background:rgba(239,68,68,.3);color:#ffb4b4}
.cgq{font-weight:800;font-size:1.08em;color:#fff;margin-bottom:8px;overflow-wrap:anywhere}
.cgo{position:relative;height:2em;border-radius:8px;background:rgba(255,255,255,.07);margin-top:6px;overflow:hidden}
.cgo i{position:absolute;inset-block:0;inset-inline-start:0;width:0;border-radius:8px;background:var(--oc);opacity:.6;
  transition:width .5s cubic-bezier(.2,.8,.2,1)}
.cg.done .cgo:not(.w) i{opacity:.28}
.cgo.w{box-shadow:inset 0 0 0 1.6px #ffd23f} .cgo.w i{background:#ffd23f;opacity:.55}
.cgo span{position:absolute;inset:0;display:flex;align-items:center;justify-content:space-between;gap:8px;
  padding:0 .7em;font-weight:700;font-size:.92em;color:#fff;text-shadow:0 1px 2px rgba(0,0,0,.7)}
.cgo b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.cgo em{font-style:normal;color:#d6d9e6;font-variant-numeric:tabular-nums;flex:none}
.cgf{margin-top:8px;font-size:.82em;color:#aab0c3}
.cgbig{text-align:center;font-weight:800;font-size:1.35em;color:#f5b942;overflow-wrap:anywhere}
.cgmid{text-align:center;font-weight:700;color:#fff;margin-top:4px}
.cgrec{text-align:center;font-size:.8em;color:#aab0c3;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cgspin{margin:4px 10% 6px;padding:.45em;border-radius:10px;border:1.4px solid #f5b942;background:rgba(245,185,66,.16);
  text-align:center;font-weight:800;font-size:1.35em;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cgwl{text-align:center;font-weight:800;color:#ffd23f;font-size:.9em}
.cgw{display:flex;align-items:center;justify-content:center;gap:.45em;font-weight:800;font-size:1.45em;color:#fff;
  margin:.2em 0;animation:cgpop .6s cubic-bezier(.2,1.6,.4,1) both}
.cgw img{height:1em} .cgw b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
@keyframes cgpop{from{transform:scale(.4);opacity:0}to{transform:none;opacity:1}}
.cgc{text-align:center;font-size:.85em;color:#e6e8ef;margin-top:3px;overflow-wrap:anywhere}
.cgconf{position:absolute;top:30%;width:7px;height:11px;border-radius:2px;pointer-events:none;animation:cgconf 1.6s ease-out forwards}
@keyframes cgconf{to{transform:translate(var(--dx),var(--dy)) rotate(var(--r));opacity:0}}
/* "Follow the chat theme" (game_look.py): the theme's event card shape, colours, texture and font, its bar colours */
body.gth .cg{--ac:var(--gac);background:var(--gbg);border:var(--gbw) solid var(--gbd);border-radius:var(--grad);color:var(--gtx);
  font-family:var(--gfont);isolation:isolate}
body.gth .cg.raffle{--ac:var(--gac2)}
body.gth .cg::before{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;border-radius:inherit;background:var(--gtex,none);opacity:var(--gtexo,.35)}
body.gth .cg::after{content:"";position:absolute;left:var(--grad);right:var(--grad);top:0;height:3px;background:var(--ac);pointer-events:none}
body.gth .cgq,body.gth .cgmid,body.gth .cgspin,body.gth .cgw,body.gth .cgc{color:var(--gtx)}
body.gth .cgo span{color:var(--gtx);text-shadow:none}
body.gth .cgo em{color:var(--gtx)}
body.gth .cgf,body.gth .cgrec{color:var(--gmu)}
body.gth .cgbig{color:var(--ac)}
body.gth .cgwl{color:var(--gwin)}
body.gth .cgo.w{box-shadow:inset 0 0 0 1.6px var(--gwin)} body.gth .cgo.w i{background:var(--gwin)}
body.gth .cgspin{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 18%,transparent)}
body.gth .cg.win{animation:cggloww .8s ease-in-out 3}
@keyframes cggloww{50%{box-shadow:0 0 22px 6px color-mix(in srgb,var(--gwin) 60%,transparent),0 8px 26px rgba(0,0,0,.4);border-color:var(--gwin)}}
body.gth.cglight .cgo,body.gth.cglight .cgp{background:rgba(0,0,0,.08)}
body.gth.gcaps .cgt{text-transform:uppercase}
body.gc-square .cg{border-radius:0}
body.gc-cut .cg{border-radius:0;border:none;--gk:min(var(--grad,10px),1.1em);clip-path:polygon(var(--gk) 0,calc(100% - var(--gk)) 0,100% var(--gk),
  100% calc(100% - var(--gk)),calc(100% - var(--gk)) 100%,var(--gk) 100%,0 calc(100% - var(--gk)),0 var(--gk));
  box-shadow:inset 0 0 0 var(--gbw) var(--gbd)}
body.gc-ticket .cg{-webkit-mask:radial-gradient(circle at 0 50%,transparent 7px,#000 7.5px) left/51% 100% no-repeat,
  radial-gradient(circle at 100% 50%,transparent 7px,#000 7.5px) right/51% 100% no-repeat;
  mask:radial-gradient(circle at 0 50%,transparent 7px,#000 7.5px) left/51% 100% no-repeat,
  radial-gradient(circle at 100% 50%,transparent 7px,#000 7.5px) right/51% 100% no-repeat}
"""

CHATGAME_JS = r"""
const GAMEQ=Q.get('game');
const CG=document.createElement('div');CG.id='cgame';
if(GAMEQ==='only'){document.body.classList.add('gameonly');document.body.append(CG)}
else{const w=document.getElementById('wrap');w.insertBefore(CG,w.firstChild)}
let CGS=null,CGT0=0,CGSPIN0=0,CGLAST='';
const CGCOL0=['#7c5cff','#22c3ee','#22c55e','#f97316','#ec4899','#eab308'];
let CGCOL=CGCOL0;
function cgRestyle(){CGCOL=(cfg.game&&cfg.game.options&&cfg.game.options.length)?cfg.game.options:CGCOL0;   // the theme's colours
  document.body.classList.toggle('cglight',!!(cfg.game&&cfg.game.light));
  if(CGS){const d={...CGS,age:cgEl()};CGS=null;CGLAST='';chatGame(d)}}
function cgEsc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function cgNum(s){s=String(s);return CGS&&CGS.lab&&CGS.lab.fa?s.replace(/\d/g,d=>'۰۱۲۳۴۵۶۷۸۹'[d]):s}
function cgFmt(t){t=Math.max(0,Math.ceil(t));return Math.floor(t/60)+':'+String(t%60).padStart(2,'0')}
function cgL(k,o){let s=(CGS&&CGS.lab&&CGS.lab[k])||k;for(const n in o||{})s=s.replace('{'+n+'}',()=>o[n]);return s}
function cgEl(){return (performance.now()-CGT0)/1000}
function cgStatus(){const d=CGS,el=cgEl(),own=CGX[d.kind]?cgPill(d):null;if(own!=null)return own;
  if(d.phase==='open')return d.left!=null?cgFmt(d.left-el):cgL('open');
  if(d.phase==='closing')return cgL('result_in',{s:Math.max(0,Math.ceil((d.result_in||0)-el))});
  if(d.phase==='spin')return cgL('drawing');return cgL('ended')}
function cgConfetti(box){for(let i=0;i<26;i++){const c=document.createElement('i');c.className='cgconf';
  c.style.left=(20+Math.random()*60)+'%';c.style.background=CGCOL[i%CGCOL.length];
  c.style.setProperty('--dx',(Math.random()*240-120)+'px');c.style.setProperty('--dy',(Math.random()*-120-20)+'px');
  c.style.setProperty('--r',(Math.random()*720-360)+'deg');c.style.animationDelay=(Math.random()*.2)+'s';
  box.append(c);setTimeout(()=>c.remove(),2000)}}
function chatGame(d){
  if(GAMEQ==='0'||!d||!d.kind){CGS=null;CG.classList.remove('on');CG.innerHTML='';CGLAST='';return}
  const fresh=!CGS||CGS.kind!==d.kind;const wasDone=CGS&&(CGS.phase==='done');
  const op=CGS&&CGS.kind===d.kind?CGS.phase:'',age=(d.age||0)*1000;      // age: this page opened later than the game
  if(d.phase==='spin'&&!(CGS&&CGS.phase==='spin'))CGSPIN0=performance.now()-age;
  CGS=d;CGT0=performance.now()-age;
  if(CGX[d.kind]){CGLAST='';return cgPlay(d,fresh,op)}
  const fa=d.lab&&d.lab.fa, dir=fa?'rtl':'ltr', raf=d.kind==='raffle', done=d.phase==='done';
  let h='<div class="cgh"><span class="cgt">'+(raf?'🎁 '+cgEsc(cgL('raffle')):'📊 '+cgEsc(cgL('poll')))+
    '</span><span class="cgp"></span></div>';
  if(!raf){
    if(d.question)h+='<div class="cgq" dir="auto">'+cgEsc(d.question)+'</div>';
    (d.options||[]).forEach((o,i)=>{const pct=d.total?o.n/d.total*100:0;
      h+='<div class="cgo'+(o.win?' w':'')+'" style="--oc:'+CGCOL[i%6]+'"><i style="width:'+(o.n?Math.max(3,pct):0)+'%"></i><span><b>'+
        (o.win?'🏆 ':'')+cgNum(i+1)+'&nbsp;&nbsp;'+cgU(o.text)+'</b><em>'+cgNum(o.pct+'%  ·  '+o.n)+'</em></span></div>'});
    let f;const n=(d.options||[]).length;
    if(done){f=d.total?cgL('votes',{n:d.total}):cgL('no_votes');if(d.tie)f+='  ·  '+cgL('tie')}
    else f=cgL('type_nums',{nums:Array.from({length:n},(_,i)=>i+1).join(', ')})+'  ·  '+cgL('votes',{n:d.total});
    h+='<div class="cgf">'+cgEsc(cgNum(f))+'</div>';
  }else if(d.phase==='open'||d.phase==='closing'){
    h+='<div class="cgbig" dir="auto">'+cgEsc(cgL('type_word',{word:'\u200e'+d.word+'\u200e'}))+'</div>';
    let m=cgL('entered',{n:d.entries});if(d.luck)m+='  ·  '+cgL('luck');
    h+='<div class="cgmid">'+cgEsc(cgNum(m))+'</div>';
    if((d.recent||[]).length)h+='<div class="cgrec">'+d.recent.map(r=>cgEsc(r.user)).join('&nbsp;&nbsp; ')+'</div>';
  }else if(d.phase==='spin'){
    h+='<div class="cgspin">…</div><div class="cgrec">'+cgEsc(cgNum(cgL('entered',{n:d.entries})))+'</div>';
  }else if(d.winner){
    h+='<div class="cgwl">🏆 '+cgEsc(cgL('winner'))+'</div><div class="cgw"><img src="/logo/'+cgEsc(d.winner.platform)+
      '.png" onerror="this.remove()"><b>'+cgEsc(d.winner.user)+'</b></div>';
    if((d.claim||[]).length)h+=d.claim.slice(-2).map(c=>'<div class="cgc" dir="auto">💬 '+cgEsc(c)+'</div>').join('');
    else if(d.claim_left!=null)h+='<div class="cgc cgcl"></div>';
  }else h+='<div class="cgbig" style="color:#aab0c3">'+cgEsc(cgL('no_one'))+'</div>';
  const key=d.kind+d.phase+(d.winner&&d.winner.user||d.winner)+(d.draws||'');
  const box='<div class="cg '+d.kind+(done?' done':'')+(fresh?'':' still')+'" dir="'+dir+'">'+h+'</div>';
  if(fresh||key!==CGLAST){CG.innerHTML=box}
  else{const old=CG.firstChild,tmp=document.createElement('div');tmp.innerHTML=box;   // keep bars gliding
    const nb=tmp.firstChild;const ob=[...old.querySelectorAll('.cgo i')],nn=[...nb.querySelectorAll('.cgo i')];
    if(ob.length===nn.length&&!raf){nn.forEach((x,i)=>{ob[i].style.width=x.style.width;ob[i].parentNode.className=x.parentNode.className;
      ob[i].nextSibling.innerHTML=x.nextSibling.innerHTML});old.querySelector('.cgf').innerHTML=nb.querySelector('.cgf').innerHTML;
      old.className=nb.className}
    else CG.innerHTML=box}
  if(done&&!wasDone&&key!==CGLAST&&(d.winner!=null)){const b=CG.firstChild;b.classList.add('win');cgConfetti(b)}
  CGLAST=key;CG.classList.add('on');cgTick()}
function cgTick(){if(!CGS)return;if(CGX[CGS.kind]&&CGX[CGS.kind].tick)CGX[CGS.kind].tick(CGS);const p=CG.querySelector('.cgp');if(p){p.textContent=cgNum(cgStatus());
    p.classList.toggle('hot',CGS.phase==='open'&&CGS.left!=null&&CGS.left-cgEl()<=10)}
  const cl=CG.querySelector('.cgcl');if(cl){const t=(CGS.claim_left||0)-cgEl();
    cl.textContent=cgNum(t>0?cgL('say',{t:cgFmt(t)}):cgL('waiting'))}}
setInterval(cgTick,250);
(function cgSpin(){if(CGS&&CGS.phase==='spin'){const s=CG.querySelector('.cgspin');const names=CGS.spin&&CGS.spin.length?CGS.spin:['…'];
    const t=Math.min(1,(performance.now()-CGSPIN0)/4000);if(s)s.textContent=names[Math.floor(34*(1-Math.pow(1-t,3)))%names.length]}   // 34 = games.SPIN_STEPS: stops on the winner
  requestAnimationFrame(cgSpin)})();
if(typeof cfg!=='undefined'&&cfg)cgRestyle();
"""
CHATGAME_CSS += PLAY_CSS
CHATGAME_JS = CHATGAME_JS.replace("function cgEsc(", PLAY_JS + "\nfunction cgEsc(", 1)      # before its first use
