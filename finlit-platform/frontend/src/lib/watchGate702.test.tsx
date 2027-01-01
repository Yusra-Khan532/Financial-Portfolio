// @vitest-environment jsdom
// Task #702: every button that adds a company to a watchlist asks one rule (lib/watchGate), which says what the server enforces: watchlists need the
// shares area (a Mutual Fund + ETF member has none, though its access tier is the same as Equity Portfolio's), and a plan keeps its number of companies.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { cleanup, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import limits from "../landing/planLimits.json";
import type { PlanKey } from "./auth";
import { tierOf } from "./auth";
import { passes, type Gate } from "./ui";
import { mayWatch, watchFit, watchLimit, watchMany, watchOpen } from "./watchGate";
import type { WState } from "./watchlist";

vi.mock("./alerts", () => ({ useAlerts: () => ({ alerts: [] }) }));
import { useSetup } from "../components/dashboard/Setup";
import { PLAN_FOR_WATCHLIST } from "./planGates";

const PLANS = Object.keys(limits.plans) as PlanKey[];
const ui = (key: PlanKey) => ({ has: (g: Gate) => passes(g, tierOf(key), key), upgrade: vi.fn(), toast: vi.fn() });
const state = (...lists: string[][]): WState => ({ lists: lists.map((symbols, i) => ({ id: `l${i}`, name: `List ${i}`, symbols })), meta: {} });
const some = (n: number, p = "S") => Array.from({ length: n }, (_, i) => `${p}${i}`);
const store = (s: WState) => ({ get: () => s, has: (x: string) => s.lists.some((l) => l.symbols.includes(x)), add: vi.fn((x: string) => { s.lists[0].symbols.push(x); }) });

afterEach(cleanup);

describe("who has a watchlist, and how many companies", () => {
  it("is the server's figure for every plan", () => {
    for (const k of PLANS) expect([k, watchLimit(ui(k).has)]).toEqual([k, limits.plans[k].watchlistStocks]);
  });
  it("a Mutual Fund + ETF member and a Free one are told which plans have it, and nothing is added", () => {
    for (const k of ["mfetf", "free"] as PlanKey[]) {
      const u = ui(k), w = store(state([]));
      expect(watchOpen(u)).toBe(false);
      expect(mayWatch(u, state([]), "TCS")).toBe(false);
      expect(watchMany(u, w, ["TCS", "INFY"])).toEqual([]);
      expect(w.add).not.toHaveBeenCalled();
      expect(u.toast).not.toHaveBeenCalled();
      expect(u.upgrade).toHaveBeenCalledTimes(3);
      expect(u.upgrade).toHaveBeenLastCalledWith("equity", "Watchlists are part of the Equity Portfolio, Combined, Gold and Platinum plans.");
    }
  });
  it("Equity Portfolio and Combined add up to the limit, then hear what the higher plans keep", () => {
    for (const k of ["equity", "combined"] as PlanKey[]) {
      const u = ui(k);
      expect(mayWatch(u, state(some(29)), "TCS")).toBe(true);
      expect(u.upgrade).not.toHaveBeenCalled();
      expect(mayWatch(u, state(some(20), some(10, "T")), "TCS")).toBe(false);
      expect(u.upgrade).toHaveBeenCalledWith("gold", "Your plan keeps up to 30 stocks; Gold and Platinum keep up to 1,000.");
    }
  });
  it("a company already on a list can go on another one when the plan is full: it is counted once", () => {
    expect(mayWatch(ui("equity"), state(some(30), []), "S3")).toBe(true);
    expect(mayWatch(ui("equity"), state(some(30), some(30)), "TCS")).toBe(false);
  });
  it("Gold and Platinum are told the list is full, with no plan to buy", () => {
    for (const k of ["gold", "platinum"] as PlanKey[]) {
      const u = ui(k);
      expect(mayWatch(u, state(some(1000)), "TCS")).toBe(false);
      expect(u.toast).toHaveBeenCalledWith("Your watchlist is full (1,000 stocks).");
      expect(u.upgrade).not.toHaveBeenCalled();
    }
  });
});

describe("several companies at once", () => {
  it("adds what fits and says how many did not", () => {
    const u = ui("equity"), w = store(state(some(28)));
    expect(watchMany(u, w, ["A", "B", "C", "D", "S1", "A"])).toEqual(["A", "B"]);
    expect(u.toast).toHaveBeenCalledWith("2 companies added to your watchlist. 2 did not fit: your plan keeps up to 30 stocks.");
  });
  it("says so when all are there already, or none fits", () => {
    const u = ui("equity"), full = store(state(some(30)));
    watchMany(u, full, ["S1"]); expect(u.toast).toHaveBeenCalledWith("These companies are already on your watchlist.");
    expect(watchMany(u, full, ["NEW"])).toEqual([]); expect(u.upgrade).toHaveBeenCalledTimes(1); expect(full.add).not.toHaveBeenCalled();
    const one = ui("gold"); watchMany(one, store(state([])), ["TCS"]); expect(one.toast).toHaveBeenCalledWith("1 company added to your watchlist.");
  });
  it("counts a member already over the limit (a smaller plan now) as full", () => {
    expect(watchFit(state(some(45)), ["NEW", "S2"], 30)).toEqual({ fit: ["S2"], left: 1 });
  });
});

describe("the pages", () => {
  it("the dashboard's checklist sends a plan without watchlists to the plans, any other to the watchlist", () => {
    for (const k of PLANS) {
      const step = renderHook(() => useSetup(0, "gold", ui(k).has(PLAN_FOR_WATCHLIST))).result.current.steps.find((s) => s.t === "Follow a stock")!;
      expect([k, step.to]).toEqual([k, limits.plans[k].watchlists ? "/watchlist" : "/plans"]);
    }
  });
  it("every file that adds a company to a watchlist asks this rule first", () => {
    const SRC = join(__dirname, "..");
    const files = (d: string): string[] => readdirSync(d).flatMap((f) => { const p = join(d, f); return statSync(p).isDirectory() ? files(p) : /\.tsx?$/.test(f) && !/\.test\./.test(f) ? [p] : []; });
    const adds = files(SRC).filter((f) => { const s = readFileSync(f, "utf8"); return /lib\/watchlist"|"\.\/watchlist"/.test(s) && /\b(wl|watch|watchlist)\.add\(|watchMany\(/.test(s); }).map((f) => relative(SRC, f)).sort();
    // the Watchlists page is behind its own plan gate and counts for itself
    const own = ["lib/watchGate.ts", "pages/Watchlist.tsx"];
    expect(adds.length).toBeGreaterThan(7);
    expect(adds.filter((f) => !own.includes(f) && !/lib\/watchGate"/.test(readFileSync(join(SRC, f), "utf8")))).toEqual([]);
  });
});
