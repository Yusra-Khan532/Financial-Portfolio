// Task #546: the pure parts of the mutual fund report (lib/mfReport.ts). The figures are lines of PPFAS's real disclosure of 31 Oct 2026 (scheme 122640)
// and AMFI's real exit-load wording for it, so every count and total the page shows is worked out from data, never typed.
import { describe, expect, it } from "vitest";
import type { Holding, Portfolio } from "../holdings/types";
import {
  glancePoints, holdingName, holdingsModel, kindOf, maxLabel, moveCounts, movesOf, ordinal, parseExitLoad, pctS, ranked, romLevel, shortHolding, squarify, stepText, topMoves,
} from "./mfReport";

const H = (name: string, isin: string | null, industry: string | null, assetClass: string, pct: number, prevPct: number | null, change: string, stockSymbol: string | null = null): Holding =>
  ({ name, isin, industry, assetClass, pct, qty: null, valueLakh: pct * 1000, stockSymbol, prevPct, change: change as unknown as number });
const HOLD: Holding[] = [
  H("HDFC Bank Limited", "INE040A01034", "Banks", "equity", 7.49, 7.75, "decreased", "HDFCBANK"),
  H("Power Grid Corporation of India Limited", "INE752E01010", "Power", "equity", 5.63, 5.6, "increased", "POWERGRID"),
  H("ITC Limited", "INE154A01025", "Diversified FMCG", "equity", 5.49, 5.49, "unchanged", "ITC"),
  H("Coal India Limited", "INE522F01014", "Consumable Fuels", "equity", 4.95, 5.39, "decreased", "COALINDIA"),
  H("HCL Technologies Limited", "INE860A01027", "IT - Software", "equity", 4.54, 3.96, "increased", "HCLTECH"),
  H("Alphabet Inc A", "US02079K3059", "Listed abroad", "equity", 3.42, 4.29, "decreased"),
  H("Netflix Inc", "US64110L1061", "Listed abroad", "equity", 3.06, null, "new"),
  H("Infosys Limited", "INE009A01021", "IT - Software", "equity", 3.45, 2.93, "increased", "INFY"),
  H("Tata Consultancy Services Limited", "INE467B01029", "IT - Software", "equity", 3.02, 2.5, "increased", "TCS"),
  H("DLF Limited", "INE271C01023", "Realty", "equity", 3.36, 2.45, "increased", "DLF"),
  H("Embassy Office Parks REIT", "INE041025011", null, "other", 2.35, 2.49, "decreased"),
  H("Canara Bank (18/12/2026)", "INE476A16F78", null, "debt", 0.29, 0.31, "decreased"),
  H("Bank of Baroda (05/11/2026)", "INE028A16KH5", null, "debt", 0.07, null, "new"),
  H("TRP_021126", null, null, "cash", 0.9, 1.2, "decreased"),
];
const PF: Portfolio = {
  asOf: "2026-10-31", previousAsOf: "2026-09-30", source: "PPFAS Mutual Fund, monthly portfolio disclosure", sourceUrl: null, holdings: HOLD,
  exited: [{ name: "Meta Platforms Registered Shares A", isin: "US30303M1027", prevPct: 2.83 }, { name: "Grasim Industries Limited", isin: "INE047A01021", prevPct: 0.02 }],
  summary: { count: 14, top10Pct: null, assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] },
};
// AMFI scheme details, 30 Nov 2026, for 122640 (word for word, including the missing spaces after the full stops)
const PPFAS_EXIT = "10% of the units may be redeemed without any exit load from the date of allotment. Any redemption or switch-out in excess of the limit shall be subject to the following exit load: 2.00 % if the investment is redeemed on or before 365 days from the date of allotment of units.1.00 % if the investment is redeemed after 365 days but on or before 730 days from the date of allotment of units.No Exit Load will be charged if investment is redeemed after 730 days from the date of allotment of units";

describe("names as shown", () => {
  it("drops Limited; a tri-party repo by its clearing name (task #635's PDF), net receivables in sentence case", () => {
    expect(holdingName("HDFC Bank Limited")).toBe("HDFC Bank");
    expect(holdingName("TRP_021126")).toBe("Tri-party repo (TREPS)");
    expect(holdingName("Net Receivables / (Payables)")).toBe("Net receivables / (payables)");
    expect(shortHolding("Meta Platforms Registered Shares A")).toBe("Meta Platforms");
    expect(shortHolding("Power Grid Corporation of India Limited")).toBe("Power Grid");
  });
});

describe("section 06: every count and total from the disclosure", () => {
  const m = holdingsModel(PF);
  it("orders by share, counts the 10 largest and the holdings below 1%", () => {
    expect(m.count).toBe(13);   // 27 Dec 2026, a rule the coordinator changed: a cash line is not a holding (was 14, with the 1 cash line)
    expect(m.top.map((r) => r.rank)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
    expect(m.top[0].name).toBe("HDFC Bank");
    expect(m.top10).toBeCloseTo(7.49 + 5.63 + 5.49 + 4.95 + 4.54 + 3.45 + 3.42 + 3.36 + 3.06 + 3.02, 2);
    expect(m.small).toBe(2);   // 27 Dec 2026, a rule the coordinator changed: the cash line TRP_021126 (0.9%) is not a holding (was 3)
    expect(m.smallPct).toBeCloseTo(0.29 + 0.07, 2);   // 27 Dec 2026, a rule the coordinator changed: the cash line TRP_021126 (0.9%) is not a holding (was 0.29 + 0.07 + 0.9)
    expect(m.big + m.small).toBe(m.count);
  });
  it("sorts every line into one kind: shares in India, abroad (ISIN outside India), REITs, debt and cash", () => {
    expect(kindOf({ assetClass: "equity", isin: "US64110L1061", industry: "Listed abroad" })).toBe("abroad");
    expect(kindOf({ assetClass: "equity", isin: "INE040A01034", industry: "Banks" })).toBe("india");
    const k = Object.fromEntries(m.kinds.map((x) => [x.kind, x.n]));
    expect(k).toEqual({ india: 8, abroad: 2, other: 1, debt: 2, cash: 1 });
    expect(m.equity.n).toBe(10);
    expect(m.kinds.reduce((a, x) => a + x.pct, 0)).toBeCloseTo(m.totalPct, 2);
  });
  it("works out industries from the lines when the summary has none; shares abroad group as Listed abroad", () => {
    const it = m.industries.find((x) => x.name === "IT - Software")!;
    expect(it.pct).toBeCloseTo(4.54 + 3.45 + 3.02, 2);
    expect(it.holdings).toHaveLength(3);
    expect(m.industries.find((x) => x.name === "Listed abroad")!.holdings).toHaveLength(2);
    expect(m.industries[0].pct).toBeGreaterThanOrEqual(m.industries[1].pct);
  });
  it("the other holdings are the lines after the 10 largest (grouped by task #635: mfOtherHoldings635.test.ts)", () => {
    expect(m.rest.map((r) => r.kind)).toEqual(["other", "cash", "debt", "debt"]);
    expect(m.rest[0].isin).toBe("INE041025011");
  });
  it("draws the 10 largest as boxes that fill the space exactly", () => {
    const boxes = squarify(m.top.map((r) => ({ v: r.pct, item: r })), 0, 0, 800, 340);
    expect(boxes).toHaveLength(10);
    expect(boxes.reduce((a, b) => a + b.w * b.h, 0)).toBeCloseTo(800 * 340, 0);
    for (const b of boxes) { expect(b.x + b.w).toBeLessThanOrEqual(800.001); expect(b.y + b.h).toBeLessThanOrEqual(340.001); }
  });
});

describe("section 07: this month's moves", () => {
  const ms = movesOf(PF);
  it("counts new, exited, increased and decreased against the month before (unchanged lines are no move)", () => {
    expect(moveCounts(ms)).toEqual({ New: 2, Exited: 2, Increased: 5, Decreased: 6, All: 15 });
    const meta = ms.find((x) => x.name.startsWith("Meta"))!;
    expect(meta).toMatchObject({ kind: "Exited", now: 0, before: 2.83, change: -2.83, hkind: "abroad" });
    expect(ms.find((x) => x.name === "Netflix Inc")).toMatchObject({ kind: "New", before: null, change: 3.06 });
  });
  it("the largest added and cut leave debt and cash out", () => {
    const t = topMoves(ms);
    expect(t.added[0].name).toBe("Netflix Inc");
    expect(t.added.map((x) => x.name)).toContain("DLF");
    expect(t.cut[0].name).toBe("Meta Platforms Registered Shares A".replace(/ Limited/, ""));
    expect([...t.added, ...t.cut].every((x) => x.hkind !== "debt" && x.hkind !== "cash")).toBe(true);
  });
});

describe("section 05: the exit load read from AMFI's own wording", () => {
  it("reads PPFAS's three steps and the 10% free share", () => {
    const e = parseExitLoad(PPFAS_EXIT)!;
    expect(e.freePct).toBe(10);
    expect(e.steps).toEqual([{ from: 0, to: 365, pct: 2 }, { from: 365, to: 730, pct: 1 }, { from: 730, to: null, pct: 0 }]);
    expect(e.steps.map(stepText)).toEqual(["in the first year", "in the second year", "after two years"]);
  });
  it("Nil is one step; wording it cannot read gives no timeline, never a guess", () => {
    expect(parseExitLoad("Nil")!.steps).toEqual([{ from: 0, to: null, pct: 0 }]);
    expect(parseExitLoad("As per the scheme information document")).toBeNull();
    expect(parseExitLoad("")).toBeNull();
    expect(parseExitLoad("1% if redeemed within 1 year from the date of allotment.")!.steps).toEqual([{ from: 0, to: 365, pct: 1 }, { from: 365, to: null, pct: 0 }]);
  });
});

describe("risk-o-meter, ranking, glance and labels", () => {
  it("places AMFI's words on the six SEBI levels", () => {
    expect(romLevel("Very High")).toBe(6);
    expect(romLevel("Moderately High")).toBe(4);
    expect(romLevel("Low to Moderate")).toBe(2);
    expect(romLevel("Riskiest")).toBeNull();
  });
  it("ranks by the chosen figure; a row without it keeps no rank", () => {
    const r = ranked([{ key: "a", code: 1, name: "A", sub: "", r1: 1, r3: 10, sc: null, scLabel: null }, { key: "b", code: 2, name: "B", sub: "", r1: 5, r3: null, sc: 60, scLabel: "Average" },
      { key: "c", code: 3, name: "C", sub: "", r1: 3, r3: 12, sc: 70, scLabel: "Healthy" }], "r3");
    expect(r.map((x) => [x.key, x.rk])).toEqual([["c", 1], ["a", 2], ["b", null]]);
    expect(ranked(r, "sc").map((x) => x.key)).toEqual(["c", "b", "a"]);
  });
  it("at a glance: up to two points where the fund reads better and one where it reads worse, in plain words", () => {
    const g = glancePoints({ downCapture: 46, ter: 1.29, terMedian: 2.09, plan: "Regular", r1: 1.23, r1Peers: [5, 6, 7, 8, 9], r3: 12, r3Median: 11.5 });
    expect(g.map((x) => x.title)).toEqual(["Falls less", "Costs less", "Last year trailed"]);
    expect(g[1].text).toBe("1.29% a year, median of similar Regular plans 2.09%");
    expect(g.map((x) => x.go)).toEqual(["risk", "cost", "returns"]);
    expect(JSON.stringify(g)).not.toMatch(/\b(buy|sell|hold|avoid|accumulate|target|best)\b/i);
  });
  it("formats signed percentages, ordinals and the NAV chart's longest range (task #162)", () => {
    expect(pctS(1.234)).toBe("+1.23%");
    expect(pctS(-0.96)).toBe("−0.96%");
    expect(pctS(null)).toBe("—");
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 103].map(ordinal)).toEqual(["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "103rd"]);
    expect(maxLabel("2013-05-28")).toBe("Since launch");
    expect(maxLabel("2006-04-03")).toBe("Since 2006");
  });
});
