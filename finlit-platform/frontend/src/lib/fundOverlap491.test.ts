// Task #491: the overlap maths against hand-worked examples (the brief's own example table is not self-consistent, so the formula is tested, not that table).
import { describe, expect, it } from "vitest";
import { computeOverlap, insights, overlapBand, pairOverlap, readFund, sortStocks, stockKey, type FundIn } from "./fundOverlap";
import type { Holding, Portfolio } from "../holdings/types";

/** A share line: an ordinary Indian share ISIN INE<issuer>01<serial><check>. */
const sh = (issuer: string, pct: number | null, name = `Co ${issuer}`, extra: Partial<Holding> = {}): Holding => ({
  name, isin: `INE${issuer}01010`, industry: "Banks", assetClass: "equity", pct, qty: null, valueLakh: null, stockSymbol: name.toUpperCase().replace(/\W/g, ""), prevPct: null, change: null, ...extra });
const line = (assetClass: string, pct: number, name: string, isin: string | null = null): Holding => ({
  name, isin, industry: null, assetClass, pct, qty: null, valueLakh: null, stockSymbol: null, prevPct: null, change: null });
const port = (holdings: Holding[], asOf = "2026-10-31"): Portfolio => ({ asOf, previousAsOf: null, source: "Test AMC, monthly portfolio disclosure", sourceUrl: null, holdings, exited: [],
  summary: { count: holdings.length, top10Pct: null, assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] } });
const fund = (code: number, holdings: Holding[], asOf?: string): FundIn => ({ code, name: `Fund ${code}`, portfolio: port(holdings, asOf) });

// Hand-worked: A = X 10, Y 5, Z 3, cash 2; B = X 6, Y 8, W 4; C = X 2, Q 7
//   O_AB = min(10,6) + min(5,8) = 11;  O_AC = min(10,2) = 2;  O_BC = min(6,2) = 2
//   O_avg = 15 / 3 = 5;  D = 95.  X contributes (6+2+2)/3 = 3.3333, Y 5/3 = 1.6667: the column adds up to 5.
const A = fund(1, [sh("001A", 10, "X Ltd"), sh("002A", 5, "Y Ltd"), sh("003A", 3, "Z Ltd"), line("cash", 2, "TREPS")]);
const B = fund(2, [sh("001A", 6, "X Ltd"), sh("002A", 8, "Y Ltd"), sh("004A", 4, "W Ltd")]);
const C = fund(3, [sh("001A", 2, "X Ltd"), sh("005A", 7, "Q Ltd")]);

describe("the brief's formula", () => {
  const o = computeOverlap([A, B, C]);
  it("pairwise overlap is the sum of the smaller weights of the stocks both hold", () => {
    expect(o.pairs.map((p) => [p.a, p.b, p.pct, p.common])).toEqual([[0, 1, 11, 2], [0, 2, 2, 1], [1, 2, 2, 1]]);
  });
  it("average pairwise overlap over C(K,2) pairs, and D = 100 - O_avg", () => {
    expect(o.avg).toBe(5);
    expect(o.score).toBe(95);
    expect(o.band).toBe("Low");
    expect(o.complete).toBe(true);
  });
  it("two funds with no stock in common score 100; identical share books score 100 minus their share weight", () => {
    expect(computeOverlap([fund(1, [sh("001A", 50)]), fund(2, [sh("002A", 50)])]).score).toBe(100);
    expect(computeOverlap([fund(1, [sh("001A", 60), sh("002A", 40)]), fund(2, [sh("001A", 60), sh("002A", 40)])]).score).toBe(0);
  });
  it("common stocks (2+ funds) and unique stocks (one fund), with holders and contributions that add up to O_avg", () => {
    expect(o.common.map((s) => s.name).sort()).toEqual(["X Ltd", "Y Ltd"]);
    expect(o.unique.map((s) => s.name).sort()).toEqual(["Q Ltd", "W Ltd", "Z Ltd"]);
    const x = o.stocks.find((s) => s.name === "X Ltd")!;
    expect(x.holders).toBe(3);
    expect(x.weights).toEqual([10, 6, 2]);
    expect(x.contribution).toBeCloseTo(10 / 3, 4);
    expect(x.maxWeight).toBe(10);
    expect(o.stocks.reduce((a, s) => a + s.contribution, 0)).toBeCloseTo(o.avg!, 3);
    expect(o.stocks.find((s) => s.name === "Z Ltd")!.weights).toEqual([3, 0, 0]);   // known and not held: 0
  });
  it("unique holdings per fund: count, names and share of the fund; the rest is shared", () => {
    expect(o.perFund.map((u) => [u.index, u.count, u.pct, u.sharedPct, u.stocks.map((s) => s.name)])).toEqual([
      [0, 1, 3, 15, ["Z Ltd"]], [1, 1, 4, 14, ["W Ltd"]], [2, 1, 7, 2, ["Q Ltd"]]]);
  });
  it("the score with each fund left out (three or more funds)", () => {
    expect(o.without).toEqual([98, 98, 89]);   // without A: O_BC 2 -> 98; without B: O_AC 2 -> 98; without C: O_AB 11 -> 89
  });
});

describe("weights: % of NAV, non-equity left out, never scaled up", () => {
  it("a fund 60% in shares and 40% in cash overlaps 60% with a fund holding the same 60%, not 100%", () => {
    const o = computeOverlap([fund(1, [sh("001A", 60), line("cash", 40, "TREPS")]), fund(2, [sh("001A", 60), line("debt", 40, "GOI 2030", "IN0020200070")])]);
    expect(o.pairs[0].pct).toBe(60);
    expect(o.score).toBe(40);
  });
  it("cash, debt, REITs, fund units, derivatives and paper filed as shares are not stocks", () => {
    expect(stockKey(line("cash", 1, "TREPS"), 1)).toBeNull();
    expect(stockKey(line("other", 2, "Embassy Office Parks REIT", "INE041025011"), 1)).toBeNull();
    expect(stockKey(line("equity", 2, "HDFC Bank NCD", "INE040A08377"), 1)).toBeNull();   // characters 8-9 are 08: a bond, not the share
    expect(stockKey(line("equity", 2, "Some Fund units", "INF879O01068"), 1)).toBeNull();
    expect(stockKey(line("equity", 2, "NIFTY Index Futures"), 1)).toBeNull();
    expect(stockKey(line("equity", 2, "HDFC Bank", "INE040A01034"), 1)).toEqual({ key: "IN:040A", byIsin: true });
    expect(stockKey(line("equity", 2, "Alphabet Inc A", "US02079K3059"), 1)).toEqual({ key: "US02079K3059", byIsin: true });
  });
  it("counts what it left out for the details", () => {
    const f = readFund(fund(1, [sh("001A", 60), line("cash", 30, "TREPS"), line("debt", 10, "Bond", "INE040A08377")]), 0, new Map());
    expect([f.equityPct, f.equityLines, f.excludedLines, f.excludedPct]).toEqual([60, 1, 2, 40]);
  });
});

describe("matching by ISIN, share classes and duplicates", () => {
  it("a company's partly paid and fully paid shares are one stock; a security listed twice is added together", () => {
    const a = fund(1, [sh("397D", 5, "Bharti Airtel Ltd"), { ...sh("397D", 2, "Bharti Airtel Ltd (Partly Paid)"), isin: "IN9397D01014" }, sh("001A", 1), sh("001A", 2)]);
    const b = fund(2, [sh("397D", 4, "Bharti Airtel Ltd"), sh("001A", 9)]);
    const o = computeOverlap([a, b]);
    expect(o.funds[0].w.get("IN:397D")).toBe(7);
    expect(o.funds[0].w.get("IN:001A")).toBe(3);
    expect(o.pairs[0].pct).toBe(7);   // min(7,4) + min(3,9)
    expect(o.funds[0].combined.map((c) => [c.key, c.lines])).toEqual([["IN:397D", 2], ["IN:001A", 2]]);
    expect(o.stocks.find((s) => s.key === "IN:397D")!.name).toBe("Bharti Airtel Ltd");   // the ordinary share's name, not the partly paid line's
  });
  it("names alone never match: two share lines with the same name and no ISIN stay each fund's own", () => {
    // 27 Dec 2026 (the coordinator, the no-ISIN weight rule): a fund that is all no-ISIN lines is now left out of the pairs, never shown as 0%; each
    // fund here also holds one company of its own with an ISIN, so "Mystery Co" is 5% of its share part (not above 5%) and stays; every assertion is unchanged
    const o = computeOverlap([fund(1, [line("equity", 5, "Mystery Co"), sh("040A", 95, "HDFC Bank Limited")]), fund(2, [line("equity", 5, "Mystery Co"), sh("009A", 95, "Infosys Limited")])]);
    expect(o.pairs[0].pct).toBe(0);
    expect(o.funds[0].noIsinLines).toBe(1);
  });
  it("different names for one ISIN still match", () => {
    const o = computeOverlap([fund(1, [sh("040A", 9.95, "HDFC Bank Ltd.")]), fund(2, [sh("040A", 7.49, "HDFC Bank Limited")])]);
    expect(o.pairs[0].pct).toBe(7.49);
    expect(o.common).toHaveLength(1);
  });
});

describe("missing data is never zero overlap, and an incomplete score is never complete", () => {
  it("a fund with no published holdings is left out of every figure and named", () => {
    const o = computeOverlap([A, B, { code: 3, name: "Fund 3", portfolio: { unavailable: "No portfolio is published for this scheme in the sources loaded." } }]);
    expect(o.known).toEqual([0, 1]);
    expect(o.pairs).toHaveLength(1);
    expect(o.avg).toBe(11);           // only the pair that can be worked out
    expect(o.complete).toBe(false);
    expect(o.gaps[0]).toMatch(/Fund 3: holdings not available .*not counted as zero overlap/);
    expect(o.stocks.find((s) => s.name === "X Ltd")!.weights).toEqual([10, 6, null]);   // null, not 0
    expect(o.without).toEqual([null, null, null]);
  });
  it("a failed request is missing too", () => {
    const o = computeOverlap([A, { code: 2, name: "Fund 2", portfolio: undefined, error: "The holdings could not be loaded just now." }]);
    expect(o.known).toEqual([0]);
    expect(o.avg).toBeNull();
    expect(o.score).toBeNull();
    expect(o.complete).toBe(false);
  });
  it("while a portfolio loads nothing is settled", () => {
    const o = computeOverlap([A, { code: 2, name: "Fund 2", portfolio: undefined }]);
    expect(o.settled).toBe(false);
    expect(o.complete).toBe(false);
  });
  it("share lines listed with no weight make the score incomplete", () => {
    const o = computeOverlap([A, fund(2, [sh("001A", 6), sh("009A", null)])]);
    expect(o.complete).toBe(false);
    expect(o.gaps[0]).toMatch(/1 share line listed with no weight/);
  });
  it("different disclosure dates are flagged", () => {
    expect(computeOverlap([A, B]).dates).toEqual({ distinct: ["2026-10-31"], differ: false });
    expect(computeOverlap([A, fund(2, [sh("001A", 6)], "2026-09-30")]).dates).toEqual({ distinct: ["2026-09-30", "2026-10-31"], differ: true });
  });
});

describe("bands: below 30 low, 30 to 60 moderate, above 60 high, read on the figure as shown", () => {
  it.each([[0, "Low"], [29.94, "Low"], [29.96, "Moderate"], [30, "Moderate"], [60, "Moderate"], [60.04, "Moderate"], [60.06, "High"], [100, "High"]] as const)("%s -> %s", (v, b) => {
    expect(overlapBand(v)).toBe(b);
  });
});

describe("the common stocks table's three orders", () => {
  // P [30,1,0] adds min 1 over 3 pairs = 0.33; R [1,1,1] adds 3/3 = 1; S [5,5,0] adds 5/3 = 1.67
  const o = computeOverlap([fund(1, [sh("00P1", 30, "P Ltd"), sh("00R1", 1, "R Ltd"), sh("00S1", 5, "S Ltd")]), fund(2, [sh("00P1", 1, "P Ltd"), sh("00R1", 1, "R Ltd"), sh("00S1", 5, "S Ltd")]), fund(3, [sh("00R1", 1, "R Ltd")])]);
  it("by overlap contribution, by number of funds (ties by contribution), by largest single allocation", () => {
    expect(sortStocks(o.common, "overlap").map((s) => s.name)).toEqual(["S Ltd", "R Ltd", "P Ltd"]);
    expect(sortStocks(o.common, "holders").map((s) => s.name)).toEqual(["R Ltd", "S Ltd", "P Ltd"]);
    expect(sortStocks(o.common, "weight").map((s) => s.name)).toEqual(["P Ltd", "S Ltd", "R Ltd"]);
  });
});

describe("insights come from the figures and only describe", () => {
  const o = computeOverlap([A, B, C]);
  const lines = insights(o, (i) => `Fund ${i + 1}`);
  it("names the most alike pair with its figure and the stocks behind it", () => {
    expect(lines[0]).toBe("Fund 1 and Fund 2 have 11.0% portfolio overlap (2 stocks in common), driven mainly by X and Y.");
  });
  it("the least alike pair, stocks every fund holds, what each fund adds", () => {
    expect(lines).toContain("The least alike pair is Fund 2 and Fund 3: 2.0% overlap.");
    expect(lines).toContain("1 stock is held by all 3 funds, led by X.");
    expect(lines).toContain("Fund 3 introduces 1 stock not held by the other selected funds: 7.0% of its portfolio.");
    expect(lines.at(-1)).toBe("Across the 3 schemes, an average pair has 5.0% of its money in the same stocks: low overlap by the bands used here.");
  });
  it("answers whether each fund adds diversification, from the score without it (D = 95; without A 98, without B 98, without C 89)", () => {
    expect(lines).toContain("Fund 3 adds the most to the score: without it, the other 2 funds score 89/100, against 95/100 with all 3.");
    expect(lines).toContain("Without Fund 1 or Fund 2, the other 2 funds score 98/100: higher than with all 3, because each one's average overlap with the others is above the average pair's.");
    // the reason holds: A's pairs average (11 + 2) / 2 = 6.5 and B's (11 + 2) / 2 = 6.5, both above the average pair's 5
  });
  it("leaves that out when the score is partial", () => {
    const partial = computeOverlap([A, B, C, { code: 9, name: "Fund 9", portfolio: { unavailable: "x" } }]);
    expect(insights(partial, (i) => `Fund ${i + 1}`).join(" ")).not.toMatch(/to the score|other \d funds score/);
  });
  it("never advises", () => {
    for (const l of lines) expect(l).not.toMatch(/\b(buy|sell|hold on|reduce|avoid|accumulate|target|best|recommend|should)\b/i);
  });
  it("says nothing without two known funds", () => {
    expect(insights(computeOverlap([A]), () => "x")).toEqual([]);
  });
  it("pairOverlap is symmetric", () => {
    const info = new Map();
    const fa = readFund(A, 0, info), fb = readFund(B, 1, info);
    expect(pairOverlap(fa, fb).pct).toBe(pairOverlap(fb, fa).pct);
  });
});
