// Prebuilt screens on the Advanced stock screener with every /api/** call mocked (the contract of /api/screener/presets).
//   Task #659: at 1440 px no page may scroll sideways (All-rounders and List + chart included), and every list's table with its default columns fits
//   at 1440 px (C13; the columns of every list are in presets659.json, from the backend registry); at 390 px no page scrolls sideways.
//   node e2e/presets.mjs http://127.0.0.1:5199 /path/to/out
import { readFileSync } from "node:fs";
import { chromium } from "playwright";
const base = (process.argv[2] || "http://127.0.0.1:5199").replace(/\/$/, ""), out = process.argv[3] || ".";
const GOLD = { user: { id: "u", email: "g@x.in", name: "Gold", role: "investor", plan: "gold", verified: true, mfa: false, mfaOk: false }, plan: "gold", limits: { watchlist_lists: 50, watchlist_symbols: 1000, screens: 100, baskets: 100, compare: 4, holdings: 500 }, csrf: "t", showcase: [] };
const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined });
let bad = 0;
// Task #659 (C13): every list, its default columns, at 1440 px: the table box may not scroll sideways; at 1440 and 390 px the page may not.
const F = JSON.parse(readFileSync(new URL("./presets659.json", import.meta.url), "utf8"));
const LISTS = F.groups.flatMap((g) => g.lists.map((l) => ({ ...l, group: g.id })));
const colOf = (x) => { const [key, label, format, align, band] = Array.isArray(x) ? x : F.std[x]; return { key, label: key === "price" ? "Close (₹)" : label, format, align, ...(band ? { band } : {}) }; };
function cols659(l) {
  const cols = l.cols.map(colOf);
  if (l.kind === "gainers") return cols.map(({ band, ...c }) => c);
  if (cols.some((c) => c.key === "since_added_pct")) return cols;
  const extra = [{ key: "added_on", label: "Added", format: "date", align: "left", band: "On this list" }, { key: "since_added_pct", label: "Since added", format: "since", align: "right", band: "On this list" }];
  const at = cols.findIndex((c) => c.band === "This screen");
  return at < 0 ? cols.concat(extra) : [...cols.slice(0, at), ...extra, ...cols.slice(at)];
}
const SYMS = ["AMBUJACEM", "HINDZINC", "JINDALSTEL", "DRREDDY", "CANBK", "ETERNAL", "CUMMINSIND", "MOTHERSON", "M&M", "ASHOKLEY", "ONGC", "GODREJPROP", "SONATSOFTW", "PREMIERENE",
  "MOTILALOFS", "APLAPOLLO", "PERSISTENT", "GLENMARK", "TATACHEM", "ENDURANCE", "UNIONBANK", "RATNAVEER", "JKCEMENT", "BOSCHLTD", "KAYNES", "SYRMA", "COFORGE", "POLYCAB", "DIXON", "SIEMENS"];
const IND = ["Aerospace & Defense", "Pharmaceuticals & Biotechnology", "IT Software", "Electrical Equipment", "Cement & Cement Products", "Non-Ferrous Metals", "Capital Markets"];
const WORDS = ["Strong", "Healthy", "Average", "Weak", "Poor"], TREND = (v) => (v >= 60 ? "Strong uptrend" : v >= 20 ? "Uptrend" : v > -20 ? "Sideways" : v > -60 ? "Downtrend" : "Strong downtrend");
const SETUPS = ["Volatility contraction (VCP)", "Closed above the 52-week high, then eased back", "Daily base", "Consolidating above the 9 EMA"];
// a text column's words as the backend writes them: a pattern's status and how clean it is, a when, a theme or list name, else a short phrase
const textOf = (key, i) => (/status/.test(key) ? ["Forming", "Ready", "Triggered"][i % 3] : /clean/.test(key) ? ["Clean", "Fair", "Loose"][i % 3] : /theme|screen|list|from/.test(key)
  ? ["EMS and electronics", "Momentum leaders", "Pharmaceuticals & Biotechnology"][i % 3] : ["3 sessions ago", "3 (25% → 12% → 5%)", "Inside the range"][i % 3]);
function row659(l, cols, i) {
  const k = (n) => ((i + 1) * 37 + n * 11) % 100, sym = SYMS[i % SYMS.length], ind = IND[i % IND.length];
  const r = { symbol: sym, name: sym[0] + sym.slice(1).toLowerCase() + " Industries Limited", sector: ind, exchange: "NSE", badges: i % 9 === 6 ? ["Provisional"] : [], cls_industry: ind, cls_sector: "Capital Goods",
    market_cap: 120000 - i * 900, price: 1708.1 - i * 41.3, ret_1d: (i % 5) - 2.2, prism_final: 40 + (k(1) % 50), prism_status: i % 9 === 6 ? "PROVISIONAL" : "RATED",
    prism_fundamental: 30 + (k(2) % 60), prism_valuation: 20 + (k(3) % 70), prism_quality: 20 + (k(4) % 70), prism_risk: 20 + (k(5) % 70), prism_st_score: k(6) * 2 - 100, prism_lt_score: k(7) * 2 - 100,
    ret_3m: k(8) - 20.4, ret_6m: k(9) * 1.2 - 20.6, ret_1y: k(10) * 1.5 - 30.2, pct_from_high: (k(11) % 20) + 0.4, added_on: "2026-11-" + String(12 + (i % 15)), since_added_pct: k(12) * 0.4 - 10.3, bench_since_added_pct: 2.5,
    sr_industry: ind, sr_rank: 1 + (i % 40), sr_ranked: 59, sr_rotation: "Ahead and gaining · 3 wk", sr_corner: "ahead_gaining", sr_pulse: "Rising together", sr_pulse_code: "rising_together", sr_peer: ["Leader", "In line", "Laggard"][i % 3], sr_lead: i % 3 ? 0 : 1, sr_tailwinds: 2,
    verdict: ["Strong", "Good", "In line", "Weak", "Poor"][i % 5], verdict_rank: [5, 4, 3, 2, 1][i % 5], inst: 1.8, prism_month_ago: 38 + (k(1) % 50),
    // the merged backend's All-rounders fields (engine.ar_row): ar_fund the number it sorts on, its two lines, the screens it is on with their two lines
    ar_fund: 60 + (i % 30), ar_fund_lines: [`Safety index ${60 + (i % 30)} · Quality ${40 + (i % 50)}`, i % 4 ? "Debt to equity 0.12" : "Debt to equity not used (financial)"], ar_setups: SETUPS.slice(0, 1 + (i % 3)),
    ar_on: i % 2 ? [1] : [1, 3], ar_on_n: i % 2 ? 1 : 2, ar_on_lines: i % 2 ? ["1 of 4", "Screens 1"] : ["2 of 4", "Screens 1 · 3"] };
  r.prism_label = WORDS[Math.min(4, Math.floor((100 - r.prism_final) / 15))]; r.prism_st = TREND(r.prism_st_score); r.prism_lt = TREND(r.prism_lt_score);
  for (const c of cols) if (!(c.key in r)) r[c.key] = c.format === "score" ? 40 + (k(c.key.length) % 59) : ["pct", "since"].includes(c.format) ? k(c.key.length) * 0.6 - 10.4 : ["pct_down", "pctu"].includes(c.format) ? (k(3) % 15) + 0.5
    : c.format === "num0" ? k(c.key.length) % 40 : ["num1", "times"].includes(c.format) ? (k(c.key.length) % 30) + 0.5 : c.format === "num2" ? 1234.56 : c.format === "date" ? "2026-12-0" + (1 + (i % 9)) : c.format === "label" ? WORDS[i % 5]
    : c.format === "badge" ? r.badges : textOf(c.key, i);
  if (l.kind === "gainers") Object.assign(r, { rank: i + 1, position: i + 1, joined: "2026-12-0" + (1 + (i % 9)), screen: ["Momentum leaders", "Volatility contraction (VCP)", "Consistent growers (also Daily base, Flag)"][i % 3], closeJoined: 120.5, since: 30.4 - i, bench: 1.2, highest: 35.1 - i, stillOn: i % 3 ? "On the list" : "Left 5 Dec" });
  if (l.limit === 10 && i < 10) r.top = true;
  return r;
}
// one screen that needs the Nifty 500 is served as the backend does before that day's close is in (the last list kept, with `waiting`)
const WAITS = (l) => l.id === "combined-low-risk-leaders";
// a card as the list endpoint sends it (api._card): the words come from the registry through the fixture (cardText, chips, howItWorks, about, isNew,
// listText, meta with the All-rounders number and parts)
const card659 = (l, locked = false) => ({ id: l.id, name: l.name, group: l.group, count: l.blocked || locked ? null : 30, asOf: locked ? null : "2026-12-11", status: l.blocked ? "blocked" : "live",
  blockedReason: l.blocked ? "Coming soon" : null, chips: [], howItWorks: [], locked, tab: "advanced", kind: l.kind ?? "rules", top10: l.limit === 10, disclaimer: "A screen narrows a list. It is not a recommendation.",
  ...(l.keyCol ? { keyCol: l.keyCol } : {}), ...(l.card ?? {}), ...(locked ? { listText: null } : {}) });
const SESSIONS = { sessions: ["2026-12-11", "2026-12-10", "2026-12-09", "2026-12-08", "2026-12-05"].map((date, i) => ({ date, count: 30 - i, rulesUpdated: false, status: i ? "saved" : "latest" })) };
const MISSES = ["BLS", "IEX", "KALYANKJIL", "EICHERMOT", "TIPSMUSIC"].map((s, i) => ({ symbol: s, name: s + " Limited", failed: i % 2 ? ["Sales growth a year ago below 15%"] : ["No result filed this season"] }));
const THEMES = [{ industry: "Pharmaceuticals & Biotechnology", state: "in_play", b50: 43, rs3: 7.5, members: 81, leaders: SYMS.slice(0, 3) }, { industry: "Telecom equipment", state: "emerging", b50: 50, rs3: 41.9, members: 6, leaders: [SYMS[3]] },
  { industry: "Consumer durables", state: "closest", b50: 44, rs3: 14.1, members: 32, leaders: [] }];
/** The whole /api/** answer in the live shapes. `o.locked`: a Silver member (the cards locked); `o.empty`: list ids served with no company. */
async function mock659(ctx, o = {}) {
  await ctx.route("**/api/**", (route) => {
    const u = new URL(route.request().url()), p = u.pathname;
    const j = (b, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(b) });
    if (p.endsWith("/auth/me")) return j(o.locked ? { ...GOLD, plan: "silver", user: { ...GOLD.user, plan: "silver" } } : GOLD);
    if (p.endsWith("/screener/presets")) return j({ tab: "advanced", asOf: "2026-12-11", market: o.locked ? null : { median63: 6.4, line: 5, strong: true, asOf: "2026-12-11", counted: 812 }, groups: F.groups.map((g) => ({ id: g.id, name: g.name, featured: !!g.featured, isNew: !!g.isNew,
      ...(g.intro ? { intro: g.intro } : {}), ...(g.about ? { about: g.about } : {}), presets: g.lists.map((l) => card659({ ...l, group: g.id }, !!o.locked)) })) });
    if (/\/screener\/presets\/[^/]+\/history$/.test(p)) return j(SESSIONS);
    if (/\/screener\/presets\/[^/]+\/left$/.test(p)) return j({ left: [], counts: { on: 0, upto: 0, after: 0 }, first: "2026-11-11", date: "2026-12-11", mode: "on" });
    if (/\/screener\/presets\/[^/]+\/prices$/.test(p)) return j({ range: u.searchParams.get("range") || "6M", series: {} });
    const m = /\/screener\/presets\/([^/]+)$/.exec(p);
    if (m) {
      const l = LISTS.find((x) => x.id === m[1]); if (!l) return j({ status: "not_found" }, 404);
      const none = (o.empty ?? []).includes(l.id), cols = cols659(l), all = none ? [] : Array.from({ length: 30 }, (_, i) => row659(l, cols, i)), off = Number(u.searchParams.get("offset") || 0), lim = Number(u.searchParams.get("limit") || 25), rows = all.slice(off, off + lim);
      return j({ ...card659(l), count: all.length, ...(none ? { count: 0, closestMisses: MISSES, emptyText: "No company meets every rule today.", listText: l.group === "combined" ? "0 pass · new list" : undefined } : {}),
        ...(l.kind === "themes" && !none ? { themes: THEMES } : {}), ...(l.group === "combined" && !none ? { listText: "30 pass · new list" } : {}), shown: rows.length, disclaimer: "A screen narrows a list. It is not a recommendation.", columns: cols, rows, pageSize: 25, offset: off, limit: lim, available: all.length, filtered: all.length, hasMore: off + rows.length < all.length,
        list: l.kind === "gainers" ? null : { date: "2026-12-11", latest: "2026-12-11", count: all.length, joined: 2, left: 1, prev: "2026-12-10", first: "2026-11-11", rulesUpdated: false }, ...(l.ownSector ? { ownSector: l.ownSector } : {}),
        ...(l.kind === "gainers" ? {} : { dataDates: { prices: "2026-12-11", setups: "2026-12-11", sectors: "2026-12-11", rotation: "2026-12-05", prism: "2026-12-11", nifty500: WAITS(l) ? null : "2026-12-11" } }),
        ...(l.group === "combined" || l.id === "sector-strong-healthy" ? { nifty500_6m: WAITS(l) ? null : 12.4, nifty500Day: WAITS(l) ? null : "2026-12-11" } : {}),
        ...(WAITS(l) ? { waiting: "Waiting for today's Nifty 500 close" } : {}),
        facets: { sizes: { Large: 12, Mid: 10, Small: 8 }, sectors: [], macros: [["Industrials", 9], ["Financial Services", 7]], nsecs: [], industries: IND.map((x, i) => [x, 7 - i]),
          ratings: { strong: 6, healthy: 12, average: 8, weak: 3, poor: 1, notrated: 0 }, trend: { st: { su: 5, u: 9, s: 8, d: 5, sd: 3 }, lt: { su: 6, u: 10, s: 7, d: 4, sd: 3 } }, strong: 6, new: 2, ahead: 12, fno: 9, liquid: 20, nse: 30, bse: 0, sag: 4, plead: 7 } });
    }
    if (p.endsWith("/me/state")) return j({ watchlist: { lists: [] }, portfolio: { holdings: [] }, screens: [], prefs: {} });
    if (p.endsWith("/stocks/search-index")) return j({ rows: [], sectors: [], mc: [] });
    if (p.endsWith("/prism/scores")) return j({ scores: {} });
    if (p.endsWith("/features")) return j({ flags: { p1_track: true, p1_listchart: true } });      // the Track record and List + chart switches, as live
    return j(/notifications|alerts|indices|companies/.test(p) ? [] : {});
  });
}
// The page's shots, every one from the live answer shapes above (Gold member, the switches on, all the groups the list endpoint sends, each list's
// own columns and words). C11/C13: the header groups and default columns; A1: the group names; B7: the tools row; the date bar and the view switch;
// SPEC-all-rounders 4: the All-rounders table at 1440, cards under 640 px.
const shots = [["momentum", "?preset=momentum-leaders"], ["themes", "?preset=sector-themes"], ["empty", "?preset=fresh-results"], ["panel", ""],
  ["growers-chips", "?preset=consistent-growers&chip=fast-growers"], ["invalid", "?preset=nope"], ["all-rounders", "?preset=combined-quality-momentum"],
  ["all-rounders-4", "?preset=combined-strong-results-setup"], ["list-chart", "?preset=momentum-leaders&view=list"]];
for (const [w, h, n] of [[1440, 1000, "1440"], [1280, 1000, "1280"], [950, 1000, "950"], [390, 900, "390"]]) for (const theme of ["light", "dark"]) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h } });
  await ctx.addInitScript((t) => { try { localStorage.setItem("finlit-theme", t); localStorage.setItem("finlit-screen-view", "table"); } catch {} }, theme);
  await mock659(ctx, { empty: ["fresh-results"] });
  await ctx.route(/logo\.dev|\.(png|jpe?g|webp)(\?|$)/, (r) => r.abort());
  for (const [name, q] of shots) {
    const p = await ctx.newPage();
    p.on("pageerror", (e) => { bad++; console.log("PAGEERROR", name, String(e).slice(0, 300)); });
    await p.goto(base + "/advanced-score-screener" + q, { waitUntil: "networkidle" }); await p.waitForFunction(() => !document.getElementById("ll-boot"), null, { timeout: 8000 }).catch(() => {}); await p.waitForTimeout(600);
    const ov = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (ov > 1) { bad++; console.log("OVERFLOW", name, n, theme, ov); }
    if (theme === "light") {          // what each shot must show (PAGE-CHANGES A-F, SPEC-all-rounders 4)
      const c = await p.evaluate(() => {
        const txt = (sel) => [...document.querySelectorAll(sel)].map((e) => e.textContent.replace(/\s+/g, " ").trim());
        const vis = (e) => !!e && e.getBoundingClientRect().height > 0 && getComputedStyle(e).display !== "none";
        const t = document.querySelector("table.psx3-t");
        return { groups: txt(".rms-tabs [role=tab]").map((x) => x.replace(/\d+|new/gi, "").trim()), bands: t ? txt("table.psx3-t tr.psx3-g th").filter(Boolean) : [], heads: t ? txt("table.psx3-t tr.psx3-c th button[aria-label^='Sort by']").map((x) => x.replace(/[↕▲▼]/g, "").trim()) : [],
          table: vis(t), fold: !!document.querySelector("table.psx3-t .fl-fold"),
          tools: txt(".psx3-tools button, .psx3-tools input").join(" | "), views: txt(".psx-views button").join(" | "), date: !!document.querySelector("[aria-label='List as on']"),
          strip: txt(".fl-arsum")[0] ?? null, meta: txt(".fl-armeta, .psx-meta")[0] ?? null, cards: [...document.querySelectorAll(".fl-arcards li")].filter(vis).length, showAll: txt(".fl-arcards button").join(" | "), h2: txt(".psx-screen h2, h2")[1] ?? null };
      });
      console.log("SHOT", name, n, JSON.stringify(c));
    }
    await p.screenshot({ path: `${out}/${name}-${n}-${theme}.png`, fullPage: true });
    await p.close();
  }
  await ctx.close();
}
{ const ctx = await browser.newContext({ viewport: { width: 1280, height: 1000 } }); await mock659(ctx, { locked: true }); const p = await ctx.newPage(); await p.goto(base + "/advanced-score-screener", { waitUntil: "networkidle" }); await p.waitForFunction(() => !document.getElementById("ll-boot"), null, { timeout: 8000 }).catch(() => {}); await p.waitForTimeout(500); await p.screenshot({ path: `${out}/locked-1280-light.png`, fullPage: true }); await ctx.close(); }

for (const [w, h] of [[1440, 1000], [390, 900]]) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h } });
  await ctx.addInitScript(() => { try { localStorage.setItem("finlit-screen-view", "table"); } catch {} });
  await mock659(ctx);
  await ctx.route(/logo\.dev|\.(png|jpe?g|webp)(\?|$)/, (r) => r.abort());
  const p = await ctx.newPage();
  p.on("pageerror", (e) => { bad++; console.log("PAGEERROR", w, String(e).slice(0, 300)); });
  for (const l of LISTS.filter((x) => !x.blocked)) {
    await p.goto(`${base}/advanced-score-screener?preset=${l.id}`, { waitUntil: "networkidle" });
    await p.waitForSelector(".psx3-tw table.psx3-t", { timeout: 15000 }).catch(() => {});      // the table itself (a loading state matched before, now and then)
    await p.waitForTimeout(300);
    const measure = () => p.evaluate(() => { const b = document.querySelector(".psx3-tw"), d = document.documentElement; return { t: b ? b.scrollWidth - b.clientWidth : null, pg: d.scrollWidth - d.clientWidth }; });
    let m = await measure();
    if (m.t === null) {        // say what the page showed, then load it once more (a slow first load on a busy machine)
      console.log("NO TABLE YET", l.id, w, JSON.stringify(await p.evaluate(() => document.querySelector(".psx-screen")?.textContent.replace(/\s+/g, " ").slice(0, 200) ?? document.body.textContent.replace(/\s+/g, " ").slice(0, 200))));
      await p.screenshot({ path: `${out}/notable-${l.id}-${w}.png` });
      await p.reload({ waitUntil: "networkidle" }); await p.waitForSelector(".psx3-tw table.psx3-t", { timeout: 15000 }).catch(() => {}); await p.waitForTimeout(300);
      m = await measure();
    }
    if (m.t === null) { bad++; console.log("NO TABLE", l.id, w); }
    if (w === 1440 && m.t > 0) { bad++; console.log("TABLE OVERFLOW", l.id, w, m.t); }
    if (m.pg > 1) { bad++; console.log("PAGE OVERFLOW", l.id, w, m.pg); }
    if (process.env.ALL) console.log(l.id, w, "table", m.t, "page", m.pg);
    if (WAITS(l)) {          // SPEC-all-rounders 7: the waiting note is on the page, and a shot of it
      const n = await p.locator(".fl-wait").count();
      if (n !== 1) { bad++; console.log("NO WAITING NOTE", l.id, w); }
      await p.waitForFunction(() => !document.getElementById("ll-boot"), null, { timeout: 8000 }).catch(() => {});
      await p.locator(".fl-wait").scrollIntoViewIfNeeded().catch(() => {}); await p.waitForTimeout(300);
      await p.screenshot({ path: `${out}/waiting-${w}.png` });
    }
  }
  await ctx.close();
}

// Task #659, the screener rows task #660 left to us, on a phone (390 px, touch) and at 1440 px, light and dark:
//   09-s5   List + chart: the list comes first; a tap on a company opens its chart as a sheet
//   09-s3   the list's head: no two labels overlap, none is cut, each 14 characters or less
//   09-s35  More filters is a bottom sheet inside the screen
//   09-s14  Prism from 60 to 20 says "From must be lower than To"
//   09-ph1, 09-s36  every i on the page opens its note on screen; on a phone as a bottom sheet
const NOTE = ".psx-ip, .p1-ip, .fl-tip, .pop:not([hidden])";
for (const [w, h] of [[390, 844], [1440, 900]]) for (const theme of ["light", "dark"]) {
  const phone = w < 700, ctx = await browser.newContext({ viewport: { width: w, height: h }, hasTouch: phone, isMobile: phone });
  await ctx.addInitScript((t) => { try { localStorage.setItem("finlit-theme", t); } catch {} }, theme);
  await mock659(ctx);
  await ctx.route(/logo\.dev|\.(png|jpe?g|webp)(\?|$)/, (r) => r.abort());
  const p = await ctx.newPage(), fail = (...a) => { bad++; console.log("FAIL", w, theme, ...a); };
  const go = async (q) => { await p.goto(`${base}/advanced-score-screener${q}`, { waitUntil: "networkidle" }); await p.waitForFunction(() => !document.getElementById("ll-boot"), null, { timeout: 8000 }).catch(() => {}); await p.waitForTimeout(600); };
  const inView = (r) => r.left >= -1 && r.top >= -1 && r.right <= w + 1 && r.bottom <= h + 1;
  if (phone) {
    await go("?preset=strong-results&view=list");
    const o = await p.evaluate(() => { const l = document.querySelector(".p1lc-list"), c = document.querySelector(".p1lc-cp"); const ch = c && c.getBoundingClientRect().height > 0;
      return { list: !!l, chartAbove: !!(l && ch && c.getBoundingClientRect().top < l.getBoundingClientRect().top) }; });
    if (!o.list || o.chartAbove) fail("09-s5 the list is not first", JSON.stringify(o));
    await p.locator(".p1lc-row").first().tap();
    await p.waitForTimeout(700);
    if (!(await p.evaluate(() => [...document.querySelectorAll("aside.cp:not(.cp-inline)")].some((e) => e.getBoundingClientRect().height > 0 && getComputedStyle(e).position === "fixed")))) fail("09-s5 a tap opens no chart sheet");
    await p.screenshot({ path: `${out}/phone-s5-chart-sheet-${theme}.png` });
    for (const id of ["setup-breakout-pullback", "strong-results", "pattern-big_reversal"]) {
      await go(`?preset=${id}&view=list`);
      const hd = await p.evaluate(() => [...document.querySelectorAll(".p1lc-h span")].filter((s) => !s.children.length && s.textContent.trim()).map((s) => { const r = s.getBoundingClientRect(); return { t: s.textContent.trim(), l: r.left, r: r.right, cut: s.scrollWidth > s.clientWidth + 1 || s.scrollHeight > s.clientHeight + 1 }; }));
      if (!hd.length) fail("09-s3 no list head", id);
      hd.forEach((x, i) => { if (i && x.l < hd[i - 1].r - 1) fail("09-s3 overlap", id, hd[i - 1].t, x.t); if (x.cut) fail("09-s3 cut", id, x.t); if (x.t.length > 14) fail("09-s3 over 14", id, x.t); });
      await p.screenshot({ path: `${out}/phone-s3-${id}-${theme}.png` });
    }
    await go("?preset=momentum-leaders");
    await p.getByRole("button", { name: /^Filters/ }).first().tap(); await p.waitForTimeout(200);     // task #659 (fault 64): one Filters button on a phone
    await p.getByRole("button", { name: /More filters/ }).first().tap(); await p.waitForTimeout(400);
    const sh = await p.evaluate(() => { const e = [...document.querySelectorAll(".psx3-ddp")].find((x) => getComputedStyle(x).display !== "none"); if (!e) return null; const r = e.getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, pos: getComputedStyle(e).position }; });
    if (!sh || sh.pos !== "fixed" || !inView(sh) || Math.abs(sh.bottom - h) > 1) fail("09-s35 More filters is not a bottom sheet that fits", JSON.stringify(sh));
    await p.screenshot({ path: `${out}/phone-s35-more-filters-${theme}.png` });
    await p.keyboard.press("Escape");
    await p.getByRole("button", { name: /^Prism score/ }).first().tap(); await p.waitForTimeout(300);
    await p.getByLabel("Prism Fundamental from").fill("60"); await p.getByLabel("Prism Fundamental to").fill("20"); await p.waitForTimeout(300);
    if (!(await p.getByText("From must be lower than To").count())) fail("09-s14 no message for 60 to 20");
    await p.keyboard.press("Escape");
  }
  for (const id of ["sector-turning-up", "momentum-leaders"]) {
    await go(`?preset=${id}`);
    const bs = p.locator('button.psx-i, button.p1-i'), n = await bs.count();
    let seen = 0;
    for (let k = 0; k < n; k++) {
      const b = bs.nth(k), label = await b.getAttribute("aria-label");
      if (!(await b.isVisible())) continue;
      await b.evaluate((el) => el.scrollIntoView({ block: "center" }));      // clear of the phone's bottom bar and the stuck header
      await b.evaluate((el) => { const box = el.closest(".psx3-tw"); if (!box) return; const r = el.getBoundingClientRect(), br = box.getBoundingClientRect(); box.scrollLeft += r.left - (br.left + br.width * 0.6); });
      await p.waitForTimeout(120);
      if (phone) await b.tap(); else await b.click();
      await p.waitForTimeout(250);
      const pop = await p.evaluate((sel) => { const e = [...document.querySelectorAll(sel)].filter((x) => { const cs = getComputedStyle(x), r = x.getBoundingClientRect(); return cs.display !== "none" && r.height > 0 && (cs.position === "absolute" || cs.position === "fixed"); }).pop();
        if (!e) return null; const r = e.getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, pos: getComputedStyle(e).position }; }, NOTE);
      if (!pop) fail("09-ph1 no note", id, label);
      else { seen++; if (!inView(pop)) fail("09-ph1 note off screen", id, label, JSON.stringify(pop)); if (phone && !(pop.pos === "fixed" && h - pop.bottom <= 9)) fail("09-s36 not a bottom sheet", id, label, JSON.stringify(pop)); }
      if (phone && k < 2) await p.screenshot({ path: `${out}/phone-s36-${id}-${k}-${theme}.png` });
      await p.keyboard.press("Escape"); await p.waitForTimeout(120);
    }
    console.log("09-ph1", id, w, theme, "notes", seen, "of", n);
  }
  await ctx.close();
}
await browser.close();
console.log(bad ? "PROBLEMS " + bad : "ok");
