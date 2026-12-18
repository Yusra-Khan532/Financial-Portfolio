// Task #752: the News & filings pack's logic over the one list of facets (desk.ts), the rules the server shares with the page (model.ts and
// finlit/filings_desk.py on the same cases), and the pack's stylesheet taken over as it is (scripts/port-news-pack-css.mjs --check).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import cases from "./levelCases752.json";
import { F0, busy, dayInfo, impactOf, nOf, okF, preOn, pulse, rowsOf, storyIds, type DeskData, type F } from "./desk";
import { levelOf, origOf, toneOf } from "./model";

/** finlit/sentiment.py sentiment_json: what the feed sends for a stored score and state. */
const sentimentJson = (score: number | null, state: string | null) =>
  state === "routine" ? { score: null, band: "routine" } : score === null || state === "empty" ? null : { score: Math.round(score * 100) / 100, band: "x" };

describe("the page and the server give every filing the same headline, tone, level and impact", () => {
  it.each(cases.cases.map((c, i) => [i, c.from, c] as const))("case %i (%s)", (_i, _f, c) => {
    const orig = origOf({ title: c.title, category: c.category });
    const tone = toneOf(sentimentJson(c.score, c.state) as never);
    const lv = levelOf((c.category || "").trim(), orig, tone, c.state === "routine");
    expect({ orig, tone, lv, imp: impactOf({ lv, tp: c.topic }) }).toEqual(c.want);
  });
});

describe("the pack's stylesheet, as it is", () => {
  it("news-filings-752.css is what the generator makes from the pack's extracted/styles.css", async () => {
    // @ts-expect-error a plain .mjs script with no types
    const { build } = await import("../../scripts/port-news-pack-css.mjs");
    expect(readFileSync(resolve(__dirname, "news-filings-752.css"), "utf8")).toBe(build());
  });
});

// ------------------------------------------------------------------------------------------------ desk.ts
const DATA: DeskData = {
  v: 1, from: "2026-12-12", to: "2026-12-18", range: 7, n: 6, topics: ["results", "orders", "people", "deals", "capital", "rating", "legal", "meetings", "business", "compliance", "other", "documents"],
  syms: ["AAA", "BBB", "CCC"], cos: ["Aaa Limited", "Bbb Ltd", "Ccc"], cats: ["Results", "Bagging/Receiving of orders/contracts", "ESOP/ESOS/ESPS", "General Updates"],
  id: [6, 5, 4, 3, 2, 1], d: [0, 0, 1, 2, 2, 6], tp: [0, 1, 4, 10, 8, 2], lv: [0, 0, 2, 1, 1, 1], tn: [2, 3, 0, 1, 0, 2], s: [0, 1, 0, 2, -1, 1], res: [1, 0, 0, 0, 0, 0], c: [0, 1, 2, 3, 3, 3],
};
const ALL = rowsOf(DATA);
const C = { watch: new Set(["AAA"]), saved: new Set([3]) };

describe("the facets as the pack's filings", () => {
  it("each column read back: topic, group, level, tone, impact, company, category", () => {
    expect(ALL.map((f) => [f.id, f.d, f.tp, f.lv, f.tone, f.imp, f.sym, f.cat])).toEqual([
      [6, 0, "results", "key", "neu", "hi", "AAA", "Results"], [5, 0, "orders", "key", "pos", "hi", "BBB", "Bagging/Receiving of orders/contracts"],
      [4, 1, "capital", "rtn", "", "lo", "AAA", "ESOP/ESOS/ESPS"], [3, 2, "other", "std", "neg", "lo", "CCC", "General Updates"],
      [2, 2, "business", "std", "", "lo", null, "General Updates"], [1, 6, "people", "std", "neu", "lo", "BBB", "General Updates"]]);
    expect(ALL.map((f) => f.co)).toEqual(["Aaa", "Bbb", "Aaa", "Ccc", "", "Bbb"]);   // company names as the site writes them (lib/feed shortName)
  });

  it("okF: routine hidden at the start; every filter of the pack", () => {
    const ids = (s: Partial<F>) => ALL.filter((f) => okF({ ...F0, ...s }, f, C)).map((f) => f.id);
    expect(ids({})).toEqual([6, 5, 3, 2, 1]);
    expect(ids({ hideRtn: false })).toEqual([6, 5, 4, 3, 2, 1]);
    expect(ids({ imp: "hi" })).toEqual([6, 5]);
    expect(ids({ tone: "none" })).toEqual([2]);
    expect(ids({ tone: "neg" })).toEqual([3]);
    expect(ids({ grp: "res" })).toEqual([6]);
    expect(ids({ day: 2 })).toEqual([3, 2]);
    expect(ids({ keyOnly: true })).toEqual([6, 5]);
    expect(ids({ mine: true, hideRtn: false })).toEqual([6, 4]);
    expect(ids({ coF: "BBB" })).toEqual([5, 1]);
    expect(ids({ savedOnly: true })).toEqual([3]);
  });

  it("nOf: a chip's count is what it would show with the other filters kept", () => {
    const s: F = { ...F0, imp: "hi" };
    expect(nOf(ALL, s, { tone: "pos" }, C)).toBe(1);
    expect(nOf(ALL, s, { imp: "all" }, C)).toBe(5);
    expect(nOf(ALL, s, { imp: "lo" }, C)).toBe(3);
  });

  it("a quick view is on only when the filters are exactly its own", () => {
    expect(preOn(F0, {})).toBe(true);
    expect(preOn({ ...F0, imp: "hi" }, { imp: "hi" })).toBe(true);
    expect(preOn({ ...F0, imp: "hi", tone: "neg" }, { imp: "hi" })).toBe(false);
  });

  it("the pack's impact rule", () => {
    expect(impactOf({ lv: "key", tp: "other" })).toBe("hi");
    expect(impactOf({ lv: "rtn", tp: "results" })).toBe("lo");
    expect(impactOf({ lv: "std", tp: "legal" })).toBe("md");
    expect(impactOf({ lv: "std", tp: "people" })).toBe("lo");
  });
});

describe("the days, the Filing pulse, the catch-up and the suggestions", () => {
  it("days counted back from the newest, named as the pack does", () => {
    expect(dayInfo("2026-12-18", 0)).toEqual({ d: 0, iso: "2026-12-18", wd: "Fri", dm: "18 Dec", tag: "Today" });
    expect(dayInfo("2026-12-18", 1).tag).toBe("Yesterday");
    expect(dayInfo("2026-12-01", 1).iso).toBe("2026-11-30");
  });

  it("the pulse: six groups by the latest seven days, oldest on the left, every filing counted", () => {
    const p = pulse(ALL, "2026-12-18");
    expect(p.days.map((x) => x.iso)).toEqual(["2026-12-12", "2026-12-13", "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]);
    expect(p.dayN).toEqual([1, 0, 0, 0, 2, 1, 2]);
    expect(p.week).toEqual([1, 2, 1, 1, 0, 1]);
    expect(p.mx).toBe(1);
  });

  it("catch me up: the newest filings worth a look, one per company; busy companies not in My names", () => {
    expect(storyIds(ALL)).toEqual([6, 5]);
    expect(busy(ALL, new Set(["AAA"]))).toEqual([{ sym: "BBB", co: "Bbb" }]);   // the site's short name: no "Ltd" or "Limited"
  });
});
