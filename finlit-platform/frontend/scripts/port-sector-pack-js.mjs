// Task #753: ports the approved preview's page code (the developer pack of 17 Dec 2026, reference/source/app1.js to app4.js) into the site, unchanged
// except for the edits listed below. The pack says "Keep the preview's class names and data- attributes" and "Copy every text from 02": taking the
// preview's own code over is the way to keep every section, text, sort, chip and expander the same as the approved preview.
//
//   node scripts/port-sector-pack-js.mjs           writes src/sectorPages/engine.js
//   node scripts/port-sector-pack-js.mjs --check   fails when engine.js is not what this script makes (run by sectorPagesPort753.test.ts)
//
// Every edit is [file, find, replace, times]: the find text must occur exactly `times` times (default 1), or the script stops. The edits fall in
// these groups, each named in the CHECKLIST (docs/design/sector-pages-753/CHECKLIST.md):
//   frame     the code runs inside createSectorPages(host) instead of a page of its own: its data comes from the server (host.data), its listeners
//             are taken off when the page goes (destroy), it acts only on its own elements, and the site's header, theme and title stay the site's.
//   data      the 15 Dec 2026 snapshot (dates, the market line, the too-small list, the results quarter, the D-04 hand fix) comes from the data.
//   actions   the preview's "would open..." notes become the real thing: company report, the full sector page, saved alerts, a CSV download, links.
//   address   the view keys (show, view, sec, tab) are kept in the address's ?query, as compare_live.py opens them; the page is the path.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SRC = path.resolve(HERE, "../../docs/design/sector-pages-753/pack/reference/source");
const OUT = path.resolve(HERE, "../src/sectorPages/engine.js");

const read = (f) => fs.readFileSync(path.join(SRC, f), "utf8");
const files = { app1: read("app1.js"), app2: read("app2.js"), app3: read("app3.js"), app4: read("app4.js") };

/** [file, find, replace, times] */
const EDITS = [
  // task #660 (F8): no words for a mouse on a touch screen
  ["app2", "Point at a week for its counts.", "${touchWords('Point at a week for its counts.')}"],
  // ---------- frame ----------
  ["app1", "'use strict';\n", ""],
  // the preview's year rule ("2026" is this year) follows the data's date
  ["app1", "(y!==2026?' '+y:'')", "(y!==+LAST.slice(0,4)?' '+y:'')"],
  // week labels: the server sends the Friday close (D-06), so no hand fix is needed
  ["app1", "const WEEKFIX={'2026-11-08':'2026-11-06'};", "const WEEKFIX={};"],
  // ---------- data ----------
  ["app1", "const LAST='2026-12-15';", "const LAST=META.last;"],
  ["app1", " if(o.slug==='healthcare'&&o.thD==='2025-04-15'){o.thD='2026-04-15';o.thS=166;} /* D-04 */\n", ""],
  ["app1", "const MKT={nifty:25900.6,avg:24313.74,pct:6.5,date:'15 Dec 2026',", "const MKT={nifty:META.market.nifty,avg:META.market.avg,pct:META.market.pct,date:dmyY(META.market.date||LAST),"],
  ["app1", "monthAgoPct:76.9,", "monthAgoPct:META.market.monthAgoPct,"],
  ["app1", "const TOOFEW=[['Diversified',5,18],['Forest Materials',2,null],['Utilities',6,null]];", "const TOOFEW=META.tooFew;"],
  // date words used by the edits below: "15 Dec 2026" and "Tue"
  ["app1", "const dm=s=>", "const dmyY=s=>{const [y,m,d]=s.split('-').map(Number);return d+' '+MON[m-1]+' '+y};\nconst dW=s=>['Sun','Mon','Tue','Wed','Thu','Fri','Sat'][new Date(s+'T00:00:00Z').getUTCDay()];\nconst dm=s=>"],
  ["app2", "'Week to Tue 15 Dec · readings as of the close'", "'Week to '+dW(LAST)+' '+dm(LAST)+' · readings as of the close'"],
  ["app3", "'Week to Tue 15 Dec · boxes at the weekly close'", "'Week to '+dW(TAILD[TAILD.length-1])+' '+dm(TAILD[TAILD.length-1])+' · boxes at the weekly close'"],
  ["app2", "Results for Jul–Sep 2026 (Q2 FY27), against", "Results for ${META.quarter}, against"],
  ["app2", "Market's typical company, Jul–Sep 2026: revenue", "Market's typical company, ${META.quarterMonths}: revenue"],
  ["app2", "Results, Jul–Sep 2026 (Q2 FY27) · market's", "Results, ${META.quarter} · market's"],
  ["app3", "'Places climbed or fallen in the ranking since 20 Nov.'", "'Places climbed or fallen in the ranking since '+dm(TAILD[TAILD.length-5])+'.'"],
  ["app3", "title=\"#${o.was4} on 20 Nov\"", "title=\"#${o.was4} on ${dm(TAILD[TAILD.length-5])}\""],
  ["app3", "4 weeks ago (20 Nov)", "4 weeks ago (${dm(TAILD[TAILD.length-5])})"],
  ["app3", "Now (15 Dec), coloured", "Now (${dm(TAILD[TAILD.length-1])}), coloured"],
  ["app4", "'Places gained or lost since 20 Nov.'", "'Places gained or lost since '+dm(TAILD[TAILD.length-5])+'.'"],
  ["app4", "${isP?'15 Dec 2026 close · updated daily':'15 Dec 2026 weekly close'}", "${isP?dmyY(LAST)+' close · updated every morning, with the last close':dmyY(TAILD[TAILD.length-1])+' weekly close · updated every morning, with the last close'}"],
  ["app4", "Sectors: the 19 NSE sectors.", "Sectors: the '+SEC.length+' NSE sectors."],
  ["app4", "Data as of Tue 15 Dec 2026, after the close.", "Data as of ${dW(LAST)} ${dmyY(LAST)}, after the close."],
  ["app4", "at the close of Tue 15 Dec 2026.", "at the close of ${dW(LAST)} ${dmyY(LAST)}."],
  ["app4", "<p>All 22 NSE sectors:", "<p>All ${SEC.length+TOOFEW.length} NSE sectors:"],
  ["app4", "+' '+S.show+' 15 Dec 2026.csv'", "+' '+S.show+' '+dmyY(LAST)+'.csv'"],
  // the market line follows the figures: up or down against the 200-day average, and the month-ago count up or down
  ["app2", "<div class=\"mbh\"><b>The index is up, most stocks are not</b>", "<div class=\"mbh\"><b>${MKT.pct>=0?'The index is up':'The index is down'}, ${MKT.risePct>=50?(MKT.pct>=0?'and so are most stocks':'most stocks are not'):(MKT.pct>=0?'most stocks are not':'and so are most stocks')}</b>"],
  ["app2", "<div class=\"big up\">+${MKT.pct}%</div>", "<div class=\"big ${MKT.pct>=0?'up':'dn'}\">${pc(MKT.pct)}</div>"],
  ["app2", "<span class=\"faint\">down from ${Math.round(MKT.monthAgoPct)} a month ago", "<span class=\"faint\">${MKT.monthAgoPct==null?'':(Math.round(MKT.monthAgoPct)===Math.round(MKT.risePct)?'the same as':Math.round(MKT.monthAgoPct)>Math.round(MKT.risePct)?'down from':'up from')+' '+Math.round(MKT.monthAgoPct)+' a month ago · '}"],
  ["app2", "' a month ago · '} · ${Math.round(MKT.a200)} of every 100", "' a month ago · '}${Math.round(MKT.a200)} of every 100"],
  ["app4", "<span><b>Market:</b> <b class=\"up\">+${MKT.pct}%</b> above Nifty 50's 200-day avg", "<span><b>Market:</b> <b class=\"${MKT.pct>=0?'up':'dn'}\">${pc(MKT.pct)}</b> ${MKT.pct>=0?'above':'below'} Nifty 50's 200-day avg"],
  // ---------- frame: theme, ticker, title, chrome ----------
  ["app4", "function setTheme(t){document.documentElement.dataset.theme=t;try{localStorage.setItem('flp-theme',JSON.stringify(t));}catch(e){}$('#themeBtn').setAttribute('aria-label',t==='dark'?'Switch to light mode':'Switch to dark mode');}\n", ""],
  ["app4", /\/\* ticker \*\/\n\(function\(\)\{const T=.*\n/, ""],
  ["app4", "tipEl=$('#tipbox');if(matchMedia('(max-width:640px)').matches)S.p4list=true;readHash();try{const t=JSON.parse(localStorage.getItem('flp-theme'));if(t)document.documentElement.dataset.theme=t;}catch(e){}setTheme(document.documentElement.dataset.theme||'light');\nrender(false);\n", ""],
  ["app4", " document.title=(S.page==='pulse'?'Sector Pulse':'Sector Rotation')+' · FinLit';\n", ""],
  ["app4", " $$('.pnav a').forEach(a=>a.classList.toggle('on',a.dataset.page===S.page));\n", ""],
  ["app4", "const fab=$('.fab');if(fab){fab.classList.toggle('hide',scrollY>lastY&&scrollY>200);}", ""],
  ["app4", " if(d.theme){setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark');return;}\n", ""],
  ["app4", " if(d.go){toast(`Goes to <b>${esc(d.go)}</b>.`);return;}\n", ""],
  // the window lock class is the pages' own, so a site rule for body.lock never applies to them
  ["app4", "document.body.classList.add('lock')", "document.body.classList.add('sector-pages-lock')", 2],
  ["app4", "document.body.classList.remove('lock')", "document.body.classList.remove('sector-pages-lock')", 2],
  // the page's root: the preview's main#content is the host's element
  ["app4", " const list=PSECS[pkey()];if(S.sec[pkey()]>list.length)S.sec[pkey()]=1;", " if(S.page!==H.page){H.go(S.page,query(),{open:S.open,pickSec:S.pickSec,pickSub:S.pickSub,tab:S.tab,fullF:S.fullF});return;}\n const list=PSECS[pkey()];if(S.sec[pkey()]>list.length)S.sec[pkey()]=1;"],
  // scrolling to the section bar: the preview's 70 / 118 px are its 59 px header plus 11 / 59 px; the site's header is measured (HB)
  ["app4", "scrollY-70", "scrollY-(HB()+11)", 5],
  ["app4", "scrollY-118", "scrollY-(HB()+59)"],
  // ---------- address: ?query on the page's own path ----------
  ["app4", "function writeHash(){const p=new URLSearchParams({page:S.page,show:S.show,view:S.view,", "function query(){const p=new URLSearchParams({show:S.show,view:S.view,"],
  ["app4", "if(t&&!S.all)p.set('tab',t);try{history.replaceState(null,'','#'+p.toString());}catch(e){}}", "if(t&&!S.all)p.set('tab',t);return p.toString();}\nfunction writeHash(){if(S.page!==H.page)return;const q=query();if(location.search.slice(1)!==q)try{history.replaceState(history.state,'',location.pathname+'?'+q+location.hash);}catch(e){}}"],
  ["app4", "function readHash(){try{const p=new URLSearchParams(location.hash.slice(1));if(p.get('page')==='rot')S.page='rot';", "function readHash(){try{const p=new URLSearchParams(location.search);S.page=H.page;"],
  // ---------- actions ----------
  // task #660 (G4): Sector Pulse's main figures on the right of its title card, on a wide screen (sector-pages-site.css)
  ["app4", "function pageHead(){", "/* task #660 (G4): on a computer of 1280 px or wider, how many of the shown sectors (or industries) are in each of the three states the page is about */\nfunction headFigs(isI){const rows=isI?IND:SEC,n=(...k)=>rows.filter(o=>k.includes(o.st)).length;\n return`<div class=\"sp-hf660\"><dl aria-label=\"Main figures\">${[['Rising together',n('R')],['Bouncing back',n('U','D')],['Below trend',n('B')]].map(x=>`<div><dt>${x[0]}</dt><dd>${x[1]} of ${rows.length}</dd></div>`).join('')}</dl></div>`}\nfunction pageHead(){"],
  ["app4", "<div class=\"meta\"><span>${isP?", "${isP?headFigs(isI):''}<div class=\"meta\"><span>${isP?"],
  // task #660 (X8): a company name carries its sector too, so it is read before the sector (the tap used to open nothing)
  ["app4", "\n if(d.co){toast(`Opens the company report for <b>${esc(d.co)}</b> in a new tab.`);return;}", ""],
  ["app4", " if(d.sec){goSec(+d.sec);return;}", " // task #660 (X8): a company name carries its sector too, so it is read before the sector (the tap used to open nothing)\n if(d.co){const sym=D7[d.co];if(sym)H.openCompany(sym);else toast(`<b>${esc(d.co)}</b> has no company report yet.`);return;}\n if(d.sec){goSec(+d.sec);return;}"],
  ["app4", " if(d.fullpage){toast(`Opens the full <b>${esc(d.fullpage)}</b> page: a year of its readings, every stock and its industries.`);return;}", " if(d.fullpage){const o=[...SEC,...IND].find(x=>x.name===d.fullpage);if(o){closeDrawer();H.openGroup(o.kind,o.slug);}return;}"],
  ["app4", " if(d.bell){const k='s'+d.bell.replace(':','');S.alerts[k]=!S.alerts[k];const[kk,ii]=d.bell.split(':');const o=kk==='industry'?IND[+ii]:SEC[+ii];toast(S.alerts[k]?`Alert on: you will hear when <b>${esc(o.name)}</b> changes state.`:`Alert off for <b>${esc(o.name)}</b>.`);renderSec();return;}",
    " if(d.bell){const k='s'+d.bell.replace(':','');const[kk,ii]=d.bell.split(':');const o=kk==='industry'?IND[+ii]:SEC[+ii];const on=!S.alerts[k];H.alerts.bell(o.kind,o.slug,on).then(()=>{S.alerts[k]=on;toast(on?`Alert on: you will hear when <b>${esc(o.name)}</b> changes state.`:`Alert off for <b>${esc(o.name)}</b>.`);renderSec();},err=>toast(esc(err&&err.message||'The alert could not be saved. Please try again.')));return;}"],
  ["app4", "document.addEventListener('submit',e=>{const f=e.target.closest('[data-aform]');if(!f)return;e.preventDefault();const o={};$$('input',f).forEach(i=>o[i.name]=i.checked);S.alerts[f.dataset.aform]=o;closeModal();const n=Object.values(o).filter(Boolean).length;toast(n?`${plural(n,'alert')} saved. You can change them any time in Alerts.`:'Alerts turned off.');});",
    "document.addEventListener('submit',e=>{const f=e.target.closest('[data-aform]');if(!f)return;e.preventDefault();const o={};$$('input',f).forEach(i=>o[i.name]=i.checked);const key=f.dataset.aform;const w=key.slice(2);const s=w.startsWith('sector:')?SEC[+w.split(':')[1]]:null;H.alerts.save(s?{kind:'sector',slug:s.slug}:{kind:w},o).then(()=>{S.alerts[key]=o;closeModal();const n=Object.values(o).filter(Boolean).length;toast(n?`${plural(n,'alert')} saved. You can change them any time in Alerts.`:'Alerts turned off.');},err=>toast(esc(err&&err.message||'The alerts could not be saved. Please try again.')));});"],
  // the CSV is a download from the browser (the preview also tried its own app's download helper)
  ["app4", "let DL=null;(async()=>{try{if(window.claude&&typeof window.claude.use==='function')DL=await window.claude.use('downloads');}catch(e){DL=null;}})();\n", ""],
  ["app4", /\n if\(DL\)\{try\{await DL\.save\(\{filename:fn,data\}\);.*?return;\}/, ""],
  // ---------- frame: act only on the pages' own elements ----------
  ["app4", " if(e.target.id==='modal')return closeModal();if(e.target.id==='drawer')return closeDrawer();", " if(!mine(e.target))return;\n if(e.target.id==='modal')return closeModal();if(e.target.id==='drawer')return closeDrawer();"],
  ["app4", "document.addEventListener('change',e=>{const t=e.target;", "document.addEventListener('change',e=>{const t=e.target;if(!mine(t))return;"],
  ["app4", "document.addEventListener('input',e=>{", "document.addEventListener('input',e=>{if(!mine(e.target))return;"],
  ["app4", "document.addEventListener('mouseover',e=>{const el=e.target.closest('[data-tip],[data-rt]');", "document.addEventListener('mouseover',e=>{if(!mine(e.target))return;const el=e.target.closest('[data-tip],[data-rt]');"],
  ["app4", "document.addEventListener('mouseout',e=>{const el=e.target.closest('[data-tip],[data-rt]');", "document.addEventListener('mouseout',e=>{if(!mine(e.target))return;const el=e.target.closest('[data-tip],[data-rt]');"],
  ["app4", "document.addEventListener('focusin',e=>{const el=e.target.closest('[data-tip],[data-rt]');", "document.addEventListener('focusin',e=>{if(!mine(e.target))return;const el=e.target.closest('[data-tip],[data-rt]');"],
  ["app4", "if((e.key==='Enter'||e.key===' ')&&e.target.matches('g.pt'))", "if((e.key==='Enter'||e.key===' ')&&mine(e.target)&&e.target.matches('g.pt'))"],
  // every listener is kept so destroy() can take it off again (the page is one of many in the site)
  ["app4", "document.addEventListener(", "on(document,", 15],
  ["app4", "addEventListener(", "on(window,", 6],
  ["app4", "setInterval(", "every(", 1],
  ["app4", "tw.addEventListener('scroll',()=>scxEnd(tw),{passive:true})", "tw.addEventListener('scroll',()=>scxEnd(tw),{passive:true})"],
  // task #753 decision: the state for a member with nothing in the chosen list (the pack has none)
  ["app2", "  <div class=\"col\">\n   <div class=\"eyeb\"><i class=\"ey g\"></i>For you this week${tipI(", "  <div class=\"col\">${!ids.length?noneYet(0):`\n   <div class=\"eyeb\"><i class=\"ey g\"></i>For you this week${tipI(", 1],
  ["app2", "${IC.bell} Alert me when one changes</button></div>\n  </div>", "${IC.bell} Alert me when one changes</button></div>`}\n  </div>", 1],
  ["app3", "  <div class=\"col\">\n   <div class=\"eyeb\"><i class=\"ey g\"></i>For you this week <span class=\"faint ysub\">", "  <div class=\"col\">${!ids.length?noneYet(0):`\n   <div class=\"eyeb\"><i class=\"ey g\"></i>For you this week <span class=\"faint ysub\">", 1],
  ["app3", "${IC.bell} Alert me when one changes box</button></div>\n  </div>", "${IC.bell} Alert me when one changes box</button></div>`}\n  </div>", 1],
  ["app2", ",`${byNote()}${ids.length} sectors hold", ",!ids.length?byNote()+noneMeta():`${byNote()}${ids.length} sectors hold", 1],
  ["app3", ",`${byNote()}${ids.length} sectors hold", ",!ids.length?byNote()+noneMeta():`${byNote()}${ids.length} sectors hold", 1],
  ["app2", "${yoursHead()}\n <div class=\"ysum\">", "${yoursHead()}${!ids.length?noneYet(1):`\n <div class=\"ysum\">", 1],
  ["app3", "${yoursHead()}\n <div class=\"ysum\">", "${yoursHead()}${!ids.length?noneYet(1):`\n <div class=\"ysum\">", 1],
  ["app2", "${more('p2all',10,rows.length,`Show the other ${rows.length-10} sectors`)}", "${more('p2all',10,rows.length,`Show the other ${rows.length-10} sectors`)}`}", 1],
  ["app3", "${more('r2all',10,rows.length,`Show the other ${rows.length-10} sectors`)}", "${more('r2all',10,rows.length,`Show the other ${rows.length-10} sectors`)}`}", 1],
  ["app4", "<span>${IC.wallet} you hold shares</span>", "${HELD.size?'<span>'+IC.wallet+' you hold shares</span>':''}", 1],
  // task #753: the breadth record may be missing (the server then sends one day without 200-day figures): no NaN, no marker at 0
  ["app2", "<s style=\"left:${MKT.monthAgoPct}%\" data-tip=\"A month ago: ${MKT.monthAgoPct} of every 100\"></s>", "${MKT.monthAgoPct==null?'':`<s style=\"left:${MKT.monthAgoPct}%\" data-tip=\"A month ago: ${MKT.monthAgoPct} of every 100\"></s>`}", 1],
  ["app2", "${MKT.monthAgoPct==null?'':(Math.round(MKT.monthAgoPct)===Math.round(MKT.risePct)?'the same as':Math.round(MKT.monthAgoPct)>Math.round(MKT.risePct)?'down from':'up from')+' '+Math.round(MKT.monthAgoPct)+' a month ago \u00b7 '}${Math.round(MKT.a200)} of every 100 above their 200-day average", "${[MKT.monthAgoPct==null?'':(Math.round(MKT.monthAgoPct)===Math.round(MKT.risePct)?'the same as':Math.round(MKT.monthAgoPct)>Math.round(MKT.risePct)?'down from':'up from')+' '+Math.round(MKT.monthAgoPct)+' a month ago',isFinite(MKT.a200)?Math.round(MKT.a200)+' of every 100 above their 200-day average':''].filter(Boolean).join(' \u00b7 ')}", 1],
  ["app2", "const d=BR.days,W=640", "if(BR.days.length<2)return'<p class=\"faint sm\">The year of daily readings is not available just now.</p>';\n const d=BR.days,W=640", 1],
  ["app2", "${Math.round(s[2]/s[1]*100)}%</td><td class=\"num\">${Math.round(s[4]/s[5]*100)}%</td><td class=\"num\">${s[7]} / ${s[8]}", "${pcOf(s[2],s[1])}</td><td class=\"num\">${pcOf(s[4],s[5])}</td><td class=\"num\">${s[7]??'\u2013'} / ${s[8]??'\u2013'}", 1],
  ["app2", "const l2=d.map((r,k)=>`${k?", "const l2=d.map((r,k)=>[r,k]).filter(([r])=>r[4]!=null&&r[5]).map(([r,k],j)=>`${j?", 1],
  // ---------- send-back of 18 Dec 2026 (Pranjal Jain; CHECKLIST section H) ----------
  // H-1: the server sends X for a Micro cap (finlit/sizes.py, the site's four sizes); the preview knew only S, M and L, so 117 of 227 rows of
  // "Inside a sector" read "undefined cap" and the Size filter had no Micro chip. Both now know all four, in the site's order.
  ["app2", "const sizeW={S:'Small',M:'Mid',L:'Large'};", "const sizeW={S:'Small',M:'Mid',L:'Large',X:'Micro'};", 1],
  ["app2", "const zc={L:a.filter(x=>x.size==='L').length,M:a.filter(x=>x.size==='M').length,S:a.filter(x=>x.size==='S').length};", "const zc={L:a.filter(x=>x.size==='L').length,M:a.filter(x=>x.size==='M').length,S:a.filter(x=>x.size==='S').length,X:a.filter(x=>x.size==='X').length};", 1],
  ["app2", "[['L','Large'],['M','Mid'],['S','Small']].filter(z=>zc[z[0]])", "[['L','Large'],['M','Mid'],['S','Small'],['X','Micro']].filter(z=>zc[z[0]])", 1],
  ["app2", "${x.size?` \u00b7 ${sizeW[x.size]} cap`:''}", "${sizeW[x.size]?` \u00b7 ${sizeW[x.size]} cap`:''}", 1],
  // H-2: a company with no score reads "Not rated" only when the scores were read; when the server could not read them (META.notRead) it says so
  ["app1", "const prismCell=v=>{if(v==null)return'<span class=\"pscore none\">Not rated</span>';", "const prismCell=v=>{if(v==null)return(META.notRead||[]).includes('prism')?'<span class=\"pscore none\" data-tip=\"The Prism Fundamental scores could not be read just now; they are read again within a minute or two.\">Prism not loaded</span>':'<span class=\"pscore none\">Not rated</span>';", 1],
  // H-4: a list never hides one row behind a button ("Show all 6" for the last of 6): with one more row than it shows, it shows them all (the
  // preview's own rule for the +N more lists, a.length===n+1). cap() is that rule; more() shows its button only when two or more rows are hidden.
  ["app1", "const more=(key,shown,total,label)=>total>shown||S.open[key]?", "const more=(key,shown,total,label)=>total>shown+1?", 1],
  ["app2", "S.open[id+'all']?a.length:10", "cap(id+'all',10,a.length)", 1],
  ["app2", "S.open.p2all?rows.length:10", "cap('p2all',10,rows.length)", 1],
  ["app2", "S.open[key]?a.length:5", "cap(key,5,a.length)", 1],
  ["app2", "S.open[pre+'rall']?a.length:8", "cap(pre+'rall',8,a.length)", 1],
  ["app2", "S.open.p5all?a.length:6", "cap('p5all',6,a.length)", 1],
  ["app2", "S.open.p6all?a.length:8", "cap('p6all',8,a.length)", 1],
  ["app3", "S.open.r2all?rows.length:10", "cap('r2all',10,rows.length)", 1],
  ["app3", "S.open.r3a?a.length:10", "cap('r3a',10,a.length)", 1],
  //      the results cards' industries: three shown, "1 more industry" for a fourth; now four are shown and the button starts at five
  ["app2", "S.open[k]?r.rs:r.rs.slice(0,3)", "S.open[k]||r.rs.length<=4?r.rs:r.rs.slice(0,3)", 2],
  ["app2", "r.rs.length>3?", "r.rs.length>4?", 3],
  //      the "Your sectors" strip beside Today fits as many rows as the column beside it is tall: one row left over is shown, not "Show the other 1"
  ["app4", "const hid=rows.filter(r=>r.classList.contains('yx')).length;if(btn)", "let hid=rows.filter(r=>r.classList.contains('yx')).length;if(hid===1){rows.forEach(r=>r.classList.remove('yx'));hid=0;}if(btn)", 1],
];

function apply(name, src, find, repl, times = 1) {
  if (find instanceof RegExp) {
    const m = src.match(new RegExp(find.source, find.flags.includes("g") ? find.flags : find.flags + "g")) || [];
    if (m.length !== times) throw new Error(`${name}: ${find} matched ${m.length} times, expected ${times}`);
    return src.replace(find, () => repl);
  }
  const n = src.split(find).length - 1;
  if (n !== times) throw new Error(`${name}: "${find.slice(0, 80)}" matched ${n} times, expected ${times}`);
  return src.split(find).join(repl);
}

for (const [f, find, repl, times] of EDITS) {
  // "on(window," must not catch the "document.addEventListener" already turned into "on(document," nor element listeners: count bare ones only
  if (find === "addEventListener(") {
    const re = /(^|[;\n])addEventListener\(/g;
    const n = (files[f].match(re) || []).length;
    if (n !== times) throw new Error(`${f}: bare addEventListener( matched ${n} times, expected ${times}`);
    files[f] = files[f].replace(re, (_m, a) => a + "on(window,");
    continue;
  }
  files[f] = apply(f, files[f], find, repl, times);
}

// The site sizes some icons by class (.btn svg, .disc svg: 16 px); the pack sizes its icons by their width and height attributes, which any page rule
// outweighs. Each icon with a fixed size keeps it, as an inline size the site's rules cannot change (the stylesheet cannot read the attributes).
const SVG_SIZE = /<svg((?:(?!style=)[^>])*?) width="(\d+)" height="(\d+)"/g;
const body = [files.app1, files.app2, files.app3, files.app4].join("\n").replace(SVG_SIZE, (m, a, w, h) => `<svg${a} width="${w}" height="${h}" style="width:${w}px;height:${h}px"`);
const out = `// GENERATED by scripts/port-sector-pack-js.mjs from docs/design/sector-pages-753/pack/reference/source/app1.js to app4.js (task #753). Do not edit:
// change the script's edit list and run it again. Sector Pulse and Sector Rotation as the approved preview of 17 Dec 2026 draws them.
/* eslint-disable */
// @ts-nocheck
import { touchWords } from "../lib/touchWords";
export function createSectorPages(H){
const {D1,D2,D3,D4,D5,D6,D7,META}=H.data;
const OFF=[],TIMERS=new Set();
const on=(t,ev,fn,o)=>{t.addEventListener(ev,fn,o);OFF.push(()=>t.removeEventListener(ev,fn,o));};
const every=(fn,ms)=>{const id=setInterval(fn,ms);TIMERS.add(id);return id;};
const mine=el=>!!(el&&el.closest&&el.closest('.sector-pages'));
const pcOf=(a,b)=>a==null||!b?'–':Math.round(a/b*100)+'%';
const cap=(key,n,total)=>S.open[key]||total<=n+1?total:n;   /* H-4: one more row than a list shows is shown, not hidden behind a button */
const lw=()=>S.who==='wl'?'watchlist':S.who==='both'?'portfolio and watchlist':'portfolio';
/* Nothing to show for the member (task #753 decision; the pack has no such state): no shares in the chosen list, or none of them in an NSE sector. */
function noneYet(inSec){const H=holdings(),other=S.who==='pf'&&WL.length?['wl','Show my watchlist ('+WL.length+')']:S.who==='wl'&&PF.length?['pf','Show my portfolio ('+PF.length+')']:null;
 const t=H.n?(H.n===1?'Your one '+lw()+' share has no NSE sector yet.':'None of your '+H.n+' '+lw()+' shares has an NSE sector yet.'):PF.length+WL.length?'Your '+lw()+' has no shares yet.':'Nothing to show for you yet.';
 const b=H.n?'Sector readings cover NSE sectors only.':'Add the shares you own on My portfolio, or follow companies on My watchlist, and this shows how their sectors are doing.';
 const l='<div class="rowlinks">'+(other?'<button class="lnk" type="button" data-seg="who" data-v="'+other[0]+'">'+other[1]+' →</button>':'')+'<button class="lnk" type="button" data-href="/portfolio">Open My portfolio →</button><button class="lnk" type="button" data-href="/watchlist">Open My watchlist →</button></div>';
 return inSec?'<div class="ysum"><div class="ys1"><p class="ysl"><b>'+t+'</b> '+b+'</p>'+l+'</div></div>':'<div class="eyeb"><i class="ey g"></i>For you this week</div><h3 class="hl">'+t+'</h3><p class="lead">'+b+'</p>'+l;}
const noneMeta=()=>{const n=holdings().n;return n?n+(n===1?' share':' shares')+', none in an NSE sector.':'No shares in your '+lw()+' yet.';};
const HB=()=>{const h=document.querySelector('header.top');return h?Math.max(0,Math.round(h.getBoundingClientRect().bottom)):59;};
${body}
/* ---------- start (the preview's start, after every declaration) ---------- */
tipEl=$('#tipbox');if(matchMedia('(max-width:640px)').matches)S.p4list=true;readHash();
if(H.alerts&&H.alerts.initial)S.alerts=H.alerts.initial(SEC.map(s=>({i:s.i,slug:s.slug})),IND.map(x=>({i:x.i,slug:x.slug})))||{};
if(H.handoff){const h=H.handoff;if(h.open)S.open=h.open;if(h.pickSec!=null&&SEC[h.pickSec])S.pickSec=h.pickSec;if(h.pickSub)S.pickSub=h.pickSub;if(h.tab)Object.assign(S.tab,h.tab);if(h.fullF)S.fullF=h.fullF;}
on(document,'click',e=>{const b=e.target.closest&&e.target.closest('[data-href]');if(b&&mine(b)){e.preventDefault();H.nav(b.dataset.href);}});
if(!PF.length&&WL.length&&!new URLSearchParams(location.search).get('who'))S.who='wl';
render(false);
return{
 destroy(){OFF.splice(0).forEach(f=>f());TIMERS.forEach(clearInterval);TIMERS.clear();clearTimeout(toastT);clearTimeout(ttkT);clearTimeout(fitT);if(shRaf)cancelAnimationFrame(shRaf);document.body.classList.remove('sector-pages-lock');},
 render(){render(false);},
 relayout(){fhSrc=null;fitYours();fitFx();scxHints();stickHeads();sbFades();}
};
}
`;

if (process.argv.includes("--check")) {
  const cur = fs.existsSync(OUT) ? fs.readFileSync(OUT, "utf8") : "";
  if (cur !== out) { console.error("src/sectorPages/engine.js is not what scripts/port-sector-pack-js.mjs makes: run it again"); process.exit(1); }
  console.log("engine.js matches the pack");
} else {
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, out);
  console.log("wrote", path.relative(process.cwd(), OUT), out.length, "bytes");
}
