// Sector Pulse: the contract of GET /api/sectors, /api/sectors/{slug} and /api/technicals/{symbol}/sector (backend/finlit/sector_api.py, docs/SECTORS.md),
// the hooks that read them, and the pure helpers the pages share (filters, sorting, wording, the chart's geometry). Every number on the pages comes from these
// payloads: a figure the plan does not include arrives as null with `locked` naming the plan that opens it, and a blank always shows its reason.
// The pages describe price and breadth data; they never advise.
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "./api";
import { useSectorsOpen } from "./sectorAccess";
export { useSectorsOpen };
import { MINUS, dateIN } from "./format";
import { capFirst } from "./dots";

export type StateName = "Thrust C" | "Thrust CAP" | "Confirmed" | "Washout" | "Fading" | "Neutral";
export type StateCode = "thrust_c" | "thrust_cap" | "confirmed" | "washout" | "fading" | "neutral";
export type PlanName = "basic" | "silver" | "gold";
/** What this plan may not see yet: field -> the plan that opens it. Empty when nothing is locked. */
export type Locked = Record<string, PlanName>;

/** The words people see for an industry's state (9 Nov 2026 pages update): plain names replace Washout, Thrust, Confirmed and Fading. The server's state codes and names are unchanged. */
export const STATE_WORD: Record<string, string> = { "Thrust C": "Bouncing back", "Thrust CAP": "Bouncing back after a deep fall", Confirmed: "Rising together", Washout: "Below trend", Fading: "Losing steam", Neutral: "No clear signal" };
export const stateWord = (s: string | null | undefined): string | null | undefined => (s ? STATE_WORD[s] ?? s : s);
/** The state word split for a table cell (task #86): the chip carries the main words and, for "Bouncing back after a deep fall", the rest sits under it, so a chip always fits its column. Same words as `stateWord`. */
export function stateParts(s: string | null | undefined): { main: string; note?: string } {
  const w = stateWord(s) ?? "No reading", m = /^(.+?) (after a deep fall)$/.exec(w);
  return m ? { main: m[1], note: m[2] } : { main: w };
}

export const STATES: { name: StateName; code: StateCode }[] = [
  { name: "Thrust C", code: "thrust_c" }, { name: "Thrust CAP", code: "thrust_cap" }, { name: "Confirmed", code: "confirmed" },
  { name: "Washout", code: "washout" }, { name: "Fading", code: "fading" }, { name: "Neutral", code: "neutral" },
];

/** The few rotation fields other pages show (finlit_technicals rotation.brief). */
export type RotationBrief = {
  corner: CornerCode; corner_name: string; weeks_in_corner: number; this_week_reading_name: string | null; rank: number | null; ranked: number | null;
  rank_change_1w: number | null; rank_change_4w: number | null; strength_pts: number | null; change_pts: number | null; breadth: "broad" | "narrow" | "between" | null; breadth_name: string | null;
};
export type CornerCode = "ahead_gaining" | "ahead_slowing" | "behind_slipping" | "behind_gaining" | "middle";

export type Breadth = { above_9: number | null; above_20: number | null; above_50: number | null; lowest_50_last_30?: number | null };
export type Thrust = { type: "C" | "CAP"; date: string; sessions_ago: number } | null;
export type GroupRow = {
  name: string; slug: string; kind: "industry" | "sector"; sector: string; industries: string[]; date: string; state: StateName; state_code: StateCode; meaning: string;
  breadth: Breadth; index_vs_52w_high: number | null; last_60d_low?: { sessions_ago: number; date: string } | null; higher_low_share?: number | null; last_thrust: Thrust;
  /** "Held up" (final pages pack): at the industry's last low, the share of its stocks that stayed above their earlier low. Null when there was no recent low. */
  held_up?: number | null;
  /** Why the higher-low share is blank (null when it has a value). */
  higher_low_note?: string | null;
  today: { thrust_c: boolean; thrust_cap: boolean; turned_fading: boolean; confirmed: boolean }; leader_flags: number | null;
  stocks_counted: number; stocks_listed: number; stocks_traded_today: number;
  /** Counted members with no price on the last session (usually 0); `stocks_counted` is the base of the breadth readings and leaves them out. */
  members_not_traded_today?: number;
  /** Rotation reading (sectors/_board.json rows[].rotation); null when the group has fewer than 8 counted stocks or the set has no rotation yet. */
  rotation?: RotationBrief | null;
  /** The one-line story (industry page and stock card only). */
  summary?: string; since?: string | null;
  /** "6 Nov 2026" and one line on how to read the state (the server writes both). */
  date_label?: string; how?: string;
};
export type MarketNow = { date: string; nifty50: number | null; nifty50_200d_average: number | null; pct_vs_200d: number | null; above_200d: boolean | null; note: string | null;
  /** "200-day exponential average": the name to print for the average. */
  average_label?: string };
export type LeaderFlag = { symbol: string; name?: string | null; group: string; group_slug: string; tier: string; tier_code?: number; sessions_ago: number; new_today: boolean; quarter: number | null; state: StateName; when?: string };
export type Universe = { date: string; stocks_with_industry_traded: number; meet_rules: number; counted_in_groups_with_reading: number; not_counted: number; text?: string };
export type StudyFigures = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
export type Board = {
  date: string; groups: number; industries: number; stocks_counted: number;
  date_label?: string; how_to_use?: { title: string; text: string }[]; state_how?: Record<string, string>; leader_flag_text?: string; data_line?: string;
  /** #898: the newest session the board should already show (the market's calendar; ISO date), or null when unknown */
  latest_session?: string | null;
  counts: Record<StateName, number>; state_meanings: Record<StateName, string>; market: MarketNow | null; market_note: string | null;
  rows: GroupRow[]; too_few_stocks: { name: string; slug: string; kind: string; stocks_counted: number }[]; universe: Universe;
  leader_flags: LeaderFlag[] | null;
  disclaimer: string; locked?: Locked; plan?: PlanName;
};
export type RankedStock = {
  symbol: string; name: string; industry: string; close: number | null; traded_today: boolean; rank_6m: number | null; return_6m_pct: number | null; quarter: number | null; quarter_name: string | null;
  leader_flag: { tier: string; tier_code: number; sessions_ago: number; new_today: boolean } | null;
  amfi_category: string | null; peer_label: string | null;
};
/** The stocks left out of an industry: names only, never which rule each one missed. */
export type NotCounted = { count: number; text: string; stocks: { symbol: string; name: string }[] };
export type Band = { state: StateName; state_code: StateCode; from: string; to: string };
export type SectorEvent = { date: string; kind: "thrust_c" | "thrust_cap" | "turned_fading" | "confirmed" };
export type IndustryPage = GroupRow & {
  market: MarketNow | null; ranked_6m: number; summary: string; since: string | null; since_label?: string; stocks_total?: number;
  /** Past readings use today's grouping (show under the breadth chart). */
  history_note?: string; /** The 9, 20 and 50-day averages are exponential averages. */ averages_note?: string;
  history: { dates: string[]; above_9: (number | null)[]; above_20: (number | null)[]; above_50: (number | null)[]; state_code: StateCode[]; index_vs_52w_high: (number | null)[]; stocks_counted: number[] };
  bands: Band[]; events: SectorEvent[];
  stocks: RankedStock[] | null; not_counted: NotCounted | null; leader_flag_note: string | null; disclaimer: string; locked?: Locked; plan?: PlanName;
};
export type StockSector = {
  symbol: string; name?: string | null; industry?: string | null; sector?: string | null; amfi_category?: string | null; in_group?: boolean | null;
  group: GroupRow | null; rotation?: RotationBrief | null; market?: MarketNow | null; disclaimer?: string | null;
  rank_6m?: number | null; ranked_6m?: number | null; return_6m_pct?: number | null; quarter?: number | null; quarter_name?: string | null; bottom_code?: number | null; bottom?: string | null;
  leader_flag?: { tier: string; tier_code: number; sessions_ago: number } | null; leader_flag_text?: string | null;
  note?: string | null; not_counted_because?: string[] | null;
  locked?: Locked; plan?: PlanName;
};
export type SectorStatus = {
  enabled: boolean; loaded: boolean; dataDate: string | null; stocksCounted: number | null; groups: number | null; industries: number | null;
  sectorsViewLoaded?: boolean;
  stockFiles: number | null; stockErrors: number | null; builtAt: string | null; seconds: number | null;
  lastRun: { status: string | null; at: string | null; reason: string | null; dataDate: string | null; fetch?: { status?: string; message?: string } } | null; reason: string | null;
};

// ------------------------------------------------------------------------------------------------ reading the API
const retry = (n: number, e: unknown) => !(e instanceof ApiError && e.status < 500) && n < 1;
const STALE = 5 * 60_000;
/** "Show: Sectors | Industries" (task #192): which grouping a Sector Pulse / Rotation view reads. The API takes ?show=sectors for NSE's 22 sectors; Industries is its default. */
export type Show = "sectors" | "industries";
export const showQuery = (show: Show, first = true): string => (show === "sectors" ? `${first ? "?" : "&"}show=sectors` : "");
/** 5 Dec 2026 (owner): Sector Pulse and Sector Rotation are for the Gold and Platinum plans (and administrators) only; the server answers 403 plan_required
 *  below that, so no sector reading is asked for there. Outside the app's provider (a part a test renders on its own) it reads as open, as before. */
export const useSectorBoard = (show: Show = "industries", enabled = true) => { const open = useSectorsOpen(); return useQuery<Board, ApiError>({ queryKey: ["sectors", "board", show], queryFn: () => apiGet<Board>("/api/sectors" + showQuery(show)), staleTime: STALE, retry, enabled: enabled && open }); };
export const useSectorPage = (slug: string, show: Show = "industries") => { const open = useSectorsOpen(); return useQuery<IndustryPage, ApiError>({ queryKey: ["sectors", "page", slug, show], queryFn: () => apiGet<IndustryPage>(`/api/sectors/${encodeURIComponent(slug)}` + showQuery(show)), staleTime: STALE, retry, enabled: open && !!slug }); };
export const useSectorStatus = () => useQuery<SectorStatus, ApiError>({ queryKey: ["sectors", "status"], queryFn: () => apiGet<SectorStatus>("/api/sectors/status"), staleTime: 60_000, retry });
export const useStockSector = (symbol: string, enabled = true) => { const open = useSectorsOpen();
  return useQuery<StockSector, ApiError>({ queryKey: ["sectors", "stock", symbol], queryFn: () => apiGet<StockSector>(`/api/technicals/${encodeURIComponent(symbol)}/sector`), staleTime: STALE, retry, enabled: open && enabled && !!symbol }); };

/** The sentence a blank shows when a request failed: the server's own reason when it gave one ("Sector data is not loaded yet: ..."), else a plain line. */
export function failureText(e: unknown): string {
  if (e instanceof ApiError) {
    const b = e.body as { reason?: string; detail?: string };
    if (b?.reason) return b.reason;
    if (e.status === 404) return "There is no sector reading for this address.";
    if (e.status >= 500) return b?.detail || "The sector data could not be read just now. Please try again in a moment.";
    return e.message;
  }
  return "The sector data could not be loaded. Please check your connection and try again.";
}

// ------------------------------------------------------------------------------------------------ numbers and words
export const averageLabel = (m: { average_label?: string } | null | undefined): string => m?.average_label || "200-day average";
export const pct = (v: number | null | undefined, d = 0, plus = false): string => (v == null || !Number.isFinite(v) ? "—" : (v < 0 ? MINUS : plus && v > 0 ? "+" : "") + Math.abs(v).toFixed(d) + "%");
export const level = (v: number | null | undefined): string => (v == null ? "—" : new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v));
export const count = (v: number | null | undefined): string => (v == null ? "—" : new Intl.NumberFormat("en-IN").format(v));
export const dayMonth = (iso: string | null | undefined): string => (iso ? dateIN(iso, { day: "numeric", month: "short" }) : "—");
export const fullDate = (iso: string | null | undefined): string => (iso ? dateIN(iso, { day: "numeric", month: "short", year: "numeric" }) : "—");
export const plural = (n: number, one: string, many = one + "s") => `${count(n)} ${n === 1 ? one : many}`;
export const ordinal = (n: number): string => `${n}${n % 100 >= 10 && n % 100 <= 20 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[n % 10] || "th"}`;
export const stateClass = (s: string | null | undefined): string => (s ? "st-" + s.toLowerCase().replace(/[^a-z]+/g, "_").replace(/^_|_$/g, "") : "st-na");

export const thrustText = (t: Thrust): string => (t ? `${/cap/i.test(t.type) ? "After a deep fall" : "Bounce"} · ${capFirst(t.sessions_ago)} ${t.sessions_ago === 1 ? "session" : "sessions"} ago` : "None in the past year");
/** What "CAP" and "1 session ago" mean, for the tooltip on the Last bounce cell (task #86). */
export const thrustHelp = (t: Thrust): string => t
  ? `${/cap/i.test(t.type) ? "After a deep fall: most stocks turned up together after a fall in which almost every stock kept falling to the end. " : "Bounce: most stocks turned up together after a fall. "}${t.sessions_ago === 0 ? "It happened on the latest trading session." : `It happened ${t.sessions_ago} trading ${t.sessions_ago === 1 ? "session" : "sessions"} ago (days the market was open, not calendar days).`}${t.date ? ` Date: ${fullDate(t.date)}.` : ""}`
  : "No bounce in the past year.";
/** What the leader-flag number counts, for its tooltip. */
export const FLAGS_HELP = "Leader flags: stocks that closed at a 52-week high while their industry is still well below its own high. A full flag means the industry is further down, an early flag less far. About the share price only.";
export const thrustLong = (t: Thrust): string => (t ? `${t.type} · ${capFirst(fullDate(t.date))}` : "None");
/** "80 stocks counted (1 did not trade today)": members with no price on the last session are said, never hidden. */
export const countedText = (r: Pick<GroupRow, "stocks_counted" | "members_not_traded_today">): string =>
  `${plural(r.stocks_counted, "stock")} counted${r.members_not_traded_today ? ` (${r.members_not_traded_today} did not trade today)` : ""}`;
export const groupKindText = (r: Pick<GroupRow, "kind" | "industries" | "stocks_counted" | "members_not_traded_today">): string =>
  `${countedText(r)}${r.kind === "sector" ? ` · Sector group of ${r.industries.length} small ${r.industries.length === 1 ? "industry" : "industries"}` : ""}`;
export const QUARTER = ["", "Top quarter", "2nd quarter", "3rd quarter", "Bottom quarter"];
/** "Full flag" or "Early flag" (the server names the tier; an older answer with the two level names is still read). */
export const flagText = (f: { tier: string } | null | undefined): string => (f ? (/full|early/i.test(f.tier) ? f.tier : f.tier === "15%+" ? "Full flag" : "Early flag") : "None");
export const flagAge = (n: number): string => (n === 0 ? "52-week high today" : `last high ${n} ${n === 1 ? "session" : "sessions"} ago`);
export const signedPct = (v: number | null | undefined, d = 1): string => pct(v, d, true);

/** Filter buttons above the table. */
export type FilterKey = "all" | "thrust" | "washout" | "fading" | "flags";
export const FILTERS: { key: FilterKey; label: string }[] = [
  { key: "all", label: "All" }, { key: "thrust", label: "Bouncing back" }, { key: "washout", label: "Below trend" }, { key: "fading", label: "Losing steam" }, { key: "flags", label: "With leader flags" },
];
export const inFilter = (r: GroupRow, f: FilterKey): boolean =>
  f === "all" ? true : f === "thrust" ? r.state_code === "thrust_c" || r.state_code === "thrust_cap" : f === "washout" ? r.state_code === "washout" : f === "fading" ? r.state_code === "fading" : (r.leader_flags ?? 0) > 0;
export const filterCounts = (rows: GroupRow[]): Record<FilterKey, number | null> => ({
  all: rows.length, thrust: rows.filter((r) => inFilter(r, "thrust")).length, washout: rows.filter((r) => inFilter(r, "washout")).length, fading: rows.filter((r) => inFilter(r, "fading")).length,
  flags: rows.some((r) => r.leader_flags == null) ? null : rows.filter((r) => inFilter(r, "flags")).length,
});

/** The order the board arrives in: Bouncing back first, then Sold off, then Losing steam ("No clear signal" and "Rising together" between). */
const STATE_ORDER: Record<string, number> = { thrust_cap: 0, thrust_c: 1, confirmed: 2, washout: 3, fading: 4, neutral: 5 };
export type SortKey = "name" | "state" | "above_9" | "above_20" | "above_50" | "index" | "thrust" | "flags" | "counted" | "rotation";
export const SORT_LABEL: Record<SortKey, string> = { name: "Industry", state: "State", above_9: "9-day", above_20: "20-day", above_50: "50-day", index: "Index vs 52-week high", thrust: "Last bounce", flags: "Leader flags", counted: "Stocks counted", rotation: "Rotation rank" };
const num = (r: GroupRow, k: SortKey): number | string | null =>
  k === "name" ? r.name.toLowerCase() : k === "state" ? STATE_ORDER[r.state_code] ?? 9 : k === "above_9" ? r.breadth.above_9 : k === "above_20" ? r.breadth.above_20 : k === "above_50" ? r.breadth.above_50
  : k === "index" ? r.index_vs_52w_high : k === "thrust" ? (r.last_thrust ? r.last_thrust.sessions_ago : null) : k === "flags" ? r.leader_flags : k === "rotation" ? r.rotation?.rank ?? null : r.stocks_counted;
/** Sort a copy of the rows; missing values always go last, whichever way it sorts, and ties keep the board's own order. */
export function sortRows(rows: GroupRow[], key: SortKey | null, dir: "asc" | "desc"): GroupRow[] {
  const idx = new Map(rows.map((r, i) => [r.slug, i]));
  if (!key) return [...rows];
  return [...rows].sort((a, b) => {
    const x = num(a, key), y = num(b, key);
    if (x == null && y == null) return (idx.get(a.slug) ?? 0) - (idx.get(b.slug) ?? 0);
    if (x == null) return 1;
    if (y == null) return -1;
    const c = typeof x === "string" ? x.localeCompare(String(y)) : (x as number) - (y as number);
    return c !== 0 ? (dir === "asc" ? c : -c) : (idx.get(a.slug) ?? 0) - (idx.get(b.slug) ?? 0);
  });
}

/** Group counts for the sentence under the board's title: "37 groups with a reading (31 NSE industries and 6 sector groups)". */
export const groupsLine = (b: Pick<Board, "groups" | "industries" | "stocks_counted" | "date">): string =>
  `Data as of ${fullDate(b.date)}, after the close · ${capFirst(count(b.stocks_counted))} stocks counted · ${capFirst(b.groups)} groups with a reading (${b.industries} NSE industries and ${b.groups - b.industries} sector groups) · Industries as classified by NSE`;

// ------------------------------------------------------------------------------------------------ the breadth chart
export type ChartGeo = { x: (i: number) => number; y: (v: number) => number; path: (vals: (number | null)[]) => string; bandRects: { x: number; w: number; state: StateName; code: StateCode; from: string; to: string }[]; marks: { x: number; kind: SectorEvent["kind"]; date: string }[] };
/** Pixel positions for the three lines, the state bands and the event markers: one x per session (the bands and events are matched to the history's dates). */
export function chartGeometry(page: Pick<IndustryPage, "history" | "bands" | "events">, left: number, right: number, top: number, bottom: number): ChartGeo {
  const dates = page.history.dates, n = dates.length;
  const step = n > 1 ? (right - left) / (n - 1) : 0;
  const x = (i: number) => left + i * step;
  const y = (v: number) => bottom - (Math.max(0, Math.min(100, v)) / 100) * (bottom - top);
  const at = new Map(dates.map((d, i) => [d, i]));
  const firstOnOrAfter = (d: string) => { const i = dates.findIndex((x2) => x2 >= d); return i < 0 ? n - 1 : i; };
  const lastOnOrBefore = (d: string) => { for (let i = n - 1; i >= 0; i--) if (dates[i] <= d) return i; return 0; };
  const path = (vals: (number | null)[]) => {
    let s = "", pen = false;
    vals.forEach((v, i) => { if (v == null) { pen = false; return; } s += `${pen ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; pen = true; });
    return s;
  };
  const bandRects = page.bands.map((b) => {
    const a = firstOnOrAfter(b.from), z = lastOnOrBefore(b.to);
    return { x: x(a) - step / 2, w: Math.max(step, (z - a + 1) * step), state: b.state, code: b.state_code, from: b.from, to: b.to };
  }).filter((r) => r.w > 0);
  const marks = page.events.filter((e) => at.has(e.date)).map((e) => ({ x: x(at.get(e.date) as number), kind: e.kind, date: e.date }));
  return { x, y, path, bandRects, marks };
}
export const EVENT_WORD: Record<SectorEvent["kind"], string> = { thrust_c: "Thrust C", thrust_cap: "Thrust CAP", turned_fading: "Turned Fading", confirmed: "Confirmed" };

/** What a screen reader hears for the chart: the story in words, from the data only. */
export function chartSummary(p: Pick<IndustryPage, "name" | "history" | "events" | "since" | "state">): string {
  const n = p.history.dates.length;
  if (!n) return `${p.name}: no breadth history to draw.`;
  const last = n - 1, ev = (k: SectorEvent["kind"]) => p.events.filter((e) => e.kind === k).length;
  return `Breadth over ${n} sessions from ${fullDate(p.history.dates[0])} to ${fullDate(p.history.dates[last])}: the share of ${p.name} stocks above their 9, 20 and 50-day averages. `
    + `Today ${pct(p.history.above_9[last])}, ${pct(p.history.above_20[last])} and ${pct(p.history.above_50[last])}. In the period: ${ev("thrust_c")} Thrust C, ${ev("thrust_cap")} Thrust CAP, ${ev("turned_fading")} turned Fading. Now ${p.state}${p.since ? ` since ${dayMonth(p.since)}` : ""}.`;
}
