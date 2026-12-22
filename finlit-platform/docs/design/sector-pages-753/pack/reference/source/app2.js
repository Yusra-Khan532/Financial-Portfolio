/* ===== Sector Pulse — simple view, sections 1–6 ===== */
const secHead=(n,title,tip,sub,right='')=>`<div class="sh"><span class="sn">${n}</span><div class="sht"><h2>${tip?(()=>{const m=String(title).match(/^(.*?)(\S+)$/s);return m?`${m[1]}<span class="nwl">${m[2]}${tipI(tip)}</span>`:title+tipI(tip)})():title}</h2>${sub?`<p class="sub">${sub}</p>`:''}</div>${right?`<div class="shr">${right}</div>`:''}</div>`;
const countSt=(rows,key='st')=>{const c={D:0,U:0,R:0,L:0,B:0,N:0};rows.forEach(o=>{if(c[o[key]]!=null)c[o[key]]++;});return c};
const moodAt=(rows,k)=>{const c={D:0,U:0,R:0,L:0,B:0,N:0};rows.forEach(o=>{const ch=o.wk[k];if(c[ch]!=null)c[ch]++;});return c};

function stateStrip(c,prev,total){
 const segs=SORDER.filter(k=>c[k]>0).map(k=>`<i class="seg-${k}" style="flex:${c[k]}" data-tip="${STATES[k].w}: ${c[k]} of ${total}">${c[k]>=2?c[k]:''}</i>`).join('');
 const leg=SORDER.filter(k=>k!=='N'||c.N>0||prev.N>0).map(k=>{const d=c[k]-prev[k];return`<span class="lg${c[k]===0?' zero':''}">${stDot(k)}${STATES[k].w} <b>${c[k]}</b>${d?`<em class="${(STATES[k].up?d>0:d<0)?'gd':'bd'}">${d>0?'▲':'▼'}${Math.abs(d)}</em>`:''}</span>`}).join('');
 return`<div class="strip" role="img" aria-label="${SORDER.filter(k=>c[k]).map(k=>c[k]+' '+STATES[k].w).join(', ')}">${segs}</div><div class="legend">${leg}</div>`;
}

/* ---------- last week vs this week, hoverable (both pages) ---------- */
function twoWeek(rows,isBox){
 const keys=isBox?BORDER:SORDER,cur=isBox?'co':'st',prv=isBox?'prevBox':'prevSt',info=isBox?BOXES:STATES,cls=isBox?'bseg-':'seg-',dc=isBox?'bd-':'d-';
 const [u1,u2]=unit();const dPrev=isBox?TAILD[TAILD.length-2]:WEEKS[WEEKS.length-2];
 const R=rows.filter(o=>o[cur]);const cnt=(key,k)=>R.filter(o=>o[key]===k).length;
 const same=keys.every(k=>cnt(cur,k)===cnt(prv,k))&&R.every(o=>o[cur]===o[prv]);
 const tip=(k,wi)=>{const key=wi?cur:prv,other=wi?prv:cur;const a=R.filter(o=>o[key]===k).sort((x,y)=>x.name.localeCompare(y.name));
  const left=wi?R.filter(o=>o[prv]===k&&o[cur]!==k):[];
  return`<b class="tt-h">${info[k].w}: ${plural(a.length,u1,u2)}</b><span class="tt-s">${wi?'This week · '+dmy(LAST):'Last week · '+dmy(dPrev)}</span>${a.map(o=>{const moved=o[other]!==k;return`<span class="tt-r"><i class="dot ${dc}${k}"></i>${esc(o.name)}${moved?`<em class="tt-tag">${wi?'new':'→ '+esc(info[o[other]]?info[o[other]].w:'')}</em>`:''}</span>`}).join('')}${left.length?`<span class="tt-s">Left this ${isBox?'box':'state'}</span>${left.map(o=>`<span class="tt-r z"><i class="dot ${dc}${k}"></i>${esc(o.name)}<em class="tt-tag">→ ${esc(info[o[cur]].w)}</em></span>`).join('')}`:''}`};
 const line=(wi)=>{const key=wi?cur:prv;return`<div class="twk${wi?' now':''}"><span class="twl">${wi?'This week':'Last week'}<small>${dm(wi?LAST:dPrev)}</small></span><div class="strip hov">${keys.map(k=>{const n=cnt(key,k);if(!n)return'';const id=`tw-${isBox?'b':'s'}${wi}${k}`;RT[id]=tip(k,wi);return`<i class="${cls}${k}" style="flex:${n}" tabindex="0" data-rt="${id}" aria-label="${wi?'This':'Last'} week: ${n} ${n===1?u1:u2} ${info[k].w}">${n}</i>`}).join('')}</div></div>`};
 const leg=keys.filter(k=>isBox||k!=='N'||cnt(cur,'N')||cnt(prv,'N')).map(k=>{const n=cnt(cur,k),d=n-cnt(prv,k);const id=`tw-${isBox?'b':'s'}L${k}`;RT[id]=n?tip(k,1):`<b class="tt-h">${info[k].w}: none this week</b>${cnt(prv,k)?`<span class="tt-s">Last week: ${cnt(prv,k)}</span>`:''}`;const good=isBox?info[k].g:info[k].up;
  return`<span class="lg hv${n===0?' zero':''}" tabindex="0" data-rt="${id}"><i class="dot ${dc}${k}"></i>${info[k].w} <b>${n}</b>${d?`<em class="${(good?d>0:d<0)?'gd':'bd'}">${d>0?'▲':'▼'}${Math.abs(d)}</em>`:''}</span>`}).join('');
 return`<div class="tws">${line(0)}${line(1)}</div>${same?`<p class="twsame">No change from last week: every ${u1} is in the same ${isBox?'box':'state'}.</p>`:''}<div class="legend${isBox?' lg2x':''}">${leg}</div>`;
}

/* ---------- 1 Today in one minute ---------- */
function p1(){
 const H=holdings(),ids=Object.keys(H.by).map(Number).sort((a,b)=>H.by[b].share-H.by[a].share);
 const changed=ids.filter(i=>SEC[i].st!==SEC[i].prevSt);
 const now={},prev={};ids.forEach(i=>{const sh=H.by[i].share;now[SEC[i].st]=(now[SEC[i].st]||0)+sh;prev[SEC[i].prevSt]=(prev[SEC[i].prevSt]||0)+sh;});
 const bNow=Math.round(now.B||0),bPrev=Math.round(prev.B||0);
 const rows=curRows(),[u1,u2]=unit(),c=countSt(rows),cp=countSt(rows,'prevSt'),up=c.D+c.U+c.R;
 const head=up===0?`A weak week: no ${u1} is rising.`:up/rows.length<.2?`A weak week: only ${plural(up,u1,u2)} ${up===1?'is':'are'} turning up.`:up>=rows.length/2?`A strong week: most ${u2} are rising.`:`A mixed week: ${up} rising, ${rows.length-up} not.`;
 const NP=matchMedia('(max-width:640px)').matches?5:8;const nShow=S.open.p1all?ids.length:NP;
 const yourRows=ids.map((i,ix)=>{const s=SEC[i],sh=H.by[i].share;return`<div class="yrow${ix>=nShow?' yx':''}"><span class="yn">${secBtn(s)}</span><span class="yv">${bar(sh,Math.max(...ids.map(j=>H.by[j].share)),'gold')}<b>${shareTxt(sh)}</b></span><span class="yst">${stPill(s.st,1)}</span></div>`}).join('');
 const segs=SORDER.filter(k=>now[k]>0.4).map(k=>`<i class="seg-${k}" style="flex:${now[k]}" data-tip="${STATES[k].w}: ${Math.round(now[k])}% of your portfolio">${now[k]>=9?Math.round(now[k])+'%':''}</i>`).join('');
 /* last 8 weeks */
 const W8=[];for(let k=WEEKS.length-8;k<WEEKS.length;k++){const m=moodAt(rows,k);W8.push({d:WEEKS[k],up:m.D+m.U+m.R,dn:m.L+m.B,m});}
 const mx=rows.length;
 const mu=Math.max(1,...W8.map(w=>w.up)),md=Math.max(1,...W8.map(w=>w.dn)),PH=150,tot=mu+md,px=v=>(v/tot*PH).toFixed(1)+'px';
 const uH=Math.round(mu/tot*PH)+18,dH=Math.round(md/tot*PH)+18;
 const chart=`<div class="w8" role="list" aria-label="The last 8 weekly closes">${W8.map((w,k)=>{RT['w8-'+k]=weekTip(w.d,w.m);return`<div class="w8c${k===7?' now':''}" role="listitem" tabindex="0" data-rt="w8-${k}" aria-label="Week to ${dmy(w.d)}: ${w.up} turning up, ${w.dn} not rising"><div class="w8u" style="height:${uH}px"><span>${w.up||''}</span>${['R','U','D'].map(s=>w.m[s]?`<i class="seg-${s}" style="height:${px(w.m[s])}"></i>`:'').join('')}</div><div class="w8d" style="height:${dH}px">${['L','B'].map(s=>w.m[s]?`<i class="seg-${s}" style="height:${px(w.m[s])}"></i>`:'').join('')}<span>${w.dn}</span></div><em><span class="dfl">${dm(w.d)}</span><span class="dsh">${k===0||new Date(w.d).getMonth()!==new Date(W8[k-1].d).getMonth()?dm(w.d):new Date(w.d).getDate()}</span></em></div>`}).join('')}</div>`;
 const UPK=['D','U','R'].filter(k=>c[k]);const lists=[...(UPK.length?['UP']:[]),'L','B'].filter(k=>k==='UP'||c[k]).map(k=>{const key='p1l'+k;const a=rows.filter(o=>k==='UP'?UPK.includes(o.st):o.st===k).sort((x,y)=>y.a20-x.a20);const one=a.length===1;const lbl=k==='UP'?`${plural(a.length,u1,u2)} ${one?'is':'are'} turning up`:`${plural(a.length,u1,u2)} ${k==='L'?(one?'is':'are')+' losing steam':'still below trend'}`;return`<div class="disc"><button type="button" class="disc-h" data-more="${key}" aria-expanded="${!!S.open[key]}">${dch(S.open[key])}${k==='UP'?UPK.map(s=>stDot(s)).join(''):stDot(k)}${lbl}</button>${S.open[key]?`<div class="disc-b">${a.map(o=>`<span class="dn-i">${secBtn(o)}<small>${k==='UP'?STATES[o.st].w+' · ':''}${o.wks} wk · ${o.rising} of ${o.counted} rising</small></span>`).join('')}</div>`:''}</div>`}).join('');
 const brOpen=S.open.p1br;
 return`<section class="card sec" id="s-p1">${secHead(1,'Today in one minute','What changed in the week to the latest close, for your shares and for the whole market.','Week to Tue 15 Dec · readings as of the close')}
 <div class="two">
  <div class="col">
   <div class="eyeb"><i class="ey g"></i>For you this week${tipI(`${H.n-H.none.length} of your ${H.n} shares sit in an NSE sector. ${H.none.length} have no NSE sector: ${H.none.map(h=>h.name).join(', ')}.`)} <span class="faint ysub">${H.n-H.none.length} of your ${H.n} shares, in ${ids.length} sectors</span></div>
   <h3 class="hl">${changed.length?`${plural(changed.length,'of your sectors','of your sectors')} changed state this week: ${listNames(changed.map(i=>SEC[i].name))}.`:`None of your ${ids.length} sectors changed state this week.`}</h3>
   <p class="lead"><b>${bNow}%</b> of your portfolio ${S.countBy==='value'?'value':'shares'} is in sectors below trend <span class="faint">· ${bNow===bPrev?'same as a week ago':(bNow>bPrev?'up from ':'down from ')+bPrev+'% a week ago'}</span></p>
   <div class="strip pf" role="img" aria-label="Your portfolio by state">${segs}</div>
   <div class="legend">${SORDER.filter(k=>now[k]>0.4).map(k=>`<span class="lg">${stDot(k)}${STATES[k].w} <b>${Math.round(now[k])}%</b></span>`).join('')}</div>
   <div class="ylist" data-fit="${S.open.p1all?'':'1'}"><div class="yhead"><b>Your sectors</b> <span class="faint">by share of your portfolio</span></div><div class="yrow yth" aria-hidden="true"><span>Sector</span><span>Share</span><span class="yst">Sector Pulse</span></div>${yourRows}</div>
   <div class="rowlinks"><button class="morebtn" type="button" data-more="p1all" data-fitmore="${ids.length}">${dch(S.open.p1all)}${S.open.p1all?'Show fewer':`Show all ${ids.length}`}</button><button class="lnk" type="button" data-goto="pulse:2">See how each is doing →</button><button class="lnk" type="button" data-alert="sectors">${IC.bell} Alert me when one changes</button></div>
  </div>
  <div class="col">
   <div class="eyeb"><i class="ey"></i>The market this week${tipI(`Every ${u1} with a reading gets one state at each weekly close. ▲▼ show the change against the week before.`)}</div>
   <h3 class="hl">${head}</h3>
   ${twoWeek(rows,false)}
   <div class="mb">
    <div class="mbh"><b>The index is up, most stocks are not</b>${tipI('The Nifty 50 is led by its biggest companies. The count of rising stocks shows what the typical stock is doing.')}</div>
    <div class="mbg"><div class="big up">+${MKT.pct}%</div><div class="faint sm">Nifty 50 against its<br>200-day average</div>
     <div class="gauge"><div class="gt"><i style="width:${MKT.risePct}%"></i><s style="left:${MKT.monthAgoPct}%" data-tip="A month ago: ${MKT.monthAgoPct} of every 100"></s></div><div class="gl"><b>${Math.round(MKT.risePct)} of every 100</b> stocks rising · ${MKT.counted.toLocaleString('en-IN')} counted<br><span class="faint">down from ${Math.round(MKT.monthAgoPct)} a month ago · ${Math.round(MKT.a200)} of every 100 above their 200-day average</span></div></div></div>
    <button class="lnk" type="button" data-more="p1br" aria-expanded="${!!brOpen}">${dch(brOpen)}${brOpen?'Hide the year':'A year of it, and by company size'}</button>
    ${brOpen?breadthYear():''}
   </div>
   <div class="w8h"><b>The last 8 weeks</b><span class="faint">above the line: turning up · below: not rising</span><button class="lnk" type="button" data-goto="pulse:3:time">See 6 months →</button></div>
   ${chart}
   ${lists}
  </div>
 </div>
 <div class="twopages"><div><b>Two pages, two time spans.</b> Sector Pulse reads the last few weeks: are most of a sector's stocks turning up? Sector Rotation reads 6 months: has the sector beaten the others? Strong on both is the clearest case.</div><div class="tpbtns"><button class="btn sm" type="button" data-page="rot">Open Sector Rotation →</button><button class="btn sm ghost" type="button" data-guide="labels">What the labels mean</button></div></div>
 </section>`;
}
function breadthYear(){
 const d=BR.days,W=640,H=150,pL=34,pR=10,pT=10,pB=24;const x=k=>pL+k/(d.length-1)*(W-pL-pR),y=v=>pT+(1-v/100)*(H-pT-pB);
 const l1=d.map((r,k)=>`${k?'L':'M'}${x(k).toFixed(1)},${y(r[2]/r[1]*100).toFixed(1)}`).join('');
 const l2=d.map((r,k)=>`${k?'L':'M'}${x(k).toFixed(1)},${y(r[4]/r[5]*100).toFixed(1)}`).join('');
 const months=[];d.forEach((r,k)=>{const m=r[0].slice(5,7);if(k===0||m!==d[k-1][0].slice(5,7))months.push([k,MON[+m-1]]);});
 const sz=BR.sizes.map(s=>`<tr><td>${s[0][0].toUpperCase()+s[0].slice(1)}</td><td class="num">${s[1]}</td><td class="num">${Math.round(s[2]/s[1]*100)}%</td><td class="num">${Math.round(s[4]/s[5]*100)}%</td><td class="num">${s[7]} / ${s[8]}</td></tr>`).join('');
 return`<div class="byr"><svg viewBox="0 0 ${W} ${H}" class="lc" role="img" aria-label="Share of stocks above their 20-day and 200-day averages over the past year">${[0,25,50,75,100].map(v=>`<line x1="${pL}" x2="${W-pR}" y1="${y(v)}" y2="${y(v)}" class="gl${v===50?' mid':''}"/><text x="${pL-6}" y="${y(v)+4}" class="ax" text-anchor="end">${v}%</text>`).join('')}${months.map(m=>`<text x="${x(m[0])}" y="${H-6}" class="ax">${m[1]}</text>`).join('')}<path d="${l2}" class="ln l2"/><path d="${l1}" class="ln l1"/></svg>
 <div class="legend"><span class="lg"><i class="lnk1"></i>Above their 20-day average</span><span class="lg"><i class="lnk2"></i>Above their 200-day average</span></div>
 <table class="mini"><thead><tr><th>Company size</th><th class="num">Counted</th><th class="num">Above 20-day</th><th class="num">Above 200-day</th><th class="num">New 1-yr highs / lows</th></tr></thead><tbody>${sz}</tbody></table></div>`;
}

/* ---------- shared pieces for "Your sectors" (both pages) ---------- */
const bothOf=o=>{const up=STATES[o.st].up,a=BOXES[o.co].a;return up&&a?['Strong on both','bt-s','Rising now (Sector Pulse) and ahead of other sectors over 6 months (Sector Rotation)',0]:(!up&&!a)?['Weak on both','bt-w','Not rising now (Sector Pulse) and behind other sectors over 6 months (Sector Rotation)',2]:['Mixed','bt-m',up?'Rising now, but behind other sectors over 6 months':'Not rising now, but ahead of other sectors over 6 months',1]};
const bothTag=o=>{const b=bothOf(o);return`<span class="both ${b[1]}" data-tip="${b[0]}: ${b[2]}"><i></i>${b[0]}</span>`};
function stackBar(parts){const tot=parts.reduce((a,p)=>a+p.v,0)||1;const vis=parts.filter(p=>p.v>0.4);
 const bar=`<div class="sbar" role="img" aria-label="${vis.map(p=>p.label+' '+Math.round(p.v/tot*100)+'%').join(', ')}">${vis.map(p=>{const w=p.v/tot*100;const px=w/100*700,fitL=px>p.label.length*7.2+52;return`<i class="${p.cls}" style="flex:${p.v}" data-tip="${esc(p.label)}: ${Math.round(w)}%">${fitL?`<span>${esc(p.label)}</span><b>${Math.round(w)}%</b>`:px>38?`<b>${Math.round(w)}%</b>`:''}</i>`}).join('')}</div>`;
 const small=vis.filter(p=>{const px=p.v/tot*700;return!(px>p.label.length*7.2+52)});
 return bar+(small.length?`<div class="legend sm2">${small.map(p=>`<span class="lg"><i class="dot ${p.dot}"></i>${esc(p.label)} <b>${Math.round(p.v/tot*100)}%</b></span>`).join('')}</div>`:'');}
function peerBlock(src){const pc={A:0,I:0,G:0,'-':0};src.forEach(h=>pc[h.peer]++);const tot=src.length||1;
 return`<div class="pbh">Your shares against their peers${tipI('Leader: better than most stocks in its own sub-industry over 6 months. In line: about the same. Laggard: behind most of them.')}</div>
 <div class="sbar thin" role="img" aria-label="${pc.A} Leaders, ${pc.I} In line, ${pc.G} Laggards, ${pc['-']} with no label">${[['A','pk-a'],['I','pk-i'],['G','pk-g'],['-','pk-n']].filter(x=>pc[x[0]]).map(x=>`<i class="${x[1]}" style="flex:${pc[x[0]]}" data-tip="${PEER[x[0]][0]}: ${pc[x[0]]} of your ${tot} shares"></i>`).join('')}</div>
 <div class="plg"><span><i class="pd pk-a"></i><b>${pc.A}</b> Leaders</span><span><i class="pd pk-i"></i><b>${pc.I}</b> In line</span><span><i class="pd pk-g"></i><b>${pc.G}</b> Laggards</span><span><i class="pd pk-n"></i><b>${pc['-']}</b> No label</span></div>`;}
function sharesCell(b,maxSh,k){const names=b.list.slice(0,4);const rest=b.list.length-1;
 return`<div class="shc"><div class="shl"><b class="num">${shareTxt(b.share)}</b>${bar(b.share,maxSh,'gold')}<span class="faint">${plural(b.list.length,'share')}</span></div><div class="shn"><span class="shnm">${names.map(h=>`<span class="pn" data-tip="${esc(h.name)}: ${PEER[h.peer][0]} against its sub-industry peers"><i class="pd ${'pk-'+({A:'a',I:'i',G:'g','-':'n'})[h.peer]}"></i>${esc(h.name)}</span>`).join('')}</span>${rest>0?`<span class="shrest">+${rest} more</span>`:''}</div></div>`;}
function ytHold(b,maxSh){const top=b.list[0];const pk=h=>'pk-'+({A:'a',I:'i',G:'g','-':'n'})[h.peer];const byV=S.countBy==='value';
 return`<td class="c sl" data-l="Share of your ${S.who==='wl'?'watchlist':'portfolio'}"><div class="pc2"><b class="num">${shareTxt(b.share)}</b>${bar(b.share,maxSh,'gold')}</div></td><td><div class="c1"><b class="ysn">${plural(b.list.length,'stock')}</b>${b.list.length>1&&byV?'<span class="ybg"> · biggest</span>':''}</div><div class="sub2 ytop" data-tip="${esc(top.name)}: ${PEER[top.peer][0]} against its sub-industry peers"><i class="pd ${pk(top)}"></i><span class="ytn">${esc(top.name)}</span></div></td>`;}
const ytWord=()=>S.who==='wl'?'watchlist':S.who==='both'?'portfolio and watchlist':'portfolio';
function sharesDetail(b,H,cols,o){
 const id='sd'+o.i,f=S['sdf'+o.i]||'all',wl=S.who==='wl';const lab={A:'Leaders',I:'In line',G:'Laggards','-':'No label'};
 const pcnt={A:0,I:0,G:0,'-':0};b.list.forEach(h=>pcnt[h.peer]++);
 const sum=b.list.reduce((t,h)=>t+(h.val||0),0);
 let a=b.list.filter(h=>f==='all'||h.peer===f);
 a=doSort(id,a,{n:h=>h.name,p:h=>({A:0,I:1,G:2,'-':3})[h.peer],v:h=>h.val,t:h=>h.chg},(x,y)=>(y.val||0)-(x.val||0));
 const n=S.open[id+'all']?a.length:10;const mxv=Math.max(...b.list.map(h=>h.val||0),1);
 return`<tr class="xrow"><td colspan="${cols}"><div class="xd">
 <div class="xdh"><div><b>Your ${plural(b.list.length,'share')} in ${esc(o.name)}</b><span class="faint">${wl?'From your watchlist':`${shareTxt(b.share)} of your portfolio · ${inr(sum)} at today's prices`}</span></div><div class="chips">${chip('sdf'+o.i,'all','All',b.list.length,f==='all')}${['A','I','G','-'].filter(k=>pcnt[k]).map(k=>chip('sdf'+o.i,k,lab[k],pcnt[k],f===k,`<i class="pd pk-${({A:'a',I:'i',G:'g','-':'n'})[k]}"></i>`)).join('')}</div></div>
 <table class="tbl xt"><colgroup><col style="width:38%"><col style="width:18%"><col style="width:${wl?'26':'14'}%">${wl?'':'<col style="width:16%">'}<col style="width:14%"></colgroup><thead><tr>${sortTh(id,'n','Company')}${sortTh(id,'p','Against its sector','Leader, In line or Laggard against the other stocks in its own sub-industry over 6 months.')}${wl?sortTh(id,'v','Price','Last price.','num'):sortTh(id,'v','Value','Your holding at today\'s price.','num')+'<th scope="col" class="num"><span class="thw">% of portfolio</span></th>'}${sortTh(id,'t','Today','Price change today.','num')}</tr></thead>
 <tbody>${a.slice(0,n).map(h=>`<tr><td><button type="button" class="cname" data-co="${esc(h.name)}" data-sec="${h.sec}">${esc(h.name)}</button></td><td>${peerTag(h.peer)}</td><td class="num">${wl?'₹'+(h.val||0).toLocaleString('en-IN'):inr(h.val||0)}</td>${wl?'':`<td class="num"><span class="nb">${bar(h.val||0,mxv,'gold')}<span>${h.val/H.tot*100<0.1?'&lt;0.1':(h.val/H.tot*100).toFixed(1)}%</span></span></td>`}<td class="num"><span class="${h.chg>0?'up':h.chg<0?'dn':'faint'}">${h.chg==null?'–':pc(h.chg)}</span></td></tr>`).join('')||`<tr><td colspan="5" class="empty">None in this group.</td></tr>`}</tbody></table>
 ${more(id+'all',10,a.length,`Show all ${a.length}`)}
 </div></td></tr>`;}
function yoursHead(id){return`<div class="ctrls ybar"><span class="cl">Sectors of</span>${seg('who',[['pf','My portfolio',PF.length],['wl','My watchlist',WL.length],['both','Both']],S.who)}<span class="cl">Count by${tipI('Value weights each sector by the money in it. Number of shares counts each holding once.')}</span>${seg('countBy',[['value','Value'],['count','Number of shares']],S.countBy)}</div>`;}

/* ---------- 2 How your sectors are doing ---------- */
function p2(){
 const H=holdings(),ids=Object.keys(H.by).map(Number);
 const c={};ids.forEach(i=>c[SEC[i].st]=(c[SEC[i].st]||0)+1);
 const shareSt={};ids.forEach(i=>shareSt[SEC[i].st]=(shareSt[SEC[i].st]||0)+H.by[i].share);
 const bc={};ids.forEach(i=>{const t=bothOf(SEC[i])[0];bc[t]=(bc[t]||0)+1;});const bf=S.p2b||'all';
 let rows=ids.filter(i=>(S.p2f==='all'||SEC[i].st===S.p2f)&&(bf==='all'||bothOf(SEC[i])[0]===bf)).map(i=>SEC[i]);
 rows=doSort('p2',rows,{n:o=>o.name,st:o=>SORDER.indexOf(o.st)*100-o.wks,rk:o=>o.rk,bt:o=>bothOf(o)[3],ri:o=>o.a20,sh:o=>H.by[o.i].share,nc:o=>H.by[o.i].list.length},(a,b)=>H.by[b.i].share-H.by[a.i].share);
 const n=S.open.p2all?rows.length:10;const maxSh=Math.max(...ids.map(i=>H.by[i].share));
 const tr=rows.slice(0,n).map(o=>{const b=H.by[o.i];const k='p2c'+o.i;const u=USUAL[o.st];
  return`<tr class="${S.open[k]?'open':''}${b.list.length>1?' xr':''}" data-xk="${b.list.length>1?k:''}"><td class="xc0">${b.list.length>1?`<button type="button" class="rx" data-more="${k}" aria-expanded="${!!S.open[k]}" aria-label="${S.open[k]?'Hide':'Show'} your ${b.list.length} shares in ${esc(o.name)}">${rch(S.open[k])}</button>`:''}</td><td><div class="c1">${secBtn(o)}</div></td><td class="c sl" data-l="Sector Pulse"><div class="c1">${stPill(o.st,1)}</div><div class="sub2">${plural(o.wks,'week')}${u?` · usually ${u}`:''}</div></td><td class="c" data-l="Sector Rotation"><div class="c1">${bxPill(o.co,1)}</div><div class="sub2">#${o.rk} of ${SEC.length} · ${((o.was4??o.rk)-o.rk)?moveShort(o):'no change'}</div></td><td class="c" data-l="Both pages">${bothTag(o)}</td><td class="c sl" data-l="Stocks rising"><div class="rc2">${bar(o.a20,100,o.a20>=50?'g':'')}<b class="num">${Math.round(o.a20)}%</b></div><div class="sub2">${o.rising} of ${o.counted} stocks</div></td>${ytHold(b,maxSh)}</tr>${S.open[k]?sharesDetail(b,H,8,o):''}`}).join('');
 const big=SORDER.filter(k=>shareSt[k]).sort((a,b)=>shareSt[b]-shareSt[a])[0];
 const word=S.who==='wl'?'watchlist':'portfolio',what=S.countBy==='value'?'value':'shares';
 return`<section class="card sec" id="s-p2">${secHead(2,'How your sectors are doing','Every sector your shares sit in, with its state on this page and its box on Sector Rotation.',`${byNote()}${ids.length} sectors hold ${H.n-H.none.length} of your ${H.n} shares${H.none.length?`; ${H.none.length} have no NSE sector${tipI('No NSE sector yet: '+H.none.map(h=>h.name).join(', ')+'.')}`:'.'}`,`${why('p2why')}<button class="btn sm" type="button" data-alert="sectors">${IC.bell} Alert me</button>`)}
 ${whyBody('p2why','A share in a sector where most stocks are rising has the wind behind it. A share in a sector below trend is swimming against the current, even when the company is doing well.')}
 ${yoursHead()}
 <div class="ysum"><div class="ys1"><p class="ysl"><b>${Math.round(shareSt[big]||0)}%</b> of your ${word} ${what} is in sectors that are <b>${STATES[big]?STATES[big].w.toLowerCase():''}</b>.</p>${stackBar(SORDER.map(k=>({v:shareSt[k]||0,label:STATES[k].w,cls:'seg-'+k,dot:'d-'+k})))}</div><div class="ys2">${peerBlock(H.src.filter(h=>h.sec!=null))}</div></div>
 <div class="tbar"><div class="chips">${chip('p2f','all','All',ids.length,S.p2f==='all')}${SORDER.filter(k=>c[k]).map(k=>chip('p2f',k,STATES[k].w,c[k],S.p2f===k,stDot(k))).join('')}<span class="chsep"></span><span class="chgrp"><span class="cl">Both pages</span>${['Strong on both','Mixed','Weak on both'].filter(t=>bc[t]).map(t=>chip('p2b',S.p2b===t?'all':t,t,bc[t],bf===t)).join('')}</span></div><span class="faint sm">${S.sort.p2?'Sorted by your choice':'Biggest share first'} · select a heading to sort</span></div>
 <div class="tw"><table class="tbl yt t-p2"><colgroup><col class="cw-x"><col class="y-s"><col class="y-p"><col class="y-r"><col class="y-b"><col class="y-i"><col class="y-o"><col class="y-n"></colgroup><thead><tr class="grp"><th class="xc0"></th><th></th><th colspan="3" class="sl">This week on both pages</th><th class="sl">Breadth</th><th colspan="2" class="sl">Your ${ytWord()}</th></tr><tr><th scope="col" class="xc0"><span class="sr">Show shares</span></th>${sortTh('p2','n','Sector')}${sortTh('p2','st','Sector Pulse','Its state this week: are most of its stocks rising? Below it: weeks in this state and its usual stay.','c sl')}${sortTh('p2','rk','Sector Rotation','Its box over 6 months against the other sectors, its rank and its move in 4 weeks.','c')}${sortTh('p2','bt','Both pages','The two pages read together.','c')}${sortTh('p2','ri','Stocks rising','Share of its counted stocks above their medium trend (about a month).','c sl')}${sortTh('p2','sh','Share','Share of your '+ytWord()+' in this sector, by '+(S.countBy==='value'?'value':'number of shares')+'.','c sl')}${sortTh('p2','nc','Your stocks','How many of your stocks are in it, and the biggest. Dot colour: Leader, In line or Laggard against its sub-industry peers.')}</tr></thead><tbody>${tr||'<tr><td colspan="8" class="empty">No sector matches these filters.</td></tr>'}</tbody></table></div>
 ${more('p2all',10,rows.length,`Show the other ${rows.length-10} sectors`)}
 </section>`;
}

/* ---------- 3 All sectors ---------- */
function p3(){
 const t=S.tab.p3,rows=curRows(),[u1,u2]=unit();
 const title=t==='map'?'The map: every '+u1+' at a glance':t==='time'?'The market\'s mood, week by week':'All '+u2+', by state';
 const tip=t==='map'?'Across: out of every 100 of its stocks, how many are rising. Down: how far the '+u1+' (its stocks averaged equally) is from its 1-year high.':t==='time'?'At every weekly close each '+u1+' with a reading has one state. Above the line: turning up. Below: not rising.':'Grouped by state. Inside each group, the freshest bounce or the most stocks rising comes first.';
 const body=t==='map'?p3map(rows):t==='time'?p3time(rows):p3state(rows);
 return`<section class="card sec" id="s-p3">${secHead(3,title,tip,t==='state'?`Grouped by state. Select ${aU()} to open its page.`:t==='map'?`Each dot is ${aU()}, coloured by its state. Point at a dot for its numbers; select it to open its page.`:`One column a week for the last 6 months. ${rows.length} ${u2} with a reading.`,vtabs('p3',[['state','By state'],['map','Map'],['time','Over time']],t))}${body}</section>`;
}
function p3state(rows){
 const c=countSt(rows),[u1,u2]=unit(),mine=S.p3mine&&S.show==='sectors';
 const gs=SORDER.filter(k=>c[k]&&(S.p3f==='all'||S.p3f===k));
 const groups=gs.map(k=>{let a=rows.filter(o=>o.st===k&&(!mine||HELD.has(o.i)));a=doSort('p3',a,{n:o=>o.name,w:o=>o.wks,ri:o=>o.a20,hi:o=>-o.hi},(x,y)=>STATES[k].up?x.wks-y.wks:y.a20-x.a20);if(!a.length)return'';const key='p3g'+k;const n=S.open[key]?a.length:5;
  return`<div class="grp"><div class="gh">${stPill(k)}<span class="gm">${STATES[k].m}</span><b class="gc">${a.length}</b></div><div class="tw"><table class="tbl t-p3"><colgroup><col style="width:30%"><col style="width:34%"><col style="width:20%"><col style="width:16%"></colgroup><thead><tr>${sortTh('p3','n',u1[0].toUpperCase()+u1.slice(1))}${sortTh('p3','w','Last 6 months','One square a week, coloured by its state that week. The number is weeks in its current state; sort to see the longest.','c')}${sortTh('p3','ri','Stocks rising','Of its counted stocks, how many are above their medium trend (about a month).','sl c')}${sortTh('p3','hi','Below 1-yr high','How far the '+u1+', its stocks averaged equally, is from its highest close of the past year.','num')}</tr></thead><tbody>${a.slice(0,n).map(o=>`<tr><td>${secBtn(o)}${o.kind==='industry'?`<div class="sub2">${esc(o.sector)}</div>`:''}</td><td class="c">${squares(o)}</td><td data-l="Rising" class="sl c">${risingCell(o)}</td><td data-l="Below 1-yr high" class="num">${hiCell(o)}</td></tr>`).join('')}</tbody></table></div>${more(key,5,a.length,`Show all ${a.length}`)}</div>`}).join('');
 const up=c.D+c.U+c.R;
 return`<div class="howrow"><button type="button" class="lnk" data-more="p3how" aria-expanded="${!!S.open.p3how}">${dch(S.open.p3how)}How to read a row</button></div>${S.open.p3how?`<div class="howbox"><p><b>Squares:</b> one per weekly close for the last 6 months, coloured by the state that week; the outlined one is this week. <b>Stocks rising:</b> "16 of 36" means 16 of its 36 counted stocks are above their medium trend; past half, most are rising. <b>Below 1-yr high:</b> 0% means the ${u1} is at the top of its year.</p><div class="legend">${SORDER.map(k=>`<span class="lg"><i class="sq s-${k}"></i>${STATES[k].w}</span>`).join('')}</div></div>`:''}
 <p class="lead">${up?`<b>${up} ${up===1?u1+' is':u2+' are'} turning up.</b> `:''}<b>${c.B} ${c.B===1?u1+' is':u2+' are'} below trend.</b> ${c.L} ${c.L===1?'is':'are'} losing steam.</p>
 <div class="chips">${chip('p3f','all','All states',rows.length,S.p3f==='all')}${SORDER.filter(k=>c[k]).map(k=>chip('p3f',k,STATES[k].w,c[k],S.p3f===k,stDot(k))).join('')}<span class="sp"></span>${S.show==='sectors'?seg('p3mine',[['0','All'],['1','My sectors',HELD.size]],mine?'1':'0'):''}</div>
 ${groups||'<p class="empty">Nothing to show with these filters.</p>'}`;
}
function placeLabels(pts,W,minX=2,minY=2,cw=6,lh=14){/* greedy: right, left, above, below */const boxes=[],hidden=[];pts.forEach(p=>{const w=p.name.length*cw+6,h=lh;const hh=h/2;const opts=[[p.x+9,p.y-hh],[p.x-9-w,p.y-hh],[p.x-w/2,p.y-h-8],[p.x-w/2,p.y+9],[p.x+9,p.y-h-3],[p.x+9,p.y+3],[p.x-9-w,p.y-h-3],[p.x-9-w,p.y+3],[p.x-7,p.y-h-9],[p.x-7,p.y+9],[p.x+7-w,p.y-h-9],[p.x+7-w,p.y+9]];let ok=null;for(const o of opts){if(o[0]<minX||o[0]+w>W-2||o[1]<minY)continue;const b={x:o[0],y:o[1],w,h};if(!boxes.some(q=>b.x<q.x+q.w&&b.x+b.w>q.x&&b.y<q.y+q.h&&b.y+b.h>q.y)&&!pts.some(q=>q!==p&&Math.abs(q.x-(b.x+b.w/2))<b.w/2+5&&q.y>b.y-5&&q.y<b.y+b.h+5)){ok=b;break;}}if(ok){boxes.push(ok);p.lb=ok;}else hidden.push(p);});return hidden}
function p3map(rows){
 const ph=isPhone();const W=ph?400:920,H=ph?390:420,pL=ph?50:46,pR=16,pT=22,pB=40;const ymin=Math.min(-25,Math.floor(Math.min(...rows.map(o=>o.hi))/5)*5);
 const X=v=>pL+v/100*(W-pL-pR),Y=v=>pT+(v/ymin)*(H-pT-pB);
 const mine=S.mapMine&&S.show==='sectors';
 const vis=rows.filter(o=>S.mapStates.has(o.st)&&(!mine||HELD.has(o.i)));
 const pts=vis.map(o=>({o,name:o.name,x:X(o.a20),y:Y(Math.min(0,o.hi))})).sort((a,b)=>a.y-b.y);
 const hidden=S.mapNames?placeLabels(pts,W,pL+2,pT+2,ph?8.6:6,ph?19:14):[];
 const c=countSt(rows);
 const grid=[0,25,50,75,100].map(v=>`<line class="gl${v===50?' mid':''}" x1="${X(v)}" x2="${X(v)}" y1="${pT}" y2="${H-pB}"/><text class="ax" x="${X(v)}" y="${H-pB+16}" text-anchor="middle">${v}</text>`).join('')+[0,-5,-10,-15,-20,-25,-30].filter(v=>v>=ymin).map(v=>`<line class="gl" x1="${pL}" x2="${W-pR}" y1="${Y(v)}" y2="${Y(v)}"/><text class="ax" x="${pL-8}" y="${Y(v)+4}" text-anchor="end">${v<0?'−'+Math.abs(v):v}%</text>`).join('');
 const dots=pts.map(p=>`<g class="pt" data-open="${p.o.kind}:${p.o.i}" tabindex="0" role="button" aria-label="${esc(p.name)}: ${STATES[p.o.st].w}, ${Math.round(p.o.a20)} of 100 rising, ${Math.abs(p.o.hi).toFixed(1)}% below its 1-year high" data-tip="${esc(p.name)} · ${STATES[p.o.st].w} · ${p.o.rising} of ${p.o.counted} rising · ${p.o.hi>=-0.05?'at its 1-yr high':Math.abs(p.o.hi).toFixed(1)+'% below its 1-yr high'}">${p.o.kind==='sector'&&HELD.has(p.o.i)?`<circle cx="${p.x}" cy="${p.y}" r="10" class="ring"/>`:''}<circle cx="${p.x}" cy="${p.y}" r="6.5" class="d-${p.o.st} dotc"/>${p.lb?`<text x="${p.lb.x+3}" y="${p.lb.y+p.lb.h*0.78}" class="lbl">${esc(p.name)}</text>`:''}</g>`).join('');
 return`<div class="chips">${SORDER.filter(k=>k!=='N'||c.N).map(k=>`<button type="button" class="chip${S.mapStates.has(k)&&c[k]?' on':''}${c[k]===0?' zero':''}" data-mapst="${k}" aria-pressed="${S.mapStates.has(k)&&!!c[k]}"${c[k]===0?' disabled title="None this week"':''}>${stDot(k)}${STATES[k].w} <span class="cn">${c[k]}</span></button>`).join('')}<span class="sp"></span>${S.show==='sectors'?`<button type="button" class="chip${mine?' on':''}" data-mapt="mine" aria-pressed="${mine}">${IC.wallet} Only my sectors</button>`:''}<button type="button" class="chip${S.mapNames?' on':''}" data-mapt="names" aria-pressed="${S.mapNames}">Names</button></div>
 <div class="mapw"><svg viewBox="0 0 ${W} ${H}" class="map${ph?' ph':''}" role="group" aria-label="Map of ${unit()[1]}"><rect x="${X(50)}" y="${pT}" width="${X(100)-X(50)}" height="${Y(-5)-pT}" class="qz g"/><rect x="${pL}" y="${Y(-15)}" width="${X(50)-pL}" height="${H-pB-Y(-15)}" class="qz r"/><text class="qt g" x="${W-pR-8}" y="${pT+16}" text-anchor="end">Rising and near its high</text><text class="qt r" x="${pL+8}" y="${H-pB-10}">Falling and far from its high</text>${grid}<text class="ax t" x="${pL}" y="${pT-8}">↓ Below its 1-year high</text><text class="ax t" x="${W-pR}" y="${H-6}" text-anchor="end">Out of every 100 of its stocks, how many are rising →</text>${ph?'':`<text class="ax t" x="${X(50)}" y="${pT-8}" text-anchor="middle">half rising</text>`}${dots}</svg></div>
 <p class="note">${hidden.length?`Names left off where dots sit close together: ${hidden.map(p=>`<button type="button" class="sname" data-open="${p.o.kind}:${p.o.i}">${esc(p.name)}</button>`).join(', ')}. `:''}${S.show==='sectors'?'A ring marks a sector you hold shares in. ':''}Select a dot to open its page.</p>`;
}
function p3time(rows){
 const n=WEEKS.length,cols=[];for(let k=0;k<n;k++){const m=moodAt(rows,k);cols.push({d:WEEKS[k],m,up:m.D+m.U+m.R,dn:m.L+m.B});}
 const last=cols[n-1],ago=cols[n-5];
 const months=cols.map((c,k)=>k===0||c.d.slice(5,7)!==cols[k-1].d.slice(5,7)?MON[+c.d.slice(5,7)-1]:'');
 const mu=Math.max(1,...cols.map(c=>c.up)),md=Math.max(1,...cols.map(c=>c.dn)),PH=isPhone()?180:230,tot=mu+md,px=v=>(v/tot*PH).toFixed(1)+'px';
 const uH=Math.round(mu/tot*PH),dH=Math.round(md/tot*PH);
 return`<p class="lead">${last.up===0?`<b>No ${unit()[0]} is turning up</b> at this week's close`:`<b>${last.up} turning up</b> at this week's close`}; ${last.dn} not rising. Four weeks ago it was ${ago.up} and ${ago.dn}.</p>
 <div class="legend">${['D','U','R'].map(k=>`<span class="lg">${stDot(k)}${STATES[k].w}</span>`).join('')}<span class="lsep">above the line</span>${['L','B'].map(k=>`<span class="lg">${stDot(k)}${STATES[k].w}</span>`).join('')}<span class="lsep">below</span><span class="lg zero"><i class="dot d-N"></i>No clear signal: not drawn</span></div>
 <div class="moodw"><div class="mood-ax" aria-hidden="true"><span style="height:${uH}px">${mu}<em>up</em></span><span style="height:${dH}px">${md}<em>not rising</em></span></div><div class="mood" role="list" aria-label="Weekly count of ${unit()[1]} by state for 6 months">${cols.map((c,k)=>{RT['mood-'+k]=weekTip(c.d,c.m);return`<div class="mc${k===n-1?' now':''}" role="listitem" tabindex="0" data-rt="mood-${k}" aria-label="Week to ${dmy(c.d)}: ${c.up} turning up, ${c.dn} not rising"><div class="mu" style="height:${uH}px">${['R','U','D'].map(s=>c.m[s]?`<i class="seg-${s}" style="height:${px(c.m[s])}"></i>`:'').join('')}</div><div class="md" style="height:${dH}px">${['L','B'].map(s=>c.m[s]?`<i class="seg-${s}" style="height:${px(c.m[s])}"></i>`:'').join('')}</div><em>${months[k]}</em></div>`}).join('')}</div></div>
 <p class="note">Point at a week for its counts. The state changes more slowly than the count of rising stocks, so ${aU()} can have many stocks rising and still read Below trend.</p>`;
}

/* ---------- 4 Price checks ---------- */
function p4(){
 const t=S.tab.p4;const names={grid:'Against other sectors',results:'Against results',next:'What happened next'};
 const sub={grid:'Each '+unit()[0]+' on both pages. Are its stocks turning up now (Sector Pulse)? Has it beaten the others over 6 months (Sector Rotation)?',results:`Is the price picture in step with the latest results? Results for Jul–Sep 2026 (Q2 FY27), against the market's typical company (revenue ${pc(RES.mkt[0])}, profit ${pc(RES.mkt[1])} on a year ago).`,next:'Where '+unit()[1]+' went next after each state, counted week by week over the last 6 months.'};
 const body=t==='grid'?p4grid():t==='results'?p4results():p4next();
 return`<section class="card sec" id="s-p4">${secHead(4,'Price checks','Three checks of the price picture: against Sector Rotation, against the latest results, and against history.',`<b class="tabname">${names[t]}.</b> ${sub[t]}`,vtabs('p4',[['grid','Against other sectors'],['results','Against results'],['next','What happened next']],t))}${body}</section>`;
}
function p4grid(){
 const rows=curRows(),[u1,u2]=unit();
 /* vertical axis: Sector Pulse, strongest at the top. horizontal axis: Sector Rotation, strongest on the right */
 const RW=[['R','Rising together','Turning up now'],['U','Bouncing back','Turning up now'],['L','Losing steam','Not rising now'],['B','Below trend','Not rising now']];
 if(rows.some(o=>o.st==='N'))RW.push(['N','No clear signal','Not rising now']);
 const CL=['BS','BG','AS','AG'];
 const inRow=(o,r)=>r==='U'?(o.st==='U'||o.st==='D'):o.st===r;
 const zone=(r,b)=>{const up=r==='R'||r==='U',a=BOXES[b].a;return up&&a?'cs':(!up&&!a)?'cw':'cm'};
 let strong=0,weak=0,weakHeld=0,mixed=0;rows.forEach(o=>{if(!o.co)return;const z=zone(o.st==='D'?'U':o.st,o.co);if(z==='cs')strong++;else if(z==='cw'){weak++;if(o.kind==='sector'&&HELD.has(o.i))weakHeld++;}else mixed++;});
 const sum=`${strong?`<b>${plural(strong,u1,u2)}</b> ${strong===1?'is':'are'} strong on both pages.`:`<b>No ${u1} is strong on both pages.</b>`} <b>${weak}</b> ${weak===1?'is':'are'} weak on both${S.show==='sectors'?` (${weakHeld} of them yours)`:''}, and ${mixed} read differently on each.${rows.some(o=>!o.co)?` ${rows.filter(o=>!o.co).length} not ranked.`:''}`;
 const N=4,all=!!S.open.p4all;
 if(S.p4list){const grp=[['cs','Strong on both pages','Turning up now and ahead over 6 months'],['cm','Mixed','The two pages disagree'],['cw','Weak on both pages','Not rising now and behind over 6 months']];
  const lists=grp.map(g=>rows.filter(o=>o.co&&zone(o.st==='D'?'U':o.st,o.co)===g[0]).sort((a,b)=>a.rk-b.rk));const L=5,mx=Math.max(...lists.map(a=>a.length));
  return`<p class="lead">${sum}</p><div class="ctrls"><span class="cl">Show as</span>${seg('p4list',[['0','Matrix'],['1','Strong, mixed, weak']],'1')}</div>${grp.some((g,k)=>!lists[k].length)?`<div class="smw0">${grp.filter((g,k)=>!lists[k].length).map(g=>`<span class="smw0i ${g[0]}"><b>${g[1]}</b> <b class="gc0">0</b><span class="faint">${g[2].charAt(0).toLowerCase()+g[2].slice(1)}: none this week</span></span>`).join('')}</div>`:''}<div class="smw${lists.filter(a=>a.length).length<3?' smw2':''}" style="--g:${lists.filter(a=>a.length).length||1}">${grp.map((g,k)=>{const a=lists[k];const n=all?mx:L;if(!a.length)return'';return`<div class="smwg ${g[0]}"><div class="smwh"><div><b>${g[1]}</b><span class="faint">${g[2]}</span></div><b class="gc">${a.length}</b></div><div class="smwl" style="--rows:${Math.min(n,mx)||1}">${a.length?a.slice(0,a.length===n+1?n+1:n).map(o=>`<div class="smwr">${secBtn(o)}<span class="faint">${STATES[o.st].w} · ${BOXES[o.co].w}</span></div>`).join(''):`<p class="smwe">None this week.</p>`}</div>${a.length>L+1&&!all?`<button type="button" class="smwx" data-more="p4all">+${a.length-L} more</button>`:''}</div>`}).join('')}</div>${mx>L+1?`<button type="button" class="morebtn" data-more="p4all">${dch(all)}${all?'Show fewer':'Show all in every group'}</button>`:''}`;}
 const maxIn=Math.max(...RW.flatMap(r=>CL.map(b=>rows.filter(o=>inRow(o,r[0])&&o.co===b).length)));const n=all?maxIn:N;
 const rowN=RW.map(r=>rows.filter(o=>inRow(o,r[0])&&o.co).length);
 const cells=RW.map((r,ri)=>`<div class="mx-rh${ri===1?' gap-after':''}${rowN[ri]?'':' rowe'}" style="grid-row:${ri+4}">${stPill(r[0],1)}<small>${r[0]==='U'?'incl. after a deep fall':r[2].toLowerCase()}</small></div>`+CL.map((b,ci)=>{const a=rows.filter(o=>inRow(o,r[0])&&o.co===b).sort((x,y)=>x.rk-y.rk);const z=zone(r[0],b);
  return`<div class="mx-c ${z}${a.length?'':' empty'}${rowN[ri]?'':' rowe'}${ri===1?' gap-after':''}${ci===1?' gap-right':''}" style="grid-row:${ri+4};grid-column:${ci+3}" data-tip="${STATES[r[0]].w} now · ${BOXES[b].w} over 6 months: ${a.length} ${a.length===1?u1:u2}"><b class="mx-n">${a.length}</b>${a.length?`<div class="mx-l" style="--rows:${Math.min(n,Math.max(1,maxIn))}">${a.slice(0,a.length===n+1?n+1:n).map(o=>`<span class="gn" data-tip="${esc(o.name)}: ${STATES[o.st].w} · ${BOXES[o.co].w} · #${o.rk}">${secBtn(o)}</span>`).join('')}</div>${a.length>n+1?`<button type="button" class="mx-more" data-more="p4all">+${a.length-n} more</button>`:''}`:'<span class="none">none</span>'}</div>`}).join('')).join('');
 const nR=RW.length;
 return`<p class="lead">${sum}</p><div class="ctrls"><span class="cl">Show as</span>${seg('p4list',[['0','Matrix'],['1','Strong, mixed, weak']],'0')}<span class="sp"></span><span class="legend"><span class="lg"><i class="sw cs"></i>Strong on both</span><span class="lg"><i class="sw cm"></i>Mixed</span><span class="lg"><i class="sw cw"></i>Weak on both</span></span></div>
 <div class="tw wide"><div class="mtx" style="--nr:${nR}">
  <div class="mx-x" style="grid-row:1;grid-column:3/7"><span class="mx-xe">Weaker</span><span class="mx-xarr" aria-hidden="true"></span><span class="mx-xt">Sector Rotation · 6 months</span><span class="mx-xarr end" aria-hidden="true"></span><span class="mx-xe">Stronger</span></div>
  <div class="mx-g" style="grid-row:2;grid-column:3/5">Behind the average over 6 months</div><div class="mx-g" style="grid-row:2;grid-column:5/7">Ahead of the average over 6 months</div>
  ${CL.map((b,ci)=>`<div class="mx-ch${ci===1?' gap-right':''}" style="grid-row:3;grid-column:${ci+3}"><span class="bxh bx-${b}">${BOXES[b].ic} ${BOXES[b].w}</span>${tipI(BOXES[b].m)}</div>`).join('')}
  <div class="mx-y" style="grid-row:4/${nR+4}"><span class="mx-yarr" aria-hidden="true"></span><span class="mx-yt">Sector Pulse · now</span><span class="mx-ye top">Turning up</span><span class="mx-ye bot">Not rising</span></div>
  ${cells}
 </div></div>
 ${maxIn>N+1?`<button type="button" class="morebtn" data-more="p4all">${dch(all)}${all?'Show fewer in each box':`Show every ${u1} in each box`}</button>`:''}
 <p class="note">Up the side: Sector Pulse, are its stocks turning up now? Across the top: Sector Rotation, has it beaten the average ${u1} over 6 months, and is it still gaining? Top right is strong on both pages; bottom left is weak on both. ${S.show==='sectors'?'The wallet marks your sectors.':''}</p>`;
}

function resultsOf(o){const names=o.kind==='industry'?[o.name]:o.inds;return names.map(n=>({n,r:RESI[n]})).filter(x=>x.r&&x.r.v).sort((a,b)=>b.r.n-a.r.n)}
const RV={A:['Ahead','rv-a'],I:['In line','rv-i'],B:['Behind','rv-b']};
function readTogether(o,rs){const weak=!STATES[o.st].up;const a=rs.filter(x=>x.r.v==='A').length,b=rs.filter(x=>x.r.v==='B').length,i=rs.length-a-b;let res=!rs.length?null:a>b&&a>=i?'A':b>a&&b>=i?'B':a===0&&b===0?'I':'M';
 if(res==null)return['No results yet','rt-n'];if(res==='M')return['Mixed by industry','rt-m'];if(res==='I')return[weak?'Price weak, results in line':'Price strong, results in line','rt-m'];
 if(weak)return res==='A'?['Price weak, results ahead','rt-pa']:['Both behind','rt-bb'];return res==='A'?['Both ahead','rt-aa']:['Price strong, results behind','rt-sb']}
/* ---------- shared: price against results table (both pages) ---------- */
const RT_CATS_P=['Price weak, results ahead','Price weak, results in line','Both ahead','Both behind','Price strong, results behind','Mixed by industry','No results yet'];
const RT_CATS_R=['Price behind, results ahead','Price behind, results in line','Both ahead','Both behind','Price ahead, results behind','Mixed by industry','No results yet'];
function rtOf(o,rs,isRot){const strong=isRot?BOXES[o.co].a:STATES[o.st].up;const a=rs.filter(x=>x.r.v==='A').length,b=rs.filter(x=>x.r.v==='B').length,i=rs.length-a-b;const res=!rs.length?null:a>b&&a>=i?'A':b>a&&b>=i?'B':a===0&&b===0?'I':'M';
 const W=isRot?['Price behind','Price ahead']:['Price weak','Price strong'];
 if(res==null)return['No results yet','rt-n',6];if(res==='M')return['Mixed by industry','rt-m',5];if(res==='I')return[(strong?W[1]:W[0])+', results in line','rt-m',1];
 if(!strong)return res==='A'?[W[0]+', results ahead','rt-pa',0]:['Both behind','rt-bb',3];return res==='A'?['Both ahead','rt-aa',2]:[W[1]+', results behind','rt-sb',4]}
const wavg=(rs,k)=>{const n=rs.reduce((t,x)=>t+x.r.n,0);return n?rs.reduce((t,x)=>t+x.r[k]*x.r.n,0)/n:null};
function resultsTable(isRot){
 const pre=isRot?'r5':'p4';const rows=(isRot?rkRows():curRows()).map(o=>{const rs=resultsOf(o);return{o,rs,rt:rtOf(o,rs,isRot),rev:wavg(rs,'rev'),pro:wavg(rs,'pro')}});
 const cats=(isRot?RT_CATS_R:RT_CATS_P);const cnt={};rows.forEach(r=>cnt[r.rt[0]]=(cnt[r.rt[0]]||0)+1);
 const f=S[pre+'rf']||'all';const isS=S.show==='sectors';
 let a=rows.filter(r=>f==='all'||(f==='mine'?r.o.kind==='sector'&&HELD.has(r.o.i):r.rt[0]===f));
 a=doSort(pre+'r',a,{n:r=>r.o.name,pr:r=>isRot?-r.o.rk:r.o.a20,rev:r=>r.rev,pro:r=>r.pro,rt:r=>-r.rt[2]},(x,y)=>((y.o.kind==='sector'&&HELD.has(y.o.i))-(x.o.kind==='sector'&&HELD.has(x.o.i)))||(isRot?x.o.rk-y.o.rk:y.o.a20-x.o.a20));
 const n=S.open[pre+'rall']?a.length:8;const M=RES.mkt;
 const numc=(v,m)=>v==null?'<td class="num faint">–</td>':`<td class="num"><span class="nb">${bar(Math.min(Math.abs(v),60),60,v>=m?'g':v<0?'r':'')}<span class="${v<0?'dn':''}">${pc(v)}</span></span></td>`;
 if(isPhone()){const catsP=cats.filter(c=>cnt[c]);
  const cards=a.slice(0,n).map(r=>{const k=pre+'x'+r.o.kind+r.o.i;const show=S.open[k]?r.rs:r.rs.slice(0,3);const extra=r.rs.length-show.length;
   const price=isRot?`${bxPill(r.o.co,1)}<span class="faint">#${r.o.rk} of ${isS?SEC.length:rkRows().length}</span>`:`${stPill(r.o.st,1)}<span class="faint">${r.o.rising} of ${r.o.counted} rising</span>`;
   return`<div class="rcard"><div class="rch">${secBtn(r.o)}<span class="rt ${r.rt[1]}">${r.rt[0]}</span></div><div class="rcp">${price}</div>${show.length?show.map(x=>`<div class="rci"><div class="rcn">${esc(x.n)} <span class="faint nw">· ${x.r.n} cos</span></div><div class="rcv"><span class="faint">Revenue</span> <b class="${x.r.rev<0?'dn':x.r.rev>=M[0]?'up':''}">${pc(x.r.rev)}</b><span class="faint">Profit</span> <b class="${x.r.pro<0?'dn':x.r.pro>=M[1]?'up':''}">${pc(x.r.pro)}</b><span class="rv ${RV[x.r.v][1]}">${RV[x.r.v][0]}</span></div></div>`).join(''):'<p class="faint sm">No results with numbers yet.</p>'}${r.rs.length>3?`<button type="button" class="moreco" data-more="${k}">${dch(S.open[k])}${S.open[k]?'Show fewer industries':`${extra} more ${extra===1?'industry':'industries'}`}</button>`:''}</div>`}).join('');
  return`<div class="chips">${chip(pre+'rf','all','All',rows.length,f==='all')}${isS?chip(pre+'rf','mine','My sectors',rows.filter(r=>HELD.has(r.o.i)).length,f==='mine'):''}</div><div class="chips rch2b"><span class="cl">Read together</span>${catsP.map(c=>chip(pre+'rf',c,c,cnt[c],f===c)).join('')}</div><p class="faint sm rcm">Market's typical company, Jul–Sep 2026: revenue ${pc(M[0])}, profit ${pc(M[1])}.</p><div class="rcards">${cards||'<p class="empty">None with this filter.</p>'}</div>${more(pre+'rall',8,a.length,`Show all ${a.length}`)}`;}
 const body=a.slice(0,n).map(r=>{const k=pre+'x'+r.o.kind+r.o.i;const show=S.open[k]?r.rs:r.rs.slice(0,3);const extra=r.rs.length-show.length;const span=Math.max(1,show.length)+(r.rs.length>3?1:0);
  const priceCell=isRot?`${bxPill(r.o.co,1)}<div class="sub2">#${r.o.rk} of ${isS?SEC.length:rkRows().length}</div>`:`${stPill(r.o.st,1)}<div class="sub2">${r.o.rising} of ${r.o.counted} rising</div>`;
  const head=`<td rowspan="${span}" class="rs-sec"><div class="c1">${secBtn(r.o)}</div>${r.o.kind==='industry'?`<div class="sub2 xi2">${esc(r.o.sector)}</div>`:''}</td><td rowspan="${span}" class="rs-pr">${priceCell}</td>`;
  const tail=`<td rowspan="${span}" class="sl rs-rt c"><span class="rt ${r.rt[1]}">${r.rt[0]}</span></td>`;
  if(!show.length)return`<tr class="rs-first rs-last">${head}<td class="sl faint" colspan="4">No results with numbers yet</td>${tail}</tr>`;
  return show.map((x,ix)=>`<tr class="${ix===0?'rs-first':''}${ix===show.length-1&&r.rs.length<=3?' rs-last':''}">${ix===0?head:''}<td class="sl rin2">${esc(x.n)} <span class="faint nw" data-tip="${x.r.n} companies reported">· ${x.r.n} cos</span></td>${numc(x.r.rev,M[0])}${numc(x.r.pro,M[1])}<td class="c"><span class="rv ${RV[x.r.v][1]}">${RV[x.r.v][0]}</span></td>${ix===0?tail:''}</tr>`).join('')+(r.rs.length>3?`<tr class="rs-last"><td class="sl" colspan="4"><button type="button" class="moreco" data-more="${k}">${dch(S.open[k])}${S.open[k]?'Show fewer industries':`${extra} more ${extra===1?'industry':'industries'}`}</button></td></tr>`:'');}).join('');
 const catsN=cats.filter(c=>cnt[c]);const split=catsN.length>5;
 return`<div class="chips${split?' rch2':''}">${chip(pre+'rf','all','All',rows.length,f==='all')}${isS?chip(pre+'rf','mine','My sectors',rows.filter(r=>HELD.has(r.o.i)).length,f==='mine'):''}${split?'</div><div class="chips rch2b">':'<span class="chsep"></span>'}<span class="cl">Read together</span>${catsN.map(c=>chip(pre+'rf',c,c,cnt[c],f===c)).join('')}</div>
 <div class="tw wide"><table class="tbl rtab"><colgroup><col style="width:19%"><col style="width:14%"><col style="width:23%"><col style="width:10.5%"><col style="width:10.5%"><col style="width:8%"><col style="width:15%"></colgroup><thead><tr class="grp"><th colspan="2">${isRot?'Price: its box today':'Price: its state now'}</th><th colspan="4" class="sl">Results, Jul–Sep 2026 (Q2 FY27) · market's typical company: revenue ${pc(M[0])}, profit ${pc(M[1])}</th><th class="sl"></th></tr><tr>${sortTh(pre+'r','n',unit()[0][0].toUpperCase()+unit()[0].slice(1))}${sortTh(pre+'r','pr',isRot?'Box and rank':'State and stocks rising',isRot?'Sort by rank':'Sort by share of stocks rising')}<th scope="col" class="sl">Industry${tipI('Up to three industries, largest first. "cos" is the number of companies that reported.')}</th>${sortTh(pre+'r','rev','Revenue growth','Year on year, the typical (middle) company. For a sector, sorting uses its industries weighted by companies.','num')}${sortTh(pre+'r','pro','Profit growth','Year on year, the typical (middle) company. Green bar: above the market\'s typical company.','num')}<th scope="col" class="c">Vs market${tipI('Ahead, In line or Behind the market\'s typical company.')}</th>${sortTh(pre+'r','rt','Read together','The price picture and the results, side by side. It is not a reason to act.','sl c')}</tr></thead><tbody>${body||'<tr><td colspan="7" class="empty">None with this filter.</td></tr>'}</tbody></table></div>${more(pre+'rall',8,a.length,`Show all ${a.length}`)}`;
}
function p4results(){return resultsTable(false)+`<p class="note">Price weak means Below trend or Losing steam. Your sectors come first. The two sides are read as they stand; it is not a reason to act.</p>`}

function p4next(){
 const rows=curRows(),c=countSt(rows);
 const cyc=[['B','Most stocks have fallen; no bounce yet.'],['U','Most stocks turned up together after a fall. Includes after a deep fall.'],['R','Most stocks are above their short, medium and longer trend.'],['L','A bounce or rise is losing support.']];
 const cards=cyc.map((x,k)=>`${k?'<span class="arr">→</span>':''}<button type="button" class="cyc${S.p4nextSt===x[0]?' on':''}" data-nst="${x[0]}">${stPill(x[0],1)}<b>${x[0]==='U'?c.U+c.D:c[x[0]]}</b><span>${x[1]}</span></button>`).join('');
 /* transitions from weekly series */
 const st=S.p4nextSt,tr={},runs=[];let entered=0;
 rows.forEach(o=>{const w=o.wk;let n=0;for(let k=0;k<w.length;k++){const s=w[k]==='D'&&st==='U'?'U':w[k];const p=k?(w[k-1]==='D'&&st==='U'?'U':w[k-1]):null;if(s===st){if(p!==st&&k>0)entered++;n++;}else if(p===st){tr[w[k]]=(tr[w[k]]||0)+1;if(n)runs.push(n);n=0;}}});
 runs.sort((a,b)=>a-b);const med=runs.length?runs[Math.floor(runs.length/2)]:null;const left=Object.values(tr).reduce((a,b)=>a+b,0);
 const outs=Object.entries(tr).sort((a,b)=>b[1]-a[1]).map(([k,v])=>`<div class="tr"><span class="arr">→</span>${stPill(k,1)}${bar(v,Math.max(...Object.values(tr)),'')}<b class="num">${v}</b><span class="faint">${Math.round(v/left*100)}%</span></div>`).join('');
 return`<div class="cycle">${cards}<span class="arr back" title="Most sectors go round these four stages">↺</span></div>
 <div class="nextbox"><p class="lead"><b>${STATES[st].w}</b> · entered ${plural(entered,'time')} in 6 months · usually stayed ${med?`about ${plural(med,'week')}`:'–'} · ${left} moved on, to:</p>${outs||'<p class="empty">No moves out of this state in the last 6 months.</p>'}</div>
 <p class="note">Counted over ${rows.length} ${unit()[1]} and ${WEEKS.length} weekly closes. The cycle is a map, not a timetable: many bounces fade before the next stage.</p>`;
}

/* ---------- 5 Inside a sector ---------- */
function p5(n=5,isRot){
 const s=SEC[S.pickSec],list=TOP[s.i],sub=SUB[s.i];
 const subs=sub[0];const f=S.p5f,sf=S.pickSub;
 let a=list.map((x,k)=>({k,name:x[0],ind:subs[x[1]]?subs[x[1]][0]:'',ret:x[2],peer:x.peer,size:x[4],prism:x[5],st:x[6],lt:x[7]}));
 const cnt={all:a.length,lead:a.filter(x=>x.peer==='A').length,prism:a.filter(x=>x.prism>=65).length,tech:a.filter(x=>x.st>20&&x.lt>20).length};
 const zf=S.p5z||'all';const zc={L:a.filter(x=>x.size==='L').length,M:a.filter(x=>x.size==='M').length,S:a.filter(x=>x.size==='S').length};
 a=a.filter(x=>(sf==='all'||x.ind===sf)&&(zf==='all'||x.size===zf)&&(f==='all'||(f==='lead'&&x.peer==='A')||(f==='prism'&&x.prism>=65)||(f==='tech'&&x.st>20&&x.lt>20)));
 a=doSort('p5',a,{n:x=>x.name,r:x=>x.ret,p:x=>({A:0,I:1,G:2,'-':3})[x.peer],f:x=>x.prism,s:x=>x.st,l:x=>x.lt},(x,y)=>(y.ret??-1e9)-(x.ret??-1e9));
 const nn=S.open.p5all?a.length:6;const maxR=Math.max(...a.map(x=>Math.abs(x.ret||0)),1);
 const order=SEC.map(o=>o.i);const pos=order.indexOf(s.i);const prev=SEC[order[(pos-1+order.length)%order.length]],next=SEC[order[(pos+1)%order.length]];
 const opts=SEC.map(o=>`<option value="${o.i}"${o.i===s.i?' selected':''}>${esc(o.name)} · ${isRot&&o.co?BOXES[o.co].w:STATES[o.st].w}</option>`).join('');
 const sizeW={S:'Small',M:'Mid',L:'Large'};
 return`<section class="card sec" id="s-${isRot?'r6':'p5'}">${secHead(n,'Inside a sector: its strongest stocks','The 12 stocks with the best 6-month return in the sector, how each compares with its peers, its Prism Fundamental score and its technicals.',byNote()+'The 12 strongest stocks over 6 months in a sector. A list to start research from, not a recommendation.')}
 <div class="pbar" role="toolbar" aria-label="Choose a sector">
  <div class="pnav2"><button type="button" class="stepb" data-step="${prev.i}" aria-label="Previous sector: ${esc(prev.name)}"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m15 6-6 6 6 6"/></svg></button><span class="selw big"><select id="pickSec" data-pick="sec" aria-label="Sector">${opts}</select>${IC.chev}</span><button type="button" class="stepb" data-step="${next.i}" aria-label="Next sector: ${esc(next.name)}"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg></button><span class="faint sm pos">${pos+1} of ${order.length}</span></div>
  <div class="pbar-r">${isRot?bxPill(s.co,1)+stPill(s.st,1):stPill(s.st,1)+bxPill(s.co,1)}<span class="rkb" data-tip="Rank on Sector Rotation">#${s.rk}</span>${wal(s.i)}<span class="sp"></span><span class="pbtns"><button class="btn sm" type="button" data-alert="sector:${s.i}">${IC.bell} Alert me</button><button class="btn sm ghost" type="button" data-open="sector:${s.i}">Sector page →</button></span></div>
 </div>
 <div class="kstats kc">
  <div><span>Stocks rising</span><b>${s.rising} of ${s.counted}</b><em>${Math.round(s.a20)}% of its stocks</em></div>
  ${isRot&&s.co?`<div><span>${BOXES[s.co].w}</span><b>${wkTxt(s)}</b><em>${BUSUAL[s.co]?'usually about '+BUSUAL[s.co]:'in this box'}</em></div>`:`<div><span>${STATES[s.st].w}</span><b>${plural(s.wks,'week')}</b><em>${USUAL[s.st]?'usually about '+USUAL[s.st]:'in this state'}</em></div>`}
  <div><span>Below 1-yr high</span><b>${s.hi>=-0.05?'At its high':Math.abs(s.hi).toFixed(1)+'%'}</b><em>equal weight</em></div>
  <div><span>Counted${tipI(`${sub[2]} of its listed stocks are left out because they are too small, too thinly traded or too recently listed. The list is reviewed on the first trading day of each month.`)}</span><b>${s.counted} of ${s.listed}</b><em>${subs.length>1?plural(subs.length,'sub-industry','sub-industries'):'1 sub-industry'}</em></div>
 </div>
 <div class="fbar"><div class="chips"><span class="cl">Show</span>${chip('p5f','all','All',cnt.all,f==='all')}${chip('p5f','lead','Leaders',cnt.lead,f==='lead')}${chip('p5f','prism','Prism: Healthy or Strong',cnt.prism,f==='prism')}${chip('p5f','tech','Technical: rising on both',cnt.tech,f==='tech')}<span class="chsep"></span><span class="chgrp"><span class="cl">Size</span>${chip('p5z','all','All',null,zf==='all')}${[['L','Large'],['M','Mid'],['S','Small']].filter(z=>zc[z[0]]).map(z=>chip('p5z',z[0],z[1],zc[z[0]],zf===z[0])).join('')}</span></div>${subs.length>1?`<span class="fsub"><label class="cl" for="pickSub">Sub-industry</label><span class="selw sm"><select id="pickSub" data-pick="sub"><option value="all">All (${list.length})</option>${subs.map(x=>{const k=list.filter(y=>subs[y[1]]&&subs[y[1]][0]===x[0]).length;return`<option value="${esc(x[0])}"${sf===x[0]?' selected':''}${k?'':' disabled'}>${esc(x[0])} (${k})</option>`}).join('')}</select>${IC.chev}</span></span>`:''}</div>
 <div class="tw"><table class="tbl t-p5"><colgroup><col style="width:25%"><col style="width:14%"><col style="width:12%"><col style="width:16%"><col style="width:16.5%"><col style="width:16.5%"></colgroup><thead><tr class="grp"><th></th><th colspan="2" class="sl">Price, 6 months</th><th colspan="3" class="sl">Scores today</th></tr><tr>${sortTh('p5','n','Company')}${sortTh('p5','r','Return','Price change over 6 months.','num sl')}${sortTh('p5','p','Against its peers','Leader, In line or Laggard against its own sub-industry over 6 months.','c')}${sortTh('p5','f','Prism Fundamental','0 to 100, from filings: business, valuation, quality and risk.','sl c')}${sortTh('p5','s','Short-term technical','−100 to +100, over 5 to 20 sessions. Above +20 is an uptrend, below −20 a downtrend.','c')}${sortTh('p5','l','Long-term technical','−100 to +100, over 6 to 18 months.','c')}</tr></thead><tbody>${a.slice(0,nn).map(x=>`<tr${S.hl===x.name?' class="hlrow"':''}><td>${coBtn(x.name,s.i)}<div class="sub2">${esc(x.ind)}${x.size?` · ${sizeW[x.size]} cap`:''}</div></td><td class="num sl">${x.ret==null?'<span class="faint">no 6-month price yet</span>':`<span class="rbar">${bar(Math.abs(x.ret),maxR,x.ret>=0?'g':'r')}<b class="${x.ret>=0?'up':'dn'}">${pc(x.ret)}</b></span>`}</td><td class="c">${peerTag(x.peer)}</td><td data-l="Prism" class="sl c">${prismCell(x.prism)}</td><td data-l="Short-term" class="c">${trendCell(x.st,'Short-term')}</td><td data-l="Long-term" class="c">${trendCell(x.lt,'Long-term')}</td></tr>`).join('')||'<tr><td colspan="6" class="empty">No stock matches these filters.</td></tr>'}</tbody></table></div>
 ${more('p5all',6,a.length,`Show all ${a.length}`)}
 <p class="note">The strongest 12 of its ${s.counted} counted stocks by 6-month return. Each company name opens its company report in a new tab.</p>
 </section>`;
}

/* ---------- 6 Standout stocks ---------- */
function p6(n=6){
 const f=S.p6f,sf=S.p6s??'all';const mine=FLAGS.filter(x=>HELD.has(x.sec));
 let a=FLAGS.filter(x=>(f==='all'||(f==='mine'?HELD.has(x.sec):x.tier===f))&&(sf==='all'||x.sec===+sf));
 a=doSort('p6',a,{n:x=>x.name,s:x=>SEC[x.sec].name,t:x=>x.tier==='Strong'?0:1,a:x=>x.ago,ss:x=>SORDER.indexOf(SEC[x.sec].st),h:x=>-SEC[x.sec].hi},(x,y)=>x.ago-y.ago);
 const nn=S.open.p6all?a.length:8;const secs=[...new Set(FLAGS.map(x=>x.sec))].sort((x,y)=>SEC[x].name.localeCompare(SEC[y].name));
 return`<section class="card sec" id="s-p6">${secHead(n,'Standout stocks in weak sectors','A stock at a new 1-year closing high while its own sector is still well below its high.',byNote()+'Stocks at a new 1-year high while their own sector is still well below its high.',why('p6why'))}
 ${whyBody('p6why','When most of a sector is down, a stock that keeps making new highs is showing strength of its own. It is a place to start your research, not a signal to act on. Read it with the company\'s Prism Fundamental score: a price flag says nothing about the business.')}
 <div class="chips"><span class="cl">Show</span>${chip('p6f','all','All',FLAGS.length,f==='all')}${chip('p6f','Strong','Strong',FLAGS.filter(x=>x.tier==='Strong').length,f==='Strong')}${chip('p6f','Early','Early',FLAGS.filter(x=>x.tier==='Early').length,f==='Early')}${chip('p6f','mine','In my sectors',mine.length,f==='mine')}<span class="chsep"></span><span class="fsub"><label class="cl" for="p6sec">Sector</label><span class="selw sm"><select id="p6sec" data-pick="p6s"><option value="all">All sectors (${secs.length})</option>${secs.map(i=>`<option value="${i}"${String(sf)===String(i)?' selected':''}>${esc(SEC[i].name)} (${FLAGS.filter(x=>x.sec===i).length})</option>`).join('')}</select>${IC.chev}</span></span></div>
 <div class="tw"><table class="tbl t-p6"><colgroup><col style="width:27%"><col style="width:13%"><col style="width:15%"><col style="width:23%"><col style="width:10%"><col style="width:12%"></colgroup><thead><tr class="grp"><th colspan="3">The stock</th><th colspan="3" class="sl">Its sector</th></tr><tr>${sortTh('p6','n','Company')}${sortTh('p6','t','How strong','Strong: a new 1-year high in a sector that is well below its own high. Early: the same, in a sector closer to its high or with fewer stocks counted.','c')}${sortTh('p6','a','New 1-year high','When it last closed at a 1-year high. Sessions are trading days.','c')}${sortTh('p6','s','Sector','','sl')}${sortTh('p6','ss','State','Its sector\'s state on Sector Pulse.','c')}${sortTh('p6','h','Below 1-yr high','How far its sector is from its own 1-year high.','num')}</tr></thead><tbody>${a.slice(0,nn).map(x=>{const s=SEC[x.sec];return`<tr><td>${coBtn(x.name,x.sec)}</td><td class="c"><span class="tier ${x.tier==='Strong'?'t-s':'t-e'}">${x.tier}</span></td><td class="num-l c">${x.ago===0?'<b>Today</b>':x.ago===1?'1 session ago':x.ago+' sessions ago'}</td><td class="sl">${secBtn(s)}</td><td class="c">${stPill(s.st,1)}</td><td class="num" data-l="Sector below its 1-yr high">${Math.abs(s.hi).toFixed(1)}%</td></tr>`}).join('')||'<tr><td colspan="6" class="empty">None with these filters.</td></tr>'}</tbody></table></div>
 ${more('p6all',8,a.length,`Show the other ${a.length-8} standout stocks`)}
 </section>`;
}
