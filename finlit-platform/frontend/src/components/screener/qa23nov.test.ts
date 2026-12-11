// QA pass of 23 Nov 2026 on the Advanced screener (items 3, 5, 6, 7).
import { describe, expect, it } from "vitest";
import { headerDateLine } from "../../pages/AdvancedScoreScreener";
import { candleDay } from "./ChartPanel";
import { isTop10 } from "./presets/ScreensStrip";
import { ratingOfScore } from "../../lib/scoreScreen";
import { LABEL_WORD } from "../../lib/scorePrism";

describe("QA 23 Nov, Advanced screener", () => {
  it("item 3: the header names the close the ready-made lists come from, beside the Prism and price dates", () => {
    // task #504 (file 45, S9): one status line, each close named once
    // task #542 (item 18): after the family's line ("Prism scores … · prices of the … close"), each close that differs from the prices' is named once
    const fam = "Prism scores 23 Nov 2026 · Prices of the 23 Nov close";
    expect(headerDateLine(fam, "2026-11-23T10:30:00Z", "2026-11-23", "2026-11-20T16:00:00Z")).toBe(fam + " · Ready-made lists from the 20 Nov close");
    expect(headerDateLine(fam, "2026-11-20T10:30:00Z", "2026-11-23", "2026-11-20T16:00:00Z")).toMatch(/ · Trend views from the 23 Nov close$/);
    expect(headerDateLine(fam, "2026-11-23T10:30:00Z", null, null)).not.toMatch(/ready-made/);
  });
  it("item 5: a Top 10 screen's card text '33 pass · The top 10 first' still marks it Top 10", () => {
    expect(isTop10({ listText: "33 pass · The top 10 first" } as never)).toBe(true);
    expect(isTop10({ listText: "62 companies" } as never)).toBe(false);
  });
  it("item 6: two companies shown at 65 read the same word (64.6 and 65.4 both Healthy)", () => {
    expect(LABEL_WORD[ratingOfScore(64.6)]).toBe(LABEL_WORD[ratingOfScore(65.4)]);
    expect(ratingOfScore(64.4)).toBe("AVERAGE");
  });
  it("item 7: the chart panel names the day of its last candle", () => {
    expect(candleDay("2026-11-20")).toBe("20 Nov");
    expect(candleDay("2026-11-18T00:00:00")).toBe("18 Nov");
  });
});
