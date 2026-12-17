/* ===== FinLit Sector Pulse + Sector Rotation preview — core, data and shared pieces ===== */
'use strict';
const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const NAMEFIX={'Oil Gas & Consumable Fuels':'Oil, Gas & Consumable Fuels','Media Entertainment & Publication':'Media, Entertainment & Publication','Paper Forest & Jute Products':'Paper, Forest & Jute Products'};
const dn=n=>NAMEFIX[n]||n;
const f1=v=>v==null?'–':(Math.round(v*10)/10).toFixed(1);
const sgn=(v,d=1)=>v==null?'–':(v>0?'+':v<0?'−':'')+Math.abs(v).toFixed(d);
const pc=(v,d=1)=>v==null?'–':sgn(v,d)+'%';
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const dmy=s=>{const [y,m,d]=s.split('-').map(Number);return d+' '+MON[m-1]+(y!==2026?' '+y:'')};
const dm=s=>{const [y,m,d]=s.split('-').map(Number);return d+' '+MON[m-1]};
/* weekly closes: one label was a Sunday (8 Nov) — show the Friday close */
const WEEKFIX={'2026-11-08':'2026-11-06'};
const wkd=s=>WEEKFIX[s]||s;

/* ---------- states (Sector Pulse) ---------- */
const STATES={
 D:{w:'Bouncing back after a deep fall',s:'Deep-fall bounce',ic:'⤴',m:'The same broad bounce, but after a deep fall in which almost every stock hit a new low.',up:1},
 U:{w:'Bouncing back',s:'Bouncing back',ic:'↗',m:'After a fall, most of its stocks turned up together within a few days. The first sign of a recovery; it can still fade.',up:1},
 R:{w:'Rising together',s:'Rising together',ic:'↑',m:'Most of its stocks are above their short, medium and longer trend. The rise is broad, not carried by a few names.',up:1},
 L:{w:'Losing steam',s:'Losing steam',ic:'↘',m:'A bounce or rise has lost support: fewer of its stocks are still rising.',up:0},
 B:{w:'Below trend',s:'Below trend',ic:'↓',m:'Most of its stocks have fallen below their trend, and no broad bounce has followed yet.',up:0},
 N:{w:'No clear signal',s:'No clear signal',ic:'·',m:'No fall, bounce or broad rise: its stocks are not moving together.',up:0}
};
const SORDER=['D','U','R','L','B','N'];
const stPill=(k,sm)=>k&&STATES[k]?`<span class="pill st-${k}${sm?' sm':''}" data-tip="${esc(STATES[k].w+': '+STATES[k].m)}"><i class="pi">${STATES[k].ic}</i>${STATES[k].w}</span>`:'<span class="pill none">–</span>';
const stDot=k=>`<i class="dot d-${k}"></i>`;

/* ---------- boxes (Sector Rotation) ---------- */
const BOXES={
 AG:{w:'Ahead and gaining',ic:'↗',m:'Ahead of the average sector over 6 months, and still gaining on it over the last month.',a:1,g:1},
 AS:{w:'Ahead but slowing',ic:'→',m:'Ahead of the average sector over 6 months, but behind it over the last month.',a:1,g:0},
 BG:{w:'Behind but gaining',ic:'↑',m:'Behind the average sector over 6 months, but ahead of it over the last month.',a:0,g:1},
 BS:{w:'Behind and slowing',ic:'↘',m:'Behind the average sector over 6 months, and still losing ground over the last month.',a:0,g:0}
};
const BORDER=['BG','AG','AS','BS']; /* the order sectors usually move through: clockwise */
const boxOf=(s6,lm)=>s6==null||lm==null?null:(s6>=0?'A':'B')+(lm>=0?'G':'S');
const bxPill=(k,sm)=>k&&BOXES[k]?`<span class="pill bx-${k}${sm?' sm':''}" data-tip="${esc(BOXES[k].w+': '+BOXES[k].m)}"><i class="pi">${BOXES[k].ic}</i>${BOXES[k].w}</span>`:'<span class="pill none">Not ranked</span>';

/* ---------- peers, prism, technicals ---------- */
const PEER={A:['Leader','pr-a','Better than most of its sub-industry peers over 6 months'],I:['In line','pr-i','About the same as its sub-industry peers over 6 months'],G:['Laggard','pr-g','Behind most of its sub-industry peers over 6 months'],'-':['No label','pr-n','Too few peers in its sub-industry to compare']};
const peerTag=c=>{const p=PEER[c]||PEER['-'];return`<span class="ptag ${p[1]}" data-tip="${p[0]}: ${p[2]}. It compares the stock with its own sub-industry, so a big riser can still be In line when its peers rose as much.">${p[0]}</span>`};
const prismBand=v=>v==null?null:v>=80?['Strong','ps-s']:v>=65?['Healthy','ps-h']:v>=50?['Average','ps-a']:v>=35?['Weak','ps-w']:['Poor','ps-p'];
const prismCell=v=>{if(v==null)return'<span class="pscore none">Not rated</span>';const b=prismBand(v);const r=13,c=2*Math.PI*r;return`<span class="pscore ${b[1]}" data-tip="Prism Fundamental ${v} of 100: ${b[0]}. Built from filings: business, valuation, quality and risk."><svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="${r}" fill="none" stroke="var(--ring-track)" stroke-width="3"/><circle cx="16" cy="16" r="${r}" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-dasharray="${(c*v/100).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 16 16)"/></svg><b>${v}</b><span>${b[0]}</span></span>`};
const TW=v=>v>=50?['Strong uptrend','up s']:v>20?['Uptrend','up']:v>=-20?['Sideways','flat']:v>-50?['Downtrend','dn']:['Strong downtrend','dn s'];
const trendCell=(v,lbl)=>{if(v==null)return'<span class="tcell none">–</span>';const t=TW(v),r=13,c=2*Math.PI*r,f=Math.max(.06,Math.min(1,Math.abs(v)/100));const flip=v<0?' transform="translate(32 0) scale(-1 1)"':'';const n=(v>0?'+':v<0?'−':'')+Math.abs(v);return`<span class="tcell ${t[1]}" data-tip="${lbl} technical: ${t[0]} (${n} on a −100 to +100 scale)"><span class="tring"><svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="${r}" fill="var(--tr-bg)" stroke="var(--ring-track)" stroke-width="3"/><g${flip}><circle cx="16" cy="16" r="${r}" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-dasharray="${(c*f).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 16 16)"/></g></svg><b class="${n.length>3?'l4':''}">${n}</b></span><span class="tww">${t[0]}</span></span>`};

/* ---------- icons ---------- */
const IC={
 wallet:'<svg class="wal" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-label="You hold shares in this"><rect x="3" y="6" width="18" height="14" rx="2.5"/><path d="M3 10h18M16 15h2"/><path d="M6 6l9-3 2 3"/></svg>',
 info:'<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9.5"/><path d="M12 11v6M12 7.5v.5"/></svg>',
 bell:'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/></svg>',
 chev:'<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="m6 9 6 6 6-6"/></svg>',
 search:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
 x:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M6 6l12 12M18 6 6 18"/></svg>',
 ext:'<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>'
};
const dch=o=>`<span class="dch${o?' up':''}" aria-hidden="true"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg></span>`;
const rch=o=>`<span class="rch${o?' open':''}" aria-hidden="true"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg></span>`;
const inr=v=>v>=1e7?'₹'+(v/1e7).toFixed(2)+' Cr':v>=1e5?'₹'+(v/1e5).toFixed(2)+' L':'₹'+Math.round(v).toLocaleString('en-IN');
const tipI=(t,lbl='More about this')=>`<button class="ib" type="button" aria-label="${esc(lbl)}" data-tip="${esc(t)}">${IC.info}</button>`;

/* ---------- data ---------- */
const LAST='2026-12-15';
const SEC=D1.sectors.rows.map((r,i)=>{const o={i,kind:'sector',name:dn(r[0]),raw:r[0],slug:r[1],st:r[3],counted:r[4],listed:r[5],a9:r[6],a20:r[7],a50:r[8],hi:r[9],thS:r[10],thT:r[11],thD:r[12],held:r[13],wk:r[14],ri:r[15],pc:r[17]||'BS',cs:r[18],wc:r[19],rkApi:r[20],r1:r[21],r4:r[22],best:r[23],worst:r[24],s6:r[25],lm:r[26],tail:r[27],inds:r[28].split('|').map(dn)};
 if(o.slug==='healthcare'&&o.thD==='2025-04-15'){o.thD='2026-04-15';o.thS=166;} /* D-04 */
 o.co=boxOf(o.s6,o.lm); return o;});
/* re-rank 1..19 (the live list had a duplicate CHEMICALS at 15) */
SEC.slice().sort((a,b)=>a.rkApi-b.rkApi).forEach((s,k)=>{s.rk=k+1;s.was4=Math.max(1,Math.min(SEC.length,s.rk+(s.r4||0)));});
/* boxes follow one rule everywhere: 6-month and last-month return against the average. Last week's box, a change this week
   and weeks in the box all come from the same 8 weekly closes, so every section agrees (live mixes in its own labels: K-03) */
SEC.forEach(s=>{s.rising=Math.round(s.counted*s.a20/100);const tb=s.tail.map(t=>boxOf(t[0],t[1]));s.tailBox=tb;s.prevBox=tb[tb.length-2]||s.co;s.chg=s.prevBox!==s.co;let run=0;for(let k=tb.length-1;k>=0&&tb[k]===s.co;k--)run++;s.wc=run;s.wcCap=run===tb.length;});
const wkTxt=o=>o.wc==null?'–':o.wcCap?o.wc+'+ weeks':plural(o.wc,'week');
const WEEKS=D1.sectors.weeks.map(wkd), TAILD=D1.sectors.tailDates.map(wkd);
const IND=D3.ind.rows.map((r,i)=>({i,kind:'industry',name:dn(r[0]),raw:r[0],slug:r[1],sector:dn(r[2]),st:r[3],counted:r[4],listed:r[5],a9:r[6],a20:r[7],a50:r[8],hi:r[9],thS:r[10],thT:r[11],wk:r[12],wc:r[14],rk:r[15],r4:r[16],s6:r[17],lm:r[18],co:boxOf(r[17],r[18]),rising:Math.round(r[4]*r[7]/100)}));
IND.forEach(x=>{x.secObj=SEC.find(s=>s.name===x.sector);x.was4=x.rk&&x.r4!=null?x.rk+x.r4:null;});
const runLen=w=>{let n=0;for(let k=w.length-1;k>=0&&w[k]===w[w.length-1];k--)n++;return n};
[...SEC,...IND].forEach(o=>{o.wks=runLen(o.wk);o.prevSt=o.wk[o.wk.length-2];});
/* usual stay in a state: median length of finished runs across all sectors */
const USUAL={};(()=>{const runs={};SEC.forEach(s=>{let cur=s.wk[0],n=1,first=true;for(let k=1;k<s.wk.length;k++){if(s.wk[k]===cur)n++;else{if(!first)(runs[cur]=runs[cur]||[]).push(n);first=false;cur=s.wk[k];n=1;}}});for(const k in runs){const a=runs[k].sort((x,y)=>x-y);USUAL[k]=a[Math.floor(a.length/2)];}})();
const usualTxt=o=>{const u=USUAL[o.st];if(!u)return'';const d=o.wks-u;return`usually about ${u} · ${d>1?'longer than usual':d<-1?'shorter than usual so far':'about the usual'}`};
const BUSUAL={AG:6,AS:5,BG:3,BS:5};
const TOP=D2.top, SUB=D3.sub, PEERS=D4;
Object.keys(TOP).forEach(i=>TOP[i].forEach((x,k)=>{x.peer=PEERS.topPeer[i][k]||'-';}));
const PF=D2.pf.map((r,k)=>({name:r[0],sec:r[1],val:r[2],peer:PEERS.pfPeer[k]||'-',chg:r[4]}));
const WL=D1.wl.map((r,k)=>({name:r[0],sec:r[1],val:r[2],peer:PEERS.wlPeer[k]||'-',chg:r[4]}));
const FLAGS=D1.flags.map(f=>({name:f[0],sec:f[1],tier:f[2]==='F'?'Strong':'Early',ago:f[3]}));
const RES=D1.results; const RESI={};RES.ind.forEach(x=>RESI[dn(x[0])]={n:x[1],rev:x[2],pro:x[3],v:x[4]});
const BR=D3.breadth; const BRL=BR.days[BR.days.length-1];
const MKT={nifty:25900.6,avg:24313.74,pct:6.5,date:'15 Dec 2026',risePct:+(BRL[2]/BRL[1]*100).toFixed(1),monthAgoPct:76.9,a200:+(BRL[4]/BRL[5]*100).toFixed(1),counted:BRL[1]};
const MOOD=D1.mood.map(m=>({d:wkd(m[0]),D:m[1],U:m[2],R:m[3],L:m[4],B:m[5],N:m[6]}));
const TOOFEW=[['Diversified',5,18],['Forest Materials',2,null],['Utilities',6,null]];

/* ---------- state ---------- */
const S={page:'pulse',show:'sectors',view:'simple',sec:{pulse:1,rot:1,pulseFull:1,rotFull:1},all:false,
 tab:{p3:'state',p4:'grid',r3:'boxes',r5:'results'},who:'pf',countBy:'value',p2f:'all',p3f:'all',p3mine:false,p6f:'all',r2f:'all',r4f:'chg',
 pickSec:SEC.findIndex(s=>s.slug==='realty'),pickSub:'all',p5f:'all',open:{},sort:{},alerts:{},theme:'light',mapNames:true,mapMine:false,mapStates:new Set(SORDER),rmapTrail:false,rmapRing:true,rmapWeek:7,rmapBoxes:new Set(BORDER),p4list:false,p4nextSt:'B',fullCols:'key',fullF:'all',rotFullF:'all',guideTab:'use'};

/* ---------- holdings by sector ---------- */
function holdings(){
 const src=S.who==='wl'?WL:S.who==='both'?[...PF,...WL.filter(w=>!PF.some(p=>p.name===w.name))]:PF;
 const by={};let tot=0,none=[];
 src.forEach(h=>{const w=S.countBy==='value'?(h.val||1):1;if(h.sec==null){none.push(h);return;}(by[h.sec]=by[h.sec]||{list:[],w:0}).list.push(h);by[h.sec].w+=w;tot+=w;});
 Object.values(by).forEach(b=>{b.share=b.w/tot*100;b.list.sort((a,c)=>(c.val||0)-(a.val||0));});
 return{by,tot,none,n:src.length,src};
}
const heldSet=()=>new Set(Object.keys(holdings().by).map(Number));
const HELD=new Set(PF.filter(h=>h.sec!=null).map(h=>h.sec));
const wal=i=>HELD.has(i)?IC.wallet:'';
const pfShare=i=>{const h=holdings();return h.by[i]?h.by[i].share:0};

/* ---------- small pieces ---------- */
const bar=(v,max=100,cls='')=>`<span class="bar ${cls}"><i style="width:${Math.max(0,Math.min(100,v/max*100)).toFixed(1)}%"></i></span>`;
const risingCell=o=>`<span class="rcell" data-tip="${o.rising} of its ${o.counted} counted stocks (${Math.round(o.a20)}%) are above their medium trend (about a month)"><span class="rn"><b>${o.rising}</b> of ${o.counted}</span>${bar(o.a20,100,o.a20>=50?'g':'')}</span>`;
const hiCell=o=>o.hi>=-0.05?'<span class="hi at">at its high</span>':`<span class="hi">${Math.abs(o.hi).toFixed(1)}% below</span>`;
const squares=(o,n=26)=>{const w=o.wk.slice(-n);const off=WEEKS.length-w.length;return`<span class="sqw"><span class="sqs" role="img" aria-label="Last ${n} weeks: ${w.length} squares">${[...w].map((c,k)=>`<i class="sq s-${c}${k===w.length-1?' now':''}" data-tip="Week to ${dmy(WEEKS[off+k])}: ${STATES[c]?STATES[c].w:'–'}"></i>`).join('')}</span><span class="wk">${o.wks} wk</span></span>`};
const secBtn=(o,extra='')=>{const w=o.kind==='sector'?wal(o.i):'';const nm=esc(o.name);const k=nm.lastIndexOf(' ');const label=w?(k>0?nm.slice(0,k+1)+'<span class="nwl">'+nm.slice(k+1)+w+'</span>':'<span class="nwl">'+nm+w+'</span>'):nm;return`<span class="snw"><button class="sname" type="button" data-open="${o.kind}:${o.i}"${w?` aria-label="${nm}, you hold shares in it"`:''}>${label}</button>${extra}</span>`};
const coBtn=(name,sec)=>`<button class="cname" type="button" data-co="${esc(name)}" data-sec="${sec??''}">${esc(name)}</button>`;
const chip=(id,val,label,count,on,dot='')=>`<button class="chip${on?' on':''}${count===0?' zero':''}" type="button" data-f="${id}" data-v="${val}" aria-pressed="${on}">${dot}${label}${count!=null?` <span class="cn">${count}</span>`:''}</button>`;
const seg=(id,opts,cur)=>`<div class="seg" role="group">${opts.map(o=>`<button type="button" data-seg="${id}" data-v="${o[0]}" class="${o[0]===cur?'on':''}" aria-pressed="${o[0]===cur}">${o[1]}${o[2]!=null?` <span class="cn">${o[2]}</span>`:''}</button>`).join('')}</div>`;
const vtabs=(id,opts,cur)=>`<div class="vtabs" role="tablist">${opts.map(o=>`<button type="button" role="tab" data-vt="${id}" data-v="${o[0]}" class="${o[0]===cur?'on':''}" aria-selected="${o[0]===cur}">${o[1]}</button>`).join('')}</div>`;
const more=(key,shown,total,label)=>total>shown||S.open[key]?`<button class="morebtn" type="button" data-more="${key}" aria-expanded="${!!S.open[key]}">${dch(S.open[key])}${S.open[key]?'Show fewer':label}</button>`:'';
const SORTI={b:'<svg width="9" height="12" viewBox="0 0 9 12" aria-hidden="true"><path d="M4.5 1 8 4.6H1zM4.5 11 1 7.4h7z" fill="currentColor"/></svg>',u:'<svg width="9" height="12" viewBox="0 0 9 12" aria-hidden="true"><path d="M4.5 1 8 4.6H1z" fill="currentColor"/><path d="M4.5 11 1 7.4h7z" fill="currentColor" opacity=".25"/></svg>',d:'<svg width="9" height="12" viewBox="0 0 9 12" aria-hidden="true"><path d="M4.5 1 8 4.6H1z" fill="currentColor" opacity=".25"/><path d="M4.5 11 1 7.4h7z" fill="currentColor"/></svg>'};
// Task #753 (site copy): tags are stripped until none is left, so no "<" pair can survive one pass (CodeQL js/incomplete-multi-character-sanitization).
const untag=s=>{let p;do{p=s;s=s.replace(/<[^>]*>/g,'')}while(s!==p);return s};
const sortTh=(tbl,key,label,tip,cls='')=>{const s=S.sort[tbl]||{};const on=s.k===key;return`<th class="${cls}${on?' sorted':''}" scope="col" aria-sort="${on?(s.d>0?'ascending':'descending'):'none'}"><span class="thw"><button type="button" class="th" data-sort="${tbl}:${key}" aria-label="Sort by ${esc(untag(label))}">${label}<span class="ar">${on?(s.d>0?SORTI.u:SORTI.d):SORTI.b}</span></button>${tip?tipI(tip):''}</span></th>`};
const doSort=(tbl,arr,getters,def)=>{const s=S.sort[tbl];if(!s)return def?arr.slice().sort(def):arr;const g=getters[s.k];if(!g)return arr;return arr.slice().sort((a,b)=>{const x=g(a),y=g(b);if(x==null&&y==null)return 0;if(x==null)return 1;if(y==null)return -1;return(typeof x==='string'?x.localeCompare(y):x-y)*s.d;})};
const why=(key,text)=>`<button class="pillbtn${S.open[key]?' on':''}" type="button" data-more="${key}" aria-expanded="${!!S.open[key]}">${dch(S.open[key])}Why it matters</button>`;
const whyBody=(key,text)=>S.open[key]?`<p class="whyp">${text}</p>`:'';
const plural=(n,a,b)=>n+' '+(n===1?a:(b||a+'s'));
const listNames=a=>{if(a.length<=1)return a.join('');const cm=a.some(x=>/,/.test(untag(x)));if(a.length>2&&cm)return a.slice(0,-1).join('; ')+'; and '+a[a.length-1];if(a.length===2&&!a.some(x=>/ and /.test(x)))return a.join(' and ');return a.slice(0,-1).join(', ')+(a.some(x=>/ and /.test(x))?', and ':' and ')+a[a.length-1]};
const curRows=()=>S.show==='industries'?IND:SEC;
const unit=()=>S.show==='industries'?['industry','industries']:['sector','sectors'],aU=()=>S.show==='industries'?'an industry':'a sector';

const secRead=o=>{const s=STATES[o.st];const lead=o.st==='B'?`Below trend for ${plural(o.wks,'week')}`:o.st==='L'?`Losing steam for ${plural(o.wks,'week')}`:`${s.w} for ${plural(o.wks,'week')}`;const tail=o.st==='B'?'no broad bounce has followed yet.':o.st==='L'?'its last bounce has lost support.':o.st==='R'?'the rise is broad.':'most of its stocks turned up together.';return`${lead}: ${o.rising} of its ${o.counted} counted stocks (${Math.round(o.a20)}%) are above their medium trend, and ${tail} The ${o.kind}, its stocks averaged equally, is ${o.hi>=-0.05?'at its 1-year high':Math.abs(o.hi).toFixed(1)+'% below its 1-year high'}.`};

const shareTxt=v=>v<0.1?'<0.1%':v<1?v.toFixed(1)+'%':Math.round(v)+'%';

const byNote=()=>S.show==='industries'?'<span class="bynote" data-tip="Your shares and the stock lists are kept by sector. Switch Show to Sectors to match the rest of the page.">Shown by sector</span> ':'';
const isPhone=()=>matchMedia('(max-width:640px)').matches;

/* rich tooltips for chart columns */
const RT={},QR={};
const weekTip=(d,m)=>{const row=k=>`<span class="tt-r${m[k]?'':' z'}"><i class="dot d-${k}"></i>${STATES[k].w}<b>${m[k]}</b></span>`;const up=m.D+m.U+m.R,dn=m.L+m.B;return`<b class="tt-h">Week to ${dmy(d)}</b><span class="tt-s">Turning up <b>${up}</b></span>${['R','U','D'].map(row).join('')}<span class="tt-s">Not rising <b>${dn}</b></span>${['L','B'].map(row).join('')}${m.N?row('N'):''}`};
