// @vitest-environment jsdom
// Live check of 29 Dec 2026 (#940, #944): "vs year ago" is the quarter that ended twelve months before, never four columns back (State Trading's quarters
// skip Sep 2025), and a year whose revenue is not known is never called "no revenue" in the return on equity block (Lenskart FY23 to FY25). Live figures.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Financials, Table } from "../lib/api";

vi.mock("../lib/auth", () => ({ useAuth: () => ({ showcase: [], user: null }) }));
vi.mock("../lib/finBatch", () => ({ financialsOf: async () => ({ quarterly: { pl: STC } }) }));
import { Results } from "../components/dashboard/Legacy";
import { deepYears } from "../lib/dupontDeep";
import { quarterBack } from "../lib/quarterBack";
import { insightLine, yoyChange } from "../lib/trendInsight";
import { growthOn } from "./derive";

const INCOME = [27.79, 23.02, 24.63, 25.6, 16.92, 46.53], PROFIT = [3.49, 9.83, 16.58, 9.93, 2.84, 17.51];
const STC: Table = {
  unit: "Cr", period: "quarterly", periods: ["Mar 2025", "Jun 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
  periodEnds: ["2025-03-31", "2025-06-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
  rows: { revenue: INCOME, net_profit: PROFIT },
};

beforeEach(() => { vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 404 }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("a year earlier, by the quarter's end", () => {
  it("finds the quarter or none", () => {
    expect(quarterBack(STC.periods, STC.periodEnds, 5)).toBe(-1);
    expect(quarterBack(STC.periods, null, 5)).toBe(-1);                  // by the labels
    expect(quarterBack(STC.periods, STC.periodEnds, 4)).toBe(1);         // Jun 2025 is three columns back from Jun 2026
    expect(quarterBack(STC.periods, STC.periodEnds, 5, 3)).toBe(4);
    expect(quarterBack(STC.periods, STC.periodEnds, 2, 3)).toBe(-1);     // the quarter before Dec 2025 is the missing one
    expect(quarterBack(["a", "b", "c", "d", "e"], [], 4)).toBe(0);       // an undated older table: by columns, as before
    expect(quarterBack([], [], 0)).toBe(-1);
  });

  it("gives no growth and no trend sentence over fifteen months", () => {
    expect(growthOn(PROFIT, quarterBack(STC.periods, STC.periodEnds, 5))).toBeNull();
    expect(growthOn([10, 20], 0)).toBe(100);
    expect(yoyChange(PROFIT, "q", false, STC.periods)).toMatchObject({ how: "none", why: "No figure a year earlier to compare with." });
    expect(yoyChange(PROFIT.slice(0, 5), "q", false, STC.periods.slice(0, 5))).toMatchObject({ how: "pct", r: 1 });
    expect(insightLine({ kind: "flow", name: "Net profit", labels: STC.periods, mode: "q", series: [{ label: "Net profit", values: PROFIT }], money: String }).text).not.toMatch(/YoY/);
  });

  it("the dashboard's results table shows a dash with its reason", async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { findByText, container } = render(<QueryClientProvider client={qc}><MemoryRouter><Results symbols={["STCINDIA"]} names={new Map([["STCINDIA", "State Trading"]])} /></MemoryRouter></QueryClientProvider>);
    await findByText(/Sep 2026/);
    expect(container.querySelectorAll('td[title="The same quarter a year earlier is not on file"]').length).toBe(2);
    expect(container.textContent).not.toContain("78.1");
    expect(container.textContent).toContain("175.0");                    // against the quarter before, which is there
  });
});

describe("a revenue that is not known (#944)", () => {
  const fin = {
    pl: { unit: "Cr", period: "yearly", periods: ["FY25", "FY26"], periodEnds: ["2025-03-31", "2026-03-31"],
      rows: { revenue: [null, 8814.04], total_income: [7009.28, 8988.33], net_profit: [295.53, 493.2] },
      flagged: [{ period: "FY25", periodEnd: "2025-03-31", rule: "total_only", totalIncome: 7009.28 }] },
    bs: { unit: "Cr", period: "yearly", periods: ["FY25", "FY26"], periodEnds: ["2025-03-31", "2026-03-31"], rows: { total_assets: [10000, 14000], total_equity: [6000, 9000] } },
  } as unknown as Financials["yearly"];
  it("is called not known, never no revenue", () => {
    const [fy25, fy26] = deepYears(fin.pl, fin.bs, false);
    expect(fy25.why.netMargin?.short).toBe("not known");
    expect(fy25.why.turnover?.long).toContain("gives only the total income for this year");
    expect(fy25.roe).not.toBeNull();
    expect(fy26.why.netMargin).toBeNull();
    const plain = deepYears({ ...fin.pl, flagged: undefined } as Table, fin.bs, false)[0];
    expect(plain.why.netMargin?.short).toBe("no revenue");               // every other blank as before
  });
});
