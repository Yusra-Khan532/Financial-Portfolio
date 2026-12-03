// The stock page's sections, for the sticky section bar and its "All sections" panel: id, name, icon and a one-line hint of what the section holds,
// plus the pure keyboard rule of the panel's grid.
export type NavItem = [id: string, label: string, icon: string, hint: string];

/** Developer file 41 (founder, 25 Nov 2026): the report runs like a funnel, from the company out to its industry, its sector and the economy; News and
 *  filings and the Discussions stay last. Chart lab (old 08) is merged into the sections it repeated and Gold insights (old 15) is gone. This list is the
 *  one order: the page draws its sections in it, and each section's number comes from it (a test holds the page to it). */
export const NAV: NavItem[] = [
  // Task #502, Part D R3 (developer file 44, 2 Dec 2026): "Summary → Price → Strengths and weaknesses → Quarter → Peers → Financials (collapsed) →
  // Dividends → Shareholding → Industry → News and Community → FAQ". The sections R3 does not name sit next to their closest named stage: FinLit Prism
  // (Scores) under the summary whose rating line it explains; Trends, Segments, Ratios, DuPont and Earnings & cash in the Financials stage; the Company
  // description with Industry and Macro (the company, its industry, its sector and the economy). The FAQ ("Questions about this page") stays last, under
  // every section, as the layout draws it on every page.
  ["summary", "Summary", "notes", "Price, rating, strengths and flags, valuation against peers and the latest quarter, in five lines"],
  ["prism", "Scores", "gauge", "The FinLit Prism score: financial health and the technical view, side by side"],
  ["price", "Price", "line", "Price chart, returns, technical levels and price statistics"],
  ["notes", "Strengths & weaknesses", "notes", "Every red flag, watch item and strength in one list, each linking to its section"],
  ["quarter", "Quarter", "notes", "The latest quarter against a year ago"],
  ["peers", "Peers", "layers", "How the company compares with its peers"],
  ["financials", "Financials", "bars", "Profit and loss, balance sheet and cash flow, quarterly and yearly, in tables and charts"],
  ["trends", "Trends", "line", "How sales, profit and cash have moved"],
  ["segments", "Segments", "pie", "Where the revenue comes from"],
  ["ratios", "Ratios", "gauge", "Valuation, returns, margins and debt"],
  ["dupont", "DuPont analysis", "layers", "What drives return on equity"],
  ["earnings", "Earnings & cash", "coins", "Is the profit real, and is it turning into cash?"],
  ["dividends", "Dividends", "coins", "Dividend history, bonus issues and splits, and what it would pay you"],
  ["ownership", "Shareholding", "pie", "Promoters, institutions and the public"],
  // the company, its industry, its sector and the economy
  ["business", "Company", "building", "What the company does and how it earns"],
  ["sector", "Industry", "activity", "Its industry against the others, and where the company ranks inside it"],
  ["macro", "Macro", "globe", "Is the economy helping its sector? The reading, its drivers and indicators"],
  // what it has filed, and what members say
  ["news", "News & filings", "notes", "Filings, news and their sentiment, on the Company timeline page"],   // task #470: the section is a button to /timeline
  ["community", "Discussions", "users", "What members are discussing about this company: read, reply or start one"],
];

/** Each report section's one heading (developer file 48), in the founder's own words of 27 Nov 2026, 2:30 pm (developer file 49): the names analysts use, so
 *  a reader finds the DuPont analysis or the shareholding pattern by its name. 04 to 07 kept file 48's headings; 10 and 15 were for us to name. The
 *  section bar, the All sections panel and a phone's closed rows use the short names in NAV above, which match these. */
export const HEADING: Record<string, string> = {
  summary: "At a glance",   // task #502 R1
  business: "Company description",
  notes: "Strengths and weaknesses",
  price: "Price, technicals and returns",
  quarter: "Latest quarterly results",
  financials: "Profit & loss, balance sheet and cash flow",
  trends: "Sales, profit and cash over the years",
  segments: "Revenue by business segment",
  ratios: "Financial ratios and history",
  dupont: "DuPont analysis",
  earnings: "Earnings quality and cash conversion",   // is the profit backed by cash, collections and stock, one-off items, the six checks
  dividends: "Dividends and history",
  ownership: "Shareholding pattern",
  peers: "Comparison with peers",
  sector: "Industry analysis",
  macro: "Macro impact on the sector",   // the founder asked "economy vs sector, or macro?": it shows how rates, prices and growth bear on the sector, not a contest
  news: "Exchange filings and news",
  community: "Community discussions",
};

/** The first section of each reading group: the bar draws a thin separator before it (price · results · ratios · shareholders · industry, sector and
 *  economy · filings and discussions). */
export const GROUP_START = new Set(["prism", "price", "quarter", "peers", "financials", "dividends", "business", "news"]);   // task #502 R3: the reading stages

/** Each chip, each "All sections" line and each section heading shows its number ("01 Summary" … "19 Discussions"); Scores too (task #502 R2). The numbers follow
 *  NAV, so moving a section renumbers every place at once. */
const NUMBERS: Record<string, string> = Object.fromEntries(NAV.map(([id], i) => [id, String(i + 1).padStart(2, "0")]));   // task #502 R2: Scores is numbered like the rest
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
