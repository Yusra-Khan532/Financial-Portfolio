// Task #660 (UI/UX pack of 13 Dec 2026, SW-30 with N-02 and N-17; SW-32 / SW-4 / N-10): menus, tips and popovers open fully on screen, and small
// controls have room to tap.
//
// 1. On screen: on each page and width, every (i) button, every button that opens something (aria-haspopup, aria-expanded) and every <summary> in the
//    page is scrolled to near the BOTTOM of the window (where a popover with no flip runs off the screen), then near the LEFT or RIGHT edge for the
//    narrow phone, and clicked; whatever opened and floats (position absolute or fixed) must lie inside the window, 7 px or more from each edge, and not
//    under the bars stuck at the top. A phone bottom sheet (fixed, full width, held to the bottom edge) is meant to touch the edge and passes.
//    Escape and a second click close it again.
// 2. Tap size: every (i) button's tap area (what a tap 15 px / 21 px from its centre hits) is the button itself: 32 x 32 on a computer, 44 x 44 on a
//    phone; the footer's fine-print links are 24 px tall or more.
//
//   node e2e/on_screen.mjs [base]      base: a running site, e.g. http://127.0.0.1:4173 or https://finlitventures.com (default: build and preview)
//   OS_ONLY=/stocks/RELIANCE   OS_WIDTHS=1440,375   OS_MAX=40 (triggers per page)   OS_OUT=.on-screen   OS_SHOTS=1 (a picture of each miss)
// A local build reads its data from the live site (GET only; nothing is sent). /dashboard is opened as a Gold member with sample answers.
import { chromium } from "playwright";
import { execSync, spawn } from "node:child_process";
import fs from "node:fs";

const API = process.env.OS_API || "https://finlitventures.com";
const OUT = process.env.OS_OUT || ".on-screen";
const WIDTHS = (process.env.OS_WIDTHS || "1440,375").split(",").map(Number);
const MAX = Number(process.env.OS_MAX || 40);
let base = (process.argv[2] || "").replace(/\/$/, ""), server = null;
if (!base) {
  base = "http://127.0.0.1:5199";
  execSync("npx vite build --outDir dist-on-screen", { stdio: "inherit" });
  server = spawn("npx", ["vite", "preview", "--outDir", "dist-on-screen", "--port", "5199", "--host", "127.0.0.1", "--strictPort"], { stdio: "ignore" });
  for (let i = 0; i < 60; i++) { try { await fetch(base + "/"); break; } catch { await new Promise((r) => setTimeout(r, 250)); } }
}
const baseHost = new URL(base).hostname;
const local = !(baseHost === "finlitventures.com" || baseHost.endsWith(".finlitventures.com"));
const PAGES = ["/stocks/RELIANCE", "/results", "/funds/122639", "/etfs", "/ipo", "/fii-dii", "/screener", "/macro", "/learn", "/sip-pulse", "/dashboard"];
const only = process.env.OS_ONLY ? process.env.OS_ONLY.split(",") : null;

const GOLD_ME = { user: { id: "os", email: "on-screen@finlit.example", name: "On Screen", role: "investor", plan: "gold", verified: true, mfa: false, mfaOk: false },
  plan: "gold", tier: "gold", limits: {}, csrf: "os", showcase: ["RELIANCE"], prismReportsPerDay: null, features: [] };
const json = (body, status = 200) => ({ status, contentType: "application/json", body: JSON.stringify(body) });
async function route(page, gold) {
  await page.route("**/api/**", async (r) => {
    const u = new URL(r.request().url()), p = u.pathname;
    if (r.request().method() !== "GET") return r.fulfill(json({ detail: "This check sends nothing." }, 405));
    if (gold && p === "/api/auth/me") return r.fulfill(json(GOLD_ME));
    if (!local) return r.continue();
    try { const res = await fetch(API + p + u.search, { headers: { accept: "application/json" } }); return r.fulfill({ status: res.status, contentType: res.headers.get("content-type") || "application/json", body: Buffer.from(await res.arrayBuffer()) }); }
    catch { return r.fulfill(json({ detail: "unreachable" }, 503)); }
  });
}

const FLOATS = '[role="menu"], [role="tooltip"], [role="listbox"], [role="dialog"]:not([aria-modal="true"]), [role="note"], .fd-menu, [data-on-screen]';
// In the page: number the triggers.
const TRIGGERS = (max) => [...document.querySelectorAll("#main button.info, #main button[aria-haspopup], #main button[aria-expanded], #main summary")]
  .filter((b) => { const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !b.closest("[aria-hidden=true], [data-pin-copy]") && !b.disabled; })
  .slice(0, max).map((b, i) => { b.dataset.osI = String(i); return { i, name: (b.getAttribute("aria-label") || b.textContent || "").trim().slice(0, 40) }; });
// In the page: the bottom of the bars stuck at the top over x.
const TOP = (x) => { let y = 0; for (let k = 0; k < 5; k++) { let bar = null; for (const g of [1, 5, 9]) { const h = document.elementsFromPoint(x, y + g).find((e) => !e.closest('[role="menu"], [role="tooltip"], [role="listbox"], [role="dialog"], [role="note"], .fd-menu'));
  let e = h; while (e && e !== document.body && e !== document.documentElement) { const p = getComputedStyle(e).position; if (p === "fixed" || p === "sticky") break; e = e.parentElement; }
  if (e && e !== document.body && e !== document.documentElement) { bar = e; break; } } if (!bar) break; const b = bar.getBoundingClientRect().bottom; if (b <= y + 1 || b > innerHeight / 3) break; y = b; } return y; };

const browser = await chromium.launch();
const results = [];
fs.mkdirSync(OUT, { recursive: true });
try {
  for (const w of WIDTHS) {
    const phone = w < 600;
    for (const path of PAGES.filter((p) => !only || only.includes(p))) {
      const ctx = await browser.newContext({ viewport: { width: w, height: phone ? 812 : 900 }, ...(phone ? { isMobile: true, hasTouch: true } : {}) });
      const page = await ctx.newPage();
      await route(page, path === "/dashboard");
      try {
        await page.goto(base + path, { waitUntil: "domcontentloaded", timeout: 45000 });
        await page.waitForLoadState("networkidle", { timeout: 20000 }).catch(() => {});
        for (let y = 0; y < 30; y++) { const more = await page.evaluate(() => { window.scrollBy(0, innerHeight * 0.8); return innerHeight + scrollY < document.documentElement.scrollHeight - 2; }); await page.waitForTimeout(100); if (!more) break; }
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(300);
        // 2. tap size
        const taps = await page.evaluate(({ phone }) => {
          const half = phone ? 21 : 15, out = [];
          for (const b of [...document.querySelectorAll("#main button.info")].slice(0, 60)) {
            b.scrollIntoView({ block: "center" });
            const r = b.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
            if (r.width === 0) continue;
            const c = document.elementFromPoint(cx, cy);
            if (!(c && (c === b || b.contains(c)))) continue;   // covered (a plan's lock over locked content): not a tap target here
            const pts = [[cx - half, cy], [cx + half, cy], [cx, cy - half], [cx, cy + half]];
            const miss = pts.filter(([x, y]) => { const h = document.elementFromPoint(x, y); return !(h && (h === b || b.contains(h))); }).length;
            out.push({ name: b.getAttribute("aria-label"), miss, icon: Math.round(r.width) });
          }
          const fine = [...document.querySelectorAll(".ffine a")].map((a) => ({ name: a.textContent.trim(), h: Math.round(a.getBoundingClientRect().height) }));
          return { info: out, fine };
        }, { phone });
        // a tap point can land on a neighbouring control that sits closer than the tap area (two i buttons side by side): counted, reported apart
        const small = taps.info.filter((t) => t.miss === 4), icon = [...new Set(taps.info.map((t) => t.icon))];
        const fineLow = taps.fine.filter((f) => f.h < 24);
        results.push({ w, path, kind: "tap", ok: small.length === 0 && fineLow.length === 0, buttons: taps.info.length, partly: taps.info.filter((t) => t.miss > 0 && t.miss < 4).length, small, icon, fine: taps.fine, fineLow });
        console.log(`${small.length || fineLow.length ? "FAIL" : "OK  "} ${String(w).padStart(4)} ${path} tap: ${taps.info.length} i buttons (icon ${icon.join("/")} px), ${small.length} with no tap area; fine print ${taps.fine.map((f) => f.h).join("/")} px`);
        // 1. on screen
        const trig = await page.evaluate(TRIGGERS, MAX);
        let misses = 0;
        for (const t of trig) {
          for (const at of phone ? ["bottom", "left", "right"] : ["bottom"]) {
            const ready = await page.evaluate(({ i, at }) => { const b = document.querySelector(`[data-os-i="${i}"]`); if (!b) return false;
              b.scrollIntoView({ block: "center" }); const r = b.getBoundingClientRect();
              window.scrollBy(0, r.bottom - (innerHeight - 70));   // the button near the bottom of the window
              return at === "bottom" || (at === "left" ? r.left < innerWidth / 3 : r.right > (innerWidth * 2) / 3); }, { i: t.i, at });
            if (!ready) continue;
            await page.waitForTimeout(120);
            await page.evaluate((sel) => { document.querySelectorAll(sel).forEach((e) => { const cs = getComputedStyle(e);   // what already shows is not this button's
              if (cs.display !== "none" && cs.visibility !== "hidden" && e.getBoundingClientRect().width > 2) e.dataset.osSeen = "1"; else delete e.dataset.osSeen; }); }, FLOATS);
            const box = await page.locator(`[data-os-i="${t.i}"]`).boundingBox();
            if (!box) continue;
            await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
            await page.waitForTimeout(350);
            const m = await page.evaluate(({ sel, path0 }) => {
              const vw = document.documentElement.clientWidth, vh = innerHeight;
              const fresh = [...document.querySelectorAll(sel)].filter((e) => { const cs = getComputedStyle(e); const r = e.getBoundingClientRect();
                return !e.dataset.osSeen && (cs.position === "absolute" || cs.position === "fixed") && cs.display !== "none" && cs.visibility !== "hidden" && r.width > 2 && r.height > 2 && !e.closest("[aria-hidden=true]"); });
              return { moved: location.pathname !== path0, out: fresh.map((e) => { const r = e.getBoundingClientRect();
                const fixed = getComputedStyle(e).position === "fixed";
                return { sheet: fixed && (r.bottom >= vh - 1 || r.top <= 1) && r.width >= vw - 1, cls: e.tagName.toLowerCase() + "." + [...e.classList].join("."), role: e.getAttribute("role"), l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), vw, vh }; }) };
            }, { sel: FLOATS, path0: new URL(base + path).pathname });
            const bars = await page.evaluate(TOP, box.x + box.width / 2).catch(() => 0);
            // a bottom (or top) sheet spans the window and is held to its edge on purpose (SW-30: "on phone, big panels open as bottom sheets")
            const bad = m.out.filter((o) => !o.sheet && (o.l < 7 || o.r > o.vw - 7 || o.b > o.vh - 7 || o.t < bars - 1));
            if (bad.length) {
              misses += 1;
              results.push({ w, path, kind: "pop", ok: false, trigger: t.name, at, bars, bad });
              console.log(`FAIL ${String(w).padStart(4)} ${path} "${t.name}" (${at}): ${bad.map((o) => `${o.cls} ${o.l}–${o.r} × ${o.t}–${o.b} (screen ${o.vw}×${o.vh}, bars to ${Math.round(bars)})`).join("; ")}`);
              if (process.env.OS_SHOTS) await page.screenshot({ path: `${OUT}/${w}${path.replace(/\W+/g, "_")}_${t.i}_${at}.png` });
            } else if (m.out.length) results.push({ w, path, kind: "pop", ok: true, trigger: t.name, at, n: m.out.length });
            await page.keyboard.press("Escape");
            await page.waitForTimeout(80);
            const still = await page.evaluate((sel) => [...document.querySelectorAll(sel)].some((e) => !e.dataset.osSeen && getComputedStyle(e).display !== "none" && getComputedStyle(e).visibility !== "hidden" && e.getBoundingClientRect().width > 2 && ["absolute", "fixed"].includes(getComputedStyle(e).position)), FLOATS);
            if (still) { const b2 = await page.locator(`[data-os-i="${t.i}"]`).boundingBox().catch(() => null); if (b2) await page.mouse.click(b2.x + b2.width / 2, b2.y + b2.height / 2); await page.waitForTimeout(80); }
            if (m.moved) { await page.goBack().catch(() => {}); await page.waitForTimeout(800); await page.evaluate(TRIGGERS, MAX); }
          }
        }
        const opened = results.filter((r) => r.kind === "pop" && r.w === w && r.path === path).length;
        console.log(`${misses ? "FAIL" : "OK  "} ${String(w).padStart(4)} ${path} on screen: ${trig.length} triggers, ${opened} opened something, ${misses} off screen`);
      } catch (e) { results.push({ w, path, ok: false, error: String(e).slice(0, 200) }); console.log(`ERR  ${w} ${path}: ${String(e).slice(0, 160)}`); }
      await ctx.close();
    }
  }
} finally { await browser.close(); server?.kill(); }
fs.writeFileSync(`${OUT}/report.json`, JSON.stringify(results, null, 1));
const bad = results.filter((r) => r.ok === false);
console.log(bad.length ? `\n${bad.length} miss(es). Report: ${OUT}/report.json` : `\nEverything opened on screen and every tap area is in place. Report: ${OUT}/report.json`);
process.exit(bad.length ? 1 : 0);
