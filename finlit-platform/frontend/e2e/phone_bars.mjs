// Task #660 (UI/UX pack of 13 Dec 2026, SW-33 with N-09 and GS-2; rows 01-g1, 09-g1, 03-g2, 05-ph3, 13-g2, 09-ph4, SW-n2): the bars stuck to a
// phone's screen. "Sticky bars on phone cover no more than 20% of the screen in portrait (header + one bar). Tool bars hide on scroll down and
// return on scroll up." Held sideways (height < 500): "hide the section hub and bottom bar while scrolling down ... never stack more than one
// sticky bar." (Measured live on 12 Dec 2026 at 740 x 360: 46% on most pages, 88% on the Advanced screener; portrait up to 35%.)
//
// For each page, as a phone in portrait (375 x 812) and held sideways (740 x 360): scroll down the page in steps, then measure which rows of the
// screen a fixed or stuck sticky bar covers (the column names a list keeps, marked data-bar-keep, count too); then scroll up a little and check that
// the site header is back (and, held sideways, no more than one bar under it).
//   portrait, scrolling down: the bars at the top cover 20% of the screen or less
//   sideways, scrolling down: all the bars together cover 30% or less, and no two tool bars are stacked
//   scrolling up: the site header is back at the top
//
//   node e2e/phone_bars.mjs [base]    base: a running site (default: build and preview).  PB_ONLY=/dashboard  PB_DIMS=375x812,740x360,768x1024  PB_OUT  PB_SHOTS=1
// A local build reads its data from the live site (GET only; nothing is sent). Pages for members open as a Gold member with sample answers.
import { chromium } from "playwright";
import { execSync, spawn } from "node:child_process";
import fs from "node:fs";

const API = process.env.PB_API || "https://finlitventures.com";
const OUT = process.env.PB_OUT || ".phone-bars";
// task #660 (team add-on, 5): 768 x 1024, a tablet held upright, is checked by the portrait rule too
const DIMS = (process.env.PB_DIMS || "375x812,740x360,768x1024").split(",").map((d) => d.split("x").map(Number));
let base = (process.argv[2] || "").replace(/\/$/, ""), server = null;
if (!base) {
  base = "http://127.0.0.1:5198";
  execSync("npx vite build --outDir dist-phone-bars", { stdio: "inherit" });
  server = spawn("npx", ["vite", "preview", "--outDir", "dist-phone-bars", "--port", "5198", "--host", "127.0.0.1", "--strictPort"], { stdio: "ignore" });
  for (let i = 0; i < 60; i++) { try { await fetch(base + "/"); break; } catch { await new Promise((r) => setTimeout(r, 250)); } }
}
const baseHost = new URL(base).hostname;
const local = !(baseHost === "finlitventures.com" || baseHost.endsWith(".finlitventures.com"));
const PAGES = ["/dashboard", "/advanced-score-screener", "/holdings", "/etf-portfolio", "/stocks/RELIANCE", "/screener", "/etfs", "/funds",
  "/fund-score-screener", "/sector-rotation", "/dcf-calculator", "/sharpe-ratio-calculator", "/reverse-valuation", "/ipo", "/results", "/macro"];
const GOLD = new Set(["/dashboard", "/advanced-score-screener", "/holdings", "/etf-portfolio"]);
const only = process.env.PB_ONLY ? process.env.PB_ONLY.split(",") : null;
const GOLD_ME = { user: { id: "pb", email: "phone-bars@finlit.example", name: "Phone Bars", role: "investor", plan: "gold", verified: true, mfa: false, mfaOk: false },
  plan: "gold", tier: "gold", limits: {}, csrf: "pb", showcase: ["RELIANCE"], prismReportsPerDay: null, features: [] };
const json = (body, status = 200) => ({ status, contentType: "application/json", body: JSON.stringify(body) });

// In the page: the rows of the screen under a fixed or sticky bar (at least half the screen wide), and the bars by edge.
const MEASURE = () => {
  const vw = innerWidth, vh = innerHeight;
  const barOf = (e) => { while (e && e !== document.body && e !== document.documentElement) { const p = getComputedStyle(e).position;
    if (p === "fixed" || p === "sticky") { if (e.closest('[role="menu"], [role="tooltip"], [role="listbox"], [role="dialog"], [role="note"], table')) return null;
      const r = e.getBoundingClientRect(); if (r.width < vw * 0.5 || r.height >= vh * 0.5) return null;
      if (p === "sticky") { const cs = getComputedStyle(e), t = parseFloat(cs.top), b = parseFloat(cs.bottom);   // a sticky bar still in the page's flow is content
        if (!(Math.abs(r.top - t) <= 2 || Math.abs(vh - r.bottom - b) <= 2 || (e.hasAttribute("data-bar-away") && e.getAttribute("data-bar-away") === "shift"))) return null; }
      return e; } e = e.parentElement; } return null; };
  const bars = new Map(); let topRows = 0, allRows = 0, n = 0;
  for (let y = 0.5; y < vh; y += 2) { n++; let hit = null;
    for (const x of [vw * 0.25, vw * 0.5, vw * 0.75]) { hit = barOf(document.elementFromPoint(x, y)); if (hit) break; }
    if (hit) { allRows++; if (y < vh / 2) topRows++; const r = hit.getBoundingClientRect();
      bars.set(hit, { name: (hit.tagName.toLowerCase() + "." + [...hit.classList].slice(0, 2).join(".")), top: Math.round(r.top), bottom: Math.round(r.bottom), keep: hit.hasAttribute("data-bar-keep") }); } }
  const list = [...bars.values()];
  return { top: Math.round(100 * topRows / n), all: Math.round(100 * allRows / n), bars: list,
    header: list.some((b) => b.top <= 0 && b.bottom > 30), y: Math.round(scrollY), room: document.documentElement.scrollHeight - innerHeight };
};

const browser = await chromium.launch();
const results = [];
fs.mkdirSync(OUT, { recursive: true });
try {
  for (const [w, h] of DIMS) {
    const short = h < 500;
    for (const path of PAGES.filter((p) => !only || only.includes(p))) {
      const ctx = await browser.newContext({ viewport: { width: w, height: h }, isMobile: true, hasTouch: true });
      const page = await ctx.newPage();
      await page.route("**/api/**", async (r) => {
        const u = new URL(r.request().url()), p = u.pathname;
        if (r.request().method() !== "GET") return r.fulfill(json({ detail: "This check sends nothing." }, 405));
        if (GOLD.has(path) && p === "/api/auth/me") return r.fulfill(json(GOLD_ME));
        if (!local) return r.continue();
        try { const res = await fetch(API + p + u.search, { headers: { accept: "application/json" } }); return r.fulfill({ status: res.status, contentType: res.headers.get("content-type") || "application/json", body: Buffer.from(await res.arrayBuffer()) }); }
        catch { return r.fulfill(json({ detail: "unreachable" }, 503)); }
      });
      const tag = `${w}x${h} ${path}`;
      try {
        await page.goto(base + path, { waitUntil: "domcontentloaded", timeout: 45000 });
        await page.waitForLoadState("networkidle", { timeout: 20000 }).catch(() => {});
        await page.waitForFunction(() => !document.getElementById("ll-boot"), null, { timeout: 15000 }).catch(() => {});   // the start-up splash has gone
        await page.waitForTimeout(500);
        // scroll down like a thumb: steps of a third of the screen, to the middle of the page (or 2,400 px)
        const room = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
        const goal = Math.min(2400, Math.max(0, room - 50), Math.max(h * 2, room / 2));
        if (goal < 200) { results.push({ tag, ok: null, note: `too short to scroll (${room} px)` }); console.log(`--   ${tag}: too short to scroll (${room} px)`); await ctx.close(); continue; }
        for (let y = 0; y < goal; y += Math.round(h / 3)) { await page.mouse.wheel(0, Math.round(h / 3)); await page.waitForTimeout(60); }
        await page.waitForTimeout(400);
        const down = await page.evaluate(MEASURE);
        if (process.env.PB_SHOTS) await page.screenshot({ path: `${OUT}/${w}x${h}${path.replace(/\W+/g, "_")}_down.png` });
        for (let i = 0; i < 3; i++) { await page.mouse.wheel(0, -60); await page.waitForTimeout(60); }
        await page.waitForTimeout(400);
        const up = await page.evaluate(MEASURE);
        if (process.env.PB_SHOTS) await page.screenshot({ path: `${OUT}/${w}x${h}${path.replace(/\W+/g, "_")}_up.png` });
        const tools = (m) => m.bars.filter((b) => !b.keep && b.top > 0 && b.top < h / 2).length;
        const why = [];
        if (!short && down.top > 20) why.push(`scrolling down, the bars at the top cover ${down.top}% (20% or less)`);
        if (short && down.all > 30) why.push(`scrolling down, the bars cover ${down.all}% (30% or less)`);
        if (short && tools(down) > 1) why.push(`scrolling down, ${tools(down)} tool bars are stacked`);
        if (!up.header) why.push("scrolling up, the site header did not come back");
        if (short && tools(up) > 1) why.push(`scrolling up, ${tools(up)} bars under the header (one or none)`);
        const ok = why.length === 0;
        results.push({ tag, ok, down, up, why });
        const names = (m) => m.bars.map((b) => `${b.name} ${b.top}–${b.bottom}${b.keep ? " (kept)" : ""}`).join(", ") || "none";
        console.log(`${ok ? "OK  " : "FAIL"} ${tag}: down at ${down.y} px: top ${down.top}%, all ${down.all}% [${names(down)}] · up: [${names(up)}]${ok ? "" : " · " + why.join("; ")}`);
      } catch (e) { results.push({ tag, ok: false, why: [e.message.split("\n")[0]] }); console.log(`FAIL ${tag}: ${e.message.split("\n")[0]}`); }
      await ctx.close();
    }
  }
} finally {
  await browser.close();
  if (server) server.kill();
}
fs.writeFileSync(`${OUT}/report.json`, JSON.stringify(results, null, 1));
const bad = results.filter((r) => r.ok === false);
console.log(bad.length ? `\n${bad.length} view(s) with too much of the screen under bars. Report: ${OUT}/report.json` : `\nThe bars leave the screen to the page on every view. Report: ${OUT}/report.json`);
process.exit(bad.length ? 1 : 0);
