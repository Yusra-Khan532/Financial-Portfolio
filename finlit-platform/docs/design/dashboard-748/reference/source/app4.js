/* ================= modals, drawers ================= */
let modalKind = null;
function openModal(title, html, kind, narrow) {
  modalKind = kind; $('#mTitle').textContent = title; $('#mBody').innerHTML = html;
  $('#modal').classList.toggle('narrow', !!narrow); $('#scrim').classList.add('open'); document.body.style.overflow = 'hidden';
  setTimeout(() => { const f = $('#mBody input'); if (f && kind !== 'money') f.focus(); }, 50);
}
function closeModal() { $('#scrim').classList.remove('open'); document.body.style.overflow = ''; modalKind = null; }
function openDrawer(title, html) { $('#dTitle').textContent = title; $('#dBody').innerHTML = html; $('#drawer').classList.add('open'); $('#drawer').setAttribute('aria-hidden', 'false'); }
function closeDrawer() { $('#drawer').classList.remove('open'); $('#drawer').setAttribute('aria-hidden', 'true'); }

let mFilter = '';
function moneyExpanded() {
  const b = bookFor(state.pf);
  const t = state.tab === 'all' ? 'eq' : state.tab;
  const opts = `<span class="sel"><select id="mPf">${[['all', 'All portfolios'], ...PORTFOLIOS.map(p => [p.id, `${p.name} · ${p.broker}`])].map(([v, l]) => `<option value="${v}" ${state.pf === v ? 'selected' : ''}>${l}</option>`).join('')}</select></span>`;
  const tabs = `<div class="seg" id="mTabs">${[['eq', 'Equity', b.eq.length], ['mf', 'Mutual funds', b.mf.length], ['etf', 'ETFs', b.et.length]].map(([k, l, n]) => `<button data-mtab="${k}" class="${t === k ? 'on' : ''}" ${n ? '' : 'disabled style="opacity:.45"'}>${l} <span style="opacity:.7;font-weight:500">${n}</span></button>`).join('')}</div>`;
  const body = t === 'eq' ? eqTable(b.eq, true, mFilter) : t === 'mf' ? mfTable() : etfTable(b.et);
  return `<div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:12px"><div style="display:flex;gap:8px;flex-wrap:wrap">${opts}${tabs}</div>${t === 'eq' ? `<input id="mSearch" placeholder="Search your shares" value="${esc(mFilter)}" style="border:1px solid var(--border);border-radius:12px;height:36px;padding:0 12px;font:inherit;min-width:220px;background:var(--surface)">` : ''}</div>
   <div style="display:flex;gap:22px;flex-wrap:wrap;margin-bottom:12px"><div><div class="faint" style="font-size:12px">Value</div><b>${amt(money(t === 'eq' ? b.eqV : t === 'mf' ? b.mfV : b.etV))}</b></div><div><div class="faint" style="font-size:12px">Today</div><b class="${cls(t === 'eq' ? b.eqT : t === 'mf' ? b.mfT : b.etT)}">${amt(smoney(t === 'eq' ? b.eqT : t === 'mf' ? b.mfT : b.etT))}</b></div><div><div class="faint" style="font-size:12px">Holdings</div><b>${t === 'eq' ? b.eq.length : t === 'mf' ? b.mf.length : b.et.filter(e => e.q).length}</b></div></div>
   <div id="mTable">${body}</div>`;
}
function openExpand(id) {
  if (id === 'money') { if (state.tab === 'all') state.tab = 'eq'; openModal('Your money · every holding', moneyExpanded(), 'money'); }
  if (id === 'watch') { const all = sortRows(FOLLOWED, state.wlSort); openModal(`Watchlist · all ${FOLLOWED.length} stocks you follow`, `<p class="muted" style="margin:0 0 10px">Your ${allHold.length} holdings and ${WATCH_ONLY.length} watchlist-only stocks. Sort any column.</p><div id="mWl">${wlTableHtml(all, all.length)}</div>`, 'watch'); }
  if (id === 'brief') openModal('Market brief · Tue 15 Dec', ['now', 'open', 'pre'].map(k => `<div style="margin-bottom:22px"><div class="lbl" style="margin-bottom:6px">${{ now: 'Now · ' + SNAP.time + ' IST', open: 'At the open · 09:15', pre: 'Before the open · 07:43' }[k]}</div>${briefBody(k, true)}</div>`).join('') + `<p class="faint" style="font-size:12px">Built automatically from FinLit's stored figures. Each figure's source and time is behind its grey dot.</p>`, 'brief');
  if (id === 'market') openModal('What the market adds up to', `<div class="verdict"><span>Today, so far:</span><span class="tag g">1 good sign</span><span class="tag a">3 mixed</span><span class="tag r">2 warnings</span><span style="opacity:.85">A mixed market: big companies are holding up better than small ones.</span></div>${readingsHtml()}
    <div class="lblrow"><span class="lbl">Breadth by size, today</span></div><div class="tbl"><table><thead><tr><th class="l">Group</th><th>Rising</th><th>Falling</th><th>Size-weighted</th><th>Typical stock</th></tr></thead><tbody>${[['Nifty 50', 'idx:NIFTY50'], ['Nifty Next 50', 'idx:NIFTYNEXT50'], ['Nifty Midcap 150', 'idx:NIFTYMIDCAP150'], ['Nifty Smallcap 250', 'idx:NIFTYSMALLCAP250'], ['Nifty Microcap 250', 'idx:NIFTYMICROCAP250'], ['All listed', 'all']].map(([n, k]) => { const a = aggFor(k); return `<tr><td class="l nm">${n}</td><td class="up">${a[0].toLocaleString('en-IN')}</td><td class="dn">${a[2].toLocaleString('en-IN')}</td><td class="${cls(a[3])}">${pct(a[3])}</td><td class="${cls(a[4])}">${pct(a[4])}</td></tr>`; }).join('')}</tbody></table></div>`, 'market');
  if (id === 'heat') { openModal('Heatmap · full view', `<div id="mHeat">${heatHtml(true)}</div>`, 'heat'); fitHeat(); }
}
function allIndices(filter = '', grp = 'all') {
  const G = { B: 'Broad market', S: 'Sector', T: 'Strategy and theme', V: 'Volatility' };
  const seen = {};
  const rows = ALLIDX.filter(x => (grp === 'all' || x.g === grp) && x.name.toLowerCase().includes(filter.toLowerCase())).map(x => { const k = x.name.toLowerCase(); const dup = seen[k]; seen[k] = 1; return { ...x, dup }; });
  return `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px"><input id="idxQ" placeholder="Search ${ALLIDX.length} indices" value="${esc(filter)}" style="border:1px solid var(--border);border-radius:12px;height:36px;padding:0 12px;font:inherit;flex:1;min-width:200px;background:var(--surface)"><div class="seg sm" id="idxG">${[['all', 'All'], ...Object.entries(G)].map(([k, v]) => `<button data-ig="${k}" class="${grp === k ? 'on' : ''}">${v}</button>`).join('')}</div></div>
   <div class="tbl"><table><thead><tr><th class="l">Index</th><th class="hide-sm">Group</th><th class="hide-sm">Exchange</th><th>Level</th><th>Today</th></tr></thead><tbody>${rows.map(x => `<tr class="${x.dup ? 'faint' : ''}"><td class="l nm">${esc(x.name)}${x.dup ? ' <span class="tag r" data-tip="This index appears twice in the feed with different values. Developer note D14.">Duplicate in feed</span>' : ''}</td><td class="hide-sm">${G[x.g]}</td><td class="hide-sm">${x.ex === 'b' ? 'BSE' : 'NSE'}</td><td class="num">${lvl(x.lv)}</td><td class="${x.c == null ? 'faint' : cls(x.c)}">${x.c == null ? 'Not updated' : pct(x.c)}</td></tr>`).join('')}</tbody></table></div><p class="faint" style="font-size:12px;margin-top:8px">${rows.length} shown · levels live at ${SNAP.time} IST.</p>`;
}
function alertDrawer(id) {
  const g = alertGroups().find(x => x.ids.includes(id));
  openDrawer(`${lab(g.sym)} · ${g.kind === 'Results' ? 'Results' : 'Industry change'}`, g.items.map(a => `<div style="margin-bottom:18px"><div class="datebox" style="display:inline-block;margin-bottom:8px">${a.date}</div><h3 style="font-family:var(--serif);margin:0 0 8px;font-size:18px;line-height:24px">${esc(a.head)}</h3>
   <div class="sub" style="margin-bottom:10px"><div class="ftr" style="font-size:14px"><span class="faint">${esc(a.from)}</span><span class="arrow">→</span><b>${esc(a.to)}</b></div><div class="faint" style="font-size:12px;margin-top:4px">${esc(a.figNote)}</div></div>
   <p style="line-height:21px;margin:0">${esc(a.full)}</p></div>`).join('') + `<p class="faint" style="font-size:12px">This describes reported numbers and past moves. It is information, not investment advice.</p>
   <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:14px"><button class="btn primary" data-go="${lab(g.sym)} ${g.items[0].link}">Open ${g.items[0].link} →</button><button class="btn" data-mute="${g.kind}">Mute this kind of alert</button></div>`);
}
function alertForm(pre) {
  const syms = [...new Set([...allHold.map(h => h.sym), ...WATCH.map(w => w.sym)])].sort();
  openModal('Create an alert', `<form id="alertForm"><div class="field"><label for="afSym">Stock</label><input id="afSym" list="afList" value="${pre || ''}" placeholder="Type a symbol, e.g. WHEELS" required><datalist id="afList">${syms.map(s => `<option value="${esc(lab(s))}">`).join('')}</datalist></div>
   <div class="field"><label for="afType">Alert me when</label><select id="afType"><option value="pa">Price goes above</option><option value="pb">Price goes below</option><option value="band">Fundamental score changes band</option><option value="res">A results date is announced</option><option value="fil">A new filing is posted</option></select></div>
   <div class="field" id="afValWrap"><label for="afVal">Price (₹)</label><input id="afVal" type="number" step="0.05" min="0" placeholder="e.g. 2,250"></div>
   <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:6px"><button type="button" class="btn" id="afCancel">Cancel</button><button class="btn primary" type="submit">Save alert</button></div></form>`, 'alertform', true);
}
function allSecDrawer() {
  openDrawer('All sections', `<p class="muted" style="margin:0 0 10px;font-size:13px">Jump to a section. Each line is what it says right now.</p>${SECTIONS.filter(x => !hiddenSecs.has(x.id)).map(x => { const sm = $('#sum-' + x.id); const t = sm ? [...sm.querySelectorAll('.sc')].map(c => c.textContent).slice(0, 2).join(' · ') : ''; return `<button class="jumprow" data-jump="${x.id}"><span class="n">${String(x.n).padStart(2, '0')}</span><span class="t"><b>${x.title}</b><small>${esc(t)}</small></span><span class="go">›</span></button>`; }).join('')}<div style="display:flex;gap:8px;margin-top:14px"><button class="btn sm" id="foldAll">Fold all</button><button class="btn sm" id="openAll">Open all</button><button class="btn sm" id="custBtn2">Customise →</button></div>`);
}
function custDrawer() {
  openDrawer('Customise your dashboard', `<p class="muted" style="margin-top:0">Turn sections on or off and choose which start folded. Your choice is kept on this device.</p>
   ${SECTIONS.map(s => `<div class="toggle"><span><b>${String(s.n).padStart(2, '0')}</b> ${s.title}</span><span style="display:flex;gap:10px;align-items:center"><button class="btn sm ghost" data-fold="${s.id}">${collapsedSecs.has(s.id) ? 'Starts folded' : 'Starts open'}</button><button class="sw-t ${hiddenSecs.has(s.id) ? '' : 'on'}" data-hide="${s.id}" aria-label="Show ${s.title}"></button></span></div>`).join('')}
   <div class="toggle busyrow"><span><b>Preview</b> A busy results week <small class="faint" style="display:block;font-size:12px">Sample data: 30 results, 46 market results, 12 IPOs, 40 filings, 18 record dates. Shows how every section stays short.</small></span><button class="btn sm${state.busy ? ' primary' : ''}" id="busyBtn">${state.busy ? 'On' : 'Off'}</button></div>
   <div style="display:flex;gap:8px;margin-top:14px"><button class="btn" id="custReset">Reset to default</button><button class="btn primary" id="custDone">Done</button></div>`);
}
const FAQ = [['Why is “Your money today” different from my broker app?', 'FinLit uses live exchange prices for shares and ETFs and the latest NAV (14 Dec) for mutual funds. Brokers may show yesterday’s close until they refresh.'], ['What is the fundamental score?', 'The FinLit Prism score, out of 100, reads a company’s reported fundamentals: Strong (80+), Healthy (65–79), Average (50–64) or Weak (below 50). It describes; it does not recommend.'], ['How do I see only one portfolio?', 'Use the “All portfolios” picker just above the table in Your money. The summary, table and movers switch to that portfolio.'], ['What do Short-term and Long-term trend mean?', 'They read the price trend over days–weeks (short) and months (long): Strong uptrend, Uptrend, Sideways, Downtrend or Strong downtrend.'], ['What is a peer label?', 'Leader, In line or Laggard: how a stock’s 12-month price move compares with companies in the same peer group. It describes the past only.'], ['Can I fold or hide a section?', 'Yes. Tap a section title to fold it, or open Customise to hide sections and choose which start folded. Long lists show the top few; See all opens the full list with search.'], ['Where do index and breadth figures come from?', 'NSE and BSE feeds through FinLit’s data platform, live during market hours. Each figure shows its time.'], ['Why is Brent crude greyed out?', 'Its feed last updated on 8 Dec. FinLit greys out any figure older than its normal update time instead of showing it as today’s.'], ['Is anything here a buy or sell call?', 'No. FinLit is not a SEBI-registered research analyst. Everything on this page is information, not investment advice.']];

/* ================= layout presets + tour ================= */
const LAYOUTS = { own: ['My own layout', 'Your saved choices'], long: ['Long-term investor', 'Your money, sectors and dividends first; trading views folded'], funds: ['Mutual fund investor', 'Funds and dividends open; stock trading views folded'], active: ['Active trader', 'Market, brief, heatmap and flows open'] };
const PRESET = { long: { open: ['money', 'alerts', 'sectors', 'divs'], fold: ['flows', 'global', 'heat'] }, funds: { open: ['money', 'divs', 'brief'], fold: ['flows', 'global', 'heat', 'sectors'] }, active: { open: ['market', 'brief', 'heat', 'flows', 'global', 'sectors'], fold: ['divs', 'funds'] } };
function layoutMenu() { const cur = store.get('layout', 'own'); $('#layoutMenu').innerHTML = '<div class="grp">Set up the dashboard for</div>' + Object.entries(LAYOUTS).map(([k, [l, s]]) => `<button data-layout="${k}" class="${cur === k ? 'on' : ''}"><span>${l}<br><small>${s}</small></span>${cur === k ? '✓' : ''}</button>`).join(''); $('#layoutLbl').textContent = LAYOUTS[cur][0]; }
function applyLayout(k) {
  store.set('layout', k); const p = PRESET[k];
  if (p) { p.open.forEach(id => collapsedSecs.delete(id)); p.fold.forEach(id => collapsedSecs.add(id)); store.set('collapsed2', [...collapsedSecs]); SECTIONS.forEach(s => $('#sec-' + s.id)?.classList.toggle('collapsed', collapsedSecs.has(s.id))); fitHeat(); }
  layoutMenu(); $('#layoutMenu').classList.remove('open'); toast(`Dashboard set up for: ${LAYOUTS[k][0]}`);
}
const TOUR = [['kpis', 'Today in five figures', 'Your money, the Nifty, alerts, IPOs and FII/DII flows at a glance. Tap any card to jump to its section.'], ['sec-money', 'Your money', 'Pick a portfolio at the top right. Tabs switch between all, equity, funds, ETFs and your watchlist; search and filter any holding.'], ['sec-brief', 'Market brief', 'Before the open, at the open and now, in plain words, with what it means for your money.'], ['secnav', 'Jump anywhere', 'This bar stays at the top. Tap a section to go there; Customise picks what shows.']];
let tourI = -1;
function tourStep(i) {
  $$('.tour-hl').forEach(e => e.classList.remove('tour-hl')); $('#tourPop')?.remove();
  if (i < 0 || i >= TOUR.length) { tourI = -1; return; }
  tourI = i; const [id, t, d] = TOUR[i]; const el = $('#' + id); el.classList.remove('collapsed');
  el.scrollIntoView({ block: 'center' }); el.classList.add('tour-hl');
  const pop = document.createElement('div'); pop.className = 'tourpop'; pop.id = 'tourPop';
  pop.innerHTML = `<h5>${t}</h5><p>${d}</p><div class="tf"><span>${i + 1} of ${TOUR.length}</span><span style="display:flex;gap:6px"><button class="btn sm" id="tourSkip" style="background:transparent;color:#fff;border-color:#4d636c">Skip</button><button class="btn sm primary" id="tourNext">${i === TOUR.length - 1 ? 'Done' : 'Next'}</button></span></div>`;
  document.body.appendChild(pop);
  const r = el.getBoundingClientRect(); const top = r.bottom + 12 + 170 < innerHeight ? r.bottom + 12 : Math.max(12, r.top - 12 - pop.offsetHeight);
  pop.style.top = top + 'px'; pop.style.left = Math.min(innerWidth - 316, Math.max(12, r.left + 16)) + 'px';
}

/* ================= render all ================= */
function fitHeat() { $$('.hm').forEach(h => { const n = +h.dataset.n; const w = h.clientWidth || 800; const cp = document.body.classList.contains('compact'); const min = innerWidth < 640 ? (cp ? 58 : 64) : (cp ? 86 : 98); let mx = Math.max(2, Math.floor((w + 4) / (min + 4))); let best = mx, bestR = 1e9; for (let c = mx; c >= Math.max(2, mx - 1); c--) { const r = n % c ? c - n % c : 0; if (r < bestR) { bestR = r; best = c; } if (!r) break; } h.style.gridTemplateColumns = `repeat(${best},minmax(0,1fr))`; }); }
/* balance paired columns so neither leaves empty space: grow the chart in the shorter one */
function balance() {
  const wide = innerWidth >= 900;
  const natural = (grid) => { grid.style.alignItems = 'start'; const h = [...grid.children].map(c => c.offsetHeight); grid.style.alignItems = ''; return h; };
  const mg = $('#body-market .mgrid');
  if (mg) { const base = document.body.classList.contains('compact') ? 200 : 250; if (!wide) { if (chartH !== base) { chartH = base; } } else { const [l, r] = natural(mg); const d = r - l; if (Math.abs(d) > 3) { chartH = Math.max(document.body.classList.contains('compact') ? 180 : 220, Math.min(480, chartH + d)); const s = state; renderMarketOnly(); } } }
  const pairFix = (ga, gb, getH, setH, min, max, rerender) => {
    const A = $('#sec-' + ga), B = $('#sec-' + gb); if (!A || !B) return; const g = A.parentElement; if (!wide || A.classList.contains('collapsed') || B.classList.contains('collapsed')) return;
    const [a, b] = natural(g); const d = b - a; if (Math.abs(d) < 4) return;
    setH(Math.max(min, Math.min(max, getH() + d))); rerender();
  };
  divH = CMP() ? 130 : 170; flowH = CMP() ? 150 : 200; renderDivs(); renderFlows();
  pairFix('flows', 'global', () => flowH, v => flowH = v, CMP() ? 110 : 140, 420, renderFlows);
  const sg = $('#body-sectors .grid2');
  if (sg) { const had = secK; secK = null; if (had) renderSectors(); if (wide) { const [l, r] = natural(sg); const rw = $('#body-sectors .srow'); const rh = rw ? rw.offsetHeight : 27; const add = Math.floor((r - l) / (2 * rh)); if (add > 0) { secK = Math.min(11, 6 + add); renderSectors(); } } }
}
function renderMarketOnly() { const saved = state.period; renderMarket(); }
function renderAll() { renderTop(); renderMoney(); pfMenu(); renderWatch(); renderAlerts(); renderWeek(); renderNews(); renderBrief(); renderMarket(); renderSectors(); renderDivs(); renderFunds(); renderFlows(); renderGlobal(); renderHeat(); fitHeat(); requestAnimationFrame(balance); }

/* ================= events ================= */
document.addEventListener('click', e => {
  const t = e.target.closest('[data-go],[data-jump],[data-collapse],[data-expand],[data-mt],[data-pf],[data-sort],[data-wl],[data-af],[data-alert],[data-ns],[data-nt],[data-bt],[data-per],[data-ch],[data-eqday],[data-asort],[data-hv],[data-gl],[data-fn],[data-detail],[data-density],[data-mtab],[data-ig],[data-layout],[data-hide],[data-fold],[data-delalert],[data-mute],[data-nav],[data-all],button,a');
  if (!t) { closePops(e); return; }
  const d = t.dataset;
  if (d.collapse && !e.target.closest('.tools,.dot')) { const s = $('#sec-' + d.collapse); s.classList.toggle('collapsed'); const c = s.classList.contains('collapsed'); t.setAttribute('aria-expanded', !c); fitHeat(); balance(); return; }
  if (d.expand) { e.preventDefault(); openExpand(d.expand); return; }
  if (d.jump) { $('#sec-' + d.jump).classList.remove('collapsed'); $('#sec-' + d.jump).scrollIntoView({ behavior: 'smooth' }); return; }
  if (d.nav) { e.preventDefault(); const s = $('#sec-' + d.nav); s.classList.remove('collapsed'); fitHeat(); s.scrollIntoView({ behavior: 'smooth' }); return; }
  if (d.all) { e.preventDefault(); allSecDrawer(); return; }
  if (d.mt) { state.tab = d.mt; renderMoney(); return; }
  if (d.pf) { state.pf = d.pf; store.set('pf', d.pf); $('#pfMenu').classList.remove('open'); pfMenu(); renderMoney(); toast('Showing ' + PF_LABEL(d.pf)); return; }
  if (d.sort) {
    const tbl = t.closest('.tbl'); const inWl = t.closest('#wlBox,#mWl');
    const key = inWl ? 'wlSort' : 'eqSort'; const cur = state[key];
    state[key] = cur[0] === d.sort ? [d.sort, -cur[1]] : [d.sort, d.sort === 'name' ? 1 : -1];
    if (inWl) { if (t.closest('#mWl')) $('#mWl').innerHTML = wlTableHtml(sortRows(FOLLOWED, state.wlSort), FOLLOWED.length); else renderWatch(); }
    else if (modalKind === 'money') $('#mTable').innerHTML = eqTable(bookFor(state.pf).eq, true, mFilter); else if (t.closest('#eqBox')) $('#eqBox').innerHTML = eqTable(bookFor(state.pf).eq, false); else renderMoney();
    return;
  }
  if (d.wl) { state.wlTab = d.wl; state.wlSort = d.wl === 'all' ? ['abs', -1] : ['chg', -1]; $$('#wlSeg button').forEach(b => b.classList.toggle('on', b.dataset.wl === d.wl)); renderWatch(); return; }
  if (d.af) { state.alertF = d.af; state.alertMore = false; renderAlerts(); return; }
  if (d.alert) { alertDrawer(+d.alert); return; }
  if (d.ns) { state.newsScope = d.ns; $$('#newsScope button').forEach(b => b.classList.toggle('on', b.dataset.ns === d.ns)); renderNews(); return; }
  if (d.nt) { state.newsTab = d.nt; renderNews(); return; }
  if (d.bt) { state.briefT = d.bt; renderBrief(); return; }
  if (d.asort) { state.alertSort = d.asort; store.set('alertSort', d.asort); renderAlerts(); return; }
  if (d.eqday) { state.eqDay = d.eqday; state.eqAll = false; renderMoney(); return; }
  if (d.ch) { const [k, v] = d.ch.split(':'); state[k] = v; renderMarket(); balance(); return; }
  if (d.per) { state.period = d.per; renderMarket(); balance(); return; }
  if (d.hv) { state.hmView = d.hv; if (modalKind === 'heat') $('#mHeat').innerHTML = heatHtml(true); else renderHeat(); fitHeat(); return; }
  if (d.gl) { state.glob = d.gl; renderGlobal(); balance(); return; }
  if (d.fn) { state.flowN = +d.fn; renderFlows(); balance(); return; }
  if (d.detail) { const r = $(`tr.detail[data-for="${d.detail}"]`); if (r) r.hidden = !r.hidden; return; }
  if (d.density) { document.body.classList.toggle('compact', d.density === 'compact'); $$('[data-density]').forEach(b => b.classList.toggle('on', b === t)); store.set('density', d.density); chartH = document.body.classList.contains('compact') ? 200 : 250; renderMarket(); renderDivs(); renderFlows(); fitHeat(); balance(); return; }
  if (d.mtab) { state.tab = d.mtab; $('#mBody').innerHTML = moneyExpanded(); return; }
  if (d.ig) { $('#mBody').innerHTML = allIndices($('#idxQ').value, d.ig); return; }
  if (d.hide) { hiddenSecs.has(d.hide) ? hiddenSecs.delete(d.hide) : hiddenSecs.add(d.hide); store.set('hidden', [...hiddenSecs]); t.classList.toggle('on'); $('#sec-' + d.hide).classList.toggle('hidden-sec'); renderTop(); return; }
  if (d.fold) { collapsedSecs.has(d.fold) ? collapsedSecs.delete(d.fold) : collapsedSecs.add(d.fold); store.set('collapsed2', [...collapsedSecs]); t.textContent = collapsedSecs.has(d.fold) ? 'Starts folded' : 'Starts open'; $('#sec-' + d.fold).classList.toggle('collapsed', collapsedSecs.has(d.fold)); return; }
  if (d.delalert) { state.myAlerts = state.myAlerts.filter(m => m.id !== +d.delalert); renderAlerts(); renderTop(); toast('Alert removed'); return; }
  if (d.mute) { closeDrawer(); toast(`${d.mute} alerts muted for this preview`); return; }
  if (d.layout) { applyLayout(d.layout); return; }
  if (d.go) { e.preventDefault(); closePops(e); toast(`Opens: ${d.go}`); return; }
  const id = t.id;
  if (id === 'pfBtn') { $('#pfMenu').classList.toggle('open'); return; }
  if (id === 'maskBtn') { const on = document.body.classList.toggle('masked'); $('#maskLbl').textContent = on ? 'Show amounts' : 'Hide amounts'; return; }
  if (id === 'themeBtn') { const d = document.documentElement; const nt = d.dataset.theme === 'dark' ? 'light' : 'dark'; d.dataset.theme = nt; store.set('theme', nt); toast(nt === 'dark' ? 'Dark mode on' : 'Light mode on'); return; }
  if (id === 'foldAll' || id === 'openAll') { SECTIONS.forEach(x => { const el = $('#sec-' + x.id); if (el) el.classList.toggle('collapsed', id === 'foldAll'); id === 'foldAll' ? collapsedSecs.add(x.id) : collapsedSecs.delete(x.id); }); store.set('collapsed2', [...collapsedSecs]); $('#drawer').classList.remove('open'); measure && measure(); return; }
  if (id === 'custBtn2') { custDrawer(); return; }
  if (id === 'busyBtn') { setBusy(!state.busy); renderAll(); custDrawer(); return; }
  if (id === 'eqClear') { Object.assign(state, { eqQ: '', eqBand: 'all', eqTrend: 'all', eqSec: 'all', eqDay: 'all' }); renderMoney(); return; }
  if (id === 'mySecMore') { state.mySecAll = !state.mySecAll; renderSectors(); balance(); return; }
  if (id === 'meetMore') { state.meetAll = !state.meetAll; renderWeek(); return; }
  if (id === 'ipoMore') { state.ipoAll = !state.ipoAll; renderNews(); return; }
  if (id === 'filMore') { state.filAll = !state.filAll; renderNews(); return; }
  if (id === 'eqMore') { state.eqAll = !state.eqAll; renderMoney(); return; }
  if (id === 'wlMore') { state.wlMore = !state.wlMore; renderWatch(); return; }
  if (id === 'alertMore') { state.alertMore = !state.alertMore; renderAlerts(); return; }
  if (id === 'secMore') { state.secMore = true; renderSectors(); return; }
  if (id === 'readToggle') { const r = $('#readings'); r.hidden = !r.hidden; t.textContent = r.hidden ? 'Show the six readings ▾' : 'Hide the readings ▴'; return; }
  if (id === 'newAlert' || id === 'newAlert2' || id === 'newAlert3' || id === 'fabAlert') { $('#fabMenu').classList.remove('open'); alertForm(); return; }
  if (id === 'afCancel') { closeModal(); return; }
  if (id === 'allIdxBtn') { openModal(`All ${ALLIDX.length} indices`, allIndices(), 'idx'); return; }
  if (id === 'custBtn') { custDrawer(); return; }
  if (id === 'custReset') { hiddenSecs.clear(); collapsedSecs.clear(); SECTIONS.filter(s => s.collapsed).forEach(s => collapsedSecs.add(s.id)); store.set('hidden', []); store.set('collapsed2', [...collapsedSecs]); boot(); custDrawer(); toast('Back to the default layout'); return; }
  if (id === 'custDone' || id === 'dClose') { closeDrawer(); return; }
  if (id === 'mClose') { closeModal(); return; }
  if (id === 'tourBtn') { tourStep(0); return; }
  if (id === 'tourNext') { tourStep(tourI + 1); return; }
  if (id === 'tourSkip') { tourStep(-1); return; }
  if (id === 'layoutBtn') { $('#layoutMenu').classList.toggle('open'); return; }
  if (id === 'extX') { $('#extBanner').remove(); store.set('extHidden', true); return; }
  if (id === 'setupX') { $('#setupChip').remove(); store.set('setupHidden', true); return; }
  if (id === 'fab') { $('#fabMenu').classList.toggle('open'); return; }
  closePops(e);
});
function closePops(e) { $$('.sigchip.open').forEach(c => { if (!c.contains(e.target)) c.classList.remove('open'); }); if (!e.target.closest('#layoutPicker')) $('#layoutMenu')?.classList.remove('open'); if (!e.target.closest('#pfPicker')) $('#pfMenu')?.classList.remove('open'); if (!e.target.closest('#fab,#fabMenu')) $('#fabMenu').classList.remove('open'); }
$('#scrim').addEventListener('click', e => { if (e.target.id === 'scrim') closeModal(); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { tourStep(-1); $('#layoutMenu')?.classList.remove('open'); closeModal(); closeDrawer(); $('#pfMenu')?.classList.remove('open'); }
  if (e.altKey && (e.key === 'h' || e.key === 'H')) $('#maskBtn').click();
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); $('#q').focus(); }
  if (e.key === 'Enter' && e.target.matches('[data-collapse]')) e.target.click();
});
document.addEventListener('change', e => {
  const id = e.target.id;
  if (id === 'bScope') { state.bScope = e.target.value; renderMarket(); balance(); }
  if (id === 'hmScope' || id === 'hmScopeM') { state.hmScope = e.target.value; renderHeat(); if (modalKind === 'heat') $('#mHeat').innerHTML = heatHtml(true); fitHeat(); }
  if (id === 'hmSort' || id === 'hmSortM') { state.hmSort = e.target.value; renderHeat(); if (modalKind === 'heat') $('#mHeat').innerHTML = heatHtml(true); fitHeat(); }
  if (id === 'mPf') { state.pf = e.target.value; store.set('pf', state.pf); pfMenu(); renderMoney(); $('#mBody').innerHTML = moneyExpanded(); }
  if (id === 'afType') { const v = e.target.value; $('#afValWrap').style.display = v === 'pa' || v === 'pb' ? '' : 'none'; }
});
document.addEventListener('input', e => {
  if (e.target.id === 'eqQ') { state.eqQ = e.target.value; state.eqAll = false; $('#eqBox').innerHTML = eqTable(bookFor(state.pf).eq, false); eqCountUpd(); return; }
  if (e.target.id === 'wlQ') { state.wlQ = e.target.value; const pos = e.target.selectionStart; renderWatch(); const i = $('#wlQ'); i.focus(); i.setSelectionRange(pos, pos); return; }
  if (e.target.id === 'mSearch') { mFilter = e.target.value; $('#mTable').innerHTML = eqTable(bookFor(state.pf).eq, true, mFilter); }
  if (e.target.id === 'idxQ') { const g = ($('#idxG .on') || {}).dataset?.ig || 'all'; const pos = e.target.selectionStart; $('#mBody').innerHTML = allIndices(e.target.value, g); const q = $('#idxQ'); q.focus(); q.setSelectionRange(pos, pos); }
});
document.addEventListener('submit', e => {
  if (e.target.id !== 'alertForm') return; e.preventDefault();
  const sym = $('#afSym').value.trim(); const ty = $('#afType'); const v = $('#afVal').value;
  if (!sym) return;
  if ((ty.value === 'pa' || ty.value === 'pb') && !v) { $('#afVal').focus(); toast('Enter a price for this alert'); return; }
  const desc = ty.options[ty.selectedIndex].text + (ty.value === 'pa' || ty.value === 'pb' ? ' ₹' + (+v).toLocaleString('en-IN') : '');
  state.myAlerts.push({ id: Date.now(), sym, desc }); closeModal(); state.alertF = 'mine'; renderAlerts(); renderTop(); toast(`Alert saved for ${sym}`);
});
function eqCountUpd() { const l = bookFor(state.pf).eq, n = eqFilt(l).length, on = state.eqQ || state.eqBand !== 'all' || state.eqTrend !== 'all' || state.eqSec !== 'all' || state.eqDay !== 'all'; const c = $('#eqCount'); if (c) c.innerHTML = on ? `<b>${n}</b> of ${l.length} <button class="linkbtn" id="eqClear">Clear</button>` : `${l.length} shares`; }
document.addEventListener('change', e => { const m = { eqBand: 'eqBand', eqTrend: 'eqTrend', eqSec: 'eqSec' }[e.target.id]; if (m) { state[m] = e.target.value; state.eqAll = false; renderMoney(); } });
document.addEventListener('click', e => { const c = e.target.closest('.sigchip'); if (c && !e.target.closest('.sigpop button')) { if (e.target.closest('.sigpop')) return; c.classList.toggle('open'); } });
/* section bar: arrows and edge fades when it scrolls */
function navEdges() { const w = $('#secnavIn'), bx = $('#navbox'); if (!w || !bx) return; const l = w.scrollLeft > 4, r = w.scrollLeft + w.clientWidth < w.scrollWidth - 4; bx.classList.toggle('fl', l); bx.classList.toggle('fr', r); }
$('#secnavIn').addEventListener('scroll', navEdges, { passive: true });
['navL', 'navR'].forEach(id => $('#' + id).addEventListener('click', e => { e.stopPropagation(); const w = $('#secnavIn'); w.scrollBy({ left: (id === 'navL' ? -1 : 1) * w.clientWidth * 0.7, behavior: 'smooth' }); }));
addEventListener('resize', navEdges);
/* tooltips */
const tip = $('#tip');
document.addEventListener('mouseover', e => { const t = e.target.closest('[data-tip]'); if (!t) { tip.classList.remove('show'); return; } tip.innerHTML = (t.dataset.tipH ? `<b class="th">${esc(t.dataset.tipH)}</b>` : '') + esc(t.dataset.tip); tip.classList.toggle('pop', t.classList.contains('dot')); tip.classList.add('show'); const r = t.getBoundingClientRect(); const w = Math.min(320, tip.offsetWidth); let x = r.left + r.width / 2 - w / 2; x = Math.max(8, Math.min(innerWidth - w - 8, x)); let y = r.top - tip.offsetHeight - 8; if (y < 8) y = r.bottom + 8; tip.style.left = x + 'px'; tip.style.top = y + 'px'; });
document.addEventListener('focusin', e => { const t = e.target.closest('.dot'); if (t) t.dispatchEvent(new MouseEvent('mouseover', { bubbles: true })); });
/* scroll spy + sticky state + fab hide */
let lastY = 0, ticking = false, curNav = null, secTops = [];
function measure() { secTops = SECTIONS.map(s => { const el = document.getElementById('sec-' + s.id); return el && !el.classList.contains('hidden-sec') ? [s.id, el.getBoundingClientRect().top + scrollY] : null; }).filter(Boolean); }
function onScroll() {
  if (ticking) return; ticking = true;
  requestAnimationFrame(() => {
    ticking = false;
    const y = scrollY;
    const nav = document.getElementById('secnav'); const st = nav.offsetTop - y <= 60; if (nav.classList.contains('stuck') !== st) nav.classList.toggle('stuck', st);
    let cur = null; for (const [id, top] of secTops) { if (top - y < 150) cur = id; }
    if (cur !== curNav) {
      curNav = cur;
      const wrap = document.getElementById('secnavIn');
      navEdges(); $$('#secnavIn a[data-nav]').forEach(a => { const on = a.dataset.nav === cur; a.classList.toggle('on', on); if (on) { const l = a.offsetLeft - wrap.clientWidth / 2 + a.offsetWidth / 2; wrap.scrollTo({ left: Math.max(0, l), behavior: 'smooth' }); } });
    }
    const fab = document.getElementById('fab');
    if (y > lastY + 4 && y > 300) fab.classList.add('hide'); else if (y < lastY - 4) fab.classList.remove('hide');
    lastY = y;
  });
}
addEventListener('scroll', onScroll, { passive: true });
let rz, lastW = innerWidth; addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => { if (innerWidth !== lastW) { lastW = innerWidth; fitHeat(); renderMarket(); balance(); } measure(); }, 200); });
new ResizeObserver(() => measure()).observe(document.getElementById('sections'));

function boot() {
  buildSections(); renderAll();
  $('#faqList').innerHTML = FAQ.map(([q, a]) => `<details><summary>${q}</summary><p>${a}</p></details>`).join('');
  if (store.get('setupHidden', false)) $('#setupChip')?.remove();
  if (store.get('extHidden', false)) $('#extBanner')?.remove();
  layoutMenu();
  const dn = store.get('density', 'detailed'); document.body.classList.toggle('compact', dn === 'compact'); $$('[data-density]').forEach(b => b.classList.toggle('on', b.dataset.density === dn)); if (dn === 'compact') chartH = 200;
  measure(); onScroll(); navEdges(); setTimeout(navEdges, 300);
}
boot();
