import type { PageFaq } from "./pageFaqs";

/** Task #752: the questions of the merged News & filings page (/news, which took in News sentiments, /timeline). They replace the PDF-built set for
 *  /news, whose answers described the page before (categories, "Only my watchlist", the deals desk); its deals questions go with the deals to their
 *  Markets page, Block and Bulk Deals (/markets/block-bulk-deals, task #751 E1). */
export const NEWS_FILINGS_FAQ: PageFaq = {
  id: "news-filings", title: "News & filings", section: "News & events", routes: ["/news"],
  items: [
    { q: "What is on this page?", a: "Every exchange filing from the companies FinLit covers, newest first, for the last 7, 30 or 90 days. Each one has a plain headline, a topic, an impact level and the tone of its wording. News sentiments is now part of this page." },
    { q: "What do High, Medium and Low impact mean?", a: "How much a filing of that type usually matters: High for results, orders, big deals, regulator actions and disruptions; Medium for business updates, fund raising and tie-ups; Low for routine or administrative filings. It comes from the type of filing, not from the company or a price call." },
    { q: "What does the tone of the wording mean?", a: "Whether the filing's words lean positive, lean negative or read as neutral, from FinLit's reading of the text. It describes the words, not the share. Routine filings are not scored, and a filing not read yet shows “–” with the reason." },
    { q: "How is “In brief” written?", a: "From a fixed template, not by AI: one template for each announcement type says what that kind of filing is, and the rest is the filing's own details — the company, the date filed, the exchange's category, its headline, its tone or why it has none, and whether the exchange gave its document. Nothing is added that the filing does not carry." },
    { q: "Why are some filings hidden?", a: "Routine filings (stock options, trading plans, shareholding disclosures and the like) are hidden at first. Each day says how many are hidden, with a link to show them, and the Hide routine switch under More shows them all." },
    { q: "Where is the original filing?", a: "Select PDF on the row, or View PDF in the reader: the exchange's own document opens in a new tab." },
    { q: "What are My names?", a: "The companies in your watchlists and portfolio, plus any you add here. Saved filings, read filings and the names you add or remove are kept in this browser." },
    { q: "Can I be told about new filings?", a: "Yes. Alerts for My names opens the Alerts page, where you can choose Any new filing for a company." },
    { q: "Does this page tell me what to buy or sell?", a: "No. It shows what companies filed with the exchange. Information only, not investment advice." },
  ],
};

export const DEALS_FAQ: PageFaq = {
  id: "bulk-block-deals", title: "Block and Bulk Deals", section: "Markets", routes: ["/markets/block-bulk-deals"],
  items: [
    { q: "What is a bulk deal?", a: "Any client's trades in one share on one day that add up to more than 0.5% of the company's listed shares, done in the normal market and published by the exchange after the close." },
    { q: "What is a block deal?", a: "A single large trade in the exchange's separate block-deal windows, at least ₹25 crore an order (₹10 crore before 7 Dec 2025)." },
    { q: "Why is a trade counted once?", a: "NSE often lists a block deal in its bulk file too. Here such a trade is counted once, so totals and the largest deals are not doubled." },
    { q: "Does this page tell me what to buy or sell?", a: "No. It shows what was traded, as NSE published it. Information only, not investment advice." },
  ],
};
