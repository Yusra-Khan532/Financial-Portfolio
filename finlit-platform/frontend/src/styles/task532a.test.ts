// Task #532 (developer file 44c, 4 Dec 2026), P2, P4 and P5: the pack's css §1 values, each under .co-report, and the sheet loaded after the report's own.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
const css = read("styles/task532a.css");
const bare = css.replace(/\/\*[\s\S]*?\*\//g, "");
// every rule: its selector, its body and whether it sits inside the 1,100 px media query
const rules = (() => {
  const out: { sel: string; body: string; wide: boolean }[] = [];
  const media = /@media \(min-width: 1100px\) \{([\s\S]*?\})\s*\}/g;
  const wide = [...bare.matchAll(media)].map((m) => m[1]).join("\n");
  const flat = bare.replace(media, "");
  for (const [txt, w] of [[flat, false], [wide, true]] as const)
    for (const m of txt.matchAll(/([^{}@]+)\{([^}]*)\}/g)) out.push({ sel: m[1].trim(), body: m[2], wide: w });
  return out;
})();
const body = (sel: string, wide = false) => rules.find((r) => r.sel === sel && r.wide === wide)?.body.replace(/\s+/g, " ").trim() ?? "";

describe("task #532 css §1", () => {
  it("every rule is under .co-report, and the sheet has no colour of its own", () => {
    expect(rules.length).toBe(8);
    for (const r of rules) for (const s of r.sel.split(",")) expect(s.trim().startsWith(".co-report "), s).toBe(true);
    expect(bare).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(|oklch\(/i);
  });
  it("P5: the score history's expand button is placed from the box's own corner, 20/24 px, and 16/20 px from 1,100 px", () => {
    expect(body(".co-report #scores-moved .cz.cz-boxed")).toBe("position: static;");
    expect(body(".co-report #scores-moved .cz-slot")).toBe("position: relative;");
    expect(body(".co-report #scores-moved .cz-btn.cz-at-box")).toBe("top: 20px; right: 24px;");
    expect(body(".co-report #scores-moved .cz-btn.cz-at-box", true)).toBe("top: 16px; right: 20px;");
  });
  it("P2: the top area ends 24 px above the section bar (was 40)", () => {
    expect(body(".co-report section.band.hero")).toBe("padding-bottom: 24px !important;");
  });
  it("P4: Prism card → score history 16 px; 08's reading → its views 12 px; 12's owners → its views 12 px", () => {
    expect(body(".co-report .pz-pair + #scores-moved")).toBe("margin-top: 16px !important;");
    expect(body(".co-report .mtr-say + .ctabs.ct-key")).toBe("margin-top: 12px !important;");
    expect(body(".co-report .ow > .ow-row + .ctabs")).toBe("margin-top: 12px !important;");
  });
  it("the report loads it after task502d.css, the last sheet it adjusts", () => {
    const page = read("stock/StockPage.tsx");
    expect(page.indexOf('import "../styles/task532a.css"')).toBeGreaterThan(page.indexOf('import "../styles/task502d.css"'));
  });
  it("the score history still has the markup these rules target", () => {
    expect(read("stock/ScoreMoves.tsx")).toContain('id="scores-moved"');
    expect(read("components/ChartZoom.tsx")).toMatch(/cz-boxed/);
    expect(read("components/ChartZoom.tsx")).toMatch(/cz-at-box/);
  });
});
