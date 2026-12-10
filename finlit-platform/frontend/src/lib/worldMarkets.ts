// The world markets screen (Global Desk Part 7, task #588; docs/WORLD.md, decisions D57-D60). Backend: finlit/world/screen.py (the tiles, their
// sources and the world-screen job) and finlit/world/screen_api.py (GET /api/world/markets, one cached answer for everyone). Each tile carries its
// value, change, source, delay, as-of time or day, what the figure is (index, future, currency ...) and FinLit's one line on how it reaches India; a
// tile without a figure carries the reason (`why`) and shows a dash. Nothing is filled in.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import { MINUS, dateFormat, nf, shownSign } from "./format";
import type { Gauge, PlannedGauge } from "./gauges";

export type MarketState = "open" | "closed" | "unknown" | null;
export interface MarketTile {
  key: string; label: string; tab: string; group: string; unit: string; class: string; instrument?: string | null;
  india: string; driver: string | null; driverUrl: string | null;
  value: number | null; prev?: number | null; d1: number | null; d1Label?: string; w1?: number | null; m1?: number | null; y1?: number | null;
  line?: [string, number][]; state: MarketState;
  source: string | null; sourceId: string | null; sourceName?: string | null; sourceUrl?: string | null; attribution?: string | null;
  historySource?: string; delay: string | null; asOf: string | null; asOfKind?: "time" | "day" | "month";
  extra?: Record<string, unknown>; why: string | null;
  /** a blank tile only: the newest figure FinLit holds that is too old to be current, shown greyed with its age (never as the value) */
  last?: { value: number; asOf: string; source: string; unit: string; ageDays: number } | null;
}
export interface GiftBlock extends MarketTile {
  ageMin: number | null; sessions: string; status: string | null; stale: boolean; vsNiftyWhy?: string;
  proxy?: { label: string; line: string; gauge: Gauge | null; rows: Pick<MarketTile, "key" | "label" | "value" | "unit" | "d1" | "state" | "asOf" | "asOfKind" | "source" | "delay" | "why">[] };
  vsNifty?: { niftyClose: number; niftyDate: string; gap: number; gapPct: number; note: string };
}
export interface AdrRow { adr: string; nse: string; ratio: number; adrClose: number | null; nseClose: number | null; nseDate: string | null; rupees: number | null; premium: number | null; label: string | null }
export interface AdrBlock { date?: string; rupee?: number | null; rows: AdrRow[]; credit: string; why: string | null; note?: string }
export interface EmFigure { year: number; value: number; prev: number | null; prevYear: number | null }
export interface EmRow {
  iso3: string; name: string; indexName: string; indexWhy?: string;
  index: Pick<MarketTile, "key" | "value" | "d1" | "w1" | "m1" | "unit" | "state" | "asOf" | "asOfKind" | "source" | "delay" | "instrument" | "why"> | null;
  growth?: EmFigure; inflation?: EmFigure; currentAccount?: EmFigure; trade?: EmFigure; gdpPerPerson?: EmFigure; reserves?: EmFigure;
}
export interface EmBlock { rows: EmRow[]; indicators: Record<string, { label: string; unit: string }>; at: string | null; line: string; credit: string; why: string | null }
export interface MarketTab { id: string; label: string; line: string }
export interface WorldMarkets {
  tabs: MarketTab[]; tiles: MarketTile[]; gift: GiftBlock; adrs: AdrBlock; gauges: Gauge[]; gaugesPlanned: PlannedGauge[]; em: EmBlock;
  summary: { tiles: number; shown: number; dashes: number; open: number }; credits: string[]; disclaimer: string; ran: string | null; builtAt: string; asOfIst: string;
}

export const useWorldMarkets = () => useQuery<WorldMarkets, ApiError>({
  queryKey: ["world", "markets"], queryFn: () => apiGet<WorldMarkets>("/api/world/markets"), staleTime: 60_000, refetchInterval: 5 * 60_000,
});

/** The figure in its unit: 7,297.07 (an index), $93.05 (a price in dollars), $2.20 (a share or fund under $10), $1.0832 (a dollar rate: a
    currency under 10 keeps four decimals), ₹92.64, ¥160.73, 4.86% (a yield). */
export function tileValue(t: Pick<MarketTile, "value" | "unit"> & { class?: string }): string {
  const v = t.value;
  if (v == null || !Number.isFinite(v)) return "—";
  const small = Math.abs(v) < 10 && t.class === "currency";
  const sign = v < 0 ? MINUS : "";
  if (t.unit === "%") return `${sign}${nf(v, 2)}%`;
  if (t.unit === "pts" || t.unit === "index") return sign + nf(v, 2);
  const d = small ? 4 : 2;
  if (t.unit === "₹") return `${sign}₹${nf(v, d)}`;
  if (t.unit === "¥") return `${sign}¥${nf(v, d)}`;
  if (t.unit === "GBX") return `${sign}${nf(v, 2)}p`;
  if (t.unit === "GBP") return `${sign}£${nf(v, 2)}`;
  if (t.unit.startsWith("US$")) return `${sign}$${nf(v, d)}`;
  return sign + nf(v, d);
}

/** What the unit after the figure says, where the figure itself does not ("per barrel", "per ounce"). */
export function unitWords(unit: string): string {
  const per = unit.split("/")[1];
  return ({ bbl: "a barrel", oz: "an ounce", lb: "a pound", mt: "a tonne", mmBtu: "a million Btu" } as Record<string, string>)[per] ?? "";
}

/** A move: percentage points for a yield ("+0.08 pt"), per cent for everything else ("−1.47%"); a dash without one. No sign when it rounds to zero. */
export function moveText(n: number | null | undefined, unit: string): string {
  if (n == null || !Number.isFinite(n)) return "—";
  const pts = unit === "%";
  const s = shownSign(n, 2);
  return (s > 0 ? "+" : s < 0 ? MINUS : "") + nf(n, 2) + (pts ? " pt" : "%");
}
export const moveTone = (n: number | null | undefined): "up" | "down" | "flat" => (n == null || shownSign(n, 2) === 0 ? "flat" : n > 0 ? "up" : "down");

const IST_TIME = dateFormat({ hour: "numeric", minute: "2-digit" });
const IST_DAY = dateFormat({ day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
const DAY = dateFormat({ day: "numeric", month: "short", year: "numeric" });
const MONTH = dateFormat({ month: "short", year: "numeric" });

/** When the figure is for: "11:46 am IST, 7 Dec" for a price with a time; "4 Dec 2026" for a close; "Nov 2026" for a monthly average. */
export function asOfText(t: Pick<MarketTile, "asOf" | "asOfKind">): string {
  if (!t.asOf) return "";
  if (t.asOfKind === "time") {
    const d = new Date(t.asOf);
    return Number.isNaN(d.getTime()) ? "" : `${IST_TIME.format(d)} IST, ${IST_DAY.format(d)}`;
  }
  const d = new Date(t.asOf.slice(0, 10) + "T00:00:00");
  if (Number.isNaN(d.getTime())) return "";
  return t.asOfKind === "month" ? MONTH.format(d) : DAY.format(d);
}

/** "Yahoo Finance · Delayed 15 min · 11:46 am IST, 7 Dec"; empty for a blank tile. */
export function tileSource(t: Pick<MarketTile, "value" | "source" | "delay" | "asOf" | "asOfKind">): string {
  if (t.value == null || !t.source) return "";
  return [t.source, t.delay, asOfText(t)].filter(Boolean).join(" · ");
}

/** The trading word beside a figure: Trading, Closed, or nothing when the source does not say. */
export const stateText = (s: MarketState): string => (s === "open" ? "Trading" : s === "closed" ? "Closed" : "");

/** The label of the first change: "1 day", "24 h" for crypto (Coinbase's 24-hour move), "1 month" for a monthly average. */
export const d1Label = (t: Pick<MarketTile, "d1Label">) => t.d1Label || "1 day";

/** Tiles of one tab, by their group, in the answer's order. */
export function groupsOf(tiles: MarketTile[], tab: string): [string, MarketTile[]][] {
  const out = new Map<string, MarketTile[]>();
  for (const t of tiles) if (t.tab === tab) out.set(t.group, [...(out.get(t.group) ?? []), t]);
  return [...out];
}

/** A World Bank figure in its unit: "7.6%", "−0.6% of GDP", "US$2,697", "8.9 months". */
export function emValue(f: EmFigure | undefined, unit: string): string {
  if (!f) return "—";
  const sign = f.value < 0 ? MINUS : "";
  if (unit === "US$") return `${sign}US$${nf(f.value, 0)}`;
  if (unit === "months of imports") return `${sign}${nf(f.value, 1)} months`;
  if (unit === "% of GDP") return `${sign}${nf(f.value, 1)}% of GDP`;
  return `${sign}${nf(f.value, 1)}%`;
}
