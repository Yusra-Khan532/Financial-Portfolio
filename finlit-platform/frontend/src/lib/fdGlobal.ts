// Task #616 (pack 10): Global markets on the dashboard. Pure functions over GET /api/global-markets (the world data store, components/dashboard/
// GlobalMarkets): the region tiles' average day move, the line under the title ("3 of 7 open now · 9 overseas indices at their last close: 7 down, 2 up"), each index row's
// place line ("New York · closed · close of 9 Dec"), the sort of the region's table, the two boxes (commodities; currency and yields) and the chip's time.
// A row without a figure keeps its reason; nothing is estimated. Describes past moves; never advice.
import type { GmData, GmRow } from "../components/dashboard/GlobalMarkets";
import { MINUS, nf } from "./format";
import { level } from "./worldRows";

export const REGIONS = ["US", "Europe", "Asia"] as const;
/** Task #748 (pack 01 §10): the five tabs, `US −1.1% | Europe −0.1% | Asia +0.8% | Commodities | Currency & yields` (the regions carry their average). */
export const TABS = ["US", "Europe", "Asia", "Commodities", "Currency and yields"] as const;
export type Region = (typeof TABS)[number];
export const tabLabel = (g: Region) => (g === "Currency and yields" ? "Currency & yields" : g);
export const isRegion = (v: unknown): v is Region => typeof v === "string" && (TABS as readonly string[]).includes(v);
/** A feed is stale when its last figure is more than 4 days before today (the pack: Brent and WTI last updated 8 Dec are greyed, their day move a dash). */
export function isStale(r: Pick<GmRow, "last" | "as_of" | "asOf">, today: string): boolean {
  const when = r.as_of ?? r.asOf;
  if (r.last == null || !when) return false;
  return (Date.parse(today) - Date.parse(when.slice(0, 10))) / 864e5 > 4;
}
/** The line under a row's name: an index's place line; a commodity or rate its date ("Close of 15 Dec"), crude from futures "Front-month futures ·
 *  16 Dec · Yahoo Finance"; a stale feed "stale · last updated 8 Dec". */
export function rowLine(r: GmRow, today: string): string {
  const when = r.as_of ?? r.asOf;
  if (isStale(r, today) && when) return `stale · last updated ${dm(when)}`;
  if (r.group === "US" || r.group === "Europe" || r.group === "Asia") return placeLine(r);
  if (r.last == null) return r.why ?? "No figure from the source";
  // task 748 D-03: crude from the front-month futures, delayed during the day: dated, not called a close
  if (r.instrument) return ["Front-month futures", when ? dm(when) : "", r.source ?? ""].filter(Boolean).join(" · ");
  return [when ? `Close of ${dm(when)}` : "", r.source ?? ""].filter(Boolean).join(" · ");
}

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const dm = (iso: string) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]}`;

/** A move: "+0.06%", "−2.37%"; a yield's in points ("+0.01 pts"); a dash when there is none. */
export const mv = (v: number | null | undefined, unit: string): string =>
  v == null ? MINUS : `${v > 0 ? "+" : v < 0 ? MINUS : ""}${nf(Math.abs(v), 2)}${unit === "%" ? " pts" : "%"}`;
/** A tab's region average to one decimal, halves away from zero: "−1.1%", "+0.8%". */
export const mv1 = (v: number): string => { const a = Math.round(Math.abs(v) * 10 + 1e-9) / 10; return `${a === 0 ? "" : v > 0 ? "+" : MINUS}${a.toFixed(1)}%`; };
export const tone = (v: number | null | undefined) => (v == null || v === 0 ? undefined : v > 0 ? "fd-up" : "fd-dn");

/** The region's rows (its indices, in the answer's order). */
export const regionRows = (d: Pick<GmData, "rows"> | undefined, g: Region): GmRow[] => (d?.rows ?? []).filter((r) => r.group === g);

/** A region tile's figure: the plain average of its indices' day moves (those with a figure), to 2 decimals; null when none has one. */
export function regionAvg(rows: readonly GmRow[]): number | null {
  const xs = rows.map((r) => r.d1).filter((v): v is number => typeof v === "number");
  return xs.length ? Math.round((xs.reduce((a, v) => a + v, 0) / xs.length) * 100) / 100 : null;
}

/** The line under the title: "3 of 7 open now · 9 overseas indices at their last close: 7 down, 2 up" (the server's own count). */
export function globalLine(d: Pick<GmData, "summary"> | undefined): string {
  const s = d?.summary;
  if (!s) return "US, Europe, Asia, commodities and currency";
  const parts = [s.down ? `${s.down} down` : "", s.up ? `${s.up} up` : ""].filter(Boolean).join(", ");
  // Task #616 rework (11 Dec 2026): the figures are each source's last daily close, so the moves are said to be at the close (the team saw "3 of 7 open"
  // beside US figures dated the day before and read them as live).
  return `${s.open} of ${s.markets} open now · ${s.indices} overseas ${s.indices === 1 ? "index" : "indices"} at their last close${parts ? `: ${parts}` : ""}`;
}

/** The chip: the time in India the figures were read ("15:16 IST"). */
export const chip = (d: Pick<GmData, "asOfIst"> | undefined): string | null => (d?.asOfIst ? `${d.asOfIst} IST` : null);

/** Under an index's name: "New York · closed · close of 9 Dec", "London · open now · figure is the 10 Dec close · via ISF fund"; a row without a figure
 *  gives its reason. Task #616 rework: every figure is a daily close, so an open market says its figure is the last close, not a live level. */
export function placeLine(r: GmRow): string {
  if (r.last == null) return r.why ?? "No figure from the source";
  const when = r.as_of ?? r.asOf, open = !!r.place?.open;
  const date = when ? (open ? `figure is the ${dm(when)} close` : `close of ${dm(when)}`) : "";
  return [r.place?.city, r.place ? (open ? "open now" : "closed") : "", date, r.tracker ? `via ${r.tracker.code} fund` : ""].filter(Boolean).join(" · ");
}

/** A row's hover line: "1 month ago 7,541.40 on 10 Nov · now 7,258.07" (the first and last points of its 1-month line). */
export function monthLine(r: GmRow): string | null {
  if (r.last == null || r.line.length < 2) return null;
  const [d0, v0] = r.line[0];
  return `1 month ago ${level({ last: v0, unit: r.unit })} on ${dm(d0)} · now ${level(r)}`;
}

export type SortKey = "name" | "last" | "d1" | "w1" | "m1";
export type Sort = { key: SortKey; dir: "asc" | "desc" } | null;
/** The region's table sorted by a heading; a row without a figure stays last either way. No sort keeps the answer's order. */
export function sortRows(rows: readonly GmRow[], s: Sort): GmRow[] {
  if (!s) return [...rows];
  const val = (r: GmRow) => (s.key === "name" ? r.label : s.key === "last" ? r.last : r[s.key]);
  const k = s.dir === "asc" ? 1 : -1;
  return [...rows].sort((a, b) => {
    const x = val(a), y = val(b);
    if (x == null || y == null) return x == null && y == null ? 0 : x == null ? 1 : -1;
    return typeof x === "string" ? k * x.localeCompare(y as string) : k * ((x as number) - (y as number));
  });
}
/** A heading's next sort: first press sorts high to low (names A to Z), the second reverses it. */
export function nextSort(cur: Sort, key: SortKey): Sort {
  const first = key === "name" ? "asc" : "desc";
  if (!cur || cur.key !== key) return { key, dir: first };
  return { key, dir: cur.dir === "asc" ? "desc" : "asc" };
}

/** Short names in the two boxes. The rupee row is rupees per US dollar, so a rise is a weaker rupee: it is named so, never "Rupee +x%". */
const SHORT: Record<string, string> = { gold: "Gold", brent: "Brent", wti: "WTI", usdinr: "₹ per $", dxy: "Dollar index", eurusd: "Euro", us10y: "US 10Y", us2y: "US 2Y" };
export type BoxItem = { key: string; name: string; move: string; tone: string | undefined; title: string };
/** One box's items (Commodities, or Currency and yields): each row's day move, its figure and date in the title; a row without a figure says why. */
export function boxItems(d: Pick<GmData, "rows"> | undefined, group: "Commodities" | "Currency and yields"): BoxItem[] {
  return (d?.rows ?? []).filter((r) => r.group === group).map((r) => {
    const when = r.as_of ?? r.asOf;
    return { key: r.key, name: SHORT[r.key] ?? r.label, move: r.last == null ? MINUS : mv(r.d1, r.unit), tone: r.last == null ? undefined : tone(r.d1),
      title: r.last == null ? `${r.label}: ${r.why ?? "no figure from the source"}` : `${r.label}: ${level(r)}${when ? ` on ${dm(when)}` : ""}${r.source ? ` · ${r.source}` : ""}` };
  });
}

/** The 1-month line as an SVG path in a w×h box (oldest on the left); null with fewer than two points. */
export function sparkPath(line: readonly [string, number][], w = 88, h = 26): string | null {
  if (line.length < 2) return null;
  const ys = line.map(([, v]) => v), lo = Math.min(...ys), hi = Math.max(...ys), span = hi - lo || 1;
  return ys.map((v, i) => `${i ? "L" : "M"}${((i / (ys.length - 1)) * (w - 2) + 1).toFixed(1)} ${(h - 2 - ((v - lo) / span) * (h - 4)).toFixed(1)}`).join("");
}
