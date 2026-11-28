// Task #398 re-check (founder, 29 Nov 2026): Reverse valuation's section bar marked the section before the one on screen ("Weighted" while the
// Sensitivity grid filled the view, "Drivers" while the Weighted outcome did). The marked section is now the one past a reading line below the bar.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { activeSection, readingLine } from "./scrollSpy";

// The founder's laptop: about 700px of viewport, a click lands a section's top at 64 (header) + 46 (bar) + 12 = 122px.
const LAND = 122, VH = 700;
// The old rule, kept here to show it was wrong: the last section whose top reached the bar itself.
const oldRule = (tops: { id: string; top: number }[]) => { let c: string | null = null; for (const t of tops) if (t.top <= LAND + 8) c = t.id; return c; };

describe("which section the bar marks", () => {
  it("screenshot 18: the Sensitivity grid fills the view, only the Weighted card's last 40px show under the bar -> Grid (the old rule said Weighted)", () => {
    const tops = [{ id: "torn", top: -900 }, { id: "ev", top: -260 }, { id: "gr", top: 190 }, { id: "dr", top: 640 }];
    expect(oldRule(tops)).toBe("ev");
    expect(activeSection(tops, LAND, VH)).toBe("gr");
  });
  it("screenshot 17: the Weighted outcome card starts just under the bar -> Weighted (the old rule said Drivers)", () => {
    const tops = [{ id: "miss", top: -1400 }, { id: "torn", top: -420 }, { id: "ev", top: 190 }, { id: "gr", top: 560 }];
    expect(oldRule(tops)).toBe("torn");
    expect(activeSection(tops, LAND, VH)).toBe("ev");
  });
  it("a button click lands the section's top at the bar: that section is marked, not the next one", () => {
    expect(activeSection([{ id: "ev", top: LAND }, { id: "gr", top: LAND + 420 }], LAND, VH)).toBe("ev");
  });
  it("above the first section nothing is marked; the line sits 30% down the visible area, between 24px and 240px below the landing point", () => {
    expect(activeSection([{ id: "as", top: 520 }], LAND, VH)).toBeNull();
    expect(readingLine(LAND, VH)).toBeCloseTo(LAND + (VH - LAND) * 0.3);
    expect(readingLine(LAND, 3000)).toBe(LAND + 240);   // a very tall window: the line stays near the bar
    expect(readingLine(LAND, 150)).toBe(LAND + 24);
  });
  it("on a phone (390 x 844, bar 44px: lands at 120) the same rule picks the section in view", () => {
    expect(activeSection([{ id: "ev", top: -300 }, { id: "gr", top: 230 }, { id: "dr", top: 900 }], 120, 844)).toBe("gr");
  });
  it("Reverse valuation's bar and the shared section bar both use it (no copy of the old top-at-the-bar rule left)", () => {
    for (const f of ["src/pages/ReverseValuation.tsx", "src/components/SectionNav.tsx"]) {
      const src = readFileSync(join(process.cwd(), f), "utf8");
      expect(src, f).toMatch(/activeSection\(/);
      expect(src, f).not.toMatch(/getBoundingClientRect\(\)\.top <= offset\(\) \+ 8/);
    }
  });
});
