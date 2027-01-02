// Mutual Fund Score: types, hooks and the words (the model is in backend/finlit/mfscore, the plain-language page is /methodology/mf-score).
// The score DESCRIBES a fund's health from its past NAVs, costs and holdings. It never advises: no buy, sell or hold wording anywhere in this file.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError, type Glossary } from "./api";
import { scoreBand, type ScoreBand } from "./scoreBands";
import { nf } from "./format";
import { capFirst } from "./dots";

export const MF_SCORE_NAME = "Mutual Fund Score";
/** Task #311 (developer file 21, fund page row 3): the score's foot line: the disclaimer, then when it was scored and against which funds, in plain words
    (no rule about how many funds a comparison needs). */
const PEERS_PLAIN: Record<string, string> = { sub: "funds of the same category and plan", grp: "funds of the wider group and the same plan", fam: "funds tracking the same index" };
export function scoreFootLine(day: string | null, kind?: string | null, text?: string | null): string {
  const peers = (kind && PEERS_PLAIN[kind]) || (text ? text.replace(/\s*\([^)]*\)/g, "").replace(/^funds in /, "funds of ") : null);
  const when = day || peers ? ` ${["Scored", day, peers ? `against ${peers}` : null].filter(Boolean).join(" ")}` : "";
  return `Describes the fund's health from its past NAVs, costs and holdings; not a recommendation.${when}`;
}
/** The short note under a page header (founder, 22 Nov 2026); the full line, with "Information only", stays beside the scores. */
export const MF_SCORE_NOTE = "Describes the fund's health from its past NAVs, costs and holdings; not a recommendation.";
export const MF_SCORE_COMPLIANCE = `${MF_SCORE_NOTE} Information only, not investment advice.`;
export const MF_METHOD_URL = "/methodology/mf-score";
/** Task #403 (reworked 27 Nov 2026: one line on each part, not one note under all four): what a high figure means on each of the Score's parts.
 *  Every part is read against funds of the same category, and higher is better on all four: on Risk and Cost a high figure means LOWER risk and LOWER costs. */
export const PART_HIGH: Record<string, string> = {
  performance: "did better than similar funds",
  risk: "a calmer ride, smaller falls",
  cost: "lower costs",
  quality: "proven, large enough, soundly built",
};
export const PART_LEAD = "Higher is better:";
/** The part's line ("Higher is better: lower costs"), or null for a key that is not one of the four parts. */
export const partLine = (key: string): string | null => (PART_HIGH[key] ? `${PART_LEAD} ${PART_HIGH[key]}` : null);

export const PILLAR_HELP: Record<string, string> = {
  performance: "Did the fund beat funds like it, over how long, and month after month?",
  risk: "How bumpy was the ride and how deep were the falls, against similar funds?",
  cost: "How much of the return is paid away, and what does it cost to leave?",
  quality: "Is the fund proven, big enough and built soundly?",
};

export type ScoreState = "A" | "Z" | "S" | "F" | "N";
export type ScoreLine = { id: string; label: string; text: string; points: number; groupValue: number; effect: number; state: string };
export type ScoreMetric = { id: string; label: string; pillar: string; state: ScoreState; value: number | null; own: number | null; peer: number | null; peerN: number | null; points: number | null; groupValue: number | null; why: string | null; whyText?: string | null };
/** `points`: the part's own figure, 0 to 100 (task #238); only on a rated score the plan may see. */
export type ScorePillar = { key: "performance" | "risk" | "cost" | "quality"; name: string; reading?: string | null; points?: number | null; allNotApplicable?: boolean };
/** A part in words (the site never shows the weights): 70 or more Strong, 50 to 69 Fair, under 50 Weak. */
export const partWord = (v: number | null | undefined) => (v == null ? "Not scored" : v >= 70 ? "Strong" : v >= 50 ? "Fair" : "Weak");
/** Task #378 (team, 25 Nov 2026: "still the scores are not seen"): what a P R C Q chip says on hover, focus or tap, and to a screen reader: the part's name,
 *  its own figure out of 100 (as stored by the score job, one decimal as on the fund page) and its word, e.g. "Performance 42.0 / 100 · Weak". A part with
 *  no figure says so and never shows a made-up number. */
export function partTip(name: string, word: string | null | undefined, points: number | null | undefined): string {
  const w = word || partWord(points);
  if (points != null && Number.isFinite(points)) return `${name} ${scoreText(points)} / 100 · ${capFirst(w)}`;
  return w === "Not scored" ? `${name} · Not scored` : `${name} · ${capFirst(w)} · Figure not available`;
}
/** Task #696 (Chinmay, 13 Dec 2026: "when hovered then each pillars shall show the score properly of that pillar and pillar name
 *  professionally"): what a P R C Q letter opens in the site's shared explanation box (components/Info.tsx), in place of the small CSS box drawn inside
 *  the table cell, which the next column (NAV) painted over. The part's name as the heading, what the part looks at, then its score out of 100 (one
 *  decimal, as on the fund page; task #660 made only the total a whole number) and its reading, and what a high figure means. A part with no figure says
 *  so and never shows a made-up number. Describes; never advises. */
export function partPop(key: string, name: string, word: string | null | undefined, points: number | null | undefined): Glossary {
  const w = word || partWord(points);
  const has = points != null && Number.isFinite(points);
  const score = has ? `${scoreText(points)} / 100` : w === "Not scored" ? "Not scored" : "Figure not available";
  const lines: Glossary["lines"] = [{ k: "Score", t: score }];
  if (w !== "Not scored") lines.push({ k: "Reading", t: capFirst(w) });
  const high = partLine(key);
  return { key: `mfs-part-${key}`, label: name, what: PILLAR_HELP[key], lines, read: high ? `${high}. Read against funds of the same category.` : undefined };
}
/** A part word as a colour band, and as a FIXED position for charts (the charts show the word, never a figure). */
export const wordBand = (w: string | null | undefined): ScoreBand => (w === "Strong" ? "hi" : w === "Fair" ? "mid" : w === "Weak" ? "lo" : "na");
export const WORD_POS: Record<string, number> = { Strong: 85, Fair: 60, Weak: 30 };
export const wordPos = (w: string | null | undefined): number | null => (w && WORD_POS[w] != null ? WORD_POS[w] : null);
export type FundScore = {
  locked: boolean; notOffered?: boolean; plan?: string; detail?: string; key?: string; kind?: string; group: string | null; groupName: string | null; fundPlan?: string | null;
  status: "RATED" | "PROVISIONAL" | "NOT RATED" | "NOT SCORED" | null; reason?: string | null; final: number | null; label: string | null; cap?: string | null; rawFinal?: number | null;
  pillars: ScorePillar[]; costNote?: string | null;   // task #961, fix 7: why a weak Cost part is weak, this fund's own reason
  confidence?: number | null; months?: number; flags?: string[]; categoryLabel?: string | null; runDate?: string; nearIdentical?: boolean;
  rank?: { rank: number; of: number; scope: string; percentile: number | null; categoryLabel: string | null; plan: string } | null;
  peers?: { kind: string | null; n: number; text: string | null };
  family?: { key: string | null; index: string | null } | null;
  reasons?: { strengths: ScoreLine[]; watchouts: ScoreLine[]; gaps: { id: string; label: string; why: string; text: string }[]; notApplicable: { id: string; label: string; text: string }[]; substitutions: { id: string; label: string; text: string }[] };
  filled?: { n: number; of: number }; metrics?: ScoreMetric[]; inherited?: { code?: number; symbol?: string; name: string; why: string } | null;
  disclaimer: string; method: string; model: string;
};
export type ScoreItem = { code: number | null; symbol: string | null; plan: string; group: string | null; final: number | null; label: string | null; status: string | null; reason: string | null;
  pillars: Record<string, string | null> | null; pillarScores?: Record<string, number | null> | null; rank: number | null; rankOf: number | null; flags: string[]; confidence: number | null;
  inherited?: { code: number; name: string; label: string; why: string } | null };   // task #281: an IDCW row's score is its same-plan Growth option's
export type ScoreList = { locked: boolean; items: ScoreItem[]; total: number | null };
/** One sub-category of the Funds dashboard: median of the scored Direct-plan funds, how many, and the counts in the three colour bands. */
export type CategoryScore = { median: number; n: number; green: number; orange: number; red: number };
export type CategoryScores = { locked: boolean; plan?: string; runDate: string | null; items: Record<string, CategoryScore>; disclaimer: string; method: string };

export const useFundScore = (code: number, kind: "mf" | "etf" = "mf", symbol = "") =>
  useQuery<FundScore, ApiError>({
    queryKey: ["mfscore", kind, kind === "etf" ? symbol : code], staleTime: 300_000, retry: 1,
    queryFn: () => apiGet<FundScore>(kind === "etf" ? `/api/mf/etf/${encodeURIComponent(symbol)}/score` : `/api/mf/${code}/score`), enabled: kind === "etf" ? !!symbol : code > 0,
  });
/** Scores of the funds on a page (up to 100 codes): one small request, private to the plan. */
export const useScores = (codes: number[], enabled = true) => {
  const ids = [...new Set(codes)].slice(0, 100).sort((a, b) => a - b).join(",");
  return useQuery<ScoreList, ApiError>({ queryKey: ["mfscore", "list", ids], queryFn: () => apiGet<ScoreList>(`/api/mf/scores?codes=${ids}`), enabled: enabled && ids.length > 0, staleTime: 300_000, retry: 1 });
};

/** Scores of the ETFs on a list page (up to 100 symbols): private to the plan, null fields below Gold. */
export const useEtfScores = (symbols: string[], enabled = true) => {
  const ids = [...new Set(symbols.map((x) => x.toUpperCase()))].slice(0, 100).sort().join(",");
  return useQuery<ScoreList, ApiError>({ queryKey: ["mfscore", "etf-list", ids], queryFn: () => apiGet<ScoreList>(`/api/mf/scores?symbols=${encodeURIComponent(ids)}`), enabled: enabled && ids.length > 0, staleTime: 300_000, retry: 1 });
};
/** Median score, count and band split per category for the /funds cards. Gold only; below that the server sends `locked` and no number. */
export const useCategoryScores = (enabled = true) =>
  useQuery<CategoryScores, ApiError>({ queryKey: ["mfscore", "categories"], queryFn: () => apiGet<CategoryScores>("/api/mf/scores/categories"), enabled, staleTime: 300_000, retry: 1 });

export const SCORE_BANDS = [["Poor", 0, 35], ["Weak", 35, 50], ["Average", 50, 65], ["Healthy", 65, 80], ["Strong", 80, 100]] as const;
export const scoreText = (v: number | null | undefined) => (v == null ? "—" : v.toFixed(1));
export const bandOf = (v: number | null | undefined): ScoreBand => scoreBand(v);

/** "12 of 48 in Large Cap (Direct plan)", or the tracking family for index funds and ETFs. */
export function rankText(r: NonNullable<FundScore["rank"]>, family?: FundScore["family"]): string {
  if (r.scope === "fam") return `${r.rank} of ${r.of} funds tracking ${family?.index || "the same index"} (${r.plan === "ETF" ? "ETFs" : r.plan + " plan"})`;
  return `${r.rank} of ${r.of} in ${r.categoryLabel || "its category"} (${r.plan} plan)`;
}
export const percentileText = (p: number | null | undefined) => (p == null ? null : `Higher than ${p}% of the other funds in that group.`);

export const STATUS_TEXT: Record<string, string> = {
  RATED: "Rated: enough history and data behind the score.",
  PROVISIONAL: "Provisional: a short history or limited data, so the label is held at Healthy or below.",
  "NOT RATED": "Not rated.",
};
/** The one line that says what share of the measures had real data. */
/** How much of the score rests on the fund's own figures, in measures (task #132: the site never speaks of weights): "Built on real data: 18 of 19 measures". */
export const builtOnText = (f?: { n: number; of: number }) => (!f || !f.of ? "" : `Built on real data: ${f.of - f.n} of ${f.of} measures`);
export const ordinal = (n: number) => { const t = n % 100, u = n % 10; return `${n}${t >= 11 && t <= 13 ? "th" : u === 1 ? "st" : u === 2 ? "nd" : u === 3 ? "rd" : "th"}`; };
const WORD_ORDER = ["Strong", "Fair", "Weak"];
const andList = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
/** Mutual Fund Score in one plain line, from the four part words and the rank (task #132):
 *  "Strong on risk and cost, weak on performance and quality: 60.3, Average, 14th of 36 Flexi Cap funds (Direct plan)." */
export function scoreSentence(s: Pick<FundScore, "final" | "label" | "pillars" | "rank" | "family">): string | null {
  if (s.final == null) return null;
  const by = new Map<string, string[]>();
  for (const p of s.pillars) if (p.reading && WORD_ORDER.includes(p.reading)) by.set(p.reading, [...(by.get(p.reading) ?? []), p.name.toLowerCase()]);
  const words = WORD_ORDER.filter((w) => by.has(w));
  const parts = words.length === 1 && by.get(words[0])!.length === 4 ? `${words[0]} on all four parts` : words.map((w, i) => `${i ? w.toLowerCase() : w} on ${andList(by.get(w)!)}`).join(", ");
  const r = s.rank;
  const rank = !r ? "" : r.scope === "fam" ? `, ${ordinal(r.rank)} of ${r.of} funds tracking ${s.family?.index || "the same index"}` : `, ${ordinal(r.rank)} of ${r.of} ${r.categoryLabel || "similar"} funds (${r.plan} plan)`;
  return `${parts ? parts + ": " : ""}${scoreText(s.final)}${s.label ? `, ${s.label}` : ""}${rank}.`;
}
export const filledText = (f?: { n: number; of: number }) =>
  !f || f.n === 0 ? "" : `${f.n} of ${f.of} measures used the group value because data was missing.`;
export const FLAG_TEXT: Record<string, string> = {
  NAV_BREAK: "Suspected NAV break: some month-end NAVs were missing or invalid, so some measures were left out.",
  FROZEN_NAV: "The NAV barely moved over three years, which looks stale or frozen, so the swing and fall measures were left out.",
  PROVISIONAL: "Provisional status.",
  WEAK_CAP: "A weak Risk or Quality score held the total down.",
  PILLAR_ALL_N: "One group of measures did not apply to this fund and counts as neutral.",
  NEAR_IDENTICAL: "Funds in this category are near-identical: they differ by a few hundredths of a percentage point, so cost carries the most weight.",
};
export const STATE_TEXT: Record<string, string> = { A: "Actual", Z: "Zero points (loss)", S: "Substituted", F: "Group value used", N: "Not applicable" };

/** The two measures only ETFs have, called out on the ETF page. `tone`: lift or watch when the measure is one of the reasons listed, else neutral; gap when it could not be measured. */
export type EtfMeasure = { id: "ETF_LIQUIDITY" | "ETF_PREMIUM"; label: string; tone: "lift" | "watch" | "neutral" | "gap"; points: number | null; text: string };
const ETF_IDS = ["ETF_LIQUIDITY", "ETF_PREMIUM"] as const;
export function etfMeasures(s: Pick<FundScore, "final" | "metrics" | "reasons">): EtfMeasure[] {
  if (s.final == null) return [];
  const out: EtfMeasure[] = [];
  for (const id of ETF_IDS) {
    const m = s.metrics?.find((x) => x.id === id);
    if (!m || m.state === "N") continue;
    const label = m.label || (id === "ETF_LIQUIDITY" ? "How easily it trades" : "Price against NAV");
    if (m.state === "F") {
      const g = s.reasons?.gaps.find((x) => x.id === id);
      out.push({ id, label, tone: "gap", points: null, text: `Not measured: ${g?.text || "no usable value"}. The group value was used.` });
      continue;
    }
    const lift = s.reasons?.strengths.find((x) => x.id === id), watch = s.reasons?.watchouts.find((x) => x.id === id);
    let text = (lift || watch)?.text ?? "";
    if (!text && m.own != null) {
      text = id === "ETF_LIQUIDITY" ? `It traded about ₹${nf(m.own, m.own >= 10 ? 0 : 2)} crore a day on the exchange.`
        : m.own === 0 ? "Its exchange price matched its NAV on the NAV date."
          : `Its exchange price was ${nf(Math.abs(m.own), 2)}% ${m.own > 0 ? "above" : "below"} its NAV on the NAV date.`;
    }
    out.push({ id, label, tone: lift ? "lift" : watch ? "watch" : "neutral", points: m.points, text });
  }
  return out;
}
