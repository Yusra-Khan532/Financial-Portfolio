// Task #666 (the owner, 27 Dec 2026: the logo everywhere, "but make it more fast"): the kinds of page most people from a search engine open first, each with
// the file that draws it. The build writes the addresses of its scripts and styles into the page, and public/theme-init.js asks for them as soon as the site's
// style sheet is in, instead of after the main script has run: while the logo plays, the page behind it is already on its way. Used by vite.config.ts at build time.
// A company report's files are large (about 430 KB; the others 30 to 130): asked for that soon they held the main script up and the logo stayed 0.1 s longer,
// so they wait until all of the site's own files are in ("after").
export const PAGE_KINDS: readonly (readonly [address: string, source: string, when?: "after"])[] = [
  ["^/stocks/[^/]+/?$", "/stock/StockPage.tsx", "after"],
  ["^/funds/\\d+/?$", "/mf/report/FundReport.tsx"],
  ["^/ipo/\\d+/?$", "/pages/IpoReport.tsx"],
  ["^/glossary/[^/]+/?$", "/pages/Glossary.tsx"],
  ["^/learn/(sectors|economy|indices|tools)/.+$", "/learn/LearnDoc.tsx"],
];
