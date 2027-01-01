// Task #715 (pack 02_i_button_texts.md): every i text of the Discover page, word for word, with the 13 Dec counts worked out from the data (the pack:
// "Counts and dates inside the texts are the 13 Dec 2026 values: work them out from the API; keep the wording around them as written"). Each entry is
// [heading, text]; the button's aria-label is "About <heading>". Plus the 7 questions and the fixed boxes (02 §2, §3).

export type TipCtx = {
  /** themes and broad groups with a company (30 and 2 on 13 Dec) */ specific: number; broad: number;
  /** NSE industries that hold a Discover company (57 on 13 Dec) */ industries: number;
  /** true when this week's Sector Rotation / Pulse has a reading for the industries */ reading: boolean;
};
export const TIP_CTX_DEFAULT: TipCtx = { specific: 30, broad: 2, industries: 57, reading: false };

export type TipKey = "placed" | "mine" | "themes" | "biggest" | "best" | "most" | "stage" | "median" | "uptrend" | "broad" | "filings" | "record" | "nse" | "smap" | "tmap"
  | "sector" | "place" | "prism" | "st" | "lt" | "r3m" | "r1y" | "high" | "mc" | "tone" | "groups" | "sectors" | "calls" | "how" | "rotc" | "srot" | "spulse" | "ltheme"
  | "peers" | "views" | "gold";

const n = (x: number) => x.toLocaleString("en-IN");

export function tipText(k: TipKey, c: TipCtx = TIP_CTX_DEFAULT): [string, string] {
  switch (k) {
    case "placed": return ["Companies placed", "A company is placed when its newest investor presentation has been read and matched to a theme. Companies without a presentation, or whose presentation names no theme, are not on this page yet."];
    case "mine": return ["Your names in Discover", "Your portfolio and watchlist names that Discover has placed in a theme. A name is not placed when its newest investor presentation did not match any theme, or none has been read yet."];
    case "themes": return ["Themes", `${n(c.specific)} themes from the companies’ own investor presentations, then ${n(c.broad)} broad groups. A company sits in the theme its newest presentation talks about most; the other themes it names count as “also mention it”.`];
    case "biggest": return ["Biggest theme", "The theme with the most companies that have it as their main theme."];
    case "best": return ["Best 1-year median", "The theme with the highest 1-year median among themes with 10 or more companies, so one stock alone cannot top the list."];
    case "most": return ["Most filings, 90 days", "The theme whose companies made the most event filings in the last 90 days (orders, capacity, deals, ratings, management, legal). Broad groups are left out."];
    case "stage": return ["Stage", "Stage is the most advanced step the company’s own presentation describes for this theme: Operating (it already earns from it), Under execution (being built), Planned, MoU / pilot, or Not stated."];
    case "median": return ["Median move", "The middle value: half of the companies did better, half did worse. Used because one big mover can distort an average."];
    case "uptrend": return ["Long-term uptrend", "Companies whose long-term trend reads Uptrend or Strong uptrend, out of all companies here. Part of Gold."];
    case "broad": return ["Broad groups", "Broad groups are placed by general words (capacity, orders, expansion) rather than a specific technology, so they mix many industries. Check the figures before reading much into them."];
    case "filings": return ["Filings, 90 days", "Exchange filings of the last 90 days, by type. “2 orders” means two order or contract filings. Results, meeting notices and routine filings are not counted here."];
    case "record": return ["How each group has done", "For every company that enters a group, FinLit notes the date and price and later shows the group’s average return next to the Nifty 500 over the same days, good or bad."];
    case "nse": return ["NSE classification", `NSE groups every listed company four ways, broad to narrow: 12 macro sectors, 22 sectors, 59 industries and basic industries. Each industry sits in one sector, each sector in one macro sector. Discover’s companies sit in ${n(c.industries)} of the 59 industries.`];
    case "smap": return ["Macro sector × theme map", "Each number is how many companies of that row have the column’s theme as their main theme; switch to % to compare rows of different size. Darker means more. Click a number to list those companies."];
    case "tmap": return ["Theme map", "Each tile is a theme. A bigger tile has more companies; the colour is the median price move over the period you pick: green rising, red falling, paler is closer to zero. Click a tile to open the theme."];
    case "sector": return ["Sector · industry", "The company’s sector (NSE’s 22) and, under it, its industry (NSE’s 59). Hover for the macro sector too."];
    case "place": return ["Theme · stage", "The theme the company’s newest presentation talks about most, and how far along it says it is in that theme."];
    case "prism": return ["Prism Fundamental", "Prism Fundamental, 0 to 100: FinLit’s overall reading of the business and the stock (Strong, Healthy, Average, Weak, Poor). Not rated: a new listing or too little data."];
    case "st": return ["Short term", "Short-term trend of the price over the recent weeks (about 5 to 20 trading sessions), from FinLit’s technical score: Strong uptrend, Uptrend, Sideways, Downtrend, Strong downtrend. Not rated: the stock trades too thinly or has too little history."];
    case "lt": return ["Long term", "Long-term trend of the price, from FinLit’s technical score: Strong uptrend, Uptrend, Sideways, Downtrend, Strong downtrend. Not rated: the stock trades too thinly or has too little history."];
    case "r3m": return ["3 months", "Price change over the last 3 months."];
    case "r1y": return ["1 year", "Price change over the last 12 months."];
    case "high": return ["Below 52-week high", "How far the last close is below the highest close of the last 52 weeks. “At the high” means within 0.05%."];
    case "mc": return ["Market cap", "Market value in ₹ crore at the last close. FinLit’s four sizes, the same on every page: Large above ₹75,000 cr, Mid ₹25,000 to ₹75,000 cr, Small ₹10,000 to ₹25,000 cr, Micro below ₹10,000 cr."];
    case "tone": return ["Tone", "Positive minus negative finance words in the presentation or the filings, on a scale from −1 to +1. It describes the wording, not the business."];
    case "groups": return ["What changed", "Companies with at least one exchange filing of that kind in the last 90 days. A company can be in more than one group."];
    case "sectors": return ["Sectors", "NSE’s own classification, with each macro sector’s three biggest themes. Open one for its sectors and companies."];
    case "calls": return ["Earnings calls", "The newest earnings-call transcript each company filed with NSE in the last 400 days, first 80 pages, matched against 8 topics (87 keywords). A topic counts when 2 different keywords or 5 mentions appear. The quote is a sentence that names a keyword and holds a figure; a keyword alone is not a quote. Tone: positive minus negative finance words of the transcript."];
    case "how": return ["How Discover is built", "The newest investor presentation each company filed with NSE (first 80 pages) is matched against the 35 themes of FinLit’s keyword directory. A theme counts when 2 different keywords or 5 mentions appear; the main theme scores highest. Stage: the most advanced the company’s own sentences on the theme show. Filings: every exchange filing of the last 90 days, by type. Sectors: NSE’s own classification."];
    case "rotc": return ["Sector Rotation · Pulse", "Where the industry sits in FinLit’s Sector Rotation and Sector Pulse in the latest weekly reading." + (c.reading ? "" : " This week there is no reading, so it shows “No reading”.")];
    case "srot": return ["Sector Rotation", "FinLit’s weekly reading of each industry against the average industry: ↗ Ahead and gaining, → Ahead but slowing, ↑ Behind but gaining, ↘ Behind and slowing. Same colours as the Sector Rotation page."];
    case "spulse": return ["Sector Pulse", "FinLit’s weekly reading of how broad the move is inside the industry: how many of its companies are rising. Shown when there is a reading."];
    case "ltheme": return ["Largest specific theme", "The theme most of the industry’s companies have as their main theme, leaving out the 2 broad groups."];
    case "peers": return ["Against peers", "Where the company stands in its NSE peer group in the latest weekly comparison: Leader, In line or Laggard, with its rank."];
    case "views": return ["Ready-made views", "Filters you can switch on together. The number on each is how many companies it would leave, given the other filters."];
    case "gold": return ["Part of Gold", "FinLit Prism, the short- and long-term trend and the long-term uptrend share are part of the Gold plan. On Free they show one lock in the heading instead of a lock in every row."];
  }
}
export const TIP_KEYS: TipKey[] = ["placed", "mine", "themes", "biggest", "best", "most", "stage", "median", "uptrend", "broad", "filings", "record", "nse", "smap", "tmap", "sector",
  "place", "prism", "st", "lt", "r3m", "r1y", "high", "mc", "tone", "groups", "sectors", "calls", "how", "rotc", "srot", "spulse", "ltheme", "peers", "views", "gold"];

/** 02 §2: the seven questions, word for word (the first opens on load). */
export const FAQ_715: { q: string; a: string }[] = [
  { q: "How is a company placed in a theme?", a: "FinLit reads each company’s newest investor presentation and matches it against its keyword directory. A company sits in the theme its presentation talks about most; other themes it mentions are listed as “also mentions”. Companies with no presentation yet, or whose presentation names no theme, are not on this page." },
  { q: "What does the stage mean?", a: "The most advanced step the company’s own presentation describes for the theme: Operating, Under execution, Planned, MoU / pilot, or Not stated." },
  { q: "What are macro sectors, sectors and industries?", a: "NSE’s own classification, broad to narrow: 12 macro sectors, 22 sectors and 59 industries." },
  { q: "What do Sector Rotation and Sector Pulse show here?", a: "Where a company’s industry sits in FinLit’s weekly Sector Rotation and Sector Pulse readings. The column shows only when there is a reading." },
  { q: "How are company sizes set?", a: "Large above ₹75,000 cr, Mid ₹25,000 to ₹75,000 cr, Small ₹10,000 to ₹25,000 cr, Micro below ₹10,000 cr, the same on every page." },
  { q: "Why is there no quote for some companies?", a: "The price feed has no close for the day yet, or the company is newly listed. The cell shows “—”." },
  { q: "Does Discover tell me what to invest in?", a: "No. It shows what companies say about themselves and their financial health from filings and prices. Information only, not investment advice." },
];
/** 02 §3: the fixed boxes. */
export const BEFORE_YOU_ACT = "A keyword mention alone does not prove real business in a theme: check the figures, orders, capacity and status in the presentation itself.";
export const HOW_BUILT = "The newest investor presentation each company filed with NSE, first 80 pages, matched against the 35 themes of FinLit’s keyword directory. A theme counts when 2 different keywords or 5 mentions appear. Stage: the most advanced the company’s own sentences on the theme show. Tone: positive minus negative finance words. Filings: every exchange filing of the last 90 days, by type. Sectors: NSE’s own classification.";
export const CALLS_NOTE = "A topic on a call is not proof of business: check the figures in the call or filing itself. Information only, not investment advice.";
export const FOOTER = "Information only, not investment advice.";
