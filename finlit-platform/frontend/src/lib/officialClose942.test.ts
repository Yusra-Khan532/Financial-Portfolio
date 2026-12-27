// Task #942: the browser takes the exchange's official close by the server's rule (finlit/officialclose.py).
import { describe, expect, it } from "vitest";
import type { Quote } from "./api";
import { isNewer, withLatest } from "./liveQuote";

type Live = Parameters<typeof withLatest>[1];
const last = { price: 74.66, previousClose: 74.73, change: -0.07, changePct: -0.09, marketCapCr: 746.6, asOf: "2026-12-24T15:59:58+05:30" } as Quote;
const close = { price: 73.31, previousClose: 74.73, change: -1.42, changePct: -1.9, asOf: "2026-12-24T15:30:00+05:30", official: "NSE" } as Live;

describe("the official close (task #942)", () => {
  it("takes the place of a later last trade of the same day, with the value moved", () => {
    expect(withLatest(last, close)).toMatchObject({ price: 73.31, changePct: -1.9, marketCapCr: 733.1, official: "NSE" });
  });
  it("is not replaced by a last trade of that day, but by the next morning's price", () => {
    const shown = withLatest(last, close);
    expect(withLatest(shown, { price: 74.66, previousClose: 74.73, asOf: "2026-12-24T15:59:59+05:30" } as Live)).toBe(shown);
    const next = withLatest(shown, { price: 70, previousClose: 73.31, changePct: -4.51, asOf: "2026-12-28T09:16:00+05:30" } as Live);
    expect(next.price).toBe(70);
    expect(next.official).toBeUndefined();
  });
  it("never takes the place of a live price of a later day, nor of one far away on the same day", () => {
    expect(isNewer(close, { ...last, asOf: "2026-12-28T09:16:00+05:30" })).toBe(false);
    expect(isNewer({ ...close, price: 0.06, previousClose: 0.06 } as Live, { ...last, price: 0.19, previousClose: 0.19 })).toBe(false);
  });
  it("shows no change when the exchange's own close before it is not held", () => {
    expect(withLatest(last, { price: 73.31, asOf: "2026-12-24T15:30:00+05:30", official: "NSE" } as Live)).toMatchObject({ price: 73.31, change: null, changePct: null });
  });
});
