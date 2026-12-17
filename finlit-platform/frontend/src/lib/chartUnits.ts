// Units and round tick values for the financial statement charts (task #63). Statement figures are in rupees crore; an axis is drawn in ₹ Cr (with thousands separators) up to
// ₹1 lakh crore and in ₹ L Cr (lakh crore) above it, so a company with revenue of ₹3,000 Cr reads 3,000 and not 0.03, and the ticks are round numbers (0, 1,000, 2,000 ...) instead of 4,873.
export type AxisUnit = { div: number; label: string; digits: number };
export const axisUnit = (max: number): AxisUnit => (max >= 1e5 ? { div: 1e5, label: "₹ L Cr", digits: 2 } : { div: 1, label: "₹ Cr", digits: 0 });

/** The smallest "round" number (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8 or 10 times a power of ten) that is not below `x`: the top of an axis. */
export function niceCeil(x: number): number {
  if (!(x > 0) || !Number.isFinite(x)) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(x))), f = x / p;
  const steps = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10];      // close steps, so a top of 11.7 is drawn to 12 and not 20
  return (steps.find((x) => f <= x + 1e-9) ?? 10) * p;
}
/** Three ticks from zero to a round top, and the top itself (the domain the bars are drawn against). */
export function niceTicks(max: number): { top: number; ticks: number[] } { const top = niceCeil(max); return { top, ticks: [0, top / 2, top] }; }
/** Two-sided axis (cash flow): a round step that covers both ends, ticks at the bottom, zero and the top. */
export function niceRange(min: number, max: number): { lo: number; hi: number } {
  const span = Math.max(Math.abs(min), Math.abs(max), 1), step = niceCeil(span / 2);
  return { lo: min < 0 ? -Math.ceil(Math.abs(min) / step) * step : 0, hi: max > 0 ? Math.ceil(max / step) * step : step };
}

/** Task #725 (change 28): an axis label without extra zeros: "4.00 L" reads "4 L", "₹20.0" reads "₹20", "0.0" reads "0", "15.0%" reads "15%" and
 *  "0.50 L" reads "0.5 L". Only the decimals after the point are trimmed; grouping commas and the unit stay. A zero never carries a sign. */
export const trimZeros = (label: string): string => {
  const t = label.replace(/(\d)\.(\d*?)0+(?!\d)/g, (_m, a: string, b: string) => (b ? `${a}.${b}` : a));
  return /^[+−-]?₹?0(?:\s|%|×|$)/.test(t) ? t.replace(/^[+−-]/, "") : t;
};

/** Task #725 (changes 6 and 28): the labels of one axis, in one unit and without extra zeros. When any tick reads in lakh crore ("1.00 L"), every
 *  tick of 1,000 or more reads in lakh crore too ("0.50 L", not "50,000"); then each label loses its extra zeros (1 L, 0.5 L). */
export function axisLabels(ticks: number[], fmt: (v: number) => string): string[] {
  const raw = ticks.map(fmt);
  const lakh = raw.some((s) => /\d L\b/.test(s));
  return raw.map((s, i) => {
    let out = s;
    if (lakh && !/\d L\b/.test(s)) {
      const m = /^([+−-]?)(₹?)([\d,]+(?:\.\d+)?)(.*)$/.exec(s);
      const v = Math.abs(ticks[i]);
      if (m && v >= 1000) out = `${m[1]}${m[2]}${(v / 1e5).toFixed(2)} L${m[4]}`;
    }
    return trimZeros(out);
  });
}

/** Task #725 (change 25): the cash-flow chart's scale, in the axis unit: a round step (1, 2, 2.5, 5 or 10 times a power of ten) giving about six
 *  intervals, the ends rounded out to it, a tick at every step (so every whole number in ₹ L Cr for a large company), and the decimals a tick needs. */
export function cfScale(lo: number, hi: number): { lo: number; hi: number; step: number; ticks: number[]; digits: number } {
  const span = hi - lo || 1, p = Math.pow(10, Math.floor(Math.log10(span / 6)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((m) => m >= span / 6) ?? 10 * p;
  const a = Math.floor(lo / step - 1e-9) * step, b = Math.ceil(hi / step - 1e-9) * step;
  const ticks: number[] = []; for (let v = a; v <= b + step / 2; v += step) ticks.push(Math.round(v / step) * step);
  const digits = step >= 1 ? 0 : step >= 0.1 && Math.round(step * 10) === step * 10 ? 1 : 2;
  return { lo: a, hi: b === a ? a + step : b, step, ticks, digits };
}
