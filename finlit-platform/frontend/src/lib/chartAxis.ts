// Shared by the charts that draw one label per period: how often to print a label, and the "From year" window.
import type { PriceRange } from "./api";
import { MINUS, dateIN, nf } from "./format";

/** Print every `n`th label so none overlap: 1 (every label) whenever they all fit in `width` px, otherwise the smallest step that does. */
export function labelEvery(count: number, width: number, longest: number, charPx = 6.2, gap = 10): number {
  if (count <= 1) return 1;
  const fit = Math.max(1, Math.floor(width / (longest * charPx + gap)));
  return Math.max(1, Math.ceil(count / fit));
}

/** Years offered in a "From year" menu: this year back to 2010. */
export const fromYears = (now = new Date().getFullYear()) => Array.from({ length: now - 2009 }, (_, i) => now - i);

/** A price series cut to start in `year` (every parallel array cut at the same index). History that starts later is left as it is. */
export function priceFrom(d: PriceRange, year?: number): PriceRange {
  if (!year) return d;
  const at = d.series.t.findIndex((t) => +t.slice(0, 4) >= year);
  if (at <= 0) return d;
  const cut = <T,>(a: T[] | undefined) => (Array.isArray(a) ? a.slice(at) : a);
  const s = d.series;
  return { ...d, series: { t: s.t.slice(at), o: cut(s.o), h: cut(s.h), l: cut(s.l), c: s.c.slice(at), v: cut(s.v) as never, ema50: cut(s.ema50) as never, ema200: cut(s.ema200) as never } };
}

/** Task #659 E24: the company chart's 3M range, cut from the stored 6M answer (the server keeps 1M, 6M and 1Y as daily candles): every day from
 *  the same calendar date `months` back from the last day. The averages come with each day, so they stay as the server worked them out. */
export function priceLastMonths(d: PriceRange, months: number, label = `${months}M`): PriceRange {
  const s = d.series, last = s.t[s.t.length - 1];
  if (!last) return { ...d, range: label };
  const from = new Date(last.slice(0, 10) + "T00:00:00Z"); from.setUTCMonth(from.getUTCMonth() - months);
  const start = from.toISOString().slice(0, 10), at = Math.max(0, s.t.findIndex((t) => t.slice(0, 10) > start));
  const cut = <T,>(a: T[] | undefined) => (Array.isArray(a) ? a.slice(at) : a);
  return { ...d, range: label, complete: d.complete || at > 0,
    series: { t: s.t.slice(at), o: cut(s.o), h: cut(s.h), l: cut(s.l), c: s.c.slice(at), v: cut(s.v) as never, ema9: cut(s.ema9), ema20: cut(s.ema20), ema50: cut(s.ema50) as never, ema200: cut(s.ema200) as never } };
}

/** Task #659 E24: what Measure says about the move between two clicked bars, in either order:
 *  "6 Oct ₹2,512.40 to 26 Nov ₹2,696.53: +7.33% · +₹184.13 · 35 sessions". `unit` names one bar (session, week, month, quarter). */
export function measureText(a: { t: string; p: number }, b: { t: string; p: number }, bars: number, unit: string): string {
  const [x, y] = a.t <= b.t ? [a, b] : [b, a];
  const pc = (y.p / x.p - 1) * 100, ch = y.p - x.p, sg = (v: number) => (v >= 0 ? "+" : MINUS), day = (t: string) => dateIN(t.slice(0, 10), { day: "numeric", month: "short", year: "numeric" });
  return `${day(x.t)} ₹${nf(x.p)} to ${day(y.t)} ₹${nf(y.p)}: ${sg(pc)}${nf(pc)}% · ${sg(ch)}₹${nf(ch)} · ${bars} ${bars === 1 ? unit : unit + "s"}`;
}

/** Round, ascending axis values that cover [lo, hi] in about `count` steps (1, 2, 2.5, 5 x 10^n), zero included when the range spans it. */
export function niceTicks(lo: number, hi: number, count = 4): number[] {
  if (!(hi > lo)) return [Math.min(lo, 0), Math.max(hi, 1)];
  const raw = (hi - lo) / count, mag = 10 ** Math.floor(Math.log10(raw)), r = raw / mag;
  const step = (r <= 1 ? 1 : r <= 2 ? 2 : r <= 2.5 ? 2.5 : r <= 5 ? 5 : 10) * mag;
  const out: number[] = [];
  for (let t = Math.floor(lo / step) * step; t <= Math.ceil(hi / step) * step + step / 1e6; t += step) out.push(+t.toFixed(10) || 0);
  return out;
}
