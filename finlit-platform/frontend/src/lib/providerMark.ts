// Task #923 (22 Dec 2026): FinEdge's feed ended on 26 Dec 2026. The backend adds a `provider` block to a company's financials (results due and
// missing, SEBI Reg 33), its shareholding (Reg 31), the Dashboard's batch and the portfolio overview (finlit/provider_end.py). These helpers turn it
// into the one line every page shows. They describe what FinLit's data holds; they never advise.

/** The block the backend sends (provider_end.results_mark / shareholding_mark). */
export type ProviderMark = {
  asOf: string; note: string; text?: string;
  lastPeriod?: string; lastQuarter?: string; missingQuarters?: string[]; missingYears?: string[];
};

/** The feed's last day (provider_end.PROVIDER_ENDED). */
export const FEED_LAST_DAY = "2026-12-26";

const istDay = (at: Date) => new Date(at.getTime() + 330 * 60_000).toISOString().slice(0, 10);

/** True once India's date is past the feed's last day. */
export const feedEnded = (now: Date = new Date()): boolean => istDay(now) > FEED_LAST_DAY;

/** For pages built from derived figures (the screener, FinLit AI's charts): one note for the whole page once the feed has ended. */
export const PAGE_NOTE = "Company figures here are provider figures as of 26 Dec 2026. Results published after that date are not in FinLit's data yet.";

export const isMark = (m: unknown): m is ProviderMark => !!m && typeof m === "object" && typeof (m as ProviderMark).note === "string";

/** One company's line: the backend's own sentence, or its short note. */
export const markLine = (m: ProviderMark): string => m.text || `${m.note.charAt(0).toUpperCase()}${m.note.slice(1)}.`;

const listNames = (names: string[], max = 5): string =>
  names.length <= max ? names.join(", ") : `${names.slice(0, max).join(", ")} and ${names.length - max} more`;

/** Many companies (the Dashboard, the portfolio): one line naming those whose results or filings are due and not in FinLit's data. */
export const marksLine = (items: { symbol: string; name?: string | null; mark?: unknown }[]): string | null => {
  const marked = items.filter((i) => isMark(i.mark));
  if (!marked.length) return null;
  const names = marked.map((i) => i.name || i.symbol);
  const n = marked.length;
  return `${n === 1 ? "One company" : `${n} companies`} (${listNames(names)}) ${n === 1 ? "has" : "have"} results due that are not in FinLit's data yet: `
    + `the figures shown are provider figures as of 26 Dec 2026.`;
};
