// Task #714 (Chinmay Jain, 13 Dec 2026, the "Deck wall" design pack, src/config/content.js): every fixed word of the Concall monitor in one place.
// Rule: information only. Never buy / sell / hold / target / "best" anywhere on this page (concallMonitor/deckWall714.test.tsx reads this file).
// Where the pack's words promised something FinLit does not have or do, the sentence says what FinLit does (listed in the pull request):
//  - the AI summary has 4 to 8 headed parts the model chooses from the document (backend concall/api.py PROMPT), not five fixed sections, so the
//    locked preview lists the five things the summary covers, and no line says "in 5 parts" or "two-minute";
//  - there are no alerts for new calls, so the Upcoming empty state does not offer "Alert me about new calls".

export type CallType = "earnings" | "investor";

export const CALL_TYPES: Record<CallType, { key: "E" | "I"; label: string; short: string; desc: string; api: string }> = {
  earnings: { key: "E", label: "Earnings call", short: "Earnings", api: "Earnings call", desc: "Results discussion, usually right after the quarter’s numbers." },
  investor: { key: "I", label: "Investor call", short: "Investor", api: "Investor call", desc: "An analyst or investor meet the filings do not tie to a quarter’s results." },
};

/** What an AI summary covers (the backend's instructions to the model), shown behind the lock; the summary's own text is never invented here. */
export const SUMMARY_PARTS: [string, string][] = [
  ["Figures the document states", "Revenue, margins, orders and other numbers, exactly as filed, each with its page."],
  ["Business developments", "Segments, orders, capacity, products and markets the document covers."],
  ["Management’s commentary", "What management said about the quarter, naming the speaker where the page does."],
  ["Plans and outlook", "Growth plans and the outlook as management stated them."],
  ["Risks and challenges", "Headwinds the company itself named."],
];
export const SUMMARY_SHAPE = "4 to 8 parts chosen from what the document covers; each point with its page.";

export const HAS_FILTERS: { key: "ppt" | "summary" | "time"; label: string; tip: string }[] = [
  { key: "ppt", label: "Has deck", tip: "Only calls where the company filed an investor presentation." },
  { key: "summary", label: "AI summary", tip: "Only calls with a filed transcript or presentation an AI summary can be written from." },
  { key: "time", label: "Time stated", tip: "Only calls whose filing says what time the call starts. Counted over the calls loaded on this page." },
];

export const NAV: [string, string][] = [["Results", "/results"], ["News & filings", "/news"], ["Concall monitor", "/concalls"]];

export const SCOPES: ["all" | "portfolio" | "watchlist", string][] = [["all", "All companies"], ["portfolio", "My portfolio"], ["watchlist", "My watchlist"]];
export const SORTS: ["new" | "old" | "az", string][] = [["new", "Newest first"], ["old", "Oldest first"], ["az", "Company A–Z"]];

/** The call search's placeholder: the pack's words, and a shorter one that fits the phone's 16px field whole (below 761px). */
export const SEARCH_PLACEHOLDER = "Search calls by company or NSE symbol";
export const SEARCH_PLACEHOLDER_PHONE = "Company or NSE symbol";
export const LEAD = "What companies told analysts this season. Each card is one call — open it for the deck, the filing and an AI summary.";
export const FRESH_TIP = "We re-read company filings with NSE through the day. New calls appear here within minutes of being filed.";

export const FAQ: [string, string][] = [
  ["Where do these calls come from?", "From each company’s own filings with NSE (Analysts / Institutional Investor Meet / Con. Call Updates, and Investor Presentation). Dates and times are as the company’s letter states them, in IST."],
  ["Why does a call say “time not in filing”?", "Many companies file the intimation without a time. FinLit shows only what the letter states and never guesses."],
  ["What is in an AI summary?", "A summary of the call’s filed transcript, or of the presentation when no transcript is filed yet, in 4 to 8 headed parts: the figures the document states, business developments, management’s commentary, plans and outlook, and the risks it names, each point with its page. Signed-in members on a paid plan get 10 a month; a summary written before opens free."],
  ["Is a summary a recommendation?", "No. It describes what the company said on its call, from its own filings. Information only, not investment advice."],
];

export const UPCOMING_EMPTY = {
  title: "No upcoming calls filed yet",
  text: "Companies usually announce a call a few days ahead. It appears here as soon as the company files the schedule with NSE.",
  action: "See the latest calls",
};

export const NO_SUMMARY = "No deck or transcript has been filed yet that a summary can be read from. It appears here once the company files one.";
