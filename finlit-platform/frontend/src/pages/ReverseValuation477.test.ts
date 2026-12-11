// Task #477 (team, 29 Nov 2026): "there is a ui issue in reverse valuation". The screenshot marks the strip between the section bar (Assumptions … Save &
// Export) and the company card under it: the two boxes touched (0 px apart, measured on the live page at 1440 and 390 px). Both sit inside the plan gate's
// box, which the page's 16 px grid gap (.rv) does not reach. The gate's box is now a grid with the same 16 px gap, as on the Outlook page.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "../styles/reverse.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const page = readFileSync(join(__dirname, "ReverseValuation.tsx"), "utf8");

describe("#477 the section bar and the company card of Reverse valuation do not touch", () => {
  it("the bar and the card are both inside the gate, so the page's own gap does not reach them", () => {
    expect(page).toMatch(/<Gate tier="gold" title="Reverse valuation"[^\n]*\n\s*<SectionNav [^\n]*\/>\n\s*<section className=\{?"card rv-co"/);   // #398 rework: the class gains "has-co" once a company loads
    expect(css).toMatch(/\.rv \{ display: grid; gap: 16px;/);
  });
  it("the gate's box is a grid with the page's 16 px gap (it had none: block flow, 0 px)", () => {
    expect(css).toMatch(/\.rv \.gate > div:first-child \{ display: grid; gap: 16px; \}/);
  });
  it("with a company loaded the footnote sits 16 px under the drivers card too (its own margin would make it 28)", () => {
    expect(css).toMatch(/\.rv \.gate > div:first-child > \.rv-foot \{ margin: 0; \}/);
    expect(page).toMatch(/<section className="card rv-dr"[\s\S]*<p className="faint rv-foot">/);
  });
});
