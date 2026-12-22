// The Global Desk's quality harness (Part 12, task #637; docs/WORLD.md D77 to D80). Backend: finlit/world/quality_api.py (GET /api/world/methodology,
// public; /api/world/admin/health, gold and corrections, administrators only), finlit/world/gold.py (the gold set and its scores) and
// finlit/jobs/freshness.py (the lanes). The page /world/methodology and Console > World health read it. Every figure carries its as-of time and N.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";
import { fmtDate, fmtDateTime } from "./format";

export type Part = "drivers" | "entities" | "india";
export const PARTS: Part[] = ["drivers", "entities", "india"];
export const PART_NAME: Record<Part, string> = { drivers: "Driver labels", entities: "Entity links", india: "India relevance" };
export const PART_LINE: Record<Part, string> = {
  drivers: "the world drivers a story is labelled with (Part 10's rules), counted per label",
  entities: "the companies, countries, currencies and bodies a headline is linked to (Part 2's dictionary), counted per link",
  india: "whether a story is read as relevant to India (a driver labelled or an Indian name linked), counted per story",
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
export interface Methodology { asOf: string; freshness: { checkedAt: string | null; lanes: LaneState[] }; gold: GoldSummary; corrections: Correction[];
  publicMetrics?: { shown: boolean; adminOnly?: boolean } }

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
  const unit = p === "india" ? "stories" : p === "drivers" ? "labels" : "links";
  return `${s.tp} right, ${s.fp} extra, ${s.fn} missed ${unit}`;
}

/** A first labeller as readers see it: "auto-592" (machine-written while building task #592) reads "task #592"; any other name as stored. */
export const labellerName = (k: string | undefined) => { const m = /^auto-(\d+)$/.exec(k ?? ""); return m ? `task #${m[1]}` : (k ?? ""); };
/** Who wrote the first labels of a part, "task #592: 188 · task #637: 112", largest first. */
export const labellerLine = (m: Record<string, number>) => Object.entries(m).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${labellerName(k)}: ${v}`).join(" · ");

/** The score shown: the last live run when there is one, else the figures measured in CI; with its time, N and versions. */
/** Task #660 (SW-15, the 13 Dec v2 pack: "'11 Dec 2026'", no ISO dates on the page): a version that starts with its date ("2026-12-10.1",
 *  "2026-12-07.1:48735aa798") reads "10 Dec 2026 (v1)" / "7 Dec 2026 (v1, 48735aa798)"; any other version is shown as it is. */
export function versionText(v: string | null | undefined): string {
  const m = /^(\d{4}-\d{2}-\d{2})\.(\d+)(?::(\w+))?$/.exec(String(v ?? ""));
  return m ? `${fmtDate(m[1])} (v${m[2]}${m[3] ? ", " + m[3] : ""})` : String(v ?? "");
}

export function shownScore(g: GoldSummary): { scores: Scores; when: string; n: number; rules: string; source: "live" | "ci" } {
  if (g.live) return { scores: g.live.metrics, when: fmtDateTime(g.live.runAt), n: g.live.stories, rules: g.live.rulesVersion, source: "live" };
  const { drivers, entities, india } = g.measured;
  return { scores: { drivers, entities, india }, when: fmtDate(g.measured.on), n: g.stories, rules: g.measured.rules, source: "ci" };
}

// Global Desk Part 16 (task #645, D107): the impact engine v2's scores on the same gold set (Part 15) are a new public metric, sent by the
// server only once the owner turns the world_public_metrics switch on (administrators always). Without them the page is exactly as before.
export interface V2Score { accuracy?: number; n?: number; correct?: number; byRules?: number; byRouter?: number; precision?: number; recall?: number;
  tp?: number; fp?: number; fn?: number; cases?: number; cited?: number; lint?: number }
export type V2Part = "events" | "links" | "cards";
export const V2_PARTS: V2Part[] = ["events", "links", "cards"];
export const V2_NAME: Record<V2Part, string> = { events: "Event types", links: "Entity links after v2", cards: "Impact cards" };
export const V2_LINE: Record<V2Part, string> = {
  events: "The kind of event each story reports (a rate decision, a tariff, a regulator's action), typed by FinLit's rules first and by the AI router for the rest; the rules were written while reading this set, so their share is an in-sample figure",
  links: "The names a headline is linked to after v2's checks (only names FinLit's dictionary offered are kept), counted per link",
  cards: "The impact cards written in the last 30 days, or the recorded test cards: the share whose every statement cites its evidence, and the share that passes the wording linter",
};

/** The v2 scores shown (the last live run's, else the figures measured in FinLit's build checks), or null when the server sent none. */
export function v2Shown(g: GoldSummary): { scores: Partial<Record<V2Part, V2Score>>; floors: Partial<Record<V2Part, Record<string, number>>> } | null {
  const pick = (m: unknown) => {
    const o = (m ?? {}) as Record<string, unknown>;
    return Object.fromEntries(V2_PARTS.filter((p) => o[p]).map((p) => [p, o[p]])) as Partial<Record<V2Part, V2Score>>;
  };
  const live = pick(g.live?.metrics);
  const scores = Object.keys(live).length ? live : pick(g.measured);
  if (!Object.keys(scores).length) return null;
  return { scores, floors: pick(g.floors) as Partial<Record<V2Part, Record<string, number>>> };
}

/** The two figures of a v2 part, each with its name. */
export function v2Figures(p: V2Part, s: V2Score): [string, string][] {
  if (p === "events") return [["Right", share(s.accuracy)], ["Stories", s.n == null ? "—" : String(s.n)]];
  if (p === "links") return [["Precision", share(s.precision)], ["Recall", share(s.recall)]];
  return [["Cite their evidence", share(s.cited)], ["Pass the linter", share(s.lint)]];
}

/** The floor line of a v2 part: under what the build fails. */
export function v2Floor(p: V2Part, f?: Record<string, number>): string {
  if (!f) return "";
  if (p === "events") return `The build fails under ${share(f.accuracy)} of event types right.`;
  if (p === "links") return `The build fails under ${share(f.precision)} precision.`;
  if ((f.cited ?? 0) >= 1 && (f.lint ?? 0) >= 1) return "The build fails if a single card has a statement without its evidence or fails the linter.";
  return `The build fails under ${share(f.cited)} citing or ${share(f.lint)} passing.`;
}
