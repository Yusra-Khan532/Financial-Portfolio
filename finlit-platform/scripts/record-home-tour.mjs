// NOT the tour on the site since 1 Jan 2027: the owner supplied a new one (50 s, docs/tasks/598-landing-videos-checklist.md says how its files were made).
// Running this writes over it, and the times CH and REC in src/landing/golive.js no longer match LEN below.
// Records the landing page's product tour (task #310 part H; both themes since task #400, so the site's header and logo in it are the current ones):
// frontend/public/landing/finlit-tour-light-720p.mp4 (THEME=light, the default) or finlit-tour-dark-720p.mp4 (THEME=dark), and the posters,
// finlit-tour-light-poster.webp (the FinLit Prism report card) and finlit-tour-dark-poster.webp (the same card in the dark theme).
//
//   cd frontend && npm run build && npx vite preview --port 4710 --strictPort &
//   NODE_PATH=$(npm root -g) THEME=dark ONLY=video node ../scripts/record-home-tour.mjs http://localhost:4710 [work-dir]
//
// Every section is cut to a fixed length (LEN below), padded with its last frame when it played shorter, so each section starts where the landing page's
// chapter buttons (CH in src/landing/golive.js) and the tool previews (REC there) expect it, whatever the theme and however fast the pages loaded.
//
// How it records: Playwright's chromium at 1440 x 900 (recordVideo), signed in as a Gold member who is NOT an administrator, with the API answers that
// scripts/landing-recording.mjs describes (the live site's figures; the saved RELIANCE Prism report, the pack's 12-share portfolio and, for Sector
// Pulse and Sector Rotation, the site's saved nightly outputs, unless FINLIT_COOKIE holds a Gold member's session).
// A drawn cursor and a caption per section are added on top of the page (the headless browser draws no cursor). Each section is cut from the raw
// recording without its loading time, cropped to 16:9 (the top 1440 x 810, so the header stays), scaled to 1280 x 720 and joined with short cross-fades,
// then encoded as H.264 (High, yuv420p, 30 fps, no sound, faststart) at about the dark file's bitrate. Needs ffmpeg on PATH (or FFMPEG=/path).
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium, FE, FFMPEG, SITE, OVERLAY, prepare, open as openAt, sleep, moveTo, hover, click, scrollTo, topOf, caption } from "./landing-recording.mjs";

const BASE = (process.argv[2] || "http://localhost:4710").replace(/\/$/, "");
const WORK = path.resolve(process.argv[3] || fs.mkdtempSync(path.join(os.tmpdir(), "finlit-tour-")));
const OUT = path.join(FE, "public/landing");
const W = 1440, H = 900, CROP_H = 810;   // recorded size, and the 16:9 part that is kept
const THEME = process.env.THEME === "dark" ? "dark" : "light";
// the length of each section and of the end card, in seconds, cross-fades included: section k starts at the sum of the earlier ones minus one 0.4 s fade each,
// that is at 0, 6, 9.8, 17.8, 24, 29 and 36.8 s, the chapters of src/landing/golive.js (CH and REC); a test checks the two agree
const LEN = [6.4, 4.2, 8.4, 6.6, 5.4, 8.2, 5.4, 3.4];
fs.mkdirSync(path.join(WORK, "raw"), { recursive: true });
// task #598: the pages come from the local build at BASE but are opened at https://finlitventures.com (scripts/landing-recording.mjs)
const open = (page, url, settle) => openAt(page, SITE + url, settle);

// ------------------------------------------------------------------------------------------------ the tour: seven sections, then the end card
const SECTIONS = [
  ["/advanced-score-screener", "Advanced screener", "Every company on the FinLit Prism rating and its four parts", async (p) => {
    // the search is filled before the cut, so the section opens on the company's row with its rating and its four parts
    const box = p.getByPlaceholder("Company name or symbol").first();
    await box.fill("Reliance Industries"); await sleep(900);
    await p.evaluate((y) => scrollTo(0, y), (await topOf(p, box)) - 70); await sleep(400);
    return async () => {
      await sleep(250); await hover(p, p.locator("tbody tr").first().locator("td").nth(5), 800); await sleep(500);
      await hover(p, p.locator("tbody tr").first().locator("td").nth(6), 450); await sleep(300);
      await hover(p, p.locator("tbody tr").first().locator("td").nth(7), 450); await sleep(300);
      await click(p, p.getByRole("button", { name: /^Columns/ }).first(), 700); await sleep(1500);
      await p.keyboard.press("Escape"); await sleep(150);
    };
  }],
  ["/stocks/RELIANCE", "Company report", "Every listed company, scored and explained", async (p) => async () => {
    await sleep(200); await hover(p, p.getByText("58.4").first(), 600); await sleep(300);
    await click(p, p.getByText("Trading details").first(), 550); await sleep(500);
    await scrollTo(p, 640, 1000); await sleep(100);
    await moveTo(p, 640, 560, 500); await sleep(300);
  }],
  ["/prism/RELIANCE", "FinLit Prism", "Financial health in four parts, plus two technical views", async (p) => async () => {
    await sleep(250); await hover(p, p.getByText("Every factor").first(), 600); await sleep(200);
    const card = p.getByText("Fundamental analysis", { exact: true }).first();
    await scrollTo(p, (await topOf(p, card)) - 110, 1100); await sleep(150);
    await hover(p, p.getByText("Valuation", { exact: true }).first(), 550); await sleep(450);
    await hover(p, p.getByText("Quality", { exact: true }).first(), 550); await sleep(450);
    await hover(p, p.getByText("Risk", { exact: true }).first(), 500); await sleep(2500);
  }],
  ["/sectors?show=industries", "Sector Pulse", "Which industries are being sold, bouncing back or rising together", async (p) => async () => {
    await sleep(250); await hover(p, p.getByText("Market backdrop", { exact: false }).first(), 650); await sleep(300);
    await click(p, p.locator("button.sp-vbtn").filter({ hasText: "Full table" }).first(), 650); await sleep(700);
    const table = p.getByText(/^Every (industry|sector), every number/).first();   // the page now opens on sectors
    await scrollTo(p, (await topOf(p, table)) - 90, 1100); await sleep(150);
    await moveTo(p, 760, 560, 600); await sleep(800);
  }],
  ["/sectors/rotation?show=industries", "Sector Rotation", "Which industries are pulling ahead of the average, and which are falling behind", async (p) => async () => {
    await sleep(250); await hover(p, p.getByText("The average group").first(), 650); await sleep(400);
    await click(p, p.locator("button.r49-st").filter({ hasText: /All groups/ }).first(), 650); await sleep(700);   // the page's own steps (3 All groups)
    await moveTo(p, 820, 470, 600); await sleep(300);
  }],
  ["/funds/122639", "Mutual Fund Score", "Every mutual fund scored 0 to 100, with the reasons", async (p) => async () => {
    await sleep(250); await hover(p, p.getByText("Mutual fund score", { exact: false }).first(), 650); await sleep(400);
    await click(p, p.locator("button").filter({ hasText: /^01\s*Score$/ }).first(), 650); await sleep(1300);
    await moveTo(p, 700, 520, 650); await sleep(3800);
  }],
  ["/holdings", "Portfolio", "FinLit Prism and a diversification score for what you hold", async (p) => async () => {
    await sleep(250); await hover(p, p.getByText("value now").first(), 650); await sleep(350);
    await click(p, p.getByText("Fairly spread").first(), 650); await sleep(500);
    await scrollTo(p, 520, 1000, true); await sleep(100);
    await moveTo(p, 760, 480, 600); await sleep(800);
  }],
];

async function record() {
  const browser = await chromium.launch();
  // warm-up: load each page once so the live answers are cached and the recording does not wait on the network
  { const ctx = await browser.newContext({ viewport: { width: W, height: H }, serviceWorkers: "block" }); await prepare(ctx, THEME, WORK, BASE); const p = await ctx.newPage();
    for (const [url] of SECTIONS) await open(p, url, 500); await ctx.close(); }
  const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1, serviceWorkers: "block", recordVideo: { dir: path.join(WORK, "raw"), size: { width: W, height: H } } });
  await prepare(ctx, THEME, WORK, BASE); await ctx.addInitScript(OVERLAY);
  const page = await ctx.newPage(); const t0 = Date.now(), at = () => (Date.now() - t0) / 1000;
  const cuts = [];
  for (const [i, [url, title, sub, setup]] of SECTIONS.entries()) {
    await open(page, url); const run = await setup(page);
    await caption(page, i + 1, title, sub); await sleep(120);
    const a = at(); await run(); cuts.push({ url, title, from: a, to: at() });
  }
  // the end card: the site's own logo, title and main button, on the page background
  await page.evaluate((theme) => { const d = document.createElement("div"); d.id = "tour-end"; document.getElementById("tour-cap")?.remove();
    d.innerHTML = '<img src="/brand/finlit-lockup-' + theme + '.svg?v=901" alt=""><h2 class="ui-title ui-title--marketing">Research deeper.<br><em>Invest with clarity.</em></h2><p>Every listed Indian company, scored and explained.</p><a class="ui-btn ui-btn--primary">Start free at finlitventures.com</a>';
    document.body.appendChild(d); }, THEME);
  await sleep(300); const e0 = at(); await moveTo(page, 1500, 1000, 10); await sleep(3400); cuts.push({ url: "end", title: "End", from: e0, to: at() });
  const video = page.video(); await ctx.close(); const raw = await video.path(); await browser.close();
  fs.writeFileSync(path.join(WORK, "cuts.json"), JSON.stringify({ raw, cuts }, null, 1));
  return { raw, cuts };
}

function encode({ raw, cuts }, out) {
  const FADE = 0.4, vf = `crop=${W}:${CROP_H}:0:0,scale=1280:720:flags=lanczos,fps=30,format=yuv420p,setsar=1`;
  if (cuts.length !== LEN.length) throw new Error(`expected ${LEN.length} parts, recorded ${cuts.length}`);
  // each part cut to its fixed length: what played longer is cut short, what played shorter holds its last frame
  const parts = cuts.map((c, i) => { const end = Math.min(c.to, c.from + LEN[i]), pad = Math.max(0, LEN[i] - (end - c.from));
    return `[0:v]trim=start=${c.from.toFixed(3)}:end=${end.toFixed(3)},setpts=PTS-STARTPTS,${vf},tpad=stop_mode=clone:stop_duration=${(pad + 0.1).toFixed(3)},trim=duration=${LEN[i].toFixed(3)},setpts=PTS-STARTPTS[s${i}]`; });
  let last = "s0", off = 0;
  for (let i = 1; i < cuts.length; i++) { off += LEN[i - 1] - FADE; parts.push(`[${last}][s${i}]xfade=transition=fade:duration=${FADE}:offset=${off.toFixed(3)}[x${i}]`); last = `x${i}`; }
  execFileSync(FFMPEG, ["-y", "-v", "error", "-i", raw, "-filter_complex", parts.join(";"), "-map", `[${last}]`, "-an", "-c:v", "libx264", "-profile:v", "high", "-preset", "veryslow", "-tune", "stillimage",
    "-crf", process.env.CRF || "28", "-maxrate", "900k", "-bufsize", "1800k", "-g", "60", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], { stdio: "inherit" });
}

// the poster: the FinLit Prism report card (the fundamental part) of RELIANCE, in a 16:9 picture, for each theme
async function posters() {
  const browser = await chromium.launch();
  for (const theme of ["light", "dark"]) {
    const PW = 1760;   // wide enough for a 16:9 frame round the whole card (the page keeps its own width)
    const ctx = await browser.newContext({ viewport: { width: PW, height: 1500 }, deviceScaleFactor: 1, serviceWorkers: "block" }); await prepare(ctx, theme, WORK, BASE);
    const p = await ctx.newPage(); await open(p, "/prism/RELIANCE", 1500);
    await p.mouse.move(2, 1490);   // no hover state, no tooltip
    await p.addStyleTag({ content: ".upd,.toast,.toasts{display:none!important}" });
    const card = p.getByText("Fundamental analysis", { exact: true }).first();
    // the report card: the box that holds the fundamental part and the technical part, with the page around it, in a 16:9 frame below the sticky bars
    await p.evaluate((y) => scrollTo(0, y), (await topOf(p, card)) - 260); await sleep(800);
    // the outer card: the first box round the heading that is wide (both parts) and has rounded corners
    const shell = await card.evaluate((e) => { let x = e; while (x.parentElement && !(x.getBoundingClientRect().width >= 1000 && parseFloat(getComputedStyle(x).borderTopLeftRadius) > 0)) x = x.parentElement;
      const r = x.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; });
    let h = Math.round(shell.h + 40), w = Math.round(Math.max(shell.w + 40, h * 16 / 9)); h = Math.round(w * 9 / 16);
    // the card in the middle of the picture, with only the page background beside it (the side rail is left out of the poster)
    await p.evaluate((left) => { for (const e of document.querySelectorAll("body *")) { const r = e.getBoundingClientRect(); if (r.width && r.right <= left + 1 && /fixed|sticky/.test(getComputedStyle(e).position)) e.style.visibility = "hidden"; } }, shell.x);
    const x = Math.max(0, Math.min(PW - w, Math.round(shell.x + shell.w / 2 - w / 2))), y = Math.max(0, Math.round(shell.y - (h - shell.h) / 2));
    const png = path.join(WORK, `poster-${theme}.png`); await p.screenshot({ path: png, clip: { x, y, width: w, height: h } });
    execFileSync(FFMPEG, ["-y", "-v", "error", "-i", png, "-vf", "scale=1280:720:flags=lanczos", "-c:v", "libwebp", "-quality", "82", "-compression_level", "6", path.join(OUT, `finlit-tour-${theme}-poster.webp`)]);
    await ctx.close();
  }
  await browser.close();
}

const only = process.env.ONLY || "all";
const VIDEO = path.join(OUT, `finlit-tour-${THEME}-720p.mp4`);
if (only === "all" || only === "video") { const r = await record(); encode(r, VIDEO); }
if (only === "encode") encode(JSON.parse(fs.readFileSync(path.join(WORK, "cuts.json"), "utf8")), VIDEO);
if (only === "all" || only === "posters") await posters();
console.log("done; work files in", WORK);
