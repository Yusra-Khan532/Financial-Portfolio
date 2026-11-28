// Task #449 (Sector Rotation, developer file 43): the rules of the simpler page, on the live answer of Fri 20 Nov 2026 (lib/__fixtures__ copy) and small cases.
import { describe, expect, it } from "vitest";
import type { RotationMap, RotationRow } from "./rotation";
import type { GroupRow } from "./sectors";
import { INK_DARK, INK_LIGHT, aboutWeeks, andList, changedLead, contrast, inkFor, forYou, forYouSentence, newSteps, nextSentence, onPulse, sectorsFact, sharesOf, stepsFor, techBand, tileDelta, timeInBox, typicalStay } from "./rotation449";

const row = (p: Partial<RotationRow>): RotationRow => ({
  name: "X", slug: "x", kind: "sector", sector: null, industries: [], corner: "ahead_gaining", corner_name: "", corner_since: "", weeks_in_corner: 2, previous_corner: null, previous_corner_name: null,
  strength_pts: 1, change_pts: 1, vs_average: {}, breadth_above_50: null, breadth: null, breadth_name: null, sector_state: null, sector_state_code: null, rank: 1, ranked: 19,
  rank_change_1w: 0, rank_change_4w: 0, rank_best_26w: 1, rank_worst_26w: 1, tail: [], rank_history: [], summary: "", stocks_counted: 20, ...p,
});
const map = (rows: RotationRow[], moved: RotationMap["moved_this_week"] = [], what_next?: unknown): RotationMap =>
  ({ date: "2026-11-20", week_closed: true, groups: rows.length, benchmark: "", average_industry: { return_1m: 0, return_6m: 0 }, market: null, counts: {}, corner_meanings: {}, rows, moved_this_week: moved,
    climbers_4w: [], fallers_4w: [], rank_weeks: [], disclaimer: "", ...(what_next ? { what_next } : {}) }) as RotationMap;

describe("task #449: words and numbers (05)", () => {
  it("never writes '19 sectors': 22 NSE sectors, 3 too small to rank, from the feed", () => {
    expect(sectorsFact(19, 3)).toBe("22 NSE sectors, 3 too small to rank");
  });
  it("tiles say more / fewer / same as last week", () => {
    expect(tileDelta(2)).toBe("2 more than last week");
    expect(tileDelta(-4)).toBe("4 fewer than last week");
    expect(tileDelta(0)).toBe("same as last week");
  });
  it("a typical stay is whole weeks, at least 1, with no ~ or wks", () => {
    expect(aboutWeeks(3.5)).toBe("about 4 weeks");
    expect(aboutWeeks(0.4)).toBe("about 1 week");
    expect(aboutWeeks(null)).toBeNull();
  });
  it("joins places with 'and'", () => {
    expect(andList(["A"])).toBe("A");
    expect(andList(["A", "B"])).toBe("A and B");
    expect(andList(["A", "B", "C"])).toBe("A, B and C");
  });
});

describe("task #449: time in a box (02 §2, 06)", () => {
  it("'3 weeks in this box; usually about 4 weeks'; the gold dot at twice the usual and 4+ weeks", () => {
    expect(timeInBox(row({ weeks_in_corner: 3 }), 4)).toEqual({ text: "3 weeks in this box; usually about 4 weeks", long: false });
    expect(timeInBox(row({ weeks_in_corner: 8 }), 4).long).toBe(true);
    expect(timeInBox(row({ weeks_in_corner: 3 }), 1).long).toBe(false);
  });
  it("a run over the whole history reads 'N+ weeks'", () => {
    const hist = Array.from({ length: 26 }, (_, i) => ({ date: String(i), rank: 1, corner: "ahead_gaining" as const }));
    expect(timeInBox(row({ weeks_in_corner: 26, rank_history: hist }), 4).text).toBe("25+ weeks in this box; usually about 4 weeks");
  });
  it("'usually' is what_next's typical stay in whole weeks", () => {
    const m = map([], [], { cards: [{ box: "ahead_gaining", typical_weeks: 5.5 }, { box: "behind_gaining", typical_weeks: 3 }] });
    expect(typicalStay(m)).toEqual({ ahead_gaining: 6, behind_gaining: 3 });
  });
});

describe("task #449: On Sector Pulse in plain words (05 §6)", () => {
  const g = (state_code: string, above_9 = 0) => ({ state_code, breadth: { above_9 } }) as unknown as GroupRow;
  it("a move down with Sector Pulse sold off: Pulse also weak", () => {
    expect(onPulse("ahead_gaining", "behind_slipping", g("washout"))).toEqual({ chip: "Pulse also weak", tone: "bad", line: "most of its stocks are not rising" });
  });
  it("a move up: also strong, turning up, still weak, unclear", () => {
    expect(onPulse("behind_slipping", "behind_gaining", g("confirmed"))?.chip).toBe("Pulse also strong");
    expect(onPulse("behind_slipping", "behind_gaining", g("washout", 90))?.chip).toBe("Pulse turning up");
    expect(onPulse("behind_slipping", "behind_gaining", g("washout"))?.line).toBe("its stocks are still sold off");
    expect(onPulse("behind_slipping", "behind_gaining", g("fading"))?.line).toBe("its stocks are losing steam");
    expect(onPulse("behind_slipping", "behind_gaining", g("neutral"))?.chip).toBe("Pulse unclear");
  });
  it("a move down while its stocks bounced: Pulse stronger", () => {
    expect(onPulse("ahead_gaining", "ahead_slowing", g("thrust_c"))).toEqual({ chip: "Pulse stronger", tone: "watch", line: "its stocks just bounced" });
  });
});

describe("task #449: the leads and sentences (05 §7)", () => {
  const rows = [row({ slug: "a", name: "A", corner: "behind_slipping" }), row({ slug: "b", name: "B", corner: "ahead_slowing" }), row({ slug: "c", name: "C", corner: "behind_slipping" }), row({ slug: "d", name: "D", corner: "ahead_slowing" }), row({ slug: "e", name: "E" })];
  const moved = [{ name: "A", slug: "a", from: "Ahead and gaining", to: "Behind and slipping" }, { name: "B", slug: "b", from: "Ahead and gaining", to: "Ahead but slowing" },
    { name: "C", slug: "c", from: "Ahead and gaining", to: "Behind and slipping" }, { name: "D", slug: "d", from: "Ahead and gaining", to: "Ahead but slowing" }];
  it("Changed box lead: '4 sectors changed box this week, 3 of them yours. 2 moved to … and 2 to …'", () => {
    const l = changedLead(map(rows, moved), new Set(["a", "b", "c"]), true)!;
    expect(l.lead).toBe("4 sectors changed box this week, 3 of them yours.");
    expect(l.rest).toMatch(/^2 moved to (Behind and slipping|Ahead but slowing) and 2 to (Behind and slipping|Ahead but slowing)\.$/);
    expect(changedLead(map(rows, moved.slice(0, 1)), new Set(["a"]), false)).toEqual({ lead: "1 group changed box this week, and it is yours.", rest: "It moved to Behind and slipping." });
    expect(changedLead(map(rows, []), new Set(), true)).toBeNull();
  });
  it("For you this week: changed and stayed, the share ahead now and a week ago", () => {
    const f = forYou(map(rows, moved), new Set(["a", "b", "e"]), new Map([["a", 50], ["b", 30], ["e", 20]]));
    expect(forYouSentence(f, true)).toEqual({ lead: "2 of your 3 sectors changed box this week.", rest: "1 stayed where it was." });
    expect(f.aheadNow).toBe(50);           // b (Ahead but slowing) + e (Ahead and gaining)
    expect(f.aheadWeekAgo).toBe(100);      // a and b were Ahead and gaining a week ago
    expect(forYouSentence(forYou(map(rows, []), new Set(["e"]), new Map()), true).lead).toBe("None of your 1 sector changed box this week.");
  });
  it("What happened next: the sentence with 'once', whole weeks and 'and'", () => {
    const s = nextSentence({ box: "behind_slipping", box_name: "Behind and slipping", entered: 9, ended: 8, typical_weeks: 3.6, now: 6,
      next: [{ box: "behind_gaining", box_name: "Behind but gaining", n: 7 }, { box: "ahead_gaining", box_name: "Ahead and gaining", n: 1 }] }, true);
    expect(s.box + s.text).toBe("Behind and slipping: a sector moved into it **9** times over this period. It usually stayed **about 4 weeks**. Of the 8 that left, it went to **Behind but gaining** 7 times and Ahead and gaining once.");
    expect(nextSentence({ box: "ahead_gaining", box_name: "Ahead and gaining", entered: 1, ended: 0, typical_weeks: null, now: 1, next: [] }, false).text).toContain("a group moved into it **1** time");
  });
  it("percentages add up to 100 (largest remainder)", () => {
    const p = sharesOf([1, 1, 1]);
    expect(p.reduce((a, b) => a + b, 0)).toBeCloseTo(100, 5);
    expect(sharesOf([0, 0])).toEqual([0, 0]);
  });
});

describe("task #449: technical chips (04 §3)", () => {
  it("bands, marks and signed whole scores with the minus sign", () => {
    expect(techBand(71)).toEqual({ mark: "▲▲", word: "Strong uptrend", tone: "up2", score: "+71" });
    expect(techBand(39)?.word).toBe("Uptrend");
    expect(techBand(-19)).toEqual({ mark: "◆", word: "Sideways", tone: "flat", score: "−19" });
    expect(techBand(-32)?.mark).toBe("▼");
    expect(techBand(-63)?.word).toBe("Strong downtrend");
    expect(techBand(null)).toBeNull();
  });
  it("a decimal only when rounding would cross a band edge", () => {
    expect(techBand(19.6)?.score).toBe("+19.6");
    expect(techBand(49.7)?.score).toBe("+49.7");
  });
});

describe("task #449: heat-map cells keep 4.5:1 (07 B4)", () => {
  it("white where white passes, else the dark ink, else a darker cell; every rank of a 37-row teal scale passes", () => {
    expect(inkFor([14, 100, 113]).ink).toBe("light");
    expect(inkFor([232, 238, 236]).ink).toBe("dark");
    const mid = inkFor([120, 150, 150]);
    expect(Math.max(contrast(mid.bg, INK_LIGHT), contrast(mid.bg, INK_DARK))).toBeGreaterThanOrEqual(4.5);
    for (let t = 0; t <= 1; t += 1 / 36) {
      const c = [14, 100, 113].map((v, i) => Math.round(v + ([232, 238, 236][i] - v) * Math.min(1, t * 1.15)));
      const k = inkFor(c);
      expect(contrast(k.bg, k.ink === "light" ? INK_LIGHT : INK_DARK)).toBeGreaterThanOrEqual(4.5);
    }
  });
});

describe("task #449: steps (01 §1)", () => {
  it("the Rotation steps, with no 'Your …' step without shares", () => {
    expect(stepsFor(true, true).map((s) => s.label)).toEqual(["Today", "Your sectors", "All sectors", "What changed", "Ranking checks", "Inside a sector"]);
    expect(stepsFor(false, true).map((s) => s.label)).toEqual(["Today", "Your groups", "All groups", "What changed", "Ranking checks", "Inside an industry"]);
    expect(stepsFor(true, false).map((s) => s.id)).not.toContain("yours");
  });
  it("new dots: Today always; All and What changed when any group moved; Yours when one of the member's did", () => {
    const m = map([row({ slug: "a" })], [{ name: "A", slug: "a", from: "Ahead and gaining", to: "Ahead but slowing" }]);
    expect([...newSteps(m, new Set(["a"]))].sort()).toEqual(["all", "chg", "today", "yours"]);
    expect([...newSteps(map([], []), new Set())]).toEqual(["today"]);
  });
});
