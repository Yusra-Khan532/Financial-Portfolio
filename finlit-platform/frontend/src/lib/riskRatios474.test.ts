// Task #474: every figure and every test case of the team's method note "Sharpe and Sortino Ratio Calculators: How They Work and How to Implement
// Them" (28 Nov 2026), plus the reading of typed and pasted values.
import { describe, expect, it } from "vitest";
import { band, NOTE_EXAMPLE, parseSeries, perPeriodRate, returnsFromPrices, sharpeRatio, sortinoRatio, type RatioOk } from "./riskRatios";

const R = NOTE_EXAMPLE.returnsPct.map((x) => x / 100);
const ok = (r: ReturnType<typeof sharpeRatio>) => { expect(r.ok, JSON.stringify(r)).toBe(true); return r as RatioOk; };

/** An independent check, the way the note's NumPy one works: std(ddof) of the excess returns, and the mean of squared negative excess returns. */
function reference(returns: number[], annual: number, m: number) {
  const rf = Math.pow(1 + annual, 1 / m) - 1;
  const x = returns.map((r) => r - rf);
  const mean = x.reduce((a, b) => a + b) / x.length;
  const sd = (ddof: number) => Math.sqrt(x.map((v) => (v - mean) ** 2).reduce((a, b) => a + b) / (x.length - ddof));
  const dd = Math.sqrt(x.map((v) => Math.min(0, v) ** 2).reduce((a, b) => a + b) / x.length);
  return { sharpe: (mean / sd(1)) * Math.sqrt(m), sharpe0: (mean / sd(0)) * Math.sqrt(m), sortino: (mean / dd) * Math.sqrt(m) };
}

describe("task #474: the method note's maths", () => {
  it("converts the annual rate to a per-period rate, (1 + R)^(1/m) − 1", () => {
    expect(perPeriodRate(0.05, 12)).toBeCloseTo(Math.pow(1.05, 1 / 12) - 1, 15);
    expect(perPeriodRate(0.05, 12)).toBeCloseTo(0.0040741237836483535, 15);
    expect(perPeriodRate(0, 252)).toBe(0);
    expect((1 + perPeriodRate(0.06, 52)) ** 52).toBeCloseTo(1.06, 12);
  });
  it("worked example: 12 monthly returns, 5% risk-free rate and MAR: Sharpe 0.4755 and Sortino 0.7464", () => {
    const s = ok(sharpeRatio(R, 0.05, 12)), t = ok(sortinoRatio(R, 0.05, 12));
    expect(Number(s.ratio.toFixed(4))).toBe(0.4755);
    expect(Number(t.ratio.toFixed(4))).toBe(0.7464);
    expect(Number(s.ratio.toFixed(5))).toBe(0.47548);   // "They matched: Sharpe 0.47548 and Sortino 0.74638 from both"
    expect(Number(t.ratio.toFixed(5))).toBe(0.74638);
    expect(t.ratio).toBeGreaterThan(s.ratio);           // "Sortino is higher because the volatility in this series is partly upside"
    expect(NOTE_EXAMPLE.sharpe).toBe(0.4755); expect(NOTE_EXAMPLE.sortino).toBe(0.7464);
  });
  it("matches an independent calculation to 4 decimals or better", () => {
    const ref = reference(R, 0.05, 12);
    expect(ok(sharpeRatio(R, 0.05, 12)).ratio).toBeCloseTo(ref.sharpe, 10);
    expect(ok(sortinoRatio(R, 0.05, 12)).ratio).toBeCloseTo(ref.sortino, 10);
    const daily = [0.004, -0.012, 0.007, 0.001, -0.003, 0.009, -0.006, 0.002];
    expect(ok(sharpeRatio(daily, 0.065, 252)).ratio).toBeCloseTo(reference(daily, 0.065, 252).sharpe, 10);
    expect(ok(sortinoRatio(daily, 0.065, 252)).ratio).toBeCloseTo(reference(daily, 0.065, 252).sortino, 10);
  });
  it("constant returns, such as 1% every period: an error, zero volatility", () => {
    const r = sharpeRatio(Array(12).fill(0.01), 0.05, 12);
    expect(r.ok).toBe(false);
    expect(r.ok === false && r.code).toBe("flat");
    expect(r.ok === false && r.message).toMatch(/standard deviation is zero and the Sharpe ratio is undefined, not infinite/);
  });
  it("all returns above the MAR: an error, no downside", () => {
    const r = sortinoRatio([0.01, 0.02, 0.015, 0.03], 0.05, 12);
    expect(r.ok === false && r.code).toBe("nodownside");
    expect(r.ok === false && r.message).toMatch(/downside deviation is zero and the Sortino ratio is undefined, not infinite/);
    expect(sortinoRatio([0.01, 0.02, 0.015, 0.03], 0.05, 12, "below").ok).toBe(false);
  });
  it("fewer than two returns: an error", () => {
    for (const r of [[], [0.01]]) {
      expect(sharpeRatio(r, 0.05, 12)).toMatchObject({ ok: false, code: "few" });
      expect(sortinoRatio(r, 0.05, 12)).toMatchObject({ ok: false, code: "few" });
    }
  });
  it("same data with ddof=0: a higher Sharpe than ddof=1", () => {
    expect(ok(sharpeRatio(R, 0.05, 12, 0)).ratio).toBeGreaterThan(ok(sharpeRatio(R, 0.05, 12, 1)).ratio);
    expect(ok(sharpeRatio(R, 0.05, 12, 0)).ratio).toBeCloseTo(reference(R, 0.05, 12).sharpe0, 10);
  });
  it("choices table: for 5 monthly returns the Sharpe ratio is 1.084 with n − 1 and 1.212 with n", () => {
    // the note does not print the five; they are the worked example's first five (1%, −2%, 3%, 1.5%, −0.5%) with no risk-free rate,
    // the only reading that gives both figures
    const five = R.slice(0, 5);
    expect(Number(ok(sharpeRatio(five, 0, 12, 1)).ratio.toFixed(3))).toBe(1.084);
    expect(Number(ok(sharpeRatio(five, 0, 12, 0)).ratio.toFixed(3))).toBe(1.212);
  });
  it("prices [100, 101, 99, 102, 104]: returns of 1%, −1.98%, 3.03%, 1.96%", () => {
    const r = returnsFromPrices([100, 101, 99, 102, 104]);
    expect(r.ok).toBe(true);
    expect(r.ok && r.returns.map((x) => Number((x * 100).toFixed(2)))).toEqual([1, -1.98, 3.03, 1.96]);
    expect(returnsFromPrices([100])).toMatchObject({ ok: false, code: "few" });
    expect(returnsFromPrices([100, 0, 101])).toMatchObject({ ok: false, code: "price" });
  });
  it("choices table: a higher risk-free rate lowers both ratios; a higher MAR lowers Sortino; counting only negative periods lowers it too", () => {
    expect(ok(sharpeRatio(R, 0.08, 12)).ratio).toBeLessThan(ok(sharpeRatio(R, 0.05, 12)).ratio);
    expect(ok(sortinoRatio(R, 0.08, 12)).ratio).toBeLessThan(ok(sortinoRatio(R, 0.05, 12)).ratio);
    const all = ok(sortinoRatio(R, 0.05, 12, "all")), neg = ok(sortinoRatio(R, 0.05, 12, "below"));
    expect(neg.risk).toBeGreaterThan(all.risk);
    expect(neg.ratio).toBeLessThan(all.ratio);
    expect(all.divisor).toBe(12);
    expect(neg.divisor).toBe(neg.below);
    expect(neg.below).toBe(4);   // −2%, −0.5%, −1% and −1.5% are below the MAR of 0.407% a month (0.5% is just above it)
  });
  it("the pandas example: daily prices [100, 101, 99, 102, 104, 103, 105] work at 252 periods a year", () => {
    const r = returnsFromPrices([100, 101, 99, 102, 104, 103, 105]);
    if (!r.ok) throw new Error(r.message);
    const ref = reference(r.returns, 0.05, 252);
    expect(ok(sharpeRatio(r.returns, 0.05, 252)).ratio).toBeCloseTo(ref.sharpe, 10);
    expect(ok(sortinoRatio(r.returns, 0.05, 252)).ratio).toBeCloseTo(ref.sortino, 10);
  });
  it("reports the parts of the working: per-period rate, mean, risk and the un-annualised ratio", () => {
    const s = ok(sharpeRatio(R, 0.05, 12));
    expect(s.n).toBe(12); expect(s.m).toBe(12); expect(s.divisor).toBe(11);
    expect(s.meanReturn).toBeCloseTo(R.reduce((a, b) => a + b) / 12, 15);
    expect(s.perPeriod * Math.sqrt(12)).toBeCloseTo(s.ratio, 15);
    expect(s.excess[0]).toBeCloseTo(0.01 - perPeriodRate(0.05, 12), 15);
  });
  it("refuses a rate of −100% a year or less", () => {
    expect(sharpeRatio(R, -1, 12)).toMatchObject({ ok: false, code: "rate" });
    expect(sortinoRatio(R, Number.NaN, 12)).toMatchObject({ ok: false, code: "rate" });
  });
  it("the rule of thumb: below 1, 1 to 2, above 2", () => {
    expect(band(0.4755)).toBe("below 1"); expect(band(1)).toBe("1 to 2"); expect(band(2)).toBe("1 to 2"); expect(band(2.01)).toBe("above 2"); expect(band(-0.3)).toBe("below 1");
  });
});

describe("task #474: reading typed and pasted values", () => {
  it("reads commas, spaces, new lines, tabs, semicolons, % signs and true minus signs", () => {
    expect(parseSeries("1, -2, 3%;1.5\n−0.5\t2").values).toEqual([1, -2, 3, 1.5, -0.5, 2]);
    expect(parseSeries("(1.5), +2, .5").values).toEqual([-1.5, 2, 0.5]);
  });
  it("skips a date column pasted beside the values", () => {
    expect(parseSeries("2025-01-01\t100\n2025-01-02\t101\n05 Jan 2025 99\n06/01/2025, 102").values).toEqual([100, 101, 99, 102]);
  });
  it("reads 1,234.50 and 1,23,456 as one number for prices, and commas as separators for returns", () => {
    expect(parseSeries("1,234.50\n1,23,456", true).values).toEqual([1234.5, 123456]);
    expect(parseSeries("1,234", false).values).toEqual([1, 234]);
  });
  it("names every value it cannot read, by its place in the list", () => {
    const p = parseSeries("1, abc, 2, 3x");
    expect(p.values).toEqual([1, 2]);
    expect(p.bad).toEqual([{ at: 2, text: "abc" }, { at: 4, text: "3x" }]);
  });
});
