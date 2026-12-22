/* ===== Sector Rotation — simple view, sections 1–6 ===== */
const countBx=(rows,key='co')=>{const c={AG:0,AS:0,BG:0,BS:0};rows.forEach(o=>{if(o[key]&&c[o[key]]!=null)c[o[key]]++;});return c};
const rkRows=()=>curRows().filter(o=>o.rk!=null&&o.co);
const prevBoxOf=o=>o.kind==='sector'?o.prevBox:o.co;
const moveShort=o=>{const d=(o.was4??o.rk)-o.rk;return d===0?'<span class="mv0" title="Same rank as 4 weeks ago">–</span>':`<span class="${d>0?'mvu':'mvd'}" title="${d>0?'Up':'Down'} ${Math.abs(d)} places in 4 weeks (#${o.was4} → #${o.rk})">${d>0?'▲':'▼'}${Math.abs(d)}</span>`};
const moveTxt=o=>{const d=(o.was4??o.rk)-o.rk;return d===0?'<span class="mv0">same as 4 wk ago</span>':`<span class="${d>0?'mvu':'mvd'}">${d>0?'▲':'▼'}${Math.abs(d)} in 4 wk</span>`};
const boxStrip=(c,prev,total)=>`<div class="strip">${BORDER.filter(k=>c[k]).map(k=>`<i class="bseg-${k}" style="flex:${c[k]}" data-tip="${BOXES[k].w}: ${c[k]} of ${total}">${c[k]}</i>`).join('')}</div><div class="legend lg2x">${BORDER.map(k=>{const d=c[k]-(prev?prev[k]:c[k]);return`<span class="lg${c[k]===0?' zero':''}"><i class="dot bd-${k}"></i>${BOXES[k].w} <b>${c[k]}</b>${d?`<em class="${(BOXES[k].g?d>0:d<0)?'gd':'bd'}">${d>0?'▲':'▼'}${Math.abs(d)}</em>`:''}</span>`}).join('')}</div>`;

/* ---------- 1 Today in one minute ---------- */
function r1(){
 const H=holdings(),ids=Object.keys(H.by).map(Number).sort((a,b)=>H.by[b].share-H.by[a].share);
 const changed=ids.filter(i=>SEC[i].chg);
 const aheadNow=ids.filter(i=>BOXES[SEC[i].co].a).reduce((t,i)=>t+H.by[i].share,0),aheadPrev=ids.filter(i=>SEC[i].prevBox&&BOXES[SEC[i].prevBox].a).reduce((t,i)=>t+H.by[i].share,0);
 const rows=rkRows(),[u1,u2]=unit(),c=countBx(rows);const prev=S.show==='sectors'?countBx(rows,'prevBox'):null;
 const better=S.show==='sectors'?rows.filter(o=>o.chg&&BORDER.indexOf(o.co)!==BORDER.indexOf(o.prevBox)&&(BOXES[o.co].a+BOXES[o.co].g>BOXES[o.prevBox].a+BOXES[o.prevBox].g)).length:0;
 const worse=S.show==='sectors'?rows.filter(o=>o.chg).length-better:0;const maybe=rows.filter(o=>!o.chg&&Math.abs(o.lm)<0.3).length;
 const sq=rows.slice().sort((a,b)=>a.rk-b.rk);
 const head=S.show==='industries'?`${c.AG+c.AS} of ${rows.length} industries are ahead of the average.`:(better+worse)>=2?'Leadership is shifting.':better+worse===1?'One sector changed box.':'Leadership is steady.';
 const NP=matchMedia('(max-width:640px)').matches?5:6;const nShow=S.open.r1all?ids.length:NP;
 const chgCards=changed.map(i=>{const s=SEC[i];return`<div class="chg"><div class="chgh">${secBtn(s)}<b class="num">${shareTxt(H.by[i].share)}</b></div><div class="chgb"><span class="faint">was</span> ${bxPill(s.prevBox,1)} <span class="arr">→</span> ${bxPill(s.co,1)}</div><div class="cos sm">${H.by[i].list.slice(0,4).map(h=>`<span class="co ${PEER[h.peer][1]}">${esc(h.name)}</span>`).join('')}</div></div>`}).join('');
 const top3=sq.slice(0,3).map(o=>o.name),bot3=sq.slice(-3).reverse().map(o=>o.name);
 const climb=rows.slice().sort((a,b)=>((b.was4??b.rk)-b.rk)-((a.was4??a.rk)-a.rk))[0];const topSame=sq.slice(0,3).every(o=>Math.abs((o.was4??o.rk)-o.rk)<=2);
 return`<section class="card sec" id="s-r1">${secHead(1,'Today in one minute','What changed at the latest weekly close, for your shares and for the whole market.','Week to Tue 15 Dec · boxes at the weekly close')}
 <div class="two">
  <div class="col">
   <div class="eyeb"><i class="ey g"></i>For you this week <span class="faint ysub">${H.n-H.none.length} of your ${H.n} shares, in ${ids.length} sectors</span></div>
   <h3 class="hl">${changed.length?`${changed.length} of your ${ids.length} sectors changed box this week.`:`None of your ${ids.length} sectors changed box this week.`}</h3>
   <div class="ahead"><div class="ar2"><span>A week ago</span>${bar(aheadPrev,100,'gold')}<b>${Math.round(aheadPrev)}%</b></div><div class="ar2"><span>Now</span>${bar(aheadNow,100,'gold dk')}<b>${Math.round(aheadNow)}%</b></div><p class="faint sm">of your portfolio ${S.countBy==='value'?'value':'shares'} is in sectors ahead of the average sector over 6 months</p></div>
   ${chgCards}
   <div class="ylist" data-fit="${S.open.r1all?'':'1'}"><div class="yhead"><b>All your sectors now</b> <span class="faint">by share of your portfolio</span></div><div class="yrow yth" aria-hidden="true"><span>Sector</span><span>Share</span><span class="yst">Sector Rotation</span></div>${ids.map((i,ix)=>{const s=SEC[i],sh=H.by[i].share;return`<div class="yrow${ix>=nShow?' yx':''}"><span class="yn">${secBtn(s)}${s.chg?'<span class="tg tg-n">changed</span>':''}</span><span class="yv">${bar(sh,H.by[ids[0]].share,'gold')}<b>${shareTxt(sh)}</b></span><span class="yst">${bxPill(s.co,1)}</span></div>`}).join('')}</div>
   <div class="rowlinks"><button class="morebtn" type="button" data-more="r1all" data-fitmore="${ids.length}">${dch(S.open.r1all)}${S.open.r1all?'Show fewer':`Show all ${ids.length}`}</button><button class="lnk" type="button" data-goto="rot:2">See how each compares →</button><button class="lnk" type="button" data-alert="boxes">${IC.bell} Alert me when one changes box</button></div>
  </div>
  <div class="col">
   <div class="eyeb"><i class="ey"></i>The market this week${tipI('Each '+u1+' sits in one of four boxes, from its 6-month return and its last month against the average '+u1+'.')}</div>
   <h3 class="hl">${head}</h3>
   ${S.show==='sectors'?`<div class="moves"><span class="mvu">▲ ${better}</span> to a better box <span class="mvd">▼ ${worse}</span> to a weaker box <span class="mv0">◌ ${maybe}</span> may move next week${tipI('May move: last month is within 0.3 points of the average, so a small move would change its box.')}</div>`:''}
   ${S.show==='sectors'?twoWeek(rows,true):boxStrip(c,prev,rows.length)}
   <div class="rk"><div class="rkh"><b>This week's ranking</b><span class="faint">1 is the strongest; each square coloured by its box</span><button class="lnk" type="button" data-goto="rot:3:boxes">See the four boxes →</button></div>
   <div class="rksq">${sq.map(o=>`<button type="button" class="rq bq-${o.co}${o.kind==='sector'&&HELD.has(o.i)?' mine':''}" data-open="${o.kind}:${o.i}" data-tip="#${o.rk} ${esc(o.name)} · ${BOXES[o.co].w} · ${pc(o.s6)} over 6 months against the average">${o.rk}</button>`).join('')}</div>
   <div class="tb"><div><span class="faint">Top</span> ${listNames(top3)}</div><div><span class="faint">Bottom</span> ${listNames(bot3)}</div></div>${S.show==='sectors'?'<p class="faint sm">Underlined squares: sectors in your portfolio.</p>':''}</div>
   <div class="ins"><div class="in1 good"><b>Good sign</b> ${esc(climb.name)} made the biggest jump: ${moveTxt(climb)} (#${climb.was4} → #${climb.rk}).</div><div class="in1 ${topSame?'':'watch'}"><b>${topSame?'Insight':'Worth watching'}</b> ${topSame?`The leaders are steady: ${listNames(top3)} have held the top three places for 4 weeks or more.`:'The top three have changed in the last 4 weeks.'}</div>${(()=>{const mv=rows.filter(o=>!o.chg&&Math.abs(o.lm)<0.3);if(!mv.length)return'';const one=mv.length===1;return`<div class="in1 next"><b>Next week</b> ${mv.map(o=>`${esc(o.name)} (${BOXES[o.co].w})`).reduce((s,x,k,a)=>s+(k===0?'':k===a.length-1?' and ':', ')+x,'')} ${one?'is':'are'} within 0.3 points of the average over the last month, so a small move could change ${one?'its':'their'} box. <button type="button" class="lnk" data-goto="rot:4" data-gomay="1">See ${one?'it':'them'} →</button></div>`})()}</div>
  </div>
 </div>
 <div class="twopages"><div><b>Two pages, two time spans.</b> Sector Rotation reads 6 months and the last month against the average sector. Sector Pulse reads the last few weeks inside each sector. Strong on both pages is the clearest case; a sector turning up while still behind is early, and less proven.</div><div class="tpbtns"><button class="btn sm" type="button" data-page="pulse">Open Sector Pulse →</button><button class="btn sm ghost" type="button" data-guide="labels">What the labels mean</button></div></div>
 </section>`;
}

/* ---------- 2 How your sectors compare ---------- */
function r2(){
 const H=holdings(),ids=Object.keys(H.by).map(Number);
 const shareB={};ids.forEach(i=>shareB[SEC[i].co]=(shareB[SEC[i].co]||0)+H.by[i].share);const cB={};ids.forEach(i=>cB[SEC[i].co]=(cB[SEC[i].co]||0)+1);
 const bc={};ids.forEach(i=>{const t=bothOf(SEC[i])[0];bc[t]=(bc[t]||0)+1;});const bf=S.r2b||'all';
 let rows=ids.filter(i=>(S.r2f==='all'||SEC[i].co===S.r2f)&&(bf==='all'||bothOf(SEC[i])[0]===bf)).map(i=>SEC[i]);
 rows=doSort('r2',rows,{n:o=>o.name,rk:o=>o.rk,bx:o=>BORDER.indexOf(o.co)*100+o.rk,ps:o=>SORDER.indexOf(o.st),bt:o=>bothOf(o)[3],lm:o=>o.lm,sh:o=>H.by[o.i].share,nc:o=>H.by[o.i].list.length},(a,b)=>a.rk-b.rk);
 const n=S.open.r2all?rows.length:10;const big=Object.keys(shareB).sort((a,b)=>shareB[b]-shareB[a])[0];const maxSh=Math.max(...ids.map(i=>H.by[i].share));
 const tr=rows.slice(0,n).map(o=>{const b=H.by[o.i];const k='r2c'+o.i;const u=BUSUAL[o.co];
  return`<tr class="${S.open[k]?'open':''}${b.list.length>1?' xr':''}" data-xk="${b.list.length>1?k:''}"><td class="xc0">${b.list.length>1?`<button type="button" class="rx" data-more="${k}" aria-expanded="${!!S.open[k]}" aria-label="${S.open[k]?'Hide':'Show'} your ${b.list.length} shares in ${esc(o.name)}">${rch(S.open[k])}</button>`:''}</td><td><div class="c1">${secBtn(o)}</div></td><td class="c sl" data-l="Sector Rotation"><div class="c1">${bxPill(o.co,1)}</div><div class="sub2">${wkTxt(o)} · usually ${u}</div></td><td class="c num" data-l="Rank"><b class="rk2">#${o.rk}</b><div class="sub2">${((o.was4??o.rk)-o.rk)?moveShort(o)+' · 4 wks':'no change'}</div></td><td class="c" data-l="Sector Pulse">${stPill(o.st,1)}</td><td class="c" data-l="Both pages">${bothTag(o)}</td><td class="c sl" data-l="Against the average"><b class="num ${o.lm>=0?'up':'dn'}">${pc(o.lm)}</b><div class="sub2">6 mo ${pc(o.s6)}</div></td>${ytHold(b,maxSh)}</tr>${S.open[k]?sharesDetail(b,H,9,o):''}`}).join('');
 const word=S.who==='wl'?'watchlist':'portfolio',what=S.countBy==='value'?'value':'shares';
 return`<section class="card sec" id="s-r2">${secHead(2,'How your sectors compare','Every sector your shares sit in: its box and rank against the other sectors, and its Sector Pulse state.',`${byNote()}${ids.length} sectors hold ${H.n-H.none.length} of your ${H.n} shares${H.none.length?`; ${H.none.length} have no NSE sector`:''}.`,`${why('r2why')}<button class="btn sm" type="button" data-alert="boxes">${IC.bell} Alert me</button>`)}
 ${whyBody('r2why','A share in a leading sector has the wind behind it; a share in a lagging one is swimming against the current. This shows which of your shares have which.')}
 ${yoursHead()}
 <div class="ysum"><div class="ys1"><p class="ysl"><b>${Math.round(shareB[big]||0)}%</b> of your ${word} ${what} is in sectors that are <b>${BOXES[big]?BOXES[big].w.toLowerCase():''}</b>.</p>${stackBar(BORDER.map(k=>({v:shareB[k]||0,label:BOXES[k].w,cls:'bseg-'+k,dot:'bd-'+k})))}</div><div class="ys2">${peerBlock(H.src.filter(h=>h.sec!=null))}</div></div>
 <div class="tbar"><div class="chips">${chip('r2f','all','All',ids.length,S.r2f==='all')}${BORDER.filter(k=>cB[k]).map(k=>chip('r2f',k,BOXES[k].w,cB[k],S.r2f===k,`<i class="dot bd-${k}"></i>`)).join('')}<span class="chsep"></span><span class="chgrp"><span class="cl">Both pages</span>${['Strong on both','Mixed','Weak on both'].filter(t=>bc[t]).map(t=>chip('r2b',S.r2b===t?'all':t,t,bc[t],bf===t)).join('')}</span></div><span class="faint sm">${S.sort.r2?'Sorted by your choice':'Strongest rank first'} · select a heading to sort</span></div>
 <div class="tw"><table class="tbl yt t-r2"><colgroup><col class="cw-x"><col class="z-s"><col class="z-r"><col class="z-k"><col class="z-p"><col class="z-b"><col class="z-a"><col class="z-o"><col class="z-n"></colgroup><thead><tr class="grp"><th class="xc0"></th><th></th><th colspan="4" class="sl">This week on both pages</th><th class="sl">Return</th><th colspan="2" class="sl">Your ${ytWord()}</th></tr><tr><th scope="col" class="xc0"><span class="sr">Show shares</span></th>${sortTh('r2','n','Sector')}${sortTh('r2','bx','Sector Rotation','Its box over 6 months against the other sectors. Below it: weeks in this box and its usual stay.','c sl')}${sortTh('r2','rk','Rank','Its rank of '+SEC.length+' and its move in 4 weeks.','c num')}${sortTh('r2','ps','Sector Pulse','Its state on Sector Pulse this week.','c')}${sortTh('r2','bt','Both pages','The two pages read together.','c')}${sortTh('r2','lm','Vs average','Return against the average sector: last month, and over 6 months below it.','c sl')}${sortTh('r2','sh','Share','Share of your '+ytWord()+' in this sector, by '+(S.countBy==='value'?'value':'number of shares')+'.','c sl')}${sortTh('r2','nc','Your stocks','How many of your stocks are in it, and the biggest. Dot colour: Leader, In line or Laggard against its sub-industry peers.')}</tr></thead><tbody>${tr}</tbody></table></div>
 ${more('r2all',10,rows.length,`Show the other ${rows.length-10} sectors`)}
 </section>`;
}

/* ---------- 3 All sectors ---------- */
function r3(){
 const t=S.tab.r3,[u1,u2]=unit();
 const title={boxes:'The four boxes, in the order '+u2+' usually move',map:'The map: where every '+u1+' stands',ahead:'Who is ahead, and which way they are moving',moves:'Biggest rank moves in 4 weeks'}[t];
 const sub={boxes:'The number is each '+u1+'\'s rank'+(S.show==='sectors'?', 1 to '+SEC.length+'. The wallet marks your sectors.':'.'),map:'Each dot is '+aU()+'. Across: 6 months against the average. Up: the last month against the average.',ahead:'Each '+u1+'\'s return against the average '+u1+', in % (+ ahead, − behind): 6 months and the last month.',moves:'Places climbed or fallen in the ranking since 20 Nov.'}[t];
 const body=t==='map'?r3map():t==='ahead'?r3ahead():t==='moves'?r3moves():r3boxes();
 return`<section class="card sec" id="s-r3">${secHead(3,title,'The four boxes come from two numbers against the average '+u1+': the 6-month return and the last month\'s return.',sub,vtabs('r3',[['boxes','Four boxes'],['map','Map'],['ahead','Who is ahead'],['moves','Rank moves']],t))}${body}</section>`;
}
function r3boxes(){
 const rows=rkRows();const L=5,all=!!S.open.r3ball;const lists=BORDER.map(k=>rows.filter(o=>o.co===k).sort((x,y)=>x.rk-y.rk));const mx=Math.max(1,...lists.map(a=>a.length));const n=all?mx:L;
 const cards=BORDER.map((k,ix)=>{const a=lists[ix];return`${ix?'<span class="barr" aria-hidden="true">→</span>':''}<div class="bcard bc-${k}"><div class="bch"><span class="bxh bx-${k}">${BOXES[k].ic} ${BOXES[k].w}</span>${tipI(BOXES[k].m)}<b class="gc">${a.length}</b></div><div class="bcs"><span>6 months <b>${BOXES[k].a?'▲ ahead':'▼ behind'}</b></span><span>Last month <b>${BOXES[k].g?'▲ gaining':'▼ losing'}</b></span></div><ol class="bcl" style="--rows:${Math.min(n,mx)}">${a.slice(0,a.length===n+1?n+1:n).map(o=>`<li><span class="rkn">${o.rk}</span>${secBtn(o)}</li>`).join('')||'<li class="empty">None this week</li>'}</ol>${a.length>n+1?`<button type="button" class="bmore" data-more="r3ball">+${a.length-n} more</button>`:'<span class="bmore none"></span>'}</div>`}).join('');
 return`<div class="boxes">${cards}</div>${mx>L+1?`<button type="button" class="morebtn" data-more="r3ball">${dch(all)}${all?'Show fewer in each box':'Show every '+unit()[0]+' in each box'}</button>`:''}<p class="note">${unit()[1][0].toUpperCase()+unit()[1].slice(1)} usually go round clockwise: Behind but gaining → Ahead and gaining → Ahead but slowing → Behind and slowing. Many turn back before finishing the round.</p>`;
}
function r3map(){
 const rows=rkRows();const isS=S.show==='sectors';const wk=isS?S.rmapWeek:7;
 const pos=o=>isS?{x:o.tail[wk][0],y:o.tail[wk][1]}:{x:o.s6,y:o.lm};
 const allx=rows.flatMap(o=>isS?o.tail.map(t=>t[0]):[o.s6]),ally=rows.flatMap(o=>isS?o.tail.map(t=>t[1]):[o.lm]);
 const xr=Math.ceil(Math.max(...allx.map(Math.abs),5)/5)*5,yr=Math.ceil(Math.max(...ally.map(Math.abs),2.5)/2.5)*2.5;
 const ph=isPhone();const W=ph?400:920,H=ph?420:460,pL=ph?60:50,pR=18,pT=20,pB=44;const X=v=>pL+(v+xr)/(2*xr)*(W-pL-pR),Y=v=>pT+(1-(v+yr)/(2*yr))*(H-pT-pB);
 const vis=rows.filter(o=>S.rmapBoxes.has(boxOf(pos(o).x,pos(o).y)));
 const pts=vis.map(o=>{const p=pos(o);return{o,name:o.name,x:X(p.x),y:Y(p.y),b:boxOf(p.x,p.y)}}).sort((a,b)=>a.y-b.y);
 const hidden=placeLabels(pts,W,pL+2,pT+2,ph?8.6:6,ph?19:14);
 const trails=isS&&S.rmapTrail?vis.map(o=>{const t=o.tail.slice(0,wk+1);return`<path class="trail tr-${boxOf(pos(o).x,pos(o).y)}" d="${t.map((p,k)=>`${k?'L':'M'}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join('')}"/>${t.slice(0,-1).map(p=>`<circle class="tdot" cx="${X(p[0]).toFixed(1)}" cy="${Y(p[1]).toFixed(1)}" r="2"/>`).join('')}`}).join(''):'';
 const ticksX=[];for(let v=-xr;v<=xr;v+=(ph?10:5))ticksX.push(v);const ticksY=[];for(let v=-yr;v<=yr+1e-9;v+=2.5)ticksY.push(v);
 const c=countBx(rows.map(o=>({co:boxOf(pos(o).x,pos(o).y)})));
 const lead=rows.slice().sort((a,b)=>b.s6-a.s6)[0];
 return`<div class="chips">${BORDER.map(k=>`<button type="button" class="chip${S.rmapBoxes.has(k)?' on':''}" data-rbox="${k}" aria-pressed="${S.rmapBoxes.has(k)}"><i class="dot bd-${k}"></i>${BOXES[k].w} <span class="cn">${c[k]}</span></button>`).join('')}<span class="sp"></span>${isS?`<button type="button" class="chip${S.rmapRing?' on':''}" data-rmt="ring" aria-pressed="${S.rmapRing}">${IC.wallet} Ring my sectors</button><button type="button" class="chip${S.rmapTrail?' on':''}" data-rmt="trail" aria-pressed="${S.rmapTrail}">Show 8-week paths</button>`:''}</div>
 <div class="mapw"><svg viewBox="0 0 ${W} ${H}" class="map rmap${ph?' ph':''}" role="group" aria-label="Rotation map"><rect x="${X(0)}" y="${pT}" width="${X(xr)-X(0)}" height="${Y(0)-pT}" class="qz q-AG"/><rect x="${X(0)}" y="${Y(0)}" width="${X(xr)-X(0)}" height="${H-pB-Y(0)}" class="qz q-AS"/><rect x="${pL}" y="${pT}" width="${X(0)-pL}" height="${Y(0)-pT}" class="qz q-BG"/><rect x="${pL}" y="${Y(0)}" width="${X(0)-pL}" height="${H-pB-Y(0)}" class="qz q-BS"/>
 <text class="qt" x="${W-pR-8}" y="${pT+16}" text-anchor="end">↗ Ahead and gaining</text><text class="qt" x="${W-pR-8}" y="${H-pB-10}" text-anchor="end">→ Ahead but slowing</text><text class="qt" x="${pL+8}" y="${pT+16}">↑ Behind but gaining</text><text class="qt" x="${pL+8}" y="${H-pB-10}">↘ Behind and slowing</text>
 ${ticksX.map(v=>`<line class="gl${v===0?' mid':''}" x1="${X(v)}" x2="${X(v)}" y1="${pT}" y2="${H-pB}"/><text class="ax" x="${X(v)}" y="${H-pB+16}" text-anchor="middle">${v>0?'+':v<0?'−':''}${Math.abs(v)}%</text>`).join('')}${ticksY.map(v=>`<line class="gl${Math.abs(v)<1e-9?' mid':''}" x1="${pL}" x2="${W-pR}" y1="${Y(v)}" y2="${Y(v)}"/><text class="ax" x="${pL-8}" y="${Y(v)+4}" text-anchor="end">${v>0?'+':v<0?'−':''}${Math.abs(v)}%</text>`).join('')}
 <text class="ax t" x="${(W+pL)/2}" y="${H-8}" text-anchor="middle">${ph?'← behind · 6 months vs average · ahead →':'← Behind the average · over 6 months · ahead of the average →'}</text><text class="ax t" x="${pL}" y="${pT-6}">↑ Last month against the average</text>
 ${trails}${pts.map(p=>`<g class="pt" data-open="${p.o.kind}:${p.o.i}" tabindex="0" role="button" aria-label="${esc(p.name)}: ${BOXES[p.b].w}" data-tip="${esc(p.name)} · ${BOXES[p.b].w} · 6 months ${pc(isS?p.o.tail[wk][0]:p.o.s6)} · last month ${pc(isS?p.o.tail[wk][1]:p.o.lm)}">${isS&&S.rmapRing&&HELD.has(p.o.i)?`<circle cx="${p.x}" cy="${p.y}" r="10.5" class="ring"/>`:''}<circle cx="${p.x}" cy="${p.y}" r="6.5" class="bd-${p.b} dotc"/>${p.lb?`<text x="${p.lb.x+3}" y="${p.lb.y+p.lb.h*0.78}" class="lbl">${esc(p.name)}</text>`:''}</g>`).join('')}</svg></div>
 ${isS?`<div class="play"><button type="button" class="btn sm" data-rplay="1" aria-label="${S.playing?'Pause':'Play the last 8 weeks'}">${S.playing?'❚❚ Pause':'▶ Play'}</button><span class="cl">Week</span><input type="range" min="0" max="7" step="1" value="${wk}" data-rweek="1" aria-label="Week to show"><b class="num">${dmy(TAILD[wk])}</b></div><p class="note">Drag to see where every sector stood at each of the last 8 weekly closes. ${unit()[1][0].toUpperCase()+unit()[1].slice(1)} usually go round clockwise. ${hidden.length?'Names left off where dots sit close together: '+hidden.map(p=>`<button type="button" class="sname" data-open="${p.o.kind}:${p.o.i}">${esc(p.name)}</button>`).join(', ')+'.':''}</p>`:`<p class="note">${hidden.length?'Names left off: '+hidden.map(p=>esc(p.name)).join(', ')+'.':''}</p>`}
 <div class="in1 good mt8"><b>Good sign</b> ${esc(lead.name)} is furthest ahead: ${pc(lead.s6)} against the average over 6 months${lead.lm>=0?', and still gaining':', but slowing last month'}.</div>`;
}
function r3ahead(){
 const rows=rkRows();const f=S.r3af||'all';
 let a=rows.filter(o=>f==='all'||(f==='mine'?o.kind==='sector'&&HELD.has(o.i):o.co===f)).sort((x,y)=>y.s6-x.s6);
 const mx=Math.max(...rows.map(o=>Math.abs(o.s6)),...rows.map(o=>Math.abs(o.lm)));const n=S.open.r3a?a.length:10;
 const flip=o=>(o.s6>=0)!==(o.lm>=0);const slipped=rows.filter(o=>o.s6>=0&&o.lm<0),gained=rows.filter(o=>o.s6<0&&o.lm>=0);
 const db=(v,cls)=>`<span class="db ${cls}"><span class="dbl">${v<0?`<i style="width:${Math.abs(v)/mx*100}%"></i>`:''}</span><span class="dbr">${v>=0?`<i style="width:${v/mx*100}%"></i>`:''}</span></span>`;
 const cB=countBx(rows);
 return`<div class="chips">${chip('r3af','all','All',rows.length,f==='all')}${S.show==='sectors'?chip('r3af','mine','My sectors',rows.filter(o=>HELD.has(o.i)).length,f==='mine'):''}${BORDER.map(k=>chip('r3af',k,BOXES[k].w,cB[k],f===k,`<i class="dot bd-${k}"></i>`)).join('')}</div>
 <div class="legend"><span class="lg"><i class="sw sa"></i>Ahead over 6 months</span><span class="lg"><i class="sw sb"></i>Behind over 6 months</span><span class="lg"><i class="sw sl"></i>Thin bar: last month</span><span class="lg">↺ last month went the other way</span></div>
 <div class="ahd"><div class="ahh"><span></span><span class="c">◀ behind · average · ahead ▶</span><span class="num">6 months</span><span class="num">Last month</span></div>${a.slice(0,n).map(o=>`<div class="ahr">${secBtn(o)}<span class="c">${db(o.s6,o.s6>=0?'sa':'sb')}${db(o.lm,'sl')}</span><b class="num ${o.s6>=0?'up':'dn'}">${pc(o.s6)}</b><span class="num ${o.lm>=0?'up':'dn'}">${pc(o.lm)}${flip(o)?' <span class="flip" title="Last month went against the 6-month direction">↺</span>':''}</span></div>`).join('')}</div>
 ${more('r3a',10,a.length,'Show every '+unit()[0])}
 <div class="ins two"><div class="in1 watch"><b>Worth watching</b> ${plural(slipped.length,'leader')} slipped last month: ${listNames(slipped.map(o=>o.name))||'none'}. Ahead over 6 months, behind over the last month.</div><div class="in1 good"><b>Good sign</b> ${plural(gained.length,'laggard')} gained last month: ${listNames(gained.map(o=>o.name))||'none'}. Behind over 6 months, ahead over the last month.</div></div>`;
}
function r3moves(){
 const rows=rkRows().filter(o=>o.was4!=null);const N=rows.length;
 const d=o=>o.was4-o.rk;const up=rows.filter(o=>d(o)>0).sort((a,b)=>d(b)-d(a)).slice(0,5),dn=rows.filter(o=>d(o)<0).sort((a,b)=>d(a)-d(b)).slice(0,5);
 const X=r=>((N-r)/(N-1)*100).toFixed(1);
 const col=(t,s,a)=>`<div class="mvcol"><div class="mvh"><b>${t}</b><span class="faint">${s}</span></div><div class="mvax"><span>${N} · weaker</span><span>stronger · 1</span></div>${a.map(o=>`<div class="mvr">${secBtn(o)}<div class="mvt"><span class="mvl" style="left:${Math.min(X(o.was4),X(o.rk))}%;width:${Math.abs(X(o.was4)-X(o.rk))}%"></span><i class="o" style="left:${X(o.was4)}%" title="#${o.was4} on 20 Nov"></i><i class="n bq-${o.co}" style="left:${X(o.rk)}%" title="#${o.rk} now"></i></div><b class="${d(o)>0?'mvu':'mvd'}">${d(o)>0?'▲':'▼'}${Math.abs(d(o))}</b><span class="faint num">${o.was4} → ${o.rk}</span></div>`).join('')||'<p class="empty">None</p>'}</div>`;
 const low=up.filter(o=>o.was4>N/2);
 return`<div class="legend mvk"><span class="lg"><i class="mvo"></i>4 weeks ago (20 Nov)</span><span class="lg"><i class="mvn"></i>Now (15 Dec), coloured by its box</span><span class="lg">Rank 1 is the strongest, on the right</span></div><div class="mvs">${col('Climbed most','places gained',up)}${col('Fell most','places lost',dn)}</div>
 ${low.length>=2?`<div class="in1 good"><b>Good sign</b> The climbers were near the bottom: a month ago ${listNames(low.map(o=>`${o.name} was #${o.was4}`))}. ${unit()[1][0].toUpperCase()+unit()[1].slice(1)} that had been left behind are catching up.</div>`:''}`;
}

/* ---------- 4 What changed ---------- */
const MEAN={'BS>AG':['Turnaround','From behind and slowing straight to ahead and gaining: its last month swung ahead, and that lifted its 6-month return above the average.'],'BS>BG':['Early turn','Still behind over 6 months, but it gained on the average last month. The first step of a possible recovery.'],'BG>AG':['Now ahead','It has gained for long enough to move ahead over 6 months.'],'BG>BS':['Bounce faded','It had started gaining, but lost ground again last month.'],'AG>AS':['Slowing','Still ahead over 6 months, but it fell behind the average last month.'],'AS>BS':['Lead lost','It slipped behind over 6 months after a month of falling back.'],'AS>AG':['Back to gaining','Still ahead, and gaining again last month.'],'AG>BS':['Sharp fall','A leader that dropped behind on both counts in one week.'],'BS>AS':['Back ahead','Its 6-month return moved above the average, though last month was weak.'],'AS>BG':['Mixed','Behind over 6 months now, but gaining last month.'],'BG>AS':['Mixed','Ahead over 6 months now, but losing ground last month.'],'AG>BG':['Lead lost','It fell behind over 6 months, though it still gained last month.']};
function r4(){
 const rows=rkRows();const isS=S.show==='sectors';
 const chg=isS?rows.filter(o=>o.chg&&o.prevBox&&o.prevBox!==o.co):[];const may=rows.filter(o=>!o.chg&&Math.abs(o.lm)<0.3);
 const f=S.r4f;const a=f==='chg'?chg:may;
 const better=chg.filter(o=>BOXES[o.co].a+BOXES[o.co].g>BOXES[o.prevBox].a+BOXES[o.prevBox].g);
 const tr=a.map(o=>{const k='r4w'+o.i;const m=MEAN[o.prevBox+'>'+o.co]||['Changed',''];const pul=STATES[o.st].up?'Pulse also turning up':'Pulse still weak';
  return`<tr><td>${secBtn(o)}</td><td data-l="This week">${f==='chg'?`${bxPill(o.co,1)}<div class="sub2">was ${BOXES[o.prevBox].w}</div>`:`${bxPill(o.co,1)}<div class="sub2">last month ${pc(o.lm)}: ${o.lm>=0?'could slip to '+BOXES[boxOf(o.s6,-1)].w:'could move to '+BOXES[boxOf(o.s6,1)].w}</div>`}</td><td class="num" data-l="Rank">#${o.rk} of ${SEC.length}</td><td data-l="What it means">${f==='chg'?`<b>${m[0]}.</b> <button type="button" class="lnk" data-more="${k}" aria-expanded="${!!S.open[k]}">${dch(S.open[k])}Why</button>${S.open[k]?`<p class="whyp sm">${m[1]} 6 months ${pc(o.s6)}, last month ${pc(o.lm)} against the average.</p>`:''}`:'Within 0.3 points of the average last month.'}</td><td data-l="On Sector Pulse">${stPill(o.st,1)}<div class="sub2">${pul}</div></td></tr>`}).join('');
 return`<section class="card sec" id="s-r4">${secHead(4,isS?`Changed box this week: ${plural(chg.length,'sector')}`:'Changed box this week','A sector changes box when its 6-month or last-month return crosses the average.','What changed, and what each change means.')}
 <div class="chips">${chip('r4f','chg','Changed this week',chg.length,f==='chg')}${chip('r4f','may','May change next week',may.length,f==='may')}</div>
 ${f==='chg'?`<p class="lead">${chg.length?`${plural(chg.length,unit()[0],unit()[1])} changed box this week, ${chg.filter(o=>HELD.has(o.i)).length} of them yours. ${better.length} moved to a better box and ${chg.length-better.length} to a weaker one.`:'No '+unit()[0]+' changed box this week.'}</p>`:`<p class="lead">${may.length} sit right at the line between two boxes, so a small move next week would change their box.</p>`}
 <div class="tw"><table class="tbl t-r4"><thead><tr><th scope="col">${unit()[0][0].toUpperCase()+unit()[0].slice(1)}</th><th scope="col">This week${tipI('Its box this week, and the box it came from.')}</th><th scope="col" class="num">Rank</th><th scope="col">What it means</th><th scope="col">On Sector Pulse${tipI('Its state on Sector Pulse, the last few weeks.')}</th></tr></thead><tbody>${tr||`<tr><td colspan="5" class="empty">${isS?'None this week.':'Box changes are shown for sectors only.'}</td></tr>`}</tbody></table></div>
 </section>`;
}

/* ---------- 5 Ranking checks ---------- */
function r5(){
 const t=S.tab.r5;const rows=rkRows();
 let body;
 if(t==='results'){
  body=resultsTable(true)+`<p class="note">Your sectors come first. Each shows up to three of its industries, largest first; use “more industries” for the rest.</p>`;
 }else{
  const isS=S.show==='sectors';
  body=isS?`<div class="legend bhk"><span class="lg">A run of one colour is a steady trend; a change of colour is a turn.</span><span class="lgsep" aria-hidden="true"></span>${BORDER.map(k=>`<span class="lg"><i class="bsq bq-${k}"></i>${BOXES[k].w}</span>`).join('')}</div><div class="tw"><table class="tbl t-bh"><thead><tr><th scope="col">Sector</th>${TAILD.map(d=>`<th scope="col" class="c">${dm(d)}</th>`).join('')}<th scope="col">Now</th></tr></thead><tbody>${rows.slice().sort((a,b)=>a.rk-b.rk).map(o=>`<tr><td>${secBtn(o)}</td>${o.tailBox.map((b,k)=>`<td class="c"><i class="bsq bq-${b}" data-tip="${dmy(TAILD[k])}: ${BOXES[b].w} · 6 months ${pc(o.tail[k][0])} · last month ${pc(o.tail[k][1])}"></i></td>`).join('')}<td>${bxPill(o.co,1)}</td></tr>`).join('')}</tbody></table></div>`:'<p class="empty">Box history is kept for sectors. Switch Show to Sectors to see it.</p>';
 }
 return`<section class="card sec" id="s-r5">${secHead(5,'Ranking checks','Two checks of the ranking: against the latest results, and against the last 8 weeks.',`<b class="tabname">${t==='results'?'Price against results':'Box history'}.</b> ${t==='results'?'Each '+unit()[0]+'\'s box today beside how its companies\' latest quarter compares with the market. They do not always agree.':'Where each sector sat at the last 8 weekly closes.'}`,vtabs('r5',[['results','Against results'],['history','Box history']],t))}${body}</section>`;
}
