// The Global Desk's data (docs/WORLD.md; backend finlit/world/api.py). Part 0: the source register shown on /world/sources, and the desk switch
// (/api/world/status) that later parts use to show the World menu group to members once the owner turns it on (administrators always see it).
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type SourceHealth = "ok" | "stale" | "failing" | "off" | "waiting";
export interface WorldSource {
  id: string; name: string; kind: string; uses: string[]; region: string; homepage: string; method: string; refresh: string; delay: string;
  limits: string; attribution: string; note: string; part: number; status: "planned" | "active"; health: SourceHealth;
  lastSuccess: string | null; newestItem: string | null;
  /** Part 22: this source is the one serving its fallback group now. */
  inUse?: boolean;
  /** Task #572: the topic (fallback group) the source belongs to, and its place in that topic's backup chain (1 = first choice). */
  topic?: string; priority?: number;
}
/** Task #572: what the desk reads (a fallback group under a plain name), its area and the source serving it now. */
export interface WorldTopic { id: string; name: string; line: string; area: string; serving: string | null; sources: string[] }
export interface WorldArea { id: string; name: string; line: string }
export interface WorldSources { sources: WorldSource[]; count: number; active: number; aiNote: string; disclaimer: string; asOf: string;
  topics?: WorldTopic[]; areas?: WorldArea[] }
/** Part 16 (task #645): the desk's release switches as this caller sees them (true = shown; adminOnly names the switches still off that an
 *  administrator sees anyway). Gated content is left out by the server; this only lets a page say why something is missing. */
export interface WorldFlags { companyStats: boolean; alerts: boolean; publicMetrics: boolean; adminOnly: string[] }
export interface WorldStatus { desk: boolean; adminOnly: boolean; flags?: WorldFlags }

export const useWorldSources = () => useQuery<WorldSources, ApiError>({
  queryKey: ["world", "sources"], queryFn: () => apiGet<WorldSources>("/api/world/sources"), staleTime: 5 * 60_000,
});
export const useWorldStatus = () => useQuery<WorldStatus, ApiError>({
  queryKey: ["world", "status"], queryFn: () => apiGet<WorldStatus>("/api/world/status"), staleTime: 60_000,
});

/** Part 3 (task #578): one item of the official wire (backend finlit/world/wire_view.py). summary is FinLit's own one-line summary, only where the AI
 * router gave one that passed its checks, with its label; otherwise facts is the line shown. dateOnly: the publisher gave a date, not a time. */
export interface WireItem {
  id: number; title: string; url: string; kind: string; kindLabel: string;
  source: { id: string; name: string; credit: string; region: string };
  publishedAt: string; dateOnly: boolean; when: string;
  /** Part 6 (task #591): the story the item leads or joins, so the desk's breaking strip opens it in the reading pane. */
  storyId?: number | null;
  summary: { text: string; label: string } | null; facts: string;
  entities: { id: string; name: string; kind: string }[];
}
export interface WireLatest {
  items: WireItem[]; count: number; filters: { region: string | null; kind: string; source: string | null; limit: number };
  sources: { inUse: number; answered24h: number; lastRead: string | null }; note: string; asOf: string;
}
/** The newest items of the official wire; asked only while the desk is open to this reader (the route answers 403 desk_closed otherwise, Part 6). */
export const useWorldWire = (enabled: boolean, limit = 8) => useQuery<WireLatest, ApiError>({
  queryKey: ["world", "wire", limit], queryFn: () => apiGet<WireLatest>(`/api/world/wire?limit=${limit}`), staleTime: 60_000, enabled,
});

/** Part 4 (task #587): one story of the desk (backend finlit/world/stories_view.py): one event, from the official wire and the press. The headline
 * is the lead report's (the official release where one anchors it); summary is FinLit's own, only where the AI router gave one that passed its
 * checks; otherwise facts is the line shown. hiddenText counts the tip or brokerage-call headlines held back under the no-advice rule. */
export interface StoryReport {
  id: number; title: string; url: string; outlet: string; kind: string; kindLabel: string; credit: string; publishedAt: string; when: string;
  language: string; translation: string | null; how: string | null;
}
export interface Story {
  id: number; title: string;
  lead: { url: string; outlet: string; kind: string; kindLabel: string; credit: string; publishedAt: string; language: string; translation: string | null };
  summary: { text: string; label: string } | null; facts: string; outlets: number; items: number; outletsText: string;
  firstSeen: string; lastSeen: string; firstSeenText: string; official: boolean; officialSource: string | null;
  hiddenTips: number; hiddenText: string | null; languages: string[]; region: string | null; status: string; version: number;
  entities: { id: string; name: string; kind: string }[]; reports?: StoryReport[];
}
export interface StoriesLatest {
  stories: Story[]; count: number; filters: { region: string | null; hours: number; minOutlets: number; limit: number };
  totals: { open: number; mediaItems24h: number; outlets24h: number; heldBack24h: number; updated: string | null }; note: string; asOf: string;
}
/** The desk's stories, most important first; asked only while the desk is open to this reader (the route answers 403 desk_closed otherwise, Part 6). */
export const useWorldStories = (enabled: boolean, limit = 6) => useQuery<StoriesLatest, ApiError>({
  queryKey: ["world", "stories", limit], queryFn: () => apiGet<StoriesLatest>(`/api/world/stories?limit=${limit}`), staleTime: 60_000, enabled,
});
/** One story with its reports (headline, outlet, link, time each), asked when the reader opens it. */
export const useWorldStory = (id: number | null) => useQuery<StoriesLatest, ApiError>({
  queryKey: ["world", "story", id], queryFn: () => apiGet<StoriesLatest>(`/api/world/stories/${id}`), staleTime: 60_000, enabled: id != null,
});

/** What a reader is told about a source's state, in plain words. */
export function healthText(s: Pick<WorldSource, "health" | "status">): { label: string; tone: "ok" | "warn" | "bad" | "idle" } {
  switch (s.health) {
    case "ok": return { label: "Working", tone: "ok" };
    case "stale": return { label: "Behind schedule", tone: "warn" };
    case "failing": return { label: "Not answering", tone: "bad" };
    case "off": return { label: "Paused", tone: "idle" };
    default: return { label: s.status === "active" ? "In use" : "Arrives with the Global Desk", tone: "idle" };
  }
}

const REGION: Record<string, string> = { IN: "India", US: "United States", EU: "Euro area", UK: "United Kingdom", GB: "United Kingdom", JP: "Japan",
  CN: "China", GLOBAL: "Global", DE: "Germany", FR: "France", AU: "Australia", CA: "Canada", SG: "Singapore", HK: "Hong Kong", KR: "South Korea",
  BR: "Brazil", CH: "Switzerland", SA: "Saudi Arabia", AE: "UAE", RU: "Russia", ZA: "South Africa", ID: "Indonesia", TW: "Taiwan", MX: "Mexico" };
export const regionName = (r: string) => REGION[r] || r;

/** Sources matching a search word (name, use, region, credit line, note) and a chosen use. */
export function filterSources(all: WorldSource[], use: string, q: string): WorldSource[] {
  const s = q.trim().toLowerCase();
  return all.filter((x) => (!use || x.uses.includes(use))
    && (!s || [x.name, x.note, x.attribution, regionName(x.region), ...x.uses].join(" ").toLowerCase().includes(s)));
}

/** Each use with its number of sources, most first, for the filter chips. */
export function useCounts(all: WorldSource[]): [string, number][] {
  const m = new Map<string, number>();
  for (const x of all) for (const u of x.uses) m.set(u, (m.get(u) || 0) + 1);
  return [...m.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

// ------------------------------------------------------------------------------------------------ task #572: the page's new structure
/** The five regions of the coverage map. Every register region falls in one; anything not listed counts as Global. */
export const BANDS = [
  { id: "in", name: "India", short: "India" },
  { id: "us", name: "United States", short: "US" },
  { id: "eu", name: "Europe", short: "Europe" },
  { id: "asia", name: "Asia", short: "Asia" },
  { id: "global", name: "Global", short: "Global" },
] as const;
export type BandId = (typeof BANDS)[number]["id"];
const BAND_OF: Record<string, BandId> = { IN: "in", US: "us", EU: "eu", UK: "eu", GB: "eu", DE: "eu", FR: "eu", CH: "eu",
  JP: "asia", CN: "asia", HK: "asia", SG: "asia", KR: "asia", TW: "asia", AU: "asia", ID: "asia" };
export const bandOf = (region: string): BandId => BAND_OF[region] || "global";

/** One set of plain states for the page (task #572), each with a word, a tone and a line for the legend. Colour is never the only signal. */
export type StateKey = "serving" | "standby" | "today" | "stale" | "failing" | "off" | "coming";
export const STATES: Record<StateKey, { label: string; tone: "ok" | "ok2" | "info" | "warn" | "bad" | "idle"; line: string }> = {
  serving: { label: "Serving now", tone: "ok", line: "The source its topic is read from right now." },
  standby: { label: "Standing by", tone: "ok2", line: "A working backup; it takes over if the source above it stops answering." },
  today: { label: "Read today", tone: "info", line: "FinLit reads it today for its pages; the Global Desk will read it too." },
  stale: { label: "Behind schedule", tone: "warn", line: "It answered, but its newest item is older than expected." },
  failing: { label: "Not answering", tone: "bad", line: "Its last read failed; the next source in its topic serves meanwhile." },
  off: { label: "Paused", tone: "idle", line: "Switched off by FinLit for now." },
  coming: { label: "Coming", tone: "idle", line: "Arrives as the Global Desk is built, part by part." },
};
export function stateOf(s: Pick<WorldSource, "status" | "health" | "inUse">): StateKey {
  if (s.status !== "active") return "coming";
  if (s.inUse) return "serving";
  switch (s.health) {
    case "ok": return "standby";
    case "stale": return "stale";
    case "failing": return "failing";
    case "off": return "off";
    default: return "today";
  }
}
export const isLive = (s: Pick<WorldSource, "status">) => s.status === "active";

/** "12 min ago", "3 h ago", "2 days ago"; "just now" under a minute. */
export function agoText(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return "";
  const ms = now - new Date(iso).getTime();
  if (Number.isNaN(ms)) return "";
  if (ms < 60_000) return "just now";
  const m = Math.round(ms / 60_000);
  return m < 60 ? `${m} min ago` : m < 48 * 60 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`;
}

/** The topics, from the answer; an older answer without them gets one topic per source (so the page never breaks during a deploy). */
export function topicsOf(d: WorldSources | undefined): WorldTopic[] {
  if (!d) return [];
  if (d.topics?.length) return d.topics;
  return d.sources.map((s) => ({ id: s.id, name: s.name, line: s.note, area: "", serving: s.inUse ? s.id : null, sources: [s.id] }));
}

export interface SourceFilter { state: "" | "live" | "coming"; band: "" | BandId; area: string; q: string }
/** Does a source pass the explorer's filters? Its topic's name and area count for the search and the area choice. */
export function sourceMatches(s: WorldSource, t: WorldTopic | undefined, f: SourceFilter): boolean {
  if (f.state === "live" && !isLive(s)) return false;
  if (f.state === "coming" && isLive(s)) return false;
  if (f.band && bandOf(s.region) !== f.band) return false;
  if (f.area && t?.area !== f.area) return false;
  const q = f.q.trim().toLowerCase();
  if (!q) return true;
  return [s.name, s.note, s.attribution, s.method, regionName(s.region), ...s.uses, t?.name || "", t?.line || ""].join(" ").toLowerCase().includes(q);
}

/** The coverage map: for each area and region, how many sources and how many of them FinLit reads today. */
export function coverage(sources: WorldSource[], topicOf: Map<string, WorldTopic>): Map<string, { all: number; live: number }> {
  const m = new Map<string, { all: number; live: number }>();
  for (const s of sources) {
    const area = topicOf.get(s.id)?.area || "";
    const k = `${area}|${bandOf(s.region)}`;
    const c = m.get(k) || { all: 0, live: 0 };
    c.all += 1; if (isLive(s)) c.live += 1;
    m.set(k, c);
  }
  return m;
}

// ------------------------------------------------------------------------------------------------ Part 5 (task #579): coverage and tone
/** One day's coverage: articles GDELT saw naming the driver or company, the outlets (web sites) they came from, how many were translated from
 * another language, and GDELT's tone score of their wording (average, and the spread across articles). */
export interface ToneFig { day: string; articles: number; sources: number; otherLanguages: number; tone: number | null; spread: number | null }
/** A driver's or company's figures (backend world/coverage.py series_view). basis: "files" when the comparison comes from FinLit's own counts of
 * GDELT's 15-minute files, "doc" while those have under 7 complete days and the GDELT DOC API's daily counts stand in, null when neither has enough. */
export interface ToneSeries {
  today: ToneFig; latest: ToneFig | null; basis: "files" | "doc" | null; avg30: number | null; ratio: number | null; historyDays: number;
  tonePct: number | null; spark: [string, number, number | null][]; doc?: { day: string; articles: number; tone: number | null };
}
export interface ToneDriver extends ToneSeries { code: string; name: string; family: string; what: string }
export interface ToneMeta {
  asOf: string; lastFile: string | null; files: { day: string; en: number; tl: number; expected: number }; complete: number; historyDays: number;
  credit: string; docCredit: string; about: string; disclaimer: string;
}
export interface WorldTone extends ToneMeta { drivers: ToneDriver[] }
export interface WorldEntityTone extends ToneMeta { entity: ToneSeries & { id: string; name: string; kind: string } }

export const useWorldTone = () => useQuery<WorldTone, ApiError>({
  queryKey: ["world", "tone"], queryFn: () => apiGet<WorldTone>("/api/world/tone"), staleTime: 5 * 60_000,
});
/** One company or other entity (Part 2's ids, such as "co:RELIANCE"); later parts show it on their pages. */
export const useEntityTone = (id: string | null) => useQuery<WorldEntityTone, ApiError>({
  queryKey: ["world", "tone", id], queryFn: () => apiGet<WorldEntityTone>(`/api/world/tone?entity=${encodeURIComponent(id || "")}`),
  enabled: !!id, staleTime: 5 * 60_000,
});

/** The driver shown first: the one furthest above its usual coverage, then the most covered on the latest day, then the first listed. */
export function pickDriver(ds: ToneDriver[]): string {
  if (!ds.length) return "";
  const n = (d: ToneDriver) => d.latest?.articles ?? d.today.articles;
  return [...ds].sort((a, b) => (b.ratio ?? -1) - (a.ratio ?? -1) || n(b) - n(a))[0].code;
}

const SHORT = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "UTC" });
/** "6 Dec" for an ISO day. */
export const dayText = (iso: string) => { const d = new Date(iso.slice(0, 10) + "T00:00:00Z"); return Number.isNaN(d.getTime()) ? iso : SHORT.format(d); };
/** A tone score with its sign ("+1.2", "−3.4", "0.0"); a dash when there is none. */
export const toneText = (v: number | null | undefined) => (v == null ? "–" : v > 0 ? `+${v.toFixed(1)}` : v < 0 ? `−${Math.abs(v).toFixed(1)}` : "0.0");

/** The comparison line under the figures, in plain words (it describes coverage; it never says what to do). */
export function compareText(s: ToneSeries, minHistory = 7): string {
  const src = s.basis === "doc" ? " (from the GDELT DOC API's daily counts while FinLit's own file counts build up)" : "";
  if (s.basis && s.avg30 != null) {
    if (s.ratio == null) return `No articles on any of the days it is compared with${src}.`;
    const x = s.ratio >= 10 ? s.ratio.toFixed(0) : s.ratio.toFixed(1);
    const on = s.basis === "doc" && s.doc ? ` on ${dayText(s.doc.day)}` : "";
    return `Coverage${on} ${x}× its 30-day average of ${s.avg30.toLocaleString("en-IN")} articles a day${src}.`;
  }
  if (!s.latest) return "No complete day yet: a day counts once at least 90 of GDELT's 96 files for it are read.";
  return `No 30-day comparison yet: it needs at least ${minHistory} complete days, and there ${s.historyDays === 1 ? "is" : "are"} ${s.historyDays} so far.`;
}
