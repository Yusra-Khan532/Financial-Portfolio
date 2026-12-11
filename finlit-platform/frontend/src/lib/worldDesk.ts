// The Global Desk itself (/world and /world/story/:id; Global Desk Part 6, docs/WORLD.md D69-D72, task #591). Backend: finlit/world/desk.py (what
// each story is about, importance (v2 since task #646, D111), the filters and the chip counts), finlit/world/market_gate.py (task #646, D109: only
// market-moving world news, each story with the Indian sectors and shares it reaches) and finlit/world/stories_view.py (GET /api/world/stories, /stories/{id},
// /counts). Behind the world_desk switch like the driver library: members get 403 desk_closed until the owner opens the desk; administrators always.
// The filters live in the page's address (one comma list per filter), so a filtered desk can be shared and Back works; the member's own watchlist
// is sent as NSE symbols only when the member turns the Watchlist chip on (it never leaves the browser otherwise).
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import type { Story, StoryReport } from "./world";

export type Level = "high" | "medium" | "low";
/** Importance (D111, task #646): v2's parts are reach, move, coverage, recency and official (an official release that reports a market event);
 *  v1's (D69) were official, coverage, india and recency. Both shapes are read, so a copy cached before the change still shows. */
export interface Importance {
  score: number; level: Level; label: string;
  parts: { reach?: number; move?: number; coverage: number; recency: number; official: number; india?: number };
}
/** One Indian sector a story reaches (market_gate.py): its NSE sector, how (a driver's channel rule, a market event, a named company, a global
 *  peer), and its page: the Sector Pulse group where the live board has one, else the desk filtered on the sector. */
export interface ReachSector { code: string; name: string; weight: number; via: "driver" | "event" | "company" | "peer" | "named"; why: string; industry: string | null; href?: string }
export interface ReachShare { symbol: string; name: string; sector: string | null; via: string; href?: string }
/** The market gate's decision on a story (D109): kept or dropped, the reason in plain words, and what it reaches. */
export interface Market {
  kept: boolean; code: string; reason: string; reasonLabel?: string | null; notice: string | null; event: Named | null; drivers?: string[];
  sectors: ReachSector[]; shares: ReachShare[]; officialEvent: boolean; move: number; rules?: string;
}
export interface Named { code: string; name: string }
export interface DeskReport extends StoryReport { detail?: string[] }
export interface TimelineStep { at: string; when: string; text: string; outlet: string; kind: string; outlets: number; reportId: number }
export interface DeskStory extends Omit<Story, "reports"> {
  importance: Importance; driver: Named | null; drivers: Named[]; sectors: Named[]; countries: string[]; tabs: string[]; markets: string[];
  corporate: string[]; outletNames: string[]; lastSeenText: string; lastSeenFull: string;
  /** Task #646: the market gate's decision and whether the story is about India alone ("domestic") or the world ("global", D112) */
  market?: Market; scope?: "global" | "domestic";
  reports?: DeskReport[]; timeline?: { steps: TimelineStep[]; more: number; moreText: string | null };
}
export interface DeskTotals { open: number; mediaItems24h: number; outlets24h: number; heldBack24h: number; heldBackText: string; updated: string | null; updatedText: string | null }
export interface DeskList { stories: DeskStory[]; count: number; total: number; offset: number; totals: DeskTotals; note: string; asOf: string }
export interface DeskOne { stories: DeskStory[]; totals: DeskTotals; note: string; asOf: string }
export interface Chip { id: string; label: string; n: number }
export interface DeskCounts {
  total: number; tabs: Chip[]; markets: Chip[]; corporate: Chip[]; countries: { code: string; name: string; n: number }[]; top20: number;
  outlets: { name: string; n: number }[]; drivers: (Named & { n: number })[]; sectors: (Named & { n: number })[]; importance: Chip[]; official: number;
  languages: (Named & { n: number })[]; top20Codes: string[]; totals: DeskTotals; asOf: string;
  /** Part 17 (task #642, D95): Part 10's matched drivers and the NSE sectors they reach through Part 9's rules (a heat-map cell's link sets both) */
  tagged?: (Named & { n: number })[]; reach?: (Named & { n: number })[];
}

/** The filters the address carries, exactly as the routes read them. */
// tagged and reach (Part 17, task #642): a sector heat cell opens the desk on its driver's matched stories that reach its sector
export const LIST_KEYS = ["market", "corporate", "country", "outlet", "driver", "sector", "lang", "tagged", "reach"] as const;
export type ListKey = (typeof LIST_KEYS)[number];
export const FILTER_KEYS = ["tab", ...LIST_KEYS, "importance", "official", "q", "hours"] as const;
export const HOURS = [6, 24, 48, 72] as const;
// Task #646 (D111): the ranking is importance v2 (an official release is 10 of 100 points), so neither line says "official releases first";
// both name the ranking's parts. DESK_HEAD (task #631) is the header's line, two lines on a phone; DESK_LINE stays the page's search description.
export const DESK_LINE = "Market-moving world news, ranked by how a story reaches Indian sectors and shares, then its market move, how widely it is covered and how recent it is.";
export const DESK_HEAD = "Market-moving world news, ranked by how it reaches Indian sectors and shares.";
export const DISCLAIMER = "FinLit's Global Desk describes world events and how they are reported. It is not a recommendation. Information only, not investment advice.";
export const AI_NOTE = "A one-line summary marked \"AI-assisted\" was written with FinLit's AI writing help from the outlets' headlines only, checked against FinLit's no-advice word list, and not reviewed by a person; otherwise the line of facts FinLit holds is shown.";
export const MEDIA_NOTE = "Each outlet's report shows its own headline, its name, the time and a link to read it at the publisher; FinLit never copies an article's text.";

export const listOf = (p: URLSearchParams, k: string): string[] => (p.get(k) || "").split(",").map((x) => x.trim()).filter(Boolean);

/** The address after one chip is pressed: the value is added to or taken out of its filter's list. */
export function toggle(p: URLSearchParams, key: ListKey, value: string): URLSearchParams {
  const n = new URLSearchParams(p);
  const cur = listOf(p, key);
  const next = cur.includes(value) ? cur.filter((x) => x !== value) : [...cur, value];
  if (next.length) n.set(key, next.join(",")); else n.delete(key);
  n.delete("story");
  return n;
}

/** The query string for the routes: the address's filters, plus the member's symbols when the Watchlist chip is on or an instrument is chosen. */
export function apiQuery(p: URLSearchParams, symbols: string[] = []): string {
  const q = new URLSearchParams();
  for (const k of FILTER_KEYS) { const v = p.get(k); if (v) q.set(k, v); }
  if (symbols.length) q.set("symbols", symbols.slice(0, 60).join(","));
  return q.toString();
}

/** How many filters are in use (the region tab and the time window are not counted: they always have a value). */
export function activeCount(p: URLSearchParams, symbols = 0): number {
  return LIST_KEYS.reduce((n, k) => n + listOf(p, k).length, 0) + (p.get("importance") ? 1 : 0) + (p.get("official") ? 1 : 0) + (p.get("q") ? 1 : 0) + (symbols ? 1 : 0);
}

export const useDeskStories = (on: boolean, qs: string, limit = 50) => useQuery<DeskList, ApiError>({
  queryKey: ["world", "desk", qs, limit], queryFn: () => apiGet<DeskList>(`/api/world/stories?${qs}${qs ? "&" : ""}limit=${limit}`),
  staleTime: 60_000, refetchInterval: 120_000, enabled: on, placeholderData: (prev) => prev,
});
export const useDeskCounts = (on: boolean, qs: string) => useQuery<DeskCounts, ApiError>({
  queryKey: ["world", "desk-counts", qs], queryFn: () => apiGet<DeskCounts>(`/api/world/counts${qs ? "?" + qs : ""}`), staleTime: 60_000,
  refetchInterval: 120_000, enabled: on, placeholderData: (prev) => prev,
});
export const useDeskStory = (id: number | null) => useQuery<DeskOne, ApiError>({
  queryKey: ["world", "desk-story", id], queryFn: () => apiGet<DeskOne>(`/api/world/stories/${id}`), staleTime: 60_000, enabled: id != null && id > 0,
});

/** The desk's keys (the design's shortcuts): "/" search, j and k move, Enter opens, Alt+Shift+F filters, Esc closes. Letters and Enter are left
 *  alone while the reader types in a field or uses a control's own Enter. */
/** Part 21 (task #650, D127): "o" opens like Enter, "?" shows the keys list, "g" starts a two-key jump to a panel (then m, c, d or b; `goPanel`). */
export type DeskKey = "search" | "next" | "prev" | "open" | "filters" | "close" | "help" | "go" | null;
export function deskKey(e: { key: string; code?: string; altKey?: boolean; shiftKey?: boolean; ctrlKey?: boolean; metaKey?: boolean; target?: EventTarget | null }): DeskKey {
  const t = e.target as HTMLElement | null;
  const tag = (t?.tagName || "").toLowerCase();
  const typing = tag === "input" || tag === "textarea" || tag === "select" || !!t?.isContentEditable;
  if (e.key === "Escape") return "close";
  if (e.altKey && e.shiftKey && !e.ctrlKey && !e.metaKey && (e.code === "KeyF" || e.key.toLowerCase() === "f")) return "filters";
  if (typing || e.ctrlKey || e.metaKey || e.altKey) return null;
  if (e.key === "/") return "search";
  if (e.key === "j") return "next";
  if (e.key === "k") return "prev";
  if (e.key === "Enter" && !(tag === "a" || tag === "button")) return "open";
  if (e.key === "o") return "open";
  if (e.key === "?") return "help";
  if (e.key === "g") return "go";
  return null;
}

/** The panel letters after "g" (Part 21, D127): m markets, c calendar, d the desk's stories, b the brief. */
export type GoPanel = "markets" | "calendar" | "desk" | "brief";
export const GO_KEYS: Record<string, GoPanel> = { m: "markets", c: "calendar", d: "desk", b: "brief" };
/** The second key of a "g" jump, pressed within `GO_MS` of the "g"; null for anything else (the jump is then dropped). */
export const GO_MS = 1500;
export function goPanel(gAt: number | null, now: number, key: string): GoPanel | null {
  if (gAt == null || now - gAt > GO_MS) return null;
  return GO_KEYS[key] ?? null;
}

/** "12 min ago", "3 h ago", "2 days ago"; "just now" under a minute (the table's relative time beside the IST time). */
export function ago(iso: string, now = Date.now()): string {
  const ms = now - new Date(iso).getTime();
  if (Number.isNaN(ms)) return "";
  if (ms < 60_000) return "just now";
  const m = Math.round(ms / 60_000);
  return m < 60 ? `${m} min ago` : m < 48 * 60 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} days ago`;
}

/** Filled dots out of three for an importance level, with the words for a screen reader. */
export const DOTS: Record<Level, number> = { high: 3, medium: 2, low: 1 };
export const importanceText = (i: Importance) => `Importance ${i.label.toLowerCase()}, ${Math.round(i.score)} of 100`;
export const partsText = (i: Importance) => i.parts.reach != null
  ? `India reach ${i.parts.reach} · Market move ${i.parts.move ?? 0} · Coverage ${i.parts.coverage} · Recency ${i.parts.recency} · Official market event ${i.parts.official} = ${i.score} of 100`
  : `Official release ${i.parts.official} · Coverage ${i.parts.coverage} · India ${i.parts.india} · Recency ${i.parts.recency} = ${i.score} of 100`;

/** The footer's line on how importance is worked out (v2, D111) and how the World tab orders stories (D112). */
export const IMPORTANCE_NOTE = "Only world news that moves a market and reaches an Indian sector or listed share is on the desk. Importance is worked out by FinLit from five parts, out of 100: how widely it reaches Indian sectors and shares (up to 35), the kind of market move it reports (up to 20), how many outlets carry it (up to 25), how recent its latest report is (up to 10, halving every 6 hours), and an official release that itself reports a market event (10). On the World tab a global story comes before a domestic one of the same level.";

/** A reached sector's address: its Sector Pulse page where FinLit has one, else the desk filtered on that sector. */
export const sectorHref = (x: Pick<ReachSector, "code" | "href">) => x.href || `/world?reach=${encodeURIComponent(x.code)}`;
export const shareHref = (x: Pick<ReachShare, "symbol" | "href">) => x.href || `/stocks/${encodeURIComponent(x.symbol)}`;
const VIA: Record<string, string> = { driver: "through the world driver", event: "through the event:", company: "named company", peer: "through the global peer", named: "named in the story" };
/** "Oil, Gas & Consumable Fuels: through the world driver Crude oil" (the pane's line for one reached sector). */
export const reachWhy = (x: ReachSector) => (x.via === "company" || x.via === "named" ? `${VIA[x.via]} ${x.why}` : `${VIA[x.via] || ""} ${x.why}`.trim());
/** The gate's reason without its "kept: " or "dropped: " word, with a capital first letter. */
export const reasonText = (m: Pick<Market, "reason">) => { const r = (m.reason || "").replace(/^(kept|dropped):\s*/, ""); return r ? r[0].toUpperCase() + r.slice(1) : ""; };
