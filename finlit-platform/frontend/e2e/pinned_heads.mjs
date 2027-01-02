// Task #660 (UI/UX pack of 13 Dec 2026, SW-29 / N-07): "Header row lost on scroll – confirmed on 21 tables. Header row stays visible under the site
// header while the table is on screen."
//
// For each page and screen width, every table with 12 or more rows is scrolled until its header row has gone 300 px up past the bars stuck at the top
// (or as far as the table allows), and the check looks at what is drawn just under those bars: it must be a header cell with the table's own column
// names. It does not care how a page pins (the shared copy, the Advanced screener's strip, a moved <thead>): only that the names can be seen.
//
//   node e2e/pinned_heads.mjs [base]      base: a running site, e.g. http://127.0.0.1:4173 or https://finlitventures.com (default: build and preview)
//   PH_ONLY=/fii-dii,/ipo   PH_WIDTHS=1440,375   PH_OUT=.pinned-heads   PH_SHOTS=1 (a picture of each table)   PH_THEMES=light,dark
// A local build reads its data from the live site (GET only; nothing is sent). /world/brief is opened as a Gold member with a sample brief.
import { chromium } from "playwright";
import { execSync, spawn } from "node:child_process";
import fs from "node:fs";

const API = process.env.PH_API || "https://finlitventures.com";
const OUT = process.env.PH_OUT || ".pinned-heads";
const WIDTHS = (process.env.PH_WIDTHS || "1440,375").split(",").map(Number);
const THEMES = (process.env.PH_THEMES || "light").split(",");
let base = (process.argv[2] || "").replace(/\/$/, ""), server = null;
if (!base) {
  base = "http://127.0.0.1:5198";
  execSync("npx vite build --outDir dist-pinned-heads", { stdio: "inherit" });
  server = spawn("npx", ["vite", "preview", "--outDir", "dist-pinned-heads", "--port", "5198", "--host", "127.0.0.1", "--strictPort"], { stdio: "ignore" });
  for (let i = 0; i < 60; i++) { try { await fetch(base + "/"); break; } catch { await new Promise((r) => setTimeout(r, 250)); } }
}
const baseHost = new URL(base).hostname;
const local = !(baseHost === "finlitventures.com" || baseHost.endsWith(".finlitventures.com"));

// The 21 tables of N-07, by page.
const PAGES = ["/etfs", "/fii-dii", "/fund-score-screener", "/funds/122639", "/funds/screener", "/ipo", "/macro", "/markets", "/results", "/reverse-valuation",
  "/screener", "/sector-rotation", "/sharpe-ratio-calculator", "/sip-pulse", "/superinvestors", "/superinvestors/rekha-jhunjhunwala", "/world/brief", "/xirr-calculator"];
const only = process.env.PH_ONLY ? process.env.PH_ONLY.split(",") : null;

const GOLD_ME = { user: { id: "ph", email: "pinned-heads@finlit.example", name: "Pinned Heads", role: "investor", plan: "gold", verified: true, mfa: false, mfaOk: false },
  plan: "gold", tier: "gold", limits: {}, csrf: "ph", showcase: ["RELIANCE"], prismReportsPerDay: null, features: [] };
const row = (i) => ({ key: "k" + i, label: "Line " + i, value: i, unit: "pts", valueText: String(1000 + i), change: 0.5, changeText: "+0.50%", source: "Yahoo Finance", delay: "Delayed 15 min", when: "12 Dec" });
// an evening wrap with the table of each NSE sector's median move (22 rows): the pre-open brief's long table (wbr-t)
const SECTORS = ["Auto", "Bank", "Cement", "Chemicals", "Consumer", "Defence", "Energy", "FMCG", "Healthcare", "Insurance", "IT", "Media", "Metal", "NBFC", "Oil and gas",
  "Pharma", "Power", "PSU bank", "Realty", "Retail", "Telecom", "Textiles"];
const brief = { day: "2026-12-11", edition: "evening", editionName: "Evening wrap", dayKind: "trading", dayLine: "A trading day.", weekday: "Friday", builtAt: "2026-12-11T12:25:00+00:00",
  template: "t", label: "Automated brief", labelNote: "", what: "", headlines: [], sources: ["NSE"], late: false, disclaimer: "Information only, not investment advice.", past: [], full: true,
  body: { day: { date: "2026-12-11", weekday: "Friday", kind: "trading", line: "A trading day." },
    india_today: { nifty: row(0), session: "2026-12-11", breadth: { up: 1200, down: 1500, flat: 80, total: 2780, when: "11 Dec", source: "NSE", line: "1,200 rose, 1,500 fell." },
      sectors: SECTORS.map((sector, i) => ({ sector, median: (i - 11) / 10, n: 20 + i, up: 10 + i, changeText: `${i < 11 ? "−" : "+"}${Math.abs((i - 11) / 10).toFixed(2)}%` })), href: "/markets" },
    markets: { title: "Oil, the rupee and US yields", items: [row(1)], href: "/world/markets" },
    flows: { fpi: row(2), dii: row(3), line: null, href: "/fii-dii" },
    stories: { title: "Stories", items: [], why: "No story passed the checks.", href: "/world" },
    calendar: { title: "Calendar", items: [], why: "Nothing on the calendar.", href: "/world/calendar" } } };
const json = (body, status = 200) => ({ status, contentType: "application/json", body: JSON.stringify(body) });

async function route(page, gold) {
  await page.route("**/api/**", async (r) => {
    const u = new URL(r.request().url()), p = u.pathname;
    if (r.request().method() !== "GET") return r.fulfill(json({ detail: "This check sends nothing." }, 405));
    if (gold) {
      if (p === "/api/auth/me") return r.fulfill(json(GOLD_ME));
      if (p === "/api/world/status") return r.fulfill(json({ desk: true, adminOnly: false }));
      if (p === "/api/world/brief") return r.fulfill(json(brief));
    }
    if (!local) return r.continue();
    try { const res = await fetch(API + p + u.search, { headers: { accept: "application/json" } }); return r.fulfill({ status: res.status, contentType: res.headers.get("content-type") || "application/json", body: Buffer.from(await res.arrayBuffer()) }); }
    catch { return r.fulfill(json({ detail: "unreachable" }, 503)); }
  });
}

// In the page: the long tables, each with a stable index.
const LIST = () => [...document.querySelectorAll("#main table, [role=dialog] table")].filter((t) => !t.closest("[data-pin-copy], [aria-hidden=true]") && t.tHead && t.tHead.getBoundingClientRect().height >= 4
  && (t.tBodies[0]?.rows.length ?? 0) >= 12 && t.offsetParent !== null).map((t, i) => { t.dataset.phI = String(i); return { i, cls: t.className || "(no class)", rows: t.tBodies[0].rows.length }; });

// In the page: the line under the stuck bars over x (the same reading as lib/pinnedTable.ts, written again here so the check stands on its own).
const PROBE = ({ i, go }) => {
  const t = document.querySelector(`table[data-ph-i="${i}"]`);
  const stuck = (p) => p === "fixed" || p === "sticky";
  const barAt = (x, yy) => { for (const h of document.elementsFromPoint(x, yy)) { if (h.closest("table, [data-pin-copy], .sxp-head")) continue;
    let e = h; while (e && e !== document.body && e !== document.documentElement && !stuck(getComputedStyle(e).position)) e = e.parentElement;
    return e && e !== document.body && e !== document.documentElement && !e.contains(t) ? e : null; } return null; };
  const line = (x) => { let y = 0; for (let k = 0; k < 6; k++) { let bar = null; for (const g of [1, 5, 9, 13]) { bar = barAt(x, y + g); if (bar) break; }
    if (!bar) break; const b = bar.getBoundingClientRect().bottom; if (b <= y + 1 || b > innerHeight / 2) break; y = b; } return y; };
  const r = t.getBoundingClientRect();
  let vl = Math.max(r.left, 0);   // the left edge of what can be seen of the table (its box may be scrolled sideways)
  for (let e = t.parentElement; e && e !== document.body; e = e.parentElement) if (getComputedStyle(e).overflowX !== "visible") vl = Math.max(vl, e.getBoundingClientRect().left + e.clientLeft);
  const x = Math.min(vl + 40, innerWidth - 8);
  if (go) {   // scroll so the header row is up to 300 px past the bars, with rows still under them
    let vb = r.bottom;   // where the table ends as its boxes show it (a box with a height limit ends it early)
    for (let e = t.parentElement; e && e !== document.body; e = e.parentElement) if (getComputedStyle(e).overflowY !== "visible") vb = Math.min(vb, e.getBoundingClientRect().top + e.clientTop + e.clientHeight);
    const head = t.tHead.getBoundingClientRect(), l = line(x), room = vb - head.top - head.height - 80;
    window.scrollBy(0, head.top - l + Math.max(40, Math.min(300, room)));
    return null;
  }
  const l = line(x), names = [...t.tHead.querySelectorAll("th")].map((c) => c.textContent.trim()).filter(Boolean);
  const y = l + 4, hit = document.elementsFromPoint(x, y)[0], cell = hit?.closest("th, td");
  const sec = cell?.closest("thead");
  const text = cell ? cell.textContent.trim() : (hit ? hit.tagName.toLowerCase() + "." + [...hit.classList].join(".") + " " + (hit.textContent || "").trim().slice(0, 30) : "nothing");
  // the copy (when this page uses the shared one) must sit exactly over the real columns: compare each shown cell's left edge and width
  const copy = [...document.querySelectorAll("[data-pin-copy]")].find((w) => w.style.display === "block" && w.querySelector("table")?.className === t.className);
  let drift = null;
  if (copy) {
    const real = [...t.tHead.querySelectorAll("th, td")], mine = [...copy.querySelectorAll("thead th, thead td")];
    const d = real.map((c, k) => { const a = c.getBoundingClientRect(), b = mine[k]?.getBoundingClientRect(); return !b || a.width === 0 ? 0 : Math.max(Math.abs(a.left - b.left), Math.abs(a.width - b.width)); });
    // the label too, not only its cell: a centred copy of a left-hand name column stood 100 px off its column (27 Dec 2026)
    const at = (c) => { const g = document.createRange(); g.selectNodeContents(c); return g.getBoundingClientRect().left; };
    real.forEach((c, k) => { if (mine[k] && c.getBoundingClientRect().width && c.textContent.trim()) d[k] = Math.max(d[k], Math.abs(at(c) - at(mine[k]))); });
    drift = Math.max(0, ...d);
    if (drift > 1) { const k = d.indexOf(drift), a = real[k].getBoundingClientRect(), b = mine[k].getBoundingClientRect(); console.warn(`drift at cell ${k}: real ${a.left}+${a.width}, copy ${b.left}+${b.width}`); }
    drift = Math.round(drift * 10) / 10;
  }
  const ok = !!sec && names.includes(cell.textContent.trim()) && (drift === null || drift <= 1);
  return { ok, drift, line: Math.round(l), x: Math.round(x), seen: text.slice(0, 60), head: names.slice(0, 3).join(" | "), headTop: Math.round(t.tHead.getBoundingClientRect().top), tableBottom: Math.round(r.bottom) };
};

const browser = await chromium.launch();
const results = [];
fs.mkdirSync(OUT, { recursive: true });
try {
  for (const theme of THEMES) for (const w of WIDTHS) {
    for (const path of PAGES.filter((p) => !only || only.includes(p))) {
      const gold = path === "/world/brief";
      const ctx = await browser.newContext({ viewport: { width: w, height: w < 600 ? 812 : 900 }, ...(w < 600 ? { isMobile: true, hasTouch: true } : {}) });
      await ctx.addInitScript((t) => { try { localStorage.setItem("finlit-theme", t); } catch { /* no storage */ } }, theme);
      const page = await ctx.newPage();
      await route(page, gold);
      try {
        await page.goto(base + path, { waitUntil: "domcontentloaded", timeout: 45000 });
        await page.waitForLoadState("networkidle", { timeout: 20000 }).catch(() => {});
        // the opening logo covers the page for about two seconds: a scroll under it reads the logo, not the site header, as the bar at the top
        await page.waitForFunction(() => !document.querySelector(".ll-splash"), null, { timeout: 10000 }).catch(() => {});
        for (let y = 0; y < 30; y++) { const more = await page.evaluate(() => { window.scrollBy(0, innerHeight * 0.8); return innerHeight + scrollY < document.documentElement.scrollHeight - 2; }); await page.waitForTimeout(120); if (!more) break; }
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(400);
        const tables = await page.evaluate(LIST);
        if (!tables.length) results.push({ theme, w, path, i: -1, ok: null, note: "no table with 12 or more rows" });
        for (const tb of tables) {
          await page.evaluate(() => window.scrollTo(0, 0));
          await page.evaluate(({ i }) => document.querySelector(`table[data-ph-i="${i}"]`).scrollIntoView({ block: "start" }), tb);
          await page.waitForTimeout(150);
          await page.evaluate(PROBE, { i: tb.i, go: true });
          await page.waitForTimeout(350);
          let m = await page.evaluate(PROBE, { i: tb.i, go: false });
          if (process.env.PH_SHOTS) await page.screenshot({ path: `${OUT}/${theme}_${w}${path.replace(/\W+/g, "_")}_${tb.i}.png` });
          // the box scrolled sideways: the copy must follow it (and keep a sticky first column in place)
          const slid = await page.evaluate(({ i }) => { const t = document.querySelector(`table[data-ph-i="${i}"]`); let e = t.parentElement;
            while (e && e !== document.body && !(getComputedStyle(e).overflowX !== "visible" && e.scrollWidth > e.clientWidth + 4)) e = e.parentElement;
            if (!e || e === document.body) return false; e.scrollLeft = Math.min(160, e.scrollWidth - e.clientWidth); return true; }, tb);
          if (slid) { await page.waitForTimeout(250); const m2 = await page.evaluate(PROBE, { i: tb.i, go: false }); m = { ...m, ok: m.ok && m2.ok, sideways: { ok: m2.ok, drift: m2.drift, seen: m2.seen } }; }
          // gone: once the table (as far as its box shows it) has passed up under the bars, no copy of its header is left on the page
          const gone = await page.evaluate(({ i }) => { const t = document.querySelector(`table[data-ph-i="${i}"]`); let b = t.getBoundingClientRect().bottom;
            for (let e = t.parentElement; e && e !== document.body; e = e.parentElement) if (getComputedStyle(e).overflowY !== "visible") b = Math.min(b, e.getBoundingClientRect().top + e.clientTop + e.clientHeight);
            window.scrollBy(0, b - 40); return true; }, tb);
          if (gone) { await page.waitForTimeout(300); const left = await page.evaluate((cls) => [...document.querySelectorAll("[data-pin-copy]")].some((x) => x.style.display === "block" && x.querySelector("table")?.className === cls), tb.cls);
            m = { ...m, ok: m.ok && !left, goneOk: !left }; }
          results.push({ theme, w, path, ...tb, ...m });
          console.log(`${m.ok ? "OK  " : "LOST"} ${theme.padEnd(5)} ${String(w).padStart(4)} ${path} table ${tb.i} .${tb.cls.split(" ")[0]} (${tb.rows} rows)  under the bars at ${m.line}px: ${m.seen}${m.drift !== null && m.drift !== undefined ? ` · drift ${m.drift}px` : ""}${m.sideways ? ` · sideways ${m.sideways.ok ? "ok" : "LOST"} (drift ${m.sideways.drift}px)` : ""}${m.goneOk === false ? " · COPY LEFT BEHIND after the table passed" : ""}`);
        }
      } catch (e) { results.push({ theme, w, path, ok: false, error: String(e).slice(0, 200) }); console.log(`ERR  ${w} ${path}: ${String(e).slice(0, 120)}`); }
      await ctx.close();
    }
  }
} finally { await browser.close(); server?.kill(); }
fs.writeFileSync(`${OUT}/report.json`, JSON.stringify(results, null, 1));
const lost = results.filter((r) => r.ok === false);
console.log(lost.length ? `\n${lost.length} table view(s) lost their header row. Report: ${OUT}/report.json` : `\nEvery long table keeps its header row in view. Report: ${OUT}/report.json`);
process.exit(lost.length ? 1 : 0);
