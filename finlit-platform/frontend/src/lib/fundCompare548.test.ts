// Task #548: the figures the compare page works out (the design pack's docs/DATA_SPEC.md), each from API-shaped inputs. Nothing here is typed by hand
// on the page: ranks, "Leads on", group leads, differences, return per 1% of swing, yearly cost on ₹1 lakh, zoom rebasing, overlap and the quick take.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { CompareFund, FundFacts } from "./mf";
import type { ScoreItem } from "./mfScore";
import {
  ADVICE_WORDS, GROUPS, ROWS, SLOTS, buildFunds, counted, diffFrom, factNumber, fullWindow, isZoomed, leads, numOf, periodLabel, quickTake, rankIn, reading, rowOf,
  shortName, toSeries, windowed, worth, zoom, type Inputs,
} from "./fundCompare548";

const ret = (v: number | null, why: string | null = null) => ({ value: v, kind: "absolute" as const, from: "2025-12-04", why });
function fund(code: number, name: string, plan: string, r: (number | null)[], vol: [number | null, number | null], dd: number | null, category = "Equity Scheme - Flexi Cap Fund"): CompareFund {
  return {
    code, name, amc: "Some Mutual Fund", category, plan, option: "Growth", optionClass: "Growth", nav: 10, navDate: "2026-12-04", change: null, active: true,
    returns: { "1m": ret(r[0]), "6m": ret(r[1]), "1y": ret(r[2]), "3y": ret(r[3], r[3] == null ? "Less than 3 years of NAV history." : null), "5y": ret(r[4], r[4] == null ? "Less than 5 years of NAV history." : null) },
    risk: { vol1y: { value: vol[0], why: null }, vol3y: { value: vol[1], why: vol[1] == null ? "Less than 3 years of NAV history." : null }, maxDrawdown: { value: dd, why: null, peak: "2020-01-14", trough: "2020-03-23", since: "2015-07-23" } },
    history: { source: "amfi", from: "2015-07-23", note: null },
  };
}
// the live answer of 6 Dec 2026 for ids=135106,122639,108466,121366 (rounded as the API sends it)
const FUNDS = [
  fund(135106, "SBI Nifty 50 ETF", "Unspecified", [7.28, 10.5, -0.32, 8.66, 9.55], [14.84, 13.65], -38.41, "Other Scheme - Other ETFs"),
  fund(122639, "Parag Parikh Flexi Cap Fund", "Direct", [5.6, 7.9, 1.49, 12.3, 12.4], [10.01, 10.03], -31.2),
  fund(108466, "ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund)", "Regular", [6.9, 9.1, -1.48, 13.8, 14.9], [13.1, 12.95], -39.94),
  fund(121366, "ICICI Prudential Nifty 50 ETF", "Unspecified", [7.3, 10.5, -0.3, 8.7, null], [14.85, 13.65], -38.25, "Other Scheme - Other ETFs"),
];
const fact = (v: string, asOf = "2026-11-05") => ({ value: v, asOf, source: "AMFI, TER of mutual fund schemes" });
const FACTS: FundFacts[] = [
  { code: 135106, order: [], facts: { terRegular: fact("0.05% a year"), terDirect: fact("0.00% a year"), aum: fact("₹2,12,777 crore", "2026-09-30"), exitLoad: { unavailable: "Exit load comes from AMFI's scheme details, which has not been read for this scheme yet." } } },
  { code: 122639, order: [], facts: { terRegular: fact("1.29% a year"), terDirect: fact("0.68% a year"), aum: fact("₹1,47,064 crore", "2026-09-30"), exitLoad: { value: "2.00 % within 365 days", asOf: "2026-11-30", source: "AMFI scheme details" } } },
  { code: 108466, order: [], facts: { terRegular: fact("1.48% a year"), terDirect: fact("1.00% a year"), aum: fact("₹79,821 crore", "2026-09-30") } },
  { code: 121366, order: [], facts: { terRegular: fact("0.04% a year"), terDirect: { unavailable: "AMFI's TER file shows no figure for the Direct plan (the scheme may not offer it)." }, aum: fact("₹43,810 crore", "2026-09-30") } },
];
const H = (isin: string, pct: number, name = isin) => ({ name, isin, assetClass: "equity", pct, industry: null });
const port = (hs: ReturnType<typeof H>[]) => ({ asOf: "2026-10-31", source: "fund house", sourceUrl: null, holdings: hs }) as never;
const PORTS = [
  port([H("INE040A01034", 13, "HDFC Bank"), H("INE090A01021", 8.9, "ICICI Bank")]),
  port([H("INE040A01034", 7.49, "HDFC Bank"), H("INE752E01010", 5.63, "Power Grid")]),
  port([H("INE090A01021", 9.37, "ICICI Bank"), H("INE040A01034", 8.1, "HDFC Bank")]),
  { unavailable: "No portfolio is published for this scheme in the sources loaded." } as never,
];
const SCORES: ScoreItem[] = [
  { code: 122639, symbol: null, plan: "Direct", group: "EQ-BROAD", final: 58.900001525878906, label: "Average", status: "RATED", reason: null, pillars: { performance: "Weak", risk: "Strong", cost: "Fair", quality: "Weak" }, pillarScores: { performance: 42.5, risk: 87.6, cost: 63.5, quality: 41 }, rank: 14, rankOf: 36, flags: [], confidence: 1 },
  { code: 135106, symbol: null, plan: "ETF", group: null, final: null, label: null, status: null, reason: null, pillars: null, rank: null, rankOf: null, flags: [], confidence: null, notOffered: true } as ScoreItem,
];
const inputs = (o: Partial<Inputs> = {}): Inputs => ({ funds: FUNDS, spark: null, scores: SCORES, scoresLoading: false, locked: false, facts: FACTS, factsState: ["ok", "ok", "ok", "ok"], portfolios: PORTS, portfolioErrors: [null, null, null, null], ...o });

describe("task #548: the fund model reads only the API's figures and says why a blank is blank", () => {
  const { funds } = buildFunds(inputs());
  it("each fund keeps its slot's colour and shape (by place in the list, never by rank)", () => {
    expect(funds.map((f) => [f.color, f.shape])).toEqual(SLOTS.map((s) => [s.color, s.shape]));
    expect(funds.map((f) => f.short)).toEqual(["SBI Nifty 50 ETF", "Parag Parikh Flexi Cap", "ICICI Prudential Large Cap", "ICICI Prudential Nifty 50 ETF"]);
    expect(funds.map((f) => f.plan)).toEqual(["ETF", "Direct", "Regular", "ETF"]);
  });
  it("short names drop the plan, option, bracketed old names and a trailing “Fund”", () => {
    expect(shortName("Parag Parikh Flexi Cap Fund - Direct Plan - Growth")).toBe("Parag Parikh Flexi Cap");
    expect(shortName("ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund) - Growth")).toBe("ICICI Prudential Large Cap");
    expect(shortName("SBI Nifty 50 ETF")).toBe("SBI Nifty 50 ETF");
  });
  it("facts sent as text are read as numbers; the plan compared uses its own expense ratio", () => {
    expect(factNumber(fact("1.29% a year"))).toBe(1.29);
    expect(factNumber(fact("₹1,47,064 crore"))).toBe(147064);
    expect(factNumber({ unavailable: "x" })).toBeNull();
    expect(funds[1].terOwn.v).toBe(0.68);   // Direct plan → Direct TER
    expect(funds[2].terOwn.v).toBe(1.48);   // Regular plan → Regular TER
    expect(funds[3].terOwn.v).toBe(0.04);   // ETF → the TER AMFI lists
    expect(numOf(rowOf("rs"), funds[1])).toBe(680);   // yearly cost on ₹1 lakh = expense ratio × 1,000
  });
  it("blanks keep the source's reason; an ETF has no score and says why; locked scores are never shown", () => {
    expect(funds[3].terDir.v).toBeNull();
    expect(funds[3].terDir.why).toMatch(/Direct plan/);
    expect(funds[0].exit.why).toMatch(/scheme details/);
    expect(funds[3].ret["5y"].why).toMatch(/5 years/);
    expect(funds[0].score.state).toBe("none");
    expect(funds[0].score.why).toMatch(/exchange-traded/);
    expect(funds[1].score.v).toBeCloseTo(58.9, 1);
    const locked = buildFunds(inputs({ locked: true })).funds;
    expect(locked.every((f) => f.score.state === "locked" && f.score.v == null && f.score.parts.every((p) => p.v == null))).toBe(true);
    expect(quickTake(locked)[4]).toMatchObject({ locked: true, leaders: [] });
  });
  it("return per 1% of swing = 3-year return ÷ 3-year volatility", () => {
    expect(numOf(rowOf("rpr"), funds[1])).toBeCloseTo(12.3 / 10.03, 2);
  });
});

describe("task #548: ranks, leads and differences", () => {
  const { funds } = buildFunds(inputs());
  it("ranks follow each row's direction; ties (as shown) share a rank; the smaller fall ranks first", () => {
    const r1 = rowOf("1y");
    expect(funds.map((f) => rankIn(r1, funds, f))).toEqual([3, 1, 4, 2]);
    expect(funds.map((f) => rankIn(rowOf("vol3y"), funds, f))).toEqual([3, 1, 2, 3]);   // 13.65 and 13.65 tie
    expect(funds.map((f) => rankIn(rowOf("dd"), funds, f))).toEqual([3, 1, 4, 2]);
    expect(rankIn(rowOf("exit"), funds, funds[1])).toBeNull();   // no direction, no rank
  });
  it("“Leads on” counts only rows where every counted fund has a figure", () => {
    const L = leads(funds);
    // score rows (two schemes unscored), 5-year (one missing), Direct TER (one missing), fund size / exit / holdings (no direction) are left out
    const rowsCounted = ROWS.filter((r) => r.dir && funds.every((f) => numOf(r, f) != null)).map((r) => r.k);
    expect(L.n).toBe(rowsCounted.length);
    expect(rowsCounted).not.toContain("5y"); expect(rowsCounted).not.toContain("score"); expect(rowsCounted).not.toContain("terD");
    expect(Object.values(L.c).reduce((a, b) => a + b, 0)).toBeGreaterThanOrEqual(L.n);
    const g = leads(funds, GROUPS[0].rows); expect(g.n).toBe(4);
  });
  it("two or more ticked: ranks count only between them; one ticked: differences from it, green better and orange worse", () => {
    const two = counted(funds, [122639, 108466]);
    expect(two.map((f) => f.code)).toEqual([122639, 108466]);
    expect(rankIn(rowOf("1y"), two, funds[2])).toBe(2);
    expect(counted(funds, [122639])).toHaveLength(4);
    expect(diffFrom(rowOf("1y"), funds[2], funds[1])).toEqual({ d: -2.97, text: "−2.97 pts", tone: "w" });
    expect(diffFrom(rowOf("vol3y"), funds[2], funds[1])).toMatchObject({ text: "+2.92 pts", tone: "w" });
    expect(diffFrom(rowOf("vol3y"), funds[3], funds[0])).toMatchObject({ text: "same", tone: "same" });
    expect(diffFrom(rowOf("rs"), funds[3], funds[1])).toMatchObject({ text: "−₹640", tone: "g" });
  });
  it("the plain reading names the highest and the lowest", () => {
    expect(reading(rowOf("1y"), funds)!.text).toBe("Parag Parikh Flexi Cap has the highest 1-year return (+1.49%); ICICI Prudential Large Cap the lowest (−1.48%).");
    expect(reading(rowOf("dd"), funds)!.text).toMatch(/^Parag Parikh Flexi Cap fell the least \(−31.20%\); ICICI Prudential Large Cap fell the most/);
  });
  it("the quick take picks the leader of each measure among those with a figure, and lists the others", () => {
    const q = quickTake(funds);
    expect(q.map((c) => c.leaders.map((f) => f.code))).toEqual([[122639], [122639], [122639], [121366], [122639]]);
    expect(q[3].text).toBe("₹40 a year on ₹1 lakh");
    expect(q[4].missing.map((m) => m.f.code)).toEqual([135106, 108466, 121366]);
  });
});

describe("task #548: holdings overlap covers the picked funds whose holdings are loaded", () => {
  it("a fund with no holdings is named, never counted as zero; overlap is the largest pair; only-in-this-fund is its own stocks", () => {
    const { funds, overlap } = buildFunds(inputs());
    expect(overlap.known).toEqual([0, 1, 2]);
    expect(funds[3].ov.v).toBeNull(); expect(funds[3].ov.why).toMatch(/Holdings not loaded/);
    // SBI–ICICI Large: HDFC min(13, 8.1) + ICICI min(8.9, 9.37) = 17.0; SBI–PPFAS: 7.49
    expect(funds[0].ov.v).toBeCloseTo(17, 4); expect(funds[0].ov.partner).toBe("ICICI Prudential Large Cap"); expect(funds[0].ov.band).toBe("Low");
    expect(funds[1].uq.v).toBeCloseTo(5.63, 4);
    expect(funds[0].uq.v).toBe(0);
  });
  it("an unpicked fund is left out of the overlap", () => {
    const { funds } = buildFunds(inputs(), [135106, 122639]);
    expect(funds[0].ov.v).toBeCloseTo(7.49, 4);
    expect(funds[0].ov.partner).toBe("Parag Parikh Flexi Cap");
  });
});

describe("task #548: growth of ₹100, zoomed and rebased", () => {
  const s = toSeries({ code: 1, t: ["2025-12-04", "2026-03-04", "2026-06-04", "2026-09-04", "2026-12-04"], v: [100, 90, 99, 108, 110] });
  const full = fullWindow([s])!;
  it("the whole period: ₹100 became the last value", () => {
    expect(worth(s, full)).toBeCloseTo(110, 9);
    expect(isZoomed(full, full)).toBe(false);
    expect(periodLabel("1Y", full, full)).toBe("1 year: 4 Dec 2025 to 4 Dec 2026");
  });
  it("zoomed: the window starts again at ₹100, and the label says so", () => {
    const w = { a: full.a + 90, b: full.b };
    expect(windowed(s, w, true).v[0]).toBe(100);
    expect(worth(s, w)).toBeCloseTo((110 / 90) * 100, 6);
    expect(periodLabel("1Y", full, w)).toMatch(/^Zoomed in: /);
    const z = zoom(full, full, "in");
    expect(z.b - z.a).toBe(Math.round((full.b - full.a) / 2));
    expect(zoom(full, z, "reset")).toEqual(full);
    expect(zoom(full, z, "out")).toEqual(full);
  });
});

describe("task #548: describe, never advise", () => {
  it("no advice word anywhere on the page's code (leads describes past figures)", () => {
    const dir = join(process.cwd(), "src", "mf", "compare548");
    const texts = readdirSync(dir).map((f) => readFileSync(join(dir, f), "utf8")).concat(readFileSync(join(process.cwd(), "src", "lib", "fundCompare548.ts"), "utf8"));
    for (const t of texts) {
      // what a reader can see: string literals, template strings and JSX text (not code names such as e.target or Array.reduce); comments and the word list itself are left out
      const code = t.split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l) && !/ADVICE_WORDS/.test(l)).join("\n");
      const shown = (code.match(/"[^"\n]*"|`[^`]*`|>[^<>{}\n]+</g) ?? []).join("\n");
      expect(shown.length).toBeGreaterThan(200);
      expect(shown.replace(/not a recommendation to buy, sell or switch/g, "")).not.toMatch(ADVICE_WORDS);
    }
  });
});
