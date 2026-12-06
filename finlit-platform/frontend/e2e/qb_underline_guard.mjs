// Query builder underline guard (task #554): the red wavy underline under a misspelled ratio name must sit exactly under that word, on every line,
// at every width, in light and dark, and while the box is scrolled.
//   node e2e/qb_underline_guard.mjs https://finlitventures.com [--shots dir]      (or a local `vite preview` that proxies /api to the live site)
//   BARS=1 also runs with classic scrollbars that take room, as on Windows (headless Chrome hides them by default).
// For each width (1440, 390) x theme (light, dark) it types three queries into "Build your query" (misspelled names on lines 1, 3 and 5; 16 lines
// scrolled half-way; a long line that wraps), waits for the server's check, and compares each underline (<mark> in .qb-mirror) with the same
// words laid out in a hidden copy that has every computed style of the textarea, its width and its scroll position. It fails on any offset over 0.5px.
import { chromium } from "playwright";
const args = process.argv.slice(2);
const base = (args.find((a) => /^https?:/.test(a)) || "http://127.0.0.1:4173").replace(/\/$/, "");
const shots = args.includes("--shots") ? args[args.indexOf("--shots") + 1] : "";
const BARS = process.env.BARS === "1";
const QUERIES = [
  ["lines-1-3-5", "Retrun on equity > 15\nP/E < 30\nDebtt to equity < 1\nROCE > 12\nMarkt Cap > 500 Cr", false],
  ["scrolled", Array.from({ length: 16 }, (_, i) => (i % 3 === 0 ? `Pricee to book < ${i + 1}` : `ROE > ${i + 1}`)).join("\n"), true],
  ["wrapped", Array.from({ length: 14 }, (_, i) => (i === 9 ? "(ROE > 15 OR ROCE > 18 OR Dividend yield > 2 OR Interest coverage > 4 OR Pricee to book < 3 OR Debtt to equity < 1)" : `ROE > ${i + 1}`)).join("\n"), true],
];
const measure = () => {
  const ta = document.querySelector("#qb-text"), mi = document.querySelector(".qb-mirror");
  const cs = getComputedStyle(ta), tr = ta.getBoundingClientRect();
  const c = document.createElement("div");
  for (let i = 0; i < cs.length; i++) c.style.setProperty(cs[i], cs.getPropertyValue(cs[i]));
  Object.assign(c.style, { position: "fixed", left: tr.left + "px", top: tr.top + "px", width: tr.width + "px", height: tr.height + "px", visibility: "hidden", overflowX: "hidden", overflowY: ta.scrollHeight > ta.clientHeight ? "scroll" : "hidden" });
  const marks = [...mi.querySelectorAll("mark")], spans = [];
  let rest = ta.value;
  for (const m of marks) { const i = rest.indexOf(m.textContent); c.append(rest.slice(0, i)); const s = document.createElement("span"); s.textContent = m.textContent; c.append(s); spans.push(s); rest = rest.slice(i + m.textContent.length); }
  c.append(rest + "​"); document.body.append(c); c.scrollTop = ta.scrollTop;
  const out = marks.map((m, i) => { const a = [...m.getClientRects()], b = [...spans[i].getClientRects()]; return { word: m.textContent, lines: [a.length, b.length], dy: Math.max(...a.map((r, j) => Math.abs(r.top - (b[j]?.top ?? 1e9)))), dx: Math.max(...a.map((r, j) => Math.abs(r.left - (b[j]?.left ?? 1e9)))) }; });
  c.remove();
  return { marks: out, scroll: [ta.scrollTop, mi.scrollTop], bg: cs.backgroundColor };
};
const browser = await chromium.launch({ args: ["--disable-dev-shm-usage"], executablePath: process.env.CHROMIUM_PATH || undefined, ignoreDefaultArgs: BARS ? ["--hide-scrollbars"] : [] });
let failed = 0, checked = 0;
for (const [w, h] of [[1440, 900], [390, 844]]) for (const theme of ["light", "dark"]) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: theme, isMobile: w < 500, hasTouch: w < 500 });
  await ctx.addInitScript((t) => { try { localStorage.setItem("finlit-theme", t); } catch {} }, theme);
  const p = await ctx.newPage();
  await p.goto(base + "/query-builder", { waitUntil: "domcontentloaded", timeout: 60000 });
  await p.waitForSelector("#qb-text", { timeout: 60000 });
  const ta = p.locator("#qb-text");
  for (const [name, q, scroll] of QUERIES) {
    await ta.fill(q);
    const want = (q.match(/Retrun|Debtt|Markt|Pricee/g) || []).length;
    await p.waitForFunction((n) => !/Checking/.test(document.getElementById("qb-status")?.textContent || "") && document.querySelectorAll(".qb-mirror mark").length >= n, want, { timeout: 30000 }).catch(() => {});
    await ta.evaluate((t) => t.blur());
    if (scroll) await ta.evaluate((t) => { t.scrollTop = Math.round((t.scrollHeight - t.clientHeight) * 0.55); });
    await p.waitForTimeout(400);
    const r = await p.evaluate(measure);
    const bad = r.marks.filter((m) => m.dy > 0.5 || m.dx > 0.5 || m.lines[0] !== m.lines[1]);
    if (r.marks.length < want) bad.push({ word: `only ${r.marks.length} of ${want} underlines drawn` });
    if (!/^(transparent|rgba\(.*,\s*0\))$/.test(r.bg)) bad.push({ word: `the textarea is not see-through (${r.bg}), so the underlines are hidden` });
    if (Math.abs(r.scroll[0] - r.scroll[1]) > 0.5) bad.push({ word: `mirror scrolled ${r.scroll[1]}px, box ${r.scroll[0]}px` });
    checked++;
    if (bad.length) { failed++; console.log(`FAIL ${w} ${theme} ${name}:`, JSON.stringify(bad)); } else console.log(`ok   ${w} ${theme} ${name}: ${r.marks.length} underlines on their words`);
    if (shots) { await ta.evaluate((t) => t.closest(".qb-box").scrollIntoView({ block: "center" })); await p.locator(".qb-box").screenshot({ path: `${shots}/qb-${name}-${w}-${theme}.png` }); }
  }
  await ctx.close();
}
await browser.close();
console.log(`${checked - failed}/${checked} views passed`);
process.exit(failed ? 1 : 0);
