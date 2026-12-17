// Task #660 (the 13 Dec UI/UX pack, "nothing wider than the screen", SW-31): the CSS causes found on the live site, each pinned here.
// The page-level proof is e2e/width_guard.mjs (360, 375 and 1,440 px, a visitor and a Gold member, after scrolling the whole page).
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const dir = join(process.cwd(), "src/styles");
const css = (f: string) => readFileSync(join(dir, f), "utf8");
const all = readdirSync(dir).filter((f) => f.endsWith(".css")).map((f) => [f, css(f)] as const);
/** Every selector in a sheet (comments removed), one per entry. */
const selectors = (text: string) => text.replace(/\/\*[\s\S]*?\*\//g, "").split("}").map((r) => r.split("{")[0]).filter((s) => !/^\s*@/.test(s))
  .flatMap(splitTop).map((s) => s.trim()).filter(Boolean);
/** Splits a selector list at its top-level commas (not the ones inside :is(...) or :where(...)). */
function splitTop(list: string): string[] {
  const out: string[] = []; let depth = 0, cur = "";
  for (const ch of list) { if (ch === "(") depth++; if (ch === ")") depth--; if (ch === "," && depth === 0) { out.push(cur); cur = ""; } else cur += ch; }
  return [...out, cur];
}

describe("N-01: the FinLit Prism report's part sections are one column", () => {
  it("no style sheet gives a bare .pzs a layout (the score screener's .pzs turned section.pzr-sec.pzs into a flex row: 545 px at 375 px)", () => {
    for (const [f, text] of all) expect(selectors(text).filter((s) => s === ".pzs"), f).toEqual([]);
    expect(css("scorescreen.css")).toMatch(/span\.pzs \{ display: inline-flex;/);
  });
  it("the part section itself says it is a block, whatever other sheet is loaded", () => {
    expect(css("prism220.css")).toMatch(/\.pzr-sec\.pzs \{ display: block; \}/);
  });
});

describe("24-ph1: the India pre-open brief's edition card fits a phone", () => {
  it("one column as wide as the card; its parts and the edition list may shrink", () => {
    const t = css("world-brief.css");
    expect(t).toMatch(/\.wbr-top \{[^}]*grid-template-columns: minmax\(0, 1fr\)/);
    expect(t).toMatch(/\.wbr-top > \*, \.wbr-top-h > \* \{ min-width: 0; max-width: 100%; \}/);
    expect(t).toMatch(/\.wbr-pick select \{ min-width: 0;/);
  });
});

describe("N-05: the Results filters wrap on a phone", () => {
  it("a filter and its list may shrink below the longest sector name (task #710: the phone's search and the filter sheet's boxes)", () => {
    const t = css("results710.css");
    expect(t).toMatch(/\.r7-psrch \{ flex: 1; min-width: 0;/);
    expect(t).toMatch(/\.r7-pg-row \.r7-gc2 input \{ height: 44px; width: 100%; min-width: 0;/);
    expect(t).toMatch(/\.r7-fbar \{[^}]*flex-wrap: wrap;[^}]*min-width: 0; \}/);
  });
});

describe("N-06: the company report's 'Key risks' arrow stays in its row at 360 px", () => {
  it("on a phone the title wraps instead of pushing the arrow out", () => {
    expect(css("company-report-layout.css")).toMatch(/@media \(max-width:640px\)\{\.kq2 summary \.lead\{display:none\}\.kq2 summary>span:nth-child\(2\)\{white-space:normal;flex:1 1 auto;min-width:0\}\}/);
  });
});

describe("13-ph1: Ratio history 'Trend lines' panels stay inside their column", () => {
  it("columns are minmax(0, 1fr), so a chart or a chip row never widens the page", () => {
    const t = css("tools.css");
    expect(t).toMatch(/\.pr-two \{ display: grid; grid-template-columns: minmax\(0, 1fr\) minmax\(0, 1fr\);/);
    expect(t).toMatch(/\.pr-sel, \.pr-two \{ grid-template-columns: minmax\(0, 1fr\); \}/);
    expect(t).not.toMatch(/\.pr-two \{ display: grid; grid-template-columns: 1fr 1fr/);
  });
});

describe("The site header fits 360 px for a visitor", () => {
  it("the compact header (smaller logo, 4 px gaps) starts below 380 px, so 'Start free' no longer ends 5 px past a 360 px screen", () => {
    expect(css("flh.css")).toMatch(/@media \(max-width: 379px\) \{ \.flh\.is-phone \.flh-logo img \{ height: 28px; \}/);
  });
});
