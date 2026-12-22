// Task #849: the site's pictures and clip of the browser extension, taken from the real extension on the site's own page, signed out and offline.
//   frontend/public/landing/tools/browser-extension-light.webp      1200 x 750, the page as it opens
//   frontend/public/landing/golive/posters/browser-extension.jpg     960 x 540, the page as it opens
//   frontend/public/landing/golive/clips/browser-extension.mp4       960 x 540, H.264, 15 fps, 6.7 s, no sound: a term is selected and its card opens
//
//   cd frontend && npm run build && npx vite preview --port 4710 --strictPort &
//   NODE_PATH=$(npm root -g) node scripts/record-extension-pictures.mjs http://localhost:4710 [extension-folder] [work-dir]
//
// The page is opened at https://finlitventures.com, the only address where it can see that the extension is installed, but nothing is asked of the live
// site: its files come from the local build, every /api call is answered here as for a signed-out visitor, and every other address is refused.
// The glossary card needs no network (the glossary is inside the extension). Needs ffmpeg on PATH (or FFMPEG=/path).
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium, FE, ROOT, FFMPEG, SITE, OVERLAY, sleep, moveTo, hover, scrollTo } from "./landing-recording.mjs";

const BASE = (process.argv[2] || "http://localhost:4710").replace(/\/$/, "");
const EXT = path.resolve(process.argv[3] || path.join(ROOT, "extension"));
const WORK = path.resolve(process.argv[4] || fs.mkdtempSync(path.join(os.tmpdir(), "finlit-ext-")));
const LAND = path.join(FE, "public/landing"), LEN = 6.7, TERM = "Return on equity";

async function open(width, height, scale, video) {
  const size = { width, height };
  const ctx = await chromium.launchPersistentContext(fs.mkdtempSync(path.join(WORK, "profile-")), {
    channel: "chromium", headless: true, viewport: size, deviceScaleFactor: scale, colorScheme: "light", serviceWorkers: "allow",
    args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`], ...(video ? { recordVideo: { dir: path.join(WORK, "raw"), size } } : {}),
  });
  const [sw] = ctx.serviceWorkers().length ? ctx.serviceWorkers() : [await ctx.waitForEvent("serviceworker")];
  await sw.evaluate((b) => chrome.storage.local.set({ apiBase: b }), BASE);   // the extension's own test switch: localhost only
  await ctx.route((u) => /^https?:$/.test(u.protocol), async (r) => {
    const u = new URL(r.request().url());
    if (u.origin !== SITE) return r.abort();
    if (u.pathname.startsWith("/api/") || u.pathname === "/version.json") return r.fulfill({ status: 401, contentType: "application/json", body: '{"detail":"Not signed in"}' });
    return r.fulfill({ response: await r.fetch({ url: BASE + u.pathname + u.search }) });
  });
  await ctx.addInitScript(() => { try { localStorage.setItem("finlit-theme", "light"); sessionStorage.setItem("finlit-splash", "1"); } catch { /* none */ } });
  if (video) await ctx.addInitScript(OVERLAY);
  const page = await ctx.newPage(), t0 = Date.now();
  await page.goto(SITE + "/browser-extension"); await page.waitForSelector("text=You're all set", { timeout: 15000 });   // the page itself sees the extension
  const no = page.getByRole("button", { name: "Decline", exact: true }); await no.waitFor({ timeout: 8000 }); await no.click(); await no.waitFor({ state: "hidden" });   // analytics declined
  await page.mouse.move(-10, -10); await sleep(1500);
  return { ctx, page, t0 };
}

fs.mkdirSync(path.join(WORK, "raw"), { recursive: true });
const ff = (...a) => execFileSync(FFMPEG, ["-y", "-v", "error", ...a]);
{ const { ctx, page } = await open(1200, 750, 1); const png = path.join(WORK, "tool.png"); await page.screenshot({ path: png }); await ctx.close();
  ff("-i", png, "-c:v", "libwebp", "-quality", "82", "-compression_level", "6", path.join(LAND, "tools/browser-extension-light.webp")); }
{ const { ctx, page } = await open(1440, 810, 1); const png = path.join(WORK, "poster.png"); await page.screenshot({ path: png }); await ctx.close();
  ff("-i", png, "-vf", "scale=960:540:flags=lanczos", "-q:v", "8", path.join(LAND, "golive/posters/browser-extension.jpg")); }
{ const { ctx, page, t0 } = await open(1440, 810, 1, true);
  await moveTo(page, 760, 300, 10); const from = (Date.now() - t0) / 1000;
  await hover(page, page.locator("main h1").first(), 600, 0.3); await sleep(250);
  const mark = page.locator(".ext-try mark").filter({ hasText: TERM }).first();
  await scrollTo(page, await mark.evaluate((e) => e.getBoundingClientRect().top + scrollY - 260), 1100); await sleep(150);
  const b = await mark.boundingBox(), y = b.y + b.height / 2;
  await moveTo(page, b.x + 1, y, 600); await page.mouse.down(); await moveTo(page, b.x + b.width - 1, y, 450); await page.mouse.up(); await sleep(450);
  // the FinLit button sits under the end of the selection (extension/content.js); its shadow root is closed, so it is pressed by its place
  await moveTo(page, b.x + b.width + 18, b.y + b.height + 21, 400); await sleep(150); await page.mouse.down(); await sleep(80); await page.mouse.up(); await sleep(400);
  await moveTo(page, b.x + b.width + 460, y + 40, 500); await sleep(2600);
  await page.screenshot({ path: path.join(WORK, "clip-end.png") }); await sleep(600);
  const video = page.video(); await ctx.close();
  ff("-i", await video.path(), "-vf", `trim=start=${from.toFixed(3)},setpts=PTS-STARTPTS,scale=960:540:flags=lanczos,fps=15,format=yuv420p,tpad=stop_mode=clone:stop_duration=${LEN},trim=duration=${LEN}`,
    "-an", "-c:v", "libx264", "-profile:v", "high", "-preset", "veryslow", "-tune", "stillimage", "-crf", process.env.CRF || "30", "-maxrate", "600k", "-bufsize", "1200k", "-g", "30",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart", path.join(LAND, "golive/clips/browser-extension.mp4")); }
console.log("done; work files in", WORK);
