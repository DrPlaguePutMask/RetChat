"""The pinned message on the OBS page – the browser twin of pin_view.py (same three looks, same sizes).

"theme": the page's own message row (addMsg), as wide as the chat; a picture under it carries the glow and one over it
the bold outline, both drawn along the row's real shape (msPath).  "banner" and "note" only take the row's words."""

PIN_CSS = r"""
#pin{display:none;position:relative;z-index:3;flex:none;box-sizing:border-box;padding:0 12px}
#pin.on{display:block;background:var(--bg);border-radius:10px 10px 0 0}
#pin.on+#chat{border-top-left-radius:0;border-top-right-radius:0}
#chat+#pin.on{border-radius:0 0 10px 10px}
body.barsonly #pin{display:none}
.pinc{display:flow-root;position:relative;font-size:var(--size);--pe:cubic-bezier(.2,1.5,.45,1)}
.pinc.in-drop{animation:pindrop .45s var(--pe) both}.pinc.in-slide{animation:pinslide .45s cubic-bezier(.2,.8,.2,1) both}
.pinc.in-pop{animation:pinpop .45s var(--pe) both}.pinc.in-fade{animation:pinfade .45s ease both}
.pinc.out{animation:pinfade .3s ease reverse both}
@keyframes pinfade{from{opacity:0}to{opacity:1}}
@keyframes pindrop{from{opacity:0;transform:translateY(-46px)}60%{opacity:1}to{opacity:1;transform:none}}
#chat+#pin .pinc.in-drop{animation-name:pinrise}
@keyframes pinrise{from{opacity:0;transform:translateY(46px)}60%{opacity:1}to{opacity:1;transform:none}}
@keyframes pinslide{from{opacity:0;transform:translateX(var(--pinx,90px))}to{opacity:1;transform:none}}
@keyframes pinpop{from{opacity:0;transform:scale(.7)}60%{opacity:1}to{opacity:1;transform:none}}
.pinc>svg.pnl{position:absolute;left:0;top:0;width:100%;height:100%;overflow:visible;pointer-events:none}
.pinc>svg.pno{z-index:6}
.pnl .g{opacity:.5556}
.pinc.new .pnl .g{animation:pinpulse .8s ease-in-out 3}
@keyframes pinpulse{50%{opacity:1}}
.pnbar{position:absolute;z-index:6;height:4px;border-radius:2px;background:color-mix(in srgb,var(--pa) 25%,transparent);overflow:hidden}
.pnbar i{position:absolute;top:0;bottom:0;inset-inline-start:0;border-radius:2px;background:var(--pa)}
.pntag{position:absolute;z-index:7;height:20px;border-radius:10px;background:var(--pa);color:var(--pi);display:flex;align-items:center;
  gap:4px;padding:0 10px 1px 6px;box-sizing:border-box;font:700 11px 'Segoe UI',sans-serif;white-space:nowrap}
.pntag[dir=rtl]{padding:0 6px 1px 10px}
.pntag .c{opacity:.75;margin-inline-start:2px}
.pni{width:14px;height:14px;flex:none;transform:rotate(35deg);fill:currentColor}
[dir=rtl]>.pni{transform:rotate(-35deg)}
/* the theme's own box, bolder */
.pinc.theme{padding:12px 0 10px}.pinc.theme.above{padding-top:30px}
#pin .row{animation:none;margin:0;max-width:none;align-self:stretch;position:relative}
#pin .msg{flex:1}
#pin .noav .avatar{display:none}
#pin .timed .msg .box{padding-bottom:calc(var(--shpy,6px) + 9px)!important}
body.bubbles #pin .above .msg .head{max-width:100%}
/* banner and note */
.pnl2{display:flex;align-items:center;gap:6px;font:700 11px 'Segoe UI',sans-serif;height:18px;white-space:nowrap}
.pnl2 .w{overflow:hidden;text-overflow:ellipsis;min-width:0}.pnl2 .c{margin-inline-start:auto;padding-inline-start:12px}
.pnl2 .pni{width:16px;height:16px}
.pntxt{line-height:1.45;overflow-wrap:anywhere;margin-top:3px}
.pntxt img{height:1.45em;vertical-align:middle;margin:0 2px}.pntxt img.emote{height:1.9em}
.pntxt .pnh{font-size:calc(var(--ns,.8)*1em)}.pntxt .pnn{font-weight:700}.pntxt .pns{opacity:.6}
.pnb{position:relative;margin:12px 0 10px;border-radius:8px;overflow:hidden;color:var(--pt);padding:8px 12px 15px 18px;
  background:linear-gradient(90deg,var(--pb1),var(--pb2))}
.pnb[dir=rtl]{padding:8px 18px 15px 12px;background:linear-gradient(270deg,var(--pb1),var(--pb2))}
.pnb::before{content:"";position:absolute;inset-block:0;inset-inline-start:0;width:6px;background:var(--pa)}
.pnb .pnl2{color:var(--pl)}
.pnb .pnbar{left:0;right:0;bottom:0;border-radius:0}.pnb .pnbar i{border-radius:0}
.pnn1{position:relative;margin:20px 8px 16px;transform:rotate(-1.2deg);color:var(--pp);text-shadow:none;
  filter:drop-shadow(1px 4px 4px rgba(0,0,0,.42))}
.pnn1[dir=rtl]{transform:rotate(1.2deg)}
.pnp{position:relative;padding:11px 18px 24px;background:linear-gradient(180deg,var(--pw1),var(--pw2));
  clip-path:polygon(0 0,100% 0,100% calc(100% - 20px),calc(100% - 20px) 100%,0 100%)}
[dir=rtl]>.pnp{clip-path:polygon(0 0,100% 0,100% 100%,20px 100%,0 calc(100% - 20px))}
.pnp::after{content:"";position:absolute;bottom:0;inset-inline-end:0;width:20px;height:20px;background:var(--pf);clip-path:polygon(0 0,100% 0,0 100%)}
[dir=rtl]>.pnp::after{clip-path:polygon(0 0,100% 0,100% 100%)}
.pnp .pnl2,.pnp .pnn{color:var(--pn)!important}.pnp .pnl2{font-size:12px}
.pnp .plat,.pnp .badge,.pnp .bd{display:none}
.pnp .pnbar{bottom:7px;inset-inline-start:18px;inset-inline-end:30px;background:color-mix(in srgb,var(--pn) 18%,transparent)}
.pnp .pnbar i{background:var(--pn);opacity:.75}
.pnpin{position:absolute;z-index:6;left:50%;top:8px;width:20px;height:20px;margin-left:-10px;border-radius:50%;
  background:radial-gradient(circle at 38% 20%,rgba(255,255,255,.6) 0 2.4px,transparent 3px),
  radial-gradient(circle at 35% 35%,color-mix(in srgb,var(--pa) 60%,#fff),var(--pa) 50%,color-mix(in srgb,var(--pa) 60%,#000));box-shadow:4px 5px 4px rgba(0,0,0,.3)}
"""

PIN_SVG = ('<svg class="pni" viewBox="-10 -10 20 20"><rect x="-5" y="-10" width="10" height="3.4" rx="1.4"/>'
           '<path d="M-3-7H3L3.9-1H-3.9Z"/><rect x="-6.4" y="-1.4" width="12.8" height="3" rx="1.4"/><path d="M-1 1.4H1L0 10Z"/></svg>')

PIN_JS = r"""
let PIN=null,PINKEY='';const pinEl=document.createElement('div');pinEl.id='pin';chat.before(pinEl);
const PINRO=new ResizeObserver(()=>pinFit());
const pnE=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
function pnClock(s){const n=Math.ceil(s),z=v=>String(v).padStart(2,'0');return n>=3600?`${Math.floor(n/3600)}:${z(Math.floor(n%3600/60))}:${z(n%60)}`:`${Math.floor(n/60)}:${z(n%60)}`}
function setPin(p){                                   // p: {msg, words, by, secs, left, key} – empty = nothing is pinned
  if(!p||!p.msg){if(!PIN)return;PIN=null;PINKEY='';const c=pinEl.firstChild;if(c){c.className=c.className.replace(/\bin-\w+/,'')+' out';
      setTimeout(()=>{if(!PIN){PINRO.disconnect();pinEl.innerHTML='';pinEl.className=''}},300)}return}
  if(p.left!=null)p.end=performance.now()+p.left*1000;
  const fresh=p.key!==PINKEY;PIN=p;PINKEY=p.key;pinDraw(fresh)}
function pinLeft(){return PIN&&PIN.secs?Math.max(0,(PIN.end-performance.now())/1000):null}
function pinDraw(fresh){
  const C=cfg.pin;if(!C||!PIN||!showChat||RAINONLY||VIEWERS)return;
  const m=PIN.msg,rtl=!!m.rtl,card=pnE('div','pinc '+C.style+(fresh&&C.anim!=='none'?' in-'+C.anim:'')+(fresh?' new':''));
  PINRO.disconnect();pinEl.innerHTML='';pinEl.className='on';
  if(C.place==='bottom')chat.after(pinEl);else chat.before(pinEl);
  for(const [k,v] of Object.entries(C.vars||{}))card.style.setProperty(k,v);
  card.style.setProperty('--size',(C.size*1.333).toFixed(1)+'px');card.style.setProperty('--pinx',rtl?'-90px':'90px');
  const timed=C.time&&PIN.secs>0,by=C.who&&PIN.by,words=by?PIN.words:PIN.word0;
  if(timed)card.classList.add('timed');if(!C.avatar)card.classList.add('noav');
  card.innerHTML='<svg class="pnl pnu"></svg>';pinEl.append(card);
  const bar=()=>{const b=pnE('div','pnbar');b.dir=rtl?'rtl':'ltr';b.append(pnE('i'));return b};
  const row=addMsg(m,card);
  if(C.style==='theme'){
    const o=document.createElementNS('http://www.w3.org/2000/svg','svg');o.setAttribute('class','pnl pno');card.append(o);
    if(timed)card.append(bar());
    const t=pnE('div','pntag');t.dir=rtl?'rtl':'ltr';t.innerHTML=__PINSVG__;t.append(pnE('bdi','w',words));if(timed)t.append(pnE('span','c',''));card.append(t);
    const d=row.querySelector('.msg');PINRO.observe(d);for(const e of d.querySelectorAll('.head,.box'))PINRO.observe(e);
  }else{
    row.remove();
    const line=pnE('div','pnl2'),txt=pnE('div','pntxt'),note=C.style==='note';
    if(!note)line.innerHTML=__PINSVG__;line.dir=rtl?'rtl':'ltr';line.append(pnE('bdi','w',words));if(timed)line.append(pnE('span','c',''));
    const h=pnE('span','pnh'),n=row.querySelector('.name'),b=row.querySelector('.body'),r=row.querySelector('.reply');
    n.className='pnn';b.className='pnbody';for(const e of [...row.querySelector('.head').childNodes])if(!(e.classList&&(e.classList.contains('time')||e.classList.contains('sptint'))))h.append(e);
    txt.dir=rtl?'rtl':'ltr';if(tdir(m)!==txt.dir)txt.style.textAlign=tdir(m)==='rtl'?'right':'left';
    if(r)txt.append(r);txt.append(h,pnE('span','pns',': '),b);
    let box;if(note){box=pnE('div','pnn1');const p=pnE('div','pnp');p.append(line,txt);if(timed)p.append(bar());box.append(p);card.append(box,pnE('div','pnpin'))}
    else{box=pnE('div','pnb');box.append(line,txt);if(timed)box.append(bar());card.append(box)}
    box.dir=rtl?'rtl':'ltr';PINRO.observe(box)}
  pinTick();pinFit()}
const pnOff=(e,top)=>{let x=0,y=0;for(;e&&e!==top;e=e.offsetParent){x+=e.offsetLeft+(e.offsetParent&&e.offsetParent!==top?e.offsetParent.clientLeft:0);y+=e.offsetTop+(e.offsetParent&&e.offsetParent!==top?e.offsetParent.clientTop:0)}return [x,y]};
function pinFit(){                                    // glow, outline, time line and tag along the real shape
  const card=pinEl.firstChild,C=cfg.pin;if(!card||!PIN||!C)return;
  const u=card.querySelector('.pnu'),glow=(paths,k)=>{const s=C.glow/100*1.8*k;
    return s>0?'<g class="g" fill="none" stroke="'+C.vars['--pa']+'" stroke-linejoin="round" stroke-linecap="round">'+[[16,.05],[11,.09],[7,.15],[4,.28]].map(([w,a])=>
      `<g opacity="${Math.min(1,a*s).toFixed(3)}" stroke-width="${w}">${paths}</g>`).join('')+'</g>':''};
  if(C.style!=='theme'){const b=card.querySelector('.pnb,.pnp'),n=b.classList.contains('pnp'),o=pnOff(b,card),[w,h]=[b.offsetWidth,b.offsetHeight];
    u.innerHTML=glow(`<path d="${msPath(b,w,h,o[0],o[1])}"${n?` transform="rotate(${PIN.msg.rtl?1.2:-1.2} ${o[0]+w/2} ${o[1]+h/2})"`:''}/>`,n?.55:.7);return}
  const d=card.querySelector('.msg'),head=d.querySelector('.head'),box=d.querySelector('.box'),B=document.body.classList,rtl=d.dir==='rtl';if(!head||!box)return;
  const gl=B.contains('glass')&&d.querySelector('.gl'),one=!!gl||B.contains('shfull')&&!B.contains('shbar')||B.contains('shfull');
  const wAll=d.offsetWidth,name=[...head.children].filter(e=>!e.classList.contains('sptint')&&!e.classList.contains('time')),
    used=one?Math.max(...name.map(e=>{const x=pnOff(e,card)[0]-pnOff(d,card)[0];return rtl?wAll-x:x+e.offsetWidth})):head.offsetWidth;
  const tag=card.querySelector('.pntag'),above=wAll-used<74;card.classList.toggle('above',above);
  const [dx,dy]=pnOff(d,card),[bx,by]=pnOff(box,card),[hx,hy]=pnOff(head,card),bw=box.offsetWidth,bh=box.offsetHeight,hw=head.offsetWidth,hh=head.offsetHeight;
  let paths;
  if(gl)paths=`<path d="${msPath(gl,gl.offsetWidth,gl.offsetHeight,...pnOff(gl,card))}"/>`;
  else if(one)paths=`<path d="${msPath(box,bw,bh,bx,by)}"/>`;
  else{                                               // tab + box as one outline: no line between them
    const j=by-.2;paths=`<clipPath id="pnh"><rect x="-99" y="-99" width="9999" height="${(99+j).toFixed(2)}"/></clipPath>`+
      `<clipPath id="pnx"><path clip-rule="evenodd" d="M-99-99H9999V9999H-99ZM${hx+1.3} ${by-20}H${hx+hw-1.3}V${by+12}H${hx+1.3}Z"/></clipPath>`+
      `<path clip-path="url(#pnh)" d="${msPath(head,hw,hh,hx,hy)}"/><path clip-path="url(#pnx)" d="${msPath(box,bw,bh,bx,by)}"/>`}
  u.innerHTML=glow(paths,1);
  card.querySelector('.pno').innerHTML=`<g fill="none" stroke="${C.vars['--pa']}" stroke-width="2.6">${paths}</g>`;
  const bar=card.querySelector('.pnbar'),ins=gl?16:10,bot=gl?dy+d.offsetHeight:by+bh;
  if(bar)bar.style.cssText=`left:${bx+ins}px;width:${bw-2*ins}px;top:${bot-9}px`;
  const gap=gl?12:one?8:4,room=above?wAll-2*gap:wAll-used-gap-6,w=tag.querySelector('.w'),c=tag.querySelector('.c');
  const tries=[[1,1],[2,1],[0,1],[2,0],[0,0]];
  for(const [a,t] of tries){w.textContent=a===1?w.dataset.f||(w.dataset.f=w.textContent):a===2?(C.who&&PIN.by||''):'';w.style.display=a&&w.textContent?'':'none';
    if(c)c.style.display=t?'':'none';if(tag.offsetWidth<=room)break}
  const y=above?dy-23:one?hy+(hh-20)/2+(gl?3:0):by-20-(hh>22?3:1);
  tag.style.top=y+'px';tag.style.left=(rtl?dx+gap:dx+wAll-tag.offsetWidth-gap)+'px'}
function pinTick(){const l=pinLeft();if(l===null||!pinEl.firstChild)return;if(l<=0){setPin(null);return}
  for(const c of pinEl.querySelectorAll('.c')){const t=pnClock(l);if(c.textContent!==t)c.textContent=t}
  for(const i of pinEl.querySelectorAll('.pnbar i'))i.style.width=(l/Math.max(1,PIN.secs)*100).toFixed(2)+'%'}
setInterval(pinTick,200);
""".replace("__PINSVG__", repr(PIN_SVG))


def install(page: str) -> str:
    """Put the pin into the finished page (after obs_fade: the pin has its own opacity)."""
    def once(old, new):
        nonlocal page
        assert page.count(old) == 1, old
        page = page.replace(old, new)
    once("</style></head>", PIN_CSS + "</style></head>")
    once("function connect(){const es", PIN_JS + "function connect(){const es")
    once("function addMsg(m){\n  if(m.id){", "function addMsg(m,to){\n  if(m.id&&!to){")
    once("  placeRow(row,m);\n  shWatch(d);", "  if(to){to.append(row);shWatch(d);glWatch(d);return row}\n  placeRow(row,m);\n  shWatch(d);")
    once("msAll();dnTone(c)}", "msAll();dnTone(c);pinDraw()}")
    once("  es.addEventListener('progress',", "  es.addEventListener('pin',e=>setPin(JSON.parse(e.data)));\n  es.addEventListener('progress',")
    return page
