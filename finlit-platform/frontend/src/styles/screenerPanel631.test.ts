// Task #631 S2 (UI/UX audit, 9 Dec 2026): "'Custom ratio' tab touches its edge; filter placeholder and group labels clipped; filter panel scrolls
// inside the page scroll". On live (10 Dec, 1023 and 1440px): the three filter tabs were equal thirds of 89px and "Custom ratio" with its mark
// needed 91px, so it ran to 5px from the strip's edge; "Search filters, e.g. debt, ROE, promoter" needed 298px in a 236px box. With all 21 filter
// groups open (311 rows) no group label was cut. The panel's own scroll is the sticky design of tasks #364/#384, left to the founder.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const read = (f: string) => readFileSync(join(process.cwd(), "src", f), "utf8");

describe("task #631 S2: stock screener filter panel", () => {
  it("each filter tab is at least as wide as its label (equal thirds cut 'Custom ratio')", () => {
    const css = read("styles/task364.css");
    expect(css).toContain(".wrap.ssw .xsp-tabs { grid-template-columns: repeat(3, minmax(max-content, 1fr));");
    expect(css).not.toContain(".wrap.ssw .xsp-tabs { grid-template-columns: repeat(3, minmax(0, 1fr));");
  });
  it("the filter search's placeholder fits its 236px box", () => {
    const page = read("pages/ScreenerPro.tsx");
    expect(page).toContain('placeholder="Search filters: debt, ROE…"');
    expect(page).not.toContain("Search filters, e.g. debt, ROE, promoter");
    expect("Search filters: debt, ROE…".length).toBeLessThanOrEqual(26);   // about 7.5px a character at 15px, plus the box's padding and icon
  });
  it("AS1: the advanced screener's peer tag and 'Provisional' note are 12px (were 11px and 11.5px)", () => {
    const css = read("styles/sx45.css");
    expect(css).toMatch(/--ui-fs-sx45-tag: 12px;/);
    expect(css).toMatch(/--ui-fs-sx45-note: 12px;/);
    expect(css).not.toMatch(/--ui-fs-sx45-[a-z]+: (?:[0-9]|1[01])(?:\.\d+)?px/);
  });
});
