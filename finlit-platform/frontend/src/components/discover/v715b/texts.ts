// Task #715 part B: the i texts of All companies and Earnings calls, word for word from the pack's 02_i_button_texts.md (keys as in its reference code).
// The counts and dates inside a text are worked out from the API (02: "work them out from the API; keep the wording around them as written").
export type TipKey = "stage" | "filings" | "sector" | "place" | "prism" | "st" | "lt" | "r3m" | "r1y" | "high" | "mc" | "tone" | "calls" | "rotc" | "srot"
  | "peers" | "views" | "gold";
export type Tip = { t: string; b: string };

export const TIPS: Record<Exclude<TipKey, "calls" | "rotc">, Tip> = {
  stage: { t: "Stage", b: "Stage is the most advanced step the company’s own presentation describes for this theme: Operating (it already earns from it), Under execution (being built), Planned, MoU / pilot, or Not stated." },
  filings: { t: "Filings, 90 days", b: "Exchange filings of the last 90 days, by type. “2 orders” means two order or contract filings. Results, meeting notices and routine filings are not counted here." },
  sector: { t: "Sector · industry", b: "The company’s sector (NSE’s 22) and, under it, its industry (NSE’s 59). Hover for the macro sector too." },
  place: { t: "Theme · stage", b: "The theme the company’s newest presentation talks about most, and how far along it says it is in that theme." },
  prism: { t: "Prism Fundamental", b: "Prism Fundamental, 0 to 100: FinLit’s overall reading of the business and the stock (Strong, Healthy, Average, Weak, Poor). Not rated: a new listing or too little data." },
  st: { t: "Short term", b: "Short-term trend of the price over the recent weeks (about 5 to 20 trading sessions), from FinLit’s technical score: Strong uptrend, Uptrend, Sideways, Downtrend, Strong downtrend. Not rated: the stock trades too thinly or has too little history." },
  lt: { t: "Long term", b: "Long-term trend of the price, from FinLit’s technical score: Strong uptrend, Uptrend, Sideways, Downtrend, Strong downtrend. Not rated: the stock trades too thinly or has too little history." },
  r3m: { t: "3 months", b: "Price change over the last 3 months." },
  r1y: { t: "1 year", b: "Price change over the last 12 months." },
  high: { t: "Below 52-week high", b: "How far the last close is below the highest close of the last 52 weeks. “At the high” means within 0.05%." },
  mc: { t: "Market cap", b: "Market value in ₹ crore at the last close. FinLit’s four sizes, the same on every page: Large above ₹75,000 Cr, Mid ₹25,000 to ₹75,000 Cr, Small ₹10,000 to ₹25,000 Cr, Micro below ₹10,000 Cr." },
  tone: { t: "Tone", b: "Positive minus negative finance words in the presentation or the filings, on a scale from −1 to +1. It describes the wording, not the business." },
  srot: { t: "Sector Rotation", b: "FinLit’s weekly reading of each industry against the average industry: ↗ Ahead and gaining, → Ahead but slowing, ↑ Behind but gaining, ↘ Behind and slowing. Same colours as the Sector Rotation page." },
  peers: { t: "Against peers", b: "Where the company stands in its NSE peer group in the latest weekly comparison: Leader, In line or Laggard, with its rank." },
  views: { t: "Ready-made views", b: "Filters you can switch on together. The number on each is how many companies it would leave, given the other filters." },
  gold: { t: "Part of Gold", b: "FinLit Prism, the short- and long-term trend and the long-term uptrend share are part of the Gold plan. On Free they show one lock in the heading instead of a lock in every row." },
};

/** `calls`, with the days, topics and keywords of the live read (13 Dec: 400 days, 8 topics, 87 keywords). */
export function callsTip(days = 400, topics = 8, keywords = 87): Tip {
  return { t: "Earnings calls", b: `The newest earnings-call transcript each company filed with NSE in the last ${days} days, first 80 pages, matched against ${topics} topics (${keywords} keywords). A topic counts when 2 different keywords or 5 mentions appear. The quote is a sentence that names a keyword and holds a figure; a keyword alone is not a quote. Tone: positive minus negative finance words of the transcript.` };
}
/** `rotc`: its last sentence says whether there is a reading this week (13 Dec: none). */
export function rotcTip(reading: string | null): Tip {
  return { t: "Sector Rotation · Pulse", b: "Where the industry sits in FinLit’s Sector Rotation and Sector Pulse in the latest weekly reading. "
    + (reading ? `The latest reading is of ${reading}.` : "This week there is no reading, so it shows “No reading”.") };
}
export function tipOf(k: TipKey, o: { days?: number; topics?: number; keywords?: number; reading?: string | null } = {}): Tip {
  if (k === "calls") return callsTip(o.days, o.topics, o.keywords);
  if (k === "rotc") return rotcTip(o.reading ?? null);
  return TIPS[k];
}
/** The i button's spoken name (02: “About <name>”). */
export const aboutLabel = (k: TipKey, o?: Parameters<typeof tipOf>[1]) => "About " + tipOf(k, o).t.toLowerCase();
