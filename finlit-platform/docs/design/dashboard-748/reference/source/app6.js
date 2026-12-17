/* ================= Scale rules: summary → top N ranked → "See all" in a drawer ================= */
const LIM = { alerts: 5, col: 3, ind: 4, div: 3 };
const dayN = w => +(String(w).match(/\d+/) || [0])[0];
const RESULTS_MKT = [{ sym: 'MASON', what: 'Board met on results · figures not filed yet', when: '14 Dec' }];
const DIV_UP = [];
const ORIG = { alerts: ALERTS.slice(), ipos: IPOS.slice(), filings: FILINGS.slice(), ind: INDUSTRY_CHANGES.slice(), wres: WEEK.results.slice(), wrec: WEEK.records.slice(), meets: WEEK.meets.slice(), rmkt: RESULTS_MKT.slice(), div: DIV_UP.slice() };
const heldVal = sym => HOLD.filter(h => h.sym === sym).reduce((a, h) => a + h.val, 0);

/* deterministic sample data for the busy-week preview */
function hash(s) { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return (h >>> 0) / 4294967296; }
function busyData() {
  const uniq = [...new Map([...HOLD].sort((a, b) => b.val - a.val).map(h => [h.sym, h])).values()];
  const days = ['15 Dec', '15 Dec', '14 Dec', '13 Dec', '12 Dec', '12 Dec', '11 Dec', '10 Dec', '9 Dec', '8 Dec'];
  const al = uniq.slice(0, 30).map((h, i) => { const r = hash(h.sym), q = hash(h.sym + 'r'); const p = Math.round((r * 120 - 35) * 10) / 10, v = Math.round((q * 50 - 8) * 10) / 10; const d = days[i % days.length];
    return { id: 1000 + i, kind: 'Results', sym: h.sym, date: d, head: `${p >= 0 ? 'Profit grew' : 'Profit fell'} (Sep 2026 quarter)`, fig: `Profit ${p >= 0 ? '+' : '−'}${Math.abs(p)}% · Revenue ${v >= 0 ? '+' : '−'}${Math.abs(v)}%`, figNote: 'Sep 2026 against Sep 2025', from: `Revenue ${v >= 0 ? '+' : '−'}${Math.abs(v)}%`, to: `Net profit ${p >= 0 ? '+' : '−'}${Math.abs(p)}%`, full: 'Sample alert for the busy-week preview. Real alerts carry the full quarter, year and previous-quarter comparison.', link: 'company report', sample: true }; });
  const ind = ['Banks', 'Auto Components', 'Industrial Products', 'Capital Markets'].map((n, i) => ({ id: 1100 + i, kind: 'Industry change', sym: uniq.find(h => h.ind === n)?.sym || uniq[i].sym, date: days[i * 2], head: `${n}: moved to "${['Below trend', 'Losing steam', 'Bouncing back after a deep fall', 'Rising together'][i]}"`, fig: `Rank ${5 + i * 7} of 37`, figNote: `Rank ${5 + i * 7} of 37 industries`, from: 'Steady', to: ['Below trend', 'Losing steam', 'Bouncing back after a deep fall', 'Rising together'][i], full: 'Sample alert for the busy-week preview.', link: 'Sector Pulse', sample: true }));
  const wd = ['Mon 15', 'Tue 16', 'Wed 17', 'Thu 18', 'Fri 19'];
  const wres = uniq.slice(4, 34).map((h, i) => ({ sym: h.sym, what: 'Board meeting on Sep quarter results', when: wd[Math.floor(hash(h.sym + 'd') * 5)] + ' Dec' })).sort((a, b) => a.when.localeCompare(b.when));
  const wrec = uniq.slice(10, 28).map((h, i) => ({ sym: h.sym, what: i % 5 === 0 ? 'Bonus 1:1 record date' : `Interim dividend ₹${(1 + Math.round(hash(h.sym + 'x') * 18))} a share`, when: wd[i % 5] + ' Dec' }));
  const meets = uniq.slice(30, 52).map((h, i) => ({ sym: h.sym, what: 'Analyst / investor meet schedule filed', when: 'Filed ' + (15 - (i % 7)) + ' Dec' }));
  const rmkt = UNI.slice(0, 46).map((u, i) => ({ sym: u.s, what: i % 3 ? 'Results filed' : 'Board met on results · figures not filed yet', when: (15 - (i % 4)) + ' Dec' }));
  const ipos = [...IPOS, ...['Northline Foods', 'Kaveri Seeds Tech', 'Arvind Cables', 'Sahyadri Logistics', 'Prism Polymers', 'Coastal Agro'].map((n, i) => ({ name: n + ' (sample)', kind: i % 2 ? 'SME' : 'Mainboard', band: `₹${90 + i * 17}–${96 + i * 17}`, size: `₹${120 + i * 85} Cr`, sub: (hash(n) * 9).toFixed(2) + '×', close: (16 + (i % 4)) + ' Dec', today: false }))];
  const filings = [...FILINGS, ...uniq.slice(0, 34).map((h, i) => ({ sym: h.sym, text: ['Outcome of board meeting', 'Change in key managerial personnel', 'Investor presentation', 'Credit rating update', 'Allotment of securities'][i % 5], when: i < 12 ? 'Today' : 'Yesterday', yours: true }))];
  const indc = ['Banks', 'Auto Components', 'Industrial Products', 'Capital Markets', 'Pharmaceuticals', 'Realty', 'Power', 'Chemicals'].map((n, i) => ({ name: n, share: Math.round((8 - i) * 1.3 * 10) / 10, from: ['Steady', 'Rising together', 'Below trend', 'Losing steam'][i % 4], to: ['Below trend', 'Losing steam', 'Bouncing back after a deep fall', 'Rising together'][i % 4], good: [false, null, true, true][i % 4] }));
  const div = uniq.slice(12, 30).map((h, i) => ({ sym: h.sym, amt: 1 + Math.round(hash(h.sym + 'v') * 24), when: wd[i % 5] + ' Dec', est: Math.round(heldVal(h.sym) * 0.006) }));
  return { alerts: [...al, ...ind], ind: [...INDUSTRY_CHANGES, ...indc], wres, wrec, meets, rmkt, ipos, filings, div };
}
function setBusy(on) {
  state.busy = on; store.set('busy', on);
  const B = on ? busyData() : null;
  const put = (arr, v) => arr.splice(0, arr.length, ...v);
  put(ALERTS, on ? B.alerts : ORIG.alerts); put(IPOS, on ? B.ipos : ORIG.ipos); put(FILINGS, on ? B.filings : ORIG.filings); put(INDUSTRY_CHANGES, on ? B.ind : ORIG.ind);
  put(WEEK.results, on ? B.wres : ORIG.wres); put(WEEK.records, on ? B.wrec : ORIG.wrec); put(WEEK.meets, on ? B.meets : ORIG.meets); put(RESULTS_MKT, on ? B.rmkt : ORIG.rmkt); put(DIV_UP, on ? B.div : ORIG.div);
  document.body.classList.toggle('busy', on);
}
if (store.get('busy', false)) setBusy(true);

/* ---------- drawer list with search ---------- */
let LIST = null;
function openList(title, sub, items, rowFn, opts = {}) {
  LIST = { items, rowFn, groupBy: opts.groupBy, q: '' };
  openDrawer(title, `<p class="muted" style="margin:0 0 10px;font-size:13px">${sub}</p>${items.length > 8 ? `<label class="search dsearch"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input id="listQ" type="search" placeholder="Search ${items.length}" autocomplete="off"></label>` : ''}<div id="listBody"></div>`);
  drawList();
}
function drawList() {
  if (!LIST) return; const q = LIST.q.toLowerCase();
  const it = LIST.items.filter(x => !q || JSON.stringify(x).toLowerCase().includes(q));
  let html = '';
  if (LIST.groupBy) { const g = {}; it.forEach(x => { const k = LIST.groupBy(x); (g[k] = g[k] || []).push(x); }); html = Object.entries(g).map(([k, v]) => `<div class="dgrp"><span>${k}</span><b>${v.length}</b></div>${v.map(LIST.rowFn).join('')}`).join(''); }
  else html = it.map(LIST.rowFn).join('');
  $('#listBody').innerHTML = html || '<div class="empty">Nothing matches.</div>';
}
document.addEventListener('input', e => { if (e.target.id === 'listQ') { LIST.q = e.target.value; drawList(); } });
const seeAll = (id, n, label) => `<button class="seeall" data-see="${id}">${label || `See all ${n}`} <span aria-hidden="true">→</span></button>`;

/* ---------- Alerts: summary + ranked list ---------- */
Object.assign(state, { alertSort: store.get('alertSort', 'hold') });
function alertRank(gs) {
  return [...gs].sort(state.alertSort === 'new' ? (a, b) => dnum(b.date) - dnum(a.date) : (a, b) => (b.hv - a.hv) || (dnum(b.date) - dnum(a.date)));
}
const dnum = d => { const [dd, mm] = d.split(' '); return ({ Oct: 10, Nov: 11, Dec: 12 }[mm] || 0) * 100 + +dd; };
function alertRow(g) {
  const kt = `<span class="tag ${g.kind === 'Results' ? 'a' : 'b'}">${g.kind === 'Results' ? 'Results' : 'Industry'}</span>`;
  const u = HOLD.find(h => h.sym === g.sym) || WATCH.find(w => w.sym === g.sym) || {};
  return `<button class="arow" data-alert="${g.ids[0]}"><span class="ak">${kt}</span><span class="as"><b>${lab(g.sym)}</b><small>${esc(u.name || '')}</small></span><span class="af">${g.line}<small>${esc(g.note)}${g.items.length > 1 ? ` · ${g.items.length} alerts` : ''}</small></span><span class="ah">${g.hv ? amt(money(g.hv)) : '<span class="faint">Following</span>'}<small>${g.hv ? 'you hold' : ''}</small></span><span class="ad">${g.date}</span><span class="ago">›</span></button>`;
}
function renderAlerts() {
  const f = state.alertF, mine = state.myAlerts;
  const AG = alertGroups().map(g => ({ ...g, hv: heldVal(g.sym) }));
  const res = AG.filter(g => g.kind === 'Results'), ind = AG.filter(g => g.kind !== 'Results');
  const up = res.filter(g => g.up).length, dn = res.length - up;
  const counts = { all: AG.length, res: res.length, ind: ind.length, mine: mine.length };
  const list = alertRank(f === 'res' ? res : f === 'ind' ? ind : AG);
  const newest = AG.length ? AG.map(g => g.date).sort((a, b) => dnum(b) - dnum(a))[0] : null;
  const mineHtml = mine.length ? `<div class="alist">${mine.map(m => `<div class="arow"><span class="ak"><span class="tag g">Yours</span></span><span class="as"><b>${esc(m.sym)}</b></span><span class="af">${esc(m.desc)}<small>Created ${SNAP.dateLabel}</small></span><span class="ah"></span><span class="ad">Active</span><button class="btn sm ghost" data-delalert="${m.id}">Remove</button></div>`).join('')}</div>` : `<div class="empty"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/></svg>None set by you yet. An alert can watch a price, a fundamental score band, a results date or a new filing. <button class="btn sm" id="newAlert2" style="margin-left:auto">Create one</button></div>`;
  const summary = `<div class="asum">
     <div class="asc"><span class="k">Results</span><b>${res.length}</b><span class="mini"><span class="b"><i class="u" style="width:${res.length ? up / res.length * 100 : 0}%"></i><i class="d" style="width:${res.length ? dn / res.length * 100 : 0}%"></i></span><span><b class="up">${up}</b> profit up · <b class="dn">${dn}</b> down</span></span></div>
     <div class="asc"><span class="k">Industry moves</span><b>${ind.length}</b><span class="mini"><span>${ind.length ? 'in industries you hold' : 'none this month'}</span></span></div>
     <div class="asc"><span class="k">Set by you</span><b>${mine.length}</b><span class="mini">${mine.length ? '<span>active</span>' : '<button class="linkbtn" id="newAlert3" style="padding:0">Create one</button>'}</span></div>
     <div class="asc"><span class="k">Newest</span><b style="font-size:16px">${newest || '—'}</b><span class="mini"><span>${state.busy ? `${AG.filter(g => g.date === '15 Dec').length} today` : 'nothing new since your last visit'}</span></span></div>
   </div>`;
  const lim = LIM.alerts;
  $('#body-alerts').innerHTML = `${state.busy ? '<div class="samplebar">Busy-week preview · sample alerts, results and filings. Turn it off in Customise.</div>' : ''}${summary}
   <div class="tabrow"><div class="seg sm" id="alertSeg">${[['all', 'All'], ['res', 'Results'], ['ind', 'Industry moves'], ['mine', 'Set by you']].map(([k, l]) => `<button data-af="${k}" class="${f === k ? 'on' : ''}">${l} · ${counts[k]}</button>`).join('')}</div>
     ${f === 'mine' ? '' : `<div class="sortpick"><span>Order</span><div class="seg sm">${[['hold', 'Biggest holding'], ['new', 'Newest']].map(([k, l]) => `<button data-asort="${k}" class="${state.alertSort === k ? 'on' : ''}">${l}</button>`).join('')}</div></div>`}</div>
   ${f === 'mine' ? mineHtml : `<div class="alist">${list.slice(0, lim).map(alertRow).join('')}</div>${list.length > lim ? `<div class="morerow">${seeAll('alerts', list.length, `See all ${list.length} alerts`)}<span class="faint" style="font-size:12px">${list.length - lim} more · search and filter in the panel</span></div>` : ''}`}
   <div class="lblrow"><span class="lbl">Your industries that changed state · week to 11 Dec</span><span class="faint" style="font-size:12px">${INDUSTRY_CHANGES.length} of your 30 · % = share of your shares</span></div>
   ${indTable(INDUSTRY_CHANGES.slice().sort((a, b) => b.share - a.share).slice(0, LIM.ind))}
   ${INDUSTRY_CHANGES.length > LIM.ind ? `<div class="morerow">${seeAll('ind', INDUSTRY_CHANGES.length, `See all ${INDUSTRY_CHANGES.length} industries`)}</div>` : ''}
   <p class="faint" style="font-size:12px;margin:10px 2px 0">Alerts describe reported numbers and past price moves. They are information, not investment advice.</p>`;
}
function indTable(rows) {
  return `<div class="tbl itbl"><table><thead><tr><th class="l">Industry</th><th>Your share</th><th class="hide-sm">Last week</th><th class="hide-sm"></th><th class="hide-sm">This week</th><th class="hide-sm">Read</th></tr></thead><tbody>${rows.map(c => `<tr class="click" data-go="${c.name} on Sector Pulse"><td class="l"><span class="nm">${c.name}<span class="show-sm ichg"><span class="tag ${stTag(c.from)}">${c.from}</span> → <span class="tag ${stTag(c.to)}">${c.to}</span></span></span></td><td class="num">${c.share}%</td><td class="hide-sm"><span class="tag ${stTag(c.from)}">${c.from}</span></td><td class="hide-sm faint">→</td><td class="hide-sm"><span class="tag ${stTag(c.to)}">${c.to}</span></td><td class="hide-sm ${c.good === true ? 'up' : c.good === false ? 'dn' : 'faint'}">${c.good === true ? '▲ Improved' : c.good === false ? '▼ Weakened' : '● Mixed'}</td></tr>`).join('')}</tbody></table></div>`;
}

/* ---------- Week ahead: 3 per column, full lists in the drawer ---------- */
function colList(id, items, rowFn, emptyHtml) {
  if (!items.length) return emptyHtml;
  return items.slice(0, LIM.col).map(rowFn).join('') + (items.length > LIM.col ? seeAll(id, items.length, `See all ${items.length}`) : '');
}
const wRow = i => row(lab(i.sym), esc(i.what), `<span class="datebox">${i.when.replace('Filed ', '')}</span>`, /Filed/.test(i.when) ? 'filed' : '');
function renderWeek() {
  const yours = WEEK.results.filter(r => heldVal(r.sym) > 0);
  const byDay = WEEK.results.reduce((m, r) => (m[r.when] = (m[r.when] || 0) + 1, m), {});
  const busiest = Object.entries(byDay).sort((a, b) => b[1] - a[1])[0];
  $('#body-week').innerHTML = `${WEEK.results.length ? `<div class="wsum"><b>${WEEK.results.length}</b> of your companies report results this week${busiest ? ` · busiest day <b>${busiest[0]}</b> with ${busiest[1]}` : ''} · <b>${WEEK.records.length}</b> record dates · <b>${WEEK.meets.length}</b> meets</div>` : ''}<div class="ncols">
    ${colBox('cal', 'Results due', WEEK.results.length, `Board meetings on results for your ${allHold.length > 0 ? 116 : 0} companies`, 'Results', colList('wres', [...WEEK.results].sort((a, b) => (dayN(a.when) - dayN(b.when)) || (heldVal(b.sym) - heldVal(a.sym))), wRow, emptyBox('cal', 'No results dates this week', 'None of your companies has a board meeting on results from 15 to 21 Dec.')))}
    ${colBox('ppl', 'Analyst and investor meets', WEEK.meets.length, 'Meet schedules your companies filed in the last 7 days', 'Filings', colList('meets', WEEK.meets, wRow, emptyBox('ppl', 'No meets filed', 'Meet schedules show here once filed.')))}
    ${colBox('tag', 'Record dates, AGMs, bonus and splits', WEEK.records.length, 'Announced for the next two weeks', 'Corporate actions', colList('wrec', [...WEEK.records].sort((a, b) => dayN(a.when) - dayN(b.when)), wRow, emptyBox('tag', 'Nothing announced yet', 'Record dates show here with the amount per share.')), (WEEK.recent.length ? `<button class="recentlink" data-see="recent"><span>Recently passed</span><b>${WEEK.recent.length} →</b></button>` : ''))}
  </div>`;
}

/* ---------- News: same rule ---------- */
const ipoRow = i => `<div class="nrow" data-go="${esc(i.name)} IPO page"><div class="w"><b>${esc(i.name)}</b><span>${i.kind} · ${i.band} · ${i.size}</span></div><div class="nr"><span class="cpill${i.today ? ' today' : ''}">${i.today ? 'Closes today' : 'Closes ' + i.close}</span><small>${/×/.test(i.sub) ? i.sub + ' subscribed' : i.sub}</small></div></div>`;
const filRow = f => `<div class="nrow" data-go="${esc(lab(f.sym))} filing"><div class="w"><b>${esc(lab(f.sym))}${f.yours ? ' <span class="tag" style="font-size:10px">Yours</span>' : ''}</b><span class="clamp2">${esc(f.text)}</span></div><div class="nr"><span class="faint" style="font-weight:600;font-size:12.5px">${f.when}</span></div></div>`;
const resRow = r => row(lab(r.sym), esc(r.what), `<span class="datebox">${r.when}</span>`);
function renderNews() {
  const mine = state.newsScope === 'mine';
  const rl = mine ? RESULTS_MKT.filter(r => heldVal(r.sym) > 0) : RESULTS_MKT;
  const res = rl.length ? colList('rmkt', rl, resRow, '') + (rl.length === 1 ? `<div class="nfill">${ICO.cal}<span>No other board meetings on results this week. New dates show here as companies file them.</span></div>` : '') : emptyBox('cal', 'Nothing from your companies', 'None of your companies reported or met on results this week.');
  const ipoL = [...IPOS].sort((a, b) => (b.today - a.today) || parseFloat(b.sub) - parseFloat(a.sub));
  const ipo = mine ? emptyBox('rup', 'No IPOs you follow', 'Follow an open IPO to see it here.') : colList('ipos', ipoL, ipoRow, '');
  const fl = FILINGS.filter(f => !mine || f.yours);
  const closeToday = IPOS.filter(i => i.today).length;
  $('#body-news').innerHTML = `<div class="ncols">
    ${colBox('cal', 'Results this week', rl.length, mine ? 'Your companies only' : 'Board meetings due and the latest filed', 'Results', res)}
    ${colBox('rup', 'IPO open now', mine ? 0 : IPOS.length, `${closeToday} close today · biggest demand first`, 'IPO calendar', ipo, mine ? '' : '<p class="nnote">The offer document is the final word on every issue.</p>')}
    ${colBox('doc', 'Latest filings', fl.length, mine ? 'Filed by companies you hold or follow' : 'Exchange filings, newest first', 'News & filings', colList('fil', fl, filRow, emptyBox('doc', 'No filings', 'Nothing filed yet today.')))}
  </div>`;
}

/* ---------- "See all" handler ---------- */
const alertDetailBack = () => `<button class="linkbtn" data-see="alerts" style="padding:0 0 10px">← All alerts</button>`;
document.addEventListener('click', e => {
  const b = e.target.closest('[data-see]'); if (!b) return; e.preventDefault(); e.stopPropagation();
  const k = b.dataset.see;
  if (k === 'alerts') { const f = state.alertF; const AG = alertRank(alertGroups().map(g => ({ ...g, hv: heldVal(g.sym) })).filter(g => f === 'all' || (f === 'res' ? g.kind === 'Results' : g.kind !== 'Results')));
    openList(`Alerts · ${AG.length}`, state.alertSort === 'new' ? 'Newest first. Open one for the full detail.' : 'Biggest holding first, then newest. Open one for the full detail.', AG, g => alertRow(g).replace('class="arow"', 'class="arow inpanel"'), { groupBy: state.alertSort === 'new' ? g => g.date : g => g.hv >= 3e5 ? 'Holdings over ₹3 lakh' : g.hv >= 1e5 ? 'Holdings of ₹1–3 lakh' : g.hv > 0 ? 'Holdings under ₹1 lakh' : 'Stocks you follow' }); }
  if (k === 'ind') openList(`Industries that changed state · ${INDUSTRY_CHANGES.length}`, 'Week to 11 Dec, biggest share of your shares first.', [INDUSTRY_CHANGES.slice().sort((a, b) => b.share - a.share)], indTable);
  if (k === 'wres') openList(`Results due · ${WEEK.results.length}`, 'Board meetings on results for your companies, by day.', [...WEEK.results].sort((a, b) => dayN(a.when) - dayN(b.when)), wRow, { groupBy: r => r.when });
  if (k === 'meets') openList(`Analyst and investor meets · ${WEEK.meets.length}`, 'Meet schedules filed in the last 7 days.', WEEK.meets, wRow);
  if (k === 'wrec') openList(`Record dates, AGMs, bonus and splits · ${WEEK.records.length}`, 'Announced for the next two weeks, by day.', [...WEEK.records].sort((a, b) => dayN(a.when) - dayN(b.when)), wRow, { groupBy: r => r.when });
  if (k === 'rmkt') openList(`Results this week · ${RESULTS_MKT.length}`, 'Board meetings and results filed, newest first.', RESULTS_MKT, resRow, { groupBy: r => r.when });
  if (k === 'ipos') openList(`IPOs open now · ${IPOS.length}`, 'Closing today first, then by demand.', [...IPOS].sort((a, b) => (b.today - a.today) || parseFloat(b.sub) - parseFloat(a.sub)), ipoRow, { groupBy: i => i.today ? 'Closes today' : 'Closes later' });
  if (k === 'fil') { const fl = FILINGS.filter(f => state.newsScope !== 'mine' || f.yours); openList(`Latest filings · ${fl.length}`, 'Exchange filings, newest first.', fl, filRow, { groupBy: f => f.when }); }
  if (k === 'allsec') { const { secs, row } = window._allSec; openList(`Today's move · ${secs.length} sectors`, `<b class="up">${secs.filter(x => x.c > 0).length} up</b> · <b class="dn">${secs.filter(x => x.c <= 0).length} down</b> · weighted by market value, live at ${SNAP.time} IST.`, secs, row, { groupBy: x => x.c > 0 ? 'Rising' : 'Falling' }); }
  if (k === 'recent') openList(`Recently passed · ${WEEK.recent.length}`, 'Record dates and board meetings that have already happened.', WEEK.recent, i => row(lab(i.sym), esc(i.what), `<span class="datebox faint">${i.when}</span>`));
  if (k === 'readings') openDrawer('The six readings behind today\u2019s verdict', `<div class="verdict" style="margin:0 0 12px"><span class="tag g">1 good sign</span><span class="tag a">3 mixed</span><span class="tag r">2 warnings</span></div><div class="readd">${readingsHtml()}</div>`);
  if (k === 'mysec') { renderMySecDrawer(); }
  if (k === 'div') openList(`Coming up · ${DIV_UP.length} record dates`, 'Amount per share and what your shares would receive, before tax.', DIV_UP, divRow, { groupBy: d => d.when });
  if (k === 'heatall') openExpand('heat');
  if (k === 'eq') openExpand('money');
  if (k === 'wl') openExpand('watch');
}, true);
document.addEventListener('click', e => { const a = e.target.closest('#drawer [data-alert]'); if (a) setTimeout(() => { const body = $('#dBody'); if (body && !body.querySelector('[data-see="alerts"]')) body.insertAdjacentHTML('afterbegin', alertDetailBack()); }, 0); });
const divRow = d => row(lab(d.sym), `₹${d.amt} a share`, `<span class="datebox">${d.when}</span>`, d.est ? amt('≈ ₹' + d.est.toLocaleString('en-IN')) : '');
function renderMySecDrawer() {
  const { mine, stCls } = window._mySec || {}; if (!mine) return;
  openList(`Your sectors · ${mine.length}`, 'By share of your shares, with the Sector Pulse reading of the week to 11 Dec.', mine, m => `<div class="nrow" data-go="${m.s} on Sector Pulse"><div class="w"><b>${m.s}</b><span>${m.n} shares · ${m.inds} ${m.inds === 1 ? 'industry' : 'industries'}</span></div><div class="nr"><b class="num">${m.w.toFixed(m.w < 10 ? 1 : 0)}%</b><small><span class="tag ${stCls(m.st)}">${m.st}</span></small></div></div>`);
}
/* alert groups with correct signs (profit can fall) */
function alertGroups() {
  const m = {}; ALERTS.forEach(a => { const k = a.sym + '|' + a.kind; (m[k] = m[k] || []).push(a); });
  const sg = s => /[−-]/.test(s) ? 'dn' : 'up';
  const rd = s => s.replace(/([\d.]+)%/, (x, n) => Math.round(+n) + '%');
  return Object.values(m).map(items => { const a = items[0]; const res = a.kind === 'Results';
    const [p, r] = (a.fig.match(/[+−-]?[\d.]+%/g) || []);
    return { sym: a.sym, kind: a.kind, date: a.date, ids: items.map(x => x.id), items, up: res ? sg(p || '') === 'up' : null,
      line: res ? `<span class="${sg(p || '')}">Profit ${rd(p || '')}</span> <span class="faint">· revenue ${rd(r || '')}</span>` : `<span class="faint">Now</span> ${esc(a.to)}`,
      note: res ? 'Sep quarter, year on year' : (a.figNote || '') }; });
}
/* ---------- phone: one column at a time ---------- */
state.ptab = state.ptab || {};
function phoneTabs(container, labels, key) {
  if (!container) return;
  const on = Math.min(state.ptab[key] || 0, labels.length - 1);
  container.dataset.on = on; container.classList.add('ptwrap');
  container.insertAdjacentHTML('beforebegin', `<div class="seg sm ptabs" data-ptkey="${key}">${labels.map((l, i) => `<button data-pt="${i}" class="${i === on ? 'on' : ''}">${l}</button>`).join('')}</div>`);
}
document.addEventListener('click', e => { const b = e.target.closest('[data-pt]'); if (!b) return; const bar = b.closest('.ptabs'); const k = bar.dataset.ptkey; state.ptab[k] = +b.dataset.pt; bar.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); const c = bar.nextElementSibling; if (c) c.dataset.on = b.dataset.pt; });
const _rw = renderWeek, _rn = renderNews, _rs = renderSectors;
renderWeek = function () { _rw(); phoneTabs($('#body-week .ncols'), [`Results · ${WEEK.results.length}`, `Meets · ${WEEK.meets.length}`, `Record dates · ${WEEK.records.length}`], 'week'); };
renderNews = function () { _rn(); const mine = state.newsScope === 'mine'; phoneTabs($('#body-news .ncols'), [`Results · ${(mine ? RESULTS_MKT.filter(r => heldVal(r.sym) > 0) : RESULTS_MKT).length}`, `IPOs · ${mine ? 0 : IPOS.length}`, `Filings · ${FILINGS.filter(f => !mine || f.yours).length}`], 'news'); };
renderSectors = function () { _rs(); phoneTabs($('#body-sectors .grid2'), ['Today’s move', `Your sectors · ${(window._mySec && window._mySec.mine.length) || ''}`], 'sec'); };
if (innerWidth < 640) { LIM.alerts = 4; LIM.ind = 3; }
const _rm = renderMarket;
renderMarket = function () { _rm(); phoneTabs($('#body-market .mgrid'), ['Chart', 'Indices and breadth'], 'mkt'); };

document.addEventListener('click', e => { if (e.target.closest('#drawer [data-jump]')) $('#drawer').classList.remove('open'); }, true);
/* brief: keep height steady when switching Before open / At the open / Now / After close */
const _rb = renderBrief; renderBrief = function () { const b = $('#body-brief'); const h0 = b ? b.offsetHeight : 0; _rb(); if (b && innerWidth >= 900) { b.style.minHeight = ''; const h1 = b.offsetHeight; b.style.minHeight = Math.max(h0, h1, +(b.dataset.mh || 0)) + 'px'; b.dataset.mh = Math.max(+(b.dataset.mh || 0), h1); } };
