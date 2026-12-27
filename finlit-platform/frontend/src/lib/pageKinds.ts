// Task #666 (the owner, 27 Dec 2026: the logo everywhere, "but make it more fast"): the kinds of page most people from a search engine open first, each with
// the file that draws it. The build writes the addresses of its script and style into public/theme-init.js, which asks for them as the page starts, beside
// the site's own script, instead of after that has run: while the logo plays, the page behind it is already on its way. Used by vite.config.ts at build time.
export const PAGE_KINDS: readonly (readonly [address: string, source: string])[] = [
  ["^/stocks/[^/]+/?$", "/stock/StockPage.tsx"],
  ["^/funds/\\d+/?$", "/mf/report/FundReport.tsx"],
  ["^/ipo/\\d+/?$", "/pages/IpoReport.tsx"],
  ["^/glossary/[^/]+/?$", "/pages/Glossary.tsx"],
  ["^/learn/(sectors|economy|indices|tools)/.+$", "/learn/LearnDoc.tsx"],
];
