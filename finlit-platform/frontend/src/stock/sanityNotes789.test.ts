import { describe, expect, it } from "vitest";
import { staleNote, withheldNotes } from "./sanityNotes789";

// Task #789 (data faults): the notes the company page shows for a figure the backend's guard withheld, and for a stale newest quarter.
describe("sanity notes (#789)", () => {
  it("names each withheld period, what is blank and why", () => {
    const t = { withheld: [
      { period: "Sep 2025", rule: "negative_revenue", rows: ["revenue", "total_income", "operating_profit"], reason: "Revenue below zero (−6.82 Cr as received), so no margin or growth can be worked out from it; being checked" },
      { period: "Dec 2026", rule: "unit_slip", rows: "all" as const, reason: "Figures about 100 times the quarters beside it; being checked" },
    ] };
    expect(withheldNotes(t)).toEqual([
      "Sep 2025: no revenue, total income or operating profit shown: revenue below zero (−6.82 Cr as received), so no margin or growth can be worked out from it; being checked against the company's own filing, so nothing on this page is worked out from it.",
      "Dec 2026: no figures shown: figures about 100 times the quarters beside it; being checked against the company's own filing, so nothing on this page is worked out from it.",
    ]);
  });
  it("says a stale newest quarter is not the current one, and says nothing for a clean table", () => {
    const reason = "The newest quarter FinLit holds ended 30 Jun 2025; results for later quarters, up to the one ended 30 Sep 2026, were due by now and are not in FinLit's data, so it is not the current quarter.";
    expect(staleNote({ stale: { newestQuarter: "Jun 2025", newestQuarterEnd: "2025-06-30", resultsDueTo: "2026-09-30", monthsBehind: 15, reason } })).toBe(reason);
    expect(staleNote({ periods: [] })).toBe("");
    expect(withheldNotes(undefined)).toEqual([]);
  });
});
