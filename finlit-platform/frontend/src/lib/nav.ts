// The site's map, in one place. The header menus, the phone menu, the left rail of the product pages and the footer are all built from this list,
// so a page is named, grouped and ordered the same way everywhere. Each entry is [path, label, one line about it, icon].
// `gold` marks tools that need the Gold plan (shown as a small tag, never hidden: locked tools stay visible behind an unlock card).

export type NavItem = { to: string; label: string; sub: string; icon: string; /** a row that opens a form or changes a setting instead of a page */ action?: "query" | "feedback" | "side"; gold?: boolean; end?: boolean; not?: string | string[]; /** the day the page was added (IST) */ added?: string;
  /** Task #553: one of FinLit's own models (header-menus.json `finlitModel`): the header menus draw the small prism mark after its name */ model?: boolean };
export type NavGroup = { title?: string; items: NavItem[] };

const i = (to: string, label: string, sub: string, icon: string, o: { gold?: boolean; end?: boolean; not?: string | string[]; added?: string; model?: boolean } = {}): NavItem => ({ to, label, sub, icon, ...o });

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
// Task #553 (header-menus.json): the Dashboard's icon is the four-tile grid
export const DASHBOARD: NavItem = i("/dashboard", "Dashboard", "Your day at a glance: prices, alerts and scores of what you follow", "grid");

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
    i("/advanced-score-screener", "Advanced stock screener", "Every listed company with its Prism Fundamental score: four financial-health parts and two technical views", "layers", { gold: true, model: true }),
    i("/query-builder", "Query builder", "Type a rule like P/E < 15, get the companies; your baskets on the same page", "notes"),
    // task #260 (SHARED §6 of the 20 Nov pack): Discover sits after Query builder, with the green New tag and the pack's line
    i("/discover", "Discover", "Companies by what they are building: themes, filings, sectors", "globe", { added: "2026-11-20", model: true }),
    i("/superinvestors", "Superinvestor portfolios", "What named investors of 1% or more hold, from company filings", "users", { added: "2026-11-18" }),
  ] },
  { id: "company", title: "Analyse a company", line: "One company in depth: report, rating, financials, forecasts", short: "Company", icon: "layers", items: [
    i("/research", "Company report", "A report for every listed company: score, financials, ratios", "search", { not: "/research/stress-lab" }),   // task #411 (bug 2, the same cause): Stress Lab has its own item
    i("/prism", "FinLit Prism", "A company’s financial health rated in four parts", "layers", { gold: true, model: true }),
    i("/outlook", "Profit and revenue forecasting", "Revenue and profit estimates from a company’s own history and its sector", "activity", { gold: true }),
    i("/research/stress-lab", "Stress Lab", "How a shock to crude, the rupee or rates would move a company’s earnings", "gauge"),
    i("/documents", "Annual reports & presentations", "Annual reports and investor presentations of listed companies", "layers"),
  ] },
  // Task #553 (header-menus.json, HEADER-SPEC "Research"): Sector Pulse and Sector Rotation moved from Markets to their own Sectors group, shown in
  // Research (a soft green box; task #660 SW-9 took its "Moved here from Markets" label off); one group, so the side menu, the header, the phone menu and the footer place them alike
  { id: "sectors", title: "Sectors", line: "Industries below trend, recovering or pulling ahead", short: "Sectors", icon: "activity", items: [
    // task #411 (bug 2): Sector Rotation (/sectors/rotation) has its own item, so Sector Pulse is not marked there; its industry pages stay under it
    i("/sectors", "Sector Pulse", "Which NSE industries are below trend, bouncing back or losing steam, read by FinLit after every close", "activity", { not: "/sectors/rotation", gold: true, model: true }),
    i("/sectors/rotation", "Sector Rotation", "Which NSE industries are pulling ahead of the average industry, and which are falling behind", "activity", { gold: true, model: true }),   // 5 Dec 2026 (owner): Gold and Platinum only
    // task #640 (FinLit Learn, spec 8 "Menus"): the docs on each industry, opening at the hub's Industries block
    i("/learn#industries", "Sector and industry docs", "What each NSE industry does, how it earns, and what moves it, with its Sector Pulse state", "book", { added: "2026-12-10" }),
  ] },
  { id: "compare", title: "Compare & chart", line: "Companies side by side, and any figure on a chart", short: "Compare", icon: "line", items: [
    i("/compare", "Compare companies", "Two to four companies side by side, in charts", "compare"),
    i("/graphs", "Chart builder", "Combine metrics in side-by-side charts", "bars", { end: true }),
    i("/graphs/advanced", "Correlation charts", "How two measures move together, with tested trend lines", "spark"),
  ] },
  // task #499 (developer file 43, data/pages.json): every page's line is the pack's i text, word for word (the calculators lost their full stops)
  { id: "calc", title: "Valuation & SIP calculators", line: "Fair value, P/E, DCF, SIP growth, Sharpe and Sortino", short: "Calculators", icon: "gauge", items: [
    i("/eps-calculator", "P/E, EPS & PEG calculator", "Estimate earnings per share and explore P/E and PEG", "gauge"),
    i("/dcf-calculator", "DCF valuation calculator", "Estimate intrinsic value using projected future cash flows", "rupee", { gold: true }),
    i("/reverse-valuation", "Reverse valuation", "Solve for the growth, margin, exit multiple or return today’s price assumes", "gauge", { gold: true }),
    i("/sip-calculator", "SIP calculator", "Project potential wealth creation through monthly investments", "spark"),
    // task #484 (team, 1 Dec 2026: "remove this calculator from here. just add it as a calculated column in mutual fund and mutual fund screener section and also
    // in reports"): the XIRR calculator is off every menu; the page still opens at /xirr-calculator (founder: menus only). SIP XIRR is a column instead.
    // task #474: two calculators from the team's method note, free like the SIP calculator
    i("/sharpe-ratio-calculator", "Sharpe ratio calculator", "Return above the risk-free rate for each unit of volatility", "balance", { added: "2026-11-29" }),
    i("/sortino-ratio-calculator", "Sortino ratio calculator", "Return above a minimum for each unit of downside, counting only the falls", "shield", { added: "2026-11-29" }),
  ] },
  // Task #553 (header-menus.json): Markets today joins the group as its first page; the two sector pages moved to Sectors
  { id: "markets", title: "Markets & economy", line: "The index, FII and DII money, the economy", short: "Markets", icon: "activity", items: [
    i("/markets", "Markets today", "The Nifty 50, India’s indices, sector mood, FII and DII money, IPO and results this week", "activity", { end: true }),
    i("/premium/markets", "Market events & index", "Index moves and the events behind them", "activity", { gold: true }),
    i("/fii-dii", "FII & DII flows", "Institutional buying and selling, streaks and history", "bars"),
    // task #751 E1 (Chinmay Jain, 16 Dec 2026: 'Create a new page in the Markets section named "Block and Bulk Deals"'): the deals moved here from News & filings
    i("/markets/block-bulk-deals", "Block and Bulk Deals", "NSE's bulk and block deals: bought and sold, the largest this week, every trade", "table", { added: "2026-12-18" }),
    i("/macro", "India economy", "Inflation, growth, interest rates and reserves", "activity"),
    i("/learn#economy", "Economy docs", "Inflation, growth, the RBI, the rupee and the budget, each explained with its latest figure", "book", { added: "2026-12-10" }),   // task #640 (spec 8 "Menus")
    // Task #568 (the owner, 7 Dec 2026: "We want to put the global desk sources here in this market option"): the Global Desk's public Sources page
    // (docs/WORLD.md, Part 0) as the group's last row; New for 14 days. The World menu group itself still comes with Part 6 (decision D11).
    i("/world/markets", "World markets", "World indices, US futures, GIFT Nifty, the rupee, yields, crude, gold and crypto, each with its source and time", "globe", { added: "2026-12-07" }),   // task #588 (Part 7)
    i("/world/sources", "Global Desk sources", "Where FinLit's world news and market data come from, and how often each is read", "globe", { added: "2026-12-07" }),
    i("/world/gauges", "FinLit gauges", "Overnight India, the dollar, import prices, shipping lanes and Nifty volatility, worked out with their inputs", "gauge", { added: "2026-12-07" }),   // task #581 (Part 26)
  ] },
  { id: "news", title: "Results, IPO & news", line: "Who reports when, the latest results, IPO and filings", short: "News", icon: "bell", items: [
    i("/results", "Results", "Who reports when, how each industry did, every company’s results", "calendar", { end: true }),   // task #330: one page
    i("/concalls", "Concall monitor", "Earnings call investor presentations, AI summaries and upcoming result meets", "play", { added: "2026-11-21" }),   // task #278 (after the pack): joins the group whose line describes it
    i("/ipo", "IPO", "Issues open now and upcoming, and every IPO since 2020: listing, subscription, GMP and returns", "activity"),   // task #329: one page for the IPO calendar and All IPOs
    i("/news", "News & filings", "Exchange filings and headlines", "notes", { not: "/news/journal" }),   // task #535: the journal has its own item
    // task #752: News sentiments (task #470, #709) is part of News & filings now (/timeline leads there); Bulk & block deals have their own page again
    // task #535: world and market news written by the FinLit team, beside the live exchange feed
    i("/news/journal", "News Journal", "World and market news written by the FinLit team, with sources", "pencil", { added: "2026-12-05" }),   // task #553: the pen of header-menus.json
  ] },
  { id: "funds", title: "Mutual funds & ETFs", line: "Find, screen and compare funds and ETFs", short: "Mutual funds", icon: "pie", items: [
    i("/funds", "Mutual funds", "NAV, returns, fund size and risk for every scheme", "pie", { not: ["/funds/screener", "/funds/compare"] }),   // task #411 (bug 2, the same cause): the fund screener has its own item; task #751: so has the compare page
    i("/funds/screener", "Mutual fund screener", "Filter every fund by type, cost, returns, risk and portfolio", "layers"),
    // task #751 B1 (Chinmay Jain, 16 Dec 2026: 'Add "Compare funds" to the Mutual funds menu'): the compare page of task #548, at its own address
    i("/funds/compare", "Compare funds", "Put 2 to 4 schemes side by side: returns, risk, score, costs and holdings", "compare", { added: "2026-12-18" }),
    i("/etfs", "ETFs", "Exchange-traded funds: price, returns and risk", "bars"),
    // task #550: where fund money went last month and how sector fund groups have done, from AMFI's data (free)
    i("/sip-pulse", "SIP Pulse", "Where fund money went last month and how sector funds have done", "activity", { added: "2026-12-06" }),
  ] },
  { id: "learn", title: "Learn", line: "Glossary, bookmarks, research notes, the forum", short: "Learn", icon: "book", items: [
    i("/learn", "Sector and economy docs", "India's industries and economy explained, each section opening with a one-line answer", "book", { end: true, added: "2026-12-10" }),   // task #640: first in Learn (spec 8)
    i("/glossary", "Glossary", "Terms in plain words, with formulas", "book"),
    // Task #751 D1 (Chinmay Jain, 16 Dec 2026: "Remove F&O Academy from Learn"): its row (MarketPulse ideas, item 6) left the Learn group; the page, its
    // lessons and its address /learn/fno-academy stay, and search still finds it (lib/navMenu.ts UNLISTED)
    i("/glossary#your-bookmarks", "Your bookmark", "The words you bookmarked from Word of the Day, beside the glossary", "book"),   // task #315 (the team's name); task #748 moved it to the glossary
    // founder, 25 Nov 2026: the two Sector Pulse and Sector Rotation guides are off the Learn menu (and Find a page); they stay at their
    // addresses and open from the "full guide" link on Sector Pulse and Sector Rotation
    i("/blog", "Insights & blog", "Research notes and explainers", "spark"),
    i("/forum", "Discussion forums", "Information and opinion only, moderated", "users"),
  ] },
  { id: "apps", title: "Apps & add-ons", line: "FinLit in your browser and in your AI assistant", short: "Apps", icon: "spark", items: [
    i("/browser-extension", "Browser extension", "Look up terms and scores on any web page", "spark"),
    // 21 Dec 2026 (the owner): Connect AI assistants (/mcp) is for administrators only until its plan is decided, so it is off the menu
  ] },
];
const G = (id: string) => MENU.find((g) => g.id === id)!;
const titled = (id: string): NavGroup => ({ title: G(id).title, items: G(id).items });

/** Find a page (task #282): a page matches on its name, its one line, its group's heading, and these short aliases (old names and plan words). */
export const ALIASES: Record<string, string[]> = {
  "/documents": ["documents", "annual report", "presentation"],
  "/news": ["news sentiments", "company timeline", "timeline", "sentiment", "tone", "announcements", "exchange filings", "corporate announcements"],   // task #752: News sentiments merged here (its words find it)
  "/advanced-score-screener": ["advanced", "prism screener", "advanced screener"],
  "/eps-calculator": ["pe ratio", "price to earnings", "earnings per share"],   // task #660 (27 Dec 2026, M): "pe ratio" is how people type P/E
  "/query-builder": ["my baskets", "saved queries"],   // founder, 25 Nov 2026: My baskets is on the Query builder page ("baskets" is already in its line)
};
export function menuMatch(q: string, it: NavItem, g?: { title: string }): boolean {
  const s = q.trim().toLowerCase();
  if (!s) return true;
  const hay = [it.label, it.sub, g?.title ?? "", ...(ALIASES[it.to.split(/[?#]/)[0]] ?? []), it.gold ? "gold" : ""].join(" ").toLowerCase();
  return hay.includes(s);
}

/* Task #553 (developer files of 6 Dec 2026, 02-header/HEADER-SPEC.md and header-menus.json): the one header of every page has seven menus, My portfolio ·
   Research · Markets · Results & news · MF & ETF · Plans · More, each a panel of columns of groups. They are built here from the same groups as the side
   menu, so a page keeps one name, line, icon, Gold tag and New tag everywhere; only the menu's own line, width and placement come from the json. Plans
   is drawn by the header from the plan data (landing/goliveData.js): `plans: true`, no columns here. */
export type HeaderGroup = NavGroup & { /** the soft green box (Research: Sectors) */ highlight?: boolean; /** its small pill ("Moved here from Markets") */ badge?: string };
export type HeaderMenu = { id: string; label: string; /** the panel's one-liner, shown in its footer line */ line: string; /** panel width in px */ width: number;
  /** the panel's left edge from its button's (kept inside the window) */ left: number; cols: HeaderGroup[][];
  /** Markets: the panel's footer points to the sector pages' new place */ movedOut?: boolean; plans?: boolean;
  /** task #651: only More shows the drop-down arrow beside its name; the other six menus show their name alone, on every page */ arrow?: boolean };
const hg = (id: string, o: Partial<HeaderGroup> = {}): HeaderGroup => ({ ...titled(id), ...o });

/** header-menus.json's Mutual Fund Score: the score of every fund, read on Mutual funds (its json address, /funds, the page that shows it). It is a
 *  second way to a page that has its own row, so it is listed in the header menus only (the side menu would show /funds twice) and never marks itself. */
export const MF_SCORE: NavItem = i("/funds", "Mutual Fund Score", "One score for every fund: performance, risk, cost and quality, against funds like it", "quality", { model: true });
const ABOUT: NavGroup = { title: "About FinLit", items: [
  i("/about", "About FinLit", "Who we are and how we work", "users"),
  i("/why-we-exist", "Why we exist", "The problem we set out to fix", "quality"),
  i("/services", "Services", "Portfolio reviews and financial planning", "wallet"),
  i("/contact", "Contact", "Talk to the team", "notes"),
] };
const FEEDBACK: NavItem = i("/feedback", "Share feedback", "Help us build a smarter FinLit", "spark");
const QUERY: NavItem = { ...i("#raise-a-query", "Raise a Query", "Ask the team about your account, data or a page", "bubble"), action: "query" };
/** More's middle column: the add-on, the two ways to reach the team, and (on a computer) the switch to the other menu. */
const HELP_APPS: NavGroup = { title: "Help and add-ons", items: [...G("apps").items, QUERY, FEEDBACK,
  { ...i("#side-menu", "Use the side menu", "Keep every page listed at the side", "panel"), action: "side" }] };
/** Markets in two short columns, so the panel fits a small laptop: what moves the market, and the economy behind it. */
const ECONOMY = new Set(["/macro", "/learn#economy", "/world/gauges", "/world/sources"]);
const MARKET_COLS: HeaderGroup[][] = [
  [{ title: "Markets", items: G("markets").items.filter((x) => !ECONOMY.has(x.to)) }],
  [{ title: "Economy", items: [...ECONOMY].map((to) => G("markets").items.find((x) => x.to === to)!) }],
];
const withScore = (g: HeaderGroup): HeaderGroup => ({ ...g, items: g.items.flatMap((it) => (it.to === "/funds/screener" ? [it, MF_SCORE] : [it])) });

export const HEADER_MENUS: HeaderMenu[] = [
  { id: "mine", label: "My portfolio", line: G("mine").line, width: 316, left: -19, cols: [[{ items: [DASHBOARD, ...G("mine").items] }]] },
  { id: "research", label: "Research", line: "Find stocks, read one company in depth, read the sectors, compare and value.", width: 1236, left: -126,
    cols: [[hg("find")], [hg("company")], [hg("sectors"), hg("compare")], [hg("calc", { title: "Calculators" })]] },
  { id: "markets", label: "Markets", line: "The index, institutional money and the economy.", width: 600, left: -19, movedOut: true, cols: MARKET_COLS },
  { id: "news", label: "Results & news", line: G("news").line, width: 316, left: -19, cols: [[{ items: G("news").items }]] },
  { id: "funds", label: "MF & ETF", line: "Find, screen and compare mutual funds and ETFs", width: 316, left: -19, cols: [[{ items: withScore({ items: G("funds").items }).items }]] },
  { id: "plans", label: "Plans", line: "Free works today. Paid plans, and their prices, arrive at launch.", width: 822, left: -300, cols: [], plans: true },
  { id: "more", label: "More", line: "Learn, apps and add-ons, and about FinLit", width: 912, left: -540, cols: [[hg("learn")], [HELP_APPS], [ABOUT]], arrow: true },
];
/** The plans page: the Plans menu's own address (task #553: "Pricing" is called "Plans" everywhere). */
export const PLANS_PAGE: NavItem = i("/plans", "Plans", "Free, Mutual Fund + ETF, Equity Portfolio, Gold and Platinum", "crown");
/** The Plans menu's FAQs row. */
export const FAQS: NavItem = i("/faq", "FAQs", "Prices, GST, billing and switching plans", "notes");
/** Every page the header lists, once each, in menu order (Plans' rows all open /plans, and FAQs /faq). */
export const HEADER_ITEMS: NavItem[] = (() => {
  const all = HEADER_MENUS.flatMap((m) => m.cols.flat().flatMap((g) => g.items)).concat(PLANS_PAGE, FAQS);
  return all.filter((it, n) => !it.action && all.findIndex((x) => x.to === it.to) === n);   // a row that opens a form or changes a setting is not a page
})();

/** Does this address belong to the item (itself or a page under it)? `end` items match only themselves; `not` names a sibling page that has its own item. */
/** The addresses an item steps aside for (task #751: one item may now name more than one). */
const notList = (it: NavItem) => (it.not == null ? [] : Array.isArray(it.not) ? it.not : [it.not]);
export const isHere = (path: string, it: NavItem) => path === it.to || (!it.end && path.startsWith(it.to + "/") && !notList(it).some((n) => path === n || path.startsWith(n + "/")));
/** Task #553 ("Where you are"): the header menu and the row that hold this address. The first row in menu order that matches wins (a page listed twice,
 *  /funds as Mutual funds and Mutual Fund Score, is marked once); a company's report is Research's Company report; /plans is Plans' "Compare all plans",
 *  /faq its FAQs. Null for an address no menu lists (the landing page, sign-in, a guide). */
export function headerHere(path: string): { menu: string; to: string } | null {
  if (path.startsWith("/stocks/")) return { menu: "research", to: "/research" };
  if (isHere(path, PLANS_PAGE)) return { menu: "plans", to: "/plans" };
  if (isHere(path, FAQS)) return { menu: "plans", to: "/faq" };
  for (const m of HEADER_MENUS) for (const it of m.cols.flat().flatMap((g) => g.items)) if (it !== MF_SCORE && isHere(path, it)) return { menu: m.id, to: it.to };
  return null;
}

/** The ticker strip shows on the dashboard and the Markets pages only (the same values are on the dashboard); every other page gets its 34px back.
 *  Task #542, item 20 (M20, "on every market page or none"): the market pages are the menu's "Markets & economy" group (Sector Pulse, Sector Rotation,
 *  Market events & index, FII & DII flows, India economy) and Markets today (/markets, the Markets tab), which had none. On a phone the strip is hidden
 *  on every page (mobile-app.css), so there it is none. */
/*  Task #553: Markets today is the Markets group's first page and the sector pages have their own group; the strip's pages are the same as before. */
export const MARKETS_TODAY: NavItem = G("markets").items[0];
/*  Task #660 (27 Dec 2026, C9): "every market page or none". Results, the Concall monitor, IPO and Seasonality are market pages too, so they show it. */
export const TAPE_PAGES: NavItem[] = [DASHBOARD, ...G("markets").items, ...G("sectors").items, ...G("news").items.filter((x) => x.to !== "/news/journal")];
const MARKET_PATHS = ["/markets/seasonality"];   // market pages no menu lists
export const showsTape = (path: string) => TAPE_PAGES.some((it) => isHere(path, it)) || MARKET_PATHS.includes(path);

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

/** S6 (task #666): the pages that run past a phone's screen for every visitor, signed in or not, so their loading screen holds a screen's height and
 *  nothing under it is pushed off when they arrive (components/LogoLoader PageLoading). Each was measured; add one only after the phone check. */
export const isLongPage = (pathname: string) => isCompanyReport(pathname)
  || /^\/(funds\/\d+|screener|glossary(\/[^/]+)?|learn\/(sectors|economy|indices|tools)\/.+|ipo\/\d+|superinvestors\/(name\/)?[^/]+|sip-calculator)\/?$/.test(pathname);
