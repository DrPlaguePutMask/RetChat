"""OBS page: the trigger bars' theme animations (bar_fx.py) – a small one on each step forward, a big one when a bar
fills up.  The recipes come from the app in cfg.bars.fx (already chosen for the theme / pack), so both sides match."""

BARFX_CSS = r"""
.bfx{position:absolute;inset:0;pointer-events:none;z-index:3}
.bfx .bclip{position:absolute;inset:0;overflow:hidden;clip-path:var(--bclip,none);border-radius:var(--brad,0)}
.bfx i{position:absolute;left:0;top:0;display:block;font-style:normal;will-change:transform,opacity}
.bar.bfxdim .label,.bar.bfxdim .flab{opacity:.2;transition:opacity .15s}
"""

BARFX_JS = r"""
// trigger bar animations in the theme's style (bar_fx.py)
const BFX_SHAPE={star:'polygon(50% 0,61% 35%,98% 35%,68% 57%,79% 91%,50% 70%,21% 91%,32% 57%,2% 35%,39% 35%)',
  sparkle:'polygon(50% 0,58% 42%,100% 50%,58% 58%,50% 100%,42% 58%,0 50%,42% 42%)',
  shard:'polygon(50% 0,80% 100%,20% 80%)',hex:'polygon(25% 3%,75% 3%,100% 50%,75% 97%,25% 97%,0 50%)'};
const BFX_GLYPHS='01ｱｲｳｴｵｶｷｸ#$%&';
function bfxCol(tok,ctx,i){if(tok==='palette')return ctx.pal[i%ctx.pal.length];if(tok==='rainbow')return `hsl(${(i*47)%360},90%,72%)`;
  if(tok&&tok[0]==='$')return ctx[tok.slice(1)]||'#fff';return tok||'#fff'}
function barFx(el,which){const B=cfg.bars;if(!B||cfg.bars_follow_theme===false||!B.fx)return;const steps=B.fx[which]||[];if(!steps.length)return;
  if(which==='progress'&&el._bfxBig&&performance.now()<el._bfxBig)return;           // don't cut the big one short
  if(which==='complete')el._bfxBig=performance.now()+2000;
  const i=[...bars.children].indexOf(el),pe=el._pal||B.palette[Math.max(0,i)%B.palette.length]||[];
  const ctx={f1:pe[0],f2:pe[1],lab:pe[2],ink:pe[4]||'#fff',glow:(B.vars||{})['--bglowc']||'#fff',border:B.border||'#fff',
    pal:B.palette.map(x=>x[0])};
  const dur=which==='complete'?2000:700,W=el.clientWidth,H=el.clientHeight,frac=Math.min(1,(parseFloat(el.style.getPropertyValue('--fp'))||0)/100);
  const ex=Math.max(H*.6,W*frac);
  let lay=el.querySelector('.bfx');if(!lay){lay=document.createElement('div');lay.className='bfx';lay.innerHTML='<div class="bclip"></div>';el.append(lay)}
  const clip=lay.firstChild;
  steps.forEach((st,si)=>setTimeout(()=>bfxStep(el,lay,clip,st,si,ctx,dur,W,H,ex,which),(st.start||0)*dur))}
function bfxI(par,css,ms){const d=document.createElement('i');d.style.cssText=css;par.append(d);setTimeout(()=>d.remove(),ms);return d}
function bfxStep(el,lay,clip,st,si,ctx,dur,W,H,ex,which){const R=(a,b)=>a+Math.random()*(b-a),k=st.t;
  if(k==='flash'){const d=bfxI(clip,`inset:0;width:100%;height:100%;background:${bfxCol(st.color,ctx)}`,dur*.5);
    d.animate([{opacity:st.a??.4},{opacity:0}],{duration:dur*.45,easing:'ease-in',fill:'forwards'})}
  else if(k==='sweep'){const bw=W*(st.w||.22),d=bfxI(clip,`top:0;height:100%;width:${bw*2}px;opacity:${st.a??.55};`+
      `background:linear-gradient(90deg,transparent,${bfxCol(st.color,ctx,si*3)},transparent)`,dur*.6);
    d.animate([{transform:`translateX(${-bw*2}px)`},{transform:`translateX(${W}px)`}],{duration:dur*.55,fill:'forwards'})}
  else if(k==='edge'){const c=bfxCol(st.color,ctx),d=bfxI(clip,`top:0;height:100%;left:${ex-2}px;width:3px;background:${c};box-shadow:0 0 8px 3px ${c}`,dur*.65);
    d.animate([{opacity:.9},{opacity:0}],{duration:dur*.6,fill:'forwards'})}
  else if(k==='scan'){for(let j=0;j<(st.n||3);j++){const d=bfxI(clip,`left:0;width:100%;height:2px;background:${bfxCol(st.color,ctx)};opacity:0`,dur);
      d.animate([{transform:`translateY(${st.up?H:0}px)`,opacity:.7},{transform:`translateY(${st.up?0:H}px)`,opacity:0}],
        {duration:dur*.5,delay:j*dur*.075,fill:'forwards'})}}
  else if(k==='bolt'){const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('width',W);svg.setAttribute('height',H);
    svg.style.cssText='position:absolute;left:0;top:0;overflow:visible';lay.append(svg);const c=bfxCol(st.color,ctx);let n=0;
    const tick=()=>{if(n++>dur*.55/70){svg.remove();return}let x=0,pts=[[0,H/2]];while(x<ex){x+=R(6,14);pts.push([Math.min(x,ex),H/2+R(-H*.4,H*.4)])}
      svg.innerHTML=n%3===2?'':[[5,.25],[1.6,1]].map(([w,a])=>`<polyline points="${pts.map(p=>p.join(',')).join(' ')}" fill="none" stroke="${c}" stroke-width="${w}" stroke-opacity="${a}" stroke-linecap="round" stroke-linejoin="round"/>`).join('');
      setTimeout(tick,70)};tick()}
  else if(k==='glitch'){let n=0;const tick=()=>{for(const s of clip.querySelectorAll('.gl'))s.remove();if(n++>dur*.5/50)return;
      for(let j=0;j<5;j++){const d=bfxI(clip,`top:${R(0,H-3)}px;left:${R(-20,W*.6)}px;width:${R(20,W*.5)}px;height:${R(1.5,4)}px;`+
        `background:${j%2?'#00ffff':'#ff00aa'};opacity:.55`,60);d.className='gl'}setTimeout(tick,50)};tick()}
  else if(k==='flicker'){let n=0;const d=bfxI(clip,'inset:0;width:100%;height:100%;background:#000;opacity:0',dur*.65);
    const tick=()=>{if(n++>dur*.6/40){d.style.opacity=0;return}d.style.opacity=Math.random()<.45?.6:0;setTimeout(tick,40)};tick()}
  else if(k==='beacon'){const c=bfxCol(st.color,ctx),d=bfxI(lay,`left:${W-H*.55-H*.22}px;top:${H/2-H*.22}px;width:${H*.44}px;height:${H*.44}px;`+
      `border-radius:50%;background:${c};box-shadow:0 0 ${H*.3}px ${H*.15}px ${c};opacity:0`,dur*.75);
    let t=0;const tick=()=>{if(t>dur*.72){d.remove();return}const per=Math.max(60,220-t*.25);d.style.opacity=(t%per)<per/2?1:0;t+=30;setTimeout(tick,30)};tick()}
  else if(k==='slash'){const x0=W*.25,y0=H+3,x1=W*.75,y1=-3,len=Math.hypot(x1-x0,y1-y0),ang=Math.atan2(y1-y0,x1-x0)*180/Math.PI,c=bfxCol(st.color,ctx);
    const d=bfxI(lay,`left:${x0}px;top:${y0-1}px;width:${len}px;height:2px;background:${c};box-shadow:0 0 6px 2px ${c};transform-origin:0 50%`,dur*.55);
    d.animate([{transform:`rotate(${ang}deg) scaleX(0)`,opacity:1},{transform:`rotate(${ang}deg) scaleX(1)`,opacity:1,offset:.24},
      {transform:`rotate(${ang}deg) scaleX(1)`,opacity:0}],{duration:dur*.5,fill:'forwards'})}
  else if(k==='roll'){const s=H*.85,d=bfxI(lay,`width:${s}px;height:${s}px;font:${s*.85}px 'Segoe UI Emoji';line-height:${s}px;text-align:center;top:${(H-s)/2}px`,dur*.8);
    d.textContent=st.char||'⚽';d.animate([{transform:`translateX(${H*.5-s/2}px) rotate(0)`,opacity:1},
      {transform:`translateX(${W-H*.5-s/2}px) rotate(720deg)`,opacity:1,offset:.7},{transform:`translateX(${W-H*.5-s/2}px) rotate(720deg)`,opacity:0}],
      {duration:dur*.77,easing:'ease-out',fill:'forwards'})}
  else if(k==='drop'){const s=H*.9,x=W-H*.7-s/2,d=bfxI(lay,`width:${s}px;height:${s}px;font:${s*.85}px 'Segoe UI Emoji';line-height:${s}px;text-align:center;left:${x}px`,dur*.95);
    d.textContent=st.char||'📦';const yc=(H-s)/2;d.animate([{transform:`translateY(${-14-s}px)`,opacity:1},{transform:`translateY(${yc}px)`,offset:.25,easing:'ease-out'},
      {transform:`translateY(${yc-4}px)`,offset:.35},{transform:`translateY(${yc}px)`,offset:.45},{transform:`translateY(${yc}px)`,opacity:1,offset:.8},
      {transform:`translateY(${yc}px)`,opacity:0}],{duration:dur*.9,easing:'ease-in',fill:'forwards'})}
  else if(k==='text'){el.classList.add('bfxdim');setTimeout(()=>el.classList.remove('bfxdim'),dur*.7);
    const c=bfxCol(st.color,ctx),box=bfxI(lay,`inset:0;width:100%;height:100%;display:flex;align-items:center;justify-content:center;`+
      `font:800 ${Math.max(9,H*.8)}px ${(cfg.bars.font?`'${cfg.bars.font}',`:'')}var(--font);color:${c};text-shadow:1px 1px 0 rgba(0,0,0,.7);white-space:nowrap`,dur*.72);
    if(st.stagger){[...st.text].forEach((ch,j)=>{const sp=document.createElement('span');sp.textContent=ch;sp.style.display='inline-block';box.append(sp);
        sp.animate([{transform:'scale(0)'},{transform:'scale(1.25)',offset:.6},{transform:'scale(1)'}],{duration:dur*.125,delay:j*dur*.04,fill:'both'})})}
    else{box.textContent=st.text;box.animate([{transform:'scale(.2)'},{transform:'scale(1.15)',offset:.5},{transform:'scale(1)'}],{duration:dur*.2,fill:'both'})}
    box.animate([{opacity:1,offset:.75},{opacity:0}],{duration:dur*.7,fill:'forwards'})}
  else if(k==='scramble'){const L=el.querySelector('.label'),F=el.querySelector('.flab'),txt=L.textContent;let t=0;
    const tick=()=>{if(t>dur*.55){L.textContent=F.textContent=txt;return}const keep=Math.floor(txt.length*Math.max(0,(t/dur-.1)/.45));
      const s=[...txt].map((ch,j)=>j<keep||ch===' '?ch:BFX_GLYPHS[Math.floor(Math.random()*BFX_GLYPHS.length)]).join('');
      L.textContent=F.textContent=s;t+=33;setTimeout(tick,33)};tick()}
  else if(k==='shake'){el.animate([0,1,2,3,4,5,6,7,8].map(j=>({transform:`translateX(${Math.sin(j*1.4)*3*(1-j/8)}px)`})),{duration:dur*.3})}
  else if(k==='parts'){const life=dur*(which==='complete'?.8:.9);
    for(let j=0;j<st.n;j++){const delay=R(0,.25)*dur,sz=st.size;let x0,y0;
      if(st.frm==='edge'){x0=ex;y0=R(2,H-2)}else if(st.frm==='end'){x0=W-H*.4;y0=H/2}else if(st.frm==='top'){x0=R(0,ex);y0=0}
      else if(st.frm==='bottom'){x0=R(0,ex);y0=H}else if(st.frm==='above'){x0=R(0,W);y0=-12}else{x0=R(0,ex);y0=R(0,H)}
      const sp=st.speed*R(.6,1);let vx,vy;
      if(st.dir==='up'){vx=R(-15,15);vy=-sp}else if(st.dir==='down'){vx=R(-8,8);vy=sp}else if(st.dir!=='in'){const a=R(0,6.283);vx=Math.cos(a)*sp;vy=Math.sin(a)*sp*.7}
      const c=bfxCol(st.color,ctx,j),sh=st.shape;let css=`width:${sz}px;height:${sz}px;margin:${-sz/2}px 0 0 ${-sz/2}px;background:${c};`;
      if(sh==='dot'||sh==='puff')css+='border-radius:50%;'+(sh==='puff'?'filter:blur(1px);':'');
      else if(BFX_SHAPE[sh])css+=`clip-path:${BFX_SHAPE[sh]};`+(sh==='hex'?'opacity:.7;':'');
      else if(sh==='drop')css+='border-radius:50% 0 50% 50%;transform-origin:50% 50%;';
      else if(sh==='flame')css+=`border-radius:50% 0 50% 50%;background:linear-gradient(225deg,${c},#fffad2);`;
      else if(sh==='bubble')css+=`background:none;border:1px solid ${c};border-radius:50%;box-sizing:border-box;`;
      else if(sh==='petal')css+=`height:${sz/2}px;margin-top:${-sz/4}px;border-radius:50%;`;
      else if(sh==='streak')css+=`width:1.2px;margin-left:-.6px;border-radius:1px;`;
      else if(sh==='glyph'||sh==='char'){const ch=(st.chars||'01');css+=`background:none;color:${c};font:700 ${sz}px ${sh==='glyph'?'Consolas':"'Segoe UI Emoji'"};line-height:${sz}px;text-align:center;width:${sz*1.2}px;`}
      else if(sh==='image'){css+=cfg.bars.fximg?`background:url('${cfg.bars.fximg}') center/contain no-repeat;width:${sz*2}px;height:${sz*2}px;margin:${-sz}px 0 0 ${-sz}px;`:'border-radius:50% 50% 45% 55%;'}
      const d=bfxI(lay,css+'opacity:0',delay+life+50);if(sh==='glyph'||sh==='char')d.textContent=(st.chars||'01')[j%(st.chars||'01').length];
      const base=sh==='drop'?(st.dir==='up'?135:-45):sh==='flame'?-45:0,spin=['shard','square','petal'].includes(sh)?R(-200,200):0,r0=sh==='drop'||sh==='flame'||sh==='streak'?base:R(0,360);
      const kf=[];for(let q=0;q<=6;q++){const kk=q/6,ts=kk*life/1000;let x,y;
        if(st.dir==='in'){const e=Math.pow(kk,1.6);x=x0+(ex-x0)*e;y=y0+(H/2-y0)*e}else{x=x0+vx*ts;y=y0+vy*ts+.5*st.gravity*ts*ts}
        const scl=sh==='puff'?1+1.2*kk:1;kf.push({transform:`translate(${x}px,${y}px) rotate(${r0+spin*ts}deg) scale(${scl})`,
          opacity:(1-Math.pow(kk,1.5))*(sh==='puff'?.45:1)})}
      d.animate(kf,{duration:life,delay,fill:'both'})}}}
"""
