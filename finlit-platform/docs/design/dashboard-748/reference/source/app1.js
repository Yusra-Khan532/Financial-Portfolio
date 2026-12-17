/* ================= helpers ================= */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MINUS = '−';
const inr = n => Math.round(Math.abs(n)).toLocaleString('en-IN');
const money = n => (n < 0 ? MINUS : '') + '₹' + inr(n);
const smoney = n => (n > 0 ? '+' : n < 0 ? MINUS : '') + '₹' + inr(n);
const pct = (x, d = 2) => x == null || isNaN(x) ? '—' : (x > 0 ? '+' : x < 0 ? MINUS : '') + Math.abs(x).toFixed(d) + '%';
const cls = x => x == null || Math.abs(x) < 0.005 ? 'flat' : x > 0 ? 'up' : 'dn';
const lvl = (n, d = 2) => n.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d });
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const cr = n => (n < 0 ? MINUS : n > 0 ? '+' : '') + '₹' + Math.round(Math.abs(n)).toLocaleString('en-IN') + ' Cr';
const band = s => s == null ? ['Not rated', 'none'] : s >= 80 ? ['Strong', 'strong'] : s >= 65 ? ['Healthy', 'healthy'] : s >= 50 ? ['Average', 'average'] : ['Weak', 'weak'];
const scorePill = (s, sm) => { const [w, c] = band(s); return s == null ? `<span class="pill none${sm ? ' sm' : ''}">Not rated</span>` : `<span class="pill ${c}${sm ? ' sm' : ''}" data-tip="Fundamental score (FinLit Prism) ${Math.round(s)} out of 100: ${w}">${Math.round(s)} · ${w}</span>`; };
const fundPill = s => { const [w, c] = band(s); return `<span class="pill ${c}" data-tip="Mutual Fund Score ${Math.round(s)} out of 100: ${w}">${Math.round(s)} · ${w}</span>`; };
const ARW = { 'Strong uptrend': ['↑', 'up'], 'Uptrend': ['↗', 'up'], 'Sideways': ['→', 'flat'], 'Downtrend': ['↘', 'dn'], 'Strong downtrend': ['↓', 'dn'] };
const trend = t => t ? `<span class="trend ${ARW[t][1]}">${ARW[t][0]} ${t}</span>` : '<span class="faint">—</span>';
const dotH = (h, t) => `<span class="dot" tabindex="0" role="img" data-tip-h="${esc(h)}" data-tip="${esc(t)}" aria-label="${esc(h + ': ' + t)}">i</span>`;
const dot = t => `<span class="dot" tabindex="0" role="img" data-tip="${esc(t)}" aria-label="${esc(t)}">i</span>`;
const toast = (m) => { const t = $('#toast'); t.textContent = m; t.classList.add('show'); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('show'), 2200); };
const store = { get(k, d) { try { const v = localStorage.getItem('flp-' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } }, set(k, v) { try { localStorage.setItem('flp-' + k, JSON.stringify(v)); } catch (e) { } } };
/* BSE-only companies have number codes: show a short company name, never the code */
const CODE_NAMES = {"500388": "Shree Krishna Paper Mills", "505890": "Kennametal India", "511463": "Alexander Stamps & Coin", "512257": "Swasti Vinayaka Art", "516038": "KS Smart Technologies", "516108": "South India Paper Mills", "523411": "ADC India Communications", "523550": "Krypton Industries", "526179": "Ludlow Jute & Specialities", "526433": "ASM Technologies", "526443": "Artificial Electronics", "526570": "Midwest Energy", "526775": "Valiant Communications", "532806": "AI Champdany Industries", "539098": "Filtra Consultants", "539143": "Panth Infinity", "539224": "HCKK Ventures", "539225": "Jiya Eco-Products", "540718": "Aayush Art & Bullion", "542802": "Galactico Corporate", "542924": "Janus Corporation", "543209": "Billwin Industries", "543542": "Kesar India", "543595": "EP Biocomposites", "543624": "Maagh Advertising", "543799": "SVJ Enterprises", "543831": "Bright Outdoor Media", "543971": "Bondada Engineering", "543997": "Organic Recycling Systems", "544199": "GEM Enviro Management", "544219": "VVIP Infratech", "544291": "Rajesh Power Services", "544937": "NSE (National Stock Exchange)"};
const lab = s => /^\d+$/.test(s) ? (CODE_NAMES[s] || 'BSE company') : s;
const amt = s => `<span class="amt">${s}</span>`;

/* ================= data prep ================= */
const HOLD = HOLD_RAW.trim().split('\n').map(l => { const p = l.split('|'); return { sym: p[0], name: p[1], ind: p[2], pf: p[3], qty: +p[4], price: +p[5], chg: +p[6], score: p[7] === '' ? null : +p[7], st: p[8], lt: p[9] }; });
HOLD.forEach(h => { h.sec = IND2SEC[h.ind] || 'Other'; h.val = h.qty * h.price; h.today = h.val * h.chg / (100 + h.chg); });
const UNI = UNI_RAW.split(';').map(r => { const p = r.split(','); return { s: p[0], c: +p[1], m: +p[2], sec: SEC[+p[3]] || '', ind: IND[+p[4]] || '' }; });
const UBY = Object.fromEntries(UNI.map(u => [u.s, u]));
const IDXM = {}; IDX_RAW.split('|').forEach(b => { const [k, v] = b.split(':'); IDXM[k] = v.split('.').map(x => UNI[parseInt(x, 36)].s); });
const uni = (...l) => [...new Set(l.flat())];
IDXM.NIFTY100 = uni(IDXM.NIFTY50, IDXM.NIFTYNEXT50);
IDXM.NIFTY200 = uni(IDXM.NIFTY100, IDXM.NIFTYMIDCAP100);
IDXM.NIFTY500 = uni(IDXM.NIFTY100, IDXM.NIFTYMIDCAP150, IDXM.NIFTYSMALLCAP250);
IDXM.NIFTYLARGEMID250 = uni(IDXM.NIFTY100, IDXM.NIFTYMIDCAP150);
IDXM.NIFTYMIDSMALL400 = uni(IDXM.NIFTYMIDCAP150, IDXM.NIFTYSMALLCAP250);
const IDXNAME = { NIFTY50: 'Nifty 50', NIFTYNEXT50: 'Nifty Next 50', NIFTY100: 'Nifty 100', NIFTY200: 'Nifty 200', NIFTY500: 'Nifty 500', NIFTYMIDCAP50: 'Nifty Midcap 50', NIFTYMIDCAP100: 'Nifty Midcap 100', NIFTYMIDCAP150: 'Nifty Midcap 150', NIFTYMIDCAPSELECT: 'Nifty Midcap Select', NIFTYSMALLCAP50: 'Nifty Smallcap 50', NIFTYSMALLCAP100: 'Nifty Smallcap 100', NIFTYSMALLCAP250: 'Nifty Smallcap 250', NIFTYMICROCAP250: 'Nifty Microcap 250', NIFTYLARGEMID250: 'Nifty LargeMidcap 250', NIFTYMIDSMALL400: 'Nifty MidSmallcap 400', NIFTYBANK: 'Nifty Bank', NIFTYPVTBANK: 'Nifty Private Bank', NIFTYPSUBANK: 'Nifty PSU Bank', NIFTYFINSERVICE: 'Nifty Financial Services', NIFTYIT: 'Nifty IT', NIFTYAUTO: 'Nifty Auto', NIFTYPHARMA: 'Nifty Pharma', NIFTYHEALTHCARE: 'Nifty Healthcare', NIFTYFMCG: 'Nifty FMCG', NIFTYMETAL: 'Nifty Metal', NIFTYENERGY: 'Nifty Energy', NIFTYOILGAS: 'Nifty Oil & Gas', NIFTYREALTY: 'Nifty Realty', NIFTYMEDIA: 'Nifty Media', NIFTYCONSUMERDURABLES: 'Nifty Consumer Durables', NIFTYCOMMODITIES: 'Nifty Commodities', NIFTYINFRA: 'Nifty Infrastructure', NIFTYMANUFACTURING: 'Nifty India Manufacturing' };
const IDX_GROUPS = [['Broad market', ['NIFTY50', 'NIFTYNEXT50', 'NIFTY100', 'NIFTY200', 'NIFTY500', 'NIFTYLARGEMID250', 'NIFTYMIDSMALL400']], ['Mid and small', ['NIFTYMIDCAP50', 'NIFTYMIDCAP100', 'NIFTYMIDCAP150', 'NIFTYMIDCAPSELECT', 'NIFTYSMALLCAP50', 'NIFTYSMALLCAP100', 'NIFTYSMALLCAP250', 'NIFTYMICROCAP250']], ['Sector and theme indices', ['NIFTYBANK', 'NIFTYPVTBANK', 'NIFTYPSUBANK', 'NIFTYFINSERVICE', 'NIFTYIT', 'NIFTYAUTO', 'NIFTYPHARMA', 'NIFTYHEALTHCARE', 'NIFTYFMCG', 'NIFTYMETAL', 'NIFTYENERGY', 'NIFTYOILGAS', 'NIFTYREALTY', 'NIFTYMEDIA', 'NIFTYCONSUMERDURABLES', 'NIFTYCOMMODITIES', 'NIFTYINFRA', 'NIFTYMANUFACTURING']]];
const ALLIDX = ALLIDX_RAW.split('~').map((r, i) => { const p = r.split('|'); return { name: p[0], g: p[1], ex: p[2], lv: +p[3], c: p[4] === '' ? null : +p[4], i }; });
const IDXBY = n => ALLIDX.find(x => x.name.toLowerCase() === n.toLowerCase());

/* holdings aggregated by stock for a portfolio filter */
function holdingsFor(pf) {
  const m = {};
  HOLD.filter(h => pf === 'all' || h.pf === pf).forEach(h => {
    const k = h.sym; if (!m[k]) m[k] = { ...h, qty: 0, val: 0, today: 0, pfs: [] };
    m[k].qty += h.qty; m[k].val += h.val; m[k].today += h.today; m[k].pfs.push(h.pf);
  });
  return Object.values(m);
}
function etfFor(pf) {
  return ETFS.map(e => { const q = pf === 'all' ? Object.values(e.qty).reduce((a, b) => a + b, 0) : (e.qty[pf] || 0); const val = e.price ? q * e.price : 0; return { ...e, q, val, today: val * e.chg / (100 + e.chg) }; }).filter(e => pf === 'all' || e.q > 0);
}
function bookFor(pf) {
  const eq = holdingsFor(pf), et = etfFor(pf), mf = pf === 'all' ? FUNDS : [];
  const s = (a, k) => a.reduce((x, y) => x + (y[k] || 0), 0);
  const eqV = s(eq, 'val'), eqT = s(eq, 'today'), etV = s(et, 'val'), etT = s(et, 'today');
  const mfV = s(mf, 'val'), mfT = mf.reduce((a, f) => a + f.val * f.chg / (100 + f.chg), 0);
  return { eq, et, mf, eqV, eqT, etV, etT, mfV, mfT, tot: eqV + etV + mfV, totT: eqT + etT + mfT };
}
const PF_LABEL = id => id === 'all' ? 'All portfolios' : (p => `${p.name} · ${p.broker}`)(PORTFOLIOS.find(p => p.id === id));
const allHold = holdingsFor('all');
const WATCH_ONLY = WATCH.filter(w => !w.held);
const FOLLOWED = [...allHold.map(h => ({ sym: h.sym, name: h.name, price: h.price, chg: h.chg, score: h.score, st: h.st, lt: h.lt, ind: h.ind, held: true, peer: (WATCH.find(w => w.sym === h.sym) || {}).peer })), ...WATCH_ONLY.map(w => ({ ...w }))];

const state = { pf: store.get('pf', 'all'), tab: 'all', eqSort: ['val', -1], eqAll: false, mySecAll: false, eqQ: '', eqBand: 'all', eqTrend: 'all', eqSec: 'all', eqDay: 'all', wlQ: '', wlTab: 'mine', wlSort: ['abs', -1], wlMore: false, alertF: 'all', alertMore: false, newsScope: 'market', newsTab: 'ipo', briefT: 'now', period: '6M', bScope: 'all', hmScope: 'idx:NIFTY50', hmSort: 'gain', hmView: 'grid', glob: 'US', flowN: 30, secMore: false, myAlerts: [], meetAll: false, ipoAll: false, filAll: false };
