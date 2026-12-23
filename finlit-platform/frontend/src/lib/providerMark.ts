// Task #923 (22 Dec 2026): FinEdge's feed has an end, FEED_LAST_DAY. The backend adds a `provider` block to a company's financials (results due and
// missing, SEBI Reg 33), its shareholding (Reg 31), the Dashboard's batch and the portfolio overview (finlit/provider_end.py). These helpers turn it
// into the one line every page shows. They describe what FinLit's data holds; they never advise.

/** The block the backend sends (provider_end.results_mark / shareholding_mark). */
export type ProviderMark = {
  asOf: string; note: string; text?: string;
  lastPeriod?: string; lastQuarter?: string; missingQuarters?: string[]; missingYears?: string[];
};

/** The feed's last day: the one date on the website's side (backend/finlit/finedge_end.py LAST_DAY; tests/test_finedge_end_899.py compares the two). */
export const FEED_LAST_DAY = "2027-01-22";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2027-01-22" as "22 Jan 2027". */
export const dayText = (iso: string): string => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
export const FEED_LAST_DAY_TEXT = dayText(FEED_LAST_DAY);

const istDay = (at: Date) => new Date(at.getTime() + 330 * 60_000).toISOString().slice(0, 10);

/** True once India's date is past the feed's last day. */
export const feedEnded = (now: Date = new Date()): boolean => istDay(now) > FEED_LAST_DAY;

/** For pages built from derived figures (the screener, FinLit AI's charts): one note for the whole page once the feed has ended. */
export const PAGE_NOTE = `Company figures here are provider figures fetched by ${FEED_LAST_DAY_TEXT}. Results published after that date are not in FinLit's data yet.`;

export const isMark = (m: unknown): m is ProviderMark => !!m && typeof m === "object" && typeof (m as ProviderMark).note === "string";

/** One company's line: the backend's own sentence, or its short note. */
export const markLine = (m: ProviderMark): string => m.text || `${m.note.charAt(0).toUpperCase()}${m.note.slice(1)}.`;

const listNames = (names: string[], max = 5): string =>
  names.length <= max ? names.join(", ") : `${names.slice(0, max).join(", ")} and ${names.length - max} more`;

/** The day the shown figures were fetched, over several companies: their own words when they all say the same, else the first day to the last. */
const marksNote = (marks: ProviderMark[]): string => {
  const notes = [...new Set(marks.map((m) => m.note))];
  if (notes.length === 1) return notes[0];
  const days = marks.map((m) => m.asOf).sort();
  return notes.every((n) => n.includes(" as of ")) ? `provider figures as of ${dayText(days[0])} to ${dayText(days[days.length - 1])}`
    : `provider figures fetched by ${dayText(days[days.length - 1])}`;
};

/** Many companies (the Dashboard, the portfolio): one line naming those whose results or filings are due and not in FinLit's data. */
export const marksLine = (items: { symbol: string; name?: string | null; mark?: unknown }[]): string | null => {
  const marked = items.filter((i) => isMark(i.mark));
  if (!marked.length) return null;
  const names = marked.map((i) => i.name || i.symbol);
  const n = marked.length;
  return `${n === 1 ? "One company" : `${n} companies`} (${listNames(names)}) ${n === 1 ? "has" : "have"} results due that are not in FinLit's data yet: `
    + `the figures shown are ${marksNote(marked.map((i) => i.mark as ProviderMark))}.`;
};
