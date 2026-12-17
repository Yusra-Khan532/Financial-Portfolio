/* ================= 06 Market brief ================= */
function briefData() {
  const b = bookFor('all');
  const myPct = b.totT / (b.tot - b.totT) * 100;
  const contrib = [...b.eq.map(h => ({ n: h.sym, v: h.today })), ...b.et.filter(e => e.q).map(e => ({ n: e.sym, v: e.today }))].sort((x, y) => x.v - y.v);
  return { b, myPct, drags: contrib.slice(0, 3), lifts: contrib.slice(-2).reverse() };
}
function bt(k, v, s, w, extra = '') { return `<div class="btile ${extra}"><div class="k">${k}${w ? dot(w) : ''}</div><div class="v">${v}</div><div class="s">${s}</div></div>`; }
function briefBody(t, full) {
  const { b, myPct, drags, lifts } = briefData();
  const n = NIFTY;
  if (t === 'pre') return `<p class="brief-lead">Before the open, the signs pointed to a slightly higher start.</p><p class="muted" style="margin:0">GIFT Nifty traded 0.56% above Monday's close, while US markets had fallen about 1% overnight and Asia was mixed.</p>
    <div class="brieftiles">
      ${bt('GIFT Nifty · 07:43', '26,076.00', '<span class="up">+144.50 pts (+0.56%)</span> above Monday’s Nifty close', 'NSE IX last trade at 07:43 IST. A market-implied level, not a forecast of the open.')}
      ${bt('US last night', '<span class="dn">S&amp;P 500 −1.15%</span>', 'Nasdaq −1.18% · Dow −1.01%', 'Close of 14 Dec (New York). Yahoo Finance, delayed 15 min, as of 03:23 IST.')}
      ${bt('India in New York', '<span class="dn">Infosys ADR −1.63%</span>', 'HDFC Bank ADR +0.03% · INDA −0.02%', 'Yahoo Finance, delayed 15 min, as of 02:30 IST.')}
      ${bt('Asia at 07:23', '<span class="up">Nikkei +1.06%</span>', 'Hang Seng −0.87% · Shanghai −0.17% · KOSPI −1.97%', 'Yahoo Finance, delayed 15 min, as of 07:18–07:23 IST.')}
    </div>`;
  if (t === 'open') return `<p class="brief-lead">The Nifty 50 opened higher at 26,017.20, then gave up the gain.</p><p class="muted" style="margin:0">It opened 85.70 points (0.33%) above Monday's close, a little below the 26,076 that GIFT Nifty had pointed to. The high so far is 26,050.20, set in the first minutes.</p>
    <div class="brieftiles">
      ${bt('Open', '26,017.20', '<span class="up">+0.33%</span> vs Monday’s close 25,931.50')}
      ${bt('High so far', '26,050.20', 'In the first minutes of trade')}
      ${bt('Low so far', '25,815.25', '<span class="dn">−0.45%</span> vs Monday’s close')}
      ${bt('GIFT Nifty vs open', '<span class="dn">−58.80 pts</span>', 'The open came in below the pre-open hint')}
    </div>`;
  if (t === 'close') return `<div class="empty">The closing brief arrives after 15:30 IST, with the day's move, the biggest movers in your portfolio and the FII/DII figures.</div>`;
  const infy = UBY.INFY;
  return `<p class="brief-lead">A mild fall so far: the Nifty 50 is at ${lvl(n.level)}, <span class="dn">down ${Math.abs(n.chg).toFixed(2)}%</span>, and more stocks are falling than rising.</p>
   <p class="muted" style="margin:0">${AGG.all[2].toLocaleString('en-IN')} stocks are down and ${AGG.all[0].toLocaleString('en-IN')} up. The typical stock is only ${pct(AGG.all[4])}, so most moves are small. Mid and small company indices are lower too.</p>
   <div class="foryou">
     <div class="fy-h"><b>What it means for you</b><span>Shares and ETFs live at ${SNAP.time} IST</span></div>
     <div class="fy-g">
       <button class="fy-me" data-jump="money"><span class="k">Your money today</span><span class="v ${cls(myPct)}">${pct(myPct)}</span><span class="a ${cls(b.totT)}">${amt(smoney(b.totT))}</span><span class="c">Nifty 50 ${pct(n.chg)} · ${myPct < n.chg ? 'slightly weaker' : 'slightly better'}</span></button>
       <div class="fy-rows">
         <div class="fy-r"><span class="fy-k dn">▼ Dragging</span><div class="fy-v">${drags.map(d => `<button class="fchip" data-go="${lab(d.n)} company report"><b>${lab(d.n)}</b><span class="${cls(d.v)}">${amt(smoney(d.v))}</span></button>`).join('')}<span class="fy-n">Silver and gold ETFs are down with precious metals</span></div></div>
         <div class="fy-r"><span class="fy-k up">▲ Lifting</span><div class="fy-v">${lifts.map(d => `<button class="fchip" data-go="${lab(d.n)} company report"><b>${lab(d.n)}</b><span class="${cls(d.v)}">${amt(smoney(d.v))}</span></button>`).join('')}</div></div>
         <div class="fy-r"><span class="fy-k">Watch</span><div class="fy-v"><button class="fchip" data-go="INFY company report"><b>INFY</b><span class="${cls(infy.c)}">${pct(infy.c)}</span></button><span class="fy-n">In line with its US-listed shares last night (−1.63%)</span></div></div>
         <div class="fy-r"><span class="fy-k">Today</span><div class="fy-v"><span class="fy-t"><b>3 IPOs close</b> · Atomberg 11.19× subscribed</span><span class="fy-t">No results from your companies this week</span></div></div>
       </div>
     </div>
   </div>
   <div class="brieftiles">
     ${bt('Nifty 50 now', lvl(n.level), `<span class="dn">${pct(n.chg)}</span> · ${MINUS}${Math.abs(n.pts).toFixed(2)} pts`, 'Live index level at ' + SNAP.time + ' IST.')}
     ${bt('Asia now', '<span class="up">Nikkei +1.94%</span>', 'Hang Seng +0.47% · Shanghai +0.10%', 'Tokyo, Hong Kong and Shanghai are open.')}
     ${bt('US last night', '<span class="dn">S&amp;P 500 −1.15%</span>', 'Nasdaq −1.18% · Dow −1.01%', 'Close of 14 Dec (New York).')}
     ${bt('FII · DII on Monday', '<span class="up">+₹1,742</span> · <span class="up">+₹812</span> Cr', 'Both bought; DII for 3 days in a row', 'NSE provisional figures, 14 Dec, cash market.')}
     ${full ? bt('Rupee', '₹92.12 per $', '<span class="dn">−0.63%</span> on 14 Dec (rupee stronger)', 'FBIL reference rate, 14 Dec.') : ''}
     ${full ? bt('Gold', 'US$3,665/oz', '<span class="up">+0.02%</span> today', 'International spot, 15 Dec.') : ''}
     ${full ? bt('Brent crude', 'US$101.36', 'Last update 8 Dec, so today’s move is not known', 'The crude feed has not updated since 8 Dec. Shown greyed until fresh data arrives.', 'stale') : ''}
     ${full ? bt('India VIX', '14.90', '<span class="up">−0.47%</span>: expected swings a little calmer', 'NSE volatility index, live.') : ''}
   </div>`;
}
function renderBrief() {
  const t = state.briefT;
  const tl = [['pre', 'Before open', '07:43'], ['open', 'At the open', '09:15'], ['now', 'Now', SNAP.time], ['close', 'After close', 'from 15:30']];
  $('#body-brief').innerHTML = `<div class="timeline" id="briefTl">${tl.map(([k, l, s]) => `<button data-bt="${k}" class="${t === k ? 'on' : ''}">${l}<small>${s}</small></button>`).join('')}</div>${briefBody(t, false)}<div class="links"><a href="#" data-expand="brief">Read the full brief →</a></div>`;
}

/* ================= 07 Market ================= */
function seriesFor(p) {
  const n = { '1M': 22, '3M': 64, '6M': 127, '1Y': NIFTY_CLOSES.length }[p];
  const c = NIFTY_CLOSES.slice(-n);
  return [...c, NIFTY.level];
}
function ema(arr, k) { const a = 2 / (k + 1); let e = arr[0]; return arr.map(v => (e = v * a + e * (1 - a))); }
let chartH = 250;
function chartSvg(p) {
  const all = [...NIFTY_CLOSES, NIFTY.level];
  const e50 = ema(all, 50), e200 = ema(all, 200);
  const data = seriesFor(p); const off = all.length - data.length;
  const bw = ($('#body-market') || {}).clientWidth || 1000; const W = Math.round(innerWidth < 900 ? bw - 32 : bw * 0.6 - 34), H = innerWidth < 900 ? 240 : chartH, L = 4, R = 54, T = 10, B = 24;
  const ys = [...data, ...e50.slice(off), ...e200.slice(off)];
  let mn = Math.min(...ys), mx = Math.max(...ys); const pad = (mx - mn) * .08; mn -= pad; mx += pad;
  const x = i => L + i * (W - L - R) / (data.length - 1), y = v => T + (mx - v) * (H - T - B) / (mx - mn);
  const step = niceStep((mx - mn) / 5); const ticks = []; for (let v = Math.ceil(mn / step) * step; v <= mx; v += step) ticks.push(v);
  const path = arr => arr.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1)).join('');
  const area = path(data) + `L${x(data.length - 1)},${H - B}L${x(0)},${H - B}Z`;
  const up = data[data.length - 1] >= data[0];
  const col = up ? 'var(--green)' : 'var(--red)';
  // x labels: month names
  const start = new Date('2025-11-20'); const dates = []; let d = new Date(start);
  for (let i = 0; i < NIFTY_CLOSES.length; i++) { while (d.getDay() === 0 || d.getDay() === 6) d.setDate(d.getDate() + 1); dates.push(new Date(d)); d.setDate(d.getDate() + 1); }
  dates.push(new Date('2026-12-15')); // estimated trading-day calendar for labels only
  const ds = dates.slice(off); const mlab = []; let last = -1;
  ds.forEach((dt, i) => { if (dt.getMonth() !== last && i > 2) { mlab.push([i, dt.toLocaleString('en-GB', { month: 'short' })]); last = dt.getMonth(); } else if (last === -1) last = dt.getMonth(); });
  const every = Math.max(1, Math.ceil(mlab.length / Math.max(3, Math.floor(W / 70)))); const ml = mlab.filter((m, i) => i % every === 0);
  window._chart = { data, ds, x, y, W, H, L, R, T, B };
  return `<svg viewBox="0 0 ${W} ${H}" id="nchart" style="height:auto">
   <g class="axis">${ticks.map(v => `<line class="gridl" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>${Math.abs(y(v) - y(NIFTY.level)) > 13 ? `<text x="${W - R + 6}" y="${y(v) + 4}">${Math.round(v).toLocaleString('en-IN')}</text>` : ''}`).join('')}
   ${ml.map(([i, l]) => `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${l}</text>`).join('')}</g>
   <path d="${area}" fill="${col}" opacity=".08"/>
   <path d="${path(e200.slice(off))}" fill="none" stroke="var(--fii)" stroke-width="1.3"/>
   <path d="${path(e50.slice(off))}" fill="none" stroke="var(--dii)" stroke-width="1.3"/>
   <path d="${path(data)}" fill="none" stroke="${col}" stroke-width="2"/>
   <line x1="${L}" x2="${W - R}" y1="${y(NIFTY.prevClose)}" y2="${y(NIFTY.prevClose)}" stroke="var(--faint)" stroke-dasharray="3 4" stroke-width="1"/>
   <circle cx="${x(data.length - 1)}" cy="${y(NIFTY.level)}" r="4" fill="${col}"/>
   <rect x="${W - R + 2}" y="${y(NIFTY.level) - 9}" width="52" height="18" rx="4" fill="${col}"/><text x="${W - R + 28}" y="${y(NIFTY.level) + 4}" text-anchor="middle" style="font-size:11px;fill:var(--on-accent);font-weight:700">${Math.round(NIFTY.level).toLocaleString('en-IN')}</text>
   <g class="cross" id="cross" style="display:none"><line id="cx" y1="${T}" y2="${H - B}" stroke="var(--ink)" stroke-width="1" opacity=".35"/><circle id="cc" r="4" fill="var(--ink)"/></g>
   <rect x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}" fill="transparent" id="chit"/></svg>`;
}
function niceStep(r) { const p = Math.pow(10, Math.floor(Math.log10(r))); const m = r / p; return (m < 1.5 ? 1 : m < 3 ? 2 : m < 7 ? 5 : 10) * p; }
function retOver(n) { const c = NIFTY_CLOSES; const base = c[c.length - n]; return (NIFTY.level / base - 1) * 100; }
function renderMarket() {
  const data = seriesFor(state.period);
  const hi = Math.max(...data), lo = Math.min(...data);
  const n = NIFTY;
  const keyIdx = ['Nifty 50', 'BSE SENSEX', 'Nifty Bank', 'NIFTY MIDCAP 100', 'NIFTY Smallcap 100', 'Nifty IT', 'INDIA VIX'].map(IDXBY);
  const a = aggFor(state.bScope);
  const tot = a[0] + a[1] + a[2];
  const words = a[2] > a[0] * 1.15 ? 'More stocks are falling than rising' : a[0] > a[2] * 1.15 ? 'More stocks are rising than falling' : 'Risers and fallers are close to even';
  const sizeW = Math.abs(a[3]) < 0.15 ? 'big companies are close to flat' : a[3] < 0 ? 'big companies are lower' : 'big companies are higher';
  $('#body-market').innerHTML = `
   <div class="grid2 mgrid" style="margin-bottom:0">
    <div class="sub" style="background:var(--surface)">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap">
        <div><div class="faint" style="font-size:12px">Nifty 50 · live ${SNAP.time} IST</div><div style="display:flex;align-items:baseline;gap:8px"><b style="font-size:24px" class="num">${lvl(n.level)}</b><b class="${cls(n.chg)}">${pct(n.chg)} · ${MINUS}${Math.abs(n.pts).toFixed(2)} pts</b></div>
        <div class="faint" style="font-size:12px">Open ${lvl(n.open)} · High ${lvl(n.high)} · Low ${lvl(n.low)} · P/E ${n.pe}</div></div>
        <div class="seg sm" id="periodSeg">${['1M', '3M', '6M', '1Y'].map(p => `<button data-per="${p}" class="${state.period === p ? 'on' : ''}">${p}</button>`).join('')}</div>
      </div>
      <div class="legend" style="margin:8px 0 4px"><span><i style="background:${data[data.length - 1] >= data[0] ? 'var(--green)' : 'var(--red)'}"></i>Nifty 50</span><span><i style="background:var(--dii)"></i>50-day average ${lvl(n.ema50)}</span><span><i style="background:var(--fii)"></i>200-day average ${lvl(n.ema200)}</span><span><i style="background:transparent;border-top:1px dashed var(--faint);height:0;border-radius:0"></i>Monday's close ${lvl(n.prevClose)}</span></div>
      <div class="chartbox" id="chartbox">${chartSvg(state.period)}<div class="ctip" id="ctip"></div></div>
      <div class="stats">
        <div class="stat"><div class="k">Period high</div><div class="v num">${Math.round(hi).toLocaleString('en-IN')}</div></div>
        <div class="stat"><div class="k">Period low</div><div class="v num">${Math.round(lo).toLocaleString('en-IN')}</div></div>
        <div class="stat"><div class="k">From the low</div><div class="v ${cls(n.level - lo)}">${pct((n.level / lo - 1) * 100)}</div></div>
        <div class="stat"><div class="k">Change over ${state.period}</div><div class="v ${cls(n.level - data[0])}">${pct((n.level / data[0] - 1) * 100)}</div></div>
        <div class="stat"><div class="k">Below the high</div><div class="v ${cls(n.level - hi)}">${pct((n.level / hi - 1) * 100)}</div></div>
      </div>
      <p class="faint" style="font-size:11.5px;margin:8px 0 0">All figures use today's live level. Closes to 14 Dec from FinLit's index store.</p>
    </div>
    <div style="display:flex;flex-direction:column;gap:12px;min-width:0">
      <div class="tbl"><table><thead><tr><th class="l">Index</th><th>Level</th><th>Today</th></tr></thead><tbody>${keyIdx.map((x, i) => `<tr class="click${i > 3 ? ' hide-sm' : ''}" data-go="${x.name} index page"><td class="l nm">${x.name.replace('NIFTY MIDCAP 100', 'Nifty Midcap 100').replace('NIFTY Smallcap 100', 'Nifty Smallcap 100').replace('INDIA VIX', 'India VIX').replace('BSE SENSEX', 'Sensex')}</td><td class="num">${lvl(x.lv)}</td><td class="${x.name === 'INDIA VIX' ? 'faint' : cls(x.c)}">${pct(x.c)}</td></tr>`).join('')}</tbody></table></div>
      <div class="sub">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px"><span class="lbl">Breadth of</span>${scopeSelect('bScope', state.bScope, true)}</div>
        <div class="split" style="height:12px"><i style="width:${a[0] / tot * 100}%;background:var(--green)"></i><i style="width:${a[1] / tot * 100}%;background:var(--neutral)"></i><i style="width:${a[2] / tot * 100}%;background:var(--red)"></i></div>
        <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-top:6px"><span class="up">▲ ${a[0].toLocaleString('en-IN')} rising</span><span class="faint">${a[1].toLocaleString('en-IN')} unchanged</span><span class="dn">▼ ${a[2].toLocaleString('en-IN')} falling</span></div>
        <p style="margin:8px 0 0;font-size:13px"><b>${words}</b>; ${sizeW}.</p>
        <p class="faint" style="font-size:12px;margin:4px 0 0">Size-weighted ${pct(a[3])} ${dot('Each company counted by its market value (companies above ₹100 Cr).')} · typical stock ${pct(a[4])} ${dot('The median: half the stocks did better, half worse.')} · ${tot.toLocaleString('en-IN')} stocks</p>
      </div>
    </div>
   </div>
   <div class="lblrow"><span class="lbl">What the market adds up to</span><button class="linkbtn" data-see="readings" style="font-size:13px">Show the six readings →</button></div>
   <div class="verdict mixed"><span class="vk">Today, so far</span><span class="tag g">1 good sign</span><span class="tag a">3 mixed</span><span class="tag r">2 warnings</span><span class="vt">A mixed market: big companies are holding up better than small ones.</span></div>
   `;
  wireChart();
}
function readingsHtml() {
  const r = [['warn', 'Today', 'More fallers', '2,960 fell, 2,280 rose', 'More stocks fell than rose so far.', 'All 5,764 listed companies with a price today'],
  ['mixed', 'Big moves', 'Balanced', '508 up 4%+, 481 down 4%+', 'Sharp rises and sharp falls are close to even.', '5,715 stocks with a price today'],
  ['good', 'Leadership', 'Large companies lead', '+1.6% vs −2.3%', 'Over the last month the typical large company rose 1.6%; the typical micro company fell 2.3%.', '5,417 listed companies, by size'],
  ['mixed', 'Short term', 'Mixed', '41 in 100 rising', '41 in 100 stocks are above their short trend; 44 in 100 above the medium trend.', '1,208 actively traded stocks'],
  ['mixed', 'Bigger trend', 'Narrow', '42 in 100 rising', 'The Nifty 50 is 6.4% above its 200-day average, but fewer than half of stocks are above their own.', '1,208 actively traded stocks'],
  ['warn', 'Industries', 'Below trend', '20 of 38 below trend', 'Most industries are below trend; 1 has bounced.', 'The 38 NSE industries on Sector Pulse']];
  return `<div class="readings">${r.map(([c, k, w, v, p, b]) => `<div class="rd ${c}"><div class="k">${k}<span class="tag ${c === 'good' ? 'g' : c === 'warn' ? 'r' : 'a'}">${w}</span></div><div class="v">${v}</div><p>${p}</p><div class="b">Based on ${b}</div></div>`).join('')}</div>`;
}
function wireChart() {
  const svg = $('#nchart'); if (!svg) return;
  const hit = $('#chit'), tip = $('#ctip'), cr = $('#cross');
  const move = ev => {
    const c = window._chart; const r = svg.getBoundingClientRect();
    const px = (ev.touches ? ev.touches[0].clientX : ev.clientX) - r.left; const vx = px * c.W / r.width;
    let i = Math.round((vx - c.L) * (c.data.length - 1) / (c.W - c.L - c.R)); i = Math.max(0, Math.min(c.data.length - 1, i));
    const X = c.x(i), Y = c.y(c.data[i]);
    cr.style.display = ''; $('#cx').setAttribute('x1', X); $('#cx').setAttribute('x2', X); $('#cc').setAttribute('cx', X); $('#cc').setAttribute('cy', Y);
    const dt = c.ds[i]; const isLive = i === c.data.length - 1;
    tip.style.display = 'block'; tip.style.left = (X * r.width / c.W) + 'px'; tip.style.top = (Y * r.height / c.H) + 'px';
    tip.innerHTML = `<b>${Math.round(c.data[i]).toLocaleString('en-IN')}</b> · ${isLive ? 'Live, 15 Dec' : dt.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })}`;
  };
  hit.addEventListener('mousemove', move); hit.addEventListener('touchmove', move, { passive: true });
  hit.addEventListener('mouseleave', () => { cr.style.display = 'none'; tip.style.display = 'none'; });
}
function scopeSelect(id, val, withAll, withMine) {
  const o = (v, l) => `<option value="${v}" ${val === v ? 'selected' : ''}>${l}</option>`;
  return `<span class="sel"><select id="${id}" aria-label="Choose an index, sector or industry">
   ${withAll ? o('all', 'All listed companies') : ''}${withMine ? `<optgroup label="Yours">${o('mine', 'My shares (' + allHold.length + ')')}${o('wl', 'My watchlist (' + WATCH.length + ')')}</optgroup>` : ''}
   ${IDX_GROUPS.map(([g, ks]) => `<optgroup label="${g}">${ks.map(k => o('idx:' + k, IDXNAME[k] + ' (' + IDXM[k].length + ')')).join('')}</optgroup>`).join('')}
   <optgroup label="NSE sectors (22)">${SEC.map(s => o('sec:' + s, s)).join('')}</optgroup>
   <optgroup label="NSE industries (${IND.length})">${IND.map(s => o('ind:' + s, s)).join('')}</optgroup></select></span>`;
}
function stocksFor(scope) {
  if (scope === 'mine') return allHold.map(h => ({ s: h.sym, c: h.chg, m: (UBY[h.sym] || {}).m || 0, sec: h.sec, ind: h.ind, held: true, n: h.name }));
  if (scope === 'wl') return WATCH.map(w => ({ s: w.sym, c: w.chg, m: (UBY[w.sym] || {}).m || 0, sec: '', ind: w.ind, n: w.name }));
  if (scope.startsWith('idx:')) return IDXM[scope.slice(4)].map(s => UBY[s]).filter(Boolean);
  if (scope.startsWith('sec:')) return UNI.filter(u => u.sec === scope.slice(4));
  if (scope.startsWith('ind:')) return UNI.filter(u => u.ind === scope.slice(4));
  return UNI;
}
function aggFor(scope) {
  if (scope === 'all') return AGG.all;
  if (scope.startsWith('sec:')) return AGG['s:' + scope.slice(4)] || [0, 0, 0, 0, 0];
  if (scope.startsWith('ind:')) return AGG['i:' + scope.slice(4)] || [0, 0, 0, 0, 0];
  const l = stocksFor(scope); const up = l.filter(x => x.c > 0).length, dn = l.filter(x => x.c < 0).length;
  const w = l.reduce((a, x) => a + x.m, 0); const wc = w ? l.reduce((a, x) => a + x.m * x.c, 0) / w : 0;
  const s = l.map(x => x.c).sort((a, b) => a - b);
  return [up, l.length - up - dn, dn, +wc.toFixed(2), s.length ? s[Math.floor(s.length / 2)] : 0];
}

/* ================= 08 Sectors ================= */
let secK = null;
function renderSectors() {
  const secs = SEC.map(s => ({ s, c: AGG['s:' + s][3], n: AGG['s:' + s][0] + AGG['s:' + s][1] + AGG['s:' + s][2] })).sort((a, b) => b.c - a.c);
  const mx = Math.max(...secs.map(x => Math.abs(x.c)));
  const row = x => `<div class="srow" data-go="${lab(x.s)} sector page"><span class="sn">${lab(x.s)}</span><span class="strack"><i style="${x.c >= 0 ? 'left:50%' : 'right:50%'};width:${Math.abs(x.c) / mx * 50}%;background:${x.c >= 0 ? 'var(--green)' : 'var(--red)'}"></i></span><b class="num ${cls(x.c)}">${pct(x.c)}</b></div>`;
  const up = secs.filter(x => x.c > 0).length;
  const K = secK || (innerWidth < 640 ? 4 : 6); window._allSec = { secs, row }; const shown = 2 * K >= secs.length ? secs.map(row).join('') : secs.slice(0, K).map(row).join('') + `<button class="gapbtn" data-see="allsec"><span>${secs.length - 2 * K} sectors in between</span><b>See all ${secs.length} →</b></button>` + secs.slice(-K).map(row).join('');
  const b = bookFor('all'); const bySec = {};
  b.eq.forEach(h => { bySec[h.sec] = bySec[h.sec] || { v: 0, inds: new Set(), n: 0 }; bySec[h.sec].v += h.val; bySec[h.sec].inds.add(h.ind); bySec[h.sec].n++; });
  const mine = Object.entries(bySec).map(([s, o]) => ({ s, w: o.v / b.eqV * 100, inds: o.inds.size, n: o.n, st: PULSE[s] || 'Steady' })).sort((x, y) => y.w - x.w);
  const stCls = s => s === 'Below trend' ? 'r' : s === 'Losing steam' ? 'a' : s.startsWith('Bouncing') || s === 'Rising together' ? 'g' : '';
  const below = mine.filter(m => m.st === 'Below trend').reduce((a, m) => a + m.w, 0);
  $('#body-sectors').innerHTML = `<div class="grid2" style="margin-bottom:0">
    <div class="sub" style="background:var(--surface)"><div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:6px"><span class="lbl">Today's move · 22 sectors</span><span style="font-size:12.5px"><b class="up">${up} up</b> · <b class="dn">${22 - up} down</b></span></div>${shown}
      <p class="faint" style="font-size:12px;margin:8px 0 0">Each sector's move weights its companies (above ₹100 Cr) by market value · live at ${SNAP.time} IST.</p></div>
    <div class="sub" style="background:var(--surface)"><div style="display:flex;justify-content:space-between;gap:8px;margin-bottom:6px"><span class="lbl">Your sectors, by share of your shares</span><span class="faint" style="font-size:12px">${mine.length} sectors</span></div>
      <p style="margin:0 0 8px;font-size:13px">${Math.round(below)}% of your shares sit in sectors that are <b>below trend</b> on Sector Pulse.</p>
      ${(() => { const LIM = innerWidth < 640 ? 5 : 6; const list = mine.slice(0, LIM);
        window._mySec = { mine, stCls };
        return `<div class="tbl stbl"><table><thead><tr><th class="l">Sector</th><th class="hide-sm">Shares</th><th>Share of yours</th><th>Sector Pulse ${dot('Below trend: most stocks are under their trend. Losing steam: a rise has lost breadth. Bouncing back: a broad bounce after a fall. Rising together: most stocks are rising. Steady: none of these.')}</th></tr></thead><tbody>${list.map(m => `<tr class="click" data-go="${m.s} on Sector Pulse"><td class="l"><span class="nm">${m.s}<small>${m.inds} ${m.inds === 1 ? 'industry' : 'industries'}<span class="show-sm"> · ${m.n} shares</span></small></span></td><td class="hide-sm num">${m.n}</td><td><div class="share"><span class="b"><i style="width:${m.w / mine[0].w * 100}%"></i></span><b class="num">${m.w.toFixed(m.w < 10 ? 1 : 0)}%</b></div></td><td><span class="tag ${stCls(m.st)}">${m.st}</span></td></tr>`).join('')}</tbody></table></div>${mine.length > LIM ? `<div class="morerow">${seeAll('mysec', mine.length, `See all ${mine.length} of your sectors`)}</div>` : ''}`; })()}
    </div></div>
    <div class="links"><a href="#" data-go="Sector Pulse">Open Sector Pulse →</a><a href="#" data-go="Sector Rotation">Sector Rotation →</a></div>`;
}

/* ================= 09 Dividends ================= */
let divH = 170, flowH = 200;
const CMP = () => document.body.classList.contains('compact');
function renderDivs() {
  const m = DIVIDENDS.months; const mx = 25; const bw0 = ($('#body-divs').clientWidth || 420); const W = Math.max(300, innerWidth < 900 ? bw0 : bw0 * 0.62 - 20), H = divH, L = 26, B = 22, T = 14;
  const bw = (W - L) / m.length;
  const ticks = [0, 5, 10, 15, 20, 25];
  const y = v => T + (mx - v) * (H - T - B) / mx;
  const svg = `<svg viewBox="0 0 ${W} ${H}" data-chart="divs" style="width:100%;height:${H}px;display:block"><g class="axis">${ticks.map(t => `<line class="gridl" x1="${L}" x2="${W}" y1="${y(t)}" y2="${y(t)}"/><text x="${L - 6}" y="${y(t) + 4}" text-anchor="end">${t}</text>`).join('')}</g>
   ${m.map(([mo, v], i) => `<g data-tip="${mo} 2026 · ${v} payout${v === 1 ? '' : 's'} on your shares"><rect x="${L + i * bw + bw * .2}" y="${y(v)}" width="${bw * .6}" height="${Math.max(1, y(0) - y(v))}" rx="3" fill="${v ? 'var(--gold)' : 'var(--border)'}"/>${v ? `<text x="${L + i * bw + bw / 2}" y="${y(v) - 4}" text-anchor="middle" style="font-size:10.5px;fill:var(--ink-2);font-weight:600">${v}</text>` : ''}<text class="axis" x="${L + i * bw + bw / 2}" y="${H - 6}" text-anchor="middle" style="font-size:11px;fill:var(--faint)">${mo}</text></g>`).join('')}</svg>`;
  $('#body-divs').innerHTML = `<div class="dgrid">
    <div class="dside">
      <div class="dstats"><div class="sub"><div class="faint" style="font-size:12px">Received since 1 Apr ${dot('Shares you held before each ex-date × the amount per share declared; before any tax deducted at source.')}</div><b style="font-size:20px">${amt('₹1,05,575')}</b><div class="faint" style="font-size:12px">before tax</div></div><div class="sub"><div class="faint" style="font-size:12px">Payouts</div><b style="font-size:20px">122</b><div class="faint" style="font-size:12px">from 94 of your 114 companies</div></div></div>
      <div class="sub dnext"><span class="lbl">Coming up${DIV_UP.length ? ` · ${DIV_UP.length}` : ''}</span>${DIV_UP.length ? `<div class="dlist">${DIV_UP.slice(0, LIM.div).map(divRow).join('')}</div>${DIV_UP.length > LIM.div ? seeAll('div', DIV_UP.length) : ''}` : '<p>No record dates announced for your companies yet. They show here as soon as a company files one, with the amount per share.</p>'}</div>
    </div>
    <div class="dchart"><div class="lbl" style="margin-bottom:4px">Payouts by month <span class="faint" style="text-transform:none;letter-spacing:0;font-weight:500">(number of payouts)</span></div>${svg}
      <p class="faint" style="font-size:12px;margin:8px 0 0">Your shares have no buy dates, so each dividend this year counts as if you held the shares all year ${dot('Add buy dates on the Equity portfolio for exact figures.')}</p></div>
   </div>
   <div class="links"><a href="#" data-go="Dividends on Equity portfolio">Dividends on Equity portfolio →</a></div>`;
}

/* ================= 10 Funds ================= */
function renderFunds() {
  const ch = FUNDS.reduce((a, f) => a + f.val * f.chg / (100 + f.chg), 0);
  $('#body-funds').innerHTML = `<div class="sub" style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center;padding:10px">
     <div><div class="faint" style="font-size:12px">SIP debits</div><b>None due</b></div><div><div class="faint" style="font-size:12px">Manager changes</div><b>None recorded</b></div><div><div class="faint" style="font-size:12px">Slipped in category</div><b>None</b></div></div>
   <div class="lblrow"><span class="lbl">Your 7 funds · NAV of 14 Dec</span><span class="${cls(ch)}" style="font-size:12.5px;font-weight:600">${amt(smoney(ch))} today</span></div>
   ${FUNDS.map(f => `<div class="lrow" data-go="${f.name} fund page"><div class="w"><b>${esc(f.name)}</b><span>${f.cat}</span></div><span class="num ${cls(f.chg)}" style="width:60px;text-align:right">${pct(f.chg)}</span>${fundPill(f.score)}</div>`).join('')}
   <p class="faint" style="font-size:12px;margin:10px 0 0">A SIP shows here once two monthly buys of the same amount are added with their dates ${dot('Add your SIP buys on the MF portfolio to see the debit date and keep money ready a day before.')}</p>
   <div class="links"><a href="#" data-go="MF portfolio">Open MF portfolio →</a></div>`;
}

/* ================= 11 Flows ================= */
function renderFlows() {
  const d = FLOWS.slice(-state.flowN);
  const W = Math.max(300, ($('#body-flows').clientWidth || 420)), H = flowH, L = 44, B = 22, T = 8;
  const vals = d.flatMap(x => [x[1], x[2]]); let mx = Math.max(...vals.map(Math.abs)); const st = niceStep(mx / 2); mx = Math.ceil(mx / st) * st;
  const y = v => T + (mx - v) * (H - T - B) / (2 * mx);
  const bw = (W - L) / d.length;
  const ticks = []; for (let v = -mx; v <= mx; v += st) ticks.push(v);
  const svg = `<svg viewBox="0 0 ${W} ${H}" data-chart="flows" style="width:100%;height:${H}px;display:block"><g class="axis">${ticks.map(t => `<line class="gridl" x1="${L}" x2="${W}" y1="${y(t)}" y2="${y(t)}" ${t === 0 ? 'style="stroke:var(--faint)"' : ''}/><text x="${L - 6}" y="${y(t) + 4}" text-anchor="end">${t === 0 ? '0' : (t > 0 ? '+' : MINUS) + Math.abs(t / 1000).toLocaleString('en-IN') + 'k'}</text>`).join('')}
    <text x="${L}" y="${H - 5}">${d[0][0]}</text><text x="${W}" y="${H - 5}" text-anchor="end">${d[d.length - 1][0]}</text></g>
    ${d.map((r, i) => { const x0 = L + i * bw; return `<g data-tip="${r[0]} · FII ${cr(r[1])} · DII ${cr(r[2])}"><rect x="${x0}" y="${T}" width="${bw}" height="${H - T - B}" fill="transparent"/><rect x="${x0 + bw * .12}" y="${Math.min(y(0), y(r[1]))}" width="${bw * .36}" height="${Math.max(1, Math.abs(y(r[1]) - y(0)))}" fill="var(--fii)"/><rect x="${x0 + bw * .52}" y="${Math.min(y(0), y(r[2]))}" width="${bw * .36}" height="${Math.max(1, Math.abs(y(r[2]) - y(0)))}" fill="var(--dii)"/></g>`; }).join('')}</svg>`;
  const sf = d.reduce((a, r) => a + r[1], 0), sd = d.reduce((a, r) => a + r[2], 0);
  $('#body-flows').innerHTML = `<div class="grid2" style="grid-template-columns:1fr 1fr;gap:10px;margin-bottom:10px"><div class="sub"><div class="faint" style="font-size:12px">FII / FPI net · 14 Dec</div><b class="up" style="font-size:20px">▲ +₹1,742 Cr</b><div class="faint" style="font-size:12px">1 day of buying</div></div><div class="sub"><div class="faint" style="font-size:12px">DII net · 14 Dec</div><b class="up" style="font-size:20px">▲ +₹812 Cr</b><div class="faint" style="font-size:12px">3 days of buying</div></div></div>
   <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap"><div class="legend" style="margin:0"><span><i style="background:var(--fii)"></i>FII</span><span><i style="background:var(--dii)"></i>DII</span><span class="faint">₹ crore · hover a bar</span></div><div class="seg sm" id="flowSeg">${[10, 30].map(n => `<button data-fn="${n}" class="${state.flowN === n ? 'on' : ''}">${n} sessions</button>`).join('')}</div></div>${svg}
   <p style="font-size:13px;margin:6px 0 0">Last ${d.length} sessions: FII <b class="${cls(sf)}">${cr(sf)}</b> · DII <b class="${cls(sd)}">${cr(sd)}</b> ${dot('Sum of daily net figures, cash market, exchange trades only. IPO and QIP allotments are not included. 8 Nov was the Diwali trading session.')}</p>
   <div class="links"><a href="#" data-go="FII/DII data">Full FII/DII data and history →</a></div>`;
}

/* ================= 12 Global ================= */
function renderGlobal() {
  const g = state.glob; const rows = GLOBAL[g];
  const avg = k => (GLOBAL[k].reduce((a, r) => a + r[2], 0) / GLOBAL[k].length);
  $('#body-global').innerHTML = `<div class="seg sm" id="globSeg" style="margin-bottom:10px">${Object.keys(GLOBAL).map(k => `<button data-gl="${k}" class="${g === k ? 'on' : ''}">${k}${['US', 'Europe', 'Asia'].includes(k) ? ` <span class="${g === k ? '' : cls(avg(k))}" style="font-weight:700">${pct(avg(k), 1)}</span>` : ''}</button>`).join('')}</div>
   <div class="tbl"><table><thead><tr><th class="l">${g}</th><th>Last</th><th>1 day</th><th class="hide-sm">1 week</th><th class="hide-sm">1 month</th></tr></thead><tbody>${rows.map(r => `<tr class="${/stale/.test(r[5]) ? 'faint' : ''}"><td class="l"><span class="nm">${r[0]}<small>${r[5]}</small></span></td><td class="num">${lvl(r[1])}</td><td class="${/stale/.test(r[5]) ? 'faint' : cls(r[2])}">${/stale/.test(r[5]) ? '—' : pct(r[2])}</td><td class="hide-sm ${cls(r[3])}">${pct(r[3])}</td><td class="hide-sm ${cls(r[4])}">${pct(r[4])}</td></tr>`).join('')}</tbody></table></div>
   <div class="links"><a href="#" data-go="Global markets page">Globe, every region and 1-month lines →</a></div>`;
}

/* ================= 13 Heatmap ================= */
function hmColor(c) {
  const S = [[1.5, 1], [0.75, 2], [0.25, 3], [0.05, 4], [-0.05, 5], [-0.25, 6], [-0.75, 7], [-1.5, 8]];
  for (const [t, k] of S) if (c >= t) return [`var(--hm${k})`, `var(--hmf${k})`];
  return ['var(--hm9)', 'var(--hmf9)'];
}
function heatHtml(full) {
  let l = stocksFor(state.hmScope).map(x => ({ ...x }));
  const held = new Set(allHold.map(h => h.sym));
  const big = l.length > 120 && !full;
  const totalN = l.length;
  if (state.hmScope.startsWith('sec:') || state.hmScope.startsWith('ind:')) { l.sort((a, b) => b.m - a.m); if (!full) l = l.slice(0, 100); }
  const so = state.hmSort; l.sort((a, b) => so === 'gain' ? b.c - a.c : so === 'fall' ? a.c - b.c : so === 'az' ? lab(a.s).localeCompare(lab(b.s)) : b.m - a.m);
  if (big && !state.hmScope.startsWith('sec:') && !state.hmScope.startsWith('ind:')) l = l.slice(0, 120);
  const a = aggFor(state.hmScope);
  const name = state.hmScope === 'mine' ? 'My shares' : state.hmScope === 'wl' ? 'My watchlist' : state.hmScope.startsWith('idx:') ? IDXNAME[state.hmScope.slice(4)] : state.hmScope.slice(4);
  const tiles = state.hmView === 'grid' ? `<div class="hm" data-n="${l.length}">${l.map(x => { const [bg, fg] = hmColor(x.c); return `<button class="tile${held.has(x.s) ? ' held' : ''}" style="background:${bg};color:${fg}" data-tip="${lab(x.s)}${x.ind ? ' · ' + esc(x.ind) : ''} · ${pct(x.c)}${x.m ? ' · ₹' + x.m.toLocaleString('en-IN') + ' Cr' : ''}${held.has(x.s) ? ' · you hold it' : ''}" data-go="${lab(x.s)} company report"><b>${lab(x.s)}</b><span>${pct(x.c)}</span></button>`; }).join('')}</div>`
    : `<div class="tbl"><table><thead><tr><th class="l">Stock</th><th class="hide-sm">Industry</th><th>Today</th><th class="hide-sm">Market value</th></tr></thead><tbody>${(full ? l : l.slice(0, 12)).map(x => `<tr class="click" data-go="${lab(x.s)} company report"><td class="l nm">${lab(x.s)}${held.has(x.s) ? ' <span class="tag" style="font-size:10px">Held</span>' : ''}</td><td class="hide-sm">${esc(x.ind || '')}</td><td class="${cls(x.c)}">${pct(x.c)}</td><td class="hide-sm">${x.m ? '₹' + x.m.toLocaleString('en-IN') + ' Cr' : '—'}</td></tr>`).join('')}</tbody></table></div>${!full && l.length > 12 ? seeAll('heatall', l.length, `See all ${l.length}`) : ''}`;
  const up = l.filter(x => x.c > 0).length, dn = l.filter(x => x.c < 0).length;
  const capNote = l.length < totalN ? ` · largest ${l.length} of ${totalN} by market value (all ${totalN} in the expanded view)` : '';
  const ctrls = `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px">
     <div style="display:flex;gap:8px;flex-wrap:wrap">${scopeSelect(full ? 'hmScopeM' : 'hmScope', state.hmScope, false, true)}
     <span class="sel"><select id="${full ? 'hmSortM' : 'hmSort'}" aria-label="Sort">${[['gain', 'Biggest gain first'], ['fall', 'Biggest fall first'], ['az', 'A to Z'], ['mcap', 'Market value']].map(([k, v]) => `<option value="${k}" ${so === k ? 'selected' : ''}>${v}</option>`).join('')}</select></span></div>
     <div class="seg sm">${[['grid', 'Grid'], ['list', 'List']].map(([k, v]) => `<button data-hv="${k}" class="${state.hmView === k ? 'on' : ''}">${v}</button>`).join('')}</div></div>`;
  if (!full) { const ht = $('#heatTools'); if (ht) ht.innerHTML = ctrls.replace('margin-bottom:10px', 'margin:0'); }
  return `${full ? ctrls : ''}
   ${tiles}
   <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-top:10px;font-size:12.5px">
     <span><b>${esc(name)}</b> · <span class="up">${up} up</span> · <span class="dn">${dn} down</span> · size-weighted ${pct(a[3])}${capNote} · <span style="display:inline-flex;align-items:center;gap:4px"><i style="width:10px;height:10px;border:2px solid var(--ink);border-radius:3px;display:inline-block"></i>you hold it</span></span>
     <span class="scale">−1.5%${[-2, -1, -0.5, -0.1, 0, 0.1, 0.5, 1, 2].map(v => `<i style="background:${hmColor(v)[0]}"></i>`).join('')}+1.5%</span></div>`;
}
function renderHeat() { $('#body-heat').innerHTML = heatHtml(false); }
