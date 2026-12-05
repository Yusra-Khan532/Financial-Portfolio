// Task #517 (4 Dec 2026, the team's screenshot of /research/stress-lab/RELIANCE): "this shall spread properly you can see the button in reverse
// valutaion calculator make it like those". The seven step buttons kept their text width and stopped 174 px short of the bar's right edge at 1440 px;
// the Reverse valuation page's section bar fills its bar (.rv-sni { flex: 1 0 auto }). From 1100 px the list and every step now grow to share the bar;
// below that they keep their own width and the row scrolls inside the bar, as before (the Reverse valuation bar does the same below 1180 px).
// Measured in a browser (1920, 1440, 1280 px, light and dark): 9 px from the last step to the bar's edge, the same as from the edge to All sections.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "stresslab.css"), "utf8");
const rv = readFileSync(join(__dirname, "../styles/reverse.css"), "utf8");
const block = (src: string, at: string) => {
  const i = src.indexOf(at);
  expect(i, `${at} is in the stylesheet`).toBeGreaterThan(-1);
  let depth = 0;
  for (let j = src.indexOf("{", i); j < src.length; j++) {
    if (src[j] === "{") depth++;
    if (src[j] === "}" && --depth === 0) return src.slice(i, j + 1);
  }
  return "";
};

describe("task #517: the Stress Lab section bar spreads across its whole width, like the Reverse valuation bar", () => {
  it("from 1100 px the list grows and each step button grows to share the bar, its label centred", () => {
    const wide = block(css, "@media (min-width:1100px)");
    expect(wide).toMatch(/\.sb-l\{[^}]*flex:1 1 auto/);
    expect(wide).toMatch(/\.sb-l>li\{[^}]*flex:1 0 auto[^}]*display:flex/);
    expect(wide).toMatch(/\.sb-c\{[^}]*flex:1 0 auto[^}]*justify-content:center/);
    expect(wide).toMatch(/\.sb-l\{[^}]*padding-right:0/);          // the last step ends as far from the edge as All sections starts
  });

  it("narrower than that the steps keep their own width and the row scrolls inside the bar (never the page)", () => {
    expect(css).toMatch(/\.sb-c\{flex:none/);
    expect(css).toMatch(/\.sb-l\{[^}]*overflow-x:auto/);
  });

  it("the reference: the Reverse valuation bar's items grow the same way", () => {
    expect(rv).toMatch(/\.rv-sni \{ flex: 1 0 auto;/);
  });
});
