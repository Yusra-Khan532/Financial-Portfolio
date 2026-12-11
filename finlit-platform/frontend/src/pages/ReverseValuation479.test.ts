// Task #479 (team, 29 Nov 2026): "we see UI issues are present across the red boxes. rightmost red box has colour issues. your assumption box has major
// issues and also boxes are colliding". Measured on a build at 1440 px before the fix: the unit (%, x) sat at 455-477 px, under the − button (455-489);
// the solved field and the selects were wider than the fields with − and +; the bar values sat at the top of the chart, away from their bars.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const raw = readFileSync(join(__dirname, "../styles/reverse.css"), "utf8"), css = raw.replace(/\/\*[\s\S]*?\*\//g, "");
const page = readFileSync(join(__dirname, "ReverseValuation.tsx"), "utf8");

describe("#479 the assumptions card: nothing collides, every field the same", () => {
  it("each field's box may shrink (min-width 0), so the unit stays beside it and out from under − and +", () => {
    expect(css).toMatch(/\.rv-f > label \{ min-width: 0; grid-template-columns: minmax\(0, 1fr\); \}/);
    expect(css).toMatch(/\.rv-f \.rv-in em \{ flex: none; \}/);
  });
  it("one fixed column for − and + on every field, so a solved field and the selects are as wide as the rest", () => {
    expect(css).toMatch(/\.rv-f \{ grid-template-columns: minmax\(0, 1fr\) 72px; \}/);
  });
  it("the hint (last 5Y …, 3Y avg …) keeps its distance from the (i)", () => {
    expect(css).toMatch(/\.rv-f > label > span:first-child \{ display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; min-width: 0; \}/);
    expect(css).toMatch(/\.rv-f > label > span:first-child > small \{ margin-left: auto; white-space: nowrap; \}/);
  });
  it("the Forecast window and the Shape of the forecast selects are built like every other field (they were bold labels beside their box)", () => {
    for (const name of ["Forecast window<Tip k=\"window\" />", "Growth path", "Margin path", "Value after the last year"])
      expect(page).toContain(`<div className="rv-f"><label><span><span className="rv-fl">${name}</span></span><span className="rv-in"><select`);
    expect(page).not.toMatch(/<label className="rv-f">/);
  });
});

describe("#479 Is it realistic?: values on their bars, one baseline, a visible company bar", () => {
  it("each value sits just above its own bar, inside the bar's plot", () => {
    expect(page).toMatch(/<span className="rv-bp"><b>\{f1\(x\)\}%<\/b><i style=/);
    expect(css).toMatch(/\.rv-bar b \{ position: static; \}/);
  });
  it("the names under the bars take two lines' room, so the bars share a baseline", () => {
    expect(css).toMatch(/\.rv-bar > span:not\(\.rv-bp\) \{ min-height: calc\(2 \* 1\.45 \* var\(--fs-12\)\);/);
  });
  it("the company bar has a colour of its own in both themes", () => {
    expect(css).toMatch(/\.rv-bar\.h i \{ background: color-mix\(in srgb, var\(--muted\) 45%, transparent\); border-color: var\(--muted\); \}/);
  });
});

describe("#479 the result tiles", () => {
  it("the (i) follows the label's last word, it no longer drops to a line of its own", () => {
    expect(css).toMatch(/\.rv-tiles small \{ display: block; \}/);
  });
});
