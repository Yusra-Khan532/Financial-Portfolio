// 27 Dec 2026 (the coordinator, from KC-2's checker on main 90cbc9d1): on a fund's page "10 largest together" counted cash lines (TREPS, net
// receivables) while the similar-fund median printed under it, and the page's own backend summary (portfolios.py top10Pct, mfscore loader), leave
// cash out, so the two could not be compared. One basis everywhere: the 10 largest are the 10 largest holdings that are not cash (assetClass
// "cash"), and cash is never hidden: it stays in "By asset type" and the full list, and the page says how much of the fund it is.
import { describe, expect, it } from "vitest";
import type { Holding, Portfolio } from "../holdings/types";
import { largestTen, topNPct } from "../holdings/logic";
import { holdingsModel } from "./mfReport";

const H = (name: string, assetClass: string, pct: number, isin: string | null = null): Holding =>
  ({ name, isin, industry: assetClass === "equity" ? "Banks" : null, assetClass, pct, qty: null, valueLakh: null, stockSymbol: null, prevPct: null, change: null });

// a fund with a large TREPS line (12%) that would be the 2nd largest line, and net receivables (0.8%)
const HOLD: Holding[] = [
  H("HDFC Bank Limited", "equity", 14.2, "INE040A01034"), H("TRP_021226", "cash", 12.0), H("ICICI Bank Limited", "equity", 9.1, "INE090A01021"),
  H("Infosys Limited", "equity", 7.4, "INE009A01021"), H("ITC Limited", "equity", 6.0, "INE154A01025"), H("Larsen & Toubro Limited", "equity", 5.5, "INE018A01030"),
  H("Axis Bank Limited", "equity", 5.1, "INE238A01034"), H("Bharti Airtel Limited", "equity", 4.9, "INE397D01024"), H("Kotak Mahindra Bank Limited", "equity", 4.4, "INE237A01028"),
  H("State Bank of India", "equity", 4.0, "INE062A01020"), H("Maruti Suzuki India Limited", "equity", 3.6, "INE585B01010"), H("Sun Pharmaceutical Industries Limited", "equity", 3.2, "INE044A01036"),
  H("Titan Company Limited", "equity", 2.9, "INE280A01028"), H("Net Receivables / (Payables)", "cash", 0.8), H("Canara Bank (18/12/2026)", "debt", 0.6, "INE476A16F78"),
];
// what the backend's summary says (portfolios.py: top10Pct over the lines that are not cash)
const BACKEND_TOP10 = [14.2, 9.1, 7.4, 6.0, 5.5, 5.1, 4.9, 4.4, 4.0, 3.6].reduce((a, b) => a + b, 0);
const PF: Portfolio = {
  asOf: "2026-11-30", previousAsOf: null, source: "a fund house, monthly portfolio disclosure", sourceUrl: null, holdings: HOLD, exited: [],
  summary: { count: HOLD.length, top10Pct: BACKEND_TOP10, assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] },
};

describe("the fund page: the 10 largest leave cash out, as the backend's summary does", () => {
  const m = holdingsModel(PF);
  it("the figure equals summary.top10Pct", () => {
    expect(m.top10).toBeCloseTo(PF.summary.top10Pct as number, 2);
  });
  it("a cash line that would be in the top ten (TREPS, 12%) is not among the 10 largest, nor in the treemap's boxes", () => {
    expect(m.top.map((r) => r.kind)).not.toContain("cash");
    expect(m.top).toHaveLength(10);
    expect(m.top.map((r) => r.raw)).toContain("Maruti Suzuki India Limited");   // the 10th holding that is not cash comes in
  });
  it("cash is not hidden: it is in the full list, in By asset type, and said in plain words", () => {
    expect(m.rest.map((r) => r.kind)).toEqual(expect.arrayContaining(["cash", "cash"]));
    expect(m.kinds.find((k) => k.kind === "cash")).toEqual({ kind: "cash", n: 2, pct: 12.8 });
    expect(m.cash).toEqual({ n: 2, pct: 12.8 });
    expect(m.top.length + m.rest.length).toBe(m.rows.length);            // every line once, nothing dropped
    expect(m.count).toBe(m.rows.length - 2);                            // the 2 cash lines are not counted as holdings
  });
  it("a fund with no cash line has no cash note", () => {
    const noCash = holdingsModel({ ...PF, holdings: HOLD.filter((h) => h.assetClass !== "cash") });
    expect(noCash.cash).toEqual({ n: 0, pct: 0 });
  });
});

describe("the other places that print a top-10 share use the same basis", () => {
  it("largestTen: the 10 largest lines that are not cash, largest first", () => {
    const t = largestTen(HOLD);
    expect(t).toHaveLength(10);
    expect(t.some((h) => h.assetClass === "cash")).toBe(false);
    expect(t[0].name).toBe("HDFC Bank Limited");
  });
  it("topNPct (the holdings section's fallback when the summary has no top-10) leaves cash out", () => {
    expect(topNPct(HOLD, 10)).toBeCloseTo(BACKEND_TOP10, 2);
  });
});
