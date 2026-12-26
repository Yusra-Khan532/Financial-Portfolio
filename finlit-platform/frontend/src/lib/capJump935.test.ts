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
