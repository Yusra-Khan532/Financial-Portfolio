// What the page header (components/PageHeader.tsx) needs from the site map: a quick link is only ever an address the site really has,
// and it takes its name from lib/nav.ts, so a renamed page is renamed everywhere. Pages that are not in the menus are listed once in EXTRA.
import { HEADER_ITEMS, type NavItem } from "./nav";

/** Short names for the buttons ("Advanced screener", not "Advanced stock screener"). Anything not listed uses its menu name. */
const SHORT: Record<string, string> = {
  "/screener": "Stock screener", "/advanced-score-screener": "Advanced screener", "/query-builder": "Query builder",
  "/fund-score-screener": "Mutual Fund Score screener", "/research": "Company report", "/compare": "Compare", "/prism": "FinLit Prism", "/outlook": "Forecasting",
  "/premium/report": "Premium reports", "/eps-calculator": "P/E, EPS & PEG calculator", "/dcf-calculator": "DCF calculator", "/sip-calculator": "SIP calculator", "/xirr-calculator": "XIRR calculator",
  "/graphs": "Chart builder", "/graphs/advanced": "Correlation charts", "/fii-dii": "FII & DII", "/macro": "India economy",
  "/results": "Results", "/results/quarter": "Results", "/ipo": "IPO", "/news": "News & filings", "/news/journal": "News Journal",
  "/funds/screener": "Mutual fund screener", "/funds/compare": "Mutual fund compare", "/funds": "Mutual funds", "/etfs": "ETFs", "/holdings": "Equity portfolio", "/mf-portfolio": "MF portfolio", "/etf-portfolio": "ETF portfolio", "/watchlist": "Watchlists",
};
/** Pages that exist but are not in the menus. */
const EXTRA: Record<string, string> = {
  "/fund-score-screener": "Mutual Fund Score screener", "/funds/compare": "Mutual fund compare", "/funds/insights": "Mutual fund industry trends", "/etfs/compare": "Compare ETFs",
  "/etfs/compare-index-funds": "ETF vs index fund", "/plans": "Plans", "/faq": "FAQs", "/methodology/mf-score": "What the score means",
  "/premium": "Gold dashboards", "/account": "Account", "/portfolio": "Portfolio report", "/leadership-label": "Leadership label",
  "/world/sectors": "Sector heat",   // task #642: Global Desk Part 17 (its name for the page header and FinLit AI)
  "/world/alerts": "Global Desk alerts", "/world/digest": "Exposure digest",   // task #648: Global Desk Part 19 (members; behind world_desk and world_alerts)
  "/research/data": "Data stories",   // task #921: linked from Company report (no page led to it)
};

/** Task #751 (B1): pages whose menu words differ from their own name. The Mutual funds menu says "Compare funds" (the change spec's words);
 *  the page keeps the name task #544 gave it, so feedback, the page header and FinLit AI still call it "Mutual fund compare". */
const OWN_NAME: Record<string, string> = { "/funds/compare": "Mutual fund compare" };

// Task #553: every page the header lists (lib/nav HEADER_ITEMS), the Plans page and FAQs among them.
const ALL: NavItem[] = HEADER_ITEMS;
const base = (to: string) => to.split(/[?#]/)[0].replace(/(.)\/+$/, "$1");

export type PhLink = string | { to: string; label?: string; primary?: boolean; /** task #351: a Gold feature: gold border and tint with a crown */ gold?: boolean };
export type ResolvedLink = { to: string; label: string; primary: boolean; gold?: boolean };

/** The button for an address, or null when the site has no such page (it is then left out, never shown broken). */
export function resolveLink(l: PhLink): ResolvedLink | null {
  const o = typeof l === "string" ? { to: l } : l;
  const b = base(o.to);
  const it = ALL.find((x) => x.to === b);
  const label = ("label" in o && o.label) || SHORT[b] || it?.label || EXTRA[b];
  const dyn = /^\/(stocks|funds|etfs|outlook|prism)\/[^/]+$/.test(b);   // a company / fund page: needs a label from the caller
  if (!label || (!it && !(b in EXTRA) && !(dyn && ("label" in o && o.label)))) return null;
  return { to: o.to, label, primary: !!(typeof l !== "string" && l.primary), ...(typeof l !== "string" && l.gold ? { gold: true } : {}) };
}
export const resolveLinks = (ls: PhLink[] = [], max = 4): ResolvedLink[] => ls.map(resolveLink).filter((x): x is ResolvedLink => !!x).slice(0, max);

/** A stat tile is shown only for a real value: not missing, not empty, not NaN, not a placeholder dash. */
export function realValue(v: unknown): boolean {
  if (v === null || v === undefined) return false;
  if (typeof v === "number") return Number.isFinite(v);
  if (typeof v === "string") { const t = v.trim(); return t !== "" && !/^[-–—?]+$/.test(t) && !/^(nan|null|undefined|n\/a)$/i.test(t); }
  return true;
}

/** What a page is called when a member writes about it: its menu name, a name from the short list, or a name for a company / fund page. "" when the site does not know the address. */
export function pageNameFor(pathname: string): string {
  const b = base(pathname) || "/";
  if (b === "/") return "Home";
  if (b in OWN_NAME) return OWN_NAME[b];
  const exact = ALL.find((x) => x.to === b);
  if (exact) return exact.label;
  if (b in EXTRA) return EXTRA[b];
  const dyn: [RegExp, string][] = [[/^\/stocks\/[^/]+$/, "Company report"], [/^\/prism\/[^/]+$/, "Prism report"], [/^\/outlook\/[^/]+$/, "Outlook"], [/^\/funds\/[^/]+$/, "Mutual fund page"],
    [/^\/etfs\/[^/]+$/, "ETF page"], [/^\/premium\/report\/[^/]+$/, "Premium report"], [/^\/sectors\/[^/]+$/, "Sector page"], [/^\/blog\/[^/]+$/, "Blog article"], [/^\/forum(\/.*)?$/, "Discussion forums"],
    [/^\/graphs\/advanced\/[^/]+$/, "Correlation charts"], [/^\/account(\/.*)?$/, "Account"], [/^\/legal\/[^/]+$/, "Legal"]];
  for (const [re, name] of dyn) if (re.test(b)) return name;
  const parent = ALL.filter((x) => b.startsWith(x.to + "/")).sort((a, c) => c.to.length - a.to.length)[0];
  return parent ? parent.label : "";
}
