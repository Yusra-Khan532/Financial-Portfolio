// The search pipeline's phone speed check (S6, task #666; the same check as the 12 Dec 2026 audit, docs/search-growth/AUDIT-2026-12-12.md):
// Playwright as a Pixel 5, the CPU 4x slower, 150 ms latency, 1.6 Mbps down / 750 kbps up. For each address it loads the page twice in one
// browser profile (cold: empty cache; warm: the second visit) and prints the main content time (largest contentful paint), the layout shift
// (CLS), the requests and the bytes over the wire, and the API calls among them.
//
//   node scripts/phone-speed.mjs http://127.0.0.1:4180 / /stocks/TCS          (a local build: scripts/speed-server.mjs)
//   SCROLL=1 ...      (after the first view, scroll to the end of the page and count what loads as sections come into view)
//   COLD_ONLY=1 ...   (one load per address, no second visit: use it for the live site)
//   RUNS=3 node scripts/phone-speed.mjs ...                                    (the median of 3 runs per address)
//   NOTICE=answered ...   (as a visitor who has answered the cookie notice: on a first visit the notice's text is the largest text on most pages, so
//                          it is their "main content" in the numbers; this reads the page's own)
//   HAR=/path/home.har node scripts/phone-speed.mjs https://finlitventures.com /   (also save what was fetched, to replay locally)
//
// Never point it at the live site in a loop: the server is small. One load to compare is enough.
import { chromium, devices } from "playwright";
import { createHash, X509Certificate } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [base, ...paths] = process.argv.slice(2);
if (!base || !paths.length) { console.error("usage: node scripts/phone-speed.mjs <base url> <path> [path...]"); process.exit(2); }
const RUNS = Number(process.env.RUNS || 1);
const SETTLE_MS = Number(process.env.SETTLE_MS || 6000);   // quiet time after the load event before the numbers are read
const CAP_MS = Number(process.env.CAP_MS || 60000);
const JSON_OUT = process.env.JSON === "1";
const VERBOSE = process.env.VERBOSE === "1";

const THROTTLE = { offline: false, latency: 150, downloadThroughput: (1.6 * 1024 * 1024) / 8, uploadThroughput: (750 * 1024) / 8 };

async function visit(context, url) {
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", THROTTLE);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  const reqs = new Map();
  cdp.on("Network.requestWillBeSent", (e) => { if (!reqs.has(e.requestId)) reqs.set(e.requestId, { url: e.request.url, type: e.type, bytes: 0, cached: false, status: 0, t0: e.timestamp, prio: e.request.initialPriority }); });
  cdp.on("Network.responseReceived", (e) => { const r = reqs.get(e.requestId); if (r) { r.status = e.response.status; r.cached = !!(e.response.fromDiskCache || e.response.fromServiceWorker || e.response.fromPrefetchCache); r.type = e.type; } });
  cdp.on("Network.requestServedFromCache", (e) => { const r = reqs.get(e.requestId); if (r) r.cached = true; });
  cdp.on("Network.loadingFinished", (e) => { const r = reqs.get(e.requestId); if (r) { r.bytes = e.encodedDataLength; r.t1 = e.timestamp; } });
  cdp.on("Network.loadingFailed", (e) => { const r = reqs.get(e.requestId); if (r) r.failed = e.errorText; });
  await page.addInitScript(() => {
    window.__speed = { lcp: 0, lcpEl: "", cls: 0 };
    new PerformanceObserver((l) => { for (const e of l.getEntries()) { window.__speed.lcp = e.startTime; const el = e.element; window.__speed.lcpEl = el ? `${el.tagName.toLowerCase()}${el.className && typeof el.className === "string" ? "." + el.className.split(" ").slice(0, 2).join(".") : ""} ${(el.textContent || "").trim().slice(0, 60)}` : e.url || ""; } }).observe({ type: "largest-contentful-paint", buffered: true });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__speed.cls += e.value; }).observe({ type: "layout-shift", buffered: true });
  });
  // the browser's "do not track me" signal counts as Decline (lib/analytics.ts), so the notice does not open
  if (process.env.NOTICE === "answered") await page.addInitScript(() => { Object.defineProperty(navigator, "globalPrivacyControl", { value: true }); });
  const t0 = Date.now();
  await page.goto(url, { waitUntil: "load", timeout: CAP_MS }).catch(() => undefined);
  // settle: wait until no request has started for SETTLE_MS (or the cap)
  let last = reqs.size, quietSince = Date.now();
  while (Date.now() - t0 < CAP_MS) {
    await page.waitForTimeout(500);
    if (reqs.size !== last) { last = reqs.size; quietSince = Date.now(); }
    else if (Date.now() - quietSince >= SETTLE_MS) break;
  }
  const before = reqs.size;
  if (process.env.SCROLL === "1") {   // then read the whole page the way a reader does: scroll to the end in screen steps, and let it settle again
    for (let i = 0; i < 80; i++) {
      const done = await page.evaluate(() => { window.scrollBy(0, window.innerHeight * 0.9); return window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 4; });
      await page.waitForTimeout(400);
      if (done) break;
    }
    let last2 = reqs.size, quiet2 = Date.now(); const t1 = Date.now();
    while (Date.now() - t1 < CAP_MS) { await page.waitForTimeout(500); if (reqs.size !== last2) { last2 = reqs.size; quiet2 = Date.now(); } else if (Date.now() - quiet2 >= SETTLE_MS) break; }
  }
  const s = await page.evaluate(() => ({ ...window.__speed, fcp: performance.getEntriesByName("first-contentful-paint")[0]?.startTime || 0 }));
  const list = [...reqs.values()].filter((r) => !r.url.startsWith("data:"));
  const net = list.filter((r) => !r.cached);
  const out = {
    url, firstView: [...reqs.values()].slice(0, before).filter((r) => !r.url.startsWith("data:")).length, lcp: Math.round(s.lcp), fcp: Math.round(s.fcp), cls: Number(s.cls.toFixed(3)), lcpEl: s.lcpEl,
    requests: list.length, network: net.length, kb: Math.round(net.reduce((a, r) => a + r.bytes, 0) / 1024),
    api: list.filter((r) => new URL(r.url).pathname.startsWith("/api/")).length,
    js: list.filter((r) => r.type === "Script").length, css: list.filter((r) => r.type === "Stylesheet").length,
    fonts: list.filter((r) => r.type === "Font").length, images: list.filter((r) => r.type === "Image").length,
    failed: list.filter((r) => r.failed || r.status >= 400).length,
  };
  const start = list[0]?.t0 || 0, ms = (t) => (t ? String(Math.round((t - start) * 1000)).padStart(6) : "     -");
  if (VERBOSE) for (const r of list) console.error(`${ms(r.t0)} ${ms(r.t1)} ${(r.prio || "").padEnd(8)} ${r.cached ? "cache" : String(r.status).padStart(5)} ${String(Math.round(r.bytes / 1024)).padStart(5)} KB ${r.type?.padEnd(10)} ${r.url.replace(base, "")}${r.failed ? " FAILED " + r.failed : ""}`);
  await page.close();
  return out;
}

const median = (xs) => { const a = [...xs].sort((x, y) => x - y); return a[Math.floor(a.length / 2)]; };
// The local stand-in's certificate (scripts/speed-server.mjs), trusted by its key so the browser caches as it would on the live site.
const args = [];
const certFile = join(tmpdir(), "finlit-speed-tls", "c.pem");
if (/^https:\/\/(127\.0\.0\.1|localhost)/.test(base) && existsSync(certFile)) {
  const spki = new X509Certificate(readFileSync(certFile)).publicKey.export({ type: "spki", format: "der" });
  args.push(`--ignore-certificate-errors-spki-list=${createHash("sha256").update(spki).digest("base64")}`);
}
const browser = await chromium.launch({ args });
const results = [];
for (const p of paths) {
  const runs = { cold: [], warm: [] };
  for (let i = 0; i < RUNS; i++) {
    const har = process.env.HAR && i === 0 ? { recordHar: { path: process.env.HAR.replace(/(\.har)?$/, `-${p.replace(/\W+/g, "_") || "home"}.har`), content: "embed" } } : {};
    const context = await browser.newContext({ ...devices["Pixel 5"], ...har });
    runs.cold.push(await visit(context, base + p));
    if (process.env.COLD_ONLY !== "1") runs.warm.push(await visit(context, base + p));
    await context.close();
  }
  for (const kind of ["cold", "warm"]) {
    const rs = runs[kind];
    if (!rs.length) continue;
    const row = { path: p, kind, ...rs[0] };
    for (const k of ["lcp", "fcp", "cls", "firstView", "requests", "network", "kb", "api", "js", "css", "fonts", "images", "failed"]) row[k] = median(rs.map((r) => r[k]));
    results.push(row);
    if (!JSON_OUT) console.log(`${p.padEnd(14)} ${kind}  main content ${(row.lcp / 1000).toFixed(2)} s  first paint ${(row.fcp / 1000).toFixed(2)} s  shift ${row.cls}  requests ${row.requests}${process.env.SCROLL === "1" ? ` (${row.firstView} before scrolling)` : ""} (${row.network} over the network, ${row.kb} KB; API ${row.api}, JS ${row.js}, CSS ${row.css}, fonts ${row.fonts}, images ${row.images}, failed ${row.failed})  LCP: ${row.lcpEl}`);
  }
}
if (JSON_OUT) console.log(JSON.stringify(results, null, 1));
await browser.close();
