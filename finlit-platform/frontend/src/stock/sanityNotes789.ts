/** Task #789 (data faults, 21 Dec 2026): what the backend's guard (backend/finlit/normalize/sanity.py) puts on a profit and loss table.
 *  `withheld`: a likely unit slip, every figure of the period shown blank with its reason. `flagged`: a negative revenue, shown as reported with
 *  the note "negative revenue as reported by the company"; every margin and revenue growth rate built on it is blank, "not meaningful with negative
 *  revenue" (revenueForRatios). `stale`: the newest stored quarter is three or more quarters behind the results due, with its date. */
import { nf } from "../lib/format";

export type Withheld = { period: string; periodEnd?: string | null; rule: string; rows: string[] | "all"; reason: string };
export type StaleQuarter = { newestQuarter: string; newestQuarterEnd: string; resultsDueTo: string; monthsBehind: number; reason: string };
export type Flagged = { period: string; periodEnd?: string | null; rule: string; note: string; ratios?: string; totalIncome?: number | null };
type Guarded = { withheld?: Withheld[]; flagged?: Flagged[]; stale?: StaleQuarter };

export const NEGATIVE_NOTE = "negative revenue as reported by the company";
export const NOT_MEANINGFUL = "not meaningful with negative revenue";

/** Task #940: a period whose results hold no revenue from operations: its Revenue is 0 (or blank), never the other income, and nothing is worked out from it. */
export const NO_SALES_RATIOS = "not meaningful without revenue from operations";
/** Task #944: a period of the second source: its total income is known (its own row), its revenue from operations is not. Never "no revenue". */
export const TOTAL_ONLY_RATIOS = "not worked out, because revenue from operations is not known";
const byRule = (t: unknown, rule: string) => new Set((((t || {}) as Guarded).flagged || []).filter((e) => e.rule === rule).map((e) => e.period));
/** The periods of a table whose total income alone is known. */
export const totalOnly = (t?: unknown) => byRule(t, "total_only");

/** A zero without that flag is a real revenue under about ₹50,000, stored as 0.00 crore: never called "no revenue". */
export const TINY_RATIOS = "not meaningful on a revenue below ₹0.01 crore";
/** Why a growth rate between the revenues of these columns of a profit and loss table is blank, or "" when it is worked out. */
export function ratiosWhy(t: { periods: string[]; rows: Record<string, (number | null)[] | undefined> }, ...cols: number[]): string {
  const rev = t.rows.revenue || [], at = cols.filter((i) => i >= 0), none = byRule(t, "no_sales"), only = totalOnly(t);
  return at.some((i) => (rev[i] ?? 0) < 0) ? NOT_MEANINGFUL : at.some((i) => only.has(t.periods[i])) ? TOTAL_ONLY_RATIOS : at.some((i) => none.has(t.periods[i])) ? NO_SALES_RATIOS : at.some((i) => rev[i] === 0) ? TINY_RATIOS : "";
}

/** A revenue row as a margin or growth rate may use it: a negative or zero revenue becomes null; every other value as it is (positive revenues unchanged). */
export function revenueForRatios(v: (number | null | undefined)[]): (number | null)[] {
  return v.map((x) => (x != null && x <= 0 ? null : x ?? null));
}

/** One line per period with a negative revenue: "Sep 2025: negative revenue as reported by the company; its margins and growth rates are not meaningful with negative revenue." */
export function flaggedNotes(t?: unknown): string[] {
  const all = ((t || {}) as Guarded).flagged || [], none = all.filter((e) => e.rule === "no_sales");
  const out = all.filter((e) => e.rule !== "no_sales" && e.rule !== "total_only").map((e) => `${e.period}: ${e.note || NEGATIVE_NOTE}; its margins and growth rates are ${e.ratios || NOT_MEANINGFUL}.`);
  // task #940: every such period in one line per wording, with the total income of up to three of them, else of the newest (a company can have twelve)
  for (const note of new Set(none.map((e) => e.note))) {
    const es = none.filter((e) => e.note === note), all3 = es.filter((e) => (e.totalIncome ?? 0) > 0), inc = es.length > 3 ? all3.slice(-1) : all3;
    out.push(`${es.map((e) => e.period).join(", ")}: ${note}.${inc.length ? ` Total income was ${inc.map((e) => `₹${nf(e.totalIncome as number)} crore${es.length > 1 ? ` in ${e.period}` : ""}`).join(", ")}.` : ""} Margins and growth rates there are ${NO_SALES_RATIOS}.`);
  }
  const only = all.filter((e) => e.rule === "total_only");   // task #944
  if (only.length) out.push(`${only.map((e) => e.period).join(", ")}: ${only[0].note}. The figure is in the Total income row. Margins and growth rates in revenue there are ${TOTAL_ONLY_RATIOS}.`);
  return out;
}

const ROW_NAMES: Record<string, string> = { revenue: "revenue", total_income: "total income", operating_profit: "operating profit" };

/** One line per withheld period: "Sep 2025: no revenue, total income or operating profit shown: revenue below zero in the data FinLit received; being checked against the company's own filing." */
export function withheldNotes(t?: unknown): string[] {
  const list = ((t || {}) as Guarded).withheld || [];
  return list.map((w) => {
    const what = w.rows === "all" ? "no figures shown" : `no ${w.rows.map((r) => ROW_NAMES[r] || r.replace(/_/g, " ")).join(", ").replace(/, ([^,]*)$/, " or $1")} shown`;
    const why = w.reason.charAt(0).toLowerCase() + w.reason.slice(1);
    return `${w.period}: ${what}: ${why} against the company's own filing, so nothing on this page is worked out from it.`;
  });
}

/** The stale newest quarter's note, or "" when it is current enough. */
export function staleNote(t?: unknown): string {
  const s = ((t || {}) as Guarded).stale;
  return s && s.reason ? s.reason : "";
}
