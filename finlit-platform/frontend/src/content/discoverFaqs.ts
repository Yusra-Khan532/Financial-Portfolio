import type { PageFaq } from "./pageFaqs";

/** Discover's seven questions, word for word from the 13 Dec 2026 Discover pack (task #715, 02_i_button_texts §2). */
export const DISCOVER_FAQ: PageFaq = {
  id: "discover", title: "Discover", section: "Research", routes: ["/discover", "/discover/:a", "/discover/:a/:b", "/discover/:a/:b/:c"],
  items: [
    { q: "How is a company placed in a theme?", a: "FinLit reads each company’s newest investor presentation and matches it against its keyword directory. A company sits in the theme its presentation talks about most; other themes it mentions are listed as “also mentions”. Companies with no presentation yet, or whose presentation names no theme, are not on this page." },
    { q: "What does the stage mean?", a: "The most advanced step the company’s own presentation describes for the theme: Operating, Under execution, Planned, MoU / pilot, or Not stated." },
    { q: "What are macro sectors, sectors and industries?", a: "NSE’s own classification, broad to narrow: 12 macro sectors, 22 sectors and 59 industries." },
    { q: "What do Sector Rotation and Sector Pulse show here?", a: "Where a company’s industry sits in FinLit’s weekly Sector Rotation and Sector Pulse readings. The column shows only when there is a reading." },
    { q: "How are company sizes set?", a: "Large above ₹75,000 cr, Mid ₹25,000 to ₹75,000 cr, Small ₹10,000 to ₹25,000 cr, Micro below ₹10,000 cr, the same on every page." },
    { q: "Why is there no quote for some companies?", a: "The price feed has no close for the day yet, or the company is newly listed. The cell shows “—”." },
    { q: "Does Discover tell me what to invest in?", a: "No. It shows what companies say about themselves and their financial health from filings and prices. Information only, not investment advice." },
  ],
};
