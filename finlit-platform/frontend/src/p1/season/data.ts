// Task #621, pack 03 (Seasonality and cycles): the answers of /api/markets/seasonality, /seasonality/rank and /cycles (backend/finlit/seasonality.py)
// and the small helpers the page and its charts share. Every figure comes from the server; nothing here is sample data.
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { apiGet } from "../../lib/api";
import { MINUS } from "../../lib/format";

export type Month = { y: number; m: number; pct: number };
export type Stat = { m: number; avg: number | null; up: number; n: number; min: number | null; max: number | null };
export type Series = { code: string; name: string; group: "B" | "S" | "T"; first_month: string; months: Month[]; so_far: (Month & { to: string }) | null;
  stats: Stat[]; year_moves: Record<string, number | null> };
export type ListItem = { code: string; name: string; group: "B" | "S" | "T"; first_month: string; full_years: number };
export type SeasonAnswer = { indices: Series[]; list: ListItem[]; years: number[]; as_of: string; source: string; groups: Record<string, string> };
export type RankRow = { code: string; name: string; group: "B" | "S" | "T"; avg: number | null; gap_vs_nifty500: number | null; years_ahead: number; years: number };
export type RankAnswer = { month: number; years: number[]; nifty500_avg: number | null; rows: RankRow[]; calendar: { code: string; name: string; gaps: (number | null)[] }[]; as_of: string; source: string };
export type CycleRow = { code: string; name: string; group: "B" | "S" | "T"; year_ranks: Record<string, { rank: number; pct: number; of: number }>; rel12: { month: string; pts: number }[] };
export type CycleAnswer = { years: string[]; current: string; nifty500: Record<string, number | null>; rows: CycleRow[]; as_of: string; source: string };

export const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const MONL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const GROUPS: Record<string, string> = { B: "Broad market", S: "Sectors", T: "Themes" };
export const QUICK = ["NIF50", "NIFBAN", "NIFMID100", "NIFSMA100", "NIFIT", "NIFPHA", "NIFAUT", "NIFMET"];

const opts = { staleTime: 10 * 60_000, retry: 1, placeholderData: keepPreviousData } as const;
export const useSeason = (codes: string[]) => useQuery({ queryKey: ["p1-season", codes.join(",")], queryFn: () => apiGet<SeasonAnswer>(`/api/markets/seasonality?codes=${codes.map(encodeURIComponent).join(",")}`), ...opts });
export const useRank = (month: number, on = true) => useQuery({ queryKey: ["p1-season-rank", month], queryFn: () => apiGet<RankAnswer>(`/api/markets/seasonality/rank?month=${month}`), enabled: on, ...opts });
export const useCycles = (on = true) => useQuery({ queryKey: ["p1-cycles"], queryFn: () => apiGet<CycleAnswer>("/api/markets/cycles"), enabled: on, ...opts });

/** A signed figure at `d` places: no sign on a figure that rounds to zero (never "−0.0"). */
function signed(v: number | null | undefined, d: number, unit: string) {
  if (v == null || !Number.isFinite(v)) return "—";
  const t = Math.abs(v).toFixed(d);
  return (Number(t) === 0 ? "" : v > 0 ? "+" : MINUS) + t + unit;
}
/** "+3.1%", "−2.5%" (a true minus), "—" for none. */
export const pc = (v: number | null | undefined, d = 1) => signed(v, d, "%");
/** "+2.4 pts", "−1.0 pts". */
export const pts = (v: number | null | undefined, d = 1) => signed(v, d, " pts");
export const tone = (v: number | null | undefined) => (v == null ? "" : v > 0 ? "p1m-up" : v < 0 ? "p1m-dn" : "");
/** A heat cell's background: green for a rise, red for a fall, stronger with the size of the move (`scale`: the move that reaches full strength). */
export const heat = (v: number | null | undefined, scale = 8) => {
  if (v == null) return "var(--s2)";
  const a = Math.round((Math.min(Math.abs(v) / scale, 1) * 0.55 + 0.07) * 100);
  // task #660 (team add-on, 3): --p1-heat scales the strength per theme (dark: 0.8, so light text keeps 5:1 on the strongest cell; season.css)
  return `color-mix(in srgb, ${v >= 0 ? "var(--gain)" : "var(--loss)"} calc(${a}% * var(--p1-heat, 1)), var(--s1))`;
};
/** "9 Dec 2026" from "2026-12-09". */
export const day = (iso: string) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${MON[m - 1]} ${y}`; };
/** The value of one month of a series, or null. */
export const val = (s: Series, y: number, m: number) => s.months.find((x) => x.y === y && x.m === m)?.pct ?? (s.so_far && s.so_far.y === y && s.so_far.m === m ? s.so_far.pct : null);
/** The year an index's history starts in, when it has fewer full years than the page ("since 2024"). */
export const sinceYear = (x: ListItem, years: number[]) => (x.full_years < years.length ? Number(x.first_month.slice(0, 4)) : null);
