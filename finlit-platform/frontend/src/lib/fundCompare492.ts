// Task #492: the pure readings behind the redesigned /funds/compare?ids= page. Nothing here works out a new financial figure: the overview only picks,
// among the figures /api/mf/compare and /api/mf/scores already send, the highest or lowest one, and names every fund that has none with its reason.
// (The stocks the schemes hold in common are task #491's section on the same page: mf/FundOverlap.tsx over lib/fundOverlap.ts.)
// Describe, never advise: no reading says "best", "winner" or what to do.
import type { CompareFund } from "./mf";
import { MINUS, dateIN, nf } from "./format";
import type { ScoreItem } from "./mfScore";

export type Who = { code: number; name: string; idx: number };
export type Missing = Who & { why: string };
/** One overview tile. `value` null: no compared fund has the figure (then `funds` is empty and `missing` names each with its reason). */
export type Insight = {
  key: "ret1y" | "vol3y" | "fall" | "score";
  title: string; value: number | null; text: string; funds: Who[]; missing: Missing[]; note: string; locked?: boolean;
  /** Task #518: every other compared scheme that has the figure, in the tile's order (after the ones it names), with the figure as written. Locked: every
   *  scheme, with no figure (`text` null). */
  others: (Who & { text: string | null })[];
};

const two = (v: number) => Math.round(v * 100) / 100;

/** The funds that share the highest (or lowest) figure, the figure, and the funds that have none. Ties are equal when they agree to 2 decimals. */
export function extreme(rows: (Who & { v: number | null | undefined; why?: string | null })[], dir: "max" | "min"): { value: number | null; funds: Who[]; missing: Missing[] } {
  const have = rows.filter((r) => r.v != null && Number.isFinite(r.v));
  const missing = rows.filter((r) => r.v == null || !Number.isFinite(r.v)).map(({ code, name, idx, why }) => ({ code, name, idx, why: why || "No figure on file." }));
  if (!have.length) return { value: null, funds: [], missing };
  const top = have.reduce((m, r) => (dir === "max" ? Math.max(m, r.v as number) : Math.min(m, r.v as number)), dir === "max" ? -Infinity : Infinity);
  const funds = have.filter((r) => two(r.v as number) === two(top)).map(({ code, name, idx }) => ({ code, name, idx }));
  return { value: top, funds, missing };
}

export const pctSigned = (v: number) => (v < 0 ? MINUS : v > 0 ? "+" : "") + nf(Math.abs(v), 2) + "%";

/** Task #518: the compared schemes the tile does not name, best-placed first by the tile's own order (highest, or lowest for volatility), each with its
 *  figure written as `fmt` writes it. Schemes without the figure are left to the tile's "Not counted" / "No score" line, with their reason. */
export function othersOf(rows: (Who & { v: number | null | undefined })[], named: Who[], dir: "max" | "min", fmt: (v: number) => string): (Who & { text: string })[] {
  const skip = new Set(named.map((w) => w.code));
  return rows.filter((r) => !skip.has(r.code) && r.v != null && Number.isFinite(r.v))
    .sort((a, b) => (dir === "max" ? (b.v as number) - (a.v as number) : (a.v as number) - (b.v as number)) || a.idx - b.idx)
    .map(({ code, name, idx, v }) => ({ code, name, idx, text: fmt(v as number) }));
}

/** The four overview tiles. `scores` null: the score request has not answered; `locked`: the plan does not include the score (no value is shown). */
export function overview(funds: CompareFund[], names: string[], scores: ScoreItem[] | null, locked: boolean, runDate?: string | null): Insight[] {
  const who = (f: CompareFund, i: number): Who => ({ code: f.code, name: names[i] || f.name, idx: i });
  const out: Insight[] = [];

  const r1rows = funds.map((f, i) => ({ ...who(f, i), v: f.returns["1y"].value, why: f.returns["1y"].why || (f.optionClass !== "Growth" ? "Returns are worked out for Growth options only." : null) }));
  const r1 = extreme(r1rows, "max");
  const r1f = r1.funds[0] && funds.find((f) => f.code === r1.funds[0].code);
  out.push({ key: "ret1y", title: "Highest 1-year return", value: r1.value, text: r1.value == null ? "—" : pctSigned(r1.value), funds: r1.funds, missing: r1.missing, others: othersOf(r1rows, r1.funds, "max", pctSigned),
    note: r1f ? `Total change in NAV over one year${r1f.returns["1y"].from ? `, NAV of ${dateIN(r1f.returns["1y"].from)} to ${r1f.navDate ? dateIN(r1f.navDate) : "the latest"}` : ""}.` : "Total change in NAV over one year." });

  const v3rows = funds.map((f, i) => ({ ...who(f, i), v: f.risk.vol3y.value, why: f.risk.vol3y.why }));
  const v3 = extreme(v3rows, "min");
  const v3f = v3.funds[0] && funds.find((f) => f.code === v3.funds[0].code);
  out.push({ key: "vol3y", title: "Lowest volatility (3 years)", value: v3.value, text: v3.value == null ? "—" : nf(v3.value, 2) + "%", funds: v3.funds, missing: v3.missing, others: othersOf(v3rows, v3.funds, "min", (v) => nf(v, 2) + "%"),
    note: `Smaller day-to-day NAV swings over the last 3 years, as a yearly figure${v3f?.retDate ? `, to ${dateIN(v3f.retDate)}` : ""}.` });

  const ddrows = funds.map((f, i) => ({ ...who(f, i), v: f.risk.maxDrawdown.value, why: f.risk.maxDrawdown.why }));
  const dd = extreme(ddrows, "max");   // falls are negative: the smallest fall is the highest figure
  const ddf = dd.funds[0] && funds.find((f) => f.code === dd.funds[0].code)?.risk.maxDrawdown;
  out.push({ key: "fall", title: "Smallest largest fall", value: dd.value, text: dd.value == null ? "—" : pctSigned(dd.value), funds: dd.funds, missing: dd.missing, others: othersOf(ddrows, dd.funds, "max", pctSigned),
    note: ddf?.peak && ddf?.trough ? `Its deepest peak-to-low NAV drop, ${dateIN(ddf.peak)} to ${dateIN(ddf.trough)}${ddf.since ? ` (history since ${dateIN(ddf.since)})` : ""}.` : "The deepest peak-to-low NAV drop on record." });

  if (locked) {
    out.push({ key: "score", title: "Highest Mutual Fund Score", value: null, text: "—", funds: [], missing: [], locked: true, note: "The Mutual Fund Score is part of the Gold plan.",
      others: funds.map((f, i) => ({ ...who(f, i), text: null })) });
  } else {
    const by = new Map((scores || []).map((s) => [s.code, s]));
    const scrows = funds.map((f, i) => { const s = by.get(f.code); return { ...who(f, i), v: s?.final ?? null, why: scores == null ? "Loading the scores." : scoreWhy(s) }; });
    const sc = extreme(scrows, "max");
    out.push({ key: "score", title: "Highest Mutual Fund Score", value: sc.value, text: sc.value == null ? "—" : `${nf(sc.value, 1)} / 100`, funds: sc.funds, missing: sc.missing, others: othersOf(scrows, sc.funds, "max", (v) => nf(v, 1)),
      note: `Among the compared schemes that have a score${runDate ? `, scored ${dateIN(runDate)}` : ""}. A score describes the past, not future returns.` });
  }
  return out;
}

/** Why a scheme has no score, in words (never a zero). */
export function scoreWhy(s: (ScoreItem & { notOffered?: boolean }) | undefined | null): string {
  if (!s) return "No score is stored for this scheme.";
  if (s.notOffered) return "The score is not given for exchange-traded funds.";
  if (s.reason) return s.reason;
  if (s.status === "NOT SCORED" || s.status === "NOT RATED") return "Not scored: too little data against funds of the same category and plan.";
  return "No score is stored for this scheme yet.";
}

// ------------------------------------------------------------------------------------------------ the chart

/** Where ₹100 put in at the chart's start date stands at its last point (the chart's own rebased line; no new calculation). */
export function rebasedEnd(v: number[]): { end: number; pct: number } | null {
  if (!v.length || !Number.isFinite(v[v.length - 1])) return null;
  const end = v[v.length - 1];
  return { end, pct: end - 100 };
}

/** Words the page never writes (describe, never advise; no automatic winner). "Hold" is checked as advice ("hold on", "keep holding"); the page does say
 *  that schemes hold stocks, which is a fact about their portfolios. */
export const ADVICE_WORDS = /\b(buy|sell|hold on|hold it|keep holding|target|best|winner|wins|won|top pick|recommended|recommend|should invest|you should|outperform will|bullish|bearish|go for)\b/i;
