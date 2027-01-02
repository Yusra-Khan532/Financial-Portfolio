// 25 Dec 2026 (founder: "should we remove 1 or 2 parameter from some of pillar so that anyone cannot copy our prism model same with technical"): the ONE
// place that decides what a Prism report shows. It is a list of what IS shown; whatever else the calculation sends is dropped here, before any box of the
// company report or the Prism report sees it, and only the direction the dropped measures lean together is kept, so a score never looks unexplained.
// The server applies the same list first (backend/finlit/prism_listed.py), so nothing else reaches the browser; this file then finds nothing to drop and only
// guards an answer made before that.
// Never write the name of a measure that is not shown in this file, in a tooltip or in any other file the browser loads.
import LISTED from "./prismListed.json" with { type: "json" };
type Row = Record<string, unknown>;
export type Lean = "up" | "down" | "mixed";
/** What the measures that are counted but not listed say together; `estimated`: one of them uses an estimate for this company. */
export type Unlisted = { lean: Lean; estimated?: boolean };

// The list itself (measures, signals in the order they are listed, the company figures of "Key financial ratios", and each signal's plain line) is one file,
// the same on the server: backend/finlit/prism_listed.json. A backend test keeps the two equal.
const FACTORS: Record<string, readonly string[]> = LISTED.factors;
const SIGNALS: Record<"shortTerm" | "longTerm", readonly string[]> = LISTED.signals;
const FIGURES: ReadonlySet<string> = new Set(LISTED.figures);
type Way = "supporting" | "adverse" | "neutral";
/** A signal's line in plain words: what it says, without the settings behind it (no average's length, no cut-off, no indicator value). */
const PLAIN: Record<string, Record<Way, string>> = LISTED.plain;
const RELATIVE: Record<"shortTerm" | "longTerm", Record<Way, string>> = LISTED.relativeStrength;

const obj = (v: unknown): Row | null => (v && typeof v === "object" && !Array.isArray(v) ? (v as Row) : null);
const rows = (v: unknown): Row[] => (Array.isArray(v) ? v.map(obj).filter((x): x is Row => x != null) : []);
const STEP: Record<string, number> = { very_strong: 2, strong: 1, middle: 0, weak: -1, very_weak: -2 };
const lean = (xs: number[], edge: number): Lean => { const m = xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0; return m >= edge ? "up" : m <= -edge ? "down" : "mixed"; };

function plainDetail(f: Row, k: "shortTerm" | "longTerm"): string {
  const key = String(f.key ?? ""), detail = typeof f.detail === "string" ? f.detail : "", dir = f.direction as Way;
  if (f.status !== "available") return detail;                                         // why it could not be worked out stays as it was said
  if (key === "price_ema200") {
    if (detail.startsWith("The price is")) return detail;                               // already plain: the server has cut this report
    const m = /([+-]?\d+(?:\.\d+)?)%/.exec(detail);
    if (!m) return detail;
    const v = Number(m[1]);
    return dir === "neutral" ? "The price is close to its long-term average." : `The price is ${Math.abs(v).toFixed(1)}% ${v < 0 ? "below" : "above"} its long-term average.`;
  }
  if (key === "rs_rating") return RELATIVE[k][dir] ?? detail;
  if (key === "stage") return `${/^Stage \d: [^·;.]+/.exec(detail)?.[0].trim() ?? detail.replace(/\.$/, "")}.`;
  return PLAIN[key]?.[dir] ?? detail;
}

function horizon(h: Row, k: "shortTerm" | "longTerm"): Row {
  const all = rows(h.factors).filter((f) => f.status !== "disabled"), shown = SIGNALS[k].flatMap((key) => all.filter((f) => f.key === key)), rest = all.filter((f) => !SIGNALS[k].includes(String(f.key)));
  const used = rest.filter((f) => f.status === "available").map((f) => (f.direction === "supporting" ? 1 : f.direction === "adverse" ? -1 : 0));
  // a young listing's note goes on to say which rule the calculation then uses; the reader gets the fact alone
  const note = typeof h.provisionalNote === "string" ? { provisionalNote: h.provisionalNote.replace(/(of daily prices, from [^.]+\.) As on the chart, [\s\S]*$/, "$1") } : {};
  return { ...h, ...note, factors: shown.map((f) => ({ ...f, detail: plainDetail(f, k) })), unlisted: h.unlisted ?? (used.length ? lean(used, 0.2) : null) };
}

/** The report as readers get it. Safe to run twice, and on a report the server has already cut to the list. */
export function publicPrism<T>(raw: T): T {
  const r = obj(raw), rating = obj(r?.rating);
  if (!r || !rating) return raw;
  const all = rows(rating.metrics), listed = (part: unknown, metric: unknown) => (FACTORS[String(part)] ? FACTORS[String(part)].includes(String(metric)) : true);
  const unlisted: Record<string, Unlisted> = { ...(obj(rating.unlisted) as Record<string, Unlisted> | null) };
  for (const part of Object.keys(FACTORS)) {
    const rest = all.filter((m) => m.part === part && !listed(part, m.metric) && m.status !== "N");
    if (rest.length) unlisted[part] = { lean: lean(rest.map((m) => STEP[String(m.reading)] ?? 0), 0.5), ...(rest.some((m) => m.status === "F" || m.status === "L") ? { estimated: true } : {}) };
  }
  const out: Row = { ...r, rating: { ...rating, metrics: all.filter((m) => listed(m.part, m.metric)), unlisted } };
  const review = obj(r.review);
  if (review) out.review = { ...review, parts: rows(review.parts).map((p) => { const q: Row = { ...p }; for (const b of ["pros", "cons", "mixed", "unavailable", "notApplicable"]) if (Array.isArray(p[b])) q[b] = rows(p[b]).filter((i) => listed(p.key, i.metric)); return q; }) };
  const fh = obj(r.financialHistory);
  if (fh && Array.isArray(fh.latest)) out.financialHistory = { ...fh, latest: rows(fh.latest).filter((x) => FIGURES.has(String(x.key))) };
  const t = obj(r.technicalAssessment);
  if (t) {
    const st = obj(t.shortTerm), lt = obj(t.longTerm);
    out.technicalAssessment = { ...t, ...(st ? { shortTerm: horizon(st, "shortTerm") } : {}), ...(lt ? { longTerm: horizon(lt, "longTerm") } : {}) };
  }
  return out as T;
}

/** The line under a part's list. */
export function unlistedPart(u: Unlisted | null | undefined): string | null {
  if (!u) return null;
  return `They count in this score. Together they ${u.lean === "up" ? "support it" : u.lean === "down" ? "weigh on it" : "are mixed"}.${u.estimated ? " One of them uses an estimate, because the company's own figure is not available." : ""}`;
}
/** The line under a horizon's signals. */
export const unlistedSignals = (l: Lean | null | undefined): string | null =>
  (l ? `They count in this score. Together they ${l === "up" ? "mostly support the trend" : l === "down" ? "mostly point down" : "are mixed"}.` : null);
