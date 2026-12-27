// @vitest-environment jsdom
// 27 Dec 2026 (the coordinator's ruling, after D16's finding on the fund top-10 change): the same fund showed one holdings count on its page (every
// line, cash included) and another in the screener (securities only). "Holdings" now means securities, without cash, everywhere: the count, the
// "1% or more" and "below 1%" figures follow that set, the cash lines are counted beside it ("62 holdings, and 3 cash lines"), the full list still
// shows them, marked as cash, and the asset split does not change.
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import type { Holding, Portfolio } from "../holdings/types";
import { groupHoldings, sliceList } from "../holdings/logic";
import { HoldingsSection } from "../holdings/HoldingsSection";
import { holdingsModel } from "./mfReport";
import { holdingsHead, peekHoldings } from "../mf/report/sectionsB";
import { otherHead } from "../mf/report/OtherHoldings";

afterEach(cleanup);

const H = (name: string, assetClass: string, pct: number, isin: string | null = null): Holding =>
  ({ name, isin, industry: assetClass === "equity" ? "Banks" : null, assetClass, pct, qty: null, valueLakh: null, stockSymbol: null, prevPct: null, change: null });
// 13 securities (12 shares, 1 debt paper below 1%) and 2 cash lines: TREPS 12% and net receivables 0.8%
const HOLD: Holding[] = [
  H("HDFC Bank Limited", "equity", 14.2, "INE040A01034"), H("TRP_021226", "cash", 12.0), H("ICICI Bank Limited", "equity", 9.1, "INE090A01021"),
  H("Infosys Limited", "equity", 7.4, "INE009A01021"), H("ITC Limited", "equity", 6.0, "INE154A01025"), H("Larsen & Toubro Limited", "equity", 5.5, "INE018A01030"),
  H("Axis Bank Limited", "equity", 5.1, "INE238A01034"), H("Bharti Airtel Limited", "equity", 4.9, "INE397D01024"), H("Kotak Mahindra Bank Limited", "equity", 4.4, "INE237A01028"),
  H("State Bank of India", "equity", 4.0, "INE062A01020"), H("Maruti Suzuki India Limited", "equity", 3.6, "INE585B01010"), H("Sun Pharmaceutical Industries Limited", "equity", 3.2, "INE044A01036"),
  H("Titan Company Limited", "equity", 2.9, "INE280A01028"), H("Net Receivables / (Payables)", "cash", 0.8), H("Canara Bank (18/12/2026)", "debt", 0.6, "INE476A16F78"),
];
const PF = (holdings: Holding[]): Portfolio => ({
  asOf: "2026-11-30", previousAsOf: null, source: "a fund house, monthly portfolio disclosure", sourceUrl: null, holdings, exited: [],
  summary: { count: holdings.filter((h) => h.assetClass !== "cash").length, cashLines: holdings.filter((h) => h.assetClass === "cash").length, top10Pct: null,
    assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] },
});

describe("the fund page: holdings are securities, the cash lines are counted beside them", () => {
  const m = holdingsModel(PF(HOLD));
  it("13 holdings (not 15), 12 at 1% or more, 1 below 1% (0.6%): the cash lines are in none of them", () => {
    expect(m.count).toBe(13);
    expect(m.big).toBe(12);
    expect(m.small).toBe(1);
    expect(m.smallPct).toBeCloseTo(0.6, 2);
    expect(m.big + m.small).toBe(m.count);
    expect(m.cash).toEqual({ n: 2, pct: 12.8 });
  });
  it("the size rank runs 1 to 13 over the securities; a cash line has none", () => {
    expect(m.rows.filter((r) => r.kind !== "cash").map((r) => r.rank)).toEqual(Array.from({ length: 13 }, (_, i) => i + 1));
    expect(m.rows.filter((r) => r.kind === "cash").map((r) => r.rank)).toEqual([0, 0]);
  });
  it("the full list keeps every line, the asset split is unchanged", () => {
    expect(m.rows).toHaveLength(15);
    expect(m.kinds.find((k) => k.kind === "cash")).toEqual({ kind: "cash", n: 2, pct: 12.8 });
    expect(m.totalPct).toBeCloseTo(HOLD.reduce((a, h) => a + (h.pct ?? 0), 0), 2);
  });
  it("the words: \"13 holdings, and 2 cash lines\"; \"The other 3 holdings and 2 cash lines\"", () => {
    expect(holdingsHead(m.count, m.cash.n)).toBe("13 holdings, and 2 cash lines");
    expect(holdingsHead(62, 3)).toBe("62 holdings, and 3 cash lines");
    expect(holdingsHead(1, 1)).toBe("1 holding, and 1 cash line");
    expect(holdingsHead(40, 0)).toBe("40 holdings");
    expect(otherHead(m.rest.filter((r) => r.kind !== "cash").length, m.cash.n)).toBe("The other 3 holdings and 2 cash lines");
    expect(otherHead(5, 0)).toBe("The other 5 holdings");
  });
  it("the peek line counts securities; a fund of cash lines only says so, and is not called empty", () => {
    expect(peekHoldings({ portfolio: PF(HOLD) } as never)).toMatch(/^13 holdings, top 10 are /);
    const cashOnly = holdingsModel(PF(HOLD.filter((h) => h.assetClass === "cash")));
    expect(cashOnly.count).toBe(0);
    expect(cashOnly.rows).toHaveLength(2);
    expect(peekHoldings({ portfolio: PF(HOLD.filter((h) => h.assetClass === "cash")) } as never)).toBe("Only cash and similar: 2 lines, 12.80% of the fund");
  });
});

describe("the ETF and shared holdings section: the same set", () => {
  it("groupHoldings: the 1% groups leave cash out; the cash lines are kept apart, and the donut still adds up", () => {
    const g = groupHoldings(HOLD);
    expect(g.major.length + g.small.length).toBe(13);
    expect(g.small.map((h) => h.name)).toEqual(["Canara Bank (18/12/2026)"]);
    expect(g.cash.map((h) => h.name)).toEqual(["TRP_021226", "Net Receivables / (Payables)"]);
    expect(g.cashPct).toBeCloseTo(12.8, 6);
    const s = sliceList(g);
    expect(s.find((x) => x.key === "cash")).toMatchObject({ label: "Cash and similar (2 lines)", pct: 12.8 });
    expect(s.reduce((a, x) => a + x.pct, 0)).toBeCloseTo(g.totalPct, 6);
  });
  it("the Holdings figure reads \"13, and 2 cash lines\"; the full list names the cash lines as cash", () => {
    render(<MemoryRouter><HoldingsSection portfolio={PF(HOLD)} layout="bars" /></MemoryRouter>);
    const kpis = document.querySelector(".hd-kpis") as HTMLElement;
    expect(within(kpis).getByText("Holdings").nextElementSibling!.textContent).toBe("13, and 2 cash lines");
    expect(kpis.textContent).toContain("1 below 1%");
    fireEvent.click(screen.getByRole("button", { name: /All 13 holdings and 2 cash lines/ }));
    const rows = within(screen.getByRole("region", { name: "All 13 holdings and 2 cash lines" })).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(15);
    const treps = rows.find((r) => r.textContent!.includes("TRP_021226"))!;
    expect(treps.textContent).toContain("Cash line, not a holding");
  });
});
