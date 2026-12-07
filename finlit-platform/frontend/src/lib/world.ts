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
  /** Part 1: where its figures appear ("On FinLit's public pages", "Trading Lab only", "Used inside FinLit; not shown as figures") */
  shown?: string;
}
export interface WorldSources { sources: WorldSource[]; count: number; active: number; aiNote: string; disclaimer: string; asOf: string }
export interface WorldStatus { desk: boolean; adminOnly: boolean }

export const useWorldSources = () => useQuery<WorldSources, ApiError>({
  queryKey: ["world", "sources"], queryFn: () => apiGet<WorldSources>("/api/world/sources"), staleTime: 5 * 60_000,
});
export const useWorldStatus = () => useQuery<WorldStatus, ApiError>({
  queryKey: ["world", "status"], queryFn: () => apiGet<WorldStatus>("/api/world/status"), staleTime: 60_000,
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
