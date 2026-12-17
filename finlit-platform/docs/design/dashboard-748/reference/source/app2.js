const stTag = s => s === 'Below trend' ? 'r' : s === 'Losing steam' ? 'a' : /Bouncing|Rising/.test(s) ? 'g' : '';
/* ================= section registry ================= */
const SECTIONS = [
  { id: 'money', n: 1, title: 'Your money', short: 'Your money' },
  { id: 'alerts', n: 3, title: 'Alerts', short: 'Alerts' },
  { id: 'week', n: 4, title: 'Your week ahead', short: 'Week ahead' },
  { id: 'news', n: 5, title: 'News, results and IPOs', short: 'News & IPO' },
  { id: 'brief', n: 6, title: 'Market brief', short: 'Market brief' },
  { id: 'market', n: 7, title: 'The market', short: 'The market' },
  { id: 'sectors', n: 8, title: 'Sectors and industries', short: 'Sectors' },
  { id: 'divs', n: 9, title: 'Dividends', short: 'Dividends' },
  { id: 'flows', n: 11, title: 'FII / DII flows', short: 'FII / DII', pair: 'global' },
  { id: 'global', n: 12, title: 'Global markets', short: 'Global' },
  { id: 'heat', n: 13, title: 'Heatmap', short: 'Heatmap' }
];
SECTIONS.forEach((x, i) => x.n = i + 1);
const hiddenSecs = new Set(store.get('hidden', []));
const collapsedSecs = new Set(store.get('collapsed2', SECTIONS.filter(s => s.collapsed).map(s => s.id)));

function sectionShell(s, sub, tools, summary) {
  const c = collapsedSecs.has(s.id);
  return `<section class="card${c ? ' collapsed' : ''}${hiddenSecs.has(s.id) ? ' hidden-sec' : ''}" id="sec-${s.id}" data-sec="${s.id}">
    <div class="sh"><div class="collapsehead" data-collapse="${s.id}" role="button" aria-expanded="${!c}" tabindex="0" style="flex:1;min-width:0">
      <div style="min-width:0"><h2><span class="no">${String(s.n).padStart(2, '0')}</span>${s.title}</h2><p>${sub}</p></div>
      <span class="summaryline" id="sum-${s.id}">${(summary || '').split(' · ').filter(Boolean).map(x => `<span class="sc">${x}</span>`).join('')}</span>
      <svg class="chev" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="flex:none;color:var(--faint)"><path d="m6 9 6 6 6-6"/></svg>
    </div><div class="tools">${tools || ''}</div></div>
    <div class="body" id="body-${s.id}"></div></section>`;
}
const S = id => SECTIONS.find(s => s.id === id);
const expandBtn = id => `<button class="tbtn" data-expand="${id}" data-tip="Expanded view: every row and detail" aria-label="Expanded view"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg></button>`;

function buildSections() {
  const b = bookFor('all');
  const html = [];
  html.push(sectionShell(S('money'), 'Shares, funds, ETFs and your watchlist. Pick a portfolio, switch tabs or search any holding.', `
    ${expandBtn('money')}`));
  html.push(sectionShell(S('alerts'), 'Newest alerts on what you hold, biggest holding first. See all to search and filter.', `<button class="btn sm primary" id="newAlert"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6"><path d="M12 5v14M5 12h14"/></svg>Create an alert</button><button class="btn sm" data-go="Alerts page">All alerts →</button>`));
  html.push(sectionShell(S('week'), 'Results, meetings and record dates for the stocks you hold and follow.', `<span class="datechip">${WEEK.range}</span>`));
  html.push(sectionShell(S('news'), 'Results due, every IPO open now and the latest filings.', `<div class="seg sm" id="newsScope"><button data-ns="mine">Your stocks</button><button data-ns="market" class="on">Whole market</button></div>`));
  html.push(sectionShell(S('brief'), 'What happened before the open, at the open and so far today, in plain words.', `<span class="datechip">Updated ${SNAP.time} IST</span>${expandBtn('brief')}`));
  html.push(sectionShell(S('market'), 'Today so far · the Nifty 50, every index and how many stocks are rising.', `<button class="btn sm" id="allIdxBtn">All ${ALLIDX.length} indices →</button>${expandBtn('market')}`));
  html.push(sectionShell(S('sectors'), "Today's move by NSE sector, and Sector Pulse for the sectors you hold.", `<span class="datechip" data-tip="Sector Pulse reading of the week to 11 Dec. Daily updates were approved on 27 Nov and are not live yet.">Sector Pulse · 11 Dec</span>`));
  html.push(sectionShell(S('divs'), 'What your shares paid this financial year (FY27), and what is coming up.', `<span class="datechip">To ${SNAP.dateLabel.slice(4)}</span>`, `${amt('₹1,05,575')} received · 122 payouts · nothing due`));
  html.push('<div class="grid2">');
  html.push(sectionShell(S('flows'), 'Net buying (+) or selling (−) in the cash market, ₹ crore.', `<span class="datechip">NSE provisional · 14 Dec</span>`, 'FII +₹1,742 Cr · DII +₹812 Cr (14 Dec)'));
  html.push(sectionShell(S('global'), 'Overseas indices, commodities and currencies, each with its own date.', `<span class="datechip">${SNAP.time} IST</span>`, 'US −1.1% last night · Asia up now'));
  html.push('</div>');
  html.push(sectionShell(S('heat'), 'Colour is the day’s move. Pick any index, sector or industry.', `<span id="heatTools" class="tools" style="gap:8px"></span>${expandBtn('heat')}`));
  $('#sections').innerHTML = html.join('');
}

/* ================= KPIs, ticker, nav ================= */
function sparkNifty() { const d = [...NIFTY_CLOSES.slice(-20), NIFTY.level]; const mn = Math.min(...d), mx = Math.max(...d); const p = d.map((v, i) => (i ? 'L' : 'M') + (i * 60 / (d.length - 1)).toFixed(1) + ',' + (16 - (v - mn) / (mx - mn) * 14).toFixed(1)).join(''); return `<svg class="mini" width="60" height="18" viewBox="0 0 60 18" aria-hidden="true"><path d="${p}" fill="none" stroke="var(--green)" stroke-width="1.6"/></svg>`; }
function sparkFlows() { const d = FLOWS.slice(-12); const mx = Math.max(...d.map(r => Math.abs(r[1]))); return `<svg class="mini" width="60" height="18" viewBox="0 0 60 18" aria-hidden="true"><line x1="0" x2="60" y1="9" y2="9" stroke="var(--neutral)"/>${d.map((r, i) => { const h = Math.abs(r[1]) / mx * 8; return `<rect x="${i * 5}" y="${r[1] >= 0 ? 9 - h : 9}" width="3.4" height="${Math.max(.8, h)}" fill="${r[1] >= 0 ? 'var(--fii)' : 'var(--red)'}"/>`; }).join('')}</svg>`; }
function renderTop() {
  const b = bookFor('all');
  const n50 = IDXBY('Nifty 50');
  const tk = ['Nifty 50', 'BSE SENSEX', 'Nifty Bank', 'NIFTY MIDCAP 100', 'NIFTY Smallcap 100', 'Nifty IT', 'INDIA VIX', 'Nifty Pharma', 'Nifty Metal', 'Nifty Auto'].map(n => IDXBY(n)).filter(Boolean);
  const one = tk.map(x => `<span class="t"><b>${x.name.replace('BSE ', '')}</b>${lvl(x.lv)} <span class="${cls(x.c)}">${x.c > 0 ? '▲' : '▼'} ${pct(x.c)}</span></span>`).join('');
  $('#ticker').innerHTML = one + one; $('#tkTime').textContent = SNAP.time;
  const up = allHold.filter(h => h.chg > 0).length;
  $('#heroLine').innerHTML = `<span>Tue, 15 Dec</span><span>Live ${SNAP.time} IST</span><span><b>${allHold.length}</b> shares</span><span><b>7</b> funds</span><span><b>4</b> ETFs</span><span><b>${WATCH_ONLY.length}</b> followed</span>`;
  const newA = 0;
  $('#kpis').innerHTML = `
   <button class="kpi" data-jump="money"><span class="l">Your money today ${dot('Shares and ETFs at live prices; funds at the NAV of 14 Dec.')}</span><span class="v ${cls(b.totT)}">${amt(smoney(b.totT))} <small style="font-size:13px">${pct(b.totT / (b.tot - b.totT) * 100)}</small></span><span class="s">${up} of your ${allHold.length} shares are up · total ${amt(money(b.tot))}</span></button>
   <button class="kpi" data-jump="market"><span class="l">Nifty 50 · live ${sparkNifty()}</span><span class="v">${lvl(n50.lv)} <small class="${cls(n50.c)}" style="font-size:13px">${pct(n50.c)}</small></span><span class="s">Whole market: ${AGG.all[0].toLocaleString('en-IN')} up · ${AGG.all[2].toLocaleString('en-IN')} down</span></button>
   <button class="kpi" data-jump="alerts"><span class="l">Alerts</span><span class="v">${newA} new</span><span class="s">${alertGroups().length} this month · ${state.myAlerts.length} set by you</span></button>
   <button class="kpi" data-jump="news"><span class="l">Results and IPOs</span><span class="v">3 IPOs close today</span><span class="s">No results from your stocks today</span></button>
   <button class="kpi" data-jump="flows"><span class="l">FII · DII · 14 Dec ${sparkFlows()}</span><span class="v"><span class="up">+₹1,742</span> · <span class="up">+₹812</span> <small style="font-size:12px;color:var(--muted)">Cr</small></span><span class="s">FII bought for 1 day · DII for 3 days</span></button>`;
  $('#secnavIn').innerHTML = `<a href="#top" data-all="1" style="padding:0 12px"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>All sections</a>` +
    SECTIONS.filter(s => !hiddenSecs.has(s.id)).map(s => `<a href="#sec-${s.id}" data-nav="${s.id}"><span class="n">${s.n}</span>${s.short}</a>`).join('');
}

/* ================= 01 Your money ================= */
function renderMoney() {
  const b = bookFor(state.pf);
  const eqN = b.eq.length, etN = b.et.length, mfN = b.mf.length;
  const etH = b.et.filter(e => e.q > 0).length;
  const tabs = [['all', 'All', eqN + etH + mfN], ['eq', 'Equity', eqN], ['mf', '<span class="hide-sm">Mutual funds</span><span class="show-sm" style="display:inline">Funds</span>', mfN], ['etf', 'ETFs', etN], ['wl', 'Watchlist', WATCH.length]];
  if (!tabs.find(t => t[0] === state.tab && (t[2] > 0 || t[0] === 'all' || t[0] === 'wl'))) state.tab = 'all';
  const baseT = b.tot - b.totT;
  const upN = b.eq.filter(h => h.chg > 0.004).length + FUNDS.filter(f => f.chg > 0.004).length * (state.pf === 'all' ? 1 : 0) + b.et.filter(e => e.q > 0 && e.chg > 0.004).length;
  const dnN = b.eq.filter(h => h.chg < -0.004).length + FUNDS.filter(f => f.chg < -0.004).length * (state.pf === 'all' ? 1 : 0) + b.et.filter(e => e.q > 0 && e.chg < -0.004).length;
  const nY = typeof idxRet === 'function' ? idxRet('n', 366) : null;
  const head = `<div class="sumbar">
      <div class="sc"><span class="k">Value</span><b class="num">${amt(money(b.tot))}</b><small>${state.pf === 'all' ? 'All portfolios' : PF_LABEL(state.pf)}</small></div>
      <div class="sc"><span class="k">Today</span><b class="num ${cls(b.totT)}">${amt(smoney(b.totT))}</b><small><span class="${cls(b.totT)}">${pct(b.totT / baseT * 100)}</span> · <span class="up">${upN} up</span> · <span class="dn">${dnN} down</span></small></div>
      <div class="sc"><span class="k">1 year</span><b class="num ${state.pf === 'all' ? cls(RET1Y.all) : 'faint'}">${state.pf === 'all' ? pct(RET1Y.all, 1) : '—'}</b><small>${state.pf === 'all' && nY != null ? `Nifty 50 ${pct(nY, 1)}` : 'Worked out for all portfolios'}</small></div>
      <div class="sc"><span class="k">Holdings</span><b class="num">${eqN + etH + mfN}</b><small>${eqN} shares · ${mfN} funds · ${etH} ETFs</small></div>
    </div>
    <div class="tabrow"><div class="seg" id="moneyTabs">${tabs.map(t => `<button data-mt="${t[0]}" class="${state.tab === t[0] ? 'on' : ''}" ${t[2] === 0 && t[0] !== 'all' && t[0] !== 'wl' ? 'disabled style="opacity:.45;cursor:not-allowed"' : ''}>${t[1]} <span style="opacity:.7;font-weight:500">${t[2]}</span></button>`).join('')}</div><div class="pfctl"><div class="picker" id="pfPicker"><button class="pickbtn" id="pfBtn" aria-haspopup="true"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5h8v2"/></svg><span id="pfLbl"></span><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="m6 9 6 6 6-6"/></svg></button><div class="menu-pop" id="pfMenu"></div></div>    <button class="btn sm" id="maskBtn" aria-label="Hide or show amounts" data-tip="Hide amounts (Alt+H)"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg><span id="maskLbl">${document.body.classList.contains('masked') ? 'Show amounts' : 'Hide amounts'}</span></button></div></div>`;
  let table = '';
  if (state.tab === 'all') table = moneyAllTable(b);
  if (state.tab === 'eq') table = eqToolbar(b.eq) + `<div id="eqBox">${eqTable(b.eq, false)}</div>`;
  if (state.tab === 'wl') table = '<div id="wlBox"></div>';
  if (state.tab === 'mf') table = mfTable();
  if (state.tab === 'etf') table = etfTable(b.et);
  const mv = [...b.eq].sort((x, y) => y.chg - x.chg);
  const movers = [...mv.slice(0, 2), ...mv.slice(-2).reverse()];
  const mvHtml = `<div class="lblrow"><span class="lbl">Moved most today${state.pf !== 'all' ? ' · ' + PF_LABEL(state.pf) : ''}</span><span class="faint" style="font-size:12px">S = short-term trend · L = long-term trend</span></div>
    <div class="movers">${movers.map(h => `<button class="mv" data-go="${lab(h.sym)} company report"><div class="t"><span>${lab(h.sym)}</span><span class="${cls(h.chg)} num">${pct(h.chg)}</span></div><div class="i">${esc(h.name)} · ${esc(h.ind)}</div><div class="tr"><span>S</span>${trend(h.st)}<span>L</span>${trend(h.lt)}</div></button>`).join('')}</div>`;
  const sig = `<div class="sigline"><span class="lbl">What your stocks say</span>
    <span class="sigchip good" tabindex="0"><i></i><b>Profit grew at 90 of 112</b><span class="chev">ⓘ</span>
      <span class="sigpop" role="tooltip"><span class="tag g">Good sign</span><b class="t">Profit grew at 90 of 112</b><span class="d">Shares that have reported the September quarter, compared with the same quarter a year ago.</span><span class="split"><i style="width:${90 / 112 * 100}%;background:var(--green)"></i><i style="width:${22 / 112 * 100}%;background:var(--red)"></i></span><span class="legend"><span><i style="background:var(--green)"></i>90 grew</span><span><i style="background:var(--red)"></i>22 fell</span><span class="faint">2 not reported yet</span></span><button class="btn sm" data-go="List of the 22 that fell">See the 22 that fell →</button></span></span>
    <span class="sigchip" tabindex="0"><i></i><b>47 lead their peers, 19 lag</b><span class="chev">ⓘ</span>
      <span class="sigpop" role="tooltip"><span class="tag b">Insight</span><b class="t">47 lead their peers, 19 lag</b><span class="d">Price strength over 12 months, against companies in the same peer group. 3 are between ranking runs and 45 have no ranked peer group.</span><span class="split"><i style="width:${47 / 114 * 100}%;background:var(--green)"></i><i style="width:${19 / 114 * 100}%;background:var(--red)"></i><i style="width:${3 / 114 * 100}%;background:var(--border-strong)"></i></span><span class="legend"><span><i style="background:var(--green)"></i>47 lead</span><span><i style="background:var(--red)"></i>19 lag</span><span><i style="background:var(--border-strong)"></i>3 between runs</span><span class="faint">45 no peer group</span></span><button class="btn sm" data-go="Peer label list">See the names →</button></span></span>
   </div>`;
  const links = `<div class="links"><a href="#" data-go="All my investments">All my investments →</a><a href="#" data-go="Equity portfolio">Equity portfolio →</a><a href="#" data-go="MF portfolio">MF portfolio →</a><a href="#" data-go="ETF portfolio">ETF portfolio →</a></div>`;
  const wl = state.tab === 'wl';
  $('#body-money').innerHTML = head + table + (wl ? '' : sig + mvHtml + links);
  if (wl) renderWatch();
  $('#pfLbl').innerHTML = state.pf === 'all' ? 'All portfolios' : `${PF_LABEL(state.pf)}`;
  pfMenu();
}
function moneyAllTable(b) {
  const tot = b.tot || 1, all = state.pf === 'all';
  const fundsT = f => f.val * f.chg / (100 + f.chg);
  const etH = b.et.filter(e => e.q > 0); const etT = e => e.val * e.chg / (100 + e.chg);
  const big = (arr, val, name) => { if (!arr.length) return null; const x = [...arr].sort((p, q) => Math.abs(val(q)) - Math.abs(val(p)))[0]; return { n: name(x), v: val(x), go: name(x) }; };
  const ud = (arr, chg) => ({ up: arr.filter(x => chg(x) > 0.004).length, dn: arr.filter(x => chg(x) < -0.004).length, n: arr.length });
  const cls3 = [
    { k: 'eq', name: 'Equity', sub: `${b.eq.length} shares`, sw: 'var(--gold)', v: b.eqV, t: b.eqT, y1: all ? RET1Y.eq : null, u: ud(b.eq, h => h.chg), m: big(b.eq, h => h.today, h => lab(h.sym)) },
    b.mf.length && { k: 'mf', name: 'Mutual funds', sub: `${b.mf.length} funds · NAV 14 Dec`, sw: 'var(--ink-2)', v: b.mfV, t: b.mfT, y1: RET1Y.mf, u: ud(FUNDS, f => f.chg), m: big(FUNDS, fundsT, f => f.name.replace(/ Fund.*| \(folio 2\)/, '')) },
    b.et.length && { k: 'etf', name: 'ETFs', sub: `${etH.length} held${all ? ' · 1 followed' : ''}`, sw: 'var(--gold-2)', v: b.etV, t: b.etT, y1: all ? RET1Y.etf : null, u: ud(etH, e => e.chg), m: big(etH, etT, e => e.sym) }
  ].filter(Boolean);
  const pc = (t, v) => pct(t / (v - t) * 100);
  const udCell = u => `<div class="udc"><span class="b"><i class="u" style="width:${u.up / u.n * 100}%"></i><i class="d" style="width:${u.dn / u.n * 100}%"></i></span><span><b class="up">${u.up}</b> up · <b class="dn">${u.dn}</b> down</span></div>`;
  const rows = cls3.map(c => `<tr class="click" data-mt="${c.k}"><td class="l"><span class="sw" style="background:${c.sw}"></span><span class="nm">${c.name}<small>${c.sub}</small><small class="show-sm">${c.u.up} up · ${c.u.dn} down today</small></span></td>
     <td>${amt(money(c.v))}<span class="s2 show-sm ${cls(c.t)}">${amt(smoney(c.t))} · ${pc(c.t, c.v)}</span></td>
     <td class="hide-sm ${cls(c.t)}">${amt(smoney(c.t))}<span class="s2">${pc(c.t, c.v)}</span></td>
     <td class="hide-sm">${udCell(c.u)}</td>
     <td class="hide-sm">${c.m ? `<span class="bigm"><b>${esc(c.m.n)}</b><span class="${cls(c.m.v)}">${amt(smoney(c.m.v))}</span></span>` : '—'}</td>
     <td class="hide-sm ${c.y1 == null ? 'faint' : cls(c.y1)}">${c.y1 == null ? '—' : pct(c.y1, 1)}</td>
     <td class="hide-sm"><div class="share"><span class="b"><i style="width:${c.v / tot * 100}%;background:${c.sw}"></i></span>${Math.max(1, Math.round(c.v / tot * 100))}%</div></td>
     <td class="hide-sm go">›</td></tr>`).join('');
  const U = cls3.reduce((a, c) => ({ up: a.up + c.u.up, dn: a.dn + c.u.dn, n: a.n + c.u.n }), { up: 0, dn: 0, n: 0 });
  const totRow = `<tr class="total"><td class="l">Total</td><td>${amt(money(b.tot))}<span class="s2 show-sm ${cls(b.totT)}">${amt(smoney(b.totT))} · ${pc(b.totT, b.tot)}</span></td><td class="hide-sm ${cls(b.totT)}">${amt(smoney(b.totT))}<span class="s2">${pc(b.totT, b.tot)}</span></td><td class="hide-sm">${udCell(U)}</td><td class="hide-sm faint" style="font-weight:400;font-size:12px">Live ${SNAP.time} IST</td><td class="hide-sm ${all ? cls(RET1Y.all) : 'faint'}">${all ? pct(RET1Y.all, 1) : '—'}</td><td class="hide-sm">100%</td><td class="hide-sm"></td></tr>`;
  const note = state.pf !== 'all' ? `<p class="faint" style="font-size:12px;margin:8px 2px 0">Mutual funds are kept in separate fund books, so they show under All portfolios. 1-year returns are worked out for all portfolios together.</p>` : '';
  return `<div class="tbl atbl"><table><thead><tr><th class="l">Investments</th><th>Value<span class="show-sm" style="font-weight:500;font-size:11px">and today</span></th><th class="hide-sm">Today</th><th class="hide-sm">Up or down today</th><th class="hide-sm">Biggest move today</th><th class="hide-sm">1 year</th><th class="hide-sm">Share of total</th><th class="hide-sm"></th></tr></thead><tbody>${rows}${totRow}</tbody></table></div>${note}`;
}
function sortRows(a, [k, d]) {
  const v = h => k === 'abs' ? Math.abs(h.chg) : k === 'name' ? lab(h.sym) : k === 'score' ? (h.score ?? -1) : k === 'todayAmt' ? h.today : h[k];
  return [...a].sort((x, y) => { const p = v(x), q = v(y); return (typeof p === 'string' ? p.localeCompare(q) : p - q) * d; });
}
function th(label, key, st, l, extra = '') { const on = st[0] === key; return `<th class="sort${l ? ' l' : ''} ${extra}" data-sort="${key}">${label}<span class="ar">${on ? (st[1] < 0 ? '▼' : '▲') : '↕'}</span></th>`; }
function eqFilt(list) {
  const q = state.eqQ.trim().toLowerCase();
  return list.filter(h => (!q || (lab(h.sym) + ' ' + h.sym + ' ' + h.name + ' ' + h.ind + ' ' + h.sec).toLowerCase().includes(q))
    && (state.eqBand === 'all' || band(h.score)[0] === state.eqBand)
    && (state.eqTrend === 'all' || (state.eqTrend === 'up' ? /up/i.test(h.st) : state.eqTrend === 'down' ? /down/i.test(h.st) : !/up|down/i.test(h.st)))
    && (state.eqSec === 'all' || h.sec === state.eqSec)
    && (state.eqDay === 'all' || (state.eqDay === 'gain' ? h.chg > 0 : h.chg < 0)));
}
function eqToolbar(list) {
  const secs = [...new Set(list.map(h => h.sec))].sort();
  const n = eqFilt(list).length; const on = state.eqQ || state.eqBand !== 'all' || state.eqTrend !== 'all' || state.eqSec !== 'all' || state.eqDay !== 'all';
  const sel = (id, v, opts) => `<label class="fsel${v !== 'all' ? ' on' : ''}"><select id="${id}">${opts.map(([k, l]) => `<option value="${esc(k)}"${k === v ? ' selected' : ''}>${l}</option>`).join('')}</select></label>`;
  return `<div class="tbar"><label class="search"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input id="eqQ" type="search" placeholder="Search name, symbol or industry" value="${esc(state.eqQ)}" autocomplete="off"></label>
    <div class="fsels">${sel('eqBand', state.eqBand, [['all', 'All scores'], ['Strong', 'Strong'], ['Healthy', 'Healthy'], ['Average', 'Average'], ['Weak', 'Weak'], ['Not rated', 'Not rated']])}${sel('eqTrend', state.eqTrend, [['all', 'Any trend'], ['up', 'Short-term rising'], ['side', 'Short-term sideways'], ['down', 'Short-term falling']])}${sel('eqSec', state.eqSec, [['all', 'All sectors'], ...secs.map(x => [x, x])])}
    <div class="seg sm" id="eqDay">${[['all', 'All'], ['gain', 'Up today'], ['loss', 'Down today']].map(([k, l]) => `<button data-eqday="${k}" class="${state.eqDay === k ? 'on' : ''}">${l}</button>`).join('')}</div></div>
    <span class="tcount" id="eqCount">${on ? `<b>${n}</b> of ${list.length} <button class="linkbtn" id="eqClear">Clear</button>` : `${list.length} shares`}</span></div>`;
}
function eqTable(list, full, filter = '') {
  let rows = sortRows(full ? list : eqFilt(list), state.eqSort);
  if (filter) rows = rows.filter(h => (h.sym + ' ' + h.name + ' ' + h.ind).toLowerCase().includes(filter.toLowerCase()));
  const lim = full || state.eqAll ? rows.length : 6;
  const body = rows.slice(0, lim).map(h => `<tr class="click" data-go="${lab(h.sym)} company report"><td class="l"><span class="nm">${lab(h.sym)}<small>${esc(h.name)} · ${esc(h.ind)}</small></span><span class="show-sm" style="margin-top:4px">${scorePill(h.score, true)}</span></td><td class="hide-sm">${h.qty.toLocaleString('en-IN')}</td><td>${amt(money(h.val))}</td><td class="${cls(h.chg)}">${pct(h.chg)}<span class="s2">${amt(smoney(h.today))}</span></td><td class="grp hide-sm">${scorePill(h.score)}</td><td class="hide-sm">${trend(h.st)}</td><td class="hide-sm">${trend(h.lt)}</td>${full ? `<td class="hide-sm faint" style="font-size:12px">${[...new Set(h.pfs)].map(p => 'P' + p).join(', ')}</td>` : ''}</tr>`).join('');
  const st = state.eqSort;
  return `<div class="tbl" data-table="eq"><table><thead><tr>${th('Stock', 'name', st, true)}${th('Qty', 'qty', st, false, 'hide-sm')}${th('Value', 'val', st)}${th('Today', 'chg', st)}${th('Fundamental score', 'score', st, false, 'grp hide-sm')}<th class="hide-sm">Short-term</th><th class="hide-sm">Long-term</th>${full ? '<th class="hide-sm">Portfolio</th>' : ''}</tr></thead><tbody>${body || `<tr><td colspan="8" class="faint" style="text-align:center;padding:22px">No share matches these filters.</td></tr>`}</tbody></table></div>${!full && rows.length > 6 ? `<div class="morerow">${seeAll('eq', rows.length, `See all ${rows.length} shares`)}<a href="#" data-go="Equity portfolio">Open Equity portfolio →</a></div>` : ''}`;
}
function mfTable() {
  const ev = (ico, k, v, tip) => `<div class="mfev"><span class="nico">${ICO[ico]}</span><div><span class="k">${k}${tip ? ' ' + dot(tip) : ''}</span><b>${v}</b></div></div>`;
  return `<div class="mfevs"><span class="lbl">This week · ${WEEK.range}</span>${ev('cal', 'SIP debits', 'None due', 'A SIP shows here once two monthly buys of the same amount are added with their dates on the MF portfolio.')}${ev('ppl', 'Manager changes', 'None recorded')}${ev('tag', 'Slipped in category', 'None', 'A fund whose Mutual Fund Score band fell this week, against its own category.')}</div>
  <div class="tbl ftbl"><table><thead><tr><th class="l">Fund</th><th>Value</th><th>Today</th><th class="hide-sm">1 year</th><th class="hide-sm">Share</th><th class="grp hide-sm">Mutual Fund Score</th></tr></thead><tbody>${FUNDS.map(f => { const t = FUNDS.reduce((a, x) => a + x.val, 0); return `<tr class="click" data-go="${esc(f.name)} fund page"><td class="l"><span class="nm">${esc(f.name.replace(' (folio 2)', ''))}<small>${f.cat}${/folio 2/.test(f.name) ? ' · 2nd folio' : ''}</small></span><span class="show-sm fpill">${fundPill(f.score)}</span></td><td>${amt(money(f.val))}</td><td class="${cls(f.chg)}">${pct(f.chg)}</td><td class="hide-sm ${f.y1 == null ? 'faint' : cls(f.y1)}">${f.y1 == null ? 'New' : pct(f.y1, 1)}</td><td class="hide-sm faint">${Math.round(f.val / t * 100)}%</td><td class="grp hide-sm">${fundPill(f.score)}</td></tr>`; }).join('')}</tbody></table></div><p class="faint" style="font-size:12px;margin:8px 2px 0">NAVs update after the market closes; these are of 14 Dec.</p>`;
}
function etfTable(list) {
  return `<div class="tbl"><table><thead><tr><th class="l">ETF</th><th class="hide-sm">Tracks</th><th>Value</th><th>Today</th><th class="hide-sm">1 year</th><th class="hide-sm">Share</th></tr></thead><tbody>${list.map(e => { const t = list.reduce((a, x) => a + x.val, 0) || 1; return `<tr class="click" data-go="${e.sym} ETF page"><td class="l"><span class="nm">${e.sym}<small>${esc(e.name)}</small></span></td><td class="hide-sm">${e.tracks}</td><td>${e.q ? amt(money(e.val)) : '<span class="faint">Followed</span>'}</td><td class="${cls(e.chg)}">${pct(e.chg)}</td><td class="hide-sm ${cls(e.y1)}">${pct(e.y1, 1)}</td><td class="hide-sm">${e.q ? Math.round(e.val / t * 100) + '%' : '—'}</td></tr>`; }).join('')}</tbody></table></div>`;
}
function pfMenu() {
  const opt = (id, l, s) => `<button data-pf="${id}" class="${state.pf === id ? 'on' : ''}"><span>${l}</span><small>${s}</small></button>`;
  const eqC = id => holdingsFor(id).length, etC = id => etfFor(id).length;
  $('#pfMenu').innerHTML = opt('all', 'All portfolios', `${allHold.length} shares · 7 funds · 4 ETFs`) + '<div class="sep"></div><div class="grp">Equity and ETF portfolios</div>' +
    PORTFOLIOS.filter(p => p.kinds.includes('eq')).map(p => opt(p.id, `${p.name} · ${p.broker}`, `${eqC(p.id)} shares · ${etC(p.id)} ETFs`)).join('') +
    '<div class="grp">ETF-only books</div>' + PORTFOLIOS.filter(p => !p.kinds.includes('eq')).map(p => opt(p.id, `${p.name} · ${p.broker}`, `${etC(p.id)} ETFs`)).join('') +
    '<div class="sep"></div><button data-go="Manage portfolios"><span>Manage portfolios</span><small>→</small></button>';
}

/* ================= 02 Watchlist ================= */
function wlRows(all) {
  const list = all ? FOLLOWED : WATCH;
  return sortRows(list, state.wlSort);
}
function bandsOf(list) { const c = { Strong: 0, Healthy: 0, Average: 0, Weak: 0, 'Not rated': 0 }; list.forEach(h => c[band(h.score)[0]]++); return c; }
function wlTableHtml(rows, lim) {
  const st = state.wlSort;
  return `<div class="tbl"><table><thead><tr>${th('Stock', 'name', st, true)}${th('Price', 'price', st, false, 'hide-sm')}${th('Today', 'chg', st)}${th('Fundamental score', 'score', st, false, 'grp hide-sm')}<th class="hide-sm">Short-term</th><th class="hide-sm">Long-term</th><th class="hide-sm">Peer label ${dot('Leader, In line or Laggard: 12-month price strength against the same peer group. Describes the past only.')}</th></tr></thead><tbody>${rows.slice(0, lim).map(h => `<tr class="click" data-go="${lab(h.sym)} company report"><td class="l"><span class="nm">${lab(h.sym)}${h.held ? ' <span class="tag" style="font-size:10px">Held</span>' : ''}<small>${esc(h.name)} · ${esc(h.ind)}</small></span><span class="show-sm" style="margin-top:4px">${scorePill(h.score, true)}</span></td><td class="hide-sm">₹${lvl(h.price)}</td><td class="${cls(h.chg)}">${pct(h.chg)}</td><td class="grp hide-sm">${scorePill(h.score)}</td><td class="hide-sm">${trend(h.st)}</td><td class="hide-sm">${trend(h.lt)}</td><td class="hide-sm">${h.peer ? `<span class="tag ${h.peer === 'Leader' ? 'g' : h.peer === 'Laggard' ? 'r' : ''}">${h.peer}</span>` : '<span class="faint">—</span>'}</td></tr>`).join('')}</tbody></table></div>`;
}
const STRONGVAL = [['SHARDACROP', 'Sharda Cropchem', 90], ['BLS', 'BLS International Services', 88], ['WEBELSOLAR', 'Websol Energy System', 86], ['NTPC', 'NTPC', 81], ['GUJENERGY', 'Gujarat Energy', 79]];
function renderWatch() {
  const box = $('#wlBox'); if (!box) return;
  const all = state.wlTab === 'all';
  const list = all ? FOLLOWED : WATCH;
  const q = state.wlQ.trim().toLowerCase();
  const rows = wlRows(all).filter(h => !q || (lab(h.sym) + ' ' + h.sym + ' ' + h.name + ' ' + h.ind).toLowerCase().includes(q));
  const bc = bandsOf(list); const n = list.length;
  const segs = [['Strong', '#17583b'], ['Healthy', '#5e9474'], ['Average', '#cc7a00'], ['Weak', 'var(--red)'], ['Not rated', 'var(--border)']];
  const dist = `<div class="sub" style="padding:10px 14px;margin-bottom:12px"><div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:6px"><span class="lbl">Fundamental score of ${n} stocks</span><span class="faint" style="font-size:12px">${list.filter(h => h.chg > 0).length} up · ${list.filter(h => h.chg < 0).length} down today</span></div><div class="split" style="height:10px">${segs.map(([k, c]) => bc[k] ? `<i style="width:${bc[k] / n * 100}%;background:${c}" data-tip="${bc[k]} ${k}"></i>` : '').join('')}</div><div class="legend">${segs.filter(([k]) => bc[k]).map(([k, c]) => `<span><i style="background:${c}"></i>${bc[k]} ${k}</span>`).join('')}</div></div>`;
  const lim = 6;
  const more = rows.length > lim ? `<div class="morerow">${seeAll('wl', rows.length, `See all ${rows.length}`)}</div>` : '';
  const sv = `<div class="lblrow"><span class="lbl">Strong on fundamentals and value ${dot('Stocks you follow whose fundamental score and price check both read well today. A starting point to read the company report, not a recommendation.')}</span><a href="#" data-go="Advanced screener" style="color:var(--gold);font-weight:600;font-size:13px;text-decoration:none">Open in screener →</a></div>
    <div class="strip">${STRONGVAL.map(([s, nme, sc]) => `<button class="mv" data-go="${s} company report"><div class="t"><span>${lab(s)}</span>${scorePill(sc, true)}</div><div class="i">${nme}</div></button>`).join('')}</div>`;
  box.innerHTML = `<div class="tbar"><label class="search"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg><input id="wlQ" type="search" placeholder="Search ${list.length} stocks you follow" value="${esc(state.wlQ)}" autocomplete="off"></label><div class="seg sm" id="wlSeg"><button data-wl="mine" class="${all ? '' : 'on'}"><span class="hide-sm">My </span>watchlist · ${WATCH.length}</button><button data-wl="all" class="${all ? 'on' : ''}">With holdings · ${FOLLOWED.length}</button></div><button class="btn sm" data-go="Add to watchlist" style="margin-left:auto">+ Add<span class="hide-sm"> a stock</span></button></div>` + dist + wlTableHtml(rows, lim) + more + sv +
    `<div class="links"><a href="#" data-go="Watchlists page">Open Watchlists →</a></div>`;
}

/* ================= 03 Alerts ================= */
function alertGroups() {
  const m = {}; ALERTS.forEach(a => { const k = a.sym + '|' + a.kind; (m[k] = m[k] || []).push(a); });
  return Object.values(m).map(items => { const a = items[0]; const res = a.kind === 'Results';
    const nums = (a.fig.match(/[+\u2212-]?[\d.]+%/g) || []).map(x => x.replace(/([\d.]+)%/, (m, n) => Math.round(+n) + '%'));
    return { sym: a.sym, kind: a.kind, date: a.date, ids: items.map(x => x.id), items, line: res ? `<span class="up">Profit ${nums[0] || ''}</span> <span class="faint">· revenue ${nums[1] || ''}</span>` : `<span class="faint">Now</span> ${esc(a.to)}`, note: res ? 'Sep quarter, year on year' : 'Petroleum Products · rank 2 of 37' }; });
}
function renderAlerts() {
  const f = state.alertF;
  const mine = state.myAlerts;
  const groups = alertGroups().filter(g => f === 'all' || (f === 'res' ? g.kind === 'Results' : f === 'ind' ? g.kind !== 'Results' : false));
  const list = groups; const lim = list.length;
  const kindTag = k => `<span class="tag ${k === 'Results' ? 'a' : 'b'}">${k === 'Results' ? 'Results' : 'Industry'}</span>`;
  const tiles = list.map(g => `<button class="atile ac" data-alert="${g.ids[0]}" data-tip="${esc(g.items.map(a => a.head).join(' · '))}"><div class="top">${kindTag(g.kind)}<span class="faint" style="font-size:12px">${g.date}</span></div><span class="sym">${lab(g.sym)}</span><div class="fig">${g.line}</div><div class="ft"><span>${esc(g.note)}</span>${g.items.length > 1 ? `<span class="tag" style="font-size:10.5px">${g.items.length} alerts</span>` : ''}</div></button>`).join('');
  const mineHtml = mine.length ? `<div class="atiles">${mine.map(m => `<div class="atile"><div class="top"><span class="tag g">Set by you</span><span class="datebox">Active</span></div><span class="sym">${esc(m.sym)}</span><div class="hd">${esc(m.desc)}</div><div class="ft"><span>Created ${SNAP.dateLabel}</span><button class="btn sm ghost" data-delalert="${m.id}" style="height:22px;padding:0 6px">Remove</button></div></div>`).join('')}</div>` : `<div class="empty"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/></svg>None set by you yet. An alert can watch a price, a fundamental score band, a results date or a new filing. <button class="btn sm" id="newAlert2" style="margin-left:auto">Create one</button></div>`;
  const AG = alertGroups(); const counts = { all: AG.length, res: AG.filter(g => g.kind === 'Results').length, ind: AG.filter(g => g.kind !== 'Results').length, mine: mine.length };
  $('#body-alerts').innerHTML = `
   <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:12px">
     <div class="seg sm" id="alertSeg">${[['all', 'All'], ['res', 'Results'], ['ind', 'Industry moves'], ['mine', 'Set by you']].map(([k, l]) => `<button data-af="${k}" class="${f === k ? 'on' : ''}">${l} · ${counts[k]}</button>`).join('')}</div>
     <span class="faint" style="font-size:12.5px">No new alerts since your last visit · newest is from 23 Nov</span>
   </div>
   ${f === 'mine' ? mineHtml : `<div class="agrid strip">${tiles}</div>`}
   <div class="lblrow"><span class="lbl">Your industries that changed state · week to 11 Dec</span><span class="faint" style="font-size:12px">4 of your 30 · % = share of your shares</span></div>
   <div class="tbl itbl"><table><thead><tr><th class="l">Industry</th><th>Your share</th><th class="hide-sm">Last week</th><th class="hide-sm"></th><th class="hide-sm">This week</th><th class="hide-sm">Read</th></tr></thead><tbody>${INDUSTRY_CHANGES.map(c => `<tr class="click" data-go="${c.name} on Sector Pulse"><td class="l"><span class="nm">${c.name}<span class="show-sm ichg"><span class="tag ${stTag(c.from)}">${c.from}</span> → <span class="tag ${stTag(c.to)}">${c.to}</span></span></span></td><td class="num">${c.share}%</td><td class="hide-sm"><span class="tag ${stTag(c.from)}">${c.from}</span></td><td class="hide-sm faint">→</td><td class="hide-sm"><span class="tag ${stTag(c.to)}">${c.to}</span></td><td class="hide-sm ${c.good === true ? 'up' : c.good === false ? 'dn' : 'faint'}">${c.good === true ? '▲ Improved' : c.good === false ? '▼ Weakened' : '● Mixed'}</td></tr>`).join('')}</tbody></table></div>
   <p class="faint" style="font-size:12px;margin:10px 2px 0">Alerts describe reported numbers and past price moves. They are information, not investment advice.</p>`;
}

/* ================= 04 Week ahead ================= */
const ICO = { cal: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="5" width="16" height="15" rx="2"/><path d="M8 3v4M16 3v4M4 10h16"/></svg>', rup: '<b style="font-size:14px">₹</b>', doc: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/></svg>', ppl: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="8" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M3 20a6 6 0 0 1 12 0M14 20a4 4 0 0 1 7 0"/></svg>', tag: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="7.5" r="1.5"/></svg>' };
function emptyBox(ico, t, sub) { return `<div class="nempty2"><span class="nico">${ICO[ico]}</span><b>${t}</b><span>${sub}</span></div>`; }
function colBox(ico, title, count, sub, link, body, foot) {
  return `<div class="ncol"><div class="nhead"><span class="nico">${ICO[ico]}</span><div class="nt"><b>${title}${count != null ? ` <span class="ncount">${count}</span>` : ''}</b><span>${sub}</span></div><a href="#" data-go="${link}">${link} →</a></div>${body}${foot || ''}</div>`;
}
const row = (sym, what, right, sub2) => `<div class="nrow" data-go="${esc(sym)} company report"><div class="w"><b>${esc(sym)}</b><span>${what}</span></div><div class="nr">${right}${sub2 ? `<small>${sub2}</small>` : ''}</div></div>`;
function renderWeek() {
  const CAP = 3; const mAll = state.meetAll;
  const meets = WEEK.meets.slice(0, mAll ? 99 : CAP).map(i => row(lab(i.sym), esc(i.what), `<span class="datebox">${i.when.replace('Filed ', '')}</span>`, 'filed')).join('') + (WEEK.meets.length > CAP ? `<button class="showmore" id="meetMore">${mAll ? 'Show fewer ▴' : `Show all ${WEEK.meets.length} ▾`}</button>` : '');
  $('#body-week').innerHTML = `<div class="ncols">
    ${colBox('cal', 'Results due', 0, 'Board meetings on results for your 116 companies', 'Results', emptyBox('cal', 'No results dates this week', 'None of your companies has a board meeting on results from 15 to 21 Dec.'))}
    ${colBox('ppl', 'Analyst and investor meets', WEEK.meets.length, 'Meet schedules your companies filed in the last 7 days', 'Filings', meets)}
    ${colBox('tag', 'Record dates, AGMs, bonus and splits', 0, 'Announced for the next two weeks', 'Corporate actions', emptyBox('tag', 'Nothing announced yet', 'Record dates show here with the amount per share.'), `<details class="nrecent"><summary>Recently passed · ${WEEK.recent.length}</summary>${WEEK.recent.map(i => row(lab(i.sym), esc(i.what), `<span class="datebox faint">${i.when}</span>`)).join('')}</details>`)}
  </div>`;
}

/* ================= 05 News, results, IPOs ================= */
function renderNews() {
  const mine = state.newsScope === 'mine';
  const res = mine ? emptyBox('cal', 'Nothing from your companies', 'None of your companies reported or met on results this week.') : row('MASON', 'Board met on results · figures not filed yet', `<span class="datebox">14 Dec</span>`) + `<div class="nfill">${ICO.cal}<span>No other board meetings on results this week. New dates show here as companies file them.</span></div>`;
  const ipoRows = IPOS.slice(0, state.ipoAll ? IPOS.length : 3).map(i => `<div class="nrow" data-go="${esc(i.name)} IPO page"><div class="w"><b>${esc(i.name)}</b><span>${i.kind} · ${i.band} · ${i.size}</span></div><div class="nr"><span class="cpill${i.today ? ' today' : ''}">${i.today ? 'Closes today' : 'Closes ' + i.close}</span><small>${/×/.test(i.sub) ? i.sub + ' subscribed' : i.sub}</small></div></div>`).join('');
  const ipo = mine ? emptyBox('rup', 'No IPOs you follow', 'Follow an open IPO to see it here.') : ipoRows + (IPOS.length > 3 ? `<button class="showmore" id="ipoMore">${state.ipoAll ? 'Show fewer ▴' : `Show all ${IPOS.length} ▾`}</button>` : '');
  const fl = FILINGS.filter(f => !mine || f.yours);
  const fil = fl.slice(0, state.filAll ? fl.length : 3).map(f => `<div class="nrow" data-go="${esc(lab(f.sym))} filing"><div class="w"><b>${esc(lab(f.sym))}${f.yours ? ' <span class="tag" style="font-size:10px">Yours</span>' : ''}</b><span class="clamp2">${esc(f.text)}</span></div><div class="nr"><span class="faint" style="font-weight:600;font-size:12.5px">${f.when}</span></div></div>`).join('') + (fl.length > 3 ? `<button class="showmore" id="filMore">${state.filAll ? 'Show fewer ▴' : `Show all ${fl.length} ▾`}</button>` : '');
  $('#body-news').innerHTML = `<div class="ncols">
    ${colBox('cal', 'Results this week', mine ? 0 : 1, 'Board meetings due and the latest filed', 'Results', res)}
    ${colBox('rup', 'IPO open now', mine ? 0 : IPOS.length, '3 close today · 3 opened today', 'IPO calendar', ipo, mine ? '' : '<p class="nnote">The offer document is the final word on every issue.</p>')}
    ${colBox('doc', 'Latest filings', fl.length, mine ? 'Filed by companies you hold or follow' : 'Exchange filings, newest first', 'News & filings', fil)}
  </div>`;
}
