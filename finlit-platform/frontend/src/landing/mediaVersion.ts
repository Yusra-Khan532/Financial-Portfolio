// Task #849: the landing page's clips, preview pictures and product tour carry the current logo since 22 Dec 2026 under their old file names. Browsers and
// Cloudflare keep these files for 4 hours, so their addresses carry this mark and are fetched afresh at once, as the logo files' do (brandLogo.ts, task #900).
// When a file is replaced again, change the number in the same pull request, and never ask the live site for the new address before its files are live.
// 849b: the Discover, FinLit AI and Reverse valuation files, replaced after the others.
// 849c: Stock screener, Correlation charts, Results, Discussion forums, News sentiments and News & filings recorded again (they named a retired plan, or
// showed a page that has changed since).
// 849d: Market events & index recorded again on the current page (made-up companies and filings, public index levels).
// 849e: the product tour, light and dark, is the owner's new 50-second one (1 Jan 2027).
// 849f: All my investments shows what a portfolio holds, not its gain, and Equity portfolio plays its part of the tour (task #961, fix 5).
export const MEDIA_V = "?v=849f";
