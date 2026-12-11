// The economic calendar (/world/calendar; Global Desk Part 8, docs/WORLD.md D49-D52, task #582; backend finlit/world/calendar.py and
// calendar_api.py). What is released or decided in India and the world, when (in IST), what it came in at, what was expected and how it can reach
// India; plus the business-survey, policy-meeting and world macro tiles. Behind the world_desk switch for members (the server answers 403
// "desk_closed" until the owner turns it on); administrators always see it. Every value carries its source and as-of; a blank carries its reason.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type Importance = 1 | 2 | 3;
export interface Forecast { value: string; kind: "consensus" | "nowcast" | "survey"; label: string; source: string; asOf: string | null; url: string | null }
export interface CalEvent {
  id: number; key: string; country: string; countryName: string; code: string | null; title: string; at: string; day: string; ist: string;
  time: string | null; allDay: boolean; timeNote: string | null; importance: Importance; importanceLabel: string; category: string; categoryLabel: string;
  driver: string | null; driverName: string | null; driverHref: string | null; eventType: string | null; angle: string | null; angleWhy: string | null;
  actual: string | null; actualWhy: string | null; prior: string | null; priorWhy: string | null; forecast: Forecast | null; forecastWhy: string | null;
  surprise: { against: "consensus" | "prior"; diff: number; text: string } | null; valuesSource: string | null; valuesAt: string | null;
  priorSource?: string | null;   // task #654: the prior came from another calendar than the row's other figures (the stand-in filling a blank)
  source: { id: string; name: string; url: string | null; credit: string | null }; status: "scheduled" | "released" | "cancelled"; edited: boolean; note: string | null;
}
export interface PmiItem {
  code: string; label: string; title?: string; value: string | null; prior?: string | null; change?: number | null; side?: string | null; released?: string;
  source?: string; credit?: string; points?: [string, number][]; why: string | null;
}
export interface PolicyItem {
  code: string; country: string; title: string; source: string; next: { at: string; ist: string; note: string | null } | null; nextWhy: string | null;
  last: { value: string; prior: string | null; ist: string; source: string } | null; lastWhy: string | null;
}
export interface MacroTile {
  key: string; label: string; unit: string; value: number | null; asOf: string | null; d1: number | null; w1: number | null; line: [string, number][];
  source: string | null; delay: string | null; credit: string | null; why: string | null; driver: string; driverName: string | null; driverHref: string; angle: string;
}
export interface CalSource { id: string; name: string; credit: string; url: string; state: "ok" | "waiting" | "failing" | "off"; lastSuccess: string | null }
export interface CalendarView {
  from: string; to: string; today: string; events: CalEvent[]; countries: { code: string; name: string; n: number }[]; focus: string[];
  categories: { id: string; name: string }[]; importance: { id: number; name: string }[];
  tiles: { pmi: { items: PmiItem[]; note: string }; policy: { items: PolicyItem[]; fedOdds: { label: string; source: string; url: string; note: string } }; macro: MacroTile[] };
  sources: CalSource[]; ran: string | null; fullAt: string | null; fullBy?: string | null; problems: string[]; timeNote: string; disclaimer: string; builtAt: string;
}
export interface Marker { id: number; day: string; ist: string; country: string; title: string; importance: Importance; actual: string | null; driver: string | null }

const opts = { staleTime: 2 * 60_000, retry: (n: number, e: ApiError) => e?.status !== 403 && e?.status !== 400 && n < 2 };
const qs = (from: string, to: string) => { const p = new URLSearchParams(); if (from) p.set("from", from); if (to) p.set("to", to); const s = p.toString(); return s ? `?${s}` : ""; };

export const useCalendar = (from: string, to: string, on = true) => useQuery<CalendarView, ApiError>({
  queryKey: ["world", "calendar", from, to], queryFn: () => apiGet<CalendarView>(`/api/world/calendar${qs(from, to)}`), enabled: on, ...opts,
});
export const useMarkers = (from: string, to: string, on = true) => useQuery<{ markers: Marker[] }, ApiError>({
  queryKey: ["world", "calendar-markers", from, to], queryFn: () => apiGet<{ markers: Marker[] }>(`/api/world/calendar/markers${qs(from, to)}&min=3`),
  enabled: on && !!from && !!to, ...opts, staleTime: 10 * 60_000,
});

// ------------------------------------------------------------------------------------------------ pure helpers (tests: worldCalendar.test.ts)
/** The page's filters, read from the address (so a view can be shared and Back works). */
export interface CalFilter { countries: string[]; min: 1 | 2 | 3; category: string; view: "list" | "week"; from: string }
const ISO = /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/;
export function readFilter(p: URLSearchParams): CalFilter {
  const min = Number(p.get("min"));
  return {
    countries: (p.get("c") || "").split(",").map((x) => x.trim().toUpperCase()).filter((x) => /^[A-Z]{2}$/.test(x)),
    min: (min === 1 || min === 3 ? min : 2) as 1 | 2 | 3,     // by default the releases FinLit rates medium or high for India
    category: p.get("cat") || "",
    view: p.get("view") === "week" ? "week" : "list",
    from: ISO.test(p.get("from") || "") ? p.get("from")! : "",
  };
}

/** The events a filter keeps. "OT" (Other) keeps every country outside the focus list. */
export function filterEvents(all: CalEvent[], f: CalFilter, focus: string[]): CalEvent[] {
  const pick = new Set(f.countries);
  const other = pick.has("OT");
  return all.filter((e) => e.importance >= f.min && (!f.category || e.category === f.category)
    && (!pick.size || pick.has(e.country) || (other && !focus.includes(e.country))));
}

/** Events grouped by their IST day, in day order (each day keeps the server's order: time, then importance). */
export function byDay(list: CalEvent[]): [string, CalEvent[]][] {
  const m = new Map<string, CalEvent[]>();
  for (const e of list) { const a = m.get(e.day); if (a) a.push(e); else m.set(e.day, [e]); }
  return [...m.entries()].sort((a, b) => (a[0] < b[0] ? -1 : 1));
}

const addDays = (iso: string, n: number) => { const d = new Date(iso + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
export { addDays };

/** The Monday of the week holding a day (the week view's first column). */
export function mondayOf(iso: string): string {
  const d = new Date(iso + "T00:00:00Z");
  return addDays(iso, -((d.getUTCDay() + 6) % 7));
}

/** The seven days of a week from its Monday. */
export const weekOf = (monday: string) => Array.from({ length: 7 }, (_, i) => addDays(monday, i));

/** The span the page asks the server for: the week view's Monday to Sunday, or the list's window (default: the server's, yesterday + 13 days). */
export function spanOf(f: CalFilter, today: string): { from: string; to: string } {
  if (f.view === "week") { if (!f.from && !today) return { from: "", to: "" }; const m = mondayOf(f.from || today); return { from: m, to: addDays(m, 6) }; }
  return f.from ? { from: f.from, to: addDays(f.from, 14) } : { from: "", to: "" };
}

/** A macro tile's change, in points for a rate and in % for the rest, with its sign. */
export function moveText(v: number | null | undefined, unit: string): string {
  if (v == null) return "";
  const s = v > 0 ? "+" : v < 0 ? "−" : "";
  return unit === "%" ? `${s}${Math.abs(v).toFixed(2)} pts` : `${s}${Math.abs(v).toFixed(2)}%`;
}

/** A macro tile's level as the page writes it. */
export function levelText(v: number | null, unit: string): string {
  if (v == null) return "—";
  if (unit === "%") return `${v.toFixed(2)}%`;
  if (unit === "₹") return `₹${v.toFixed(2)}`;
  if (unit.startsWith("US$")) return `$${v.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
  return v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
}

/** The mark beside an event's importance for India: three, two or one bars, so colour is never the only signal. */
export const IMPORTANCE_MARK: Record<Importance, string> = { 3: "▮▮▮", 2: "▮▮▯", 1: "▮▯▯" };
