// Task #751 B1 (Chinmay Jain, 16 Dec 2026, the change spec: a Mutual Fund Compare page with "category, AUM, NAV, Mutual Fund Score and its parts,
// returns, risk measures, expense ratio / cost, exit load, manager, top holdings, ... chart", and "Compare funds" in the Mutual funds menu). The
// compare page of task #548 already had every row but four; this checks the four it gains (category, NAV, fund manager, top 5 holdings), read only
// from what the fund pages read, each blank with its reason, never ranked; the five groups of the pack stay as they were; and the menu entry.
import { describe, expect, it } from "vitest";
import type { CompareFund, FundFacts } from "./mf";
import { GROUPS, ROWS, TOP_N, buildFunds, leads, rowOf, type Inputs } from "./fundCompare548";
import { HEADER_MENUS, MENU, isHere } from "./nav";

const ret = (v: number | null) => ({ value: v, kind: "absolute" as const, from: "2025-12-04", why: v == null ? "No figure on file." : null });
const fund = (code: number, name: string, category: string, nav: number | null): CompareFund => ({
  code, name, amc: "Some Mutual Fund", category, plan: "Direct", option: "Growth", optionClass: "Growth", nav, navDate: "2026-12-04", change: null, active: true,
  returns: { "1m": ret(1), "6m": ret(2), "1y": ret(3), "3y": ret(4), "5y": ret(5) },
  risk: { vol1y: { value: 10, why: null }, vol3y: { value: 11, why: null }, maxDrawdown: { value: -20, why: null, peak: null, trough: null, since: null } },
  history: { source: "amfi", from: "2015-07-23", note: null },
} as unknown as CompareFund);
const FUNDS = [fund(122639, "Parag Parikh Flexi Cap Fund", "Equity Scheme - Flexi Cap Fund", 96.3596), fund(120503, "Axis ELSS Tax Saver Fund", "Equity Scheme - ELSS", null), fund(1, "A Fund", "", 12.5)];
const NO_MGR = "Fund managers are named in each scheme's factsheet (PDF); no free machine-readable official source was found, so none is shown.";
const FACTS: FundFacts[] = [
  { code: 122639, order: [], facts: { managers: { unavailable: NO_MGR } } },
  { code: 120503, order: [], facts: { managers: { value: ["Shreyash Devalkar", "Ashish Naik"], asOf: "2026-11-30", source: "Factsheet" } } },
  { code: 1, order: [], facts: {} },
];
const H = (name: string, pct: number | null) => ({ name, isin: name, assetClass: "equity", pct, industry: null });
const PORTS = [
  { asOf: "2026-10-31", source: "PPFAS Mutual Fund, monthly portfolio disclosure", sourceUrl: null, holdings: [H("HDFC Bank", 7.49), H("Power Grid", 5.63), H("Netflix", 3.06), H("ITC", 4.2), H("Bajaj Holdings", 6.1), H("Coal India", 4.9), H("Cash", null)] },
  { unavailable: "No portfolio is published for this scheme in the sources loaded." },
  undefined,
] as never[];
const inputs = (o: Partial<Inputs> = {}): Inputs => ({ funds: FUNDS, spark: null, scores: [], scoresLoading: false, locked: false, facts: FACTS, factsState: ["ok", "ok", "ok"], portfolios: PORTS, portfolioErrors: [null, null, null], ...o });

describe("task #751 B1: the compare page's new rows", () => {
  const { funds } = buildFunds(inputs());
  it("the pack's five groups keep their order and rows; Fund details comes after them, and Top 5 holdings ends Holdings", () => {
    expect(GROUPS.map((g) => g.t)).toEqual(["Returns", "Risk", "Mutual Fund Score", "Cost and size", "Holdings", "Fund details"]);
    expect(GROUPS[4].rows.map((r) => r.k)).toEqual(["hdate", "ov", "uq", "top"]);
    expect(GROUPS[5].rows.map((r) => [r.k, r.l])).toEqual([["cat", "Category"], ["nav", "NAV"], ["mgr", "Fund manager"]]);
    expect(TOP_N).toBe(5);
  });
  it("facts only: none of the new rows is ranked, so 'Leads on' counts exactly what it counted before", () => {
    for (const k of ["cat", "nav", "mgr", "top"]) expect(rowOf(k).dir, k).toBeNull();
    const before = ROWS.filter((r) => !["cat", "nav", "mgr", "top"].includes(r.k));
    expect(leads(funds, ROWS)).toEqual(leads(funds, before));
  });
  it("Category: AMFI's category without the scheme type, the full name kept for the pop-up; a blank says why", () => {
    expect(rowOf("cat").get(funds[0])).toMatchObject({ v: "Flexi Cap Fund", why: null, note: "Equity Scheme - Flexi Cap Fund" });
    expect(rowOf("cat").get(funds[1]).v).toBe("ELSS");
    expect(rowOf("cat").get(funds[2])).toMatchObject({ v: null, why: "AMFI gives no category for this scheme." });
  });
  it("NAV: as the fund page writes it (up to 4 decimals), with its date; a blank says why", () => {
    const v = rowOf("nav").get(funds[0]);
    expect([rowOf("nav").fmt(v.v!, funds[0]), v.asOf]).toEqual(["₹96.3596", "2026-12-04"]);
    expect(rowOf("nav").fmt(12.5, funds[2])).toBe("₹12.50");
    expect(rowOf("nav").get(funds[1])).toMatchObject({ v: null, why: "AMFI has no NAV on file for this scheme." });
  });
  it("Fund manager: the fund page's own fact, or its reason word for word", () => {
    expect(funds[0].mgr).toMatchObject({ v: null, why: NO_MGR });
    expect(funds[1].mgr).toMatchObject({ v: "Shreyash Devalkar, Ashish Naik", why: null, asOf: "2026-11-30", source: "Factsheet" });
    expect(funds[2].mgr.why).toBe("The fund manager is not published in the sources loaded for this scheme.");
    expect(buildFunds(inputs({ factsState: ["loading", "error", "ok"] })).funds.slice(0, 2).map((f) => f.mgr.why)).toEqual(["Loading.", "The fund facts could not be loaded right now."]);
  });
  it("Top 5 holdings: the five largest by weight from the same disclosure, with its date and source; a blank says why", () => {
    expect(funds[0].top.list).toEqual([{ name: "HDFC Bank", pct: 7.49 }, { name: "Bajaj Holdings", pct: 6.1 }, { name: "Power Grid", pct: 5.63 }, { name: "Coal India", pct: 4.9 }, { name: "ITC", pct: 4.2 }]);
    expect(funds[0].top).toMatchObject({ asOf: "2026-10-31", source: "PPFAS Mutual Fund, monthly portfolio disclosure", why: null });
    expect(funds[0].top.v).toBe("HDFC Bank 7.49%, Bajaj Holdings 6.10%, Power Grid 5.63%, Coal India 4.90%, ITC 4.20%");
    expect(funds[1].top).toMatchObject({ v: null, why: "No portfolio is published for this scheme in the sources loaded.", list: [] });
    expect(funds[2].top).toMatchObject({ v: null, why: "Loading the holdings." });
  });
});

describe("task #751 B1: 'Compare funds' in the Mutual funds menu", () => {
  const g = MENU.find((x) => x.id === "funds")!;
  it("sits after the screener, at the compare page's own address, in the side menu and the header's MF & ETF menu", () => {
    expect(g.items.map((i) => i.label)).toEqual(["Mutual funds", "Mutual fund screener", "Compare funds", "ETFs", "SIP Pulse"]);
    const it0 = g.items.find((i) => i.label === "Compare funds")!;
    expect([it0.to, it0.icon]).toEqual(["/funds/compare", "compare"]);
    expect(HEADER_MENUS.find((m) => m.id === "funds")!.cols.flat().flatMap((x) => x.items).some((i) => i.to === "/funds/compare")).toBe(true);
  });
  it("on the compare page the menu marks Compare funds, not Mutual funds; a fund page still marks Mutual funds", () => {
    const funds = g.items.find((i) => i.to === "/funds")!, cmp = g.items.find((i) => i.to === "/funds/compare")!;
    expect([isHere("/funds/compare", funds), isHere("/funds/compare", cmp)]).toEqual([false, true]);
    expect([isHere("/funds/screener", funds), isHere("/funds/122639", funds)]).toEqual([false, true]);
  });
});
