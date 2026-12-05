// Task #492: the pure readings behind the redesigned /funds/compare?ids= page. Each test builds its own data (shaped like the live /api/mf/compare,
// /api/mf/scores answers of 3 Dec 2026), so no other file's data or order matters.
import { describe, expect, it } from "vitest";
import type { CompareFund } from "./mf";
import type { ScoreItem } from "./mfScore";
import { ADVICE_WORDS, extreme, othersOf, overview, pctSigned, rebasedEnd, scoreWhy } from "./fundCompare492";

const r = (value: number | null, why: string | null = null, from: string | null = "2025-12-02") => ({ value, kind: "absolute" as const, from, why });
const fund = (code: number, name: string, o: { y1?: number | null; y1why?: string | null; vol3y?: number | null; dd?: number | null; option?: string } = {}): CompareFund => ({
  code, name, amc: "X Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", option: o.option ?? "Growth", optionClass: o.option && o.option !== "Growth" ? "IDCW" : "Growth",
  nav: 96.5, navDate: "2026-12-02", change: { abs: -0.9, pct: -0.96, since: "2026-12-01" }, active: true,
  returns: { "1m": r(1), "6m": r(2), "1y": r(o.y1 === undefined ? 1.85 : o.y1, o.y1why ?? null), "3y": r(12.8), "5y": r(12.53) },
  risk: { vol1y: { value: 10, why: null }, vol3y: { value: o.vol3y === undefined ? 10.05 : o.vol3y, why: o.vol3y === null ? "Less than 3 years of NAV history." : null },
    maxDrawdown: { value: o.dd === undefined ? -31.2 : o.dd, why: o.dd === null ? "Not enough NAV history." : null, peak: "2020-02-13", trough: "2020-03-24", since: "2013-05-28" } },
  retDate: "2026-12-02", history: { source: "amfi", from: "2013-05-28", note: null },
} as unknown as CompareFund);
const score = (code: number, final: number | null, o: Partial<ScoreItem> & { notOffered?: boolean } = {}): ScoreItem => ({
  code, symbol: null, plan: "Direct", group: "EQ-BROAD", final, label: final == null ? null : "Average", status: final == null ? null : "RATED", reason: null,
  pillars: null, rank: null, rankOf: null, flags: [], confidence: 1, ...o } as ScoreItem);

describe("the overview tiles pick from figures already on the page", () => {
  const F = [fund(135106, "SBI Nifty 50 ETF", { y1: -0.34, vol3y: 11.9, dd: -38.2 }), fund(122639, "Parag Parikh Flexi Cap Fund", { y1: 1.85, vol3y: 10.05, dd: -31.2 }),
    fund(108466, "ICICI Prudential Large Cap Fund", { y1: -1.39, vol3y: 11.2, dd: -35.4 })];
  const names = F.map((f) => f.name);

  it("highest 1-year return, lowest 3-year volatility, smallest largest fall, highest score: the figure and the scheme that has it", () => {
    const o = overview(F, names, [score(122639, 59.1), score(135106, null, { notOffered: true }), score(108466, 61.4)], false, "2026-12-04");
    expect(o.map((x) => x.key)).toEqual(["ret1y", "vol3y", "fall", "score"]);
    expect(o.map((x) => [x.title, x.text, x.funds.map((f) => f.name)])).toEqual([
      ["Highest 1-year return", "+1.85%", ["Parag Parikh Flexi Cap Fund"]],
      ["Lowest volatility (3 years)", "10.05%", ["Parag Parikh Flexi Cap Fund"]],
      ["Smallest largest fall", "−31.20%", ["Parag Parikh Flexi Cap Fund"]],
      ["Highest Mutual Fund Score", "61.4 / 100", ["ICICI Prudential Large Cap Fund"]],
    ]);
    expect(o[0].note).toBe("Total change in NAV over one year, NAV of 2 Dec 2025 to 2 Dec 2026.");
    expect(o[2].note).toBe("Its deepest peak-to-low NAV drop, 13 Feb 2020 to 24 Mar 2020 (history since 28 May 2013).");
    expect(o[3].missing.map((m) => [m.name, m.why])).toEqual([["SBI Nifty 50 ETF", "The score is not given for exchange-traded funds."]]);
    expect(o[3].note).toContain("scored 4 Dec 2026");
  });

  it("a scheme without the figure is not counted and its reason is kept; with none, the tile has no value", () => {
    const g = [fund(1, "A", { y1: null, y1why: "Less than 1 year of NAV history." }), fund(2, "B", { y1: 4.2 }), fund(3, "C IDCW", { y1: null, option: "IDCW" })];
    const t = overview(g, ["A", "B", "C IDCW"], [], false)[0];
    expect(t.funds.map((f) => f.name)).toEqual(["B"]);
    expect(t.missing.map((m) => [m.name, m.why])).toEqual([["A", "Less than 1 year of NAV history."], ["C IDCW", "Returns are worked out for Growth options only."]]);
    const none = overview([fund(1, "A", { vol3y: null }), fund(2, "B", { vol3y: null })], ["A", "B"], [], false)[1];
    expect(none.value).toBeNull();
    expect(none.funds).toEqual([]);
    expect(none.missing.map((m) => m.why)).toEqual(["Less than 3 years of NAV history.", "Less than 3 years of NAV history."]);
  });

  it("schemes level to 2 decimals are all named (no single pick); a third decimal does not split them", () => {
    const t = extreme([{ code: 1, name: "A", idx: 0, v: 10.051 }, { code: 2, name: "B", idx: 1, v: 10.049 }, { code: 3, name: "C", idx: 2, v: 11 }], "min");
    expect(t.funds.map((f) => f.name)).toEqual(["A", "B"]);
  });

  it("below Gold the score tile is locked and shows no value; before the scores answer each scheme says it is loading", () => {
    const locked = overview(F, names, null, true)[3];
    expect(locked).toMatchObject({ locked: true, value: null, funds: [], note: "The Mutual Fund Score is part of the Gold plan." });
    const waiting = overview(F, names, null, false)[3];
    expect(waiting.value).toBeNull();
    expect(waiting.missing.map((m) => m.why)).toEqual(["Loading the scores.", "Loading the scores.", "Loading the scores."]);
  });

  it("a real score of 0 counts as a score, never as missing", () => {
    const t = overview(F.slice(0, 2), names.slice(0, 2), [score(135106, 0), score(122639, null)], false)[3];
    expect(t.value).toBe(0);
    expect(t.text).toBe("0.0 / 100");
    expect(t.missing.map((m) => m.name)).toEqual(["Parag Parikh Flexi Cap Fund"]);
  });

  it("no tile title, figure or note uses advice or winner words", () => {
    const all = overview(F, names, [score(122639, 59.1)], false, "2026-12-04").concat(overview(F, names, null, true));
    for (const t of all) expect(`${t.title} ${t.text} ${t.note} ${t.missing.map((m) => m.why).join(" ")}`).not.toMatch(ADVICE_WORDS);
    expect("These are highlights of past data, not recommendations.").not.toMatch(ADVICE_WORDS);
    for (const bad of ["Best fund", "the winner", "Buy now", "You should switch", "a top pick"]) expect(bad).toMatch(ADVICE_WORDS);
  });
});

describe("task #518: the other compared schemes in each tile", () => {
  const W = (code: number, idx: number, v: number | null) => ({ code, name: "S" + code, idx, v });
  it("puts the ones the tile names first aside and lists the rest in the tile's order, the figures as the tile writes them", () => {
    const rows = [W(1, 0, 3), W(2, 1, null), W(3, 2, 7.5), W(4, 3, -2)];
    expect(othersOf(rows, [{ code: 3, name: "S3", idx: 2 }], "max", pctSigned)).toEqual([{ code: 1, name: "S1", idx: 0, text: "+3.00%" }, { code: 4, name: "S4", idx: 3, text: "−2.00%" }]);
    expect(othersOf(rows, [{ code: 4, name: "S4", idx: 3 }], "min", (v) => v.toFixed(1)).map((o) => o.text)).toEqual(["3.0", "7.5"]);
    expect(othersOf([W(1, 0, 5), W(2, 1, 5), W(3, 2, 9)], [{ code: 3, name: "S3", idx: 2 }], "max", String).map((o) => o.code)).toEqual([1, 2]);   // equal: page order
  });
  it("fills every tile from the same schemes: 2, 3 and 4 compared, tied leaders never listed twice, locked lists every scheme without a figure", () => {
    const F4 = [fund(1, "A", { y1: 1, vol3y: 10, dd: -30 }), fund(2, "B", { y1: 2, vol3y: 12, dd: -20 }), fund(3, "C", { y1: 2, vol3y: 11, dd: -25 }), fund(4, "D", { y1: -1, vol3y: null, dd: -40 })];
    for (const n of [2, 3, 4]) {
      const o = overview(F4.slice(0, n), F4.slice(0, n).map((f) => f.name), [score(1, 50), score(2, 60)], false);
      for (const t of o) {
        const named = new Set(t.funds.map((f) => f.code)), listed = t.others.map((x) => x.code), lacking = t.missing.map((m) => m.code);
        expect(listed.some((c) => named.has(c))).toBe(false);
        expect([...named, ...listed, ...lacking].sort()).toEqual(F4.slice(0, n).map((f) => f.code).sort());   // every scheme once: named, listed or "not counted"
      }
    }
    const o = overview(F4, F4.map((f) => f.name), [score(1, 50), score(2, 60)], false);
    expect(o[0].funds.map((f) => f.code)).toEqual([2, 3]); expect(o[0].others.map((x) => [x.code, x.text])).toEqual([[1, "+1.00%"], [4, "−1.00%"]]);
    expect(o[1].others.map((x) => x.text)).toEqual(["11.00%", "12.00%"]);
    expect(o[2].others.map((x) => x.text)).toEqual(["−25.00%", "−30.00%", "−40.00%"]);
    expect(o[3].others.map((x) => x.text)).toEqual(["50.0"]);
    const locked = overview(F4, F4.map((f) => f.name), null, true)[3];
    expect(locked.others.map((x) => [x.name, x.text])).toEqual([["A", null], ["B", null], ["C", null], ["D", null]]);
  });
});

describe("score words", () => {
  it("why a scheme has no score: an ETF, a stated reason, not scored, nothing stored", () => {
    expect(scoreWhy(score(1, null, { notOffered: true }))).toBe("The score is not given for exchange-traded funds.");
    expect(scoreWhy(score(1, null, { reason: "Fewer than 3 years of NAV history." }))).toBe("Fewer than 3 years of NAV history.");
    expect(scoreWhy(score(1, null, { status: "NOT SCORED" }))).toBe("Not scored: too little data against funds of the same category and plan.");
    expect(scoreWhy(undefined)).toBe("No score is stored for this scheme.");
  });
  it("signed percent and the end of a rebased line", () => {
    expect(pctSigned(1.85)).toBe("+1.85%");
    expect(pctSigned(-0.34)).toBe("−0.34%");
    expect(pctSigned(0)).toBe("0.00%");
    expect(rebasedEnd([100, 100.18, 101.8])).toEqual({ end: 101.8, pct: 101.8 - 100 });
    expect(rebasedEnd([])).toBeNull();
  });
});
