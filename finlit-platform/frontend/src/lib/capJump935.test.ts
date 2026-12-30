// Task #935, step C3: the browser lays the live price over the report by the server's rule (finlit/capmove.py).
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Quote } from "./api";
import { capJump, withLatest } from "./liveQuote";

const base = { price: 1000, previousClose: 1000, marketCapCr: 100000, asOf: "2026-12-15T15:59:00+05:30" } as Quote;
const at = (price: number) => withLatest(base, { price, previousClose: 1000, asOf: "2026-12-16T09:16:00+05:30" } as Parameters<typeof withLatest>[1]);

describe("the market value over a bonus or a split (task #935)", () => {
  it("is held back at half the price and moves with it on an ordinary day", () => {
    expect(at(500)).toMatchObject({ price: 500, marketCapCr: null });
    expect(at(950)).toMatchObject({ price: 950, marketCapCr: 95000 });
  });
  it("takes the price of the day after, and still refuses another company's", () => {
    const next = { price: 505, previousClose: 500, asOf: "2026-12-17T09:16:00+05:30" } as Parameters<typeof withLatest>[1];
    expect(withLatest(at(500), next)).toMatchObject({ price: 505, marketCapCr: null });
    expect(withLatest(base, { price: 20, previousClose: 19.9, asOf: "2026-12-16T09:16:00+05:30" } as Parameters<typeof withLatest>[1])).toBe(base);
  });
  it("uses the server's own limit", () => {
    const py = readFileSync("../backend/finlit/capmove.py", "utf8");
    expect(py).toContain("JUMP = 0.7 ");
    expect([0.7, 0.71, 1.42, 1 / 0.7].map(capJump)).toEqual([true, false, false, true]);
  });
});

describe("the day's change over a bonus or a split (task #935: Shivalik Bimetal showed a fall of 66.35% on the day of its 2:1 bonus)", () => {
  type Live = Parameters<typeof withLatest>[1];
  const held = { ...base, price: 1165.4, previousClose: 1150, change: 15.4, changePct: 1.34, asOf: "2026-12-23T15:30:00+05:30" } as Quote;
  const words = "Day change not shown: a bonus, split or consolidation of shares took effect on 24 Dec 2026.";
  it("is left out with the server's words, never the change of an earlier day beside the new price", () => {
    const q = withLatest(held, { price: 392.1, previousClose: 1165.4, changeNote: words, asOf: "2026-12-24T14:02:39+05:30" } as Live);
    expect(q).toMatchObject({ price: 392.1, change: null, changePct: null, previousClose: null, changeNote: words });
  });
  it("is left out on an announced record date the report knows, also for a small bonus", () => {
    const q = withLatest({ ...held, actionDays: ["2026-12-24"] }, { price: 1060, previousClose: 1165.4, change: -105.4, changePct: -9.04, asOf: "2026-12-24T09:16:00+05:30" } as Live);
    expect(q.changePct).toBeNull();
    expect(q.changeNote).toContain("a bonus, split or consolidation of shares took effect");
  });
  it("lets the price go on moving through that day", () => {
    const day = { ...held, price: 388.5, change: null, changePct: null, previousClose: null, changeNote: words, asOf: "2026-12-24T09:16:00+05:30" } as Quote;
    expect(withLatest(day, { price: 392.1, previousClose: 1165.4, changeNote: words, asOf: "2026-12-24T10:16:00+05:30" } as Live)).toMatchObject({ price: 392.1, changePct: null });
    expect(withLatest(day, { price: 60, previousClose: 170, asOf: "2026-12-24T10:16:00+05:30" } as Live)).toBe(day);
  });
  it("is back the next trading day", () => {
    const day = { ...held, price: 392.1, change: null, changePct: null, previousClose: null, changeNote: words, asOf: "2026-12-24T15:30:00+05:30", actionDays: ["2026-12-24"] } as Quote;
    const q = withLatest(day, { price: 390, previousClose: 385.4, change: 4.6, changePct: 1.19, asOf: "2026-12-28T09:16:00+05:30" } as Live);
    expect(q).toMatchObject({ price: 390, changePct: 1.19 });
    expect(q.changeNote).toBeUndefined();
  });
});
