// SIP Pulse (task #550): the page body, a port of the team's design pack FinLit-SIP-Pulse (6 Dec 2026, src/core.js and src/app.js) that draws from
// the live answer of /api/mf/sip-pulse (backend/finlit/sip_pulse.py) instead of the pack's sample figures. Plain SVG, no chart library, the pack's
// own drawing code. Everything is scoped: classes start with spl-, ids with spl-, listeners sit on the page's root (or are removed on unmount), and
// the colours are read from the page's CSS tokens so the charts follow the site's light and dark themes.
//
// Real data only. AMFI's monthly data file has no SIP figures (SIP inflow, SIPs started and stopped, SIP accounts, SIP assets: AMFI publishes them
// only in its press note), so where the pack shows them the page shows the reason (flows.sip.why) and draws the same story from what AMFI's file does
// hold: equity fund net inflow (SIP and lump-sum money together), folios and assets. Every other blank says why too. Describe, never advise.

import { afterScroll, placeTourCard, tourFits, tourGone, tourScrollY, TourSpot } from "../lib/pageTour";

import { touchWords } from "../lib/touchWords";

const MINUS = "−";
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
// task #660 K (SW-n5, 33-2): a negative figure is written with the minus sign "−", never the hyphen toLocaleString gives; no sign when it shows as 0
const inr = (n, d = 0) => { const v = Number(n), s = Math.abs(v).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }); return v < 0 && /[1-9]/.test(s) ? MINUS + s : s; };
const nm = (n) => n == null;
const cr = (n, d = 0) => (n < 0 ? MINUS : "") + "₹" + inr(Math.abs(n), d) + " Cr";
const sg = (n, d = 0, u = "") => (n > 0 ? "+" : n < 0 ? MINUS : "") + inr(Math.abs(n), d) + u;
const pc = (n, d = 1) => sg(n, d, "%");
const tickPct = (t) => (t < 0 ? MINUS : "") + Math.abs(t) + "%";   // task #660 K: an axis step keeps its own decimals (2.5) and takes the minus sign
const kcr = (n) => (n < 0 ? MINUS : "") + "₹" + (Math.abs(n) >= 1000 ? (Math.abs(n) / 1000).toFixed(1) + "k" : Math.round(Math.abs(n))) + " Cr";
const lcr = (n, d = 2) => (n < 0 ? MINUS : "") + "₹" + inr(Math.abs(n), d) + " L Cr";   // task #660 L (SW-15): the site's lakh-crore form (lib/format cr)
const sum = (a) => a.reduce((x, y) => x + y, 0);
const NA = "—";   // task #624 MF-36: the site's one mark for a missing figure (was the letters n/a)
const SHAPE = ["circle", "square", "triangle"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const monthOf = (iso) => MONTHS[Number(String(iso).slice(5, 7)) - 1] + " " + String(iso).slice(0, 4);
const dayOf = (iso) => { const d = new Date(String(iso).slice(0, 10) + "T00:00:00"); return isNaN(d) ? String(iso) : d.getDate() + " " + MONTHS[d.getMonth()].slice(0, 3) + " " + d.getFullYear(); };
const addMonths = (iso, k) => { const y = Number(iso.slice(0, 4)), m = Number(iso.slice(5, 7)) - 1 + k; const yy = y + Math.floor(m / 12), mm = ((m % 12) + 12) % 12; return yy + "-" + String(mm + 1).padStart(2, "0"); };

function niceTicks(lo, hi, n = 4) {
  const span = hi - lo || 1, raw = span / n, p = Math.pow(10, Math.floor(Math.log10(raw))), st = [1, 2, 2.5, 5, 10].map((m) => m * p).find((s) => s >= raw);
  const a = Math.floor(lo / st) * st, b = Math.ceil(hi / st) * st, t = [];
  for (let v = a; v <= b + st / 2; v += st) t.push(+v.toFixed(6));
  return t;
}
function mixc(a, b, t) {
  const p = (h) => { h = h.trim(); if (h.length === 4) h = "#" + h[1] + h[1] + h[2] + h[2] + h[3] + h[3]; return [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)); };
  const A = p(a), B = p(b);
  return "#" + A.map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, "0")).join("");
}
function roundTop(x, y, w, h, r) { r = Math.min(r, w / 2, h); return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`; }
function mark(shape, x, y, r, fill, extra = "") {
  if (shape === "square") return `<rect x="${x - r}" y="${y - r}" width="${2 * r}" height="${2 * r}" rx="1.5" fill="${fill}" ${extra}/>`;
  if (shape === "triangle") return `<path d="M${x},${y - r * 1.2}L${x + r * 1.1},${y + r * 0.8}L${x - r * 1.1},${y + r * 0.8}Z" fill="${fill}" ${extra}/>`;
  return `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${extra}/>`;
}

/** The plain-words notes behind every i button (the pack's glossary, re-worded where the page shows AMFI's flows in place of SIP figures). */
export const NOTES = {
  sip: ["SIP figures", ""],
  eqnet: ["Equity fund net inflow", "Money put into open-ended equity funds minus money taken out, in the month. It includes SIP instalments and lump sums together: AMFI's data file does not split them."],
  yoy: ["Change on a year ago", "This month's equity fund net inflow against the same month a year earlier."],
  run: ["Yearly run-rate", "This month's equity fund net inflow times 12: what a year looks like if every month matched this one. Not a forecast."],
  mom: ["3-month momentum", "Equity fund net inflow over the last three months against the three months before them."],
  eqaum: ["Equity fund assets", "Month-end market value of all money in equity funds. It moves with the market as well as with new money."],
  eqsh: ["Equity share of industry assets", "Equity fund assets divided by the assets of the whole mutual fund industry at month end."],
  fol: ["Folios", "Investor accounts across all mutual funds at month end. One investor can have many folios, one per fund house or scheme."],
  eqfol: ["Equity fund folios", "Investor accounts in equity funds at month end."],
  fol6: ["Six-month folio growth", "Change in folios across all funds over the last six months."],
  avg: ["Average per folio", "Industry assets divided by folios at month end. Our calculation. A few very large accounts pull it up."],
  eqfolsh: ["Equity share of folios", "Equity fund folios as a share of all folios."],
  net: ["Net inflow", "Money put in minus money taken out of a category in the month. A negative number means more was taken out than put in."],
  rot: ["Rotation index", "Out of every ₹100 that went into equity funds last month, how much switched category this month. We add the absolute changes across the 13 equity categories, halve the total and divide by last month's equity inflow. Our calculation."],
  brd: ["Breadth", "How many of the 13 equity categories received more net money than the month before."],
  top3: ["Top-3 share", "Share of equity net inflow that went to the three categories that took in the most. In a month when a category lost money, the amount is shown in rupees instead."],
  big: ["Big-company share", "Large Cap plus Large & Mid Cap net inflow, as a share of all equity net inflow. In a month when a category lost money, it is shown in rupees instead."],
  sh100: ["Share of every ₹100 of equity buying", "Each category's net inflow as a share of the money that went into the equity categories with a net inflow that month. Categories where more was taken out than put in have no share; the note under the chart names them and their total."],
  smid: ["Small + mid share", "Small Cap plus Mid Cap net inflow, as a share of all equity net inflow. In a month when a category lost money, it is shown in rupees instead."],
  secsh: ["Sector and theme share", "Sectoral plus thematic fund net inflow, as a share of all equity net inflow. In a month when a category lost money, it is shown in rupees instead."],
  idx: ["Equity index fund inflow", "Net money into index funds that copy an equity index (ETFs not included)."],
  gain: ["Largest rise", "The equity category whose net inflow grew the most from last month, in rupees."],
  ind: ["Industry assets", "All money managed by Indian mutual funds at month end."],
  indnet: ["Industry net inflow", "Net money into all mutual funds in the month: equity, debt, hybrid, index funds, ETFs and the rest."],
  cash: ["Cash-parking share", "Liquid plus overnight fund inflow, as a share of the whole industry's net inflow. These funds park company cash for days or weeks."],
  etf: ["ETF inflow", "Net money into exchange-traded funds, mostly bought by institutions and through brokers."],
  hyb: ["Hybrid fund net inflow", "Net money into open-ended hybrid funds: funds that invest in both equity and debt."],
  sect: ["Sector groups", "FinLit groups every active sectoral and thematic fund, and the equity index funds that follow a sector, by what its name says it invests in. AMFI itself reports only two buckets: sectoral and thematic."],
  ssize: ["Sector size", "Fund size from AMFI's month-end assets of each fund (its Daily AUM on the month's last working day), added up for the group. A fund with no month-end figure yet uses AMFI's quarterly average; the note under the table says how many."],
  sret: ["Sector return", "Each fund's return weighted by its size, so big funds count more. 1-year is the plain change; 3- and 5-year are yearly averages. Direct plans."],
  ssip: ["SIP return, 3 years", "The yearly return someone would have earned by putting the same amount in every month for 3 years. Size-weighted across the group."],
  sfall: ["Largest fall", "The deepest drop from a peak to a later low over the last 3 years, using month-end NAVs. Size-weighted."],
  rpf: ["Return per 1% of fall", "3-year yearly return divided by the largest fall. Higher means the group paid more return for each 1% of fall. Our calculation."],
  scost: ["Typical cost", "Median expense ratio of the group's Direct plans: the yearly fee taken from the fund."],
  spas: ["Index-fund share", "Share of the group's money in index funds, which copy an index instead of picking stocks."],
  snew: ["New funds", "Funds in this group launched in each year. A rush of launches shows where fund houses see demand; it is not a sign of future returns."],
  sdisp: ["Spread between sectors", "The highest sector 1-year return minus the lowest. A wide spread means a sector bet was a big bet either way."],
  rec: ["Rise needed to undo a fall", "After a fall of X%, a fund must rise by 1 ÷ (1 − X) − 1 to get back to its peak. A 50% fall needs a 100% rise."],
  one: ["Money in the largest fund", "Share of the sector group's money held by its single biggest fund."],
};

/**
 * Draws SIP Pulse into `host` from the /api/mf/sip-pulse answer.
 * opts.navigate(path): open a site page in the app (no reload); opts.tour: start the guided tour once for a first visit (default true).
 * Returns { destroy, startTour }.
 */
export function mountSipPulse(host, data, opts = {}) {
  const win = host.ownerDocument.defaultView, doc = host.ownerDocument;
  const RM = !!win.matchMedia && win.matchMedia("(prefers-reduced-motion: reduce)").matches;
  host.classList.add("spl");
  const root = doc.createElement("div"); root.className = "spl-root";
  const pop = doc.createElement("div"); pop.className = "spl-pop"; pop.hidden = true; pop.setAttribute("role", "dialog");
  const gtip = doc.createElement("div"); gtip.className = "spl-gtip"; gtip.setAttribute("role", "tooltip");
  host.replaceChildren(root, pop, gtip);
  const spot = new TourSpot(host, "spl-tspot");
  const $ = (s) => root.querySelector(s), $$ = (s, r = root) => [...r.querySelectorAll(s)];
  const cleanups = [];
  const on = (t, ev, fn, o) => { t.addEventListener(ev, fn, o); cleanups.push(() => t.removeEventListener(ev, fn, o)); };
  const timers = new Set();
  const later = (fn, ms) => { const id = win.setTimeout(() => { timers.delete(id); fn(); }, ms); timers.add(id); return id; };

  // ------------------------------------------------------------------------------------------ colours (the page's tokens)
  let C = {};
  const readColours = () => {
    const cs = win.getComputedStyle(host), v = (k) => cs.getPropertyValue("--spl-" + k).trim();
    C = { pos: v("pos"), posL: v("post"), neg: v("neg"), negL: v("negt"), weak: v("weak"), weakL: v("weakt"), warn: v("warnf"), mint: v("mint"), t1: v("t1"), t2: v("t2"), t3: v("t3"),
      grid: v("grid"), bd: v("bd"), card: v("card"), tint: v("tint"), s: [v("s0"), v("s1"), v("s2")], tmNeg: v("tm-neg"), tmNeu: v("tm-neu"), tmPos: v("tm-pos"), tmEmpty: v("tm-empty"),
      heatGood: v("heat-good"), heatBad: v("heat-bad") };
  };
  const svgMark = (i, size = 12) => `<svg class="spl-fdot" width="${size}" height="${size}" viewBox="0 0 12 12" aria-hidden="true">${mark(SHAPE[i], 6, 6, 4.2, C.s[i])}</svg>`;

  // ------------------------------------------------------------------------------------------ the data
  const F = data && data.flows && data.flows.status === "ok" ? data.flows : null;
  const SX = data && data.sectors && data.sectors.status === "ok" ? data.sectors : null;
  const SECT = SX ? SX.groups : [];
  const M = F ? F.metrics : {};
  const byId = F ? Object.fromEntries(F.cats.map((c) => [c.id, c])) : {};
  const n = F ? F.labels.length : 0, I = n - 1, P = n - 2;
  const EQ = F ? F.cats.filter((c) => c.g === "eq") : [];
  const mo = F ? F.short[I] : "", pmo = F && P >= 0 ? F.short[P] : "";
  const moFull = F ? F.monthName.split(" ")[0] : "", pmoFull = F && F.prevName ? F.prevName.split(" ")[0] : "";
  const fundsAsOf = SX ? `fund returns to ${dayOf(SX.retDate)}; fund size ${SX.aumLabel || "latest quarter"}` : "";
  const notes = { ...NOTES, sip: ["SIP figures", F ? F.sip.why : "AMFI's SIP figures are not in the data file FinLit loads."] };
  const ib = (k) => `<button type="button" class="spl-ib" data-g="${k}" aria-label="What is ${esc(notes[k][0])}?" aria-expanded="false">i</button>`;
  const best = SX ? SECT.find((s) => s.s === SX.totals.best) : null, worst = SX ? SECT.find((s) => s.s === SX.totals.worst) : null;

  // ------------------------------------------------------------------------------------------ state
  // task #660 (F3): on a phone sections 2 to 5 are one line each with their main figure; the ones opened stay open. A link to a section opens it.
  const isPhone = () => !!win.matchMedia && win.matchMedia("(max-width: 720px)").matches;
  const tourOpened = new Set();   // sections only the tour opened
  const opened = new Set(win.location && win.location.hash ? [win.location.hash.slice(1)] : []);
  const S = { tm: "r1", pick: best ? best.s : SECT[0] ? SECT[0].s : "", sort: "aum", dir: -1 };
  let popPinned = null, tourOn = false, tourI = 0, tourSteps = [], io = null, lastW = 0, tourMoving = false, tourEl = null, tourRaf = 0, stopWait = null;

  // ------------------------------------------------------------------------------------------ hover tip (data-tip) and the i popover
  const hlOff = () => $$(".spl-hl").forEach((x) => x.classList.remove("spl-hl"));
  on(root, "pointerover", (e) => {
    const t = e.target.closest("[data-tip]");
    if (t) { gtip.innerHTML = t.dataset.tip; gtip.classList.add("spl-on"); hlOff(); if (t.dataset.k) $$(`[data-k="${t.dataset.k}"]`).forEach((x) => x.classList.add("spl-hl")); }
    const g = e.target.closest(".spl-tm");
    if (g) { win.clearTimeout(hovT); hovT = win.setTimeout(() => showSector(g.dataset.v), 60); }
  });
  let hovT = 0;
  on(root, "pointermove", (e) => {
    if (!gtip.classList.contains("spl-on")) return;
    const w = gtip.offsetWidth, h = gtip.offsetHeight; let x = e.clientX + 16, y = e.clientY + 16;
    if (x + w > win.innerWidth - 8) x = e.clientX - w - 16;
    if (y + h > win.innerHeight - 8) y = e.clientY - h - 16;
    gtip.style.transform = `translate(${Math.max(8, x)}px,${Math.max(8, y)}px)`;
  });
  on(root, "pointerout", (e) => { const t = e.target.closest("[data-tip]"); if (t && !t.contains(e.relatedTarget)) { gtip.classList.remove("spl-on"); hlOff(); } });
  on(win, "scroll", () => { gtip.classList.remove("spl-on"); if (popPinned && !tourOn) hidePop(); if (tourOn && !tourMoving) tourFollow(); }, { passive: true });
  on(win, "resize", () => { if (tourOn && !tourMoving) tourFollow(); }, { passive: true });

  function showPop(anchor, html, { pin = false } = {}) {
    pop.innerHTML = html; pop.hidden = false; pop.classList.remove("spl-tour", "spl-popin");
    const r = anchor.getBoundingClientRect(), w = Math.min(300, win.innerWidth - 24); pop.style.width = w + "px";
    const x = Math.min(Math.max(12, r.left + r.width / 2 - w / 2), win.innerWidth - w - 12); const h = pop.offsetHeight; let y = r.bottom + 10, up = false;
    if (y + h > win.innerHeight - 12 && r.top - h - 10 > 12) { y = r.top - h - 10; up = true; }
    pop.classList.toggle("spl-popup", up); pop.style.left = x + "px"; pop.style.top = y + "px";
    pop.style.setProperty("--ax", Math.min(w - 16, Math.max(16, r.left + r.width / 2 - x)) + "px");
    if (pin) popPinned = anchor;
  }
  function hidePop() { pop.hidden = true; $$(".spl-ib[aria-expanded=true]").forEach((b) => b.setAttribute("aria-expanded", "false")); popPinned = null; }
  const gHtml = (k) => `<div class="spl-ph"><b>${esc(notes[k][0])}</b><button type="button" class="spl-px" aria-label="Close">×</button></div><div>${esc(notes[k][1])}</div>`;
  on(root, "mouseover", (e) => { const b = e.target.closest(".spl-ib"); if (b && !popPinned && !tourOn) showPop(b, gHtml(b.dataset.g)); });
  on(root, "mouseout", (e) => { const b = e.target.closest(".spl-ib"); if (b && !popPinned && !tourOn && !b.contains(e.relatedTarget)) hidePop(); });
  on(doc, "click", (e) => {
    if (!host.isConnected) return;
    const b = e.target.closest && e.target.closest(".spl-ib");
    if (b && root.contains(b)) { e.stopPropagation(); if (popPinned === b) { hidePop(); return; } hidePop(); showPop(b, gHtml(b.dataset.g), { pin: true }); b.setAttribute("aria-expanded", "true"); return; }
    if (e.target.closest && e.target.closest(".spl-px")) { if (tourOn) endTour(); else hidePop(); return; }
    const tb = e.target.closest && e.target.closest("[data-tour]");
    if (tb && pop.contains(tb)) {
      const a = tb.dataset.tour;
      if (a === "skip") endTour(); else if (a === "back") { tourI--; tourStep(); } else if (tourI < tourSteps.length - 1) { tourI++; tourStep(); } else endTour();
      return;
    }
    if (popPinned && !pop.contains(e.target)) hidePop();
  });
  on(doc, "keydown", (e) => {
    if (e.key === "Escape" && (tourOn || !pop.hidden)) { if (tourOn) endTour(); else hidePop(); return; }
    const tr = e.target.closest && e.target.closest('[data-act="spick"]');
    if (tr && root.contains(tr) && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); tr.dispatchEvent(new win.MouseEvent("click", { bubbles: true })); }
  });

  // ------------------------------------------------------------------------------------------ count-up numbers
  function countUp() {
    $$("[data-count]").forEach((el) => {
      const to = +el.dataset.count, d = +(el.dataset.dec || 0), pre = el.dataset.pre || "", suf = el.dataset.suf || "", neg = to < 0;
      const fmt = (v) => (neg ? MINUS : "") + pre + inr(Math.abs(v), d) + suf;
      if (RM || !win.requestAnimationFrame) { el.textContent = fmt(to); return; }
      const t0 = win.performance.now(), dur = 900;
      const step = (t) => { if (!el.isConnected) return; const k = Math.min(1, (t - t0) / dur), v = to * (1 - Math.pow(1 - k, 3)); el.textContent = fmt(v); if (k < 1) win.requestAnimationFrame(step); };
      win.requestAnimationFrame(step);
    });
  }

  // ------------------------------------------------------------------------------------------ charts (the pack's)
  const W = (el) => Math.max(280, Math.floor(el.clientWidth || 0));
  const every = (count, iw, min = 34) => (iw / count < min ? 2 : 1);
  // task #656: chart margins are sized to the labels they hold, so no label runs past the card. Text is measured with the page's own font (a canvas
  // measure); where there is no canvas (tests) a wide per-letter estimate stands in. +8% keeps a little room for font hinting.
  let cv = null, font = null;
  const textW = (t, weight = 400) => {
    t = String(t);
    try {
      if (!/jsdom/i.test(navigator.userAgent || "")) {
        if (!font) {   // the font a chart label really gets: a throw-away <text> inside a chart, read once
          const host = root.querySelector(".spl-chart") || root, sv = doc.createElementNS("http://www.w3.org/2000/svg", "svg"), tx = doc.createElementNS("http://www.w3.org/2000/svg", "text");
          sv.appendChild(tx); host.appendChild(sv); const cs = getComputedStyle(tx); const px = parseFloat(cs.fontSize);
          font = { fam: cs.fontFamily || "Inter, system-ui, sans-serif", px: px >= 9 ? px : 12 }; sv.remove();
        }
        cv = cv || doc.createElement("canvas"); const g = cv.getContext("2d");
        if (g) { g.font = `${weight} ${font.px}px ${font.fam}`; const w = g.measureText(t).width; if (w > 0) return Math.ceil(w * 1.08); }
      }
    } catch { /* estimate below */ }
    return Math.ceil(t.length * (font ? font.px : 12) * (weight > 500 ? 0.66 : 0.62));
  };
  const fitText = (t, max, weight) => { t = String(t); if (textW(t, weight) <= max) return t; while (t.length > 1 && textW(t + "…", weight) > max) t = t.slice(0, -1); return t.trimEnd() + "…"; };
  // end labels never overlap: each is pushed at least `gap` below the one above, then the stack is pulled back up if it ran past the bottom
  const spreadY = (ys, gap, lo, hi) => {
    const o = ys.map((y, i) => ({ i, y })).sort((p, q) => p.y - q.y), out = [];
    for (let i = 0; i < o.length; i++) { o[i].y = Math.max(o[i].y, lo); if (i && o[i].y - o[i - 1].y < gap) o[i].y = o[i - 1].y + gap; }
    for (let i = o.length - 1; i >= 0; i--) { if (o[i].y > hi) o[i].y = hi; if (i < o.length - 1 && o[i + 1].y - o[i].y < gap) o[i].y = o[i + 1].y - gap; }
    o.forEach((e) => (out[e.i] = e.y)); return out;
  };
  const axisL = (ticks, fmt) => Math.max(52, Math.max(...ticks.map((t) => textW(fmt(t)))) + 14);
  function axisY(ticks, y, x0, x1, fmt) {
    return ticks.map((t) => `<line x1="${x0}" x2="${x1}" y1="${y(t)}" y2="${y(t)}" stroke="${t === 0 ? C.bd : C.grid}" ${t === 0 ? "" : 'stroke-dasharray="2 4"'}/><text x="${x0 - 8}" y="${y(t) + 4}" text-anchor="end">${fmt(t)}</text>`).join("");
  }
  function barChart(el, { labels, vals, h = 220, fmt = kcr, tip, ref, color = C.mint, hiLast = true }) {
    const vv = vals.map((v) => v ?? 0);
    const tk = niceTicks(Math.min(0, ...vv), Math.max(...vv, ref || 0)); const y0 = tk[0], y1 = tk[tk.length - 1];
    const w = W(el), m = { l: axisL(tk, fmt), r: 12, t: 16, b: 26 }, iw = w - m.l - m.r, ih = h - m.t - m.b;
    const y = (v) => m.t + ih - ((v - y0) / (y1 - y0)) * ih, slot = iw / labels.length, bw = Math.min(34, slot * 0.6), x = (i) => m.l + slot * (i + 0.5), ev = every(labels.length, iw);
    let s = `<svg width="${w}" height="${h}" role="img" aria-label="${esc(el.dataset.label || "Bar chart")}">` + axisY(tk, y, m.l, w - m.r, fmt);
    if (ref != null) s += `<line x1="${m.l}" x2="${w - m.r}" y1="${y(ref)}" y2="${y(ref)}" stroke="${C.warn}" stroke-dasharray="5 4"/>`;
    vals.forEach((v, i) => {
      const last = hiLast && i === vals.length - 1;
      if (v != null) {
        const top = y(Math.max(v, 0)), bh = Math.max(2, Math.abs(y(v) - y(0)));
        const path = v >= 0 ? roundTop(x(i) - bw / 2, top, bw, bh, 4) : `M${x(i) - bw / 2},${y(0)}h${bw}v${bh}h${-bw}Z`;
        s += `<g class="spl-bar" style="--d:${i * 45}ms" data-tip="${esc(tip(i))}"><rect x="${x(i) - slot / 2}" y="${m.t}" width="${slot}" height="${ih}" fill="transparent"/><path d="${path}" fill="${v < 0 ? C.weak : color}" opacity="${last ? 1 : 0.78}"/></g>`;
      } else s += `<g data-tip="${esc(tip(i))}"><rect x="${x(i) - slot / 2}" y="${m.t}" width="${slot}" height="${ih}" fill="transparent"/><text x="${x(i)}" y="${y(0) - 6}" text-anchor="middle">${NA}</text></g>`;
      if (i % ev === (labels.length - 1) % ev) s += `<text x="${x(i)}" y="${h - 8}" text-anchor="middle">${labels[i]}</text>`;
    });
    el.innerHTML = s + "</svg>";
  }
  function lineChart(el, { labels, long, series, h = 220, fmt = kcr, tipFmt, lo, hi }) {
    const all = series.flatMap((s) => s.v).filter((v) => v != null);
    const tk = niceTicks(lo != null ? lo : Math.min(...all), hi != null ? hi : Math.max(...all)); const y0 = tk[0], y1 = tk[tk.length - 1];
    const endW = Math.max(...series.map((se) => textW(se.short != null ? se.short : se.n, 600)));
    const w = W(el), m = { l: axisL(tk, fmt), r: Math.max(84, endW + 16), t: 16, b: 26 }, iw = w - m.l - m.r, ih = h - m.t - m.b;
    const y = (v) => m.t + ih - ((v - y0) / (y1 - y0)) * ih, x = (i) => m.l + (labels.length === 1 ? iw / 2 : (iw * i) / (labels.length - 1)), ev = every(labels.length, iw, 30);
    let s = `<svg width="${w}" height="${h}" role="img" aria-label="${esc(el.dataset.label || "Line chart")}">` + axisY(tk, y, m.l, w - m.r, fmt);
    labels.forEach((l, i) => { if (i % ev === (labels.length - 1) % ev) s += `<text x="${x(i)}" y="${h - 8}" text-anchor="middle">${l}</text>`; });
    const lastOf = (se) => { for (let i = se.v.length - 1; i >= 0; i--) if (se.v[i] != null) return i; return -1; };
    const endY = spreadY(series.map((se) => y(se.v[lastOf(se)] ?? 0)), 18, m.t, h - m.b);
    series.forEach((se, k) => {
      let d = "", pen = false; se.v.forEach((v, i) => { if (v == null) { pen = false; return; } d += `${pen ? "L" : "M"}${x(i)},${y(v)}`; pen = true; });
      const col = se.c || C.s[k];
      s += `<path class="spl-ln" d="${d}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round" pathLength="1"/>`;
      se.v.forEach((v, i) => { if (v != null) s += mark(se.shape || SHAPE[k], x(i), y(v), labels.length > 8 ? 3 : 4, col, `stroke="${C.card}" stroke-width="2" class="spl-pt"`); });
      const ey = endY[k]; s += `<text class="spl-end" x="${w - m.r + 8}" y="${ey + 4}">${esc(se.short != null ? se.short : se.n)}</text>`;
    });
    labels.forEach((l, i) => {
      const x0 = i ? (x(i - 1) + x(i)) / 2 : m.l, x1 = i < labels.length - 1 ? (x(i) + x(i + 1)) / 2 : w - m.r;
      const tip = `<b>${esc((long || labels)[i])}</b>` + series.map((se, k) => `<div class="spl-trow">${svgMark(k)}<span>${esc(se.n)}</span><b>${se.v[i] == null ? NA : tipFmt ? tipFmt(se.v[i], k, i) : fmt(se.v[i])}</b></div>`).join("");
      s += `<g class="spl-col" data-tip="${esc(tip)}"><rect x="${x0}" y="${m.t}" width="${Math.max(0, x1 - x0)}" height="${ih}" fill="transparent"/><line x1="${x(i)}" x2="${x(i)}" y1="${m.t}" y2="${m.t + ih}" stroke="${C.t3}" stroke-dasharray="3 3"/></g>`;
    });
    el.innerHTML = s + "</svg>";
  }
  function catTip(c) {
    const d = c.o - c.s;
    return `<b>${esc(c.n)}</b><div class="spl-trow"><span>${esc(pmoFull)}</span><b>${cr(c.s)}</b></div><div class="spl-trow"><span>${esc(moFull)}</span><b>${cr(c.o)}</b></div><div class="spl-trow"><span>Change</span><b class="${d < 0 ? "spl-down" : "spl-up"}">${d < 0 ? MINUS : "+"}${cr(Math.abs(d))}${c.s > 0 ? ` (${pc((d / c.s) * 100)})` : ""}</b></div><div class="spl-tnote">${esc(c.t)}</div>`;
  }
  function dumbbell(el, cats, { rowH = 30 } = {}) {
    const w = W(el), lw = Math.min(150, w * 0.34), m = { l: lw, r: 64, t: 22, b: 22 }, iw = w - m.l - m.r, h = m.t + m.b + cats.length * rowH;
    const all = cats.flatMap((c) => [c.s, c.o]); const tk = niceTicks(Math.min(0, ...all), Math.max(...all), iw < 420 ? 2 : 4); const x0 = tk[0], x1 = tk[tk.length - 1], x = (v) => m.l + ((v - x0) / (x1 - x0)) * iw;
    let s = `<svg width="${w}" height="${h}" role="img" aria-label="Net inflow by category, ${esc(pmoFull)} against ${esc(moFull)}">`;
    tk.forEach((t) => (s += `<line x1="${x(t)}" x2="${x(t)}" y1="${m.t - 6}" y2="${h - m.b}" stroke="${t === 0 ? C.bd : C.grid}" ${t ? 'stroke-dasharray="2 4"' : ""}/><text x="${x(t)}" y="${h - 6}" text-anchor="middle">${kcr(t).replace(" Cr", "")}</text>`));
    s += `<g transform="translate(${m.l},10)"><circle cx="0" cy="0" r="4" fill="none" stroke="${C.t2}" stroke-width="2"/><text x="8" y="4">${esc(pmoFull)}</text><circle cx="${pmoFull.length * 6.6 + 24}" cy="0" r="5" fill="${C.mint}"/><text x="${pmoFull.length * 6.6 + 33}" y="4">${esc(moFull)}</text></g>`;
    cats.forEach((c, i) => {
      const yy = m.t + i * rowH + rowH / 2, d = c.o - c.s, col = d >= 0 ? C.pos : C.weak;
      s += `<g class="spl-db" data-k="${c.id}" data-tip="${esc(catTip(c))}" style="--d:${i * 30}ms"><rect x="0" y="${yy - rowH / 2}" width="${w}" height="${rowH}" fill="transparent" class="spl-rowbg"/>
  <text x="${m.l - 10}" y="${yy + 4}" text-anchor="end" class="spl-lab">${esc(c.n)}</text>
  <line class="spl-dl" x1="${x(c.s)}" x2="${x(c.o)}" y1="${yy}" y2="${yy}" stroke="${col}" stroke-width="3" stroke-linecap="round" pathLength="1"/>
  <circle cx="${x(c.s)}" cy="${yy}" r="4" fill="${C.card}" stroke="${C.t2}" stroke-width="2"/><circle class="spl-dot" cx="${x(c.o)}" cy="${yy}" r="5.5" fill="${col}" stroke="${C.card}" stroke-width="2"/>
  <text x="${w - m.r + 8}" y="${yy + 4}" class="spl-w6" style="fill:${d >= 0 ? C.posL : C.weakL}">${d >= 0 ? "+" : MINUS}${inr(Math.abs(d))}</text></g>`;
    });
    el.innerHTML = s + "</svg>";
  }
  function slope(el, rows, { h = 320 } = {}) {
    // task #656: the labels are measured and the margins sized to them, so every label stays inside the card. When the names do not fit on both
    // sides (a phone), the left side shows the shares only and the right side carries the names, shortened with … if still too long (the full
    // name is in the tooltip).
    const w = W(el), pct = (v) => inr(v, 1) + "%", hd = [textW(pmoFull, 600), textW(moFull, 600)];
    const lw = (r) => textW(`${r.n} ${pct(r.a)}`), rw = (r) => textW(`${pct(r.b)} ${r.n}`), MIN = 70;
    const full = Math.max(...rows.map(lw)) + Math.max(...rows.map(rw)) + 40 + MIN <= w;
    const ml = full ? Math.max(...rows.map(lw)) + 20 : Math.max(Math.max(...rows.map((r) => textW(pct(r.a)))) + 20, hd[0] / 2 + 4);
    const mr = full ? Math.max(...rows.map(rw)) + 20 : Math.min(Math.max(...rows.map(rw)) + 20, w - ml - MIN);
    const m = { l: ml, r: mr, t: 28, b: 16 }, ih = h - m.t - m.b; const mx = Math.max(...rows.flatMap((r) => [r.a, r.b]), 1), mn = Math.min(0, ...rows.flatMap((r) => [r.a, r.b]));
    const y = (v) => m.t + ih - ((v - mn) / (mx - mn)) * ih;
    const xa = m.l, xb = w - m.r, ha = Math.max(xa, hd[0] / 2 + 2), hb = Math.min(xb, w - hd[1] / 2 - 2);
    let s = `<svg width="${w}" height="${h}" role="img" aria-label="Share of equity inflow, ${esc(pmoFull)} to ${esc(moFull)}"><text x="${ha}" y="14" text-anchor="middle" class="spl-end">${esc(pmoFull)}</text><text x="${hb}" y="14" text-anchor="middle" class="spl-end">${esc(moFull)}</text>`;
    s += `<line x1="${xa}" x2="${xa}" y1="${m.t - 6}" y2="${h - m.b}" stroke="${C.bd}"/><line x1="${xb}" x2="${xb}" y1="${m.t - 6}" y2="${h - m.b}" stroke="${C.bd}"/>`;
    const la = spreadY(rows.map((r) => y(r.a)), 16, m.t, h - 4), lb = spreadY(rows.map((r) => y(r.b)), 16, m.t, h - 4);
    rows.forEach((r, i) => {
      const up = r.b >= r.a, col = up ? C.pos : C.weak, rn = full ? r.n : fitText(r.n, m.r - 10 - textW(pct(r.b) + " "));
      const tip = `<b>${esc(r.n)}</b><div class="spl-trow"><span>Share in ${esc(pmo)}</span><b>${inr(r.a, 1)}%</b></div><div class="spl-trow"><span>Share in ${esc(mo)}</span><b>${inr(r.b, 1)}%</b></div><div class="spl-trow"><span>Change</span><b class="${up ? "spl-up" : "spl-down"}">${sg(r.b - r.a, 1)} pts</b></div>`;
      s += `<g class="spl-sl" data-k="${r.id}" data-tip="${esc(tip)}"><line x1="${xa}" y1="${y(r.a)}" x2="${xb}" y2="${y(r.b)}" stroke="${col}" stroke-width="${up ? 2.5 : 2}" pathLength="1" class="spl-sll"/><line x1="${xa}" y1="${y(r.a)}" x2="${xb}" y2="${y(r.b)}" stroke="transparent" stroke-width="14"/>
  <circle cx="${xa}" cy="${y(r.a)}" r="4" fill="${col}"/><circle cx="${xb}" cy="${y(r.b)}" r="4" fill="${col}"/>
  <text x="${xa - 10}" y="${la[i] + 4}" text-anchor="end">${full ? esc(r.n) + " " : ""}<tspan class="spl-sv">${pct(r.a)}</tspan></text><text x="${xb + 10}" y="${lb[i] + 4}"><tspan class="spl-sv" style="fill:${up ? C.posL : C.weakL}">${pct(r.b)}</tspan> ${esc(rn)}</text></g>`;
    });
    el.innerHTML = s + "</svg>";
  }

  // ------------------------------------------------------------------------------------------ the overview tiles (real AMFI figures)
  const spark = (v, col = C.mint) => {
    const vs = v.filter((x) => x != null); if (vs.length < 2) return "";
    const w = 72, h = 24, mn = Math.min(...vs), mx = Math.max(...vs), y = (x) => h - 3 - ((x - mn) / (mx - mn || 1)) * (h - 6), xs = (i) => 2 + (i * (w - 4)) / (v.length - 1);
    let d = "", pen = false; v.forEach((x, i) => { if (x == null) { pen = false; return; } d += `${pen ? "L" : "M"}${xs(i)},${y(x)}`; pen = true; });
    const li = v.length - 1;
    return `<svg class="spl-spk" width="${w}" height="${h}" aria-hidden="true"><path d="${d}" fill="none" stroke="${col}" stroke-width="1.5" stroke-linejoin="round"/>${v[li] != null ? `<circle cx="${xs(li)}" cy="${y(v[li])}" r="2.5" fill="${col}"/>` : ""}</svg>`;
  };
  const dir = (d, inv) => { const t = Math.abs(d) < 0.5 ? "steady" : d > 0 ? "up" : "down"; const good = t === "steady" ? "" : (t === "up") !== !!inv ? "spl-g" : "spl-b"; return `<span class="spl-dir spl-d${t} ${good}">${t === "up" ? "Rising" : t === "down" ? "Falling" : "Steady"}</span>`; };
  const chg = (v, txt) => (v == null ? "" : `<span class="${v < 0 ? "spl-down" : "spl-up"}">${txt}</span>`);
  const tail = (k) => (F ? F[k].slice(-7) : []);
  const crore = (v) => (v == null ? NA : inr(v / 1e7, 2) + " Cr");
  const lakhs = (v) => (v == null ? NA : sg(v / 1e5, 2) + " lakh");
  const name = (id) => (byId[id] ? byId[id].n : id);
  const monthEnd = F ? `${M.days} ${mo}` : "";
  const prevOf = (id) => (P >= 0 && byId[id] ? byId[id].v[P] : null), curOf = (id) => (byId[id] ? byId[id].v[I] : null);
  // Task #660 (O3): in a month when an equity category lost money, a share of the net inflow is not a share of anything (Nov 2026: Top-3 175.8%,
  // Big-company −32.6%), so those tiles show rupees. A change in share is said only when both months have real shares.
  const lost = (k) => EQ.some((c) => c.v[k] != null && c.v[k] < 0);
  const inRs = F ? lost(I) : false, shares2 = F && P >= 0 && !inRs && !lost(P);
  const groupNet = (ids, k) => (k < 0 || ids.some((id) => !byId[id] || byId[id].v[k] == null) ? null : sum(ids.map((id) => byId[id].v[k])));
  const top3Net = F ? sum(EQ.map((c) => c.v[I]).filter((v) => v != null && v > 0).sort((a, b) => b - a).slice(0, 3)) : null;
  /** One "where the money went" tile: the group's share of the net inflow, or its net inflow in rupees. */
  const shareTile = (l, ids, now, was, g, whyNoPrev) => {
    const rs = groupNet(ids, I), rsWas = groupNet(ids, P), d = rs != null && rsWas != null ? rs - rsWas : null;
    if (inRs) return { l: `${l}, net`, v: rs == null ? NA : cr(rs), s: d == null ? whyNoPrev : `${chg(d, "from " + cr(rsWas))} in ${esc(pmoFull)}`, g, d };
    return { l: `${l} share`, v: nm(now) ? NA : inr(now, 1) + "%", s: was == null ? whyNoPrev : !shares2 ? "" : `${chg(now - was, "from " + inr(was, 1) + "%")} in ${esc(pmoFull)}`, g, d: shares2 && now != null && was != null ? now - was : null };
  };
  const bigIds = ["lc", "lmc"], smidIds = ["sc", "mc"], sectIds = ["sec", "thm"];
  const gainerUp = M.gainer ? curOf(M.gainer) - prevOf(M.gainer) : null;
  const folioShare = M.equityFolios && M.folios ? (M.equityFolios / M.folios) * 100 : null;
  const GROUPS = !F ? [] : [
    ["Money coming in (equity funds)", "in", [
      { l: `Equity fund net inflow, ${mo}`, v: nm(M.equity) ? NA : cr(M.equity), c: M.equity != null && [M.equity, 0, "₹", " Cr"], s: `${chg(M.equityChg, pc(M.equityChg))} on ${esc(pmoFull)}`, g: "eqnet", sp: tail("equity"), d: M.equityChg },
      { l: "Change on a year ago", v: nm(M.equityYoy) ? NA : pc(M.equityYoy), s: M.yagoMonth ? `${esc(monthOf(M.yagoMonth).replace(/^(\w{3})\w*/, "$1"))}: ${cr(M.equityYago)}` : "a year of data is not stored yet", g: "yoy", d: M.equityYoy },
      { l: "Yearly run-rate", v: nm(M.runRate) ? NA : lcr(M.runRate), s: `at ${esc(moFull)}'s pace`, g: "run" },
      { l: "3-month momentum", v: nm(M.momentum) ? NA : pc(M.momentum), s: esc(M.momentumSpan || "needs six months of data"), g: "mom", d: M.momentum },
      { l: `Equity fund assets, ${monthEnd}`, v: nm(M.equityAum) ? NA : lcr(M.equityAum), s: `${chg(M.equityAumChg, pc(M.equityAumChg))} on ${esc(pmoFull)}`, g: "eqaum", sp: tail("equityAum") },
      { l: "Equity share of industry assets", v: nm(M.equityAumShare) ? NA : inr(M.equityAumShare, 1) + "%", s: esc(F.monthName), g: "eqsh" }]],
    ["Investors", "inv", [
      { l: "Folios, all funds", v: crore(M.folios), s: `${chg(M.folioChg, lakhs(M.folioChg))} in the month`, g: "fol", sp: tail("folios"), d: M.folioChg == null ? null : M.folioChg / 1e5 },
      { l: "Equity fund folios", v: crore(M.equityFolios), s: `${chg(M.equityFolioChg, lakhs(M.equityFolioChg))} in the month`, g: "eqfol", sp: tail("equityFolios"), d: M.equityFolioChg == null ? null : M.equityFolioChg / 1e5 },
      { l: "Six-month folio growth", v: nm(M.folios6) ? NA : pc(M.folios6), s: M.folios6From ? `${esc(monthOf(M.folios6From).split(" ")[0])} to ${esc(moFull)}` : "needs seven months of data", g: "fol6" },
      { l: "Average per folio", v: nm(M.avgPerFolio) ? NA : "₹" + inr(M.avgPerFolio), s: "industry assets ÷ folios, our calculation", g: "avg" },
      { l: "Equity share of folios", v: folioShare == null ? NA : inr(folioShare, 1) + "%", s: "of all folios are in equity funds", g: "eqfolsh" },
      { l: "SIP figures", v: NA, na: true, s: "not in AMFI's data file; see part 2", g: "sip" }]],
    ["Where the money went", "where", [
      { l: "Rotation index", v: nm(M.rotation) ? NA : inr(M.rotation, 1) + "%", s: M.rotation == null ? "a category was reported jointly last month" : "of buying switched category", g: "rot" },
      { l: "Breadth", v: nm(M.breadth) ? NA : `${M.breadth} of ${M.breadthOf}`, s: "categories gained", g: "brd", warn: M.breadth != null && M.breadth < 5 },
      { l: inRs ? "Top 3, net" : "Top-3 share", v: nm(M.top3) ? NA : inRs ? cr(top3Net) : inr(M.top3, 1) + "%", s: esc((M.top3Names || []).join(", ")), g: "top3" },
      shareTile("Big-company", bigIds, M.big, M.bigPrev, "big", ""),
      shareTile("Small + mid", smidIds, M.smid, M.smidPrev, "smid", ""),
      shareTile("Sector and theme", sectIds, M.sect, M.sectPrev, "secsh", "sectoral and thematic were reported jointly"),
      { l: "Equity index fund inflow", v: nm(M.index) ? NA : cr(M.index), s: M.indexPrev == null ? "" : `after ${cr(M.indexPrev)} in ${esc(pmoFull)}`, g: "idx" },
      { l: "Largest rise", v: !M.gainer ? NA : gainerUp > 0 ? esc(name(M.gainer)) : "None rose this month", s: gainerUp == null ? "no two comparable months" : gainerUp <= 0 ? `smallest fall: ${esc(name(M.gainer))}, ${chg(gainerUp, (gainerUp < 0 ? MINUS : "") + cr(Math.abs(gainerUp)))} on ${esc(pmoFull)}` : `${chg(gainerUp, (gainerUp < 0 ? MINUS : "+") + cr(Math.abs(gainerUp)))} on ${esc(pmoFull)}`, g: "gain", small: true }]],
    ["Whole industry", "ind", [
      { l: `Industry assets, ${monthEnd}`, v: nm(M.industryAum) ? NA : lcr(M.industryAum), s: `${chg(M.industryAumChg, pc(M.industryAumChg))} on ${esc(pmoFull)}`, g: "ind", sp: tail("aum") },
      { l: "Industry net inflow", v: nm(M.industryNet) ? NA : lcr(M.industryNet), s: M.industryNetPrev == null ? "" : `after ${lcr(M.industryNetPrev)} in ${esc(pmoFull)}`, g: "indnet", sp: tail("net") },
      { l: "Cash-parking share", v: nm(M.cashShare) ? NA : M.cashShare > 100 || M.cashShare < 0 ? cr(M.cash) : inr(M.cashShare, 0) + "%", s: M.cashShare == null ? "industry inflow was not positive, so a share means nothing" : "went to liquid and overnight funds", g: "cash" },
      { l: "Equity ETF inflow", v: nm(M.etf) ? NA : cr(M.etf), s: M.etfChg == null ? "" : `${chg(M.etfChg, pc(M.etfChg, 0))} on ${esc(pmoFull)}`, g: "etf" },
      { l: "Gold and silver ETFs", v: nm(M.metalEtf) ? NA : cr(M.metalEtf), s: M.silverChg == null ? "net inflow, both together" : `silver ${M.silverChg >= 0 ? "up" : "down"} ${inr(Math.abs(M.silverChg), 0)}% on ${esc(pmoFull)}`, g: "etf" },
      { l: "Hybrid fund net inflow", v: nm(M.hybrid) ? NA : cr(M.hybrid), s: M.hybridPrev == null ? "" : `after ${cr(M.hybridPrev)} in ${esc(pmoFull)}`, g: "hyb", sp: tail("hybrid") }]]];
  function tile(t) {
    const cnt = t.c ? `data-count="${t.c[0]}" data-dec="${t.c[1]}" data-pre="${t.c[2]}" data-suf="${t.c[3]}"` : "";
    return `<div class="spl-kpi${t.warn ? " spl-warn" : ""}${t.na ? " spl-na" : ""}"><div class="spl-kl">${esc(t.l)}${ib(t.g)}</div><div class="spl-kvrow"><div class="spl-kv${t.small ? " spl-kvs" : ""}"><span ${cnt}>${t.v}</span></div>${t.sp ? spark(t.sp, t.warn ? C.warn : C.mint) : ""}</div><div class="spl-ks">${t.d != null ? dir(t.d, t.inv) : ""}${t.s}</div></div>`;
  }

  // ------------------------------------------------------------------------------------------ numbers most people miss
  const HID = (() => {
    const out = [];
    if (F && M.perSecond != null) out.push({ big: `₹${inr(M.perSecond / 1e5, 2)} lakh`, t: "Equity money every second", x: `Equity funds took in about ₹${inr((M.perSecond * 3600) / 1e7, 0)} crore an hour, day and night, all through ${esc(moFull)}, after money taken out.`, src: `${esc(moFull)} equity fund net inflow ÷ seconds in the month` });
    if (F && M.folioChg != null) out.push({ big: inr(M.folioChg / (M.days * 1440), 0), t: "New folios every minute", x: `Folios grew by ${lakhs(M.folioChg)} in ${esc(moFull)}: about ${inr(M.folioChg / (M.days * 1440), 0)} a minute, all month.`, src: "Change in folios ÷ minutes in the month" });
    if (F && M.streak) { const from = addMonths(F.month, -(M.streak - 1)); out.push({ big: `${M.streak} months`, t: "Equity inflow in a row", x: `Equity funds have taken in more than was taken out every month since ${esc(monthOf(from))}.`, src: "AMFI monthly reports stored by FinLit" }); }
    if (F && M.liquidSwing != null && P >= 0) out.push({ big: lcr(M.liquidSwing / 1e5), t: "Swing in liquid funds", x: `Liquid funds went from ${cr(prevOf("liq"))} in ${esc(pmoFull)} to ${cr(curOf("liq"))} in ${esc(moFull)}. Companies park cash there for days, so these flows swing with tax dates and quarter ends.`, src: "AMFI liquid fund net inflow, change on the month" });
    const deep = SECT.filter((s) => s.f3 != null && s.need != null).sort((a, b) => a.f3 - b.f3)[0];
    if (deep) out.push({ big: `+${inr(deep.need, 0)}%`, t: "Rise needed to undo a fall", x: `${esc(deep.s)} funds fell ${inr(-deep.f3, 1)}% at the deepest point of the last 3 years (size-weighted). To get back to the peak they then needed to rise ${inr(deep.need, 0)}%. Falls hurt more than the same-size gains help.`, src: "1 ÷ (1 − fall) − 1" });
    const one = SECT.filter((s) => s.n >= 3 && s.topSh != null).sort((a, b) => b.topSh - a.topSh)[0];
    if (one) out.push({ big: `${inr(one.topSh, 0)}%`, t: `${esc(one.s)} money in one fund`, x: `${esc(one.top[0][0])} holds ${inr(one.topSh, 0)}% of all the money in the ${esc(one.s)} group. A whole theme can rest on one manager.`, src: "Largest fund size ÷ group size" });
    const gap = SECT.filter((s) => s.spread != null && s.n >= 3).sort((a, b) => b.spread - a.spread)[0];
    if (gap) out.push({ big: `${inr(gap.spread, 0)} pts`, t: `Gap among ${esc(gap.s)} funds`, x: `Over one year the highest-returning ${esc(gap.s)} fund returned ${pc(gap.hi)} and the lowest ${pc(gap.lo)}. The sector is half the story; the fund matters too.`, src: "Highest minus lowest 1-year return inside the group (Direct plans)" });
    const drag = 1e5 * (Math.pow(1.12, 10) - Math.pow(1.11, 10));
    out.push({ big: `₹${inr(drag / 1000, 0)}k`, t: "What 1% a year costs", x: `On ₹1 lakh left for 10 years, a 1% yearly fee takes about ₹${inr(drag, 0)} if the market returns 12% a year.`, src: "Illustration with an assumed 12% return, not a forecast" });
    return out;
  })();
  const hidden = () => `<section class="spl-hid" id="spl-hid"><div class="spl-hid-h"><h3>Numbers most people miss</h3><span class="spl-tiny">${touchWords("Point at a card for the story")}</span></div><div class="spl-hgrid">${HID.map((h, i) => `<article class="spl-hc" tabindex="0" style="--d:${i * 60}ms" data-tip="${esc("<b>" + h.t + "</b><div>" + h.x + '</div><div class="spl-tnote">' + h.src + "</div>")}"><div class="spl-hbig">${h.big}</div><h4>${h.t}</h4></article>`).join("")}</div></section>`;

  // ------------------------------------------------------------------------------------------ the page
  const NAV = [["spl-ov", "Overview"], ["spl-health", "SIP health"], ["spl-moved", "Where money moved"], ["spl-sectors", "Sector funds"], ["spl-means", "What it means"]];
  const secHd = (id, t, sub) => `<div class="spl-shd" id="${id}"><h2><span class="spl-sn">${NAV.findIndex((x) => x[0] === id) + 1}</span>${t}</h2>${sub ? `<p>${sub}</p>` : ""}</div>`;
  const noData = (why) => `<section class="spl-card spl-na-card" role="status"><span class="spl-ico spl-i-warn"></span><div><b>Not loaded yet</b><p>${esc(why)}</p></div></section>`;
  function head() {
    const li = [];
    if (F && M.equity != null) li.push(`<li><span class="spl-ico ${M.equity >= 0 ? "spl-i-up" : "spl-i-down"}"></span><span>Equity funds took in <b>${cr(M.equity)}</b> in ${esc(moFull)}${M.equityYoy != null ? `, ${pc(M.equityYoy)} on a year ago` : ""}</span></li>`);
    if (F && M.breadth != null) li.push(`<li><span class="spl-ico ${M.breadth < 7 ? "spl-i-warn" : "spl-i-up"}"></span><span><b>${M.breadth} of ${M.breadthOf} equity categories</b> took in more than in ${esc(pmoFull)}</span></li>`);
    const nb = groupNet(bigIds, I), pb = groupNet(bigIds, P), ns = groupNet(smidIds, I), ps = groupNet(smidIds, P);
    const mv = !shares2 ? ([nb, pb, ns, ps].every((v) => v != null) ? (nb - pb >= ns - ps ? "to bigger companies" : "to small and mid companies") : null) : M.big != null && M.bigPrev != null && M.smid != null && M.smidPrev != null ? (M.big - M.bigPrev >= M.smid - M.smidPrev ? "to bigger companies" : "to small and mid companies") : null;
    const parts = [];
    if (mv) parts.push(`Money moved <b>${mv}</b>.`);
    if (best && worst) parts.push(`Over 1 year, <b>${esc(best.s)}</b> funds led and <b>${esc(worst.s)}</b> lagged.`);
    if (parts.length) li.push(`<li><span class="spl-ico spl-i-move"></span><span>${parts.join(" ")}</span></li>`);
    const when = F ? `AMFI ${esc(F.monthName)}${F.released ? ` (released ${dayOf(F.released)})` : ""}` : "";
    return `<div class="spl-tldr" id="spl-tldr"><div class="spl-tl-h"><b>In 30 seconds</b><span class="spl-tiny">${[when, SX ? "FinLit fund data, " + fundsAsOf : ""].filter(Boolean).join(" · ")}</span></div><ul>${li.join("") || "<li>The figures have not been loaded yet.</li>"}</ul></div>
 <div class="spl-bar0" id="spl-bar0"><nav class="spl-snav" aria-label="Sections">${NAV.map(([k, l], i) => `<a href="#${k}" data-nav="${k}"><span class="spl-nn">${i + 1}</span>${l}</a>`).join("")}</nav>
 <div class="spl-bctl"><button type="button" class="spl-btn spl-primary spl-tourbtn" data-act="tour" aria-label="Take the tour"><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="6" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M5.5 4.5l4 2.5-4 2.5z" fill="currentColor"/></svg><span class="spl-tl">Take the tour</span><span class="spl-ts" aria-hidden="true">Tour</span></button></div></div>`;
  }
  function health() {
    if (!F) return secHd("spl-health", "SIP health", "") + noData(data && data.flows ? data.flows.reason : "");
    const ms = F.sip.measures.map((x) => `<li>${esc(x)}</li>`).join("");
    return secHd("spl-health", "SIP health", "Is money still coming in every month, and are investors staying? Told from AMFI's flows and folios. Net inflow here counts open-ended equity funds only; Fund industry trends counts close-ended and interval schemes too, so its figure differs a little.") +
      `<div class="spl-bgrid">
 <details class="spl-card spl-na-card spl-na-dd spl-span2" id="spl-c-sipna"><summary><span class="spl-ico spl-i-warn" aria-hidden="true"></span><b>SIP figures: not shown, and why</b><span class="spl-tiny spl-na-n">${F.sip.measures.length} ${F.sip.measures.length === 1 ? "figure" : "figures"} left blank</span><span class="spl-chev" aria-hidden="true"></span></summary><div class="spl-na-body"><p>${esc(F.sip.why)}</p><ul class="spl-na-list">${ms}</ul><p>Until then this part uses what AMFI's data file holds: equity fund net inflow (SIP and lump-sum money together) and folios. <a class="spl-link" href="${esc(F.sourcePage)}" target="_blank" rel="noopener noreferrer">AMFI's monthly data</a></p></div></details>
 <section class="spl-card" id="spl-c-eq"><div class="spl-hd"><h3>Equity fund net inflow each month</h3>${ib("eqnet")}</div><div class="spl-chart" id="spl-ch-eq" data-label="Equity fund net inflow by month"></div><div class="spl-legend spl-tiny"><span><i class="spl-sw" style="background:${C.mint}"></i>${esc(F.long[0])} to ${esc(F.long[I])}</span><span><i class="spl-ln-sw"></i>${esc(F.long[0])} level</span></div></section>
 <section class="spl-card" id="spl-c-fol"><div class="spl-hd"><h3>Folios at month end</h3>${ib("fol")}</div><div class="spl-chart" id="spl-ch-fol" data-label="Folios by month"></div><div class="spl-legend spl-tiny"><span>${svgMark(0)}All funds</span><span>${svgMark(1)}Equity funds</span></div></section></div>`;
  }
  function moved() {
    if (!F) return secHd("spl-moved", "Where money moved", "") + noData(data && data.flows ? data.flows.reason : "");
    return secHd("spl-moved", "Where money moved", `Which kinds of equity funds gained buyers and which lost them, ${esc(pmoFull)} to ${esc(moFull)}.`) +
      `<section class="spl-card" id="spl-c-db"><div class="spl-hd"><h3>Every equity category, ${esc(pmoFull)} to ${esc(moFull)}</h3>${ib("net")}</div><div class="spl-chart" id="spl-ch-db"></div><p class="spl-cap" id="spl-db-cap"></p></section>
 <div class="spl-bgrid">
 <section class="spl-card"><div class="spl-hd"><h3>Share of every ₹100 of equity buying</h3>${ib("sh100")}</div><div class="spl-chart" id="spl-ch-sl"></div><p class="spl-cap" id="spl-sl-cap"></p></section>
 <section class="spl-card"><div class="spl-hd"><h3>Equity and hybrid net inflow, 13 months</h3>${ib("net")}</div><div class="spl-chart" id="spl-ch-eh" data-label="Equity and hybrid net inflow"></div><div class="spl-legend spl-tiny"><span>${svgMark(0)}Equity funds</span><span>${svgMark(1)}Hybrid funds</span></div></section>
 <section class="spl-card"><div class="spl-hd"><h3>Small, mid and flexi cap, four months</h3>${ib("net")}</div><div class="spl-chart" id="spl-ch-smf" data-label="Net inflow small mid flexi cap"></div><div class="spl-legend spl-tiny"><span>${svgMark(0)}Small cap</span><span>${svgMark(1)}Mid cap</span><span>${svgMark(2)}Flexi cap</span></div></section>
 <section class="spl-card"><div class="spl-hd"><h3>Sectoral and thematic funds</h3>${ib("sect")}</div><div class="spl-chart" id="spl-ch-st"></div></section></div>`;
  }
  const seg = (act, cur, op, label) => `<div class="spl-seg" role="group" aria-label="${esc(label)}">${op.map(([v, l]) => `<button type="button" data-act="${act}" data-v="${v}" aria-pressed="${cur === v}">${l}</button>`).join("")}</div>`;
  function sectors() {
    if (!SX) return secHd("spl-sectors", "Sector funds", "") + noData(data && data.sectors ? data.sectors.reason : "");
    const T = SX.totals;
    return secHd("spl-sectors", "Sector funds", `How every group of sector and theme funds has done: ${T.n} Direct plans in ${T.groups} groups, ${esc(fundsAsOf)}.`) +
      `<div class="spl-sstrip" id="spl-sstrip">
  <div class="spl-kpi"><div class="spl-kl">Money in sector funds${ib("ssize")}</div><div class="spl-kv">${lcr(T.aum / 1e5)}</div><div class="spl-ks">${T.n} funds in ${T.groups} groups</div></div>
  <div class="spl-kpi"><div class="spl-kl">Highest over 1 year${ib("sret")}</div><div class="spl-kv spl-up">${best ? pc(best.r1) : NA}</div><div class="spl-ks">${best ? esc(best.s) : ""}</div></div>
  <div class="spl-kpi"><div class="spl-kl">Lowest over 1 year${ib("sret")}</div><div class="spl-kv ${worst && worst.r1 < 0 ? "spl-down" : ""}">${worst ? pc(worst.r1) : NA}</div><div class="spl-ks">${worst ? esc(worst.s) : ""}</div></div>
  <div class="spl-kpi"><div class="spl-kl">Spread between sectors${ib("sdisp")}</div><div class="spl-kv">${T.spread == null ? NA : inr(T.spread, 1) + " pts"}</div><div class="spl-ks">highest minus lowest</div></div></div>
 <div class="spl-sgrid"><section class="spl-card" id="spl-tmcard"><div class="spl-hd"><h3>Sector map</h3>${ib("ssize")}<div class="spl-hr">${seg("tm", S.tm, [["r1", "1-year return"], ["r3", "3-year return"], ["f3", "Largest fall"], ["ter", "Cost"]], "Colour boxes by")}</div></div><div class="spl-chart" id="spl-ch-tm"></div><div class="spl-tmleg" id="spl-tmleg"></div></section>
 <aside class="spl-card spl-sside" aria-live="polite"><div class="spl-sside-in" id="spl-sside"></div></aside></div>
 <div class="spl-cgrid4" id="spl-schart">
 <section class="spl-card"><div class="spl-hd"><h3>Money in each sector</h3>${ib("ssize")}</div><div class="spl-chart" id="spl-ch-size" data-label="Money in each sector"></div><div class="spl-legend spl-tiny"><span><i class="spl-sw" style="background:${C.mint}"></i>Active funds</span><span><i class="spl-sw" style="background:${C.s[0]}"></i>Index funds</span></div></section>
 <section class="spl-card"><div class="spl-hd"><h3>1-year return</h3>${ib("sret")}</div><div class="spl-chart" id="spl-ch-rk"></div><div class="spl-legend spl-tiny"><span><i class="spl-rng"></i>Lowest to highest fund</span></div></section>
 <section class="spl-card" id="spl-rrcard"><div class="spl-hd"><h3>Return vs fall, 3 years</h3>${ib("rpf")}</div><div class="spl-chart" id="spl-ch-rr"></div></section>
 <section class="spl-card"><div class="spl-hd"><h3>SIP return, 3 years</h3>${ib("ssip")}</div><div class="spl-chart" id="spl-ch-sip3" data-label="SIP return over 3 years by sector"></div></section>
 <section class="spl-card"><div class="spl-hd"><h3>Yearly cost</h3>${ib("scost")}</div><div class="spl-chart" id="spl-ch-cost" data-label="Typical yearly cost by sector"></div></section>
 <section class="spl-card"><div class="spl-hd"><h3>New funds launched</h3>${ib("snew")}</div><div class="spl-chart" id="spl-ch-new" data-label="New funds launched by sector"></div><div class="spl-legend spl-tiny"><span><i class="spl-sw" style="background:${C.s[0]}"></i>${SX.year - 1}</span><span><i class="spl-sw" style="background:${C.warn}"></i>${SX.year}</span></div></section></div>
 <details class="spl-card spl-tbl" id="spl-sbcard"><summary><h3>Full sector table</h3><span class="spl-tiny">Sort any column</span><span class="spl-chev" aria-hidden="true"></span></summary><div id="spl-sboard"></div></details>`;
  }
  function insights() {
    const cards = [];
    if (F && M.equityYoy != null) cards.push(["Equity buying, year on year", pc(M.equityYoy), `${esc(moFull)} against ${esc(monthOf(M.yagoMonth))}`]);
    if (F && M.breadth != null) cards.push([M.breadth < 7 ? "Fewer categories gained" : "Most categories gained", `${M.breadth} of ${M.breadthOf}`, `equity categories took in more than in ${esc(pmoFull)}`]);
    const rsCard = (ids, up, down, x) => { const a = groupNet(ids, P), b = groupNet(ids, I); if (a != null && b != null) cards.push([b >= a ? up : down, `${cr(a)} → ${cr(b)}`, x]); };
    if (F && !shares2) { rsCard(bigIds, "Big companies drew more", "Big companies drew less", "their net inflow"); rsCard(sectIds, "Sector bets grew", "Sector bets cooled", "sector and theme net inflow"); }
    if (shares2 && M.big != null && M.bigPrev != null) cards.push([M.big >= M.bigPrev ? "Big companies drew more" : "Big companies drew less", `${inr(M.bigPrev, 0)}% → ${inr(M.big, 0)}%`, "their share of equity buying"]);
    if (shares2 && M.sect != null && M.sectPrev != null) cards.push([M.sect < M.sectPrev ? "Sector bets cooled" : "Sector bets grew", `${inr(M.sectPrev, 1)}% → ${inr(M.sect, 1)}%`, "sector and theme share"]);
    if (SX && best && worst && SX.totals.spread != null) cards.push(["Sectors split wide", `${inr(SX.totals.spread, 0)} pts`, `between ${esc(best.s)} and ${esc(worst.s)}, 1 year`]);
    if (best && best.f3 != null) cards.push(["Big gains, big falls", `${inr(-best.f3, 0)}%`, `${esc(best.s)} funds' largest fall in 3 years`]);
    if (F && M.folios6 != null && cards.length < 6) cards.push(["Investors keep joining", pc(M.folios6), "more folios in six months"]);
    return `<section id="spl-means"><div class="spl-shd"><h2><span class="spl-sn">5</span>What it means</h2><p>Six readings of the month, each worked out from the figures above.</p></div><div class="spl-igrid">${cards.slice(0, 6).map(([t, v, c]) => `<article><h3>${t}</h3><div class="spl-iv">${v}</div><p>${c}</p></article>`).join("")}</div></section>`;
  }
  function disclaimer() {
    const src = F ? `AMFI Monthly Category Report, ${esc(F.long[0])} to ${esc(F.long[I])}${F.released ? ` (latest released ${dayOf(F.released)})` : ""}` : "AMFI Monthly Category Report (not loaded yet)";
    return `<details class="spl-disc" id="spl-disc"><summary><span class="spl-ic">!</span><span><b>For learning only, not investment advice.</b> Flows are AMFI totals; sector figures are FinLit groupings of AMFI fund data.</span><span class="spl-chev" aria-hidden="true"></span></summary>
 <div class="spl-dbody"><p>${esc(data.disclaimer || "")} Sector funds own few industries and can fall much more than diversified funds.</p>
 <p>Category flows include lump-sum money as well as SIPs. ${F ? esc(F.sip.why) : ""} AMFI does not publish monthly flows sector by sector, so the sector part shows size, returns, falls and costs instead. ${SX ? esc(SX.rules) : ""} A fund can fit more than one theme; it is counted once.</p>
 <p>Rotation index, the shares of equity buying, average per folio, momentum, return per 1% of fall and the group averages are FinLit calculations. The SIP figures stay blank until a source FinLit can load holds them.</p>
 <p class="spl-tiny">Sources: ${F ? `<a href="${esc(F.sourceUrl || F.sourcePage)}" target="_blank" rel="noopener noreferrer">${src}</a>` : src}; ${SX ? `${esc(SX.source)}: ${esc(fundsAsOf)}` : "FinLit fund data (not loaded yet)"}.</p></div></details>`;
  }
  const view = () => head() + secHd("spl-ov", "Overview", "") +
    (F ? `<div class="spl-groups" id="spl-groups">${GROUPS.map(([gt, gk, ts]) => `<section class="spl-grp spl-g-${gk}"><h3>${gt}</h3><div class="spl-kgrid">${ts.map(tile).join("")}</div></section>`).join("")}</div>` : noData(data && data.flows ? data.flows.reason : "")) +
    hidden() + health() + moved() + sectors() + insights() + disclaimer();

  // ------------------------------------------------------------------------------------------ sector pieces
  const shortS = (s) => s.replace(" and healthcare", "").replace(" and financial", "").replace(" and technology", "").replace(" and commodities", "").replace(" and transport", "").replace(" and ethical", "").replace(" and realty", "").replace(" and quant", "");
  const med = (a) => { const v = a.filter((x) => x != null).sort((p, q) => p - q); if (!v.length) return 0; const k = v.length >> 1; return v.length % 2 ? v[k] : (v[k - 1] + v[k]) / 2; };
  const ext = (k) => { const v = SECT.map((s) => s[k]).filter((x) => x != null); return v.length ? [Math.min(...v), Math.max(...v)] : [0, 1]; };
  const TM = (() => {
    const [r1lo, r1hi] = ext("r1"), [r3lo, r3hi] = ext("r3"), [f3lo, f3hi] = ext("f3"), [tlo, thi] = ext("ter");
    return { r1: { l: "1-year return", f: (v) => pc(v), lo: Math.min(r1lo, -1), hi: Math.max(r1hi, 1), mid: 0, inv: 0 },
      r3: { l: "3-year return, a year", f: (v) => pc(v), lo: r3lo, hi: r3hi, mid: med(SECT.map((s) => s.r3)), inv: 0 },
      f3: { l: "Largest fall, 3 years", f: (v) => inr(v, 1) + "%", lo: f3lo, hi: f3hi, mid: med(SECT.map((s) => s.f3)), inv: 0 },
      ter: { l: "Typical yearly cost", f: (v) => inr(v, 2) + "%", lo: tlo, hi: thi, mid: med(SECT.map((s) => s.ter)), inv: 1 } };
  })();
  function tmColor(v) {
    const m = TM[S.tm]; if (v == null) return C.tmEmpty; const mid = m.mid; let t;
    if (v >= mid) { t = Math.min(1, (v - mid) / (m.hi - mid || 1)); return mixc(C.tmNeu, m.inv ? C.tmNeg : C.tmPos, t); }
    t = Math.min(1, (mid - v) / (mid - m.lo || 1)); return mixc(C.tmNeu, m.inv ? C.tmPos : C.tmNeg, t);
  }
  function squarify(items, x, y, w, h) {
    const out = []; const tot = sum(items.map((i) => i.v)); let rest = items.slice(), X = x, Y = y, Wd = w, H = h;
    const worstR = (row, len) => { const s = sum(row.map((r) => r.a)), mx = Math.max(...row.map((r) => r.a)), mn = Math.min(...row.map((r) => r.a)); return Math.max((len * len * mx) / (s * s), (s * s) / (len * len * mn)); };
    const area = Wd * H; rest.forEach((r) => (r.a = (r.v / tot) * area));
    while (rest.length) {
      const len = Math.min(Wd, H); const row = [rest[0]]; let i = 1;
      while (i < rest.length && worstR(row.concat(rest[i]), len) <= worstR(row, len)) { row.push(rest[i]); i++; }
      const s = sum(row.map((r) => r.a));
      if (Wd >= H) { const cw = s / H; let yy = Y; row.forEach((r) => { const rh = r.a / cw; out.push({ ...r, x: X, y: yy, w: cw, h: rh }); yy += rh; }); X += cw; Wd -= cw; }
      else { const ch = s / Wd; let xx = X; row.forEach((r) => { const rw = r.a / ch; out.push({ ...r, x: xx, y: Y, w: rw, h: ch }); xx += rw; }); Y += ch; H -= ch; }
      rest = rest.slice(row.length);
    }
    return out;
  }
  function treemap(el) {
    const w = W(el), h = w < 560 ? 520 : w > 700 ? 560 : 440; const items = SECT.filter((s) => s.aum).map((s) => ({ s, v: s.aum })).sort((a, b) => b.v - a.v); const R = squarify(items, 0, 0, w, h); const m = TM[S.tm];
    el.innerHTML = `<svg width="${w}" height="${h}" role="img" aria-label="Sector map sized by money managed, coloured by ${esc(m.l)}">${R.map((r, i) => {
      const s = r.s, v = s[S.tm], sel = S.pick === s.s, big = r.w > 96 && r.h > 46, mid = r.w > 60 && r.h > 30;
      const fit = (t) => t.length * 6.6 <= r.w - 14; const nmT = fit(s.s) ? s.s : fit(shortS(s.s)) ? shortS(s.s) : "";
      return `<clipPath id="spl-tc${i}"><rect x="${r.x + 1}" y="${r.y + 1}" width="${Math.max(0, r.w - 10)}" height="${Math.max(0, r.h - 2)}"/></clipPath><g class="spl-tm${sel ? " spl-sel" : ""}" data-act="spick" data-v="${esc(s.s)}" data-tip="${esc(`<b>${esc(s.s)}</b><div>${esc(s.plain)}</div><div class="spl-tnote"><b>What moves it:</b> ${esc(s.drivers)}</div>`)}" style="--d:${i * 35}ms" role="button" tabindex="0" aria-label="${esc(s.s)}: ${esc(m.l)} ${v == null ? NA : esc(m.f(v))}"><rect x="${r.x + 1}" y="${r.y + 1}" width="${Math.max(0, r.w - 2)}" height="${Math.max(0, r.h - 2)}" rx="4" fill="${tmColor(v)}"/>
  <g clip-path="url(#spl-tc${i})">${r.h > 24 && nmT ? `<text x="${r.x + 8}" y="${r.y + 18}" class="spl-tmn">${esc(nmT)}</text>` : ""}${big && r.w > 78 ? `<text x="${r.x + 8}" y="${r.y + 36}" class="spl-tmv">${v == null ? NA : m.f(v)}</text>` : mid && r.h > 44 && r.w > 54 ? `<text x="${r.x + 8}" y="${r.y + 34}" class="spl-tmv spl-sm">${v == null ? NA : m.f(v)}</text>` : ""}
  ${big && r.h > 70 ? `<text x="${r.x + 8}" y="${r.y + r.h - 10}" class="spl-tmz">₹${inr(s.aum / 1000, 1)}k Cr</text>` : ""}</g></g>`;
    }).join("")}</svg>`;
    const lo = m.lo, hi = m.hi;
    $("#spl-tmleg").innerHTML = `<span>${m.f(m.inv ? hi : lo)}</span><i style="background:linear-gradient(90deg,${m.inv ? tmColor(hi) : tmColor(lo)},${tmColor(m.mid)},${m.inv ? tmColor(lo) : tmColor(hi)})"></i><span>${m.f(m.inv ? lo : hi)}</span><span class="spl-tiny">${m.inv ? "Orange: costlier" : S.tm === "f3" ? "Orange: deeper fall" : "Orange: lower return"}. Box size: money managed.</span>`;
  }
  function fundBars(s) {
    const fs = s.top.filter((f) => f[2] != null); if (!fs.length) return `<p class="spl-tiny">No 1-year return yet for this group's largest funds (launched less than a year ago).</p>`;
    const mx = Math.max(...fs.map((f) => Math.abs(f[2])), 1);
    return `<ul class="spl-fbars">${fs.map((f) => {
      const sh = f[0].replace(/ (Fund|Index Fund)$/i, "").replace(/Aditya Birla Sun Life/i, "ABSL").replace(/ICICI Prudential/i, "ICICI Pru").replace(/Nippon India/i, "Nippon");
      return `<li data-tip="${esc(`<b>${esc(f[0])}</b><div class="spl-trow"><span>1-year return</span><b>${pc(f[2])}</b></div><div class="spl-trow"><span>Size</span><b>${f[1] == null ? NA : cr(f[1])}</b></div><div class="spl-trow"><span>Cost</span><b>${f[4] == null ? NA : inr(f[4], 2) + "%"}</b></div>${f[7] ? '<div class="spl-tnote">Index fund</div>' : ""}`)}"><span class="spl-fl1">${esc(sh)}</span><span class="spl-fbt"><i style="width:${(Math.abs(f[2]) / mx) * 100}%;background:${f[2] < 0 ? C.weak : C.pos}"></i></span><b class="${f[2] < 0 ? "spl-down" : ""}">${pc(f[2])}</b></li>`;
    }).join("")}</ul>`;
  }
  function sside() {
    const s = SECT.find((x) => x.s === S.pick) || SECT[0]; if (!s) return "";
    const rank = (k) => { const a = SECT.filter((x) => x[k] != null).sort((p, q) => q[k] - p[k]); const r = a.findIndex((x) => x.s === s.s); return r < 0 ? NA : r + 1 + " of " + a.length; };
    const v = (x, f) => (x == null ? NA : f(x));
    const links = data.links || {};
    return `<div class="spl-hd"><h3>${esc(s.s)}</h3><div class="spl-hr"><span class="spl-badge ${s.r1 != null && s.r1 >= 10 ? "spl-up" : s.r1 != null && s.r1 < 0 ? "spl-weak" : ""}">${rank("r1")} on 1-year return</span></div></div>
 <p class="spl-tiny">${esc(s.plain)}</p>
 <div class="spl-drv"><b>Moved by</b> ${esc(s.drivers)}</div>
 <div class="spl-sbig"><div><span class="spl-tiny">1 year</span><b class="${s.r1 != null && s.r1 < 0 ? "spl-down" : "spl-up"}">${v(s.r1, pc)}</b></div><div><span class="spl-tiny">3 years, a year</span><b>${v(s.r3, pc)}</b></div><div><span class="spl-tiny">Largest fall</span><b class="spl-down">${v(s.f3, (x) => inr(x, 1) + "%")}</b></div></div>
 <div class="spl-mgrid">${[["Size", v(s.aum, kcr), "ssize"], ["Mutual funds", `${s.n}${s.pas ? ` (${s.pas} index)` : ""}`, ""], ["SIP 3y", v(s.s3, pc), "ssip"], ["Return per 1% fall", v(s.rpf, (x) => inr(x, 2)), "rpf"], ["Rise to recover", v(s.need, (x) => "+" + inr(x, 0) + "%"), "rec"], ["In largest fund", v(s.topSh, (x) => inr(x, 0) + "%"), "one"], ["Cost", v(s.ter, (x) => inr(x, 2) + "%"), "scost"], ["Index share", v(s.pasSh, (x) => inr(x, 0) + "%"), "spas"]].map(([l, x, g]) => `<div><span>${l}${g ? ib(g) : ""}</span><b>${x}</b></div>`).join("")}</div>
 <div class="spl-minititle">Largest funds, 1-year return</div>${fundBars(s)}
 <div class="spl-pulse"><span>Live reading today</span><a class="spl-btn spl-sm spl-primary" href="${esc(links.sectorPulse || "/sectors")}" data-spa>Sector Pulse</a><a class="spl-link" href="${esc(links.rotation || "/sectors/rotation")}" data-spa>Rotation</a></div>`;
  }
  function sboard() {
    const cols = [["s", "Sector", 0], ["aum", "Size", 1], ["n", "Mutual funds", 1], ["r1", "1 year", 1], ["r3", "3 years", 1], ["s3", "SIP 3y", 1], ["f3", "Largest fall", 1], ["rpf", "Return per 1% fall", 1], ["ter", "Cost", 1], ["pasSh", "Index share", 1], ["new26", `New in ${SX.year}`, 1]];
    const rows = SECT.slice().sort((a, b) => { const x = a[S.sort], y = b[S.sort]; if (x == null) return 1; if (y == null) return -1; return (typeof x === "string" ? x.localeCompare(y) : x - y) * S.dir; });
    const heat = (k, v, inv) => { if (v == null) return ""; const [a, b] = ext(k); const t = (v - a) / (b - a || 1); return `style="background:${inv ? mixc(C.heatGood, C.heatBad, t) : mixc(C.heatBad, C.heatGood, t)}"`; };
    const f = { aum: (v) => (v == null ? NA : inr(v)), n: (v) => v, r1: (v) => (v == null ? NA : pc(v)), r3: (v) => (v == null ? NA : pc(v)), s3: (v) => (v == null ? NA : pc(v)), f3: (v) => (v == null ? NA : inr(v, 1) + "%"), rpf: (v) => (v == null ? NA : inr(v, 2)), ter: (v) => (v == null ? NA : inr(v, 2) + "%"), pasSh: (v) => (v == null ? NA : inr(v, 0) + "%"), new26: (v) => v };
    const hm = { r1: 0, r3: 0, s3: 0, f3: 0, rpf: 0, ter: 1 };
    return `<div class="spl-tablewrap"><table class="spl-rt" data-pin-head><thead><tr>${cols.map(([k, l, r]) => `<th class="${r ? "spl-r" : ""}" aria-sort="${S.sort === k ? (S.dir < 0 ? "descending" : "ascending") : "none"}"><button type="button" class="spl-sorth" data-act="sort" data-v="${k}">${l}${S.sort === k ? `<span class="spl-ar">${S.dir < 0 ? "▼" : "▲"}</span>` : ""}</button></th>`).join("")}</tr></thead>
 <tbody>${rows.map((s) => `<tr data-act="spick" data-v="${esc(s.s)}" class="${S.pick === s.s ? "spl-sel" : ""}" tabindex="0"><td>${esc(s.s)}</td>${cols.slice(1).map(([k]) => `<td class="spl-r" ${k in hm ? heat(k, s[k], hm[k]) : ""}>${f[k](s[k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
 <p class="spl-tiny" style="margin-top:8px">Size in ₹ Cr. Returns are yearly for 3 years and size-weighted, Direct plans. Shading: greener is higher return, smaller fall or lower cost within each column. A dash (—) means no fund in the group has that figure yet (too young). Data: ${esc(fundsAsOf)}.</p>`;
  }
  function hbars(el, { rows, fmt, cols, rowH = 22 }) {
    if (!rows.length) { el.innerHTML = `<p class="spl-tiny">No group has this figure yet.</p>`; return; }
    const w = W(el), lw = Math.min(150, w * 0.4), m = { l: lw, r: 58, t: 4, b: 4 }, iw = w - m.l - m.r, h = m.t + m.b + rows.length * rowH; const mx = Math.max(...rows.map((r) => sum(r.v.map((x) => Math.max(0, x))))), mn = Math.min(0, ...rows.map((r) => r.v[0]));
    const x = (v) => m.l + ((v - mn) / (mx - mn || 1)) * iw; let s = `<svg width="${w}" height="${h}" role="img" aria-label="${esc(el.dataset.label || "Bar chart")}">`;
    if (mn < 0) s += `<line x1="${x(0)}" x2="${x(0)}" y1="0" y2="${h}" stroke="${C.bd}"/>`;
    rows.forEach((r, i) => {
      const yy = m.t + i * rowH; let acc = 0; const sel = S.pick === r.l;
      s += `<g class="spl-hb" data-act="spick" data-v="${esc(r.l)}" data-tip="${esc(r.tip)}" style="--d:${i * 25}ms"><rect x="0" y="${yy}" width="${w}" height="${rowH}" fill="${sel ? C.tint : "transparent"}" class="spl-rowbg"/><text x="${m.l - 8}" y="${yy + rowH / 2 + 4}" text-anchor="end" class="spl-lab${sel ? " spl-on" : ""}">${esc(r.short || r.l)}</text>`;
      r.v.forEach((v, j) => { if (!v) return; const x0 = v < 0 ? x(v) : x(acc), wd = Math.abs(x(acc + v) - x(acc)); s += `<rect class="spl-hbr" x="${x0}" y="${yy + 4}" width="${Math.max(1.5, wd - (j < r.v.length - 1 ? 1 : 0))}" height="${rowH - 8}" rx="2" fill="${(r.c && r.c[j]) || cols[j]}"/>`; acc += v > 0 ? v : 0; });
      s += `<text x="${w - m.r + 6}" y="${yy + rowH / 2 + 4}" class="spl-val">${fmt(r)}</text></g>`;
    });
    el.innerHTML = s + "</svg>";
  }
  // task #660 part S (33-4): a chart drawn at a fixed height grows by the empty band left at the foot of its card when a card beside it
  // in the same grid row is taller, so the cards in a row end level; on one column (phone) nothing is beside it and nothing changes
  function fillRow(el, draw, h0) {
    draw(h0);
    const card = el && el.closest(".spl-card"), grid = card && card.parentElement; if (!grid || !card.lastElementChild) return;
    if (![...grid.children].some((c) => c !== card && Math.abs(c.offsetTop - card.offsetTop) < 2)) return;
    const gap = card.getBoundingClientRect().bottom - (parseFloat(win.getComputedStyle(card).paddingBottom) || 0) - card.lastElementChild.getBoundingClientRect().bottom;
    if (gap > 4) draw(Math.round(h0 + gap));
  }
  function rrChart(el, hh) {
    const pts = SECT.filter((s) => s.r3 != null && s.f3 != null && s.rpf != null);
    if (!pts.length) { el.innerHTML = `<p class="spl-tiny">No group has 3 years of data yet.</p>`; return; }
    const w = W(el), h = hh || (w < 520 ? 380 : 500), m = { l: 52, r: 20, t: 34, b: 40 }, iw = w - m.l - m.r, ih = h - m.t - m.b;
    const xs = niceTicks(Math.max(0, Math.min(...pts.map((s) => -s.f3)) - 2), Math.max(...pts.map((s) => -s.f3)), 4), ys = niceTicks(Math.min(0, ...pts.map((s) => s.r3)), Math.max(...pts.map((s) => s.r3)), 5);
    const x = (v) => m.l + ((v - xs[0]) / (xs[xs.length - 1] - xs[0])) * iw, y = (v) => m.t + ih - ((v - ys[0]) / (ys[ys.length - 1] - ys[0])) * ih;
    let s = `<svg width="${w}" height="${h}" role="img" aria-label="Three-year return against largest fall by sector">`;
    // task #660 part S (33-ph2): the y label on the chart's floor sits just above the axis line, so it no longer meets the x axis's first label
    const floorY = m.t + ih - 10;
    ys.forEach((t) => (s += `<line x1="${m.l}" x2="${w - m.r}" y1="${y(t)}" y2="${y(t)}" stroke="${t === 0 ? C.bd : C.grid}" stroke-dasharray="2 4"/><text x="${m.l - 8}" y="${y(t) > floorY ? y(t) - 5 : y(t) + 4}" text-anchor="end">${tickPct(t)}</text>`));
    xs.forEach((t) => (s += `<text x="${x(t)}" y="${h - m.b + 16}" text-anchor="middle">${t ? MINUS : ""}${t}%</text>`));
    s += `<text x="${m.l + iw / 2}" y="${h - 4}" text-anchor="middle" style="fill:${C.t2}">Largest fall in 3 years</text>`;
    const sorted = pts.slice().sort((a, b) => b.aum - a.aum), label = new Set(sorted.slice(0, 7).map((p) => p.s));
    // task #660 part S (33-ph2: Banking, Opportunities, Business cycle and Infrastructure were printed over each other): each name takes the first free
    // place beside its bubble (right, left, above, below), the chosen sector's first, then the largest; a name with no free place is left to its tip
    const taken = [{ x0: m.l, y0: 0, x1: m.l + 270, y1: 20 }], fits = (b) => b.x0 >= 0 && b.x1 <= w && b.y0 >= m.t - 4 && b.y1 <= h - m.b && !taken.some((o) => b.x0 < o.x1 && b.x1 > o.x0 && b.y0 < o.y1 && b.y1 > o.y0);
    const spot = new Map();
    for (const p of [...sorted.filter((q) => q.s === S.pick), ...sorted.filter((q) => q.s !== S.pick && label.has(q.s))]) {
      const r = 5 + Math.sqrt(p.aum || 0) / 22, cx = x(-p.f3), cy = y(p.r3), tw = shortS(p.s).length * 7 + 4;
      const opts = [[cx + r + 4, cy + 4, "start", cx + r + 2, cx + r + 4 + tw], [cx - r - 4, cy + 4, "end", cx - r - 4 - tw, cx - r - 2], [cx, cy - r - 5, "middle", cx - tw / 2, cx + tw / 2], [cx, cy + r + 13, "middle", cx - tw / 2, cx + tw / 2]];
      for (const [tx, ty, anchor, x0, x1] of opts) { const b = { x0, x1, y0: ty - 11, y1: ty + 3 }; if (fits(b)) { taken.push(b); spot.set(p.s, [tx, ty, anchor]); break; } }
    }
    sorted.forEach((p, i) => {
      const r = 5 + Math.sqrt(p.aum || 0) / 22, cx = x(-p.f3), cy = y(p.r3); const col = p.rpf >= 0.9 ? C.pos : p.rpf < 0.5 ? C.weak : C.mint;
      const tip = `<b>${esc(p.s)}</b><div class="spl-trow"><span>3-year return</span><b>${pc(p.r3)} a year</b></div><div class="spl-trow"><span>Largest fall</span><b>${inr(p.f3, 1)}%</b></div><div class="spl-trow"><span>Return per 1% of fall</span><b>${inr(p.rpf, 2)}</b></div><div class="spl-trow"><span>Size</span><b>${cr(p.aum)}</b></div>`;
      s += `<g class="spl-bub2" data-act="spick" data-v="${esc(p.s)}" data-tip="${esc(tip)}" style="--d:${i * 40}ms"><circle cx="${cx}" cy="${cy}" r="${r}" fill="${col}" fill-opacity=".55" stroke="${S.pick === p.s ? C.t1 : col}" stroke-width="${S.pick === p.s ? 2 : 1.5}"/>
  ${spot.has(p.s) ? `<text x="${spot.get(p.s)[0]}" y="${spot.get(p.s)[1]}" text-anchor="${spot.get(p.s)[2]}" class="spl-bl2">${esc(shortS(p.s))}</text>` : ""}</g>`;
    });
    el.innerHTML = s + `<g transform="translate(${m.l + 8},${12})"><circle r="5" cx="5" cy="0" fill="${C.pos}" fill-opacity=".6"/><text x="14" y="4">0.9 or more</text><circle r="5" cx="96" cy="0" fill="${C.mint}" fill-opacity=".6"/><text x="105" y="4">0.5 to 0.9</text><circle r="5" cx="180" cy="0" fill="${C.weak}" fill-opacity=".6"/><text x="189" y="4">below 0.5</text></g></svg>`;
  }
  function rankChart(el) {
    const rows = SECT.filter((s) => s.r1 != null).sort((a, b) => b.r1 - a.r1); if (!rows.length) { el.innerHTML = ""; return; }
    const rowH = 22, w = W(el), lw = Math.min(110, w * 0.3), m = { l: lw, r: 56, t: 8, b: 22 }, h = m.t + m.b + rows.length * rowH, iw = w - m.l - m.r;
    const tk = niceTicks(Math.min(0, ...rows.map((r) => (r.lo ?? r.r1))), Math.max(...rows.map((r) => (r.hi ?? r.r1))), 3); const x = (v) => m.l + ((v - tk[0]) / (tk[tk.length - 1] - tk[0])) * iw;
    let s = `<svg width="${w}" height="${h}" role="img" aria-label="One-year return by sector">`;
    tk.forEach((t) => (s += `<line x1="${x(t)}" x2="${x(t)}" y1="${m.t}" y2="${h - m.b}" stroke="${t === 0 ? C.bd : C.grid}" ${t ? 'stroke-dasharray="2 4"' : ""}/><text x="${x(t)}" y="${h - 6}" text-anchor="middle">${tickPct(t)}</text>`));
    rows.forEach((r, i) => {
      const yy = m.t + i * rowH + rowH / 2, col = r.r1 < 0 ? C.weak : C.pos;
      const tip = `<b>${esc(r.s)}</b><div class="spl-trow"><span>1-year, size-weighted</span><b>${pc(r.r1)}</b></div>${r.hi != null ? `<div class="spl-trow"><span>Highest fund</span><b>${pc(r.hi)}</b></div><div class="spl-trow"><span>Lowest fund</span><b>${pc(r.lo)}</b></div>` : ""}`;
      s += `<g class="spl-db spl-rk" data-act="spick" data-v="${esc(r.s)}" data-tip="${esc(tip)}" style="--d:${i * 30}ms"><rect x="0" y="${yy - rowH / 2}" width="${w}" height="${rowH}" fill="transparent" class="spl-rowbg"/><text x="${m.l - 8}" y="${yy + 4}" text-anchor="end" class="spl-lab">${esc(shortS(r.s))}</text>
  ${r.hi != null ? `<line x1="${x(r.lo)}" x2="${x(r.hi)}" y1="${yy}" y2="${yy}" stroke="${C.t3}" stroke-width="1.5" opacity=".6"/>` : ""}<line class="spl-dl" x1="${x(0)}" x2="${x(r.r1)}" y1="${yy}" y2="${yy}" stroke="${col}" stroke-width="8" pathLength="1"/>
  <text x="${w - m.r + 8}" y="${yy + 4}" class="spl-w6" style="fill:${r.r1 < 0 ? C.weakL : C.posL}">${pc(r.r1)}</text></g>`;
    });
    el.innerHTML = s + "</svg>";
  }
  function sectorCharts() {
    rankChart($("#spl-ch-rk")); const rr = $("#spl-ch-rr"); fillRow(rr, (h) => rrChart(rr, h), W(rr) < 520 ? 380 : 500);
    const by = (k) => SECT.filter((s) => s[k] != null).slice().sort((a, b) => b[k] - a[k]);
    hbars($("#spl-ch-size"), { rows: SECT.filter((s) => s.aum).map((s) => ({ l: s.s, short: shortS(s.s), v: [s.aum - (s.aumPas || 0), s.aumPas || 0], tip: `<b>${esc(s.s)}</b><div class="spl-trow"><span>Active funds</span><b>${cr(s.aum - (s.aumPas || 0))}</b></div><div class="spl-trow"><span>Index funds</span><b>${cr(s.aumPas || 0)}</b></div>` })), cols: [C.mint, C.s[0]], fmt: (r) => kcr(sum(r.v)).replace(" Cr", "") });
    hbars($("#spl-ch-sip3"), { rows: by("s3").map((s) => ({ l: s.s, short: shortS(s.s), v: [s.s3], c: [s.s3 < 5 ? C.weak : s.s3 >= 12 ? C.pos : C.mint], tip: `<b>${esc(s.s)}</b><div class="spl-trow"><span>SIP return, 3 years</span><b>${pc(s.s3)} a year</b></div>` })), cols: [C.mint], fmt: (r) => pc(r.v[0]) });
    const tmed = med(SECT.map((s) => s.ter));
    hbars($("#spl-ch-cost"), { rows: by("ter").reverse().map((s) => ({ l: s.s, short: shortS(s.s), v: [s.ter], c: [s.ter > tmed + 0.2 ? C.weak : s.ter < tmed - 0.2 ? C.pos : C.mint], tip: `<b>${esc(s.s)}</b><div class="spl-trow"><span>Typical Direct cost</span><b>${inr(s.ter, 2)}% a year</b></div>` })), cols: [C.mint], fmt: (r) => inr(r.v[0], 2) + "%" });
    hbars($("#spl-ch-new"), { rows: SECT.filter((s) => s.new25 + s.new26).sort((a, b) => b.new25 + b.new26 - (a.new25 + a.new26)).map((s) => ({ l: s.s, short: shortS(s.s), v: [s.new25, s.new26], tip: `<b>${esc(s.s)}</b><div class="spl-trow"><span>Launched ${SX.year - 1}</span><b>${s.new25}</b></div><div class="spl-trow"><span>Launched ${SX.year}</span><b>${s.new26}</b></div>` })), cols: [C.s[0], C.warn], fmt: (r) => sum(r.v) });
  }

  // ------------------------------------------------------------------------------------------ drawing
  function drawFlows() {
    if (!F) return;
    barChart($("#spl-ch-eq"), { labels: F.short, vals: F.equity, ref: F.equity[0], tip: (i) => `<b>${esc(F.long[i])}</b><div class="spl-trow"><span>Equity fund net inflow</span><b>${F.equity[i] == null ? NA : cr(F.equity[i])}</b></div>${i && F.equity[i] != null && F.equity[i - 1] ? `<div class="spl-trow"><span>Change on previous month</span><b>${pc((F.equity[i] / F.equity[i - 1] - 1) * 100)}</b></div>` : ""}` });
    lineChart($("#spl-ch-fol"), { labels: F.short, long: F.long, series: [{ n: "All funds", short: "All", v: F.folios.map((v) => (v == null ? null : v / 1e7)) }, { n: "Equity funds", short: "Equity", v: F.equityFolios.map((v) => (v == null ? null : v / 1e7)) }], fmt: (v) => inr(v, 0) + " Cr", tipFmt: (v) => inr(v, 2) + " Cr" });
    const both = EQ.filter((c) => c.v[I] != null && P >= 0 && c.v[P] != null).map((c) => ({ id: c.id, n: c.n, t: c.t, s: c.v[P], o: c.v[I] }));
    const miss = EQ.filter((c) => !both.find((b) => b.id === c.id));
    dumbbell($("#spl-ch-db"), both.slice().sort((a, b) => b.o - b.s - (a.o - a.s)));
    $("#spl-db-cap").textContent = miss.length ? `Not shown: ${miss.map((c) => c.n).join(", ")}. ${F.combinedWhy}` : `Net inflow in ₹ Cr. Sorted by the change from ${pmoFull}.`;
    // task #656: a share of "every ₹100 of equity buying" is taken of the money that went into the categories with a net inflow that month. Against
    // the equity net inflow it ran past 100% whenever other categories had outflows (Nov 2026: six categories made 224% of ₹6,929 Cr, so "All
    // others" read −124.1%). The categories with outflows, and their total, are named under the chart.
    const gain = (k) => sum(EQ.map((c) => c.v[k]).filter((v) => v != null && v > 0));
    const inA = P >= 0 ? gain(P) : 0, inB = gain(I);
    if (P >= 0 && inA > 0 && inB > 0) {
      const pick = both.filter((c) => c.s > 0 && c.o > 0).sort((a, b) => Math.max(b.s, b.o) - Math.max(a.s, a.o)).slice(0, 6);
      const rows = pick.map((c) => ({ id: c.id, n: c.n, a: (c.s / inA) * 100, b: (c.o / inB) * 100 }));
      const oa = 100 - sum(rows.map((r) => r.a)), ob = 100 - sum(rows.map((r) => r.b));
      if (oa > 0.05 || ob > 0.05) rows.push({ id: "oth", n: "All others", a: Math.max(0, oa), b: Math.max(0, ob) });
      slope($("#spl-ch-sl"), rows, { h: 320 });
      const out = EQ.filter((c) => c.v[I] != null && c.v[I] < 0).sort((a, b) => a.v[I] - b.v[I]), outT = sum(out.map((c) => c.v[I]));
      const nw = (v) => `<span class="spl-nw">${esc(cr(v))}</span>`;   // an amount never breaks between its sign and its figure
      const named = out.slice(0, 4).map((c) => `${esc(c.n)} ${nw(c.v[I])}`).join(", ") + (out.length > 4 ? ` and ${out.length - 4} more` : "");
      $("#spl-sl-cap").innerHTML = `Shares of the ${nw(inB)} that went into the equity categories with a net inflow in ${esc(moFull)} (${nw(inA)} in ${esc(pmoFull)}).` +
        (out.length ? ` ${out.length} ${out.length === 1 ? "category" : "categories"} had more taken out than put in (${nw(outT)} together: ${named}), so equity funds' net inflow was ${nw(M.equity)}.` : "");
    } else { $("#spl-ch-sl").innerHTML = `<p class="spl-tiny">${esc(F.combinedWhy || "Two months of category figures are needed.")}</p>`; $("#spl-sl-cap").textContent = ""; }
    fillRow($("#spl-ch-eh"), (h) => lineChart($("#spl-ch-eh"), { labels: F.short, long: F.long, series: [{ n: "Equity funds", short: "Equity", v: F.equity }, { n: "Hybrid funds", short: "Hybrid", v: F.hybrid }], h }), 260);
    const last4 = (id) => byId[id].v.slice(-4);
    lineChart($("#spl-ch-smf"), { h: 240, labels: F.short.slice(-4), long: F.long.slice(-4), series: [{ n: "Small cap", short: "Small", v: last4("sc") }, { n: "Mid cap", short: "Mid", v: last4("mc") }, { n: "Flexi cap", short: "Flexi", v: last4("fc") }] });
    const st = [byId.thm, byId.sec].filter((c) => c.v[I] != null && P >= 0 && c.v[P] != null).map((c) => ({ id: c.id, n: c.n, t: c.t, s: c.v[P], o: c.v[I] }));
    if (st.length) dumbbell($("#spl-ch-st"), st, { rowH: 105 }); else $("#spl-ch-st").innerHTML = `<p class="spl-tiny">${esc(F.combinedWhy)}</p>`;
  }
  function drawSectors() { if (!SX) return; treemap($("#spl-ch-tm")); $("#spl-sside").innerHTML = sside(); $("#spl-sboard").innerHTML = sboard(); sectorCharts(); }
  function foldParts() {
    if (!isPhone()) return;
    const T = SX && SX.totals;
    const LINES = { "spl-health": F ? `${F.sip.measures.length} figures left blank, and why` : "Not loaded yet", "spl-moved": F && M.breadth != null ? `${M.breadth} of ${M.breadthOf} equity categories took in more than in ${pmoFull}` : "Category by category",
      "spl-sectors": T && T.aum != null ? `${lcr(T.aum / 1e5)} in ${T.n} funds, ${T.groups} groups` : "Not loaded yet", "spl-means": "In plain words" };
    NAV.slice(1).forEach(([id, label]) => {
      const el = doc.getElementById(id), head = el && (el.classList.contains("spl-shd") ? el : el.querySelector(".spl-shd")); if (!head) return;
      const body = doc.createElement("div"); body.className = "spl-fb"; body.id = id + "-body";
      while (head.nextSibling && !(head.nextSibling.nodeType === 1 && head.nextSibling.matches(".spl-shd, #spl-means, #spl-disc"))) body.appendChild(head.nextSibling);
      const open = opened.has(id), lead = head.querySelector("p"); if (lead) body.prepend(lead);
      head.insertAdjacentHTML("beforeend", `<button type="button" class="spl-fo" data-act="fold" data-v="${id}" aria-expanded="${open}" aria-controls="${body.id}" aria-label="${esc(label)}: ${esc(LINES[id])}"><small>${esc(LINES[id])}</small></button>`);
      head.classList.add("spl-foh"); body.hidden = !open; head.after(body);
    });
  }
  const openPart = (id) => { tourOpened.delete(id); if (isPhone() && !opened.has(id)) { opened.add(id); render(false); } };
  function render(anim = true) {
    readColours();
    const sy = win.scrollY;
    root.classList.toggle("spl-noanim", !anim || RM);
    root.innerHTML = view();
    foldParts();
    drawFlows(); drawSectors();
    if (anim) countUp(); else if (win.scrollY !== sy) win.scrollTo(0, sy);
    spy();
    lastW = root.clientWidth;
  }
  function redrawSectors() { const sy = win.scrollY; root.classList.add("spl-noanim"); readColours(); drawSectors(); $$("#spl-tmcard .spl-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === S.tm))); if (win.scrollY !== sy) win.scrollTo(0, sy); }
  function showSector(v) {
    if (S.pick === v) return; S.pick = v;
    $$(".spl-tm").forEach((g) => g.classList.toggle("spl-sel", g.dataset.v === v));
    const el = $("#spl-sside"); if (!el) return; el.classList.remove("spl-swap"); void el.offsetWidth; el.innerHTML = sside(); el.classList.add("spl-swap"); el.scrollTop = 0;
    $$("#spl-sboard tr[data-v]").forEach((r) => r.classList.toggle("spl-sel", r.dataset.v === v));
    $$(".spl-hb").forEach((g) => { const o = g.dataset.v === v; g.querySelector(".spl-rowbg").setAttribute("fill", o ? C.tint : "transparent"); g.querySelector(".spl-lab").classList.toggle("spl-on", o); });
  }
  function spy() {
    if (io) io.disconnect(); if (!win.IntersectionObserver) return;
    const links = $$(".spl-snav a");
    io = new win.IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) links.forEach((a) => a.classList.toggle("spl-on", a.dataset.nav === e.target.id)); }), { rootMargin: "-30% 0px -60% 0px" });
    NAV.forEach(([k]) => { const el = doc.getElementById(k); if (el) io.observe(el); });
  }
  const topGap = () => { const bar = $("#spl-bar0"); const t = parseFloat(win.getComputedStyle(host).getPropertyValue("--spl-top")) || 64; return t + (bar ? bar.offsetHeight : 52) + 12; };
  on(root, "click", (e) => {
    const a = e.target.closest(".spl-snav a");
    if (a) { e.preventDefault(); openPart(a.dataset.nav); const el = doc.getElementById(a.dataset.nav); if (el) win.scrollTo({ top: el.getBoundingClientRect().top + win.scrollY - topGap(), behavior: RM ? "auto" : "smooth" }); return; }
    const sp = e.target.closest("a[data-spa]");
    if (sp && opts.navigate && !e.metaKey && !e.ctrlKey && !e.shiftKey && e.button === 0) { e.preventDefault(); opts.navigate(sp.getAttribute("href")); return; }
    const t = e.target.closest("[data-act]"); if (!t) return; const act = t.dataset.act, v = t.dataset.v;
    if (act === "fold") { if (opened.has(v)) opened.delete(v); else opened.add(v); render(false); const b = $(`.spl-fo[data-v="${v}"]`); if (b) b.focus({ preventScroll: true }); }
    else if (act === "tour") startTour();
    else if (act === "tm") { S.tm = v; redrawSectors(); }
    else if (act === "spick" && t.classList.contains("spl-tm")) showSector(v);
    else if (act === "spick") { S.pick = v; redrawSectors(); const sd = $("#spl-sside"); const r = sd.getBoundingClientRect(); if (r.top < 0 || r.top > win.innerHeight - 120) { const c = $("#spl-tmcard"); win.scrollTo({ top: c.getBoundingClientRect().top + win.scrollY - topGap(), behavior: RM ? "auto" : "smooth" }); } }
    else if (act === "sort") { if (S.sort === v) S.dir *= -1; else { S.sort = v; S.dir = v === "s" || v === "ter" ? 1 : -1; } $("#spl-sboard").innerHTML = sboard(); const b = $(`#spl-sboard [data-v="${v}"]`); if (b) b.focus({ preventScroll: true }); }
  });

  // ------------------------------------------------------------------------------------------ the tour
  const TOUR = [
    { sel: "#spl-tldr", t: "Start here", x: "The month in three lines, with the AMFI month and the fund data date." },
    { sel: "#spl-bar0", t: "Five parts", x: "Jump to any part. This bar stays with you." },
    { sel: "#spl-groups", t: "Every number has an i", x: touchWords("Point at an i for a plain explanation.") },
    { sel: "#spl-hid", t: "Numbers most people miss", x: touchWords("Point at a card for its story.") },
    { sel: "#spl-c-sipna", t: "Where are the SIP figures?", x: "AMFI does not put them in its data file, so this page says so instead of guessing. The charts beside it tell the story from equity inflow and folios." },
    { sel: "#spl-tmcard", t: "Sector map", x: touchWords("Box size is money. Point at a box to see that sector's details.") },
    { sel: "#spl-schart", t: "Sector charts", x: touchWords("Size, returns, falls, SIP return, cost and launches. Point at any bar.") },
    { sel: "#spl-disc", t: "Sources", x: "Open for where every number comes from." },
  ];
  // Task #656: each step scrolls its target into view under the sticky strip, then ties the card to it (below, above when there is no room,
  // over its lower edge only when the target is taller than the screen); the page is dimmed around a ring on the target (lib/pageTour); the card
  // follows the target while the reader scrolls, and the tour closes once the target leaves the screen ("Take the tour" starts it again).
  const tourInset = (el) => (el.id === "spl-bar0" ? parseFloat(win.getComputedStyle(host).getPropertyValue("--spl-top")) || 64 : topGap() - 4);
  const tourRect = (el) => { const r = el.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, width: r.width, height: r.height }; };
  function tourPlace() {
    if (!tourOn || !tourEl) return;
    const r = tourRect(tourEl), inset = tourInset(tourEl), vw = win.innerWidth, vh = win.innerHeight;
    const p = placeTourCard(r, pop.offsetWidth, pop.offsetHeight, vw, vh, inset);
    pop.style.left = p.x + "px"; pop.style.top = p.y + "px"; pop.style.setProperty("--ax", p.ax + "px");
    pop.classList.toggle("spl-popup", p.side === "above"); pop.classList.toggle("spl-popin", p.side === "over");
    pop.dataset.side = p.side; pop.style.visibility = "";
    spot.show(r, vw, vh);
  }
  function tourCheck() {
    if (!tourOn || !tourEl) return;
    if (tourGone(tourRect(tourEl), win.innerHeight, tourInset(tourEl))) { endTour(); return; }
    tourPlace();
  }
  function tourFollow() {
    if (tourRaf) return;
    if (!win.requestAnimationFrame) { tourCheck(); return; }
    tourRaf = win.requestAnimationFrame(() => { tourRaf = 0; tourCheck(); });
  }
  // On a phone the tour opens the folded sections it walks through, and folds them again when it ends (task #660 F3: on a first visit "Skip tour" left
  // all of them open, 17 screens instead of 7). A section on the screen at that moment stays open, and so does one the reader opened.
  const shut = () => NAV.map(([k]) => k).filter((k) => k !== "spl-ov" && !opened.has(k));
  function foldAgain(el, sel) {
    if (!tourOpened.size) return;
    const top = el ? el.getBoundingClientRect().top : 0;
    const seen = (b) => { const r = b.getBoundingClientRect(); return r.bottom > 0 && r.top < win.innerHeight && r.bottom > r.top; };
    tourOpened.forEach((k) => { const body = doc.getElementById(k + "-body"); if (!body || !(body.contains(el) || seen(body))) opened.delete(k); });
    tourOpened.clear(); render(false);
    const now = el && $(sel), by = now ? now.getBoundingClientRect().top - top : 0;
    if (Math.abs(by) > 1) win.scrollTo(0, win.scrollY + by);   // what stood on the screen stays where it was
  }
  function startTour() { if (isPhone() && shut().length) { shut().forEach((k) => { opened.add(k); tourOpened.add(k); }); render(false); } tourSteps = TOUR.filter((s) => $(s.sel)); if (!tourSteps.length) return; tourOn = true; tourI = 0; hidePop(); tourStep(); }
  function tourStep() {
    $$(".spl-tour-hl").forEach((x) => x.classList.remove("spl-tour-hl")); const st = tourSteps[tourI]; const el = $(st.sel); el.classList.add("spl-tour-hl"); tourEl = el;
    if (stopWait) stopWait();
    pop.innerHTML = `<div class="spl-ph"><span class="spl-tstep">${tourI + 1} of ${tourSteps.length}</span><b>${esc(st.t)}</b><button type="button" class="spl-px" aria-label="Close tour">×</button></div><div>${st.x}</div>
  <div class="spl-tnav"><button type="button" class="spl-btn spl-sm" data-tour="skip">Skip tour</button><span class="spl-tdots">${tourSteps.map((_, i) => `<i class="${i === tourI ? "spl-on" : ""}"></i>`).join("")}</span>${tourI ? '<button type="button" class="spl-btn spl-sm" data-tour="back">Back</button>' : ""}<button type="button" class="spl-btn spl-sm spl-primary" data-tour="next">${tourI === tourSteps.length - 1 ? "Done" : "Next"}</button></div>`;
    pop.classList.add("spl-tour"); pop.setAttribute("aria-label", `Tour, step ${tourI + 1} of ${tourSteps.length}: ${st.t}`);
    pop.style.width = Math.min(340, win.innerWidth - 24) + "px"; pop.style.visibility = "hidden"; pop.hidden = false;
    const r = tourRect(el), inset = tourInset(el), vh = win.innerHeight, h = pop.offsetHeight;
    const show = () => { stopWait = null; tourMoving = false; if (!tourOn) return; tourPlace(); const nx = pop.querySelector("[data-tour=next]"); if (nx) nx.focus({ preventScroll: true }); };
    if (tourFits(r, h, vh, inset)) { show(); return; }
    const maxY = Math.max(0, doc.documentElement.scrollHeight - vh);
    tourMoving = true; spot.hide();
    win.scrollTo({ top: tourScrollY(win.scrollY, r, h, vh, inset, maxY), behavior: RM ? "auto" : "smooth" });
    stopWait = afterScroll(win, show);
  }
  function endTour() {
    const at = tourEl, sel = tourSteps[tourI] && tourSteps[tourI].sel;
    tourOn = false; tourMoving = false; tourEl = null; if (stopWait) { stopWait(); stopWait = null; }
    if (tourRaf && win.cancelAnimationFrame) win.cancelAnimationFrame(tourRaf); tourRaf = 0;
    $$(".spl-tour-hl").forEach((x) => x.classList.remove("spl-tour-hl")); spot.hide();
    pop.classList.remove("spl-tour", "spl-popin"); pop.style.visibility = ""; pop.removeAttribute("aria-label"); hidePop();
    foldAgain(at, sel);
  }

  // ------------------------------------------------------------------------------------------ theme and width
  const mo2 = win.MutationObserver ? new win.MutationObserver(() => render(false)) : null;
  if (mo2) mo2.observe(doc.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  let rz = 0;
  const ro = win.ResizeObserver ? new win.ResizeObserver(() => { win.clearTimeout(rz); rz = win.setTimeout(() => { if (Math.abs(root.clientWidth - lastW) < 4) return; render(false); }, 180); }) : null;
  if (ro) ro.observe(root);

  render(true);
  const TOUR_KEY = "finlit-sippulse-tour";
  if (opts.tour !== false) {
    let seen = true; try { seen = win.localStorage.getItem(TOUR_KEY) === "1"; } catch { seen = true; }
    if (!seen) later(() => { try { win.localStorage.setItem(TOUR_KEY, "1"); } catch { /* a private window: the tour simply shows again next time */ } startTour(); }, 1500);
  }
  return {
    startTour,
    destroy() {
      tourOpened.clear(); endTour(); spot.remove(); cleanups.forEach((f) => f()); timers.forEach((t) => win.clearTimeout(t)); win.clearTimeout(rz); win.clearTimeout(hovT);
      if (io) io.disconnect(); if (mo2) mo2.disconnect(); if (ro) ro.disconnect();
      host.replaceChildren(); host.classList.remove("spl");
    },
  };
}
