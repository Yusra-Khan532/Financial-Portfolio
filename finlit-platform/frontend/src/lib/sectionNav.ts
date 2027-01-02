// The stock page's sections, for the sticky section bar and its "All sections" panel: id, name, icon and a one-line hint of what the section holds,
// plus the pure keyboard rule of the panel's grid.
export type NavItem = [id: string, label: string, icon: string, hint: string];

/** Developer file 41 (founder, 25 Nov 2026): the report runs like a funnel, from the company out to its industry, its sector and the economy; News and
 *  filings and the Discussions stay last. Chart lab (old 08) is merged into the sections it repeated and Gold insights (old 15) is gone. This list is the
 *  one order: the page draws its sections in it, and each section's number comes from it (a test holds the page to it). */
export const NAV: NavItem[] = [
  // task #532 (developer file 44c, 4 Dec 2026, P3): "the order of the report page we prepared, with Company description first"; dev-44's R3 order and
  // its "01 Summary" are undone, and Scores stays unnumbered above the bar (it links up to the Prism card and the score history).
  ["prism", "Scores", "gauge", "FinLit Prism: the fundamental score and the two technical scores, side by side"],
  // the company
  ["business", "Company", "building", "What the company does and how it earns"],
  ["notes", "Strengths & weaknesses", "notes", "Every red flag, watch item and strength in one list, each linking to its section"],
  ["price", "Price", "line", "Price chart, returns, technical levels and price statistics"],
  ["quarter", "Quarter", "notes", "The latest quarter against a year ago"],
  ["financials", "Financials", "bars", "Profit and loss, balance sheet and cash flow, one below the other, then all their charts"],
  ["trends", "Trends", "line", "How sales, profit and cash have moved"],
  // 25 Dec 2026: the forecast left section 05 (filed results and estimates were one under the other in one section) and stands on its own, right after the past
  ["forecast", "Forecast", "growth", "Estimates of sales, profit and EPS for the next 1, 3 and 5 years, with the range they were tested on"],
  ["segments", "Segments", "pie", "Where the revenue comes from"],
  ["ratios", "Ratios", "gauge", "Valuation, returns, margins and debt"],
  ["dupont", "DuPont analysis", "layers", "What drives return on equity"],
  ["earnings", "Earnings & cash", "coins", "Is the profit real, and is it turning into cash?"],
  ["dividends", "Dividends", "coins", "Dividend history, bonus issues and splits, and what it would pay you"],
  ["ownership", "Shareholding", "pie", "Promoters, institutions and the public"],
  // its industry, its sector and the economy
  ["peers", "Peers", "layers", "How the company compares with its peers"],
  ["sector", "Industry", "activity", "Its industry against the others, and where the company ranks inside it"],   // developer file 47: the peers are 13's; no Risk tab
  ["macro", "Macro", "globe", "Is the economy helping its sector? The reading, its drivers and indicators"],
  // what it has filed, and what members say
  ["news", "News & filings", "notes", "Announcements, annual reports, credit ratings and concalls"],   // task #470: the section is a button to the filings page (task #752: /news?co=)
  ["community", "Discussions", "users", "What members are discussing about this company: read, reply or start one"],
];

/** Each report section's one heading (developer file 48), in the founder's own words of 27 Nov 2026, 2:30 pm (developer file 49): the names analysts use, so
 *  a reader finds the DuPont analysis or the shareholding pattern by its name. 04 to 07 kept file 48's headings; 10 and 15 were for us to name. The
 *  section bar, the All sections panel and a phone's closed rows use the short names in NAV above, which match these. */
export const HEADING: Record<string, string> = {
  business: "Company description",
  notes: "Strengths and weaknesses",
  price: "Price, technicals and returns",
  quarter: "Latest quarterly results",
  financials: "Profit & loss, balance sheet and cash flow",
  trends: "Sales, profit and cash over the years",
  forecast: "Forecast of sales, profit and EPS",
  segments: "Revenue by business segment",
  ratios: "Financial ratios and history",
  dupont: "DuPont analysis",
  earnings: "Earnings quality and cash conversion",   // is the profit backed by cash, collections and stock, one-off items, the six checks
  dividends: "Dividends and history",
  ownership: "Shareholding pattern",
  peers: "Comparison with peers",
  sector: "Industry analysis",
  macro: "Macro impact on the sector",   // the founder asked "economy vs sector, or macro?": it shows how rates, prices and growth bear on the sector, not a contest
  news: "News and filings",
  community: "Community discussions",
};

/** The first section of each reading group: the bar draws a thin separator before it (price · results · ratios · shareholders · industry, sector and
 *  economy · filings and discussions). */
export const GROUP_START = new Set(["price", "quarter", "ratios", "dividends", "peers", "news"]);

/** Each chip, each "All sections" line and each section heading shows its number ("01 Company" … "17 Discussions"); Scores has none. The numbers follow
 *  NAV, so moving a section renumbers every place at once. */
const NUMBERS: Record<string, string> = Object.fromEntries(NAV.filter(([id]) => id !== "prism").map(([id], i) => [id, String(i + 1).padStart(2, "0")]));
export const sectionNo = (id: string): string | null => NUMBERS[id] ?? null;
/** The sections to list (Where it stands took over the old Leadership section, final pages pack board 17). Task #283: the Scores line names FinLit Prism,
 *  FinLit's only company score, for every plan. */
export const navFor = (model?: "prism" | null): NavItem[] => { void model; return NAV; };

/** Where arrow keys move inside the panel's grid of `n` items laid out in `cols` columns: Left/Right step one (wrapping), Up/Down step a row (staying put at the
 *  top and bottom edge), Home/End jump to the ends. Any other key returns the same index. */
export function moveIndex(i: number, key: string, n: number, cols: number): number {
  if (n <= 0) return -1;
  const c = Math.max(1, cols), last = n - 1;
  switch (key) {
    case "ArrowRight": return i >= last ? 0 : i + 1;
    case "ArrowLeft": return i <= 0 ? last : i - 1;
    case "ArrowDown": return i + c <= last ? i + c : i;
    case "ArrowUp": return i - c >= 0 ? i - c : i;
    case "Home": return 0;
    case "End": return last;
    default: return i;
  }
}

/** The number of columns a CSS grid is drawing, read from its computed template (falls back to 1). */
export const columnsOf = (template: string): number => Math.max(1, template.split(" ").filter(Boolean).length);
