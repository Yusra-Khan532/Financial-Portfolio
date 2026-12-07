// FinLit's computed gauges (Global Desk Part 26, task #581; docs/WORLD.md, decisions D45-D48). Backend: finlit/world/gauges.py (the formulas)
// and finlit/world/gauges_api.py (GET /api/world/gauges, GET /api/world/gauges/{id}). Each gauge is worked out by FinLit from named public
// sources and saved with its inputs, so any day can be checked by hand. A blank gauge carries the reason (`why`); nothing is filled in.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export interface GaugeSource { id: string; name: string; attribution?: string | null; url?: string | null }
/** The latest day's inputs worked through: each input in words, the sum written out, and lines shown beside the figure. */
export interface GaugeExplain { rows: [string, string][]; sum: string | null; lines: string[]; value: number | null; why: string | null }
export interface GaugeHead {
  id: string; label: string; line: string; unit: string; version: number; formula: string; cadence: string; method: string[];
  credit: string; sourceIds: string[]; sources: GaugeSource[]; methodUrl: string;
}
export interface Gauge extends GaugeHead {
  value: number | null; why?: string | null; asOf?: string; computedAt?: string; change?: number | null; prevDate?: string | null;
  explain?: GaugeExplain; complete?: boolean; note?: string;
}
export interface PlannedGauge { id: string; label: string; why: string }
export interface GaugeBoard { gauges: Gauge[]; planned: PlannedGauge[]; disclaimer: string; ran: string | null; builtAt: string }
export interface GaugeDay { date: string; version: number; value: number; credit: string; computedAt: string; explain: GaugeExplain | null; sources: string[] }
export interface GaugeDetail extends GaugeHead { history: { date: string; version: number; value: number }[]; day: GaugeDay | null; disclaimer: string }

export const useGauges = () => useQuery<GaugeBoard, ApiError>({
  queryKey: ["world", "gauges"], queryFn: () => apiGet<GaugeBoard>("/api/world/gauges"), staleTime: 5 * 60_000,
});
/** One gauge's history and one day's inputs (the newest, or `day` as YYYY-MM-DD), fetched only once the reader opens it. */
export const useGauge = (id: string, enabled = true, day = "") => useQuery<GaugeDetail, ApiError>({
  queryKey: ["world", "gauges", id, day],
  queryFn: () => apiGet<GaugeDetail>(`/api/world/gauges/${encodeURIComponent(id)}` + (day ? `?date=${encodeURIComponent(day)}` : "")),
  staleTime: 5 * 60_000, enabled, placeholderData: (prev) => prev,
});

/** Gauges whose sign carries meaning (a rise or a fall, a premium or a discount, a US lead or a lag) are written with + or −. */
const SIGNED = new Set(["overnight_india", "adr_premium", "dollar"]);
/** Monthly gauges are dated by their month ("Nov 2026"), the rest by their day ("4 Dec 2026"). */
const MONTHLY = new Set(["import_basket"]);
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DIGITS: Record<string, number> = { shipping_stress: 1 };

/** "2026-12-04" -> "4 Dec 2026", or "Nov 2026" for a monthly gauge. Read as a calendar day, never moved by the reader's time zone. */
export function gaugeDate(iso: string | null | undefined, monthly = false): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  if (!m) return "";
  const mon = MONTHS[Number(m[2]) - 1];
  return monthly ? `${mon} ${m[1]}` : `${Number(m[3])} ${mon} ${m[1]}`;
}
export const isMonthly = (g: Pick<GaugeHead, "id">) => MONTHLY.has(g.id);

const minus = (s: string) => s.replace("-", "−");
function fixed(n: number, d: number): string { return minus(n.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d })); }

/** The figure with its unit: "+0.39%", "1.30 points", "128.24", "30.3%", "16.78% a year"; a dash when there is no figure. */
export function gaugeValue(g: Pick<GaugeHead, "id" | "unit">, v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return "—";
  const d = DIGITS[g.id] ?? 2;
  const body = (SIGNED.has(g.id) && v > 0 ? "+" : "") + fixed(v, d);
  if (g.unit === "%") return body + "%";
  if (g.unit === "% a year") return body + "% a year";
  if (g.unit === "points") return body + " points";
  return body;
}

/** The change from the figure before, in the gauge's own terms: percentage points for a % gauge, points for an index. */
export function gaugeChange(g: Gauge): string | null {
  if (g.change == null || !Number.isFinite(g.change) || !g.prevDate) return null;
  const d = DIGITS[g.id] ?? 2;
  const n = (g.change > 0 ? "+" : "") + fixed(g.change, d);
  const unit = g.unit === "index" ? "" : Math.abs(g.change) === 1 ? " point" : " points";
  return `${n}${unit} since ${gaugeDate(g.prevDate, isMonthly(g))}`;
}

/** Up, down or flat, for the change's arrow (a word goes with it, so colour is never the only sign). */
export function changeTone(c: number | null | undefined): "up" | "down" | "flat" {
  if (c == null || Math.abs(c) < 1e-9) return "flat";
  return c > 0 ? "up" : "down";
}
