// Global Desk Part 10 (task #592, docs/WORLD.md D75, D76): the story impact card's data, "How this reaches India" (backend finlit/world/impact_api.py).
// For one story: the world drivers FinLit's rules matched it to (at most three, each with what matched), the channels each reaches India through, and
// the NSE sectors, industries and basic industries Part 9's rules name, each with its mechanism line, why, caveat and Sector Pulse link. The names
// of the companies classified in a sector come only to signed-in members (companyList); a visitor gets the count. state: "linked", "none" (read,
// nothing matched: "No India link found") or "pending" (not read by the rules yet). Never a company-level direction.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import { dateFormat } from "./format";
import type { Effect, Rule, Strength } from "./worldDrivers";

export type ImpactMethod = "keyword" | "entity" | "gdelt-theme" | "provider";
export interface ImpactBecause { method: ImpactMethod; label: string; items: string[]; line: string }
export interface ImpactCompany { symbol: string; name: string; href: string }
export interface ImpactRule {
  level: string; levelLabel: string; name: string; sector: string; effect: Effect; effectLabel: string; strength: Strength; strengthLabel: string;
  line: string; why: string; caveat: string; pulse: Rule["pulse"]; companies: number | null;
  /** Signed-in members only: the companies classified here, the largest by market value first (at most 8). */
  companyList?: ImpactCompany[];
}
export interface ImpactChannel { code: string; name: string; line: string; mechanismLabel: string; rules: ImpactRule[] }
export interface ImpactDriver {
  code: string; name: string; familyLabel: string; move: string; moveLine: string; score: number; match: "strong" | "clear" | "some";
  matchLabel: string; items: number; because: ImpactBecause[]; channels: ImpactChannel[]; href: string; sectors: string[];
}
export interface StoryImpact {
  storyId: number; title: string; state: "linked" | "none" | "pending"; drivers: ImpactDriver[];
  noLink: { title: string; why: string } | null; signedIn: boolean; companiesNote: string; caveats: string[]; disclaimer: string;
  asOf: { taggedAt: string | null; rules: string | null; library: string | null };
  /** Part 15 (task #643): the impact card v2, or null (the v1 card alone). Absent from an older server. */
  v2?: ImpactV2 | null;
}

/** One story's card; asked only when `enabled` (the card is open and the desk is open to the reader: the route answers 403 otherwise). */
export const useStoryImpact = (id: number, enabled = true) => useQuery<StoryImpact, ApiError>({
  queryKey: ["world", "impact", id], queryFn: () => apiGet<StoryImpact>(`/api/world/stories/${id}/impact`), staleTime: 60_000,
  enabled: enabled && id > 0,
});

/** "7 Dec 2026, 11:30 am IST" (the house date style), or null for no time. */
export function impactWhen(iso: string | null): string | null {
  if (!iso) return null;
  const t = Date.parse(iso);
  if (!Number.isFinite(t)) return null;
  return dateFormat({ day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" })
    .format(new Date(t)) + " IST";
}

/** How many sector lines a driver carries, for the summary line. */
export const ruleCount = (d: ImpactDriver) => d.channels.reduce((n, c) => n + c.rules.length, 0);

// Global Desk Part 15 (task #643, docs/WORLD.md D97 to D104): the impact card v2, in `v2` of the same route (null: no v2 card for this story, or
// its card waits for review or was rejected; the v1 card is then the whole card, exactly as before). "card": the evidenced lines, each citing
// FinLit's rule, figures and filings; "insufficient": no line passed every check, a notice above the v1 card. The plan decides the parts: everyone
// the sector lines, tiers and criteria; company rows from the Equity plans up (`locked.companies` below that); the evidence detail on Gold and
// Platinum (`locked.evidence` below that, and each line's `stats` and `cites` come empty).
export type ImpactTier = "high" | "medium" | "low";
export interface ImpactEvent {
  type: string; name: string; family: string; priority: boolean; scheduled: boolean; scheduledLabel: string; novelty: string; noveltyLabel: string;
  figure: string | null; magnitudeLabel: string;
  magnitude: { key: string; label: string; line: string; z: number; level: string; date: string } | null;
}
export interface ImpactStat { id: string; kindLabel: string; line: string }
export interface ImpactV2Sector {
  id: string; driver: string; driverName: string; channel: string; channelName: string; target: string; level: string; levelLabel: string; sector: string;
  effect: Effect; effectLabel: string; ruleLine: string; why: string; caveat: string; text: string; tier: ImpactTier; tierLabel: string; tierWhy: string[];
  cites: string[]; stats: ImpactStat[]; pulse: Rule["pulse"];
}
export interface ImpactFiling { url: string | null; title: string | null; page: number | null }
export interface ImpactV2Company {
  id: string; symbol: string; name: string; href: string; rule: string; target: string; text: string; cites: string[];
  fact: { line: string; label?: string; shown?: string; fyLabel?: string; typeLabel?: string; source?: ImpactFiling };
}
export interface ImpactEvidence { id: string; kind: string; kindLabel: string; line: string; source?: ImpactFiling }
export interface ImpactLock { count: number; plans: string }
export interface ImpactV2Card {
  engine: string; title: string; state: "card"; storyId: number; event: ImpactEvent; move?: { basis: string; line: string };
  sectors: ImpactV2Sector[]; companies: ImpactV2Company[]; evidence: ImpactEvidence[]; tier: ImpactTier; tierLabel: string; criteria: string[];
  caveats: string[]; disclaimer: string; label: string; reviewed: boolean; cardId: number; writtenAt: string | null; reviewedAt: string | null;
  level?: "free" | "equity" | "gold" | "admin"; locked?: { companies?: ImpactLock; evidence?: ImpactLock };
}
export interface ImpactV2Insufficient { engine: string; title: string; state: "insufficient"; storyId: number; event: ImpactEvent; why: string; reason: string; disclaimer: string }
export type ImpactV2 = ImpactV2Card | ImpactV2Insufficient;

/** A filing's address, only when it is a plain https link (opened in a new tab). Pure: tested. */
export function filingHref(s: ImpactFiling | undefined | null): string | null {
  if (!s?.url) return null;
  try {
    const u = new URL(s.url);
    return u.protocol === "https:" ? u.toString() : null;
  } catch {
    return null;
  }
}

/** "Annual report 2025-26, page 112": a filing link's words. Pure: tested. */
export const filingWords = (s: ImpactFiling | undefined | null): string =>
  [s?.title || "The company's filing", s?.page ? `page ${s.page}` : ""].filter(Boolean).join(", ");
