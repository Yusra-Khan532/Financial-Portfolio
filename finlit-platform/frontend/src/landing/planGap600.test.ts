// Task #600 (Chinmay, 7 Dec 2026): "we need normal background here between these two boxes in plan in landing page". The 16px gap between the
// standard plans and the plans for one need (.lq-gut) showed a saved palette's darker --bg as a black strip, while the page around it is the site
// green that site-green.css paints on the body whatever palette is saved. The gap now paints the page's own fill.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const FE = join(__dirname, "..", "..");
const read = (p: string) => readFileSync(join(FE, p), "utf8");

describe("task #600: the gap between the two plan boxes shows the page", () => {
  const css = read("src/landing/landing-overrides.css");
  it("in dark the gap paints the body's fill (--page-fill, fixed like the body) and its corners the page green", () => {
    expect(css).toContain(':root[data-theme="dark"] .lq-gut{--gut-bg:var(--bg-page,var(--bg));background:var(--page-fill,var(--gut-bg))}');
    expect(css).toContain(".lq-gut{--gr:calc(var(--r-card) - 4px);--gl:var(--border-strong);--gut-bg:var(--bg)}");   // light: the page is --bg
  });
  it("the four rounded corners fill outside their curve with the gap's colour, never a bare --bg", () => {
    const corners = css.split("\n").filter((l) => /^\.lq-gut::(before|after)\{(top|bottom):0/.test(l));
    expect(corners).toHaveLength(2);
    for (const l of corners) { expect(l.match(/var\(--gut-bg\) calc\(var\(--gr\) \+ \.5px\)/g)).toHaveLength(2); expect(l).not.toContain("var(--bg) calc"); }
  });
  it("--page-fill is still exactly the dark body's background, and --bg-page its green", () => {
    const green = read("src/styles/site-green.css");
    const fill = green.match(/--page-fill: ([^;]+);/)![1];
    expect(green).toContain(`:root[data-theme="dark"] body { background: ${fill.replace(/ fixed$/, "")} fixed;`);
    expect(fill.startsWith("#173125 ")).toBe(true);
    expect(green).toContain("--bg-page: #173125;");
  });
});
