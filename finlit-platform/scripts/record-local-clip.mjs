// Task #849: records one tool clip and its preview picture of the landing page from a local copy of the whole site, for a page that needs a member's
// session. Nothing is asked of the live site. Same length, size, cursor and format as record-tool-clips.mjs, with room for
// more bits so the scroll stays sharp (as patch-landing-logo.py does).
//
//   NODE_PATH=$(npm root -g) node scripts/record-local-clip.mjs <local-url> <state.json> <slug> <page address> [out-dir]
//   e.g. ... http://127.0.0.1:8000 state.json reverse-valuation "/reverse-valuation?symbol=RELIANCE"
//        ANSWERS=./clip-answers-market-events.mjs ... market-events-index /premium/markets
//        SCROLL=420 ... correlation-charts "/graphs/advanced/valuation?mode=history&c=RELIANCE"
//
// <local-url>: the backend (finlit.api.create_app) serving frontend/dist, its database filled from the saved answers in backend/tests/fixtures/finedge
// (worker.refresh_universe and worker.ingest_one, FINEDGE_MODE=fixtures: RELIANCE as of 29 Sep 2026; the page prints that date). <state.json>: Playwright's
// storage state of a made-up Platinum member of that local database. A company without a logo file shows its initials, which the local copy always does.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium, FE, FFMPEG, OVERLAY, open, sleep, moveTo, hover, scrollTo } from "./landing-recording.mjs";

const [LOCAL, STATE, SLUG, ADDRESS, OUT = path.join(FE, "public/landing/golive")] = process.argv.slice(2);
if (!ADDRESS || !/^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(LOCAL)) throw new Error("usage: record-local-clip.mjs http://127.0.0.1:<port> state.json slug /address [out-dir]");
const W = 1440, H = 810, LEN = 6.7;
const WORK = fs.mkdtempSync(path.join(os.tmpdir(), "finlit-local-clip-"));

const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1, serviceWorkers: "block", storageState: STATE, recordVideo: { dir: WORK, size: { width: W, height: H } } });
await ctx.addInitScript(() => { localStorage.setItem("finlit-theme", "light"); sessionStorage.setItem("finlit-splash", "1");
  Object.defineProperty(navigator, "globalPrivacyControl", { value: true }); });   // analytics declined, so no cookie banner
await ctx.addInitScript(OVERLAY);
// the site's own rules for a company's logo or initials: a page opened directly, without the search or the forum, does not load styles/search.css
const LOGO_CSS = fs.readFileSync(path.join(FE, "src/styles/search.css"), "utf8").split("\n").filter((l) => /^\.(gs-logo|cl-in)/.test(l)).join("\n");
await ctx.addInitScript((css) => document.addEventListener("DOMContentLoaded", () => { const st = document.createElement("style"); st.textContent = css; document.head.append(st); }), LOGO_CSS);
await ctx.route((u) => u.origin !== LOCAL, (r) => r.abort());
// ANSWERS=<module>: made-up answers for a page whose data the local copy does not hold; a name ending in "/" answers everything under it
const ANSWERS = process.env.ANSWERS ? (await import(new URL(process.env.ANSWERS, import.meta.url))).default : {};
await ctx.route((u) => u.origin === LOCAL && u.pathname.startsWith("/api/"), (r) => {
  const p = new URL(r.request().url()).pathname, hit = ANSWERS[p] ?? Object.entries(ANSWERS).find(([k]) => k.endsWith("/") && p.startsWith(k))?.[1];
  return hit ? r.fulfill({ json: hit }) : r.fallback();
});
await ctx.route("**/version.json*", (r) => r.fulfill({ status: 404, body: "" }));   // no "new version" bar

const page = await ctx.newPage(), t0 = Date.now(), errors = [];
page.on("response", (r) => { if (r.status() >= 500) errors.push(`${r.status()} ${r.url()}`); });
await open(page, LOCAL + ADDRESS, 3500);
await page.mouse.move(-10, -10); await sleep(400);
const shot = path.join(WORK, "page.png");
const cursor = (v) => page.evaluate((x) => { const c = document.getElementById("tour-cur"); if (c) c.style.visibility = x; }, v);
await cursor("hidden"); await page.screenshot({ path: shot }); await cursor("");   // the preview picture has no cursor
const from = (Date.now() - t0) / 1000;
await moveTo(page, 760, 300, 10);
await hover(page, page.locator("main h1").first(), 800, 0.3);
await sleep(500);
await scrollTo(page, Number(process.env.SCROLL || 900), 3000);   // SCROLL: less, for a page whose picture sits near its top
await sleep(200);
await moveTo(page, 820, 520, 800);
await sleep(1500);
const video = page.video(); await page.close();
const raw = await video.path(); await ctx.close(); await browser.close();
if (errors.length) throw new Error("the page had failed calls:\n" + errors.join("\n"));
execFileSync(FFMPEG, ["-y", "-v", "error", "-i", raw, "-vf", `trim=start=${from.toFixed(3)}:end=${(from + LEN).toFixed(3)},setpts=PTS-STARTPTS,scale=960:540:flags=lanczos,fps=15,format=yuv420p,tpad=stop_mode=clone:stop_duration=1`, "-frames:v", "101",
  "-an", "-c:v", "libx264", "-profile:v", "high", "-preset", "veryslow", "-tune", "stillimage", "-crf", "30", "-maxrate", "1200k", "-bufsize", "2400k", "-g", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path.join(OUT, "clips", SLUG + ".mp4")]);
execFileSync(FFMPEG, ["-y", "-v", "error", "-i", shot, "-vf", "scale=960:540:flags=lanczos", "-q:v", "8", path.join(OUT, "posters", SLUG + ".jpg")]);
console.log("done:", SLUG);
