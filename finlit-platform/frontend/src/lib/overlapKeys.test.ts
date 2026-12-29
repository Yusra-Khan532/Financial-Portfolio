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
      { code: 1, name: "A", portfolio: P([H("Bharti Airtel Limited", "INE397D01024", 4), H("Infosys Limited", "INE009A01021", 50), H("HDFC Bank Limited", null, 2)]) },
      { code: 2, name: "B", portfolio: P([H("Bharti Airtel Limited (Partly Paid)", "IN9397D01014", 1.5), H("Tata Consultancy Services Limited", "INE467B01029", 40), H("HDFC Bank Limited", null, 1.5)]) },
    ]);
    expect(o.pairs[0].pct).toBeCloseTo(1.5, 6);        // min(4, 1.5) on Bharti Airtel; HDFC Bank has no ISIN in either (under 5% of each), so it is never matched by name
    expect(o.pairs[0].common).toBe(1);
  });
});

describe("My mutual funds: a fund whose holdings are not loaded is left out of the overlap and named", () => {
  it("the overlap tile says it, never \"Low\" with no pair", async () => {
    const { notLoadedLine } = await import("../mf/pack/MfMix");
    expect(notLoadedLine(1)).toBe(" Holdings of 1 fund not loaded yet: left out.");
    expect(notLoadedLine(2)).toBe(" Holdings of 2 funds not loaded yet: left out.");
    expect(notLoadedLine(0)).toBe("");
    expect(notLoadedLine(undefined)).toBe("");
  });
  it("one fund known and one not loaded: \"Not known\", no figure, and the line names the fund left out", async () => {
    const { readingTiles } = await import("../mf/pack/MfMix");
    const R = (word: string, extra: object) => ({ word, ...extra });
    const sp = { count: 2, readings: { together: R("Not known", { independent: 0, of: 0, range: null }), underneath: R("Concentrated", { stocks: 2, inTwoOrMore: 0, inTwoOrMoreShare: 0 }),
      overlap: R("Not known", { top: null, notLoaded: 1 }), theme: R("None", { theme: null, funds: [] }), houses: R("Spread", { top: "House 1", count: 1 }), assets: R("Mostly equity", { equityShare: 1 }) } };
    const t = readingTiles(sp as never).find((x) => x.k === "overlap")!;
    expect(t.word).toBe("Not known");
    expect(t.fig).toBe("–");
    expect(t.line).toBe("Not known. Holdings of 1 fund not loaded yet: left out.");
  });
});

describe("My mutual funds: \"together\" and \"underneath\" with no data read \"Not known\", never a default word", () => {
  const R = (word: string, extra: object) => ({ word, ...extra });
  const sp = { count: 2, size: { Large: 0, Mid: 0, Small: 0, Micro: 0, Other: 0 }, readings: { together: R("Not known", { independent: 1, of: 1, range: null }), underneath: R("Not known", { stocks: 0, inTwoOrMore: 0, inTwoOrMoreShare: 0 }),
    overlap: R("Not known", { top: null, notLoaded: 2 }), theme: R("None", { theme: null, funds: [] }), houses: R("Spread", { top: "House 1", count: 1 }), assets: R("Mostly equity", { equityShare: 1 }) } };
  it("the tiles show \"Not known\" with no figure (one fund alone used to read \"1.0 of 1\")", async () => {
    const { readingTiles } = await import("../mf/pack/MfMix");
    const t = Object.fromEntries(readingTiles(sp as never).map((x) => [x.k, x]));
    expect([t.together.word, t.together.fig]).toEqual(["Not known", "–"]);
    expect([t.underneath.word, t.underneath.fig, t.underneath.line]).toEqual(["Not known", "–", "Not known: no fund's holdings are loaded yet."]);
  });
  it("the key cards and the top tile never say \"Move on their own\" for one fund alone", async () => {
    const { mixCards } = await import("./mfTop");
    const cards = mixCards(sp as never);
    expect(JSON.stringify(cards)).not.toMatch(/Move on their own|1\.0 of 1/);
    expect(cards.find((c) => c.k === "Stocks underneath")).toMatchObject({ v: "–", text: "Not known: no fund's holdings are loaded yet." });
  });
});

describe("My mutual funds: a fund without ISINs, and Asset mix with a split not loaded", () => {
  const R = (word: string, extra: object) => ({ word, ...extra });
  const base = { count: 2, funds: [{ code: 1, short: "A Fund", name: "A Fund", category: "Flexi Cap", amc: "A" }, { code: 118955, short: "HDFC Flexi Cap", name: "HDFC Flexi Cap", category: "Flexi Cap", amc: "HDFC" }],
    coverage: { funds: 2, disclosed: 2, missing: [], noIsin: [118955] }, together: { codes: [1, 118955], C: [[1, 0.9], [0.9, 1]] }, overlap: [] };
  const sp = { ...base, readings: { together: R("Move as one", { independent: 1.1, of: 2, range: [0.9, 0.9] }), underneath: R("Widely spread", { stocks: 60, inTwoOrMore: 0, inTwoOrMoreShare: 0 }),
    overlap: R("Not known", { top: null, notLoaded: 0, noIsin: [118955] }), theme: R("None", { theme: null, funds: [] }), houses: R("Spread", { top: "A", count: 1 }),
    assets: R("Not known", { equityShare: null, notLoaded: 2 }) } };
  it("the tiles say why, never a 0% or a default share", async () => {
    const { readingTiles } = await import("../mf/pack/MfMix");
    const t = Object.fromEntries(readingTiles(sp as never).map((x) => [x.k, x]));
    expect([t.overlap.word, t.overlap.fig, t.overlap.line]).toEqual(["Not known", "–", "Not known. 1 fund has more than 5% of its shares without an ISIN in the file, so FinLit can't match them yet: left out."]);
    expect([t.assets.word, t.assets.fig, t.assets.line]).toEqual(["Not known", "–", "Not known. 2 funds' splits are not loaded yet: left out."]);
  });
  it("the pair read names the fund without ISINs instead of saying none are shared", async () => {
    const { pairText } = await import("../mf/pack/MfMix");
    expect(pairText(sp as never, 1, 118955)).toContain("Its holdings list has no ISINs, so FinLit can't match them yet. Shared stocks are not known.");
  });
});

type WCase = { why: string; holdings: Case["h"][]; share: number; leftOut: boolean };
const W = JSON.parse(readFileSync(join(process.cwd(), "..", "backend", "tests", "fixtures", "overlap_keys.json"), "utf8")) as { fund: number; noIsinMax: number; weights: WCase[] };

describe("the no-ISIN weight rule (compare page side), shared with My mutual funds", () => {
  for (const c of W.weights) it(c.why, async () => {
    const { NO_ISIN_MAX, noIsinShare } = await import("./fundOverlap");
    expect(NO_ISIN_MAX).toBe(W.noIsinMax);
    expect(noIsinShare(c.holdings, W.fund)).toBeCloseTo(c.share, 9);
    const H = (h: Case["h"]): Holding => ({ ...h, industry: null, qty: null, valueLakh: null, stockSymbol: null, prevPct: null, change: null } as Holding);
    const P = (holdings: Holding[]) => ({ asOf: "2026-11-30", previousAsOf: null, source: "s", sourceUrl: null, holdings, exited: [],
      summary: { count: holdings.length, top10Pct: null, assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] } });
    const o = computeOverlap([{ code: W.fund, name: "X", portfolio: P(c.holdings.map(H)) },
      { code: 2, name: "Y", portfolio: P([H({ name: "HDFC Bank Limited", isin: "INE040A01034", assetClass: "equity", pct: 30 }), H({ name: "Alphabet Inc A", isin: "US02079K3059", assetClass: "equity", pct: 10 })]) }]);
    const x = o.funds.find((f) => f.code === W.fund)!;
    expect(x.state === "missing").toBe(c.leftOut);
    if (c.leftOut) expect(x.why).toBe(`${Math.round(c.share * 100)}% of its shares have no ISIN in the file, so FinLit can't match them yet.`);
    else expect(o.pairs).toHaveLength(1);
  });
});
