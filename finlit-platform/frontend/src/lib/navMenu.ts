// Task #499 (developer file 43, 1 Dec 2026: "Navigation menu: side menu, top bar, hover menus, Pages search and plan avatars").
// The pure part of the new menus, built from the one site map (lib/nav.ts MENU), so the side menu, its flyouts, All pages, the top bar, its mega
// menus and the search box's Pages tab can never drift apart. No React here: tested in navMenu.test.ts against the pack's data/pages.json.
import { DASHBOARD, MENU, isHere, isNew, menuMatch, type NavItem } from "./nav";

/** A page row in any of the new menus. `action` rows open a form instead of a page (Help: Raise a Query, Share feedback; pack: "they have no link"). */
export type MenuPage = NavItem & { gid: string; action?: "query" | "feedback" };
/** A section: the pack's group (id, heading, one line, the side-menu word, the icon) and its pages. */
export type MenuSection = { id: string; title: string; line: string; short: string; pages: MenuPage[] };

/** The 24px stroke icons of the pack (data/pages.json `icon`), by section id. */
export const SECTION_ICON: Record<string, string> = {
  dash: "M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z",
  mine: "M4 7h16v12H4z M9 7V5h6v2 M4 12h16",
  find: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14z M20 20l-4-4",
  company: "M5 20V10 M12 20V4 M19 20v-7 M3 20h18",
  compare: "M4 17l5-5 4 3 7-8 M14 7h6v6",
  calc: "M6 3h12v18H6z M9 7h6 M9 12h.01 M12 12h.01 M15 12h.01 M9 16h.01 M12 16h.01 M15 16h.01",
  markets: "M3 12h4l3-7 4 14 3-7h4",
  sectors: "M4 19V9 M9 19V5 M14 19v-7 M19 19v-4 M3 19h18",   // task #553: the Sectors group (Sector Pulse, Sector Rotation)
  news: "M4 6h16v14H4z M4 10h16 M8 3v4 M16 3v4",
  funds: "M12 3v9h9 M20.5 14A9 9 0 1 1 10 3.5",
  learn: "M4 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4z M20 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z",
  apps: "M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M16.5 13v7 M13 16.5h7",
  help: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5V14 M12 17.5h.01",
};
/** The other icons the menus use (the pack's paths). */
export const UI_ICON = {
  openAll: "M3.5 4.5h17v15h-17z M9 4.5v15 M13 10l2 2-2 2",
  closeAll: "M3.5 4.5h17v15h-17z M9 4.5v15 M15 10l-2 2 2 2",
  toTop: "M3.5 4.5h17v15h-17z M3.5 9.5h17",
  toSide: "M3.5 4.5h17v15h-17z M9 4.5v15",
  crown: "M4 8.5l4 3.5 4-6.5 4 6.5 4-3.5-1.8 10H5.8z",
  book: "M12 6.5C10 5 7 4.5 4 5v13c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5V5c-3-.5-6 0-8 1.5z M12 6.5v13",
  search: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14z M20 20l-4-4",
  chevron: "M9 6l6 6-6 6",
  chevronDown: "M6 9l6 6 6-6",
  tick: "M5 12.5l4.5 4.5L19 7.5",
  layers: "M12 3l9 5-9 5-9-5z M3 13l9 5 9-5",
  query: "M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-4.9A8 8 0 1 1 21 12z M9.6 9.8a2.4 2.4 0 1 1 3.4 2.2c-.6.3-1 .8-1 1.4 M12 16.4h.01",
  feedback: "M4 5h16v11H9l-5 4z M8 9.5h8 M8 12.5h5",
  signOut: "M14 4h5v16h-5 M10 16l-4-4 4-4 M6 12h10",
  user: "M12 4a4 4 0 1 0 0 8a4 4 0 1 0 0-8z M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6",
  palette: "M12 3a9 9 0 1 0 0 18c1.1 0 1.8-.9 1.5-1.9-.4-1.2.4-2.1 1.6-2.1H18a3 3 0 0 0 3-3 9 9 0 0 0-9-9z M7.5 11h.01 M10 7.5h.01 M14 7.5h.01",
  flask: "M9 3h6 M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3",
  lock: "M6 11h12v9H6z M8.5 11V8a3.5 3.5 0 0 1 7 0v3",
} as const;

/** Help (the pack's 12th section): its two rows open the existing forms (components/PageFeedback). */
export const HELP: MenuSection = { id: "help", title: "Help and feedback", line: "Ask us anything, or tell us what to fix", short: "Help", pages: [
  { to: "#raise-a-query", label: "Raise a Query", sub: "Ask the team about your account, data or a page", icon: "bubble", gid: "help", action: "query" },
  { to: "#share-feedback", label: "Share feedback", sub: "Help us build a smarter FinLit", icon: "pencil", gid: "help", action: "feedback" },
] };

/** The page sections in the pack's order (data/pages.json groups 2 to 11; task #553 added Sectors after Analyse a company), then Help. Dashboard is its own item (no menu). */
export const SECTIONS: MenuSection[] = MENU.map((g) => ({ id: g.id, title: g.title, line: g.line, short: g.short, pages: g.items.map((it) => ({ ...it, gid: g.id })) }));
export const RAIL: MenuSection[] = [...SECTIONS, HELP];
export const sectionById = (id: string): MenuSection | undefined => RAIL.find((s) => s.id === id);

/** The pack's NEW badge (data/pages.json `badge: "new"`): All my investments, ETF portfolio, Company timeline (News sentiments since task #480). A page with the day it was added (lib/nav `added`, task #542 item 17: 14 days)
 *  drops it on that day by itself. Other pages' own launch tags stay where they were (the header menus for visitors, the phone sheet). */
export const MENU_NEW: ReadonlySet<string> = new Set(["/my-investments", "/etf-portfolio"]);   // task #752: /timeline is part of /news now
export const showsNew = (p: Pick<NavItem, "to" | "added">, now: number = Date.now()) => MENU_NEW.has(p.to) && isNew(p, now);   // task #542 item 17: 14 days from the day added

/** Every page with an address, in menu order: the 46 pages of the ten sections (the Pages tab with nothing typed, "46 pages" today). */
export const PAGES: MenuPage[] = SECTIONS.flatMap((s) => s.pages);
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
  for (const s of SECTIONS) if (s.pages.some((p) => isHere(path, p))) return s.id;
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
  const gap = o.gap ?? 8, top = o.top ?? 70, bottom = o.bottom ?? 14;
  return { left: item.right + gap, top: Math.max(top, Math.min(item.top - 14, viewportH - height - bottom)) };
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
export function readAllPages(): boolean { try { return localStorage.getItem(ALL_PAGES_KEY) === "open"; } catch { return false; } }
export function writeAllPages(open: boolean) { try { localStorage.setItem(ALL_PAGES_KEY, open ? "open" : "closed"); } catch { /* private mode */ } }

/** Which sections show open in All pages: the ones opened by hand this visit, and the current page's own (unless closed by hand on this page). The section
 *  the member was in before closes on its own, "only if it was open just because they were there" (pack Part E). */
export const isSectionOpen = (id: string, userOpen: readonly string[], current: string | null, closedHere: string | null) => userOpen.includes(id) || (id === current && closedHere !== id);
