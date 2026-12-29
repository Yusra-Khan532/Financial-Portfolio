import { describe, expect, it } from "vitest";
import { NOT_MEANINGFUL, NO_SALES_RATIOS, TOTAL_ONLY_RATIOS, flaggedNotes, ratiosWhy, revenueForRatios, staleNote, totalOnly, withheldNotes } from "./sanityNotes789";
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
    expect(revenueForRatios([5.66, -6.82, 0, null, 14.82])).toEqual([5.66, null, null, null, 14.82]);   // task #940: a zero revenue gives no ratio either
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
  it("says plainly when a period has no revenue from operations, with its total income, in one line (#940)", () => {
    const note = "no revenue from operations in the company's results";
    const e = (period: string, totalIncome: number | null) => ({ period, rule: "no_sales", note, ratios: NO_SALES_RATIOS, totalIncome });
    expect(flaggedNotes({ flagged: [e("FY26", 96.22)] })).toEqual([
      `FY26: ${note}. Total income was ₹96.22 crore. Margins and growth rates there are not meaningful without revenue from operations.`]);
    expect(flaggedNotes({ flagged: [e("FY24", null), e("FY25", 125.08), e("FY26", 1234.5)] })).toEqual([
      `FY24, FY25, FY26: ${note}. Total income was ₹125.08 crore in FY25, ₹1,234.50 crore in FY26. Margins and growth rates there are not meaningful without revenue from operations.`]);
    expect(flaggedNotes({ flagged: [e("FY23", 1), e("FY24", 2), e("FY25", 3), e("FY26", 4)] })[0]).toContain("FY23, FY24, FY25, FY26: " + note + ". Total income was ₹4.00 crore in FY26. Margins");
    // a zero is called "no revenue" only for a period that carries the flag; a rounded real revenue has its own words
    const t = { periods: ["FY22", "FY23", "FY24", "FY25", "FY26"], rows: { revenue: [5, 0, 0, null, -1] }, flagged: [e("FY24", 9), e("FY25", 9)] };
    expect(ratiosWhy(t, 0, 2)).toBe(NO_SALES_RATIOS);
    expect(ratiosWhy(t, 0, 3)).toBe(NO_SALES_RATIOS);
    expect(ratiosWhy(t, 0, 1)).toBe("not meaningful on a revenue below ₹0.01 crore");
    expect(ratiosWhy(t, 4, 2)).toBe(NOT_MEANINGFUL);
    expect(ratiosWhy(t, 0, -1)).toBe("");
  });
  it("shows the second source's total income under its own name, never as revenue or as none (#944)", () => {
    const note = "the second source gives total income only; revenue from operations is not known";
    const flagged = ["FY25", "FY26"].map((period) => ({ period, rule: "total_only", note, ratios: TOTAL_ONLY_RATIOS, totalIncome: 1 }));
    const pl = { unit: "Cr", period: "yearly", periods: ["FY24", "FY25", "FY26"], periodEnds: [], flagged, rows: { revenue: [80, null, null], total_income: [100, 110, 121], net_profit: [8, 9, 10] } };
    expect(flaggedNotes(pl)).toEqual([`FY25, FY26: ${note}. The figure is in the Total income row. Margins and growth rates in revenue there are ${TOTAL_ONLY_RATIOS}.`]);
    expect([...totalOnly(pl)]).toEqual(["FY25", "FY26"]);
    expect(ratiosWhy(pl, 0, 1)).toBe(TOTAL_ONLY_RATIOS);
    const [ti, , , margin] = finTiles({ yearly: { pl, cf: { unit: "Cr", period: "yearly", periods: [], periodEnds: [], rows: {} } } } as unknown as Financials);
    expect([ti.k, ti.value, margin.value]).toEqual(["Total income", 121, null]);
    expect(ti.delta).toBeCloseTo(10, 6);          // total income against total income
  });
});
