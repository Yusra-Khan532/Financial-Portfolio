// Task #449 (developer file 43, 03 §1): the even-gap plan, and the moving header row's page bars (03 §4, lib/stickyHeads.ts with Sector Rotation's own bars).
import { describe, expect, it } from "vitest";
import { EDGE, MAX_GAP, SCROLL_GAP, planGaps } from "./rotationGaps";
import { TOP_BARS, headShift } from "./stickyHeads";

describe("task #449: one equal gap between every pair of columns (03 §1)", () => {
  it("shares the room left over as one gap, 16 px at the edges", () => {
    const p = planGaps([100, 80, 60, 60], 600);
    expect(p.tight).toBe(false);
    expect(p.gap).toBe(Math.floor((600 - 2 * EDGE - 300) / 3));
    expect(p.width).toBe(600);
  });
  it("caps the gap at 128 px and gives the rest to the name column", () => {
    const p = planGaps([200, 50, 50], 1400, 0);
    expect(p.gap).toBe(MAX_GAP);
    expect(p.nameExtra).toBe(1400 - 2 * EDGE - 300 - 2 * MAX_GAP);
    expect(p.width).toBe(1400);
  });
  it("a tight table wraps its names to 210 px and uses 28 px (8+ columns) or 36 px, never under 20", () => {
    expect(planGaps([400, 100, 100, 100], 760, 0)).toEqual({ gap: 36, tight: true, nameExtra: 0, width: null });
    const nine = [48, 72, 271, 186, 88, 98, 104, 192, 48];              // the Ranking table's Key figures, measured at 1440
    const p = planGaps(nine, 1238, 2);
    expect(p.tight).toBe(true);
    expect(p.gap).toBeGreaterThanOrEqual(20);
    expect(p.gap).toBeLessThanOrEqual(28);
  });
  it("if it still cannot fit, it scrolls at a comfortable 24 px", () => {
    expect(planGaps([300, 300, 300, 300], 700, 0).gap).toBe(SCROLL_GAP);
  });
  it("phones let names go down to 150 px", () => {
    expect(planGaps([300, 80, 80], 390, 0, 150).gap).toBeGreaterThanOrEqual(20);
    expect(planGaps([300, 80, 80], 390, 0, 210).gap).toBe(SCROLL_GAP);
  });
});

describe("task #449: headers that stay in view (03 §4)", () => {
  it("the moving header follows the bars stuck at the top and stops before the last row", () => {
    expect(headShift(100, 800, 40, 130)).toBe(30);          // the table's top went 30 px under the bars: the header moves down 30
    expect(headShift(-700, 800, 40, 130, 30)).toBe(730);     // never past the last row
    expect(headShift(300, 800, 40, 130)).toBe(0);            // still below the bars: nothing moves
  });
  it("the company report's bars stay the default; Sector Rotation adds its step bar and box tab bar", () => {
    expect(TOP_BARS).toBe("header.top, .ma-hub, .secnav");
  });
});
