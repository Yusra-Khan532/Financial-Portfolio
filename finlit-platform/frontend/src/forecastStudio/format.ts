// Task #722 (the "Forecast studio" pack, src/lib/format.js): rupee crore, rupees per share, signed percentages and financial-year spans for /outlook.
// A missing figure is never a number: every helper returns the dash for null, and the caller shows why. Describes figures only; never advice.
import { MINUS } from "../lib/format";

export const DASH = "—";
const ok = (v: number | null | undefined): v is number => v != null && Number.isFinite(v);
const sign = (v: number) => (v < 0 ? MINUS : "");

/** ₹72,400 Cr (Indian grouping); a loss keeps its minus sign. */
export const cr = (v: number | null | undefined) => (ok(v) ? `${sign(v)}₹${Math.round(Math.abs(v)).toLocaleString("en-IN")} Cr` : DASH);
/** ₹10.76 L Cr from one lakh crore up, else as cr(). */
export const crL = (v: number | null | undefined) => (ok(v) && Math.abs(v) >= 100000 ? `${sign(v)}₹${(Math.abs(v) / 100000).toFixed(2)} L Cr` : cr(v));
/** ₹136.01 (rupees per share). */
export const rupee = (v: number | null | undefined) => (ok(v) ? `${sign(v)}₹${Math.abs(v).toFixed(2)}` : DASH);
/** +8.7% / −11.8% from a fraction (0.087). */
export const pc = (v: number | null | undefined, d = 1) => (ok(v) ? `${v >= 0 ? "+" : MINUS}${Math.abs(v * 100).toFixed(d)}%` : DASH);
/** Yearly rate between two figures n years apart; null for a loss or zero at either end (no growth rate is defined). */
export const cagr = (a: number | null | undefined, b: number | null | undefined, n: number) =>
  ok(a) && ok(b) && a > 0 && b > 0 && n > 0 ? Math.pow(b / a, 1 / n) - 1 : null;
export const yearsWord = (n: number) => `${n} ${n === 1 ? "year" : "years"}`;
/** Chart axis labels: ₹10.8L Cr, ₹72.4k Cr, ₹950 Cr; EPS ₹63.6. */
export const shortCr = (v: number) => {
  const a = Math.abs(v), s = sign(v);
  return a >= 100000 ? `${s}₹${(a / 100000).toFixed(1)}L Cr` : a >= 1000 ? `${s}₹${(a / 1000).toFixed(1)}k Cr` : `${s}₹${a.toFixed(0)} Cr`;
};
export const shortRupee = (v: number) => `${sign(v)}₹${Math.abs(v).toFixed(Math.abs(v) >= 1000 ? 0 : 1)}`;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** 29 for "FY29"; null for a label that is not a financial year. */
export const fyNum = (y: string): number | null => { const m = /^FY(\d{2})$/.exec(y); return m ? Number(m[1]) : null; };
/** The months a financial year covers. FY29 with a March year end (the Indian default) is Apr 2028 – Mar 2029; `end` is the month (1-12) the
 *  company's year ends in, from the stored results (fyEndMonth); unknown: March. */
function span(y: string, end = 3): { from: [string, number]; to: [string, number] } | null {
  const n = fyNum(y);
  if (n == null) return null;
  const toYear = 2000 + n, e = Math.min(12, Math.max(1, Math.round(end))) - 1, s = (e + 1) % 12;
  return { from: [MONTHS[s], s === 0 ? toYear : toYear - 1], to: [MONTHS[e], toYear] };
}
/** "Apr 2028 – Mar 2029" */
export const fySpan = (y: string, end?: number | null) => { const s = span(y, end ?? 3); return s ? `${s.from[0]} ${s.from[1]} – ${s.to[0]} ${s.to[1]}` : y; };
/** "Apr ’28–Mar ’29" */
export const fyShort = (y: string, end?: number | null) => {
  const s = span(y, end ?? 3);
  return s ? `${s.from[0]} ’${String(s.from[1] % 100).padStart(2, "0")}–${s.to[0]} ’${String(s.to[1] % 100).padStart(2, "0")}` : y;
};
/** "Mar 2029": the month a financial year ends. */
export const fyEnd = (y: string, end?: number | null) => { const s = span(y, end ?? 3); return s ? `${s.to[0]} ${s.to[1]}` : y; };
export const monthName = (m: number | null | undefined) => (m != null && m >= 1 && m <= 12 ? ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][m - 1] : "March");

export type MetricKey = "rev" | "np" | "eps";
export type Metric = { key: MetricKey; label: string; unit: string; what: string; fmt: (v: number | null | undefined) => string; short: (v: number) => string };
/** The three measures (pack METRICS), worded for the site's figures: revenue (total income for a lender), net profit without one-off items, diluted EPS. */
export const metricsFor = (lender: boolean): Record<MetricKey, Metric> => ({
  rev: { key: "rev", label: "Revenue", unit: "₹ Cr", what: lender ? "Total income (interest and other income): a bank or lender's revenue." : "Revenue from operations.", fmt: crL, short: shortCr },
  np: { key: "np", label: "Net profit", unit: "₹ Cr", what: "Net profit to shareholders, without one-off items.", fmt: cr, short: shortCr },
  eps: { key: "eps", label: "EPS", unit: "₹ per share", what: "Diluted earnings per share.", fmt: rupee, short: shortRupee },
});
export const METRIC_KEYS: MetricKey[] = ["rev", "np", "eps"];
