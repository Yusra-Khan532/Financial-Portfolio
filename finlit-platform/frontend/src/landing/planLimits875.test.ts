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
    expect(find("FinLit AI").v).toEqual(ORDER.map((k) => (L[k].aiQuestions ? `${n(L[k].aiQuestions)} questions a month` : "N")));
    expect([L.free.aiQuestions, L.mfetf.aiQuestions, L.equity.aiQuestions]).toEqual([0, 0, 0]);
  });

  it("the Watchlists tool card and the combined plan's extras say the same", () => {
    const card = AREAS.flatMap((a: { tools: unknown[][] }) => a.tools).find((t: unknown[]) => t[0] === "wl")!;
    expect(card[5]).toBe(`${L.equity.watchlists} lists and ${n(L.equity.watchlistStocks)} stocks on Equity Portfolio and Combined · `
      + `${L.gold.watchlists} lists and ${n(L.gold.watchlistStocks)} stocks on Gold and Platinum`);
    const extras = Object.fromEntries(COMBINED.extras as [string, string][]);
    expect(extras["Watchlists"]).toBe(`${L.combined.watchlists} lists, ${n(L.combined.watchlistStocks)} stocks in all`);
    expect(extras["FinLit AI"]).toBe(`${n(L.combined.aiQuestions)} questions a month`);
    const ai = AREAS.flatMap((a: { tools: unknown[][] }) => a.tools).find((t: unknown[]) => t[0] === "ai")! as unknown[];
    expect((ai[9] as string[][]).find((f) => f[2] === "clock")).toEqual([`${n(L.gold.aiQuestions)} a month`, `${n(L.platinum.aiQuestions)} on Platinum`, "clock"]);
  });

  it("the file is the backend's export, and Mutual Fund + ETF has no watchlist", () => {
    expect(limits.source).toMatch(/entitlements\.py/);
    expect(L.mfetf.watchlists).toBe(0);
    // the owner, 22 Dec 2026: Gold 500 and Platinum 1000 written answers a month (were 100 and 300); Combined 60; none on the others
    expect(ORDER.map((k) => L[k].aiQuestions)).toEqual([0, 0, 0, 500, 1000, 60]);
  });
});

import { aiQuestionsShown, aiQuestionsText, watchlistsShown } from "../lib/planLimits";

describe("the account page's watchlist line follows the same source", () => {
  it("shows the enforced lists and stocks, and says plainly when the plan has none", () => {
    const server = { watchlist_lists: 3, watchlist_symbols: 30 };          // the server's tier figure, which Mutual Fund + ETF cannot use
    expect(watchlistsShown("mfetf", server)).toEqual({ lists: "Not in this plan", stocks: "Not in this plan" });
    expect(watchlistsShown("platinum", { watchlist_lists: 50, watchlist_symbols: 1000 })).toEqual({ lists: "50", stocks: "1,000" });
    expect(watchlistsShown("combined", server)).toEqual({ lists: "3", stocks: "30" });
    expect(watchlistsShown(null, server)).toEqual({ lists: "3", stocks: "30" });
  });
});

describe("the plans page, the account page and the enforced quota say the same FinLit AI figure for every plan (the owner's 22 Dec figures)", () => {
  // planLimits.json is the backend's enforced quota (backend/tests/test_plan_limits_875.py: quota.allowance for every plan equals the file)
  it("every plan: the plans table cell, the account page line and the file", () => {
    const row = find("FinLit AI").v;
    ORDER.forEach((k, i) => {
      const q = L[k].aiQuestions;
      expect(row[i]).toBe(q ? `${n(q)} questions a month` : "N");
      expect(aiQuestionsShown(k)).toBe(q ? n(q) : "Not in this plan");
      if (q) expect(aiQuestionsText(k)).toBe(n(q));
    });
    expect([aiQuestionsShown("gold"), aiQuestionsShown("platinum"), aiQuestionsShown("combined")]).toEqual(["500", "1,000", "60"]);
    expect(aiQuestionsShown(null)).toBeNull();
  });
});
