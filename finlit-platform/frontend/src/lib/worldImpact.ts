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
