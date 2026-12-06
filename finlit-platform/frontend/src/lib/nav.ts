// The site's map, in one place. The header menus, the phone menu, the left rail of the product pages and the footer are all built from this list,
// so a page is named, grouped and ordered the same way everywhere. Each entry is [path, label, one line about it, icon].
// `gold` marks tools that need the Gold plan (shown as a small tag, never hidden: locked tools stay visible behind an unlock card).

export type NavItem = { to: string; label: string; sub: string; icon: string; gold?: boolean; end?: boolean; not?: string; /** the day the page was added (IST) */ added?: string };
export type NavGroup = { title?: string; items: NavItem[] };
export type NavSection = { id: string; label: string; wide?: boolean; groups: NavGroup[] };

const i = (to: string, label: string, sub: string, icon: string, o: { gold?: boolean; end?: boolean; not?: string; added?: string } = {}): NavItem => ({ to, label, sub, icon, ...o });

/** Task #542 item 17: every "New" tag on the site shows for 14 days from the day the page or feature was added (India time): the day added and the
 *  14 days after it, the rule the screens' cards already follow on the server (presets/api.py _new_since); then it drops by itself (task #136 used
 *  30 days from launch, written as an end day). One rule, so a tag never outstays the others. */
export const NEW_DAYS = 14;
export const newSince = (added: string | null | undefined, now: number = Date.now()): boolean => {
  const t = added ? Date.parse(added + "T00:00:00+05:30") : NaN;
  return !Number.isNaN(t) && now >= t && now < t + (NEW_DAYS + 1) * 864e5;
};
/** A page carries a "New" tag in the menus for 14 days from its `added` day. */
export const isNew = (n: { added?: string }, now: number = Date.now()) => newSince(n.added, now);

/** Pages a Gold member is not offered (founder, 13 Nov 2026, task #100). Empty since task #283: the Basic stock screener, the one page listed, is retired with its
 *  score, and its address opens the Advanced stock screener for everyone. Menus, the left rail, page links and tool cards still pass through `offeredTo`. */
export const NOT_FOR_GOLD = new Set<string>();
export const offeredTo = (gold: boolean) => (n: { to: string }) => !(gold && NOT_FOR_GOLD.has(n.to.split(/[?#]/)[0]));

/* Task #282 (the workspace-menu file of 21 Nov 2026): ONE list of groups, each with its heading, the line under it, its folded word, its icon and its pages.
   The side menu, the folded rail and its pop-outs, Find a page and the top bar's group titles are all built from it, so they cannot drift apart again.
   Rules for a heading (for pages added later): name what is inside in the reader's words, four words or fewer; one line under it listing the kinds of
   pages inside; no plan names as headings (the Gold dot stays on the page); one name everywhere; a new page joins the group whose line describes it;
   order follows the job: what you own, finding, studying, comparing and valuing a company, markets, results, funds, learning. */
export type MenuGroup = { id: string; title: string; line: string; short: string; icon: string; items: NavItem[] };

/** Dashboard sits on its own at the top of the menu, not in a group. */
export const DASHBOARD: NavItem = i("/dashboard", "Dashboard", "Your day at a glance: prices, alerts and scores of what you follow", "table");

export const MENU: MenuGroup[] = [
  { id: "mine", title: "My portfolio & watchlists", line: "Your holdings, watchlists and alerts", short: "Portfolio", icon: "wallet", items: [
    i("/my-investments", "All my investments", "Your shares, mutual funds and ETFs together, looked through to the companies inside", "layers", { added: "2026-11-15" }),   // task #137 (NEW tag in the rail)
    i("/holdings", "Equity portfolio", "Score and mix of the shares you hold", "pie"),
    i("/mf-portfolio", "MF portfolio", "Score, value and returns of the mutual funds you hold", "pie"),
    i("/etf-portfolio", "ETF portfolio", "What your ETFs track and cost, what sits inside them and how risky they are together", "pie", { added: "2026-11-15" }),
    i("/watchlist", "Watchlists", "Follow stocks in named lists", "wallet"),
    i("/alerts", "Alerts", "Price, signals, scores and filings", "bell"),
    // founder, 25 Nov 2026: My baskets is part of the Query builder page now (/baskets opens it there)
  ] },
  { id: "find", title: "Find stocks", line: "Screeners, themes and what big investors hold", short: "Find", icon: "search", items: [
    i("/screener", "Stock screener", "Filter every listed company by size, valuation, growth and debt", "table"),
    i("/advanced-score-screener", "Advanced stock screener", "Every listed company with its Prism score: four financial-health parts and two technical views", "layers", { gold: true }),
    i("/query-builder", "Query builder", "Type a rule like P/E < 15, get the companies; your baskets on the same page", "notes"),
    // task #260 (SHARED §6 of the 20 Nov pack): Discover sits after Query builder, with the green New tag and the pack's line
    i("/discover", "Discover", "Companies by what they are building: themes, filings, sectors", "globe", { added: "2026-11-20" }),
    i("/superinvestors", "Superinvestor portfolios", "What named investors of 1% or more hold, from company filings", "users", { added: "2026-11-18" }),
  ] },
  { id: "company", title: "Analyse a company", line: "One company in depth: report, rating, financials, forecasts", short: "Company", icon: "layers", items: [
    i("/research", "Company report", "A report for every listed company: score, financials, ratios", "search", { not: "/research/stress-lab" }),   // task #411 (bug 2, the same cause): Stress Lab has its own item
    // task #470: the filings, news and presentations with their filters and the Sentiment analysis, moved here from the company report
    i("/timeline", "News sentiments", "Filings, news and presentations with filters, and their sentiment", "notes", { added: "2026-11-29" }),
    i("/prism", "FinLit Prism", "A company's financial health rated in four parts", "layers", { gold: true }),
    i("/outlook", "Profit and revenue forecasting", "Revenue and profit estimates from a company's own history and its sector", "activity", { gold: true }),
    i("/research/stress-lab", "Stress Lab", "How a shock to crude, the rupee or rates would move a company's earnings", "gauge"),
    i("/documents", "Annual reports & presentations", "Annual reports and investor presentations of listed companies", "layers"),
  ] },
  { id: "compare", title: "Compare & chart", line: "Companies side by side, and any figure on a chart", short: "Compare", icon: "line", items: [
    i("/compare", "Compare companies", "Two to four companies side by side, in charts", "compare"),
    i("/graphs", "Chart builder", "Combine metrics in side-by-side charts", "bars", { end: true }),
    i("/graphs/advanced", "Correlation charts", "How two measures move together, with tested trend lines", "spark"),
  ] },
  // task #499 (developer file 43, data/pages.json): every page's line is the pack's i text, word for word (the calculators lost their full stops)
  { id: "calc", title: "Valuation & SIP calculators", line: "Fair value, P/E, DCF, SIP growth, Sharpe and Sortino", short: "Calculators", icon: "gauge", items: [
    i("/eps-calculator", "P/E, EPS & PEG calculator", "Estimate earnings per share and explore P/E and PEG", "gauge"),
    i("/dcf", "DCF valuation calculator", "Estimate intrinsic value using projected future cash flows", "rupee", { gold: true }),
    i("/reverse-valuation", "Reverse valuation", "Solve for the growth, margin, exit multiple or return today's price assumes", "gauge", { gold: true }),
    i("/sip-calculator", "SIP calculator", "Project potential wealth creation through monthly investments", "spark"),
    // task #484 (team, 1 Dec 2026: "remove this calculator from here. just add it as a calculated column in mutual fund and mutual fund screener section and also
    // in reports"): the XIRR calculator is off every menu; the page still opens at /xirr-calculator (founder: menus only). SIP XIRR is a column instead.
    // task #474: two calculators from the team's method note, free like the SIP calculator
    i("/sharpe-ratio-calculator", "Sharpe ratio calculator", "Return above the risk-free rate for each unit of volatility", "balance", { added: "2026-11-29" }),
    i("/sortino-ratio-calculator", "Sortino ratio calculator", "Return above a minimum for each unit of downside, counting only the falls", "shield", { added: "2026-11-29" }),
  ] },
  { id: "markets", title: "Markets & economy", line: "Sectors, FII and DII money, the economy, commodities", short: "Markets", icon: "activity", items: [
    // task #411 (bug 2): Sector Rotation (/sectors/rotation) has its own item, so Sector Pulse is not marked there; its industry pages stay under it
    i("/sectors", "Sector Pulse", "Which NSE industries are below trend, bouncing back or losing steam", "activity", { not: "/sectors/rotation", gold: true }),   // SHARED §3 (20 Nov pack): the shared Pulse words
    i("/sectors/rotation", "Sector Rotation", "Which NSE industries are pulling ahead of the average industry, and which are falling behind", "activity", { gold: true }),   // 5 Dec 2026 (owner): Gold and Platinum only
    i("/premium/markets", "Market events & index", "Index moves and the events behind them", "activity", { gold: true }),
    i("/fii-dii", "FII & DII flows", "Institutional buying and selling, streaks and history", "bars"),
    i("/macro", "India economy", "Inflation, growth, interest rates and reserves", "activity"),
  ] },
  { id: "news", title: "Results, IPOs & news", line: "Who reports when, the latest results, IPOs and filings", short: "News", icon: "bell", items: [
    i("/results", "Results", "Who reports when, how each industry did, every company's results", "calendar", { end: true }),   // task #330: one page
    i("/concalls", "Concall monitor", "Earnings call recordings, transcripts, presentations and upcoming calls", "play", { added: "2026-11-21" }),   // task #278 (after the pack): joins the group whose line describes it
    i("/ipo", "IPOs", "Issues open now and upcoming, and every IPO since 2020: listing, subscription, GMP and returns", "activity"),   // task #329: one page for the IPO calendar and All IPOs
    i("/news", "News & filings", "Exchange filings and headlines", "notes", { not: "/news/journal" }),   // task #535: the journal has its own item
    // task #535: world and market news written by the FinLit team, beside the live exchange feed
    i("/news/journal", "News Journal", "World and market news written by the FinLit team, with sources", "notes", { added: "2026-12-05" }),
  ] },
  { id: "funds", title: "Mutual funds & ETFs", line: "Find, screen and compare funds and ETFs", short: "Funds", icon: "pie", items: [
    i("/funds", "Mutual funds", "NAV, returns, fund size and risk for every scheme", "pie", { not: "/funds/screener" }),   // task #411 (bug 2, the same cause): the fund screener has its own item
    i("/funds/screener", "Mutual fund screener", "Filter every fund by type, cost, returns, risk and portfolio", "layers"),
    i("/etfs", "ETFs", "Exchange-traded funds: price, returns and risk", "bars"),
    // task #550: where fund money went last month and how sector fund groups have done, from AMFI's data (free)
    i("/sip-pulse", "SIP Pulse", "Where fund money went last month and how sector funds have done", "activity", { added: "2026-12-06" }),
  ] },
  { id: "learn", title: "Learn", line: "Glossary, F&O lessons, bookmarks, research notes, the forum", short: "Learn", icon: "book", items: [
    i("/glossary", "Glossary", "Terms in plain words, with formulas", "book"),
    // MarketPulse ideas, item 6 (founder, 26 Nov 2026): lessons with quizzes, inside Learn; open to everyone like the rest of Learn
    i("/learn/fno-academy", "F&O Academy", "Futures and options in short lessons, with quizzes, payoff diagrams and a costs calculator", "book", { added: "2026-11-29" }),
    i("/dashboard#dsh-learn", "Your bookmark", "The words you bookmarked from Word of the Day, on your dashboard", "book"),   // task #315 (the team's name)
    // founder, 25 Nov 2026: the two Sector Pulse and Sector Rotation guides are off the Learn menu (and Find a page); they stay at their
    // addresses and open from the "full guide" link on Sector Pulse and Sector Rotation
    i("/blog", "Insights & blog", "Research notes and explainers", "spark"),
    i("/forum", "Discussion forums", "Information and opinion only, moderated", "users"),
  ] },
  { id: "apps", title: "Apps & add-ons", line: "FinLit in your browser and in your AI assistant", short: "Apps", icon: "spark", items: [
    i("/browser-extension", "Browser extension", "Look up terms and scores on any web page", "spark"),
    i("/mcp", "Connect AI assistants", "Free, read-only data for Claude, ChatGPT and Cursor", "spark"),
  ] },
];
const G = (id: string) => MENU.find((g) => g.id === id)!;
const titled = (id: string): NavGroup => ({ title: G(id).title, items: G(id).items });

/** Find a page (task #282): a page matches on its name, its one line, its group's heading, and these short aliases (old names and plan words). */
export const ALIASES: Record<string, string[]> = {
  "/documents": ["documents", "annual report", "presentation"],
  "/timeline": ["company timeline", "timeline", "sentiment", "announcements", "exchange filings", "corporate announcements"],   // task #470; task #480: the old name finds it
  "/advanced-score-screener": ["advanced", "prism screener", "advanced screener"],
  "/mcp": ["mcp", "claude", "chatgpt"],
  "/query-builder": ["my baskets", "saved queries"],   // founder, 25 Nov 2026: My baskets is on the Query builder page ("baskets" is already in its line)
};
export function menuMatch(q: string, it: NavItem, g?: { title: string }): boolean {
  const s = q.trim().toLowerCase();
  if (!s) return true;
  const hay = [it.label, it.sub, g?.title ?? "", ...(ALIASES[it.to.split(/[?#]/)[0]] ?? []), it.gold ? "gold" : ""].join(" ").toLowerCase();
  return hay.includes(s);
}

/** The top bar's menus, built from the same groups (the pack keeps seven menus; only the group titles inside change). */
export const SECTIONS: NavSection[] = [
  { id: "myfinlit", label: "My portfolio", groups: [{ items: [DASHBOARD] }, titled("mine")] },
  { id: "research", label: "Research", wide: true, groups: [titled("find"), titled("company"), titled("compare"), titled("calc")] },
  { id: "markets", label: "Markets", groups: [titled("markets")] },
  { id: "news", label: "Results & news", groups: [titled("news")] },
  { id: "funds", label: "Funds", groups: [titled("funds")] },
];

/** Everything else, under "More" in the header: learning, the apps and the company. */
export const MORE: NavSection = { id: "more", label: "More", groups: [
  titled("learn"),
  titled("apps"),
  { title: "About FinLit", items: [
    i("/about", "About FinLit", "Who we are and how we work", "users"),
    i("/why-we-exist", "Why we exist", "The problem we set out to fix", "quality"),
    i("/services", "Services", "Portfolio reviews and financial planning", "wallet"),
    i("/contact", "Contact", "Talk to the team", "notes"),
    i("/feedback", "Share feedback", "Help us build a smarter FinLit", "spark"),
  ] },
] };
MORE.wide = true;

/** Pricing sits in the header on its own. */
export const PRICING: NavItem = i("/plans", "Pricing", "Free, Mutual Fund + ETF, Equity Portfolio, Gold and Platinum", "crown");

/** Does this address belong to the item (itself or a page under it)? `end` items match only themselves; `not` names a sibling page that has its own item. */
export const isHere = (path: string, it: NavItem) => path === it.to || (!it.end && path.startsWith(it.to + "/") && !(it.not && (path === it.not || path.startsWith(it.not + "/"))));
export const sectionHere = (path: string, s: NavSection) => s.groups.some((g) => g.items.some((it) => isHere(path, it)));

/* Task #310 part D (the 22 Nov pack, 04-navigation.md): one layer per job. Signed in on a tool page, the left menu moves between pages and the top bar
   keeps the logo, search, Ask FinLit AI, theme, notifications and account; marketing pages and signed-out visitors keep the top menus. */

/** The ticker strip shows on the dashboard and the Markets pages only (the same values are on the dashboard); every other page gets its 34px back.
 *  Task #542, item 20 (M20, "on every market page or none"): the market pages are the menu's "Markets & economy" group (Sector Pulse, Sector Rotation,
 *  Market events & index, FII & DII flows, India economy) and Markets today (/markets, the Markets tab), which had none. On a phone the strip is hidden
 *  on every page (mobile-app.css), so there it is none. */
export const MARKETS_TODAY: NavItem = i("/markets", "Markets today", "The Nifty 50, India's indices, sector mood, FII and DII money, IPOs and results this week", "activity", { end: true });
export const TAPE_PAGES: NavItem[] = [DASHBOARD, MARKETS_TODAY, ...G("markets").items];
export const showsTape = (path: string) => TAPE_PAGES.some((it) => isHere(path, it));

/** Sibling pages shown as page tabs (ui-tabs) directly under the title: the two sector pages and the three portfolios (the screeners have ScreenerHead). */
export type Sibling = { to: string; label: string };
export const SIBLINGS: Record<"sectors" | "portfolios" | "fundCalcs" | "riskRatios", { label: string; items: Sibling[] }> = {
  sectors: { label: "Sector pages", items: [{ to: "/sectors", label: "Sector Pulse" }, { to: "/sectors/rotation", label: "Sector Rotation" }] },
  portfolios: { label: "Portfolios", items: [{ to: "/holdings", label: "Equity portfolio" }, { to: "/mf-portfolio", label: "MF portfolio" }, { to: "/etf-portfolio", label: "ETF portfolio" }] },
  fundCalcs: { label: "Mutual fund calculators", items: [{ to: "/sip-calculator", label: "SIP calculator" }, { to: "/xirr-calculator", label: "XIRR calculator" }] },   // task #439
  // task #474: the two risk-adjusted return calculators as page tabs under the title (the tabs carry the same returns across)
  riskRatios: { label: "Risk-adjusted return calculators", items: [{ to: "/sharpe-ratio-calculator", label: "Sharpe ratio" }, { to: "/sortino-ratio-calculator", label: "Sortino ratio" }] },
};

/** A section bar shows only when the page has this many sections or more. */
export const SECTION_BAR_MIN = 4;

/** Task #502 (dev pack 44): the company report's own route, /stocks/{symbol} (the only route under /stocks). The shell adds the class
 *  "co-report" there, which scopes the report's surface, edge and contrast rules (styles/task502a.css). */
export const isCompanyReport = (pathname: string) => /^\/stocks\/[^/]+\/?$/.test(pathname);
