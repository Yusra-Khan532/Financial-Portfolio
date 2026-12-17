/* ================= 07 Market chart: candles / bars / line, daily / weekly, Nifty 50 / Sensex ================= */
const LIVE_BAR = { n: { o: 26017.20, h: 26050.20, l: 25815.25, c: 25857.70, prev: 25931.50, name: 'Nifty 50', pe: 21.1 }, s: { o: 84907.71, h: 84984.44, l: 84227.36, c: 84316.66, prev: 84602.55, name: 'Sensex', pe: null } };
const HIST = { n: decodeOHLC(OHLC_N), s: decodeOHLC(OHLC_S) };
Object.entries(HIST).forEach(([k, a]) => { const L = LIVE_BAR[k]; a.push({ d: new Date('2026-12-15T00:00:00Z'), o: L.o, h: L.h, l: L.l, c: L.c, live: true }); });
const EMAS = {}; Object.entries(HIST).forEach(([k, a]) => { const al50 = 2 / 51, al200 = 2 / 201; let e50 = a[0].c, e200 = a[0].c; EMAS[k] = a.map((r, i) => { if (!r.live) { e50 = r.c * al50 + e50 * (1 - al50); e200 = r.c * al200 + e200 * (1 - al200); } return [e50, e200]; }); });
Object.assign(state, { chIdx: 'n', chTf: 'D', chType: 'candle', period: '6M' });
const PER_DAYS = { '1M': 31, '3M': 92, '6M': 183, '1Y': 366, '3Y': 1096, '5Y': 1830 };
function weekly(a) {
  const out = []; let cur = null;
  a.forEach(r => { const d = new Date(r.d); const wd = (d.getUTCDay() + 6) % 7; const wk = new Date(d.getTime() - wd * 864e5).toISOString().slice(0, 10);
    if (!cur || cur.k !== wk) { cur = { k: wk, d: r.d, o: r.o, h: r.h, l: r.l, c: r.c, live: r.live }; out.push(cur); } else { cur.h = Math.max(cur.h, r.h); cur.l = Math.min(cur.l, r.l); cur.c = r.c; cur.d = r.d; cur.live = r.live || cur.live; } });
  return out;
}
function chartData() {
  const k = state.chIdx, all = HIST[k]; const last = all[all.length - 1].d;
  const from = new Date(last.getTime() - PER_DAYS[state.period] * 864e5);
  let rows = all.map((r, i) => ({ ...r, e: EMAS[k][i] })).filter(r => r.d >= from);
  if (state.chTf === 'W') rows = weekly(rows);
  return rows;
}
const fmtD = d => d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
function chartSvg() {
  const rows = chartData(); const daily = state.chTf === 'D';
  const bw = ($('#body-market') || {}).clientWidth || 1000; const W = Math.round(innerWidth < 900 ? bw - 32 : bw * 0.6 - 34), H = innerWidth < 900 ? (CMP() ? 200 : 250) : chartH, L = 4, R = 58, T = 10, B = 24;
  const vals = rows.flatMap(r => [r.h, r.l, ...(daily ? r.e : [])]);
  let mn = Math.min(...vals), mx = Math.max(...vals); const pad = (mx - mn) * .06; mn -= pad; mx += pad;
  const n = rows.length, step = (W - L - R) / n;
  const x = i => L + step * (i + .5), y = v => T + (mx - v) * (H - T - B) / (mx - mn);
  const st = niceStep((mx - mn) / 5); const ticks = []; for (let v = Math.ceil(mn / st) * st; v <= mx; v += st) ticks.push(v);
  const lastC = rows[n - 1].c; const tagY = y(lastC);
  const up = 'var(--green)', dn = 'var(--red)';
  let marks = '';
  if (state.chType === 'line') {
    const p = rows.map((r, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(r.c).toFixed(1)).join('');
    const col = lastC >= rows[0].c ? up : dn;
    marks = `<path d="${p}L${x(n - 1)},${H - B}L${x(0)},${H - B}Z" fill="${col}" opacity=".08"/><path d="${p}" fill="none" stroke="${col}" stroke-width="1.8"/>`;
  } else {
    const bwid = Math.max(1, Math.min(10, step * .62));
    marks = rows.map((r, i) => { const c = r.c >= r.o ? up : dn; const X = x(i);
      if (state.chType === 'bar') return `<path d="M${X},${y(r.h)}V${y(r.l)}M${X - bwid / 2},${y(r.o)}H${X}M${X},${y(r.c)}H${X + bwid / 2}" stroke="${c}" stroke-width="${step > 4 ? 1.4 : 1}" fill="none"/>`;
      const top = y(Math.max(r.o, r.c)), h = Math.max(1, Math.abs(y(r.o) - y(r.c)));
      return `<line x1="${X}" x2="${X}" y1="${y(r.h)}" y2="${y(r.l)}" stroke="${c}" stroke-width="1"/><rect x="${X - bwid / 2}" y="${top}" width="${bwid}" height="${h}" fill="${c}"/>`; }).join('');
  }
  const ema = idx => daily ? `<path d="${rows.map((r, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(r.e[idx]).toFixed(1)).join('')}" fill="none" stroke="${idx ? 'var(--fii)' : 'var(--dii)'}" stroke-width="1.3"/>` : '';
  const mlab = []; let lm = -1, ly = -1;
  rows.forEach((r, i) => { const m = r.d.getUTCMonth(), yr = r.d.getUTCFullYear(); const long = PER_DAYS[state.period] > 400; if (long ? yr !== ly : m !== lm) { if (i > 1) mlab.push([i, long ? String(yr) : r.d.toLocaleString('en-GB', { month: 'short', timeZone: 'UTC' }).slice(0, 3)]); lm = m; ly = yr; } });
  const every = Math.max(1, Math.ceil(mlab.length / Math.max(3, Math.floor(W / 70))));
  const prev = LIVE_BAR[state.chIdx].prev;
  window._chart = { rows, x, y, W, H, L, R, T, B, step };
  return `<svg viewBox="0 0 ${W} ${H}" id="nchart" style="width:100%;height:auto;display:block">
   <g class="axis">${ticks.map(v => `<line class="gridl" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>${Math.abs(y(v) - tagY) > 13 ? `<text x="${W - R + 6}" y="${y(v) + 4}">${Math.round(v).toLocaleString('en-IN')}</text>` : ''}`).join('')}
   ${mlab.filter((m, i) => i % every === 0).map(([i, l]) => `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${l}</text>`).join('')}</g>
   ${ema(1)}${ema(0)}${marks}
   ${prev >= mn && prev <= mx ? `<line x1="${L}" x2="${W - R}" y1="${y(prev)}" y2="${y(prev)}" stroke="var(--faint)" stroke-dasharray="3 4" stroke-width="1"/>` : ''}
   <rect x="${W - R + 2}" y="${tagY - 9}" width="54" height="18" rx="4" fill="${lastC >= prev ? up : dn}"/><text x="${W - R + 29}" y="${tagY + 4}" text-anchor="middle" style="font-size:11px;fill:var(--on-accent);font-weight:700">${Math.round(lastC).toLocaleString('en-IN')}</text>
   <g id="cross" style="display:none" pointer-events="none"><line id="cx" y1="${T}" y2="${H - B}" stroke="var(--ink)" stroke-width="1" opacity=".35"/><line id="cy" x1="${L}" x2="${W - R}" stroke="var(--ink)" stroke-width="1" opacity=".25" stroke-dasharray="2 3"/></g>
   <rect x="${L}" y="${T}" width="${W - L - R}" height="${H - T - B}" fill="transparent" id="chit"/></svg>`;
}
function ohlcLine(r, prevC) {
  const ch = prevC ? (r.c / prevC - 1) * 100 : null;
  return `<b>${r.live ? 'Today, live' : (state.chTf === 'W' ? 'Week to ' : '') + fmtD(r.d)}</b> <span>O ${lvl(r.o)}</span><span>H ${lvl(r.h)}</span><span>L ${lvl(r.l)}</span><span>C ${lvl(r.c)}</span>${ch == null ? '' : `<span class="${cls(ch)}">${pct(ch)}</span>`}`;
}
function wireChart() {
  const svg = $('#nchart'); if (!svg) return; const c = window._chart;
  const read = $('#ohlcRead'); const def = read.innerHTML;
  const move = ev => {
    const r = svg.getBoundingClientRect(); const px = ((ev.touches ? ev.touches[0].clientX : ev.clientX) - r.left) * c.W / r.width;
    let i = Math.floor((px - c.L) / c.step); i = Math.max(0, Math.min(c.rows.length - 1, i));
    const row = c.rows[i]; const X = c.x(i), Y = c.y(row.c);
    $('#cross').style.display = ''; ['x1', 'x2'].forEach(a => $('#cx').setAttribute(a, X)); ['y1', 'y2'].forEach(a => $('#cy').setAttribute(a, Y));
    read.innerHTML = ohlcLine(row, i ? c.rows[i - 1].c : null);
  };
  const hit = $('#chit');
  hit.addEventListener('mousemove', move); hit.addEventListener('touchmove', move, { passive: true });
  hit.addEventListener('mouseleave', () => { $('#cross').style.display = 'none'; read.innerHTML = def; });
}
function idxRet(k, days) { const a = HIST[k]; const last = a[a.length - 1]; const t = new Date(last.d.getTime() - days * 864e5); let b = a[0]; for (const r of a) { if (r.d <= t) b = r; else break; } return (last.c / b.c - 1) * 100; }
function renderMarket() {
  if (state.chIdx === 's' && /3Y|5Y/.test(state.period)) state.period = '1Y';
  const k = state.chIdx, LB = LIVE_BAR[k];
  const rows = chartData();
  const hi = Math.max(...rows.map(r => r.h)), lo = Math.min(...rows.map(r => r.l)), first = rows[0].o;
  const chg = (LB.c / LB.prev - 1) * 100, pts = LB.c - LB.prev;
  const keyIdx = ['Nifty 50', 'BSE SENSEX', 'Nifty Bank', 'NIFTY MIDCAP 100', 'NIFTY Smallcap 100', 'Nifty IT', 'INDIA VIX'].map(IDXBY);
  const a = aggFor(state.bScope); const tot = a[0] + a[1] + a[2];
  const words = a[2] > a[0] * 1.15 ? 'More stocks are falling than rising' : a[0] > a[2] * 1.15 ? 'More stocks are rising than falling' : 'Risers and fallers are close to even';
  const sizeW = Math.abs(a[3]) < 0.15 ? 'big companies are close to flat' : a[3] < 0 ? 'big companies are lower' : 'big companies are higher';
  const seg = (id, key, opts) => `<div class="seg sm" id="${id}">${opts.map(([v, l]) => { const off = key === 'period' && k === 's' && /3Y|5Y/.test(v); return `<button data-ch="${key}:${v}" class="${state[key] === v ? 'on' : ''}"${off ? ' disabled data-tip="FinLit\u2019s stored Sensex history starts on 26 Dec 2024."' : ''}>${l}</button>`; }).join('')}</div>`;
  const lastRow = rows[rows.length - 1], prevRow = rows[rows.length - 2];
  const sNote = k === 's' ? `<span class="tag r" data-tip="FinLit's stored Sensex history has no days between 8 and 14 Dec. Today's bar is the live level. Developer note D16.">History to 7 Dec</span>` : '';
  $('#body-market').innerHTML = `
   <div class="grid2 mgrid" style="margin-bottom:0">
    <div class="sub" style="background:var(--surface)">
      <div class="chtools">${seg('chIdx', 'chIdx', [['n', 'Nifty 50'], ['s', 'Sensex']])}${seg('chTf', 'chTf', [['D', 'D'], ['W', 'W']])}${seg('chType', 'chType', [['candle', 'Candles'], ['bar', 'Bars'], ['line', 'Line']])}<span style="flex:1"></span>${seg('periodSeg', 'period', ['1M', '3M', '6M', '1Y', '3Y', '5Y'].map(p => [p, p]))}</div>
      <div class="chhead"><div><div class="faint" style="font-size:12px">${LB.name} · live ${SNAP.time} IST ${sNote}</div><div style="display:flex;align-items:baseline;gap:8px;flex-wrap:wrap"><b style="font-size:24px" class="num">${lvl(LB.c)}</b><b class="${cls(chg)}">${pct(chg)} · ${pts < 0 ? MINUS : '+'}${Math.abs(pts).toFixed(2)} pts</b></div></div>
        <div class="chret"><span>1M <b class="${cls(idxRet(k, 31))}">${pct(idxRet(k, 31))}</b></span><span>6M <b class="${cls(idxRet(k, 183))}">${pct(idxRet(k, 183))}</b></span><span>1Y <b class="${cls(idxRet(k, 366))}">${pct(idxRet(k, 366))}</b></span>${LB.pe ? `<span>P/E <b>${LB.pe}</b></span>` : ''}</div></div>
      <div class="ohlc" id="ohlcRead">${ohlcLine(lastRow, prevRow && prevRow.c)}</div>
      <div class="legend" style="margin:6px 0 2px">${state.chTf === 'D' ? `<span><i style="background:var(--dii)"></i>50-day average ${lvl(EMAS[k][EMAS[k].length - 2][0])}</span><span><i style="background:var(--fii)"></i>200-day average ${lvl(EMAS[k][EMAS[k].length - 2][1])}</span>` : '<span class="faint">Weekly bars: each covers Monday to Friday</span>'}<span><i style="background:transparent;border-top:1px dashed var(--faint);height:0;border-radius:0"></i>Previous close ${lvl(LB.prev)}</span></div>
      <div class="chartbox" id="chartbox">${chartSvg()}</div>
      <div class="stats">
        <div class="stat"><div class="k">Period high</div><div class="v num">${Math.round(hi).toLocaleString('en-IN')}</div></div>
        <div class="stat"><div class="k">Period low</div><div class="v num">${Math.round(lo).toLocaleString('en-IN')}</div></div>
        <div class="stat"><div class="k">From the low</div><div class="v ${cls(LB.c - lo)}">${pct((LB.c / lo - 1) * 100)}</div></div>
        <div class="stat"><div class="k">${state.period} change</div><div class="v ${cls(LB.c - first)}">${pct((LB.c / first - 1) * 100)}</div></div>
        <div class="stat"><div class="k">From the high ${dot('All figures use today’s live level. Stored closes come from FinLit’s index store.')}</div><div class="v ${cls(LB.c - hi)}">${pct((LB.c / hi - 1) * 100)}</div></div>
      </div>
    </div>
    <div style="display:flex;flex-direction:column;gap:12px;min-width:0">
      <div class="tbl"><table><thead><tr><th class="l">Index</th><th>Level</th><th>Today</th></tr></thead><tbody>${keyIdx.map((x, i) => `<tr class="click${i > 3 ? ' hide-sm' : ''}" data-go="${x.name} index page"><td class="l nm">${x.name.replace('NIFTY MIDCAP 100', 'Nifty Midcap 100').replace('NIFTY Smallcap 100', 'Nifty Smallcap 100').replace('INDIA VIX', 'India VIX').replace('BSE SENSEX', 'Sensex')}</td><td class="num">${lvl(x.lv)}</td><td class="${x.name === 'INDIA VIX' ? 'faint' : cls(x.c)}">${pct(x.c)}</td></tr>`).join('')}</tbody></table></div>
      <div class="sub">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px"><span class="lbl">Breadth of ${dot('How many stocks are rising, flat or falling today. Size-weighted counts each company by market value (above ₹100 Cr); typical stock is the median move.')}</span>${scopeSelect('bScope', state.bScope, true)}</div>
        <div class="split" style="height:12px"><i style="width:${a[0] / tot * 100}%;background:var(--green)"></i><i style="width:${a[1] / tot * 100}%;background:var(--neutral)"></i><i style="width:${a[2] / tot * 100}%;background:var(--red)"></i></div>
        <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-top:6px"><span class="up">▲ ${a[0].toLocaleString('en-IN')} rising</span><span class="faint">${a[1].toLocaleString('en-IN')} unchanged</span><span class="dn">▼ ${a[2].toLocaleString('en-IN')} falling</span></div>
        <p style="margin:8px 0 0;font-size:13px"><b>${words}</b>; ${sizeW}.</p>
        <p class="faint" style="font-size:12px;margin:4px 0 0">Size-weighted ${pct(a[3])} · typical stock ${pct(a[4])} · ${tot.toLocaleString('en-IN')} stocks</p>
      </div>
    </div>
   </div>
   <div class="lblrow"><span class="lbl">What the market adds up to</span><button class="linkbtn" data-see="readings" style="font-size:13px">Show the six readings →</button></div>
   <div class="verdict mixed"><span class="vk">Today, so far</span><span class="tag g">1 good sign</span><span class="tag a">3 mixed</span><span class="tag r">2 warnings</span><span class="vt">A mixed market: big companies are holding up better than small ones.</span></div>`;
  wireChart();
}

/* ================= 10 Funds as an aligned table ================= */
function renderFunds() {
  if (!$('#body-funds')) return;
  const ch = FUNDS.reduce((a, f) => a + f.val * f.chg / (100 + f.chg), 0);
  $('#body-funds').innerHTML = `<div class="sub" style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center;padding:10px">
     <div><div class="faint" style="font-size:12px">SIP debits ${dot('A SIP shows here once two monthly buys of the same amount are added with their dates on the MF portfolio.')}</div><b>None due</b></div><div><div class="faint" style="font-size:12px">Manager changes</div><b>None recorded</b></div><div><div class="faint" style="font-size:12px">Slipped in category</div><b>None</b></div></div>
   <div class="lblrow"><span class="lbl">Your 7 funds · NAV of 14 Dec</span><span class="${cls(ch)}" style="font-size:12.5px;font-weight:600">${amt(smoney(ch))} today</span></div>
   <div class="tbl ftbl"><table><thead><tr><th class="l">Fund</th><th>Value</th><th>Today</th><th class="hide-sm">1 year</th><th class="grp hide-sm">Fund Score ${dot('Mutual Fund Score out of 100, from the MF pages.')}</th></tr></thead><tbody>${FUNDS.map(f => `<tr class="click" data-go="${esc(f.name)} fund page"><td class="l"><span class="nm">${esc(f.name.replace(' (folio 2)', ''))}<small>${f.cat}${/folio 2/.test(f.name) ? ' · 2nd folio' : ''}</small></span><span class="show-sm fpill">${fundPill(f.score)}</span></td><td>${amt(money(f.val))}</td><td class="${cls(f.chg)}">${pct(f.chg)}</td><td class="hide-sm ${cls(f.y1)}">${f.y1 == null ? '<span class="faint">New</span>' : pct(f.y1, 1)}</td><td class="grp hide-sm">${fundPill(f.score)}</td></tr>`).join('')}</tbody></table></div>
   <div class="links"><a href="#" data-go="MF portfolio">Open MF portfolio →</a></div>`;
}
