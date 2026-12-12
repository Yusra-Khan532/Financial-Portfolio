/** Task #656 (team review, 12 Dec 2026): "The accordion at the bottom (What is IDCW? · Direct or Regular: what differs? · What is the Mutual Fund
 *  Score? · What is an exit load?) is an FAQ. Move these answers to the site FAQ page (/faq) under a Mutual funds heading." They were the "Common
 *  questions" at the foot of every fund's page (mf/report/sectionsB.tsx); the answers are kept word for word and join the Mutual funds set
 *  (lib/pageFaqs.ts, SITE_FAQS), so /faq lists them under Mutual funds and the pages show them in their folded "Questions about this page" line. */
export const FUND_PAGE_QUESTIONS: { q: string; a: string }[] = [
  { q: "What is IDCW?", a: "Income Distribution cum Capital Withdrawal: the old “dividend” option. Each payout lowers the NAV." },
  { q: "Direct or Regular: what differs?", a: "Same holdings. Regular includes the distributor’s commission, so its yearly expense is higher." },
  { q: "What is the Mutual Fund Score?", a: "A 0 to 100 health score in four parts: Performance, Risk, Cost and Quality. It describes the past and is part of the Gold plan." },
  { q: "What is an exit load?", a: "A fee taken from the money you withdraw if you redeem before a set time." },
];

/** The FAQ set these join (content/pageFaqs.ts, "Mutual funds", /funds). */
export const MUTUAL_FUNDS_SET = "mutual-funds";
