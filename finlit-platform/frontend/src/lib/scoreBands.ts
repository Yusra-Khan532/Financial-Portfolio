// The one colour rule for every company score on the site, as the founder set it: green from 70, orange from 50 to under 70, red under 50,
// grey when there is no score. Colour only decorates; the model's own word (Strong / Healthy / Average / Weak) and the number carry the meaning,
// and the model's thresholds and labels are not changed here. Also: the market-cap line, and which score badge a plan may see.
import { capSize, cr, nf } from "./format";
import { scoreTone } from "./prism";
import { fmtScore, ratingWord, type TrendTone } from "./prismTechnical";
import { FUND_PART_NAME } from "./prismNames";
import { PLAN_FOR_PRISM } from "./planGates";

export type ScoreBand = "hi" | "mid" | "lo" | "na";
export const BAND_GREEN = 70, BAND_ORANGE = 50;
export const scoreBand = (v: number | null | undefined): ScoreBand => (v == null || !Number.isFinite(v) ? "na" : v >= BAND_GREEN ? "hi" : v >= BAND_ORANGE ? "mid" : "lo");
export const BAND_NAME: Record<ScoreBand, string> = { hi: "green", mid: "orange", lo: "red", na: "grey" };
/** The CSS variable holding a band's colour (defined in styles/dash-shared.css). */
export const bandVar = (b: ScoreBand) => (b === "na" ? "var(--faint)" : `var(--band-${b})`);
/** The same colour for TEXT (a word or number on the card), tuned per theme for contrast. */
export const bandInk = (b: ScoreBand) => (b === "na" ? "var(--faint)" : `var(--band-${b}-ink)`);
/** Task #502 (dev pack 44, Part C D2): a FinLit Prism score is coloured by its WORD, so a score and its word never disagree (before, "Healthy" 66.7 was
 *  orange and "Healthy" 71.6 green, because the colour used 70 and the word 65). Strong and Healthy green, Average orange, Weak and Poor red, grey when
 *  there is no score. The stored label is used when there is one; otherwise the word comes from the score by the model's own edges (PRISM_EDGES). Every
 *  place that shows a Prism score with its word uses this; other scores keep the shared 70 / 50 rule (scoreBand). */
export function prismWordBand(v: number | null | undefined, label?: string | null): ScoreBand {
  const w = prismBandWord(v, label);
  return w == null || w === "Not rated" ? "na" : w === "Strong" || w === "Healthy" ? "hi" : w === "Average" ? "mid" : "lo";
}
/** The colour key of the Prism dots and badges (task #502 D2): by the word. */
export const PRISM_LEGEND: { band: ScoreBand; rule: string }[] = [
  { band: "hi", rule: "Strong or Healthy, 65 or more" }, { band: "mid", rule: "Average, 50 to 64" }, { band: "lo", rule: "Weak or Poor, under 50" }, { band: "na", rule: "not enough data" },
];
export const LEGEND: { band: ScoreBand; rule: string }[] = [
  { band: "hi", rule: "70 or more" }, { band: "mid", rule: "50 to 69" }, { band: "lo", rule: "under 50" }, { band: "na", rule: "not enough data" },
];

/** Text for a dot's title and aria-label, e.g. "Quality 76: green, healthy". `word` is the model's own word for the score. */
export function dotLabel(name: string, v: number | null | undefined, word?: string): string {
  const b = scoreBand(v);
  return b === "na" ? `${name}: grey, not enough data` : `${name} ${Math.round(v as number)}: ${BAND_NAME[b]}${word ? ", " + word.toLowerCase() : ""}`;
}

export type Plan = "basic" | "silver" | "gold";
export type BadgeKind = "none" | "prism";
const PLAN_RANK: Record<Plan, number> = { basic: 0, silver: 1, gold: 2 };
/** Whether a plan has FinLit Prism (task #283: FinLit's only company score). */
export const planHasPrism = (plan: Plan, admin = false): boolean => admin || PLAN_RANK[plan] >= PLAN_RANK[PLAN_FOR_PRISM];
/** Which score badge a plan sees at the top of a stock page: FinLit Prism for a plan that has it, none otherwise (a locked Prism chip says where it is). */
export const badgeFor = (plan: Plan, admin = false): BadgeKind => (planHasPrism(plan, admin) ? "prism" : "none");

/** "₹1,23,456 Cr" in Indian grouping; null when the market value is not known. */
export const marketCapText = (cr: number | null | undefined) => (cr == null || !Number.isFinite(cr) || cr <= 0 ? null : `₹${nf(cr, 0)} Cr`);
/** "₹18.08 L Cr" above ₹1,00,000 Cr, "₹4,063 Cr" below: the one format the company report uses for a market value (task #502, dev-44 R14). */
export const marketCapShort = (v: number | null | undefined) => (marketCapText(v) == null ? null : `₹${cr(v as number)} Cr`);
/** "Market cap ₹18.08 L Cr · Large cap" (the size word is the site's own capSize rule). Task #502 (dev-44 R14): the company report showed the market
 *  value in two formats (₹18,52,740 Cr in the header, ₹18.53 L Cr below); the line uses the lakh-crore form of the rest of the page now. */
export function marketCapLine(v: number | null | undefined): string | null {
  const t = marketCapShort(v), size = capSize(v);
  return t ? `Market cap ${t}${size ? " · " + size : ""}` : null;
}

/** The technical scores of a stored Prism report, as the dots need them: the model's rating word (never shown) and the -100..+100 score of each horizon. */
export type TechIn = { score: number | null; rating: string | null };
export type PrismInput = { kind: "loading" | "none" | "hidden" | "locked" }
  | { kind: "report"; final: number | null; word: string; status: string; parts?: Partial<Record<string, number | null>>; short?: TechIn | null; long?: TechIn | null; reason?: string | null; techAsOf?: string | null };
export type BadgeView =
  | { kind: "none" }
  | { kind: "locked" }
  | { kind: "prism"; score: number; word: string; band: ScoreBand; provisional: boolean }
  | { kind: "prism-none" };
/** What the badge at the top of the stock page shows: the Prism rating for a plan with Prism, "locked" for others (a locked Prism chip, "FinLit Prism · see plans").
 *  No stored (or no usable) rating: "not rated yet" with a link. While the rating loads, or when the server hides it, nothing. */
export function badgeView(plan: Plan, admin: boolean, prism: PrismInput): BadgeView {
  if (badgeFor(plan, admin) === "none") return { kind: "locked" };
  if (prism.kind === "none") return { kind: "prism-none" };
  // task #542 (item 52): the server refused the score (the open example company shows the report, not its score): the locked teaser, never a bare "—"
  if (prism.kind === "locked") return { kind: "locked" };
  if (prism.kind !== "report") return { kind: "none" };
  if (prism.final == null || prism.status === "NOT RATED") return { kind: "prism-none" };
  return { kind: "prism", score: prism.final, word: prism.word, band: prismWordBand(prism.final, prism.word), provisional: prism.status === "PROVISIONAL" };
}

/** The reading direction of a Prism financial-health part: every one of the four is "higher is better". Risk is the one people misread: a HIGH Risk score means LOW risk. */
export function partHint(key: string): { short: string; long: string } | null {
  if (key === "risk") return { short: "Higher is better", long: "Higher is better: a higher Risk score means lower risk." };
  return ["fundamental", "valuation", "quality"].includes(key) ? { short: "Higher is better", long: "Higher is better: a higher score is a stronger result." } : null;
}

/** The five word bands of a Prism score, written once so every tooltip quotes the same cut-offs as `partWord` / `scoreTone`. */
export const BAND_RULE = "Strong 80 and above, Healthy 65 to 79, Average 50 to 64, Weak 35 to 49, Poor below 35.";

/* ---- Gold header dots: the six FinLit Prism parameters (4 financial-health, 2 technical) ---- */
export type GoldDot = { key: string; name: string; letter: string; group: "fund" | "tech"; value: number | null; band: ScoreBand; label: string };
/** Financial-health parts in the Prism order, then the two technical horizons. Marks G&P V Q R S L (Growth & Profitability is the only one with more than one letter). */
export const GOLD_DOTS: { key: string; name: string; letter: string; group: "fund" | "tech"; what: string }[] = [
  { key: "fundamental", name: FUND_PART_NAME, letter: "G&P", group: "fund", what: "how steadily sales and profit grow" },
  { key: "valuation", name: "Valuation", letter: "V", group: "fund", what: "the share price against earnings, book value and its own history" },
  { key: "quality", name: "Quality", letter: "Q", group: "fund", what: "financial strength: borrowing, interest cover, returns, cash backing" },
  { key: "risk", name: "Risk", letter: "R", group: "fund", what: "price swings, largest fall, trading activity, pledged shares" },
  { key: "shortTerm", name: "Short-term technical", letter: "S", group: "tech", what: "recent price trend over weeks" },
  { key: "longTerm", name: "Long-term technical", letter: "L", group: "tech", what: "price trend over months" },
];
/** Trend tone to the shared dot colour: positive green, neutral orange, negative red, grey when absent (the colours the Prism card's technical bars use). */
export const trendBand = (t: TrendTone): ScoreBand => (t === "strongpos" || t === "pos" ? "hi" : t === "neutral" ? "mid" : t === "strongneg" || t === "neg" ? "lo" : "na");
/** "23 Oct 2026" from an ISO date (no time zone shift: the date is read as written). */
export const asOfText = (iso: string): string => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso); return m ? `${Number(m[3])} ${["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][Number(m[2]) - 1]} ${m[1]}` : iso; };
/** The six dots for Gold, or null while the report loads or when the server hides it (nothing is drawn: no flicker). A company with no stored or no usable rating
 *  gets six grey dots whose tooltip says why. */
export function goldDots(prism: PrismInput): GoldDot[] | null {
  if (prism.kind === "loading" || prism.kind === "hidden" || prism.kind === "locked") return null;
  const grey = (reason: string): GoldDot[] => GOLD_DOTS.map((d) => ({ key: d.key, name: d.name, letter: d.letter, group: d.group, value: null, band: "na", label: `${d.name}: grey, ${reason}` }));
  if (prism.kind !== "report") return grey("not rated yet");
  if (prism.status === "NOT RATED") return grey(prism.reason ? `not rated: ${prism.reason.replace(/[.\s]+$/, "")}` : "not rated");
  return GOLD_DOTS.map((d) => {
    const base = { key: d.key, name: d.name, letter: d.letter, group: d.group };
    if (d.group === "fund") {
      const v = prism.parts?.[d.key] ?? null;
      if (v == null || !Number.isFinite(v)) return { ...base, value: null, band: "na" as ScoreBand, label: `${d.name}: grey, not available` };
      const word = scoreTone(v);
      const band = prismWordBand(v);   // task #502 D2: the dot's colour follows its word
      return { ...base, value: v, band, label: `${d.name} ${Math.round(v)}: ${BAND_NAME[band]}, ${word}` };
    }
    const t = d.key === "shortTerm" ? prism.short : prism.long, v = t?.score ?? null;
    if (v == null || !Number.isFinite(v)) return { ...base, value: null, band: "na" as ScoreBand, label: `${d.name}: grey, not available` };
    const w = ratingWord(t?.rating, v), band = trendBand(w.tone);
    return { ...base, value: v, band, label: `${d.name} ${fmtScore(v)}: ${BAND_NAME[band]}, ${w.word.toLowerCase()}${prism.techAsOf ? `, as of ${asOfText(prism.techAsOf)}` : ""}` };
  });
}

/** Task #235 (the 18 Nov pack, live bug E2): FinLit Prism's five words and their edges, the server's own (mfscore.engine.LABELS: 80 Strong, 65 Healthy,
 *  50 Average, 35 Weak, else Poor). One helper for every page, so a score reads the same word everywhere; a stored label is used as it is. */
export const PRISM_EDGES: [number, string][] = [[80, "Strong"], [65, "Healthy"], [50, "Average"], [35, "Weak"], [0, "Poor"]];
export function prismBandWord(v: number | null | undefined, label?: string | null): string | null {
  if (label && label.toUpperCase() !== "NOT RATED") return label.charAt(0).toUpperCase() + label.slice(1).toLowerCase();
  if (v == null || !Number.isFinite(v)) return null;
  const s = Math.round(v * 10) / 10;
  return (PRISM_EDGES.find(([e]) => s >= e) ?? PRISM_EDGES[PRISM_EDGES.length - 1])[1];
}
