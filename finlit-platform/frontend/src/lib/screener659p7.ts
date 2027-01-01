// Task #659, phase 7 (Advanced stock screener, the 18 Dec developer pack, reference/helpers.js): the few rules every part of the screener shares.
//   - p1 / prismWord1: FinLit Prism to one decimal everywhere on the screener, and its band word taken from the number as shown (faults 11, N1, P3):
//     79.6 reads "79.6 Healthy", 64.69 reads "64.7 Average", 79.96 reads "80.0 Strong". A stored label is never used: two lists could carry two words.
//   - cname: the company name first, without "Ltd" / "Limited" (faults 17, 71).
//   - signed1: a signed one-decimal figure that never reads "−0.0" (fault 25).
//   - unitOf: the unit a list's own figure is shown with (fault 20): % for a percentage, × for a ratio, a whole number for a count of sessions.
// Describes; never advises.
import { MINUS, nf } from "./format";
import { PRISM_EDGES } from "./scoreBands";
import { displayName } from "./displayName";

/** The score rounded to one decimal, as a number. */
export const round1 = (v: number) => Math.round(v * 10) / 10;
/** "64.7" for 64.69; a dash for no score. */
export const p1 = (v: number | null | undefined): string => (v == null || !Number.isFinite(v) ? MINUS : nf(round1(v), 1));
/** The band word of a Prism score as it is shown (one decimal): Strong 80+, Healthy 65–79.9, Average 50–64.9, Weak 35–49.9, Poor under 35. */
export function prismWord1(v: number | null | undefined): string | null {
  if (v == null || !Number.isFinite(v)) return null;
  const s = round1(v);
  return (PRISM_EDGES.find(([e]) => s >= e) ?? PRISM_EDGES[PRISM_EDGES.length - 1])[1];
}
/** "64.7 Average". */
export const prismText1 = (v: number | null | undefined): string => (v == null || !Number.isFinite(v) ? "Not rated" : `${p1(v)} ${prismWord1(v)}`);
/** Healthy or Strong, by the shown score (the Quality momentum strip counts these, P3). */
export const soundPrism = (v: number | null | undefined): boolean => { const w = prismWord1(v); return w === "Healthy" || w === "Strong"; };

/** The company name without "Ltd", "Ltd." or "Limited" at its end, written the site's way (capitals become title case). */
export const cname = (n: string | null | undefined): string => displayName(String(n ?? "").trim()).replace(/\s+(Ltd\.?|Limited)$/i, "").trim();
/** What a company row shows as its name: the name without Ltd, else the code. */
export const shownName = (r: { symbol: string; name?: string | null }): string => cname(r.name) || r.symbol;

/** "+1.5", "−0.3", and "0.0" for anything that rounds to zero (never "−0.0" or "+0.0"). */
export function signed1(v: number, d = 1): string {
  const r = Math.round(v * 10 ** d) / 10 ** d;
  return r === 0 ? nf(0, d) : (r > 0 ? "+" : MINUS) + nf(Math.abs(r), d);
}

/** Fault 20: a list's own figure with its unit, read from the column's full label (the short header drops "(%)"). */
export type Unit = "pct" | "times" | "whole" | null;
export function unitOf(label: string, key = ""): Unit {
  const l = label.toLowerCase();
  if (/^sessions|^days in|^years|sessions in the range|^ipo age/.test(l) || /_sessions$|^years_/.test(key)) return "whole";
  if (/\(%\)|\(points\)|%$|^promoter stake|^against the|^below the|^4-session range|^10-session range|^range top it closed/.test(l) && !/\(rs\)|\(₹\)/.test(l)) return /\(points\)/.test(l) ? null : "pct";
  if (/^volume|^volatility against|in daily ranges|range in daily ranges/.test(l)) return "times";
  return null;
}
/** The figure with its unit: "3.5%", "1.8×", "8". */
export function withUnit(v: number, u: Unit, d = 1): string {
  const s = (x: number, k: number) => (x < 0 ? MINUS : "") + nf(Math.abs(x), k);
  return u === "pct" ? `${s(v, d)}%` : u === "times" ? `${s(v, d)}×` : u === "whole" ? s(Math.round(v), 0) : s(v, d);
}

/** Fault 14: a profit growth this large comes from a year-ago profit close to zero. It is marked "from a very low base" and placed after the others. */
export const LOW_BASE_PCT = 500;
export const lowBase = (v: unknown): boolean => typeof v === "number" && Number.isFinite(v) && v >= LOW_BASE_PCT;
export const LOW_BASE_WORDS = "from a very low base";
/** The very-low-base profit growths after the normal figures. The server orders and numbers a paged list this way (presets/api.low_base_last); this keeps
 *  the order for a list that comes in one piece. */
export const lowBaseLast = <T extends Record<string, unknown>>(rows: T[]): T[] =>
  [...rows.filter((r) => !lowBase(r.q_profit_yoy)), ...rows.filter((r) => lowBase(r.q_profit_yoy))];

/** Fault 61: one name for the index and one for the first Prism part, wherever the screener writes them. */
export const oneTerm = (s: string): string => s.replace(/\bNifty 500\b/g, "NIFTY 500").replace(/\bGrowth & Profitability\b/g, "Growth");

/** N9: NSE's sector names with their commas ("Oil, Gas & Consumable Fuels", "Media, Entertainment & Publication"). */
const COMMA: [RegExp, string][] = [[/^Oil,? Gas & Consumable Fuels$/i, "Oil, Gas & Consumable Fuels"], [/^Media,? Entertainment & Publication$/i, "Media, Entertainment & Publication"]];
export const sectorName = (s: string | null | undefined): string => { const t = String(s ?? "").trim(); for (const [re, v] of COMMA) if (re.test(t)) return v; return t; };

/** Fault 42: the industry a row shows in List + chart, the same name the Industry filter uses (cls_industry), then the older sector field. */
export const industryOf = (r: Record<string, unknown>): string => (typeof r.cls_industry === "string" && r.cls_industry.trim() ? r.cls_industry.trim() : typeof r.sector === "string" ? sectorName(r.sector) : "");

/** Task #659, point 3: a move the server holds back (a one-day fall of more than 40% that no recorded bonus or split explains) says so instead of a dash. */
export const HELD_WORD = "Being checked";
export const HELD_WHY = "the price fell by more than 40% in one day. A bonus or a split does that too, so the move is shown once that day has been checked.";
export const heldNote = (v: unknown): string | null => (typeof v === "string" && v ? v : null);
