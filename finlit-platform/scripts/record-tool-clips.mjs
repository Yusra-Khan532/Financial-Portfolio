// Task #598: records the landing page's tool clips and preview pictures on the current site (the pack's own were made on the old header and side rail):
//   frontend/public/landing/golive/clips/<name>.mp4   one per entry of CLIPS in src/landing/goliveData.js: 960 x 540, H.264, 15 fps, about 6.7 s, no sound
//   frontend/public/landing/golive/posters/<slug>.jpg  one per tool (the first frame of its clip, or of its page for the six tools that play a part of the
//                                                      product tour), the picture the landing page shows when a tool is pointed at; 960 x 540
//
//   cd frontend && npm run build && npx vite preview --port 4710 --strictPort &
//   NODE_PATH=$(npm root -g) node ../scripts/record-tool-clips.mjs http://localhost:4710 [work-dir] [name ...]
//
// The pages come from the local build but are opened at https://finlitventures.com, signed in as a Gold member (scripts/landing-recording.mjs says
// which answers are live and which are saved figures). Each clip: the page at the top once it has loaded, the cursor going to the title, then an eased
// scroll down the page and a pause; recorded at 1440 x 810 and scaled to 960 x 540. Only the names given are recorded when any are given.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium, FE, FFMPEG, SITE, OVERLAY, prepare, open, sleep, moveTo, hover, click, scrollTo } from "./landing-recording.mjs";

const LOCAL = (process.argv[2] || "http://localhost:4710").replace(/\/$/, "");
const WORK = path.resolve(process.argv[3] || fs.mkdtempSync(path.join(os.tmpdir(), "finlit-clips-")));
const PICK = process.argv.slice(4);
const COOKIE_SET = !!process.env.FINLIT_COOKIE;
const OUT = process.env.OUT_DIR ? path.resolve(process.env.OUT_DIR) : path.join(FE, "public/landing/golive");   // OUT_DIR: a trial folder, to look at before the files are replaced
const W = 1440, H = 810, LEN = 6.7;
const { AREAS, CLIPS } = await import(path.join(FE, "src/landing/goliveData.js"));
const slug = (n) => n.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");   // recSlug in src/landing/golive.js

// the page of each tool (AREAS), and of the two clip names that are not a tool's own name
const PATHS = Object.fromEntries(AREAS.flatMap((a) => a.tools.map((t) => [t[1], t[6]])));
PATHS["Query builder"] = "/query-builder";
// the pages that open on a view needing more than a visitor's answers, and a few steps that show the tool at work (run after the cursor reaches the title)
const AT = { "Sector Pulse": "/sectors?show=industries", "Sector Rotation": "/sectors/rotation?show=industries", "FinLit AI": "/", "Stress Lab": "/research/stress-lab/ASIANPAINT",
  "Superinvestor portfolios": "/superinvestors?tab=all" };   // All named holders: the filings as written (Tracked investors needs a member's own session)
// set before the preview picture is taken: a topic and its first press release opened in the reader, so the picture never opens on one company's court case
// or penalty (pressed in the page, so the drawn cursor stays away)
const business = async (p) => { await p.locator("main button").filter({ hasText: "Orders, deals & business" }).first().evaluate((b) => b.click()); await sleep(900);
  await p.locator("main").getByText(/^Press release/).first().evaluate((r) => r.click()); await sleep(700); };
const BEFORE = { "News & filings": business, "News sentiments": business };
const typeIn = async (p, box, text) => { await click(p, box, 650); await box.pressSequentially(text, { delay: 70 }); await sleep(1600); return true; };
const STEPS = {
  // the example query is filled in and run (the live site answers a visitor's query too)
  "Query builder": async (p) => { await click(p, p.getByRole("button", { name: /Try this example/ }).first(), 700); await sleep(700);
    await click(p, p.getByRole("button", { name: /Run this query/ }).first(), 650); await sleep(1200); await scrollTo(p, 520, 1500, true); return true; },
  // a member's own lists are not in the repo: the empty page a new member sees, and a fund or ETF looked up to add (the search is the live site's)
  "MF portfolio": (p) => typeIn(p, p.getByPlaceholder(/Add a fund by name or ISIN/).first(), "Parag Parikh Flexi"),
  "ETF portfolio": (p) => typeIn(p, p.getByPlaceholder(/Add an ETF by name, symbol or ISIN/).first(), "NIFTYBEES"),
  // the assistant opens and a question is typed (not sent: an answer needs a member's own session)
  "FinLit AI": async (p) => { await click(p, p.getByRole("button", { name: /Ask FinLit AI/ }).first(), 700); await sleep(900);
    const box = p.getByPlaceholder(/Ask anything/).first(); await click(p, box, 600); await box.pressSequentially("How has Reliance's profit changed in 5 years?", { delay: 45 }); await sleep(600); return true; },
  // the biggest companies are picked and the table is read (a visitor's query, answered live)
  "Stock screener": async (p) => { await click(p, p.getByRole("button", { name: /^Large/ }).first(), 700); await sleep(1100); await scrollTo(p, 420, 1800); await sleep(500); return true; },
  "Results": async (p) => { await scrollTo(p, 330, 1600); await sleep(300); await moveTo(p, 620, 420, 800); await sleep(500); return true; },
  // part of News & filings since task #752: the feed narrowed by the tone of the wording
  "News sentiments": async (p) => { await click(p, p.locator("main button").filter({ hasText: /^\W*Neutral\W*\d/ }).first(), 700); await sleep(900); await scrollTo(p, 420, 1500); await sleep(400); return true; },
  "Compare companies": async (p) => { await scrollTo(p, 520, 1800); await sleep(500); await click(p, p.getByRole("tab", { name: "Financials" }).first(), 700); await sleep(1200); return true; },
};

// not recorded here: their pages show nothing without a Gold member's own session (the market events feeds and a company's DCF figures), and the
// repo holds no saved copy; their clips and pictures stay as they are until FINLIT_COOKIE is set
const NEEDS_SESSION = COOKIE_SET ? [] : ["Market events & index", "Reverse valuation"];
// FinLit AI opens on the home page, so its picture is taken at the end instead: the assistant open with the question typed (no cursor)
const POSTER_AT_END = ["FinLit AI"];

async function record(ctx, name, url) {
  const page = await ctx.newPage();
  const t0 = Date.now();
  await open(page, SITE + url, 2600);
  await page.keyboard.press("Escape").catch(() => {});   // a first-visit guide, if one opened
  for (const b of await page.getByRole("button", { name: /^(Skip tour|Skip|Not now|Close)$/ }).all()) if (await b.isVisible().catch(() => false)) await b.click().catch(() => {});
  if (BEFORE[name]) await BEFORE[name](page);
  await page.mouse.move(-10, -10); await sleep(400);
  const cursor = (v) => page.evaluate((x) => { const c = document.getElementById("tour-cur"); if (c) c.style.visibility = x; }, v);
  await cursor("hidden");   // closing a guide above may have left it in view
  const shot = path.join(WORK, slug(name) + ".png"); await page.screenshot({ path: shot }); await cursor("");   // the preview picture: the page as it opens, no cursor
  const from = (Date.now() - t0) / 1000;
  await moveTo(page, 760, 300, 10);
  const h1 = page.locator("main h1").first();
  if (await h1.isVisible().catch(() => false)) await hover(page, h1, 800, 0.3); else await moveTo(page, 600, 260, 800);
  await sleep(500);
  if (!(STEPS[name] && await STEPS[name](page))) {
    const room = await page.evaluate(() => { const m = document.querySelector("main"); return Math.max(0, (m ? m.getBoundingClientRect().bottom + scrollY : document.documentElement.scrollHeight) - innerHeight); });   // not into the footer
    await scrollTo(page, Math.min(room, 900), 3000); await sleep(200);
    await moveTo(page, 820, 520, 800);
  }
  await sleep(900);
  const to = (Date.now() - t0) / 1000;
  if (POSTER_AT_END.includes(name)) {   // after the part the clip uses, so the hidden cursor never shows in it
    await cursor("hidden"); await page.screenshot({ path: shot }); await cursor("");
  }
  await sleep(600); const video = page.video(); await page.close();   // a little more than is used, so the end is never cut
  return { raw: await video.path(), from, to, shot };
}

function encode(c, out) {
  const end = Math.min(c.to, c.from + LEN), pad = Math.max(0, LEN - (end - c.from));
  execFileSync(FFMPEG, ["-y", "-v", "error", "-i", c.raw, "-vf", `trim=start=${c.from.toFixed(3)}:end=${end.toFixed(3)},setpts=PTS-STARTPTS,scale=960:540:flags=lanczos,fps=15,format=yuv420p,tpad=stop_mode=clone:stop_duration=${(pad + 1).toFixed(3)},trim=duration=${LEN}`,
    "-an", "-c:v", "libx264", "-profile:v", "high", "-preset", "veryslow", "-tune", "stillimage", "-crf", process.env.CRF || "30", "-maxrate", "600k", "-bufsize", "1200k", "-g", "30",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]);
}
const poster = (png, out) => execFileSync(FFMPEG, ["-y", "-v", "error", "-i", png, "-vf", "scale=960:540:flags=lanczos", "-q:v", "8", out]);

const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1, serviceWorkers: "block", recordVideo: { dir: path.join(WORK, "raw"), size: { width: W, height: H } } });
await prepare(ctx, "light", WORK, LOCAL, "platinum");   // Platinum, so Stress Lab (a Platinum tool) opens too
await ctx.addInitScript(OVERLAY);
// every tool with a clip, and the six that play a part of the tour (their picture only)
const names = [...new Set([...Object.keys(CLIPS), ...Object.keys(PATHS)])].filter((n) => (!PICK.length || PICK.includes(n)) && !NEEDS_SESSION.includes(n));
const done = new Map();
for (const name of names) {
  const clip = CLIPS[name] ? path.join(FE, "public", CLIPS[name]) : null;
  if (clip && done.has(clip)) { poster(done.get(clip), path.join(OUT, "posters", slug(name) + ".jpg")); continue; }   // two names share query-builder.mp4
  const c = await record(ctx, name, AT[name] || PATHS[name]);
  if (clip) { encode(c, path.join(OUT, "clips", path.basename(clip))); done.set(clip, c.shot); }
  poster(c.shot, path.join(OUT, "posters", slug(name) + ".jpg"));
  console.log(name, clip ? path.basename(clip) : "(picture only)", `${(c.to - c.from).toFixed(1)} s`);
}
await ctx.close(); await browser.close();
console.log("done; work files in", WORK);
