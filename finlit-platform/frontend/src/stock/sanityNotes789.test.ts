import { describe, expect, it } from "vitest";
import { NOT_MEANINGFUL, flaggedNotes, revenueForRatios, staleNote, withheldNotes } from "./sanityNotes789";
import { finTiles } from "./derive";
import type { Financials } from "../lib/api";

// Task #789 (data faults): the notes the company page shows for a figure the backend's guard withheld, and for a stale newest quarter.
describe("sanity notes (#789)", () => {
  it("names each withheld period, what is blank and why", () => {
    const t = { withheld: [
      { period: "Dec 2026", rule: "unit_slip", rows: "all" as const, reason: "Figures about 100 times the quarters beside it; being checked" },
    ] };
    expect(withheldNotes(t)).toEqual([
      "Dec 2026: no figures shown: figures about 100 times the quarters beside it; being checked against the company's own filing, so nothing on this page is worked out from it.",
    ]);
  });
  it("says a stale newest quarter is not the current one, and says nothing for a clean table", () => {
    const reason = "The newest quarter FinLit holds ended 30 Jun 2025; results for later quarters, up to the one ended 30 Sep 2026, were due by now and are not in FinLit's data, so it is not the current quarter.";
    expect(staleNote({ stale: { newestQuarter: "Jun 2025", newestQuarterEnd: "2025-06-30", resultsDueTo: "2026-09-30", monthsBehind: 15, reason } })).toBe(reason);
    expect(staleNote({ periods: [] })).toBe("");
    expect(withheldNotes(undefined)).toEqual([]);
  });
  it("notes a negative revenue as reported and keeps its margins and growth out; positive revenues unchanged", () => {
    const t = { flagged: [{ period: "Sep 2025", periodEnd: "2025-09-30", rule: "negative_revenue", note: "negative revenue as reported by the company", ratios: NOT_MEANINGFUL }] };
    expect(flaggedNotes(t)).toEqual(["Sep 2025: negative revenue as reported by the company; its margins and growth rates are not meaningful with negative revenue."]);
    expect(revenueForRatios([5.66, -6.82, 0, null, 14.82])).toEqual([5.66, null, 0, null, 14.82]);
    const fin = (rev: (number | null)[]) => ({ yearly: { pl: { unit: "Cr", period: "yearly", periods: ["FY24", "FY25", "FY26"], periodEnds: [], rows: { revenue: rev, net_profit: [-0.02, 8.46, -7.76] } },
      cf: { unit: "Cr", period: "yearly", periods: [], periodEnds: [], rows: {} } } } as unknown as Financials);
    const [rv, , , nm] = finTiles(fin([0.38, 31.59, -6.82]));
    expect(rv.value).toBe(-6.82);                 // shown as reported
    expect(rv.delta).toBeNull();                  // no growth from or to a negative revenue
    expect(nm.value).toBeNull();                  // no net margin over it
    const [rv2, , , nm2] = finTiles(fin([0.38, 31.59, 40]));
    expect(rv2.delta).toBeCloseTo((40 / 31.59 - 1) * 100, 5);
    expect(nm2.value).toBeCloseTo((-7.76 / 40) * 100, 5);
  });
});
