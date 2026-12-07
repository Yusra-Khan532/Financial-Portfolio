// The driver library (Global Desk Part 9, docs/WORLD.md, task #580; backend finlit/world/channels.py and channels_api.py). How each world driver
// reaches Indian sectors and companies: the channel, the NSE sector, industry or basic industry it touches, the direction it tends to push it and
// why. Behind the world_desk switch for members (the server answers 403 "desk_closed" until the owner turns it on); administrators always see it.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type Effect = "tailwind" | "headwind" | "mixed";
export type Strength = "strong" | "moderate" | "weak";
export interface Source { title: string; url: string; publisher: string; date: string }
export interface Reading {
  key: string; label: string; unit: string; value: number | null; asOf?: string; since?: string | null; change?: number | null;
  changeUnit?: "points" | "%"; source?: string; delay?: string; why: string | null;
}
export interface Rule {
  id: number; channel: string; level: "sector" | "industry" | "basic_industry"; levelLabel: string; code: string; name: string; sector: string;
  industry: string | null; macroSector: string; effect: Effect; effectLabel: string; tends: string; why: string; line: string; strength: Strength;
  strengthLabel: string; caveat: string; sources: Source[]; companies: number | null; pulse: { slug: string; name: string; show: string } | null;
  version: number; updatedAt: string | null;
}
export interface CompanyNote {
  id: number; channel: string; symbol: string; name: string; industry: string | null; effect: Effect; effectLabel: string; tends: string; why: string;
  line: string; basis: string; basisLabel: string; strength: Strength; strengthLabel: string; caveat: string; sources: Source[];
}
export interface DriverChannel { code: string; name: string; line: string; mechanism: string; mechanismLabel: string; rules: Rule[]; companies: CompanyNote[] }
export interface DriverCounts { channels: number; targets: number; sectors: number; companies: number; tailwind: number; headwind: number; mixed: number }
export interface DriverSummary {
  code: string; name: string; family: string; familyLabel: string; cadence: string; what: string; move: string; moveLine: string; note: string;
  reviewedBy: string; reviewedAt: string | null; version: number; reading: Reading | null; counts: DriverCounts; sectors: string[]; channelCodes: string[];
}
export interface Driver extends Omit<DriverSummary, "channelCodes"> { sources: Source[]; channels: DriverChannel[]; events: { code: string; name: string }[] }
export interface Channel { code: string; name: string; line: string; mechanism: string; mechanismLabel: string; rules: number }
export interface Labels { effect: Record<Effect, string>; effectLine: Record<Effect, string>; strength: Record<Strength, string>; level: Record<string, string>; basis: Record<string, string> }
interface Common { labels: Labels; reverseNote: string; disclaimer: string; asOf: string }
export interface DriversView extends Common { drivers: DriverSummary[]; channels: Channel[]; counts: { drivers: number; rules: number; companies: number; sectors: number } }
export interface DriverView extends Common { driver: Driver; drivers: { code: string; name: string; familyLabel: string }[]; channels: Channel[] }
export interface SectorRow { driver: string; driverName: string; channel: string; channelName: string; level: string; name: string; effect: Effect; strength: Strength; line: string }
export interface SectorsView extends Common { sectors: { sector: string; macroSector: string; rules: SectorRow[]; counts: { drivers: number } & Record<Effect, number> }[] }

const opts = { staleTime: 5 * 60_000, retry: (n: number, e: ApiError) => e?.status !== 403 && e?.status !== 404 && n < 2 };
/** `on`: the desk is open to this caller (GET /api/world/status); while it is closed nothing is asked, so a member's console stays clean. */
export const useDrivers = (on = true) => useQuery<DriversView, ApiError>({ queryKey: ["world", "drivers"], queryFn: () => apiGet<DriversView>("/api/world/drivers"),
  enabled: on, ...opts });
export const useDriver = (code: string) => useQuery<DriverView, ApiError>({
  queryKey: ["world", "driver", code], queryFn: () => apiGet<DriverView>(`/api/world/drivers/${encodeURIComponent(code)}`), enabled: !!code, ...opts,
});
export const useWorldSectors = (on: boolean) => useQuery<SectorsView, ApiError>({
  queryKey: ["world", "sectors"], queryFn: () => apiGet<SectorsView>("/api/world/sectors"), enabled: on, ...opts,
});

/** The direction's word and its mark: the shape differs, so colour is never the only signal (up for tailwind, down for headwind, both for mixed). */
export const EFFECT_MARK: Record<Effect, string> = { tailwind: "▲", headwind: "▼", mixed: "◆" };
export const EFFECT_WORD: Record<Effect, string> = { tailwind: "Tailwind", headwind: "Headwind", mixed: "Mixed" };

/** "Brent crude US$77.50 a barrel" style figure: the value with its unit. */
export function readingValue(r: Reading): string {
  if (r.value == null) return "—";
  const v = r.value;
  const n = (d: number) => v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
  if (r.unit === "%") return `${n(2)}%`;
  if (r.unit === "₹") return `₹${n(2)}`;
  if (r.unit.startsWith("US$")) return `US$${n(2)}${r.unit.includes("/") ? ` per ${r.unit.split("/")[1] === "bbl" ? "barrel" : r.unit.split("/")[1]}` : ""}`;
  return n(2);
}

/** The change over about a month, in words: "up 10.7% since 2 Nov" / "down 0.15 points since 2 Nov"; "" when there is none. */
export function readingChange(r: Reading, fmt: (iso: string) => string): string {
  if (r.change == null || !r.since) return "";
  if (r.change === 0) return `unchanged since ${fmt(r.since)}`;
  const word = r.change > 0 ? "up" : "down";
  const size = Math.abs(r.change).toLocaleString("en-IN", { maximumFractionDigits: 2 });
  return `${word} ${size}${r.changeUnit === "%" ? "%" : " points"} since ${fmt(r.since)}`;
}

/** The Sector Pulse page of a rule's group, when the live board has one. */
export const pulseHref = (p: Rule["pulse"]) => (p ? `/sectors/${p.slug}${p.show === "sectors" ? "?show=sectors" : ""}` : null);

/** Rules of a driver after the direction filter, channel by channel; channels left with nothing are dropped. */
export function filterChannels(chs: DriverChannel[], effect: Effect | ""): DriverChannel[] {
  if (!effect) return chs;
  return chs.map((c) => ({ ...c, rules: c.rules.filter((r) => r.effect === effect), companies: c.companies.filter((x) => x.effect === effect) }))
    .filter((c) => c.rules.length || c.companies.length);
}

/** Drivers grouped by family, in the server's order. */
export function byFamily<T extends { familyLabel: string }>(ds: T[]): [string, T[]][] {
  const m = new Map<string, T[]>();
  for (const d of ds) { const l = m.get(d.familyLabel) || []; l.push(d); m.set(d.familyLabel, l); }
  return [...m.entries()];
}
