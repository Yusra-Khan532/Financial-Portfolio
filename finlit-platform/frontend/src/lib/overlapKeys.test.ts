// 27 Dec 2026 (the coordinator): one stock-matching rule for fund overlap on both pages. The compare page (stockKey here) and My mutual funds
// (backend/finlit/mfportfolio/spread.py stock_key) are tested on the same cases, backend/tests/fixtures/overlap_keys.json, so they cannot drift apart.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { Holding } from "../holdings/types";
import { computeOverlap, stockKey } from "./fundOverlap";

type Case = { why: string; h: Pick<Holding, "name" | "isin" | "assetClass" | "pct">; key: string | null };
const fx = JSON.parse(readFileSync(join(process.cwd(), "..", "backend", "tests", "fixtures", "overlap_keys.json"), "utf8")) as { fund: number; cases: Case[] };

describe("the shared overlap matching rule (compare page side)", () => {
  for (const c of fx.cases) it(c.why, () => expect(stockKey(c.h, fx.fund)?.key ?? null).toBe(c.key));
  it("Bharti Airtel fully paid in one fund and partly paid in the other overlap as one stock", () => {
    const H = (name: string, isin: string | null, pct: number, assetClass = "equity"): Holding =>
      ({ name, isin, assetClass, pct, industry: null, qty: null, valueLakh: null, stockSymbol: null, prevPct: null, change: null });
    const P = (holdings: Holding[]) => ({ asOf: "2026-11-30", previousAsOf: null, source: "s", sourceUrl: null, holdings, exited: [],
      summary: { count: holdings.length, top10Pct: null, assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] } });
    const o = computeOverlap([
      { code: 1, name: "A", portfolio: P([H("Bharti Airtel Limited", "INE397D01024", 4), H("HDFC Bank Limited", null, 6)]) },
      { code: 2, name: "B", portfolio: P([H("Bharti Airtel Limited (Partly Paid)", "IN9397D01014", 1.5), H("HDFC Bank Limited", null, 5)]) },
    ]);
    expect(o.pairs[0].pct).toBeCloseTo(1.5, 6);        // min(4, 1.5) on Bharti Airtel; HDFC Bank has no ISIN in either, so it is never matched by name
    expect(o.pairs[0].common).toBe(1);
  });
});
