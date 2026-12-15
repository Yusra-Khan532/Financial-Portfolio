// Sharpe and Sortino ratios (task #474), exactly as the team's method note "Sharpe and Sortino Ratio Calculators: How They Work and How to Implement
// Them" (28 Nov 2026) sets them out: periodic simple returns, the annual rate turned into a per-period rate as (1 + R)^(1/m) − 1, the mean excess
// return over the sample standard deviation (Sharpe) or over the downside deviation that divides by all n periods (Sortino), times √m.
// Pure and tested (riskRatios474.test.ts holds every figure of the note). Returns here are decimals (0.01 is 1%); the pages read and show per cent.
// Describes the returns entered; information only, not investment advice.

/** Periods in a year for each return frequency the note names: 252 trading days, 52 weeks, 12 months. */
export type Freq = 252 | 52 | 12;
export const FREQS: { m: Freq; label: string; period: string }[] = [
  { m: 12, label: "Monthly", period: "month" },
  { m: 52, label: "Weekly", period: "week" },
  { m: 252, label: "Daily", period: "trading day" },
];
export const freqOf = (m: number) => FREQS.find((f) => f.m === m) ?? FREQS[0];

/** Fewer than this many returns and the note's warning applies: "ratios from under about 30 observations are very noisy". */
export const NOISY_BELOW = 30;
/** A risk measure this small is zero: constant returns leave only floating-point dust (1e-18), and the ratio is undefined, not huge. */
const ZERO = 1e-12;

/** The note's step 2: an annual rate as the rate for one period, compounded, r = (1 + R)^(1/m) − 1. */
export const perPeriodRate = (annual: number, m: number) => (1 + annual) ** (1 / m) - 1;

export type Fail = { ok: false; code: "few" | "flat" | "nodownside" | "price" | "rate"; message: string };

/** The note's step 1: simple returns p_t / p_(t−1) − 1 from a price or NAV series. */
export function returnsFromPrices(prices: number[]): { ok: true; returns: number[] } | Fail {
  if (prices.length < 2) return { ok: false, code: "few", message: `Enter at least three prices or NAVs to get two returns (${prices.length === 1 ? "one is" : `${prices.length} are`} entered).` };
  const bad = prices.findIndex((p) => !(p > 0));
  if (bad >= 0) return { ok: false, code: "price", message: `Price ${bad + 1} is ${String(prices[bad]).replace("-", "−")}. A price or NAV has to be above zero to work out a return from it.` };
  return { ok: true, returns: prices.slice(1).map((p, k) => p / prices[k] - 1) };
}

export type RatioOk = {
  ok: true;
  ratio: number;            // annualised: (mean ÷ risk) × √m
  perPeriod: number;        // mean ÷ risk, before the × √m
  n: number;                // returns used
  m: number;                // periods in a year
  rate: number;             // the risk-free rate or MAR for one period (decimal)
  excess: number[];         // r_t − rate
  mean: number;             // mean excess return per period
  meanReturn: number;       // mean return per period, before the rate is taken off
  risk: number;             // standard deviation (Sharpe) or downside deviation (Sortino) per period
  below: number;            // how many periods fall below the rate
  divisor: number;          // what the sum of squares was divided by (n − 1, n, or the periods below)
};
export type RatioResult = RatioOk | Fail;

const rateCheck = (annual: number, what: string): Fail | null =>
  Number.isFinite(annual) && annual > -1 ? null : { ok: false, code: "rate", message: `The ${what} has to be above −100% a year.` };

const tooFew = (n: number): Fail => ({ ok: false, code: "few", message: `Enter at least two returns (${n === 0 ? "none is" : "one is"} entered). With one return there is no spread to measure.` });

/** Annualised Sharpe ratio: mean excess return over its standard deviation, × √m. ddof 1 is the sample standard deviation (n − 1), the note's standard. */
export function sharpeRatio(returns: number[], rfAnnual = 0, m: number = 252, ddof: 0 | 1 = 1): RatioResult {
  const n = returns.length;
  if (n < 2) return tooFew(n);
  const bad = rateCheck(rfAnnual, "risk-free rate");
  if (bad) return bad;
  const rate = perPeriodRate(rfAnnual, m);
  const excess = returns.map((r) => r - rate);
  const mean = excess.reduce((a, x) => a + x, 0) / n;
  const divisor = n - ddof;
  const risk = Math.sqrt(excess.reduce((a, x) => a + (x - mean) ** 2, 0) / divisor);
  if (!(risk > ZERO)) return { ok: false, code: "flat", message: "Every return is the same, so the returns do not vary: the standard deviation is zero and the Sharpe ratio is undefined, not infinite." };
  return { ok: true, ratio: (mean / risk) * Math.sqrt(m), perPeriod: mean / risk, n, m, rate, excess, mean, meanReturn: mean + rate, risk, below: excess.filter((x) => x < 0).length, divisor };
}

/** Annualised Sortino ratio: mean excess return over the minimum acceptable return (MAR) over the downside deviation, × √m. The downside deviation squares the
 *  shortfalls below the MAR (periods above it count as zero) and divides by all n periods, the note's standard; "below" divides by the shortfall
 *  periods only, the note's alternative, which gives a larger downside deviation. */
export function sortinoRatio(returns: number[], marAnnual = 0, m: number = 252, denominator: "all" | "below" = "all"): RatioResult {
  const n = returns.length;
  if (n < 2) return tooFew(n);
  const bad = rateCheck(marAnnual, "MAR return");
  if (bad) return bad;
  const rate = perPeriodRate(marAnnual, m);
  const excess = returns.map((r) => r - rate);
  const mean = excess.reduce((a, x) => a + x, 0) / n;
  const below = excess.filter((x) => x < 0).length;
  const divisor = denominator === "all" ? n : below;
  const sq = excess.reduce((a, x) => a + Math.min(0, x) ** 2, 0);
  const risk = divisor ? Math.sqrt(sq / divisor) : 0;
  if (!(risk > ZERO)) return { ok: false, code: "nodownside", message: "No return is below the MAR, so the downside deviation is zero and the Sortino ratio is undefined, not infinite." };
  return { ok: true, ratio: (mean / risk) * Math.sqrt(m), perPeriod: mean / risk, n, m, rate, excess, mean, meanReturn: mean + rate, risk, below, divisor };
}

/** The note's reading of the number: "as a rough rule of thumb, a ratio below 1 is weak, 1 to 2 is decent and above 2 is strong". A convention, not a standard. */
export function band(ratio: number): "below 1" | "1 to 2" | "above 2" {
  return ratio < 1 ? "below 1" : ratio <= 2 ? "1 to 2" : "above 2";
}
export const BAND_WORD: Record<ReturnType<typeof band>, string> = { "below 1": "weak", "1 to 2": "decent", "above 2": "strong" };

// ------------------------------------------------------------------------------------------------------------- reading what is typed or pasted
export const MAX_VALUES = 20_000;   // 79 years of trading days: more than any series needs, small enough to stay quick on a phone
const DATE = /^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}$|^\d{1,2}[-\s]?[A-Za-z]{3}[-\s]?\d{2,4}$/;
const GROUPED = /^[+-]?\d{1,3}(,\d{2,3})+(\.\d+)?$/;   // 1,234.50 or 1,23,456 (Indian grouping)

export type Parsed = { values: number[]; bad: { at: number; text: string }[]; tooMany: boolean };

/**
 * Numbers from a typed list or a spreadsheet paste. Values may be separated by new lines, tabs, semicolons, spaces or commas. A date at the start of
 * a line (a date column pasted beside the values) is skipped. With `grouped` (prices), a number written 1,234.50 or 1,23,456 is one number; for
 * returns a comma always separates. A trailing % is allowed; the true minus sign (−) and the en dash read as minus; (2.5) reads as −2.5.
 */
export function parseSeries(text: string, grouped = false): Parsed {
  const values: number[] = [], bad: Parsed["bad"] = [];
  let at = 0, tooMany = false;
  for (const line of text.replace(/[−–]/g, "-").split(/\r?\n/)) {
    let toks = line.split(/[\t;]+|\s+/).map((t) => t.trim()).filter(Boolean);
    if (toks.length > 1 && DATE.test(toks[0])) toks = toks.slice(1);
    else if (toks.length > 2 && DATE.test(toks.slice(0, 3).join(" "))) toks = toks.slice(3);   // 05 Jan 2024
    for (const tok of toks) {
      const parts = grouped && GROUPED.test(tok.replace(/%$/, "")) ? [tok.replace(/,/g, "")] : tok.split(",").map((t) => t.trim()).filter(Boolean);
      for (const p of parts) {
        if (values.length >= MAX_VALUES) { tooMany = true; break; }
        at += 1;
        let s = p.replace(/%$/, "");
        const paren = /^\((.+)\)$/.exec(s);
        if (paren) s = "-" + paren[1];
        const v = /^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s) ? Number(s) : NaN;
        if (Number.isFinite(v)) values.push(v); else bad.push({ at, text: p });
      }
    }
  }
  return { values, bad, tooMany };
}

// ------------------------------------------------------------------------------------------------------------- the note's own figures
/** The note's worked example: 12 monthly returns, with a 5% annual risk-free rate and MAR. Sharpe 0.4755, Sortino 0.7464. */
export const NOTE_EXAMPLE = { returnsPct: [1, -2, 3, 1.5, -0.5, 2, -1, 0.5, 1.2, -1.5, 2.5, 0.8], ratePct: 5, m: 12 as Freq, sharpe: 0.4755, sortino: 0.7464 };
