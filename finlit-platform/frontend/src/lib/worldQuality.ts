// The Global Desk's quality harness (Part 12, task #637; docs/WORLD.md D77 to D80). Backend: finlit/world/quality_api.py (GET /api/world/methodology,
// public; /api/world/admin/health, gold and corrections, administrators only), finlit/world/gold.py (the gold set and its scores) and
// finlit/jobs/freshness.py (the lanes). The page /world/methodology and Console > World health read it. Every figure carries its as-of time and N.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import { fmtDate, fmtDateTime } from "./format";

export type Part = "drivers" | "entities" | "india";
export const PARTS: Part[] = ["drivers", "entities", "india"];
export const PART_NAME: Record<Part, string> = { drivers: "Driver tags", entities: "Entity links", india: "India relevance" };
export const PART_LINE: Record<Part, string> = {
  drivers: "the world drivers a story is tagged with (Part 10's rules), counted per tag",
  entities: "the companies, countries, currencies and bodies a headline is linked to (Part 2's dictionary), counted per link",
  india: "whether a story is read as relevant to India (a driver tagged or an Indian name linked), counted per story",
};

export interface Score { tp: number; fp: number; fn: number; precision: number; recall: number; n?: number; tn?: number; labels?: number }
export type Scores = Record<Part, Score>;
export interface LiveRun {
  runAt: string; goldVersion: string; rulesVersion: string; taxonomyVersion: string; dictionary: number; stories: number; metrics: Scores;
  below: string[]; startedBy: string; misses?: Miss[] | null; seconds?: number | null; id?: number;
}
export interface Miss { id: string; title: string; drivers: { expected: string[]; got: string[] } | null; entities: { expected: string[]; got: string[] } | null;
  india: { expected: boolean; got: boolean } | null }
export interface GoldSummary {
  version: string; taxonomyVersion: string; rulesVersion: string; stories: number; drivers: number; india: number; withDriver: number;
  labellers: Record<Part, Record<string, number>>; floors: Record<Part, { precision: number; recall: number }>;
  measured: { on: string; rules: string; how: string } & Scores; live: LiveRun | null;
  /** The team's second labels as figures (public page): how many, on how many stories, by how many people, and the agreement with the first. */
  second?: { rows: number; stories: number; people: number; agreement: Record<Part, Agreement> };
}
export interface Agreement { n: number; stories: number; exact: number | null; overlap: number | null; kappa: number | null }
export interface LaneState {
  key: string; lane: string; label: string; promise: string; freshH: number; staleH: number; basis: string; jobs: string[];
  status: "fresh" | "late" | "stale" | "unknown" | null; actual: string | null; lag: number | null; lagUnit: string | null; detail: string;
}
export interface Correction {
  id: number; createdAt: string; wrongSince: string | null; whatWrong: string; whatChanged: string; concernsKind: string; concernsName: string;
  concernsRef: string; concernsUrl: string; byName: string; withdrawnAt?: string | null; withdrawnReason?: string;
}
export interface Methodology { asOf: string; freshness: { checkedAt: string | null; lanes: LaneState[] }; gold: GoldSummary; corrections: Correction[] }

export const useMethodology = () => useQuery<Methodology, ApiError>({
  queryKey: ["world", "methodology"], queryFn: () => apiGet<Methodology>("/api/world/methodology"), staleTime: 5 * 60_000,
});

/** 0.951 -> "95.1%". */
export const share = (v: number | null | undefined) => (v == null || !Number.isFinite(v) ? "—" : `${(v * 100).toFixed(1)}%`);

/** The lane's state in words and its tone (the pill classes of world.css). */
export function laneState(s: LaneState["status"]): { word: string; tone: string } {
  switch (s) {
    case "fresh": return { word: "On time", tone: "wd-t-ok" };
    case "late": return { word: "Late", tone: "wd-t-warn" };
    case "stale": return { word: "Behind", tone: "wd-t-bad" };
    case "unknown": return { word: "No read yet", tone: "wd-t-idle" };
    default: return { word: "Not checked yet", tone: "wd-t-idle" };
  }
}

/** "within 30 minutes", "within 1 hour", "within 30 hours". */
export function hoursText(h: number): string {
  if (h < 1) return `${Math.round(h * 60)} minutes`;
  return h === 1 ? "1 hour" : `${h % 1 ? h.toFixed(1) : h} hours`;
}

/** The figures that score a part: which of the gold set's labels the desk found and how many of its own were right. */
export function scoreLine(p: Part, s: Score): string {
  const unit = p === "india" ? "stories" : p === "drivers" ? "tags" : "links";
  return `${s.tp} right, ${s.fp} extra, ${s.fn} missed ${unit}`;
}

/** A first labeller as readers see it: "auto-592" (machine-written while building task #592) reads "task #592"; any other name as stored. */
export const labellerName = (k: string | undefined) => { const m = /^auto-(\d+)$/.exec(k ?? ""); return m ? `task #${m[1]}` : (k ?? ""); };
/** Who wrote the first labels of a part, "task #592: 188 · task #637: 112", largest first. */
export const labellerLine = (m: Record<string, number>) => Object.entries(m).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${labellerName(k)}: ${v}`).join(" · ");

/** The score shown: the last live run when there is one, else the figures measured in CI; with its time, N and versions. */
export function shownScore(g: GoldSummary): { scores: Scores; when: string; n: number; rules: string; source: "live" | "ci" } {
  if (g.live) return { scores: g.live.metrics, when: fmtDateTime(g.live.runAt), n: g.live.stories, rules: g.live.rulesVersion, source: "live" };
  const { drivers, entities, india } = g.measured;
  return { scores: { drivers, entities, india }, when: fmtDate(g.measured.on), n: g.stories, rules: g.measured.rules, source: "ci" };
}
