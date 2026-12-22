// The Chrome Web Store pictures (task #677, 18 Dec 2026), taken from the real extension in Chromium, on a plain public article (store/sample-article.html) with no
// sign-in and no member data. The company card shows the free showcase company exactly as FinLit answers a signed-out visitor.
//
//   screenshots/1-select.png          1280 x 800  a selection with the FinLit button beside it
//   screenshots/2-company-card.png    1280 x 800  the company card (light)
//   screenshots/3-glossary-card.png   1280 x 800  a glossary card (light)
//   screenshots/4-dark-mode.png       1280 x 800  the company card in dark mode
//   promo-tile-440x280.png            440 x 280   small promo tile: the pack's lockup as given, and one line
//   marquee-1400x560.png              1400 x 560  marquee promo tile: the lockup, two lines and the real card
//
// The two public answers the card needs are read from a folder of saved copies, so taking the pictures again sends nothing to the live site:
//   curl -s -o <dir>/search-index.json https://finlitventures.com/api/stocks/search-index
//   curl -s -o <dir>/RELIANCE.json https://finlitventures.com/api/ext/company/RELIANCE
// Run from finlit-platform, after python3 extension/make-icons.py:  node extension/store/make-store-pictures.mjs <dir>
// It needs Playwright's Chromium (require("playwright")). Never stretch, recolour or box the logo: it is placed as given.
import { createServer } from "node:http";
import { readFileSync, mkdirSync, mkdtempSync } from "node:fs";
import { join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { createRequire } from "node:module";

const { chromium } = createRequire(import.meta.url)("playwright");
const EXT = resolve("extension"), STORE = join(EXT, "store"), DATA = resolve(process.argv[2] || "");
const saved = { "/api/stocks/search-index": "search-index.json", "/api/ext/company/RELIANCE": "RELIANCE.json" };
for (const f of Object.values(saved)) readFileSync(join(DATA, f));   // fail early when a saved answer is missing

// The saved answers are given only to the extension itself: the one origin its service worker has (set once it starts), never echoed from a request.
let extOrigin = "";
const server = createServer((req, res) => {
  const path = req.url.split("?")[0];
  const cors = extOrigin && req.headers.origin === extOrigin
    ? { "Access-Control-Allow-Origin": extOrigin, "Access-Control-Allow-Credentials": "true", "Vary": "Origin", "Cache-Control": "no-store" }
    : { "Cache-Control": "no-store" };
  if (saved[path]) { res.writeHead(200, { ...cors, "Content-Type": "application/json" }); res.end(readFileSync(join(DATA, saved[path]))); return; }
  if (path === "/" || path === "/article") { res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }); res.end(readFileSync(join(STORE, "sample-article.html"))); return; }
  res.writeHead(404, cors); res.end();
});
await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
const base = `http://localhost:${server.address().port}`;

async function browser(colorScheme) {
  const ctx = await chromium.launchPersistentContext(mkdtempSync(join(tmpdir(), "finlit-ext-")), {
    channel: "chromium", headless: true, viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1, colorScheme,
    args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`],
  });
  let [sw] = ctx.serviceWorkers();
  if (!sw) sw = await ctx.waitForEvent("serviceworker");
  extOrigin = new URL(sw.url()).origin;   // chrome-extension://<the unpacked extension's id>
  await sw.evaluate((b) => chrome.storage.local.set({ apiBase: b }), base);   // the extension's own test switch: localhost only
  return ctx;
}

/** Selects the element's words with the mouse, as a person would, and returns where the FinLit button sits. */
async function select(page, id) {
  const r = await page.evaluate((i) => { const b = document.getElementById(i).getBoundingClientRect(); return { left: b.left, right: b.right, top: b.top, bottom: b.bottom }; }, id);
  const y = (r.top + r.bottom) / 2;
  await page.mouse.move(r.left + 1, y); await page.mouse.down(); await page.mouse.move(r.right - 1, y, { steps: 8 }); await page.mouse.up();
  await page.waitForTimeout(400);
  return { x: Math.max(6, Math.min(r.right + 4, 1280 - 38)) + 14, y: (r.bottom + 36 > 800 ? Math.max(6, r.top - 36) : r.bottom + 6) + 15 };
}

async function shot(colorScheme, id, file, open = true) {
  const ctx = await browser(colorScheme), page = await ctx.newPage();
  await page.goto(`${base}/article`); await page.waitForTimeout(500);
  const at = await select(page, id);
  if (open) { await page.mouse.click(at.x, at.y); await page.waitForTimeout(1200); await page.mouse.move(5, 795); await page.waitForTimeout(300); }
  await page.screenshot({ path: join(STORE, "screenshots", file) });
  await ctx.close();
}

mkdirSync(join(STORE, "screenshots"), { recursive: true });
await shot("light", "term", "1-select.png", false);
await shot("light", "company", "2-company-card.png");
await shot("light", "term", "3-glossary-card.png");
await shot("dark", "company", "4-dark-mode.png");

// the promo tiles: the light lockup exactly as given (its own SVG, scaled evenly) on the pack's cream (the background of brand/icon-512.png), FinLit's ink and green
const lockup = `data:image/svg+xml;base64,${readFileSync(resolve("frontend/public/brand/finlit-lockup-light.svg")).toString("base64")}`;
// where the company card sits in screenshots/2-company-card.png (the panel opens under the selection, 380 x 469 px with its border)
const PANEL = { x: 671, y: 297 };
const card = `data:image/png;base64,${readFileSync(join(STORE, "screenshots", "2-company-card.png")).toString("base64")}`;
const css = `*{margin:0;box-sizing:border-box}body{width:var(--w);height:var(--h);overflow:hidden;background:#F7F3EA;color:#1C1A15;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;display:flex;align-items:center}
.line{font-weight:600;letter-spacing:-.01em}.green{color:#1F6B49}img.logo{display:block;width:auto}`;
const tiles = [
  ["promo-tile-440x280.png", 440, 280, `<div style="width:100%;text-align:center"><img class="logo" src="${lockup}" style="height:70px;margin:0 auto 26px">
    <p class="line" style="font-size:21px">Select any term or company.</p><p class="line green" style="font-size:21px">See what it means, on the page.</p></div>`],
  ["marquee-1400x560.png", 1400, 560, `<div style="padding:0 0 0 96px;width:780px;flex:none"><img class="logo" src="${lockup}" style="height:112px;margin-bottom:40px">
    <p class="line" style="font-size:36px;line-height:1.25">Select any financial term<br>or listed company.</p><p class="line green" style="font-size:36px;line-height:1.25;margin-top:10px">See what it means, on the page.</p>
    <p style="font-size:18px;color:#5f5a4e;margin-top:22px">Reads only the words you select. Information only, not investment advice.</p></div>
    <div style="flex:none;width:381px;height:470px;margin-left:60px;border-radius:16px;box-shadow:0 18px 50px rgba(0,0,0,.18);
    background:url(${card}) -${PANEL.x}px -${PANEL.y}px / 1280px 800px no-repeat"></div>`],
];
const ctx = await chromium.launch();
for (const [file, w, h, body] of tiles) {
  const page = await ctx.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  await page.setContent(`<!doctype html><html><head><meta charset="utf-8"><style>:root{--w:${w}px;--h:${h}px}${css}</style></head><body>${body}</body></html>`);
  await page.waitForTimeout(200);
  await page.screenshot({ path: join(STORE, file) });
  await page.close();
}
await ctx.close();
server.close();
console.log("store pictures written to extension/store/");
