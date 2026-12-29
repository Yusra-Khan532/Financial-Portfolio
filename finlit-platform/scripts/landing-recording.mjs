// Task #598: what the landing page's recordings share, the product tour (record-home-tour.mjs) and the tool clips (record-tool-clips.mjs).
// The browser is signed in as a Gold member who is NOT an administrator (GET /api/auth/me is answered here), so no admin controls, job alerts or
// "new version" notices appear (the version check is not answered either). Every other /api call goes to https://finlitventures.com, so the figures
// are the live site's, cached in <work-dir>/cache so a page loads the same way twice. Answers that need a member session are filled from the repo's
// saved figures unless FINLIT_COOKIE is set (a Gold member's session cookie, read from the environment, never stored): then they go live too.
//   - the FinLit Prism report for RELIANCE: frontend/src/lib/__fixtures__/prismReliance.json
//   - the equity portfolio (12 shares, buy prices about 10% under the day's close): the pack's sample, frontend/src/portfolio/__fixtures__/sample_12.json
//   - Sector Pulse and Sector Rotation (Gold only): the site's own saved nightly outputs in frontend/public/demo (sectors-board.json, rotation-map.json,
//     sector-history.json), the same files the demo build shows; their dates are printed on the pages
//   - All my investments: frontend/public/demo/my-investments.json (sample lists, worked out by the server's own calculation)
// A drawn cursor (the headless browser draws none) and, for the tour, a caption per section are added on top of the page.
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";

const require = createRequire(import.meta.url);
export const { chromium } = require(process.env.PLAYWRIGHT_PATH || "playwright");
export const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
export const FE = path.join(ROOT, "frontend");
export const FFMPEG = process.env.FFMPEG || "ffmpeg";
const LIVE = "https://finlitventures.com";
const COOKIE = process.env.FINLIT_COOKIE || "";
const DEMO = path.join(FE, "public/demo");

// ------------------------------------------------------------------------------------------------ the API answers
const ME = { user: { id: "u-tour", email: "member@example.com", name: "Member", role: "investor", plan: "gold", verified: true, mfa: false, mfaOk: false },
  plan: "gold", limits: { watchlist_lists: 50, watchlist_symbols: 1000, screens: 100, baskets: 100, compare: 4, holdings: 500, mf_holdings: 500, etf_holdings: 15, earnings_calls_per_month: 5 },
  csrf: "c", showcase: ["RELIANCE"], prismReportsPerDay: null };
const PRISM = JSON.parse(fs.readFileSync(path.join(FE, "src/lib/__fixtures__/prismReliance.json"), "utf8"));
const SAMPLE = JSON.parse(fs.readFileSync(path.join(FE, "src/portfolio/__fixtures__/sample_12.json"), "utf8"));
const META = SAMPLE.inputs.meta, SYMS = Object.keys(META);
const SAVED = { "/api/sectors": "sectors-board.json", "/api/sector-history": "sector-history.json", "/api/rotation": "rotation-map.json" };

const EMPTY_MF = { plan: "gold", scoreLocked: false, limit: 500, count: 0, dataDate: null, holdings: [], sold: [],
  summary: { funds: 0, valued: 0, withCost: 0, gainFunds: 0, invested: null, current: null, gain: null, gainPct: null, navFrom: null, navTo: null, notes: [], xirr: null, xirrFunds: 0, xirrWhy: null, score: { locked: false, value: null, label: null, why: null } },
  allocation: { byCategory: [], byAmc: [] }, concentration: { level: null, text: "", top1Pct: null, top3Pct: null }, disclaimer: "Information only, not investment advice.", scoreDisclaimer: "" };

let WORK = null;
const keyFile = (k) => path.join(WORK, "cache", Buffer.from(k).toString("base64url").slice(0, 200) + ".json");
async function live(route, key) {
  const f = keyFile(key);
  let saved = null;
  try { saved = fs.readFileSync(f, "utf8"); } catch (e) { if (e.code !== "ENOENT") throw e; }   // read once, no separate exists check
  if (saved) { const c = JSON.parse(saved); return { status: c.status, ct: c.ct, body: Buffer.from(c.b64, "base64") }; }
  const req = route.request();
  const r = await route.fetch({ url: LIVE + key, timeout: 90000, headers: COOKIE ? { ...req.headers(), cookie: COOKIE } : undefined });
  const body = await r.body();
  const c = { status: r.status(), ct: r.headers()["content-type"] || "application/json", b64: body.toString("base64") };
  if (r.status() < 500 && req.method() === "GET") fs.writeFileSync(f, JSON.stringify(c));
  return { status: c.status, ct: c.ct, body };
}
let UNI = null;
async function universe(route) { if (!UNI) { const r = await live(route, "/api/screener/universe"); UNI = new Map(JSON.parse(r.body.toString()).rows.map((x) => [x.symbol, x])); } return UNI; }
const fig = (v) => ({ value: v ?? null });
const band = (v) => (v >= 80 ? "STRONG" : v >= 65 ? "HEALTHY" : v >= 50 ? "AVERAGE" : v >= 35 ? "WEAK" : "POOR");
const notLoaded = { available: false, why: "Not loaded for this view.", period: null, periodEnd: null };
function ready(s, u) {
  const m = META[s] || {}, x = u.get(s) || {}, p = m.prism;
  return { symbol: s, status: "ready", name: x.name || m.name, sector: x.sector || m.sector, industry: x.nse_industry || m.sector, isBank: false, basis: "consolidated", reportAt: x.scored_at || null,
    price: x.price ?? null, changePct: x.change_pct ?? null, priceAsOf: null, marketCapCr: x.market_cap ?? m.mcap_cr,
    ratios: { pe: fig(x.pe), pb: fig(x.pb), roe: fig(x.roe), dividend_yield: fig(x.dividend_yield), debt_to_equity: fig(x.debt_to_equity) },
    financials: { year: notLoaded, quarter: notLoaded },
    prism: p ? { state: "rated", final: p.final, label: band(p.final), status: "RATED", parts: { fundamental: p.growth_profitability, valuation: p.valuation, quality: p.quality, risk: p.risk }, shortTerm: null, longTerm: null, at: SAMPLE.page.to, reason: null }
      : { state: "not_rated", final: null, label: null, status: null, parts: null, shortTerm: null, longTerm: null, at: null, reason: "Not rated yet." } };
}
let STATE = null;
async function memberState(route) {
  if (STATE) return STATE;
  const u = await universe(route), qty = [40, 25, 30, 18, 22, 12, 15, 35, 20, 10, 8, 30];
  STATE = { portfolio: { holdings: SYMS.map((s, i) => ({ id: "h" + i, symbol: s, qty: qty[i % qty.length], price: u.get(s)?.price ? Math.round(u.get(s).price * 0.9) : 0, date: "2025-11-20", owned: true })) },
    watchlist: { lists: [{ id: "w1", name: "My watchlist", symbols: SYMS.slice(0, 8) }] }, screens: [], prefs: {} };
  return STATE;
}
const json = (route, o, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(o) });
const file = (route, f) => route.fulfill({ status: 200, contentType: "application/json", body: fs.readFileSync(path.join(DEMO, f)) });

export const SITE = LIVE;   // pages are opened at the live address, so links and addresses on them read https://finlitventures.com
/** Routes the context's requests to https://finlitventures.com: pages and files come from the local build at `local` (vite preview), /api calls are
 *  answered as described above; `work` holds the cache. Open the context with serviceWorkers: "block". */
export async function prepare(ctx, theme, work, local, plan = "gold") {
  WORK = work; fs.mkdirSync(path.join(WORK, "cache"), { recursive: true });
  const base = local.replace(/\/$/, "");
  await ctx.addInitScript((t) => { try { localStorage.setItem("finlit-theme", t); sessionStorage.setItem("finlit-splash", "1"); } catch { /* none */ }
    Object.defineProperty(navigator, "globalPrivacyControl", { value: true }); }, theme);   // analytics declined (lib/analytics.ts), so no cookie banner
  await ctx.route((url) => url.hostname === "finlitventures.com", async (route) => {
    const req = route.request(), u = new URL(req.url()), p = u.pathname;
    if (!p.startsWith("/api/")) {
      if (p === "/version.json") return route.fulfill({ status: 404, body: "" });   // no "new version" bar
      try { return route.fulfill({ response: await route.fetch({ url: base + p + u.search }) }); } catch { return route.fulfill({ status: 503, body: "" }); }
    }
    try {
      if (p === "/api/auth/me") return json(route, { ...ME, plan, user: { ...ME.user, plan } });
      if (p.startsWith("/api/visits")) return route.fulfill({ status: 204, body: "" });
      if (!COOKIE) {
        if (p === "/api/me/state") return json(route, req.method() === "GET" ? await memberState(route) : { ok: true });
        if (p === "/api/me/prefs") return json(route, {});
        if (p === "/api/forum/me") { const r = JSON.parse((await live(route, p)).body.toString());   // the live rules, as a member of the plan's board
          const board = plan === "platinum" ? "gold" : plan;   // one board for Gold and Platinum (forum.board_of), so its name is never missing
          return json(route, { ...r, signedIn: true, plan: board, board, handle: "member", canPost: true }); }
        if (p === "/api/screener/baskets" && req.method() === "GET") return json(route, { baskets: [], max: 100, plan });
        if (p === "/api/me/companies") return json(route, { companies: [] });
        if (p === "/api/alerts") return json(route, { alerts: [], limit: 100 });
        if (p.startsWith("/api/notifications")) return json(route, { notifications: [], unread: 0 });
        if (p === "/api/prism/reports/latest" && u.searchParams.get("symbol") === "RELIANCE") return json(route, u.searchParams.get("view") === "summary" ? { summary: null } : PRISM);
        if (p === "/api/prism/history") return json(route, { symbol: u.searchParams.get("symbol"), statement: u.searchParams.get("statement"), points: [] });
        if (p === "/api/portfolio/overview") { const b = JSON.parse(req.postData() || "{}"), uni = await universe(route);
          return json(route, { model: "prism", plan: "gold", count: b.symbols.length, holdings: b.symbols.map((s) => ready(s, uni)), disclaimer: "Information only, not investment advice." }); }
        if (p === "/api/portfolio/page") return json(route, { week: SAMPLE.page.to, symbols: SYMS, unknown: [], noPrices: [], page: SAMPLE.page,
          meta: Object.fromEntries(SYMS.map((s) => [s, { name: META[s].name, sector: META[s].sector, size: META[s].size, mcap_cr: META[s].mcap_cr }])), styleTilt: null });
        if (SAVED[p] && u.searchParams.get("show") !== "sectors") return file(route, SAVED[p]);
        if (p === "/api/sectors/status") return json(route, { sectorsViewLoaded: false });
        if (p === "/api/me/all-investments") return file(route, "my-investments.json");
        // the fund and ETF portfolios hold a member's own lists, which the repo has no saved copy of: they are shown as a new member sees them, empty
        if (p === "/api/me/mf-portfolio") return json(route, EMPTY_MF);
        if (p === "/api/me/etf-portfolio") return json(route, { plan, limit: 15, count: 0, items: [], basis: "value", repeats: [], asOf: null, disclaimer: "Information only, not investment advice." });
        if (p === "/api/me/mf-portfolio/book") return json(route, { portfolios: [{ id: "default", name: "My funds" }], lots: [], names: [] });
        if (p === "/api/me/etf-portfolio/book") return json(route, { portfolios: [{ id: "default", name: "My ETFs" }], lots: [], names: [] });
        if (p === "/api/stress/quick-picks") return json(route, { picks: [{ symbol: "ASIANPAINT", name: "Asian Paints" }] });
        if (p === "/api/stress/ASIANPAINT/page") return file(route, "stress-page.json");   // the site's stored Stress Lab page of Asian Paints
        if (/^\/api\/stress\/ASIANPAINT\/peer$/.test(p)) return json(route, { symbol: "ASIANPAINT", peer: null, peers: [] });
      }
      // a few read-only POSTs answer a visitor too (the screener's query, a comparison's spread): those go live; any other change is refused
      if (req.method() !== "GET" && !COOKIE && !/^\/api\/(screener\/query|screener\/ql\/(validate|run)|diversification|advanced\/cross)$/.test(p)) return json(route, { detail: { status: "auth_required" } }, 401);
      const r = req.method() === "GET" ? await live(route, p + u.search) : await route.fetch({ url: LIVE + p + u.search, timeout: 90000 }).then(async (x) => ({ status: x.status(), ct: x.headers()["content-type"] || "application/json", body: await x.body() }));
      return route.fulfill({ status: r.status, contentType: r.ct, body: r.body });
    } catch { return route.fulfill({ status: 503, body: "" }); }
  });
}

// ------------------------------------------------------------------------------------------------ the cursor and the captions, drawn in the page
export const OVERLAY = () => {
  const css = `
  .upd, .toast, .toasts { display: none !important; }
  #tour-cur { position: fixed; left: 0; top: 0; width: 22px; height: 22px; z-index: 2147483647; pointer-events: none; transform: translate(-100px, -100px); transition: none; }
  #tour-cur svg { display: block; filter: drop-shadow(0 1px 2px rgba(0,0,0,.35)); }
  .tour-ring { position: fixed; width: 34px; height: 34px; margin: -17px 0 0 -17px; border-radius: 50%; border: 2px solid var(--gold, #7a5b16); z-index: 2147483646; pointer-events: none; animation: tour-ring .6s ease-out forwards; }
  @keyframes tour-ring { from { transform: scale(.4); opacity: .9; } to { transform: scale(1.4); opacity: 0; } }
  #tour-cap { position: fixed; left: 24px; top: ${810 - 24 - 74}px; z-index: 2147483645; pointer-events: none; display: flex; align-items: center; gap: 14px; padding: 12px 20px 12px 12px; min-height: 74px; box-sizing: border-box;
    background: var(--s1); border: 1px solid var(--border); border-radius: var(--r-card, 18px); box-shadow: 0 18px 40px -22px rgba(35, 32, 24, .45); color: var(--text); font-family: var(--sans, Inter, sans-serif); }
  #tour-cap i { font-style: normal; display: grid; place-items: center; width: 34px; height: 34px; border-radius: 50%; background: var(--ui-on-bg, #1c1a15); color: var(--ui-on-fg, #fdfbf6); font-weight: 600; font-size: 15px; }
  #tour-cap b { display: block; font: 500 22px/1.2 var(--serif, Georgia, serif); }
  #tour-cap span { display: block; font-size: 14px; color: var(--muted); margin-top: 2px; }
  #tour-end { position: fixed; left: 0; top: 0; width: 100vw; height: 810px; z-index: 2147483640; background: var(--bg); display: grid; place-content: center; justify-items: center; text-align: center; gap: 18px; }
  #tour-end img { height: 64px; width: auto; }
  #tour-end h2 { margin: 0; color: var(--text); }
  #tour-end h2 em { color: var(--gold); }
  #tour-end p { margin: 0; color: var(--muted); font-size: var(--fs-16, 16px); }`;
  const add = () => {
    const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
    const c = document.createElement("div"); c.id = "tour-cur";
    c.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24"><path d="M4 2l15 11.2-6.6.9 3.9 7.4-2.6 1.4-3.9-7.5L4 20z" fill="#fff" stroke="#1c1a15" stroke-width="1.4" stroke-linejoin="round"/></svg>';
    document.body.appendChild(c);
    addEventListener("mousemove", (e) => { c.style.transform = `translate(${e.clientX - 3}px, ${e.clientY - 2}px)`; }, true);
    addEventListener("mousedown", (e) => { const r = document.createElement("div"); r.className = "tour-ring"; r.style.left = e.clientX + "px"; r.style.top = e.clientY + "px"; document.body.appendChild(r); setTimeout(() => r.remove(), 700); }, true);
  };
  if (document.body) add(); else document.addEventListener("DOMContentLoaded", add);
};

// ------------------------------------------------------------------------------------------------ moving about the page
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let mouse = { x: 720, y: 450 };
export async function moveTo(page, x, y, ms = 650) {
  const from = { ...mouse }, t0 = Date.now();   // timed by the clock, so a slow step never stretches the move
  for (;;) { const t = Math.min(1, (Date.now() - t0) / ms), e = t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    await page.mouse.move(from.x + (x - from.x) * e, from.y + (y - from.y) * e); if (t >= 1) break; await sleep(14); }
  mouse = { x, y };
}
export async function hover(page, loc, ms = 650, dx = 0.5, dy = 0.5) {
  const b = await loc.boundingBox({ timeout: 3000 }).catch(() => null);
  if (!b) { console.warn("not found on " + page.url() + ": " + loc); return false; } await moveTo(page, b.x + b.width * dx, b.y + b.height * dy, ms); return true; }
export async function click(page, loc, ms = 650) { if (await hover(page, loc, ms)) { await page.mouse.down(); await sleep(90); await page.mouse.up(); } }
/** Eased scroll of the window to y (or by dy when rel), over ms. */
export async function scrollTo(page, y, ms = 1100, rel = false) {
  await page.evaluate(async ([y, ms, rel]) => {
    const y0 = scrollY, y1 = Math.max(0, rel ? y0 + y : y), t0 = performance.now();
    await new Promise((done) => { const f = (now) => { const t = Math.min(1, (now - t0) / ms), e = t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; scrollTo(0, y0 + (y1 - y0) * e); t < 1 ? requestAnimationFrame(f) : done(); }; requestAnimationFrame(f); });
  }, [y, ms, rel]);
}
export const topOf = (page, loc) => loc.evaluate((e) => e.getBoundingClientRect().top + scrollY);
export async function caption(page, n, title, sub) {
  await page.evaluate(([n, title, sub]) => { document.getElementById("tour-cap")?.remove(); const d = document.createElement("div"); d.id = "tour-cap"; d.innerHTML = `<i>${n}</i><div><b>${title}</b><span>${sub}</span></div>`; document.body.appendChild(d); }, [n, title, sub]);
}
export async function open(page, url, settle = 1800) {
  await page.goto(url);
  try { await page.waitForLoadState("networkidle", { timeout: 30000 }); } catch { /* long polls */ }
  await sleep(settle);
  await page.mouse.move(mouse.x, mouse.y);
}
