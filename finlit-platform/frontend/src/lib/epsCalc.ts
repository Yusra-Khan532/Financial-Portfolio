/** EPS calculator maths: earnings per share, P/E, a future-EPS and price scenario, PEG and the growth a target price needs.
 *  Units: profit and dividends in ₹ crore, shares in crore, so profit ÷ shares is ₹ per share; rates in percent; prices in ₹.
 *  Nothing here rounds: rounding (round2) is for display only, so a displayed price is never built from a displayed EPS.
 *  Every result is a scenario from the inputs given, not a forecast. */

import { countC, grp } from "./calcFormat";

export const MINUS = "−";
export const LIMITS = { growthMin: -50, growthMax: 100, peMax: 200, yearsMin: 1, yearsMax: 30, peMin: 0,
  // task #630 (point 7): the largest figure each company field takes, so a result never runs past its card: profit and preference dividends in ₹ crore,
  // shares in crore, the price in ₹
  profitMax: 1_000_000, prefMax: 1_000_000, sharesMax: 10_000, priceMax: 1_000_000 } as const;

/** Task #630 (point 2): the one growth check every result uses (PEG, Implied 5Y EPS, the scenarios, the explainer): a number from −50% to 100% a year. */
export const isGrowthValid = (g: number): boolean => Number.isFinite(g) && g >= LIMITS.growthMin && g <= LIMITS.growthMax;
export const GROWTH_ERROR = `Growth must be between ${MINUS}${Math.abs(LIMITS.growthMin)}% and ${LIMITS.growthMax}% a year.`;

export type InputErrors = Partial<Record<"np" | "pd" | "sh" | "px", string>>;
/** Task #630 (points 7 and 12): the company fields' checks, one message per rule; the field and the result card show the same words. */
export function checkInputs(np: number, pd: number, sh: number, px: number, diluted: boolean): InputErrors {
  const errs: InputErrors = {};
  if (!Number.isFinite(np)) errs.np = "Enter net profit as a number (negative for a loss).";
  else if (Math.abs(np) > LIMITS.profitMax) errs.np = "Net profit must be within ±₹10,00,000 crore.";
  if (!Number.isFinite(pd) || pd < 0) errs.pd = "Enter preference dividends as 0 or more.";
  else if (pd > LIMITS.prefMax) errs.pd = "Preference dividends can be at most ₹10,00,000 crore.";
  if (!Number.isFinite(sh)) errs.sh = `Enter the ${diluted ? "diluted " : ""}weighted average shares in crore.`;
  else if (sh <= 0) errs.sh = "Shares must be above zero.";
  else if (sh > LIMITS.sharesMax) errs.sh = "Shares can be at most 10,000 crore.";
  if (!Number.isFinite(px)) errs.px = "Enter the current share price.";
  else if (px <= 0) errs.px = "The share price must be above zero.";
  else if (px > LIMITS.priceMax) errs.px = "The share price can be at most ₹10,00,000.";
  return errs;
}

/** "1,23,456.5" or "₹ 2,000" -> number; empty or junk -> NaN. Task #732 (QA Q11): scientific notation ("1e3") is junk too, so a stray "e" can never
 *  change a figure 1,000 times without a word; Indian commas and the true minus sign "−" are read. */
export const parseNum = (s: string) => { const t = s.replace(/[,\s₹%x×]/g, "").replace(/^[−–]/, "-"); return t === "" || !/^[-+]?(\d+\.?\d*|\.\d+)$/.test(t) ? NaN : Number(t); };

/** Round half away from zero to 2 decimals, correcting binary noise (1.005 -> 1.01). */
export const round2 = (x: number) => (Number.isFinite(x) ? Math.sign(x) * Math.round(Math.abs(x) * 100 * (1 + Number.EPSILON)) / 100 : x);
export const fix2 = (x: number) => { const r = round2(x); return (Object.is(r, -0) ? 0 : r).toFixed(2); };
/** Signed percent for display: "+17.49%", "−3.20%", "0.00%", with en-IN grouping ("+1,234.50%"). Task #732 (QA Q03, Q08): a return above 1,000% is the
 *  multiple the price grows by ("×7.16 crore"), never an unreadable "+715827882566.67%". */
export const pctText = (x: number, signed = true) => {
  if (x > 1000) return "×" + countC(1 + x / 100, 2);
  const r = round2(x); return (r > 0 && signed ? "+" : r < 0 ? MINUS : "") + grp(r, 2) + "%";
};

/** EPS = (net profit − preference dividends) ÷ weighted average shares. Null when shares are not a positive number. */
export function eps(netProfit: number, prefDividends: number, shares: number): number | null {
  if (![netProfit, prefDividends, shares].every(Number.isFinite) || shares <= 0) return null;
  return (netProfit - prefDividends) / shares;
}

export type NotMeaningful = { value: null; reason: string };
/** Current P/E = price ÷ EPS. Not meaningful for a loss or zero EPS (a negative multiple says nothing) or a price that is not positive. */
export function pe(price: number, epsValue: number | null): { value: number; reason?: undefined } | NotMeaningful {
  if (epsValue == null || !Number.isFinite(epsValue)) return { value: null, reason: "EPS could not be worked out from the inputs." };
  if (!Number.isFinite(price) || price <= 0) return { value: null, reason: "The share price must be above zero." };
  if (epsValue < 0) return { value: null, reason: "EPS is negative (a loss per share), so a P/E ratio is not meaningful." };
  if (epsValue === 0) return { value: null, reason: "EPS is zero, so price ÷ EPS is undefined." };
  return { value: price / epsValue };
}

/** Future EPS = current EPS × (1 + g)^n, g in percent. */
export const futureEps = (epsNow: number, growthPct: number, years: number) => epsNow * Math.pow(1 + growthPct / 100, years);
/** Implied future price = future EPS × target P/E. */
export const futurePrice = (epsFuture: number, targetPe: number) => epsFuture * targetPe;
/** Potential price return, percent = (future price ÷ current price − 1) × 100. */
export const priceReturn = (future: number, current: number) => (future / current - 1) * 100;

export type Case = { growth: number; targetPe: number };
export type Projection = { eps: number; price: number; returnPct: number };
/** A scenario from today's EPS and price. Null unless EPS > 0, price > 0, growth and multiple within limits and years a whole number in range. */
export function project(epsNow: number | null, price: number, c: Case, years: number): Projection | null {
  if (epsNow == null || !(epsNow > 0) || !(price > 0) || !checkCase(c, years).ok) return null;
  const e = futureEps(epsNow, c.growth, years), p = futurePrice(e, c.targetPe);
  return { eps: e, price: p, returnPct: priceReturn(p, price) };
}

export function checkCase(c: Case, years: number): { ok: boolean; growth?: string; targetPe?: string; years?: string } {
  const r: { ok: boolean; growth?: string; targetPe?: string; years?: string } = { ok: true };
  if (!Number.isFinite(c.growth)) r.growth = "Enter the yearly EPS growth as a number.";
  else if (!isGrowthValid(c.growth)) r.growth = GROWTH_ERROR;
  if (!Number.isFinite(c.targetPe)) r.targetPe = "Enter the target P/E as a number.";
  else if (c.targetPe <= LIMITS.peMin || c.targetPe > LIMITS.peMax) r.targetPe = `Target P/E must be above 0 and at most ${LIMITS.peMax}.`;
  if (!Number.isInteger(years) || years < LIMITS.yearsMin || years > LIMITS.yearsMax) r.years = `Use a whole number of years from ${LIMITS.yearsMin} to ${LIMITS.yearsMax}.`;
  r.ok = !r.growth && !r.targetPe && !r.years;
  return r;
}

/** EPS and the implied price for year 0 (today) to `years`, at one growth rate and target P/E. */
export function path(epsNow: number, c: Case, years: number): { year: number; eps: number; price: number }[] {
  return Array.from({ length: years + 1 }, (_, t) => { const e = futureEps(epsNow, c.growth, t); return { year: t, eps: e, price: futurePrice(e, c.targetPe) }; });
}

/** PEG = P/E ÷ growth (%). Needs a positive P/E and positive growth; the growth is the one assumed here, not a history. */
export function peg(peValue: number | null, growthPct: number): { value: number | null; reason?: string } {
  if (peValue == null) return { value: null, reason: "Needs a meaningful P/E." };
  if (!isGrowthValid(growthPct)) return { value: null, reason: Number.isFinite(growthPct) ? GROWTH_ERROR : "Enter the yearly EPS growth as a number." };   // task #630: no PEG for 500%
  if (growthPct <= 0) return { value: null, reason: "Not meaningful: growth is zero or negative." };
  return { value: peValue / growthPct };
}

/** Growth a year (%) that takes today's EPS to the EPS a target price needs at a given target P/E:
 *  g = ((target price ÷ target P/E) ÷ EPS)^(1/n) − 1. Null with a reason when no such rate exists. */
export function requiredGrowth(targetPrice: number, targetPe: number, epsNow: number | null, years: number): { value: number; reason?: undefined } | NotMeaningful {
  if (epsNow == null || !(epsNow > 0)) return { value: null, reason: "Needs a positive EPS today." };
  if (!Number.isFinite(targetPrice) || targetPrice <= 0) return { value: null, reason: "The target price must be above zero." };
  if (!Number.isFinite(targetPe) || targetPe <= 0) return { value: null, reason: "The target P/E must be above zero." };
  if (!Number.isInteger(years) || years < 1) return { value: null, reason: "Years must be a whole number from 1." };
  return { value: (Math.pow(targetPrice / targetPe / epsNow, 1 / years) - 1) * 100 };
}

/** Rows = growth rates, columns = target multiples. Each cell is null where the pair is outside the limits or EPS/price are unusable. */
export function sensitivity(epsNow: number | null, price: number, growths: number[], pes: number[], years: number): (Projection | null)[][] {
  return growths.map((g) => pes.map((p) => project(epsNow, price, { growth: g, targetPe: p }, years)));
}
/** `centre` plus steps either side, kept inside [lo, hi]; the centre is always the middle value that remains in range. */
/** Task #732 (QA Q08): `count` values a `step` apart that always include `centre` and stay inside [lo, hi]: at a limit the window shifts inward (growth 100%
 *  gives 88% to 100%, a P/E of 200x gives 180x to 200x) instead of shrinking to three rows. Falls back to around() when the range is too narrow. */
export function aroundFit(centre: number, step: number, count: number, lo: number, hi: number): number[] {
  const half = Math.floor(count / 2);
  let k0 = -half;
  while (k0 < 0 && centre + k0 * step < lo - 1e-9) k0++;
  while (k0 > -(count - 1) && centre + (k0 + count - 1) * step > hi + 1e-9) k0--;
  const out = Array.from({ length: count }, (_, i) => Math.round((centre + (k0 + i) * step) * 1e6) / 1e6);
  return out.every((v) => v >= lo - 1e-9 && v <= hi + 1e-9) ? out : around(centre, step, count, lo, hi);
}
export function around(centre: number, step: number, count: number, lo: number, hi: number): number[] {
  const half = Math.floor(count / 2), out: number[] = [];
  for (let k = -half; k <= half; k++) { const v = Math.round((centre + k * step) * 1e6) / 1e6; if (v >= lo && v <= hi) out.push(v); }
  return out;
}
