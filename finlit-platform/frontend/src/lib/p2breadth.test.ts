// Phase 2 pack 01 (task #632): Market breadth's words and figures (qa.md: every template branch, the month-ago session, weekly bars and the short week, month labels).
import { describe, expect, it } from "vitest";
import { above, avgTake, bandLine, ends, hlTake, monthTicks, netSeries, netTake, pc, pts, risingOfHundred, signed, simpleWords, weeks, type Breadth, type BreadthDay } from "./p2breadth";

const day = (d: string, o: Partial<BreadthDay> = {}): BreadthDay => ({ d, n: 1000, a20: 500, a50: 500, a200: 500, n200: 1000, rose: 500, fell: 400, hi52: 10, lo52: 5, ...o });
const mk = (days: BreadthDay[], month_ago: string | null): Breadth => ({ as_of: days[days.length - 1].d, counted: 1008, board_date: days[days.length - 1].d, traded: days[days.length - 1].n, days, month_ago, sizes: [], unsized: 0 });
/** Weekdays from `from` for `n` sessions. */
export function sessions(from: string, n: number): string[] {
  const out: string[] = [];
  const t = new Date(from + "T00:00:00Z");
  while (out.length < n) { const w = t.getUTCDay(); if (w !== 0 && w !== 6) out.push(t.toISOString().slice(0, 10)); t.setUTCDate(t.getUTCDate() + 1); }
  return out;
}
const BANNED = /\b(bullish|bearish|overbought|oversold|healthy market|buy|sell|hold|setup|entry|breakout)\b/i;

describe("figures", () => {
  it("shares: a20 and a50 over the day's traded stocks, a200 over the stocks with 200 sessions; points with a true minus", () => {
    const r = day("2026-12-07", { n: 1206, a20: 579, a50: 532, a200: 500, n200: 1171 });
    expect(above(r, 0)!.toFixed(1)).toBe("48.0");
    expect(above(r, 1)!.toFixed(1)).toBe("44.1");
    expect(above(r, 2)!.toFixed(1)).toBe("42.7");
    expect(pts(-6.94)).toBe("−6.9 pts");
    expect(pts(5.7)).toBe("+5.7 pts");
    expect(signed(-1250)).toBe("−1,250");
    expect(pc(1, 0)).toBe("—");
  });
  it("a month ago is the last session on or before the date the server chose", () => {
    const b = mk([day("2026-11-05", { a20: 600 }), day("2026-11-06", { a20: 549 }), day("2026-11-09"), day("2026-12-07", { a20: 480 })], "2026-11-07");
    expect(ends(b).month!.d).toBe("2026-11-06");
    expect(bandLine(b)).toEqual({ rising: "48.0%", change: "6.9 pts fewer than a month ago", above200: "50.0%" });
    expect(risingOfHundred(b)).toBe(48);
    const up = mk([day("2026-11-06", { a20: 400 }), day("2026-12-07", { a20: 480 })], "2026-11-06");
    expect(bandLine(up).change).toBe("8.0 pts more than a month ago");
    expect(bandLine(mk([day("2026-12-07")], null)).change).toBe("");
  });
});

describe("In simple words: every branch, built from the figures", () => {
  const two = (a: Partial<BreadthDay>, b: Partial<BreadthDay>) => mk([day("2026-11-06", a), day("2026-12-07", b)], "2026-11-06");
  it("fewer than half, down from a month ago, Nifty above; even; highs more", () => {
    const s = simpleWords(two({ a20: 549 }, { a20: 480, a200: 427, rose: 500, fell: 495, hi52: 58, lo52: 11 }), 7.0);
    expect(s).toBe("Fewer than half of the counted stocks are rising (48.0%, down from 54.9% a month ago), and 42.7% are above their 200-day average, while the Nifty 50 is 7.0% above its own. Rises and falls were even on 7 Dec; new 52-week highs outnumbered new lows 58 to 11.");
  });
  it("more than half, up from; rose more; lows more; Nifty below", () => {
    const s = simpleWords(two({ a20: 400 }, { a20: 620, rose: 603, fell: 399, hi52: 3, lo52: 40 }), -2.25);
    expect(s).toContain("More than half of the counted stocks are rising (62.0%, up from 40.0% a month ago)");
    expect(s).toContain("while the Nifty 50 is 2.3% below its own.");
    expect(s).toContain("More stocks rose than fell on 7 Dec (603 to 399); new 52-week lows outnumbered new highs 40 to 3.");
  });
  it("half, the same as a month ago; fell more; level; no Nifty figure", () => {
    const s = simpleWords(two({ a20: 500 }, { a20: 500, rose: 300, fell: 650, hi52: 4, lo52: 4 }), null);
    expect(s).toContain("Half of the counted stocks are rising (50.0%, the same as a month ago)");
    expect(s).not.toContain("Nifty");
    expect(s).toContain("More stocks fell than rose on 7 Dec (650 to 300); new 52-week highs and lows were level at 4 each.");
  });
  it("no date or figure is fixed in the template, and no advice words", () => {
    const s = simpleWords(two({ a20: 333 }, { a20: 777, rose: 10, fell: 900 }), 1);
    expect(s).toContain("77.7%");
    expect(s).toContain("33.3%");
    expect(s).not.toMatch(/48\.0|42\.7|58 to 11/);
    for (const t of [s, simpleWords(two({}, {}), -3)]) expect(t).not.toMatch(BANNED);
  });
});

describe("chart summaries", () => {
  it("Above averages: the share now and the change on a month ago", () => {
    const b = mk([day("2026-11-06", { a50: 384 }), day("2026-12-07", { a50: 441 })], "2026-11-06");
    const t = avgTake(b, 1)!;
    expect(t.bold + t.rest).toBe("44.1% of counted stocks are above their 50-day average now, up 5.7 pts on a month ago.");
    expect(avgTake(b, 0)!.rest).toContain("are rising now, the same as a month ago");
  });
  it("Rose minus fell: the 10-session average and how long it has been on that side of zero", () => {
    const ds = sessions("2026-10-01", 25).map((d, i) => day(d, i < 10 ? { rose: 600, fell: 400 } : { rose: 400, fell: 482 }));
    const { avg } = netSeries(ds);
    expect(avg.slice(0, 9).every((v) => v == null)).toBe(true);
    expect(avg[24]).toBe(-82);
    const t = netTake(ds)!;
    expect(t.lead + t.bold + t.rest).toBe("Over the last 10 sessions, on average 82 more stocks fell than rose each day; the average has been below zero for 8 sessions.");   // the mean turns negative once 8 of the 10 days are −82
    expect(netTake(ds.slice(0, 5))).toBeNull();
  });
  it("Highs and lows: one bar per week, Monday to Friday; the last week says when it is short", () => {
    const ds = sessions("2026-11-02", 13).map((d) => day(d, { hi52: 10, lo52: 4 }));   // Mon 2 Nov .. Wed 18 Nov
    const wk = weeks(ds);
    expect(wk.map((w) => [w.k, w.b - w.a + 1, w.hi, w.lo])).toEqual([["2026-11-02", 5, 50, 20], ["2026-11-09", 5, 50, 20], ["2026-11-16", 3, 30, 12]]);
    const t = hlTake(wk)!;
    expect([t.h4, t.l4]).toEqual([130, 52]);
    expect(t.rest).toBe("; highs have outnumbered lows for 3 weeks running. The last bar is the week so far (3 sessions).");
    const full = weeks(sessions("2026-11-02", 10).map((d) => day(d, { hi52: 1, lo52: 9 })));
    expect(hlTake(full)!.rest).toBe("; lows have outnumbered highs for 2 weeks running.");
    // a holiday week keeps its Monday key: Tuesday to Friday is one bar
    expect(weeks([day("2026-11-10"), day("2026-11-11"), day("2026-11-16")]).map((w) => w.k)).toEqual(["2026-11-09", "2026-11-16"]);
  });
  it("month labels: the first session of each month; January carries the year", () => {
    const ds = sessions("2025-12-20", 40).map((d) => day(d));
    expect(monthTicks(ds).map((t) => t.label)).toEqual(["Jan 2026", "Feb"]);
  });
});
