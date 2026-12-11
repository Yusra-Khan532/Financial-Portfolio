// Saved feeds, alerts and exposure digests (Global Desk Part 19, docs/WORLD.md D117-D120, task #648; backend finlit/world/alerts.py, alerts_job.py and
// alerts_api.py). A saved feed is the desk's own address (lib/worldDesk.ts FILTER_KEYS, plus "wl" my watchlists, "hold" my holdings and "sym" one
// instrument), checked on the server; how many a member keeps follows the plan. Alerts, preferences and digests also need the world_alerts switch
// (/api/world/status flags.alerts; an administrator previews them while it is off). Describes, never advises: exposure, not a forecast.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiSend, type ApiError } from "./api";
import { FILTER_KEYS } from "./worldDesk";

/** The address keys a saved feed keeps (the server checks each value; anything else is dropped). */
export const FEED_KEYS = [...FILTER_KEYS, "sym", "wl", "hold"] as const;
export const FEED_NAME_MAX = 60;
export const LABEL = "Exposure, not a forecast";
export const FEEDS_LINE = "A saved feed keeps the desk's filters under a name. Open it on the desk in one tap; switch its alerts on or off.";
export const ALERTS_HEAD = "Alerts and digests when a market-moving world story reaches what you follow.";

export interface SavedFeed {
  id: number; name: string; params: Record<string, string>; query: string; href: string; parts: string[]; alert: boolean; createdAt: string; updatedAt: string;
}
export interface FeedList { feeds: SavedFeed[]; limit: number; full: boolean; fullText: string | null; alerts: boolean; label: string }
export interface PlanParts { feeds: boolean; shares: boolean; funds: boolean; instant: boolean }
export interface Reached { where: "feed" | "holding" | "watchlist" | "fund"; whereLabel: string; name: string; symbol?: string | null; kindLabel: string; line: string | null }
export interface MemberAlert {
  id: number; storyId: number; title: string; body: string; href: string; status: "sent" | "queued" | "capped" | "expired"; statusLabel: string;
  when: string; at: string; reached: Reached[];
}
export interface AlertList { alerts: MemberAlert[]; line: string; label: string; disclaimer: string; released: boolean; parts: PlanParts; locks: string[] }
export interface Prefs {
  holdings: boolean; watchlists: boolean; emailAlerts: boolean; quietStart: number; quietEnd: number; dailyCap: number;
  digestDaily: boolean; digestWeekly: boolean; digestEmail: boolean;
}
export interface PrefsView { prefs: Prefs; capChoices: number[]; parts: PlanParts; locks: string[] }
export interface DigestStory {
  id: number; title: string; headlineHeld: boolean; href: string; outlet: string; outlets: number; when: string; lastSeen: string; importance: string | null;
  how: string | null; kindLabel: string | null; line: string | null; driver: string | null;
}
export interface DigestGroup { key: string; name: string; href: string; symbol?: string; stories: DigestStory[]; more: number }
export interface DigestDriver { code: string; name: string; href: string; channel: string; reaches: string[]; stories: DigestStory[] }
export interface Digest {
  id?: number; preview?: boolean; period: "daily" | "weekly"; label: string; line: string; from: string; to: string; periodText: string; builtAt: string;
  stories: number; holdings: DigestGroup[]; watchlist: DigestGroup[]; funds: DigestGroup[]; feeds: DigestGroup[]; drivers: DigestDriver[];
  empty: string | null; locked: Record<string, string>; method: string[]; label2: string; disclaimer: string;
}
export interface DigestRow { id: number; period: "daily" | "weekly"; label: string; periodText: string; stories: number; builtAt: string }

/** The desk's address as a saved feed's parameters: only the keys a feed keeps, each as the desk has it. */
export function feedParams(p: URLSearchParams): Record<string, string> {
  const out: Record<string, string> = {};
  for (const k of FEED_KEYS) { const v = p.get(k); if (v) out[k] = v; }
  return out;
}

/** True when the desk's address carries something to save (a filter, a region, a time window, an instrument, my lists). */
export const hasFeed = (p: URLSearchParams) => Object.keys(feedParams(p)).length > 0;

/** Task #648 (Part 19): the NSE symbols still held in the equity portfolio (buys less sales, owned rows only), for the desk's "My holdings". */
export function heldSymbols(rows: { symbol: string; qty: number; owned?: boolean; side?: "sell" }[]): string[] {
  const net = new Map<string, number>();
  for (const r of rows) {
    if (r.owned === false || !r.symbol || !(r.qty > 0)) continue;
    const k = r.symbol.toUpperCase();
    net.set(k, (net.get(k) || 0) + (r.side === "sell" ? -r.qty : r.qty));
  }
  return [...net].filter(([, q]) => q > 1e-9).map(([k]) => k).sort();
}

/** True when a saved feed is the desk's address as it stands (the feed's own parameters, nothing added or taken away). */
export function sameFeed(f: { params: Record<string, string> }, p: URLSearchParams): boolean {
  const a = feedParams(p), b = f.params;
  const ka = Object.keys(a), kb = Object.keys(b);
  return ka.length === kb.length && ka.every((k) => a[k] === b[k]);
}

/** "22:00 to 07:00 IST" from two hours. */
export const hh = (h: number) => `${String(h).padStart(2, "0")}:00`;
export const quietText = (a: number, b: number) => (a === b ? "No quiet hours" : `${hh(a)} to ${hh(b)} IST`);

const no4xx = (n: number, e: ApiError | null) => n < 1 && ![401, 403, 404].includes(e?.status ?? 0);

export const useFeeds = (on: boolean) => useQuery<FeedList, ApiError>({
  queryKey: ["world", "feeds"], queryFn: () => apiGet<FeedList>("/api/world/feeds"), staleTime: 30_000, enabled: on, retry: no4xx,
});
export const useAlerts = (on: boolean) => useQuery<AlertList, ApiError>({
  queryKey: ["world", "alerts"], queryFn: () => apiGet<AlertList>("/api/world/alerts"), staleTime: 60_000, enabled: on, retry: no4xx,
});
export const usePrefs = (on: boolean) => useQuery<PrefsView, ApiError>({
  queryKey: ["world", "alert-prefs"], queryFn: () => apiGet<PrefsView>("/api/world/alerts/prefs"), staleTime: 60_000, enabled: on, retry: no4xx,
});
export const useDigests = (on: boolean) => useQuery<{ digests: DigestRow[] }, ApiError>({
  queryKey: ["world", "digests"], queryFn: () => apiGet<{ digests: DigestRow[] }>("/api/world/digests"), staleTime: 5 * 60_000, enabled: on, retry: no4xx,
});
export const useDigest = (on: boolean, id: number | null, period: "daily" | "weekly") => useQuery<{ digest: Digest }, ApiError>({
  queryKey: ["world", "digest", id ?? `preview-${period}`],
  queryFn: () => apiGet<{ digest: Digest }>(id ? `/api/world/digests/${id}` : `/api/world/digest/preview?period=${period}`),
  staleTime: 5 * 60_000, enabled: on, retry: no4xx,
});

export function useFeedActions() {
  const qc = useQueryClient();
  const done = () => qc.invalidateQueries({ queryKey: ["world", "feeds"] });
  return {
    add: useMutation<{ feed: SavedFeed }, ApiError, { name: string; params: Record<string, string> }>({
      mutationFn: (b) => apiSend("POST", "/api/world/feeds", b), onSuccess: done }),
    edit: useMutation<{ feed: SavedFeed }, ApiError, { id: number; name?: string; alert?: boolean }>({
      mutationFn: ({ id, ...b }) => apiSend("PATCH", `/api/world/feeds/${id}`, b), onSuccess: done }),
    remove: useMutation<{ deleted: number }, ApiError, number>({ mutationFn: (id) => apiSend("DELETE", `/api/world/feeds/${id}`), onSuccess: done }),
  };
}

export function useSavePrefs() {
  const qc = useQueryClient();
  return useMutation<PrefsView, ApiError, Partial<Prefs>>({
    mutationFn: (b) => apiSend("PUT", "/api/world/alerts/prefs", b),
    onSuccess: (v) => qc.setQueryData(["world", "alert-prefs"], v),
  });
}
