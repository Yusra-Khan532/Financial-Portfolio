/** Task #789 (data faults, 21 Dec 2026): what the backend's guard (backend/finlit/normalize/sanity.py) puts on a profit and loss table.
 *  `withheld`: a likely unit slip (every figure of the period) or a revenue below zero (revenue, total income, operating profit) shown blank, with
 *  its reason. `stale`: the newest stored quarter is three or more quarters behind the results due, with its date. */
export type Withheld = { period: string; periodEnd?: string | null; rule: string; rows: string[] | "all"; reason: string };
export type StaleQuarter = { newestQuarter: string; newestQuarterEnd: string; resultsDueTo: string; monthsBehind: number; reason: string };
type Guarded = { withheld?: Withheld[]; stale?: StaleQuarter };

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
