// Phase 2 pack 01 (task #632): Market breadth on Sector Pulse, step 1 "Today in one minute". The figures are the server's (GET /api/sectors/breadth, counted
// by the nightly `breadth` job after each sector build; backend/finlit/breadth.py); this file only divides, compares and words them. Behind the p2_breadth
// switch: while it is off the server answers {available: false, status: "hidden"} and the page stays exactly as it was. Every "N-day average" is the simple average of the last N
// closes (owner's decision of 9 Dec 2026). Describes past prices; never advice.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type BreadthDay = { d: string; n: number; a20: number; a50: number; a200: number; n200: number; rose: number; fell: number; hi52: number; lo52: number };
export type BreadthSize = { band: "large" | "mid" | "small" | "micro"; n: number; a20: number; a50: number; a200: number; n200: number; rose: number; fell: number;
  hi52: number; lo52: number; a50_month_ago_pct: number | null; a50_3m_pct: (number | null)[] };
export type Breadth = { as_of: string; counted: number | null; board_date: string | null; traded: number; days: BreadthDay[]; month_ago: string | null;
  sizes: BreadthSize[]; unsized: number; shown_to?: "everyone" | "admin"; available?: boolean };

/** The breadth answer, or undefined while it loads, when the switch is off ({available: false, status: "hidden"}), when it is not counted yet
 *  ({available: false, status: "not_loaded"}) and when the plan does not include it (403, as the rest of Sector Pulse). */
export function useBreadth(enabled: boolean): Breadth | undefined {
  const q = useQuery<Breadth, ApiError>({ queryKey: ["sectors", "breadth"], queryFn: () => apiGet<Breadth>("/api/sectors/breadth"), enabled, staleTime: 300_000, retry: false });
  return q.data && q.data.available !== false && q.data.days?.length ? q.data : undefined;
}

export const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "7 Dec" or "7 Dec 2026". */
export function dlabel(iso: string, year = false): string {
  const [y, m, d] = iso.split("-");
  return `${+d} ${MON[+m - 1]}${year ? ` ${y}` : ""}`;
}
const MINUS = "−";
export const int = (v: number) => Math.round(v).toLocaleString("en-IN");
/** A share in per cent with one decimal (48.0%); "—" without a base. */
export function pc(n: number, of: number, d = 1): string { return of > 0 ? `${((n / of) * 100).toFixed(d)}%` : "—"; }
export function share(n: number, of: number): number | null { return of > 0 ? (n / of) * 100 : null; }
/** "+5.7 pts" / "−6.9 pts", with a true minus sign. */
export function pts(v: number): string { return `${v >= 0 ? "+" : MINUS}${Math.abs(v).toFixed(1)} pts`; }
/** A signed count: "+1,250", "−750", "0". */
export function signed(v: number): string { return `${v > 0 ? "+" : v < 0 ? MINUS : ""}${int(Math.abs(v))}`; }

export type Which = 0 | 1 | 2;          // Rising (20-day), 50-day, 200-day
/** The share of a day's counted stocks above the average: a20 and a50 over n, a200 over n200 (a stock without 200 sessions is left out of both). */
export function above(r: BreadthDay | BreadthSize, k: Which): number | null {
  return k === 0 ? share(r.a20, r.n) : k === 1 ? share(r.a50, r.n) : share(r.a200, r.n200);
}

/** The latest session and the one a month earlier (the last session on or before the same date a month earlier, as the server chose it). */
export function ends(b: Breadth): { last: BreadthDay; month: BreadthDay | null } {
  const last = b.days[b.days.length - 1];
  const month = b.month_ago ? [...b.days].reverse().find((x) => x.d <= b.month_ago!) ?? null : null;
  return { last, month };
}

/** The Sector Pulse figure "N of every 100 stocks rising", from the same count as the block (one place). */
export function risingOfHundred(b: Breadth): number | null { const v = above(ends(b).last, 0); return v == null ? null : Math.round(v); }

/** The closed band's one line: "48.0% of counted stocks rising, 6.9 pts fewer than a month ago · 42.7% above their 200-day average". */
export function bandLine(b: Breadth): { rising: string; change: string; above200: string } {
  const { last, month } = ends(b);
  const r = above(last, 0), m = month ? above(month, 0) : null, a2 = above(last, 2);
  const d = r != null && m != null ? r - m : null;
  const change = d == null ? "" : Math.abs(d) < 0.05 ? "the same as a month ago" : `${Math.abs(d).toFixed(1)} pts ${d < 0 ? "fewer" : "more"} than a month ago`;
  return { rising: r == null ? "—" : `${r.toFixed(1)}%`, change, above200: a2 == null ? "—" : `${a2.toFixed(1)}%` };
}

/** "In simple words", built from the figures (QA: every branch reads correctly; no fixed date or figure). `nifty` is the page's own Nifty 50 against its 200-day average. */
export function simpleWords(b: Breadth, nifty: number | null): string {
  const { last, month } = ends(b);
  const r = above(last, 0), m = month ? above(month, 0) : null, a2 = above(last, 2);
  const day = dlabel(last.d);
  const parts: string[] = [];
  if (r != null) {
    const half = Math.abs(r - 50) < 0.05 ? "Half of the counted stocks are rising" : r > 50 ? "More than half of the counted stocks are rising" : "Fewer than half of the counted stocks are rising";
    const was = m == null ? "" : Math.abs(r - m) < 0.05 ? `, the same as a month ago` : `, ${r < m ? "down from" : "up from"} ${m.toFixed(1)}% a month ago`;
    let s = `${half} (${r.toFixed(1)}%${was})`;
    if (a2 != null) s += `, and ${a2.toFixed(1)}% are above their 200-day average`;
    if (nifty != null) s += `, while the Nifty 50 is ${Math.abs(nifty).toFixed(1)}% ${nifty >= 0 ? "above" : "below"} its own`;
    parts.push(s + ".");
  }
  const diff = last.rose - last.fell, even = Math.abs(diff) <= Math.max(1, last.n * 0.01);
  const rf = even ? `Rises and falls were even on ${day}`
    : diff > 0 ? `More stocks rose than fell on ${day} (${int(last.rose)} to ${int(last.fell)})` : `More stocks fell than rose on ${day} (${int(last.fell)} to ${int(last.rose)})`;
  const hl = last.hi52 === last.lo52 ? `new 52-week highs and lows were level at ${int(last.hi52)} each`
    : last.hi52 > last.lo52 ? `new 52-week highs outnumbered new lows ${int(last.hi52)} to ${int(last.lo52)}` : `new 52-week lows outnumbered new highs ${int(last.lo52)} to ${int(last.hi52)}`;
  parts.push(`${rf}; ${hl}.`);
  return parts.join(" ");
}

export const AVG_WORD = ["rising", "above their 50-day average", "above their 200-day average"] as const;
/** Above averages: "44.1% of counted stocks are above their 50-day average now, up 5.7 pts on a month ago." (the bold part separate) */
export function avgTake(b: Breadth, k: Which): { bold: string; rest: string } | null {
  const { last, month } = ends(b);
  const nw = above(last, k), mo = month ? above(month, k) : null;
  if (nw == null) return null;
  const dd = mo == null ? null : nw - mo;
  return { bold: `${nw.toFixed(1)}%`, rest: ` of counted stocks are ${AVG_WORD[k]} now${dd == null ? "" : `, ${Math.abs(dd) < 0.05 ? "the same as" : `${dd > 0 ? "up" : "down"} ${Math.abs(dd).toFixed(1)} pts on`} a month ago`}.` };
}

/** Rose minus fell per session and its 10-session average (null for the first nine sessions of the series shown). */
export function netSeries(days: BreadthDay[]): { net: number[]; avg: (number | null)[] } {
  const net = days.map((r) => r.rose - r.fell);
  const avg = net.map((_, j) => { if (j < 9) return null; let t = 0; for (let q = j - 9; q <= j; q++) t += net[q]; return t / 10; });
  return { net, avg };
}
/** "Over the last 10 sessions, on average 82 more stocks fell than rose each day; the average has been below zero for 13 sessions." */
export function netTake(days: BreadthDay[]): { lead: string; bold: string; rest: string } | null {
  const { avg } = netSeries(days), la = avg[avg.length - 1];
  if (la == null) return null;
  let run = 0;
  for (let u = avg.length - 1; u >= 0 && avg[u] != null && (avg[u]! >= 0) === (la >= 0); u--) run++;
  const n = Math.round(Math.abs(la));
  return { lead: "Over the last 10 sessions, on average ", bold: n === 0 ? "as many stocks rose as fell" : `${int(n)} more stocks ${la >= 0 ? "rose than fell" : "fell than rose"}`,
    rest: ` each day${run >= 2 && n !== 0 ? `; the average has been ${la >= 0 ? "above" : "below"} zero for ${run} sessions` : ""}.` };
}

export type Week = { k: string; a: number; b: number; hi: number; lo: number };
/** One bar per week (Monday to Friday): the week's new 52-week highs and lows, with the sessions it spans (a and b are indexes into `days`). */
export function weeks(days: BreadthDay[]): Week[] {
  const out: Week[] = [];
  let cur: Week | null = null;
  days.forEach((r, q) => {
    const dt = new Date(r.d + "T00:00:00Z"), mon = new Date(dt.getTime() - ((dt.getUTCDay() + 6) % 7) * 864e5).toISOString().slice(0, 10);
    if (!cur || cur.k !== mon) { cur = { k: mon, a: q, b: q, hi: 0, lo: 0 }; out.push(cur); }
    cur.b = q; cur.hi += r.hi52; cur.lo += r.lo52;
  });
  return out;
}
/** "Last 4 weeks: 505 new 52-week highs and 225 new lows; highs have outnumbered lows for 6 weeks running." plus the short-week note. */
export function hlTake(wk: Week[]): { h4: number; l4: number; rest: string } | null {
  if (!wk.length) return null;
  const l4 = wk.slice(-4);
  const h = l4.reduce((t, w) => t + w.hi, 0), l = l4.reduce((t, w) => t + w.lo, 0);
  const lastW = wk[wk.length - 1], hiWins = lastW.hi > lastW.lo, loWins = lastW.lo > lastW.hi;
  let run = 0;
  for (let u = wk.length - 1; u >= 0 && (hiWins ? wk[u].hi > wk[u].lo : loWins ? wk[u].lo > wk[u].hi : false); u--) run++;
  const n = lastW.b - lastW.a + 1;
  return { h4: h, l4: l, rest: (run >= 2 ? `; ${hiWins ? "highs have outnumbered lows" : "lows have outnumbered highs"} for ${run} weeks running` : "") + "."
    + (n < 5 ? ` The last bar is the week so far (${n} session${n > 1 ? "s" : ""}).` : "") };
}

export const SIZE_WORD: Record<BreadthSize["band"], string> = { large: "Large caps", mid: "Mid caps", small: "Small caps", micro: "Micro caps" };

/** Month ticks on the x axis: the first session of each month; January carries the year. */
export function monthTicks(days: BreadthDay[]): { i: number; label: string }[] {
  const out: { i: number; label: string }[] = [];
  for (let i = 1; i < days.length; i++) if (days[i].d.slice(5, 7) !== days[i - 1].d.slice(5, 7)) out.push({ i, label: MON[+days[i].d.slice(5, 7) - 1] + (days[i].d.slice(5, 7) === "01" ? ` ${days[i].d.slice(0, 4)}` : "") });
  return out;
}
