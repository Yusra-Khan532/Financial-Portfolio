// Task #875 (22 Dec 2026, the coordinator's decisions): one source for the plan figures members see. The backend's enforced limits are exported
// to planLimits.json (backend/scripts/export_plan_limits.py; backend/tests/test_plan_limits_875.py keeps the file equal to the backend), and the
// plans table's Watchlists and FinLit AI rows, the Watchlists tool card and the combined plan's extras must say exactly those figures.
import { describe, expect, it } from "vitest";
import { AREAS, COMBINED, PLANS } from "./goliveData.js";
import limits from "./planLimits.json";

type Row = { n: string; v: string[]; subs?: Row[] };
const ORDER = ["free", "mfetf", "equity", "gold", "platinum", "combined"] as const;      // the table's columns: PLANS.P, then the combined plan
const L = limits.plans as Record<(typeof ORDER)[number], { watchlists: number; watchlistStocks: number; aiQuestions: number }>;
const n = (x: number) => x.toLocaleString("en-IN");
const find = (name: string): Row => { let hit: Row | null = null; JSON.stringify(PLANS, (_k, v) => { if (!hit && v && v.n === name && Array.isArray(v.v)) hit = v; return v; }); return hit!; };

describe("the plans table says the limits the backend enforces", () => {
  it("watchlists: lists, and stocks across all lists, per plan", () => {
    const w = find("Watchlists");
    expect(w.v).toEqual(ORDER.map((k) => (L[k].watchlists ? `${L[k].watchlists} lists` : "N")));
    expect(w.subs!.map((s) => s.n)).toEqual(["Watchlists", "Stocks across all lists"]);
    expect(w.subs![0].v).toEqual(ORDER.map((k) => (L[k].watchlists ? String(L[k].watchlists) : "N")));
    expect(w.subs![1].v).toEqual(ORDER.map((k) => (L[k].watchlistStocks ? n(L[k].watchlistStocks) : "N")));
  });

  it("FinLit AI: questions a month per plan; none on Free and the one-area plans (task #621, enforced as 0 since #875)", () => {
    expect(find("FinLit AI").v).toEqual(ORDER.map((k) => (L[k].aiQuestions ? `${L[k].aiQuestions} questions a month` : "N")));
    expect([L.free.aiQuestions, L.mfetf.aiQuestions, L.equity.aiQuestions]).toEqual([0, 0, 0]);
  });

  it("the Watchlists tool card and the combined plan's extras say the same", () => {
    const card = AREAS.flatMap((a: { tools: unknown[][] }) => a.tools).find((t: unknown[]) => t[0] === "wl")!;
    expect(card[5]).toBe(`${L.equity.watchlists} lists and ${n(L.equity.watchlistStocks)} stocks on Equity Portfolio and Combined · `
      + `${L.gold.watchlists} lists and ${n(L.gold.watchlistStocks)} stocks on Gold and Platinum`);
    const extras = Object.fromEntries(COMBINED.extras as [string, string][]);
    expect(extras["Watchlists"]).toBe(`${L.combined.watchlists} lists, ${n(L.combined.watchlistStocks)} stocks in all`);
    expect(extras["FinLit AI"]).toBe(`${L.combined.aiQuestions} questions a month`);
  });

  it("the file is the backend's export, and Mutual Fund + ETF has no watchlist", () => {
    expect(limits.source).toMatch(/entitlements\.py/);
    expect(L.mfetf.watchlists).toBe(0);
    expect(L.platinum.aiQuestions).toBe(300);
  });
});

import { watchlistsShown } from "../lib/planLimits";

describe("the account page's watchlist line follows the same source", () => {
  it("shows the enforced lists and stocks, and says plainly when the plan has none", () => {
    const server = { watchlist_lists: 3, watchlist_symbols: 30 };          // the server's tier figure, which Mutual Fund + ETF cannot use
    expect(watchlistsShown("mfetf", server)).toEqual({ lists: "Not in this plan", stocks: "Not in this plan" });
    expect(watchlistsShown("platinum", { watchlist_lists: 50, watchlist_symbols: 1000 })).toEqual({ lists: "50", stocks: "1,000" });
    expect(watchlistsShown("combined", server)).toEqual({ lists: "3", stocks: "30" });
    expect(watchlistsShown(null, server)).toEqual({ lists: "3", stocks: "30" });
  });
});
