// Sector heat from world events and the analog explorer (/world/sectors; Global Desk Part 17, docs/WORLD.md D93-D96, task #642). Backend:
// finlit/world/sector_heat.py (the grid) and sector_heat_api.py (GET /api/world/sector-heat?window=24h|7d), plus Part 14b's
// /api/world/analogs and /api/world/events (finlit/world/analogs_api.py). Behind the world_desk switch like every Global Desk page (403
// desk_closed), then the Gold tier like Sector Pulse and Sector Rotation (403 plan_required). An exposure map, not a forecast: intensity is
// coverage plus the size of a market move, never a direction, and nothing on the page is ordered by a figure.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type HeatWindow = "24h" | "7d";
export const WINDOWS: { id: HeatWindow; label: string }[] = [{ id: "24h", label: "Last 24 hours" }, { id: "7d", label: "Last 7 days" }];

export interface HeatRule { channel: string; mechanism: string; channelLine: string; level: string; target: string; line: string; strength: string; strengthLabel: string }
export interface HeatMove { label: string; unit: string; source: string | null; move: number | null; usual: number | null; size: number | null; from: string | null; to: string | null; fresh: boolean; why: string | null; factor?: string }
export interface HeatStory { id: number; title: string; outlet: string; outlets: number | null; lastSeen: string; lastSeenText: string; importance: number | null; level: string | null; match: number; href: string }
export interface HeatBeta { t: number | null; n: number | null; status: string | null; sampleStart: string | null; sampleEnd: string | null }
export interface LinkedCell {
  driver: string; linked: true; intensity: number; step: number;
  coverage: { part: number; stories: number; named: number; weight: number; link: number };
  factor: { part: number; weight: number; why: string | null; beta: HeatBeta | null };
  rules: HeatRule[]; moreRules: number; storyIds: number[]; deskHref: string;
}
export interface OpenCell { driver: string; linked: false; intensity: null; step: null; why: string }
export type HeatCell = LinkedCell | OpenCell;
export interface Breadth { value: number | null; counted?: number | null; state?: string | null; date?: string | null; href?: string | null; why: string | null; note?: string | null }
export interface HeatRow { code: string; name: string; macro: string; macroCode: string; factorSector: { code: string; name: string; share: number | null } | null; breadth: Breadth; cells: HeatCell[] }
export interface HeatColumn { code: string; name: string; family: string; move: string; href: string; stories: number; sectorsReached: number; factor: HeatMove | null; topStories: HeatStory[]; active: "stories" | "move" }
export interface SectorHeat {
  window: HeatWindow; windowLabel: string; windows: { id: HeatWindow; label: string }[]; asOf: string; asOfIst: string;
  title: string; label: string; line: string; legend: string[]; method: string[]; disclaimer: string; reverseNote: string; breadthLabel: string; breadthLine: string;
  steps: { step: number; from: number; to: number }[]; columns: HeatColumn[]; rows: HeatRow[]; stories: Record<string, HeatStory>;
  counts: { drivers: number; sectors: number; cells: number; stories: number }; empty: string | null; breadthWhy: string | null; breadthDate: string | null;
  factorSnapshot: { id: string; asOf: string } | null;
}

export interface Episode { episode: number; status: string; start: string | null; end: string | null; size: number | null; startMove: number | null; sessionsAfter: number | null }
export interface Trigger {
  key: string; label: string; rule: string; series: string; source: string | null; publicationLagDays: number; seriesFirst: string | null; seriesLast: string | null;
  unit: string; spanDays: number; threshold: number; episodes: Episode[]; closed: number; open: number;
}
export interface AnalogRow {
  trigger: string; entityType: "sector" | "index"; entity: string; name: string; horizon: number; status: string; n: number; nNeeded: number;
  median: number | null; q1: number | null; q3: number | null; iqr: number | null; hitRate: number | null; sampleStart: string | null; sampleEnd: string | null; line: string; order: number;
}
export interface CoverageEpisode { episode: number; start: string; end: string; days: number; articles: number; perDay: number | null; why: string | null }
export interface Coverage { driver: string | null; first?: string | null; last?: string | null; episodes: CoverageEpisode[]; why: string | null; line?: string }
export interface Snapshot { snapshotId: string; asOf: string; computedAt: string | null; benchmark?: string | null }
export interface Analogs {
  caption: string; disclaimer: string; method: string[]; horizons: number[]; minN: number; snapshot: Snapshot | null; triggers: Trigger[]; rows: AnalogRow[];
  coverage?: Coverage; why?: string;
}
export interface EventKind { key: string; label: string; how: string; measured: string; identification: string; note: string | null; found?: number; used?: number; first?: string | null; last?: string | null }
export interface EventRow {
  kind: string; entityType: string; entity: string; name: string; window: string; status: string; n: number; nNeeded: number; meanCar: number | null;
  medianCar: number | null; positiveShare: number | null; signP: number | null; placeboP: number | null; sampleStart: string | null; sampleEnd: string | null; line: string;
}
export interface Events { caption: string; disclaimer: string; method: string[]; windows: string[]; minN: number; snapshot: Snapshot | null; kinds: EventKind[]; rows: EventRow[]; why?: string }

export const useSectorHeat = (on: boolean, window: HeatWindow) => useQuery<SectorHeat, ApiError>({
  queryKey: ["world", "sector-heat", window], queryFn: () => apiGet<SectorHeat>(`/api/world/sector-heat?window=${window}`),
  staleTime: 60_000, refetchInterval: 300_000, enabled: on, retry: (n, e) => e?.status !== 403 && n < 2, placeholderData: (prev) => prev,
});
export const useAnalogs = (on: boolean, trigger: string) => useQuery<Analogs, ApiError>({
  queryKey: ["world", "analogs", trigger], queryFn: () => apiGet<Analogs>(`/api/world/analogs${trigger ? `?trigger=${encodeURIComponent(trigger)}` : ""}`),
  staleTime: 10 * 60_000, enabled: on, retry: (n, e) => e?.status !== 403 && n < 2,
});
export const useEvents = (on: boolean, kind: string) => useQuery<Events, ApiError>({
  queryKey: ["world", "events", kind], queryFn: () => apiGet<Events>(`/api/world/events${kind ? `?kind=${encodeURIComponent(kind)}` : ""}`),
  staleTime: 10 * 60_000, enabled: on, retry: (n, e) => e?.status !== 403 && n < 2,
});

// ------------------------------------------------------------------------------------------------ the page's own words
export const PAGE_TITLE = "Sector heat from world events";
/** The document description (the browser tab and link previews); the page itself prints the short header line and the "not a forecast" label. */
export const PAGE_LINE = "Which Indian sectors today's world drivers touch through FinLit's channel rules, and what past episodes of sharp market moves show. An exposure map, not a forecast.";
export const NOT_A_FORECAST = "Exposure map, not a forecast";
export const CLOSED_LINE = "Sector heat shows which Indian sectors the world drivers in the news touch, and the analog explorer shows how sectors moved after past episodes. It opens with the rest of the Global Desk; the sources it will read are listed now.";
export const LOCK_POINTS = [
  "Sector heat: NSE's 22 sectors against the world drivers in the news, with the channel behind each cell",
  "Each cell's stories, opened on the Global Desk in one click",
  "The analog explorer: how each FinLit sector moved against the Nifty 500 after past episodes of a sharp move",
  "Sector Pulse's breadth beside each sector",
];
export const TABLE_NOTE = "The same figures as the map, one line per linked cell, in the map's order.";
export const UNLINKED = "No channel rule links this driver to this sector.";
export const TAP_HINT = "Tap a cell to read its channel and stories; the link in the panel opens them on the Global Desk.";
export const HOVER_HINT = "Point at or focus a cell to read its channel and stories; select it to open those stories on the Global Desk.";
export const ANALOG_LINE = "Pick a market trigger to see what each FinLit sector did against the Nifty 500 in the sessions after its past episodes. Rows follow FinLit's sector list, never a figure.";
export const SMALL_N = "N too small";
export const COVERAGE_TITLE = "News coverage beside each episode";
export const EVENTS_TITLE = "Event studies";
export const EVENTS_LINE = "How a sector's return differed from its usual co-movement with the Nifty 500 around past events of one kind, from FinLit's event studies.";
export const CHOKEPOINT_NOTE = "Shipping chokepoint episodes are not among the analog triggers yet, so no chokepoint analog is shown.";

export const WINDOW_TEXT: Record<string, string> = { "0_1": "Day 0 to +1", "0_5": "Day 0 to +5", m1_5: "Day -1 to +5" };

// ------------------------------------------------------------------------------------------------ small helpers (tested)
export const pct = (x: number | null | undefined, dp = 2) => (x == null || !Number.isFinite(x) ? "—" : `${x > 0 ? "+" : ""}${x.toFixed(dp)}%`);
export const share = (x: number | null | undefined) => (x == null ? "—" : `${Math.round(x * 100)}%`);
export const isLinked = (c: HeatCell): c is LinkedCell => c.linked;

export function day(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

/** The driver's market move in words: "+6.00 per cent from 8 Dec 2026 to 9 Dec 2026, 3.0 times its usual move", or why there is none. */
export function moveText(m: HeatMove | null): string {
  if (!m) return "No market series in FinLit's factor statistics for this driver.";
  if (m.move == null) return m.why || "No market move measured.";
  const unit = m.unit === "percentage points" ? " percentage points" : " per cent";
  const size = m.size != null ? `, ${m.size.toFixed(1)} times its usual move` : "";
  const base = `${m.label}: ${m.move > 0 ? "+" : ""}${m.move.toFixed(2)}${unit} from ${day(m.from)} to ${day(m.to)}${size}`;
  return m.why ? `${base}. ${m.why}` : `${base}.`;
}

/** A cell's line for a screen reader and the table view. */
export function cellText(c: LinkedCell, driver: string, sector: string): string {
  const st = c.coverage.stories;
  return `${driver} and ${sector}: intensity ${c.intensity} of 100 (coverage ${c.coverage.part.toFixed(1)} from ${st} ${st === 1 ? "story" : "stories"}, market move ${c.factor.part.toFixed(1)}).`;
}

/** Analog rows for one horizon: the Nifty 500's own row first, then FinLit's sectors in sector_master's order (never by a figure). */
export function analogRows(rows: AnalogRow[], horizon: number): AnalogRow[] {
  return rows.filter((r) => r.horizon === horizon).sort((a, b) => (a.entityType === b.entityType ? a.order - b.order || a.name.localeCompare(b.name) : a.entityType === "index" ? -1 : 1));
}
