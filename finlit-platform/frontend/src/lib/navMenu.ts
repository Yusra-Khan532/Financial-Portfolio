// Task #499 (developer file 43, 1 Dec 2026: "Navigation menu: side menu, top bar, hover menus, Pages search and plan avatars").
// The pure part of the new menus, built from the one site map (lib/nav.ts MENU), so the side menu, its flyouts, All pages, the top bar, its mega
// menus and the search box's Pages tab can never drift apart. No React here: tested in navMenu.test.ts against the pack's data/pages.json.
import { DASHBOARD, FAQS, HEADER_MENUS, MENU, PLANS_PAGE, isHere, isNew, menuMatch, type NavItem } from "./nav";

/** A page row in any of the new menus. `action` rows open a form instead of a page (Help: Raise a Query, Share feedback; pack: "they have no link"). */
export type MenuPage = NavItem & { gid: string };
/** A section: the pack's group (id, heading, one line, the side-menu word, the icon) and its pages. */
export type MenuSection = { id: string; title: string; line: string; short: string; pages: MenuPage[] };

/** The side menu's names: the same words as the top menu, so a page is in the same place with the same name whichever menu a reader uses. The funds are
 *  "Mutual funds & ETFs" where there is room and "MF & ETF" where there is not (the top bar, the folded menu), never plain "Funds" (task #544). */
const NAME: Record<string, string> = { mine: "My portfolio", calc: "Calculators", markets: "Markets", news: "Results & news" };
const SHORT: Record<string, string> = { funds: "MF & ETF" };
/** The rows in the order the top menu lists them (Markets: the market first, then the economy). */
const inOrder = (id: string, items: NavItem[]) => { const top = HEADER_MENUS.find((m) => m.id === id)?.cols.flat().flatMap((g) => g.items); return top ? [...items].sort((a, b) => top.indexOf(a) - top.indexOf(b)) : items; };
/** The page sections, in the top menu's order. Dashboard is its own item (no menu); the browser extension sits with help, not alone in a section. */
export const SECTIONS: MenuSection[] = MENU.filter((g) => g.id !== "apps").map((g) => ({ id: g.id, title: NAME[g.id] ?? g.title, line: g.line, short: SHORT[g.id] ?? g.short, pages: inOrder(g.id, g.items).map((it) => ({ ...it, gid: g.id })) }));
const more = HEADER_MENUS.find((m) => m.id === "more")!.cols.flat();
/** Plans, help, the add-on and the pages about FinLit: what the top menu keeps under Plans and More. */
export const HELP: MenuSection = { id: "help", title: "Plans & help", line: "Plans, questions, feedback and about FinLit", short: "Help",
  pages: [PLANS_PAGE, FAQS, ...more[1].items.filter((x) => x.action !== "side"), ...more[2].items].map((it) => ({ ...it, gid: "help" })) };
export const RAIL: MenuSection[] = [...SECTIONS, HELP];
/** The side menu's order, in four short blocks. */
export const BLOCKS: { title: string | null; ids: string[] }[] = [
  { title: null, ids: ["dash", "mine"] },
  { title: "Research", ids: ["find", "company", "sectors", "compare", "calc"] },
  { title: "Market watch", ids: ["markets", "news", "funds"] },
  { title: "Learn and help", ids: ["learn", "help"] },
];
export const sectionById = (id: string): MenuSection | undefined => RAIL.find((s) => s.id === id);

/** The pack's NEW badge (data/pages.json `badge: "new"`): All my investments, ETF portfolio, Company timeline (News sentiments since task #480). A page with the day it was added (lib/nav `added`, task #542 item 17: 14 days)
 *  drops it on that day by itself. Other pages' own launch tags stay where they were (the header menus for visitors, the phone sheet). */
export const MENU_NEW: ReadonlySet<string> = new Set(["/my-investments", "/etf-portfolio"]);   // task #752: /timeline is part of /news now
export const showsNew = (p: Pick<NavItem, "to" | "added">, now: number = Date.now()) => MENU_NEW.has(p.to) && isNew(p, now);   // task #542 item 17: 14 days from the day added

/** Every page with an address, in menu order: the 46 pages of the ten sections (the Pages tab with nothing typed, "46 pages" today). */
export const PAGES: MenuPage[] = [...SECTIONS, HELP].flatMap((s) => s.pages).filter((p) => !p.to.startsWith("#"));
/** Task #484 (team, 1 Dec 2026, red box on the XIRR calculator in the side menu: "remove this calculator from here"): pages that are off every menu
 *  (side menu, flyouts, All pages, top bar) but still open by their address, so typing their name in search still finds them (founder: menus only). */
export const UNLISTED: MenuPage[] = [
  { to: "/xirr-calculator", label: "XIRR calculator", sub: "The yearly return on SIPs, lump sums and withdrawals made on different dates", icon: "percent", gid: "calc" },
  // task #751 D1: F&O Academy is off the Learn menu and the Learn hub; the page still opens at its address, so typing its name still finds it
  { to: "/learn/fno-academy", label: "F&O Academy", sub: "Futures and options in short lessons, with quizzes, payoff diagrams and a costs calculator", icon: "book", gid: "learn" },
];
/** What a typed search looks through: the Dashboard too (the pack's ALL list), and the unlisted pages; Help has no address and is not a page. */
export const SEARCHABLE: MenuPage[] = [{ ...DASHBOARD, gid: "dash" }, ...PAGES, ...UNLISTED];
/** The All tab's PAGES section with nothing typed (the pack: MF portfolio, Research, Screener, Results). */
export const SUGGESTED_PAGES: MenuPage[] = ["/mf-portfolio", "/research", "/screener", "/results"].map((to) => PAGES.find((p) => p.to === to)!);
/** A section's heading by id ("Dashboard" for the Dashboard). */
export const sectionTitle = (gid: string) => (gid === "dash" ? DASHBOARD.label : sectionById(gid)?.title ?? "");

/** Pages matching a search (the pack: case-insensitive, against the page name, its description and its section name; plus the site map's short aliases). */
export function findPages(q: string, list: MenuPage[] = SEARCHABLE): MenuPage[] {
  const s = q.trim();
  if (!s) return list;
  return list.filter((p) => menuMatch(s, p, { title: sectionTitle(p.gid) }));
}
/** A page whose own name holds the query ("xirr" → XIRR calculator): such a page goes before stocks in the All tab, so Enter opens it. */
export const nameHit = (q: string, p: MenuPage) => !!q.trim() && p.label.toLowerCase().includes(q.trim().toLowerCase());

/** The section the address belongs to ("dash" for the dashboard; a company's report is Analyse a company), or null. */
/** Task #624 (the Mutual funds QA audit, MF-24): pages that belong to a section without a row of their own, so the section is marked while one is
 *  open (the phone's bottom menu counts the same pages under Mutual funds, lib/mobileNav.ts `also`). */
export const SECTION_ALSO: Record<string, string> = { "/fund-score-screener": "funds", "/methodology/mf-score": "funds" };
export function sectionOf(path: string): string | null {
  if (isHere(path, DASHBOARD)) return "dash";
  if (path.startsWith("/stocks/")) return "company";
  for (const s of RAIL) if (s.pages.some((p) => isHere(path, p))) return s.id;
  for (const [to, id] of Object.entries(SECTION_ALSO)) if (path === to || path.startsWith(to + "/")) return id;
  return null;
}
/** The page row that is the current page (a company's report is "Company report"), or null. */
export function currentPage(path: string): string | null {
  if (path.startsWith("/stocks/")) return "/research";
  for (const p of PAGES) if (isHere(path, p)) return p.to;
  return isHere(path, DASHBOARD) ? DASHBOARD.to : null;
}

/** Task #710 send-back of 17 Dec 2026, point 6 (team's answer A): the "Results, IPO & news" group's rail entry names the page you are on: "Results" on
 *  /results, "IPO" on /ipo, its usual "News" on /news and everywhere else. Same icon, same place, nothing added; every other group keeps its short name. */
export const RAIL_PAGE_NAME: Record<string, Record<string, string>> = { news: { "/results": "Results", "/ipo": "IPO" } };
export const railLabel = (s: { id: string; short: string }, page: string | null): string => (page && RAIL_PAGE_NAME[s.id]?.[page]) || s.short;

/** Hover timings (pack Part D, E and F; reference/hover-intent.js). Task #553 (HEADER-SPEC "Menus"): the header's menus ("top:" ids) open after 90 ms,
 *  close 160 ms after the pointer leaves the button and the panel, and ignore a click within 450 ms of a hover-open; the side menu keeps its own. */
export const TIMING = { openSide: 110, openTop: 90, closeTop: 160, clickGuard: 450, restPreview: 150, restSlop: 5, scrollQuiet: 200, close: 300, tipHide: 160 } as const;

/** Where a flyout goes: 8px right of the panel, its top 14px above the item's top, kept 70px from the window's top and 14px from its bottom (pack Part D). */
export function placeFlyout(item: { top: number; right: number }, height: number, viewportH: number, o: { gap?: number; top?: number; bottom?: number } = {}) {
  const gap = o.gap ?? 0, top = o.top ?? 65, bottom = o.bottom ?? 12;
  return { left: item.right + gap, top: Math.max(top, Math.min(item.top - 10, viewportH - height - bottom)) };
}

/** All pages (pack Part E, "Remembering", decision N4 option A): the sections a member opened stay open for this visit (sessionStorage); the panel open
 *  or closed is remembered per device (localStorage), and only on windows 1280px and wider (below that it floats and closes after each page). */
export const OPEN_SECTIONS_KEY = "fl.nav.openSections";
export const ALL_PAGES_KEY = "fl.nav.allPages";
export const WIDE_Q = "(min-width: 1280px)";
const sectionIds = new Set(RAIL.map((s) => s.id));
export function readOpenSections(): string[] {
  try { const v = JSON.parse(sessionStorage.getItem(OPEN_SECTIONS_KEY) || "[]"); return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string" && sectionIds.has(x)) : []; } catch { return []; }
}
export function writeOpenSections(ids: string[]) { try { sessionStorage.setItem(OPEN_SECTIONS_KEY, JSON.stringify(ids)); } catch { /* private mode */ } }
/** Nothing chosen yet: open where there is room for it beside the page (1440px and wider), folded to icons below that. */
export function readAllPages(): boolean { try { const v = localStorage.getItem(ALL_PAGES_KEY); return v ? v === "open" : typeof innerWidth === "number" && innerWidth >= 1440; } catch { return false; } }
export function writeAllPages(open: boolean) { try { localStorage.setItem(ALL_PAGES_KEY, open ? "open" : "closed"); } catch { /* private mode */ } }

/** Which sections show open in All pages: the ones opened by hand this visit, and the current page's own (unless closed by hand on this page). The section
 *  the member was in before closes on its own, "only if it was open just because they were there" (pack Part E). */
export const isSectionOpen = (id: string, userOpen: readonly string[], current: string | null, closedHere: string | null) => userOpen.includes(id) || (id === current && closedHere !== id);
