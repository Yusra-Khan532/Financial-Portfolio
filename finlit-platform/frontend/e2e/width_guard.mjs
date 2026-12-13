// WIDTH GUARD (task #660, the 13 Dec UI/UX pack: SW-31 / N-16): nothing on a page is wider than the screen.
// body{overflow-x:hidden} hides a page that is too wide (the content is cut at the right edge and the phone's bottom-bar "Menu" button is pushed
// off), so this check does not trust it: it scrolls the whole page first (so lazy parts draw), then requires
//   document.documentElement.scrollWidth === clientWidth   and   no element's right edge past the screen
// (an element inside a box that scrolls or clips sideways, and that box itself fits, is fine: that is a table scrolling inside its card).
//
//   node e2e/width_guard.mjs                                    build the site, serve it, run every page x width x plan (exit 1 on any failure)
//   node e2e/width_guard.mjs https://finlitventures.com         the same checks against a running site (the live site after a deploy)
// Env: WG_API=https://finlitventures.com  where a local build's /api calls go (default the live site; read-only GETs)
//      WG_ONLY=prism (substring of a path), WG_WIDTHS=360,375,768,1440,1920 (task #660 team add-on, 5: a tablet and a wide screen too), WG_PLANS=visitor,gold, WG_OUT=.width-guard (report + screenshots),
//      WG_SHOTS=1 (a screenshot of every view, not only the failing ones)
// The "gold" plan answers /api/auth/me as a Gold member and gives the Gold-only views their data from saved examples (the FinLit Prism report
// is the fictional company in src/lib/__fixtures__/prismReport.json; the pre-open brief is the full edition below), so the views a visitor
// cannot open are measured too. Nothing is written anywhere: every non-GET call is refused here.
import { chromium } from "playwright";
import fs from "node:fs";
import { execSync, spawn } from "node:child_process";

const API = (process.env.WG_API || "https://finlitventures.com").replace(/\/$/, "");
const OUT = process.env.WG_OUT || ".width-guard";
const WIDTHS = (process.env.WG_WIDTHS || "360,375,768,1440,1920").split(",").map(Number);
const PLANS = (process.env.WG_PLANS || "visitor,gold").split(",");
let base = (process.argv[2] || "").replace(/\/$/, ""), server = null;
if (!base) {
  base = "http://127.0.0.1:5197";
  execSync("npx vite build --outDir dist-width-guard", { stdio: "inherit" });
  server = spawn("npx", ["vite", "preview", "--outDir", "dist-width-guard", "--port", "5197", "--host", "127.0.0.1", "--strictPort"], { stdio: "ignore" });
  for (let i = 0; i < 60; i++) { try { await fetch(base + "/"); break; } catch { await new Promise((r) => setTimeout(r, 250)); } }
}
const baseHost = new URL(base).hostname;
const local = !(baseHost === "finlitventures.com" || baseHost.endsWith(".finlitventures.com"));

// The pages the pack measured (13 Dec 2026), plus the long tables.
const PAGES = ["/", "/world/brief", "/results", "/stocks/RELIANCE", "/prism/RELIANCE", "/funds/122639", "/learn", "/glossary", "/fii-dii",
  "/superinvestors", "/etfs", "/sip-pulse", "/ipo", "/funds", "/funds/screener", "/screener", "/markets/seasonality", "/compare", "/faq",
  "/dcf-calculator", "/learn/sectors/capital-goods/aerospace-defense",   // task #660: SW-5 (the DCF result bar) and 35-ph1 (sector doc tables)
  // "a>b": open a, then move to b inside the app (the way a member does), so b is measured with a's style sheets loaded too. N-01: the score
  // screener's sheet gave every .pzs a flex row, and the FinLit Prism report's part sections are section.pzr-sec.pzs.
  "/advanced-score-screener>/prism/RELIANCE", "/holdings>/prism/RELIANCE"];

const prism = JSON.parse(fs.readFileSync(new URL("../src/lib/__fixtures__/prismReport.json", import.meta.url), "utf8"));
const fig = (key, label, valueText, o = {}) => ({ key, label, value: 1, unit: "pts", valueText, change: -1.47, changeText: "−1.47%", source: "Yahoo Finance", delay: "Delayed 15 min", when: "02:30 IST, 13 Dec", ...o });
const heads = [
  ["gift", "GIFT Nifty", "GIFT Nifty 25,881.50 at 07:52 IST, 13 Dec: a market-implied level, not a forecast of the open."],
  ["us", "US close", "S&P 500 7,297.07 (−1.47%), Nasdaq Composite 23,587.90 (−1.62%), Dow Jones Industrial Average 47,120.33 (−0.88%) (12 Dec)."],
  ["markets", "Oil, rupee, yields", "Brent crude US$63.40/bbl (+0.63%), Rupee per US dollar ₹88.12 (FBIL reference rate), US 10-year Treasury yield 4.12%."],
  ["flows", "FPI and DII", "Net flows in the cash market for 12 Dec: FPI −₹1,234.56 crore, DII +₹2,345.67 crore."],
].map(([id, title, text]) => ({ id, title, text, source: "Yahoo Finance · as of 12 Dec", href: "/world/markets" }));
const brief = {
  day: "2026-12-13", edition: "morning", editionName: "Pre-open brief", dayKind: "weekend", dayLine: "A weekend: the NSE is closed today; the next session is Monday 15 Dec.",
  weekday: "Sunday", builtAt: "2026-12-13T02:25:00+00:00", template: "2026-12-13.1", label: "Automated brief", labelNote: "Built by FinLit's template from FinLit's own stored figures.",
  what: "Built automatically before NSE's 09:00 pre-open.", headlines: heads, sources: ["Yahoo Finance", "NSDL"], late: false,
  disclaimer: "The brief describes figures and news already published. Information only, not investment advice.",
  past: [["2026-12-13", "morning", "Pre-open brief", "weekend"], ["2026-12-12", "evening", "Evening wrap", "trading"], ["2026-12-12", "morning", "Pre-open brief", "trading"]]
    .map(([day, edition, editionName, dayKind]) => ({ day, edition, editionName, dayKind, builtAt: day + "T02:25:00+00:00" })),
  full: true, ai: { text: "Overnight the S&P 500 closed at 7,297.07, down 1.47%; the Nasdaq Composite closed at 23,587.90.", label: "AI-assisted · not reviewed" }, aiNote: "AI-assisted summary of the lines below.",
  body: {
    day: { date: "2026-12-13", weekday: "Sunday", kind: "weekend", line: "A weekend: the NSE is closed today." },
    overnight: { title: "Overnight in New York", signal: fig("overnight_india", "Overnight India signal", "+0.42%"), us: [fig("ndx", "Nasdaq Composite", "23,587.90"), fig("dji", "Dow Jones Industrial Average", "47,120.33")],
      india: [fig("inda", "iShares MSCI India ETF (INDA)", "US$54.20")], futures: [fig("esf", "S&P 500 futures", null)], usNote: null, href: "/world/markets?tab=funds" },
    asia: { title: "Asia this morning", items: [fig("nikkei", "Nikkei 225", "50,120.30", { state: "open" })], href: "/world/markets", note: "Asian markets open before India; weekend figures are Friday's closes." },
    gauges: { title: "Rates and shipping", items: [fig("fed_odds", "Fed path odds", null, { value: null, valueText: undefined, why: "Not stored in FinLit yet.", link: "https://www.atlantafed.org/", linkLabel: "Atlanta Fed Market Probability Tracker" })], href: "/world/gauges" },
    markets: { title: "Oil, the rupee and US yields", items: [fig("usdinr", "Rupee per US dollar", "₹88.12", { source: "FBIL reference rate", when: "12 Dec" })], href: "/world/markets" },
    flows: { fpi: fig("fpi", "FPI net", "−₹1,234.56 crore", { source: "NSDL" }), dii: fig("dii", "DII net", "+₹2,345.67 crore", { source: "NSE" }), session: "2026-12-12", line: "Net flows in the cash market for 12 Dec.", href: "/fii-dii" },
    stories: { title: "Overnight stories and how they reach India", why: "No story passed the checks overnight.", href: "/world", items: [] },
    calendar: { title: "Today's calendar", why: "Nothing on the calendar today.", href: "/world/calendar", items: [] },
  },
};
const GOLD_ME = { user: { id: "wg", email: "width-guard@finlit.example", name: "Width Guard", role: "investor", plan: "gold", verified: true, mfa: false, mfaOk: false },
  plan: "gold", tier: "gold", limits: { watchlist_lists: 50, watchlist_symbols: 1000, screens: 100, baskets: 100, compare: 4, holdings: 500, mf_holdings: 500, etf_holdings: 15, earnings_calls_per_month: 5 },
  csrf: "wg", showcase: ["RELIANCE"], prismReportsPerDay: null, features: [] };
const json = (body, status = 200) => ({ status, contentType: "application/json", body: JSON.stringify(body) });

async function route(page, plan) {
  await page.route("**/api/**", async (r) => {
    const u = new URL(r.request().url()), p = u.pathname;
    if (r.request().method() !== "GET") return r.fulfill(json({ detail: "The width guard sends nothing." }, 405));
    if (plan === "gold") {
      if (p === "/api/auth/me") return r.fulfill(json(GOLD_ME));
      if (p === "/api/prism/reports/latest") return r.fulfill(json(u.searchParams.get("view") === "summary" ? { summary: null } : { ...prism, company: { ...prism.company, symbol: "RELIANCE" } }));
      if (p === "/api/world/status") return r.fulfill(json({ desk: true, adminOnly: false }));
      if (p === "/api/world/brief") return r.fulfill(json(brief));
    }
    if (!local) return r.continue();
    try { const res = await fetch(API + p + u.search, { headers: { accept: "application/json" } }); return r.fulfill({ status: res.status, contentType: res.headers.get("content-type") || "application/json", body: Buffer.from(await res.arrayBuffer()) }); }
    catch { return r.fulfill(json({ detail: "unreachable" }, 503)); }
  });
}

/** Runs in the page: the page's width and every element whose right edge is past the screen and not held inside a box that fits. */
function measure() {
  const vw = document.documentElement.clientWidth, over = [];
  const fits = (el) => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
    const o = getComputedStyle(p).overflowX; if (/(auto|scroll|hidden|clip)/.test(o) && p.getBoundingClientRect().right <= vw + 1) return true; } return false; };   // a clipping box that is itself past the edge does not count: look further up
  for (const el of document.querySelectorAll("body *")) {
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;   // screen-reader-only text is 1 x 1
    if (r.right > vw + 1 && !fits(el)) over.push(`${el.tagName.toLowerCase()}${el.id ? "#" + el.id : ""}.${[...el.classList].join(".")} ${Math.round(r.left)}–${Math.round(r.right)}`);
  }
  return { scrollWidth: document.documentElement.scrollWidth, clientWidth: vw, over: over.slice(0, 15), overCount: over.length };
}

fs.mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch(), report = [];
let failed = 0;
for (const plan of PLANS) for (const path of PAGES.filter((p) => !process.env.WG_ONLY || p.includes(process.env.WG_ONLY))) for (const w of WIDTHS) {
  const ctx = await browser.newContext({ viewport: { width: w, height: w < 500 ? 812 : 900 }, isMobile: w < 500, hasTouch: w < 500 });
  const page = await ctx.newPage(); await route(page, plan);
  const [first, then] = path.includes(">") ? path.split(">") : [path, null];
  try { await page.goto(base + first, { waitUntil: "domcontentloaded", timeout: 60_000 }); } catch { /* measured anyway */ }
  await page.waitForTimeout(5000);
  if (then) { await page.evaluate((to) => { history.pushState({}, "", to); dispatchEvent(new PopStateEvent("popstate")); }, then); await page.waitForTimeout(5000); }
  await page.evaluate(async () => { for (let y = 0; y < document.documentElement.scrollHeight; y += 500) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 50)); } window.scrollTo(0, 0); });
  await page.waitForTimeout(800);
  const m = await page.evaluate(measure);
  const ok = m.scrollWidth <= m.clientWidth && m.overCount === 0;
  if (!ok) failed++;
  if (!ok || process.env.WG_SHOTS) await page.screenshot({ path: `${OUT}/${ok ? "ok" : "FAIL"}_${plan}${path.replace(/\W+/g, "_")}_${w}.png` });
  report.push({ plan, path, width: w, ok, ...m });
  console.log(`${ok ? "ok  " : "FAIL"} ${plan.padEnd(7)} ${String(w).padStart(4)} ${path}${ok ? "" : `  page ${m.scrollWidth}px; ${m.overCount} past the edge: ${m.over.slice(0, 4).join(" | ")}`}`);
  await ctx.close();
}
await browser.close(); server?.kill();
fs.writeFileSync(`${OUT}/report.json`, JSON.stringify(report, null, 1));
console.log(failed ? `\n${failed} page view(s) wider than the screen. Report: ${OUT}/report.json` : "\nEvery page fits the screen.");
process.exit(failed ? 1 : 0);
