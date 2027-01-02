import { calmCaps } from "./changeWords";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "./api";
import type { ListLeadFeed } from "./watchlistPack";
import { dateFormat } from "./format";

/** The Leader / In line / Laggard label of a stock. Everything shown on the site (the line under the name, the Peers table, the bottom section)
 *  reads this one object, so the copy cannot disagree between them. It describes past price performance only. */
export type LeadLabel = "leader" | "in_line" | "laggard";
export type Direction = "gaining" | "weakening" | null;
/** `rawLabel` is that peer's own answer this week; it differs from `label` (the published one) while the stability rule waits for a second weekly run. */
export type LeadPeer = { symbol: string; name: string | null; rank: number; label: LeadLabel; rawLabel?: LeadLabel | null; direction: Direction; rel13: number | null; rel52: number | null; rel52Market: number | null; marketCap: number | null };
/** `source` "spec" is the developer spec's own backtest (since 2005); "site" (or absent) is this site's, from the weekly prices it stores. */
export type Reliability = { tier: "consistent" | "mixed" | "not_reliable" | "insufficient"; hitRate6m: number | null; checks: number; from: string | null; to: string | null; periods: { years: string; hitRate6m: number; checks?: number }[]; sentence?: string; source?: "spec" | "site" };
/** A company on the group's list (or in its industry) that was left out of this week's ranking, with the reason in words. */
export type NotRanked = { symbol: string; name: string; reason: "history" | "stale" | "liquidity" | "no_prices" | "not_covered" | string; text: string };
export type LeadParts = { rank: string; sector: { pts: string; name: string; v: number | null }; market: { pts: string; name: string; v: number | null } | null; direction: Direction };
export type LeadDisplay = { chip: string | null; line: string; parts?: LeadParts; note: string | null; tooltip: string | null; benchmarkNote?: string; pending?: string | null };
/** Task #409: the reading waiting for a second weekly run, or null. Shown only when the server says a reading is pending (`display.pending`, from the
 *  weekly record's pending_to): a week without a rank, or a reading that already became the label, is never "→ …?". */
export const pendingOf = (lead: { label: LeadLabel; rawLabel?: LeadLabel | null; display?: LeadDisplay }): LeadLabel | null =>
  lead.display?.pending && lead.rawLabel && lead.rawLabel !== lead.label ? lead.rawLabel : null;
export type LeadershipOn = {
  available: true; asOf: string; stale: boolean; held: boolean;
  /** `source` "list" is the indicator's peer list (`listed` names on it, as of `listAsOf`); "industry" (or absent, on older data) is the data provider's industry. */
  peerGroup: { id: string; name: string; short: string; kind: "industry" | "sector" | "basic_industry"; ranked: number; source?: "list" | "industry"; listed?: number | null; listAsOf?: string | null; leaderSlots?: number };
  benchmarks: { sector: { code: string | null; name: string; kind: "index" | "peer_average"; ret52: number | null }; market: { code: string; name: string; ret52: number | null } | null };
  rel: { w13: number | null; w26: number | null; w52: number | null; w52Market: number | null };
  rank: number; label: LeadLabel; rawLabel: LeadLabel | null; direction: Direction; fundamentalNote: "below_peers" | "stronger_than_price" | null;
  fundamentalRank: number | null; fundamentalOf: number | null; labelSince: string | null; sectorReliability: Reliability; display: LeadDisplay; peers: LeadPeer[];
  /** Absent on an answer from before the peer lists. `runs52`: the published labels over the last 52 weeks (a count of the weekly checks that exist). */
  notRanked?: NotRanked[]; runs52?: { leader: number; in_line: number; laggard: number; total: number } | null;
  /** Task #408: the record's latest row changed the label in a real weekly run, and that row's week. */
  changed?: boolean | null; weekEnd?: string | null;
};
export type LeadershipOff = { available: false; reason: "history" | "stale" | "liquidity" | "group" | "hidden" | "pending" | "not_compared"; asOf?: string; display?: LeadDisplay };
export type Leadership = LeadershipOn | LeadershipOff;
export type LeadRun = { date: string; rank: number; ranked: number; label: LeadLabel; rawLabel?: LeadLabel | null; direction: Direction; rel13?: number | null; rel52: number | null; rel52Market: number | null };
export type LeadHistory = { available: boolean; rows: LeadRun[]; series: { dates: string[]; stock: (number | null)[]; sector: (number | null)[] | null; market: (number | null)[] | null } | null };

/** "ETERNAL Ltd" reads "Eternal Ltd" in the peer list, as at the top of the page. */
const calmNames = (l: Leadership): Leadership => ("peers" in l && l.peers ? { ...l, peers: l.peers.map((p) => (p.name ? { ...p, name: calmCaps(p.name) } : p)) } : l);
const retry = (n: number, e: unknown) => !(e instanceof ApiError && e.status < 500) && n < 1;
export const useLeadership = (symbol: string, enabled = true) =>
  useQuery<Leadership, ApiError>({ queryKey: ["leadership", symbol], queryFn: () => apiGet<Leadership>(`/api/stocks/${encodeURIComponent(symbol)}/leadership`).then(calmNames), staleTime: 15 * 60_000, retry, enabled: enabled && !!symbol });
export const useLeadershipHistory = (symbol: string, enabled = true) =>
  useQuery<LeadHistory, ApiError>({ queryKey: ["leadership-history", symbol], queryFn: () => apiGet<LeadHistory>(`/api/stocks/${encodeURIComponent(symbol)}/leadership-history`), staleTime: 15 * 60_000, retry, enabled: enabled && !!symbol });

/** The peer label of every stock on a watchlist (/api/leadership/list), asked in pieces of 300 symbols and merged into one answer. */
export const useLeadershipList = (symbols: string[], enabled = true) => {
  const key = [...new Set(symbols)].sort();
  return useQuery<ListLeadFeed, ApiError>({
    queryKey: ["leadership-list", key.join(",")], staleTime: 15 * 60_000, retry, enabled: enabled && key.length > 0,
    queryFn: async () => {
      const parts: string[][] = [];
      for (let i = 0; i < key.length; i += 300) parts.push(key.slice(i, i + 300));
      const got = await Promise.all(parts.map((p) => apiGet<ListLeadFeed>(`/api/leadership/list?symbols=${encodeURIComponent(p.join(","))}`)));
      const off = got.find((g) => !g.available);
      if (off) return off;
      return { available: true, asOf: (got[0] as Extract<ListLeadFeed, { available: true }>).asOf, recordWeek: (got[0] as Extract<ListLeadFeed, { available: true }>).recordWeek ?? null, rows: Object.assign({}, ...got.map((g) => (g as Extract<ListLeadFeed, { available: true }>).rows)) };
    },
  });
};

export const LABEL_WORD: Record<LeadLabel, string> = { leader: "Leader", in_line: "In line", laggard: "Laggard" };
const MINUS = "−";
/** A fraction as percentage points with one decimal and a real minus sign: 0.012 -> "+1.2", -0.072 -> "−7.2". */
export const pts = (x: number | null | undefined, plus = true): string => {
  if (x == null || !Number.isFinite(x)) return "—";
  const v = Math.round(x * 1000) / 10;
  return (v > 0 && plus ? "+" : v < 0 ? MINUS : "") + Math.abs(v).toFixed(1);
};
export const tone = (x: number | null | undefined): "up" | "down" | "flat" => (x == null || Math.abs(x) < 0.0005 ? "flat" : x > 0 ? "up" : "down");
export const ordinal = (n: number): string => `${n}${n % 100 >= 10 && n % 100 <= 20 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[n % 10] || "th"}`;
export const monthYear = (iso: string): string => dateFormat({ month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(iso + "T00:00:00Z"));

/** The sentence over the rank-history chart: the story in words. */
export function rankStory(name: string, rows: LeadRun[]): string {
  if (!rows.length) return "";
  const n = rows.length, count = (l: LeadLabel) => rows.filter((r) => r.label === l).length;
  const best = (["leader", "laggard", "in_line"] as LeadLabel[]).reduce((a, l) => (count(l) > count(a) ? l : a), "in_line" as LeadLabel);
  const where = best === "leader" ? "in the leader zone" : best === "laggard" ? "in the laggard zone" : "in the middle of its peers";
  return `${name} has been ${where} in ${count(best)} of ${n} checks since ${monthYear(rows[0].date)}`;
}

/** Words for the conclusion of the relative-strength chart (read out by screen readers). */
export function relativeSentence(name: string, bench: string, last: number | null, range: string): string {
  if (last == null) return `${name} against ${bench}: not enough data for this range.`;
  const d = Math.round((last - 100) * 10) / 10;
  if (d === 0) return `Over ${range}, ${name} has matched ${bench}.`;
  return `Over ${range}, ${name} has ${d > 0 ? "outperformed" : "been behind"} ${bench} by ${Math.abs(d).toFixed(1)} points.`;
}

/** The two figures that say what the table is measured against, in words (the sector index, or the peers' average when there is none). */
export const sectorBench = (lead: Pick<LeadershipOn, "benchmarks">): string => (lead.benchmarks.sector.kind === "peer_average" ? "the average of its ranked peers" : lead.benchmarks.sector.name);

/** The "Peers" line under the table's header: where the peer group comes from. */
export function groupSourceLine(lead: Pick<LeadershipOn, "peerGroup">): string {
  const g = lead.peerGroup;
  if (g.source === "list") {
    const of = g.listed != null && g.listed > g.ranked ? `${g.ranked} of the ${g.listed} names on the list are ranked` : `all ${g.ranked} names on the list are ranked`;
    return `Peer group: the ${g.name} list${g.listAsOf ? `, as of ${dateFormat({ day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(g.listAsOf + "T00:00:00Z"))}` : ""}; ${of}.`;
  }
  const level = g.kind === "sector" ? "sector" : g.kind === "basic_industry" ? "basic industry" : "industry";   // NSE's levels (task #192)
  return `Peer group: companies in the same ${level} (${g.name}), ${g.ranked} ranked.`;
}
