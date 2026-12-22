// Task #350 (23 Nov 2026): the Mutual Fund Screener filters by the FinLit Mutual Fund Score: the total and each of its four parts, each its own range,
// all joined with AND (backend: finlit/mfscreen/spec.py, `sc=field:from:below`). Gold only: the server answers 403 for any other plan.
// The total takes any range from 0 to 100. A part takes only its band edges (0, 50, 70, 100): an exact part range would give the part's own figure away,
// which the site shows only as a word (Strong 70+, Fair 50 to under 70, Weak under 50).
import type { Glossary } from "./api";
import { SCORE_BANDS } from "./mfScore";

export type ScoreField = "total" | "perf" | "risk" | "cost" | "quality";
export type ScoreRange = [string, string];   // [from, below] as typed: "" is open
export const SCORE_FIELDS: ScoreField[] = ["total", "perf", "risk", "cost", "quality"];
export const PART_EDGES = [0, 50, 70, 100];
export const SCORE_NAME: Record<ScoreField, string> = { total: "FinLit Mutual Fund Score", perf: "Performance", risk: "Risk", cost: "Cost", quality: "Quality" };

export type ScorePreset = { label: string; lo: string; hi: string };
/** The total's presets are the model's own labels (lib/mfScore SCORE_BANDS): no gap, no overlap, each "from, to under". */
export const TOTAL_PRESETS: ScorePreset[] = SCORE_BANDS.map(([w, a, b]) => ({ label: `${w} ${a === 0 ? `under ${b}` : b === 100 ? `${a}+` : `${a}–${b}`}`, lo: a === 0 ? "" : String(a), hi: b === 100 ? "" : String(b) }));
/** A part's presets are its three words. */
export const PART_PRESETS: ScorePreset[] = [{ label: "Weak under 50", lo: "", hi: "50" }, { label: "Fair 50–70", lo: "50", hi: "70" }, { label: "Strong 70+", lo: "70", hi: "" }];

const NUM = /^\d+(\.\d+)?$/;
/** A range is valid when each end is empty or a number from 0 to 100, a part's ends are band edges, and from is below to. */
export function scoreRangeError(f: ScoreField, lo: string, hi: string): string | null {
  for (const v of [lo, hi]) {
    if (v === "") continue;
    if (!NUM.test(v) || Number(v) > 100) return "Use a number from 0 to 100.";
    if (f !== "total" && !PART_EDGES.includes(Number(v))) return "A part filters by its bands: 0, 50, 70 or 100.";
  }
  if (lo !== "" && hi !== "" && Number(lo) >= Number(hi)) return "The minimum must be below the maximum.";
  return null;
}
/** Ranges from the address bar: unknown fields and invalid ranges are dropped, never trusted. */
export function parseScores(values: string[]): Partial<Record<ScoreField, ScoreRange>> {
  const out: Partial<Record<ScoreField, ScoreRange>> = {};
  for (const v of values) {
    const [f, lo = "", hi = ""] = v.split(":");
    if (!(SCORE_FIELDS as string[]).includes(f) || (!lo && !hi)) continue;
    const a = lo === "" ? "" : String(Number(lo)), b = hi === "" ? "" : String(Number(hi));
    if (!scoreRangeError(f as ScoreField, lo === "" ? "" : lo, hi === "" ? "" : hi)) out[f as ScoreField] = [a, b];
  }
  return out;
}
export const scoreParams = (sc: Partial<Record<ScoreField, ScoreRange>>): string[] =>
  SCORE_FIELDS.filter((f) => sc[f] && (sc[f]![0] || sc[f]![1])).map((f) => `${f}:${sc[f]![0]}:${sc[f]![1]}`);

/** "65 to under 80", "80 or more", "under 35". */
export function scoreRangeText(lo: string, hi: string): string {
  if (lo && hi) return Number(hi) >= 100 ? `${lo} to 100` : `${lo} to under ${hi}`;
  if (lo) return `${lo} or more`;
  return `under ${hi}`;
}
/** The word a range matches exactly, if it is one of the presets. */
export const presetOf = (f: ScoreField, lo: string, hi: string) => (f === "total" ? TOTAL_PRESETS : PART_PRESETS).find((p) => p.lo === lo && p.hi === hi) ?? null;
export const scoreChipLabel = (f: ScoreField, lo: string, hi: string) => {
  const p = presetOf(f, lo, hi);
  return `${f === "total" ? "Mutual Fund Score" : SCORE_NAME[f]}: ${p ? p.label.replace(/ (under|\d).*$/, "") + " (" + scoreRangeText(lo, hi) + ")" : scoreRangeText(lo, hi)}`;
};

/** The (i) explanations, from the methodology page (/methodology/mf-score): what it measures, what goes into it, how to read it, what higher and lower mean.
 *  Task #660 part S (row 30-d2: they were 517 to 776 characters): each is 250 characters at most; "How the score works" beside them opens the full method. */
export const SCORE_HELP: Record<ScoreField, Glossary> = {
  total: {
    key: "mfscore.total", label: "the FinLit Mutual Fund Score",
    what: "0 to 100 from four parts, against funds of the same category and plan.",
    read: "Higher: past figures compare better. 12 to 35 months of history: provisional; under 12: not rated.",
    note: "Describes the past; not advice.",
  },
  perf: part("perf", "Returns against similar funds, over time and month by month.", "Strong: ahead of similar funds more often and for longer."),
  risk: part("risk", "How bumpy the ride was and how deep the falls.", "Strong: a smoother ride and smaller falls than similar funds."),
  cost: part("cost", "The expense ratio and the exit load.", "Strong: cheaper than similar funds."),
  quality: part("quality", "Age, size and how the portfolio is built.", "Strong: an established, adequately sized, soundly built fund."),
};
function part(f: Exclude<ScoreField, "total">, what: string, read: string): Glossary {
  return {
    key: "mfscore." + f, label: `the ${SCORE_NAME[f]} part`, what: `Measures ${what.charAt(0).toLowerCase()}${what.slice(1)}`,
    lines: ["A word: Strong 70+, Fair 50 to under 70, Weak under 50."],
    read, note: "Against the same category and plan.",
  };
}
