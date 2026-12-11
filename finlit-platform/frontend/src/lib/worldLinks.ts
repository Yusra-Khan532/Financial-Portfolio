// Global links (Global Desk Part 18, docs/WORLD.md D113-D116, task #647; backend finlit/world/links.py and links_api.py): the world drivers and
// the Global Desk stories of the last 7 days that reach one company, one Sector Pulse group or one fund, and HOW each reaches it (the story names
// the company; a figure from the company's own report; a channel rule on its sector, industry or basic industry; a fund's holdings). The server
// cuts each part to the reader's plan and says what it took out (`locked`); this file only types the answer and asks for it.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type LinksKind = "stock" | "sector" | "fund" | "etf";
export type LinkHow = "direct" | "filing" | "rule";

export interface LinkRoute {
  channel: string; mechanism: string; channelLine: string; code: string; level: string; target: string; sector: string;
  effect: "tailwind" | "headwind" | "mixed" | ""; effectLabel: string; strength: string; strengthLabel: string; line: string; why: string; caveat: string;
}
export interface LinkFact {
  type: string; typeLabel: string; metric: string; label: string; shown: string; fyLabel: string; line: string; via?: string;
  source: { url: string | null; title: string | null; page: number | null; quote: string | null };
  symbol?: string; company?: string; href?: string;
}
export interface LinkDefault { label: string; shown: string; line: string; levelName: string; basisLabel: string; note: string }
export interface LinkNote { channel: string; line: string; why: string; basisLabel: string; effectLabel: string; strengthLabel: string; caveat: string }
export interface LinkHeat { sector: string; sectorCode: string; intensity: number; step: number; deskHref: string; label: string }
export interface LinkHolding { name: string; symbol: string | null; share: number; href: string | null; via: string }
export interface LinkDriver {
  code: string; name: string; family: string; move: string; href: string; active: boolean; stories: number; activeText: string; deskHref: string | null;
  routes: LinkRoute[]; moreRoutes: number; facts: LinkFact[]; notes: LinkNote[]; heat: LinkHeat[]; via: ("rule" | "filing" | "note")[];
  /** funds only */
  share?: number; holdingsCount?: number; shareLine?: string; sectors?: { name: string; share: number }[]; holdings?: LinkHolding[];
  moreHoldings?: number; disclosed?: number | null; disclosedLine?: string | null;
}
export interface LinkCard {
  label: string; reviewed: boolean; tierLabel: string; href: string;
  sectors: { text: string; driverName: string; target: string; level: string; effectLabel: string; tierLabel: string }[];
  companies: { text: string; fact: string }[];
}
export interface LinkStory {
  id: number; title: string; outlet: string | null; outlets: number | null; lastSeen: string; lastSeenText: string; href: string; how: LinkHow;
  links: { kind: LinkHow; kindLabel: string; line: string; driver: string | null }[]; cards?: LinkCard[];
}
export interface LinkStatRow { driver: string | null; factor?: string; trigger?: string; status: string; line: string }
export interface LinkStats {
  caption: string;
  sector?: { code: string | null; name: string | null; rows: LinkStatRow[]; analogs: LinkStatRow[]; why: string | null; asOf?: string | null } | null;
  company?: { rows: LinkStatRow[]; events: { kind: string; day0: string | null; line: string }[]; why: string | null; held?: boolean };
}
export interface LinkLock { plans: string; detail: string; stories?: number; facts?: number; sectorStats?: boolean }
export interface LinksView {
  kind: LinksKind; key: string; name: string; title: string; label: string; line: string; window: string; windowLabel: string; asOf: string; asOfIst: string;
  place?: { sector?: string | null; industry?: string | null; basicIndustry?: string | null; nodes?: { code: string; level: string; name: string; sector: string }[] } | null;
  placeWhy?: string | null;
  drivers: LinkDriver[]; driversWhy: string | null; stories: LinkStory[]; moreStories: number; storiesEmpty: string | null;
  facts?: LinkFact[]; factsWhy?: string | null; defaults?: LinkDefault[];
  coverage?: { equity: number; placed: number; abroad: number; unplaced: number; other: number; line: string } | null;
  portfolio?: { asOf: string | null; source: string | null; sourceUrl: string | null; holdings: number } | null;
  labels?: { fact?: string; default?: string; kinds?: Record<string, string>; heat?: string };
  stats?: LinkStats | null; method: string[]; reverseNote: string; disclaimer: string; deskHref?: string; exposureHref?: string;
  locked: { company?: LinkLock; gold?: LinkLock; platinum?: LinkLock }; level?: string; show?: string;
}

export function linksUrl(kind: LinksKind, key: string, show?: string | null): string {
  const k = encodeURIComponent(kind === "stock" || kind === "etf" ? key.toUpperCase() : key);
  return `/api/world/links/${kind}/${k}${kind === "sector" && show === "sectors" ? "?show=sectors" : ""}`;
}

/** Asked only once the block is on screen and the desk is open to this reader (the routes answer 403 desk_closed otherwise). */
export const useWorldLinks = (kind: LinksKind, key: string, enabled: boolean, show?: string | null) => useQuery<LinksView, ApiError>({
  queryKey: ["world", "links", kind, key, show || ""], queryFn: () => apiGet<LinksView>(linksUrl(kind, key, show)), staleTime: 5 * 60_000,
  enabled: enabled && !!key, retry: (n, e) => n < 1 && ![401, 403, 404].includes(e?.status ?? 0),
});

/** The plan lock a 403 carries (plan_required), or null. */
export function planLock(e: ApiError | null | undefined): { detail: string; plan: string } | null {
  return e?.status === 403 && e.body?.status === "plan_required" ? { detail: e.body.detail || "", plan: e.body.plan || "" } : null;
}

/** A source line for a disclosed figure: "Annual Report 2025-26, FY26, p. 112". */
export const sourceLine = (f: LinkFact) => [f.source.title || "The company's report", f.fyLabel, f.source.page ? `p. ${f.source.page}` : ""].filter(Boolean).join(", ");

/** One decimal; a holding too small to show at one decimal reads "under 0.1%", never a misleading 0.0%. */
export const pct = (x: number) => (x > 0 && x < 0.05 ? "under 0.1%" : `${x.toFixed(1)}%`);
