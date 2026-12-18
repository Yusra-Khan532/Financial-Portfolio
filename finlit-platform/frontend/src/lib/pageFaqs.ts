import { PAGE_FAQS, type PageFaq } from "../content/pageFaqs";
import { FUND_PAGE_QUESTIONS, MUTUAL_FUNDS_SET } from "../content/fundPageFaqs";
import { MF_PORTFOLIO_FAQ } from "../content/mfPortfolioFaqs";
import { MY_PORTFOLIO_FAQ } from "../content/myPortfolioFaqs";
import { GLOSSARY_FAQ } from "../content/glossaryFaqs";
import { ETF_PORTFOLIO_FAQ } from "../content/etfPortfolioFaqs";
import { DISCOVER_FAQ } from "../content/discoverFaqs";
import { MF_SCREENER_FAQ } from "../content/fundScreenerFaqs";
import { DEALS_FAQ, NEWS_FILINGS_FAQ } from "../content/newsFilingsFaqs";

/** Sets written by hand after the PDF (the PDF-built list in content/pageFaqs.ts is generated and not edited). */
const EXTRA_FAQS: PageFaq[] = [MF_PORTFOLIO_FAQ, MY_PORTFOLIO_FAQ, GLOSSARY_FAQ, ETF_PORTFOLIO_FAQ, DISCOVER_FAQ, MF_SCREENER_FAQ, DEALS_FAQ];   // task #752: the deals questions, on Block and Bulk Deals (/markets/block-bulk-deals)   // task #739: the Mutual fund screener's questions   // task #260: Discover's seven questions   // listed first below: a hand-written set wins over the PDF-built one for the same route

/** The PDF-built sets as the site shows them: task #656 moved the fund page's "Common questions" into the Mutual funds set, so /faq lists them under
 *  Mutual funds and /funds and every fund's page show them in their "Questions about this page" line. */
export const SITE_FAQS: PageFaq[] = PAGE_FAQS.map((f) => f.id === MUTUAL_FUNDS_SET
  ? { ...f, items: [...f.items, ...FUND_PAGE_QUESTIONS.filter((x) => !f.items.some((y) => y.q === x.q))] }
  : f.id === NEWS_FILINGS_FAQ.id ? NEWS_FILINGS_FAQ : f);   // task #752: the merged News & filings page's own questions
/** Task #660 (N-12): the All FAQs hub (/faq) lists the sets of pages that are on the site. The option chain has been off since task #213 (its old
 *  address lands on the Gold dashboards), so its 8 questions are no longer listed there. */
const RETIRED_SETS = new Set(["option-chain"]);
/** Task #739: the Mutual fund screener's set (hand-written, so not in the PDF-built list) is listed on the hub too, straight after Mutual funds, so its
 *  "All FAQs" link finds it there. */
export const HUB_FAQS: PageFaq[] = SITE_FAQS.filter((f) => !RETIRED_SETS.has(f.id)).flatMap((f) => (f.id === MUTUAL_FUNDS_SET ? [f, MF_SCREENER_FAQ] : f.id === NEWS_FILINGS_FAQ.id ? [f, DEALS_FAQ] : [f]));
export const MUTUAL_FUNDS_FAQ = SITE_FAQS.find((f) => f.id === MUTUAL_FUNDS_SET)!;

/** Route patterns use react-router's ":param" segments. Query string, hash, a trailing slash and letter case are ignored. */
const clean = (p: string) => p.split(/[?#]/)[0].replace(/\/+$/, "").toLowerCase() || "/";
const segs = (p: string) => clean(p).split("/").filter(Boolean);

/** How well a pattern fits an address: -1 for no match, else the number of fixed (non-param) segments, so a specific route beats a general one. */
export function matchScore(pattern: string, path: string): number {
  const a = segs(pattern), b = segs(path);
  if (a.length !== b.length) return -1;
  let score = 0;
  for (let i = 0; i < a.length; i++) {
    if (a[i].startsWith(":")) { if (!b[i]) return -1; }
    else if (a[i] === b[i]) score++;
    else return -1;
  }
  return score;
}

/** The FAQ set that belongs to this address, or null when the page has none (Learn, Account, Home, legal, sign-in ...). */
export function faqForPath(path: string, all: PageFaq[] = [...EXTRA_FAQS, ...SITE_FAQS]): PageFaq | null {
  let best: PageFaq | null = null, bestScore = -1;
  for (const f of all) for (const r of f.routes) { const s = matchScore(r, path); if (s > bestScore) { best = f; bestScore = s; } }
  return best;
}

/** A link target for a set: the first route that has no parameter (the page itself), else the first route. */
export const faqHref = (f: PageFaq) => f.routes.find((r) => !r.includes(":")) ?? f.routes[0];
