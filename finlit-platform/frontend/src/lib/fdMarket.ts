// Task #616 (pack 07): 07 The market. Pure helpers for the section: the chart's bars (daily or weekly, from the stored index history, which now keeps each
// day's open, high and low: backend indices.shape_levels), the 50 and 200 EMAs worked out from closes over the whole stored history, the ranges and why
// a range is off, the stats row (period high, low, from the low, change, below the high), the indices table and its sort, and the breadth box (rising,
// unchanged, falling; the index's weighted move against the average member; what it adds up to). Describes the market; never advice.
import { emaSeries } from "../components/screener/chartPanelParts";
import type { IndexRow } from "./indices";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type LevelRow = { d: string; c: number; o?: number; h?: number; l?: number };
export type MBar = { t: string; o: number | null; h: number | null; l: number | null; c: number; e50: number | null; e200: number | null };
export type Range = "1M" | "3M" | "6M" | "1Y" | "3Y" | "5Y";
export const RANGES: readonly Range[] = ["1M", "3M", "6M", "1Y", "3Y", "5Y"];   // task #748 P4 (01 §06): 3M added
const MONTHS: Record<Range, number> = { "1M": 1, "3M": 3, "6M": 6, "1Y": 12, "3Y": 36, "5Y": 60 };
export const CHART_IX = [{ code: "NIF50", label: "Nifty 50" }, { code: "SNSXSENSEX", label: "Sensex" }] as const;
export type ChartIx = (typeof CHART_IX)[number]["code"];

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const dmy = (d: string) => `${+d.slice(8, 10)} ${MON[+d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
export const dm = (d: string) => `${+d.slice(8, 10)} ${MON[+d.slice(5, 7) - 1]}`;
const monday = (d: string) => { const x = new Date(d + "T00:00:00Z"); return new Date(x.getTime() - ((x.getUTCDay() + 6) % 7) * 864e5).toISOString().slice(0, 10); };

/** Weekly bars: first open, highest high, lowest low, last close, dated on the week's last trading day. A week with a day lacking open/high/low has none. */
export function weekly(rows: readonly LevelRow[]): LevelRow[] {
  const out: LevelRow[] = []; let key = "";
  for (const r of rows) {
    const k = monday(r.d), w = out[out.length - 1];
    if (k === key && w) {
      const both = w.o != null && r.o != null && r.h != null && r.l != null && w.h != null && w.l != null;
      out[out.length - 1] = both ? { d: r.d, c: r.c, o: w.o, h: Math.max(w.h as number, r.h as number), l: Math.min(w.l as number, r.l as number) } : { d: r.d, c: r.c };
    } else { key = k; out.push({ ...r }); }
  }
  return out;
}

/** The bars with their 50 and 200 EMAs, worked out on the whole stored history (so the 200 line has its history behind it on a short range). */
export function withEmas(rows: readonly LevelRow[]): MBar[] {
  const cs = rows.map((r) => r.c), e50 = emaSeries(cs, 50), e200 = emaSeries(cs, 200);
  return rows.map((r, i) => ({ t: r.d, o: r.o ?? null, h: r.h ?? null, l: r.l ?? null, c: r.c, e50: e50[i], e200: e200[i] }));
}

/** The first day a range shows: its months back from the last stored day. */
export const rangeStart = (last: string, r: Range) => { const d = new Date(last + "T00:00:00Z"); d.setUTCMonth(d.getUTCMonth() - MONTHS[r]); return d.toISOString().slice(0, 10); };
/** Why a range is off, or null: the stored history must reach back to its start (a week's grace). */
export function rangeOff(r: Range, from: string | null, to: string | null, name: string): string | null {
  if (!from || !to) return "No history stored yet";
  const start = rangeStart(to, r), grace = new Date(start + "T00:00:00Z"); grace.setUTCDate(grace.getUTCDate() + 7);
  return from > grace.toISOString().slice(0, 10) ? `FinLit's stored ${name} history starts on ${dmy(from)}` : null;   // task #748 P4: the pack's words
}
export const inRange = <T extends { t: string }>(bars: readonly T[], r: Range): T[] => (bars.length ? bars.filter((b) => b.t >= rangeStart(bars[bars.length - 1].t, r)) : []);
/** Task #748 P4 (01 §06 C54): today's live bar from the index feed, appended to the stored history when the feed is ahead of it. */
export function withLive(rows: readonly LevelRow[], live: Pick<IndexRow, "date" | "close" | "open" | "high" | "low"> | undefined): LevelRow[] {
  const last = rows[rows.length - 1];
  if (!live?.date || live.close == null || !last || live.date <= last.d) return [...rows];
  const ohlc = live.open != null && live.high != null && live.low != null;
  if (ohlc) return [...rows, { d: live.date, c: live.close, o: live.open as number, h: live.high as number, l: live.low as number }];
  // a close without its open, high and low would turn a candle chart into a line, so it is added only to a closes-only history
  return last.o == null ? [...rows, { d: live.date, c: live.close }] : [...rows];
}
/** Candles or bars need each day's open, high and low; a range where any is missing draws a line. */
export const hasOhlc = (bars: readonly MBar[]) => bars.length > 0 && bars.every((b) => b.o != null && b.h != null && b.l != null);

export type Stats = { high: number; low: number; fromLow: number; change: number; belowHigh: number; first: string; last: string };
/** Period high and low (from the day's high and low where stored, else closes), the rise from the low, the change over the period and the gap below the high. */
export function stats(bars: readonly MBar[]): Stats | null {
  if (bars.length < 2) return null;
  const hi = Math.max(...bars.map((b) => b.h ?? b.c)), lo = Math.min(...bars.map((b) => b.l ?? b.c)), last = bars[bars.length - 1].c, first = bars[0].c;
  return { high: hi, low: lo, fromLow: (last / lo - 1) * 100, change: (last / first - 1) * 100, belowHigh: (last / hi - 1) * 100, first: bars[0].t, last: bars[bars.length - 1].t };
}
/** The change over the last N months from the stored closes (1M, 6M, 1Y in the chart's head), or null when the history is shorter. */
export function changeOver(bars: readonly MBar[], r: Range): number | null {
  if (bars.length < 2) return null;
  const start = rangeStart(bars[bars.length - 1].t, r), i = bars.findIndex((b) => b.t >= start);
  if (i <= 0 && bars[0].t > start) return null;
  return (bars[bars.length - 1].c / bars[Math.max(0, i)].c - 1) * 100;
}

/** The seven indices of the table, in the pack's order, with the names the table shows. */
export const TABLE = [["NIF50", "Nifty 50"], ["SNSXSENSEX", "Sensex"], ["NIFBAN", "Nifty Bank"], ["NIFMID100", "Nifty Midcap 100"], ["NIFSMA100", "Nifty Smallcap 100"],
  ["NIFIT", "Nifty IT"], ["INDVIX", "India VIX"]] as const;
export type TRow = { code: string; name: string; close: number | null; pct: number | null; date: string | null };
export type TSort = { k: "name" | "close" | "pct" | null; dir: 1 | -1 };
export function tableRows(items: readonly IndexRow[] | undefined): TRow[] {
  const by = new Map((items ?? []).map((x) => [x.code, x]));
  return TABLE.map(([code, name]) => { const x = by.get(code); return { code, name, close: x?.close ?? null, pct: x?.changePct ?? null, date: x?.date ?? null }; });
}
/** Sorted by a heading; the pack's order with no heading chosen. Blanks go last either way. */
export function sortRows(rows: readonly TRow[], s: TSort): TRow[] {
  if (!s.k) return [...rows];
  const k = s.k;
  return [...rows].sort((a, b) => {
    if (k === "name") return a.name.localeCompare(b.name) * s.dir;
    const x = a[k], y = b[k];
    if (x == null || y == null) return x == null ? (y == null ? 0 : 1) : -1;
    return (x - y) * s.dir;
  });
}
export const nextSort = (s: TSort, k: NonNullable<TSort["k"]>): TSort => (s.k !== k ? { k, dir: k === "name" ? 1 : -1 } : s.dir === (k === "name" ? 1 : -1) ? { k, dir: (k === "name" ? -1 : 1) } : { k: null, dir: 1 });

export type Breadth = { n: number; up: number; flat: number; down: number; weighted: number | null; average: number | null; words: string };
type St = { price?: number | null; change_pct?: number | null; market_cap?: number | null };
/** Rising, unchanged and falling among the companies with a price and a move; the index's way of moving (by market cap) against the typical member (median). */
export function breadth(stocks: readonly St[]): Breadth {
  const s = stocks.filter((x) => (x.price ?? 0) > 0 && x.change_pct != null);
  const up = s.filter((x) => (x.change_pct as number) > 0).length, down = s.filter((x) => (x.change_pct as number) < 0).length;
  // task #748 P4 (07 options): size-weighted over companies above ₹100 Cr (market_cap is in ₹ crore)
  const w = s.filter((x) => (x.market_cap ?? 0) >= 100), tw = w.reduce((a, x) => a + (x.market_cap as number), 0);
  const weighted = tw > 0 ? w.reduce((a, x) => a + (x.change_pct as number) * (x.market_cap as number), 0) / tw : null;
  // the typical member: the median move (a plain average is pulled far off by a few thin stocks that jump 20% on a small trade)
  const mv = s.map((x) => x.change_pct as number).sort((a, b) => a - b), mid = mv.length >> 1;
  const average = mv.length ? (mv.length % 2 ? mv[mid] : (mv[mid - 1] + mv[mid]) / 2) : null;
  return { n: s.length, up, flat: s.length - up - down, down, weighted, average, words: addsUp(weighted, up, down) };
}
/** "What it adds up to", from the weighted move and the count of risers and fallers. */
export function addsUp(weighted: number | null, up: number, down: number): string {
  if (weighted == null || up + down === 0) return "not enough moves to say";
  if (weighted > 0 && down > up) return "a top-heavy market: big companies lifted it; most stocks fell";
  if (weighted < 0 && up > down) return "big companies pulled it down; most stocks rose";
  if (weighted > 0) return "a broad rise: big companies and most stocks rose";
  if (weighted < 0) return "a broad fall: big companies and most stocks fell";
  return "a flat day";
}
export const pct = (v: number | null | undefined, d = 2) => (v == null || !isFinite(v) ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(d)}%`);
export const lvl = (v: number | null | undefined) => (v == null ? "–" : v.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
export const lvl0 = (v: number | null | undefined) => (v == null ? "–" : Math.round(v).toLocaleString("en-IN"));

/** An index's stored daily history (5 years), asked ONCE for the whole dashboard: The market's chart, the Nifty 50 tile's sparkline and Your money's
 *  "Nifty 50 1 year" all read this one query (task #748 rework, 17 Dec 2026: the same history went out under two addresses and three keys). */
export type IndexLevelsRow = { d: string; c: number; o?: number; h?: number; l?: number };
export type IndexLevels = { code: string; name: string; rows: IndexLevelsRow[]; from: string | null; to: string | null };
export const indexLevelsQuery = (code: string) => ({
  queryKey: ["index-levels", code, 5] as const, queryFn: () => apiGet<IndexLevels>(`/api/indices/${encodeURIComponent(code)}/history?years=5`),
  staleTime: 600_000, retry: (n: number, e: ApiError) => e.status >= 500 && n < 1,
});
export const useIndexLevels = (code: string) => useQuery<IndexLevels, ApiError>({ ...indexLevelsQuery(code), placeholderData: keepPreviousData });
/** The closes only (oldest first). */
export const useIndexCloses = (code: string) => useQuery<IndexLevels, ApiError, IndexLevelsRow[]>({ ...indexLevelsQuery(code), select: (r) => r.rows });

/** The one note on India VIX, on the Dashboard and Markets today (task #660, 27 Dec 2026, A9). */
export const VIX_NOTE = "India's fear gauge: expected Nifty swing over the next 30 days.";
