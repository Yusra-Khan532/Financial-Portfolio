// @vitest-environment jsdom
// Task #499 (developer file 43, "Navigation menu: side menu, top bar, hover menus, Pages search and plan avatars", 1 Dec 2026). These lock in:
// - the grouping, names, links, i texts, side-menu words and top-bar items of the pack's data/pages.json, word for word;
// - the hover timings (Part D, E, F), click pinning, Esc, the flyouts, All pages and what it remembers (Part E);
// - the menu position with its toast and Undo (Part G), the i buttons (Part H);
// - the search box's Pages tab and shortcuts (Part I); the account menu by plan, with the admin block only for admins (Part J).
// Task #553 (developer files of 6 Dec 2026): the top bar of Part F (.nv-topbar, its More fold, the header's measured search) and the plan avatars and chips
// of Part J are replaced by the one header (components/header, tested in header/header553.test.tsx); "Top bar only" now only hides the side menu, and
// the account menu is the header's (Your account · plan, the Page menu's two picture buttons, Admins only).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

let me: { user: null | { id: string; email: string; name: string | null; role: string }; planKey: string; isAdmin: boolean } = { user: null, planKey: "free", isAdmin: false };
vi.mock("../../lib/auth", async (orig) => {
  const real = await orig<typeof import("../../lib/auth")>();
  const auth = () => ({ ...me, ready: true, plan: "basic", limits: real.LIMITS.basic, seesAll: false, showcase: [], prismReportsPerDay: null, features: [], refresh: async () => undefined, signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
let unread = 0;
vi.mock("../../lib/alerts", () => ({ useAlerts: () => ({ alerts: [] }), useNotices: () => ({ unread }) }));

import pack from "../../lib/__fixtures__/nav-pages-43.json";
import { DASHBOARD, MENU } from "../../lib/nav";
import {
  ALL_PAGES_KEY, HELP, MENU_NEW, OPEN_SECTIONS_KEY, PAGES, RAIL, SEARCHABLE, SUGGESTED_PAGES, TIMING, currentPage, sectionById, findPages, isSectionOpen, nameHit, placeFlyout, sectionOf, showsNew,
} from "../../lib/navMenu";
import { prefs } from "../../lib/prefs";
import { panel } from "../../lib/pageFeedback";
import { AppShell } from "../AppShell";
import { AccountMenu, avatarLabel } from "./Account";
import { planName } from "../../lib/planNames";
import { NavToast, TipLayer, OPEN_SEARCH } from "./parts";
import { useMenuIntent } from "./useMenuIntent";

type PackPage = { order: number; id: string; name: string; link: string | null; info: string; badge: string | null };
type PackGroup = { order: number; id: string; railLabel: string; label: string; description: string; topBar: string; link: string | null; pages: PackPage[] };
const GROUPS = (pack as { groups: PackGroup[] }).groups;
const ID = (g: string) => (g === "portfolio" ? "mine" : g);   // the pack's "portfolio" is the site map's "mine" (lib/nav, task #282)
/** One name changed after the pack (1 Dec): task #480 (merged 3 Dec) renamed the Company timeline "News sentiments"; the later team decision stands. */
/** Task #544 (6 Dec 2026, after the pack: "wherever IPOs is written make it only IPO, and wherever we mention Funds mention Mutual Funds"): the pack's
 *  words with that rename applied; the pack file itself stays as the team drew it. */
const T544 = (s: string) => s.replace(/\bIPOs\b/g, "IPO").replace(/^Funds$/, "Mutual funds");
const NAME = (n: string) => T544(({ "Company timeline": "News sentiments", "Concall Monitor": "Concall monitor" } as Record<string, string>)[n] ?? n);   // task #542: sentence case
/** Task #484 (team, 1 Dec 2026, after the pack: "remove this calculator from here"): the XIRR calculator is off every menu; search still finds it. */
/** Task #751 D1 (Chinmay Jain, the change spec: "Remove F&O Academy from the Learn menu"): F&O Academy is off every menu and Learn's line no longer
 *  names F&O lessons; the page keeps its address and search still finds it. */
const OFF_MENU = new Set(["/xirr-calculator", "/learn/fno-academy", "/mcp"]);   // 21 Dec 2026 (the owner): /mcp, Connect AI assistants, is for administrators only
const LINE = (l: string) => l.replace("SIP growth, XIRR, Sharpe", "SIP growth, Sharpe").replace("Glossary, F&O lessons, bookmarks", "Glossary, bookmarks");
/** Pages added to the menus after the pack, each by its own task: task #535 (5 Dec 2026) adds the News Journal under News & filings. */
const ADDED = new Set(["/funds/compare", "/markets/block-bulk-deals", "/news/journal", "/sip-pulse", "/world/sources", "/world/gauges", "/world/markets", "/learn", "/learn#industries", "/learn#economy"]);   // task #550: SIP Pulse added after the pack; task #568: Global Desk sources; task #581: FinLit gauges; task #588: World markets; task #640: the three Learn docs rows
/** Task #553 (header-menus.json, 6 Dec 2026, after the pack): Sector Pulse and Sector Rotation moved from Markets & economy to their own Sectors group
 *  (shown in Research, and after Analyse a company in the side menu); Markets today (/markets) joined Markets & economy as its first page, with the
 *  group's new line. Compared here without those changes, which are checked on their own below. */
const SECTORS_553 = new Set(["/sectors", "/sectors/rotation"]);
const ADDED_553 = new Set(["/markets"]);
const MARKETS_LINE_553 = "The index, FII and DII money, the economy";
const PACK_RAIL = RAIL.filter((s) => s.id !== "sectors");
/** Task #709 (Chinmay Jain, 13 Dec 2026: "remove it from analyse a company section and add it to the news section in the menu"): News sentiments
 *  (/timeline, the pack's "Company timeline") moved from Analyse a company to Results, IPO & news, right after News & filings. Compared here without
 *  it on both sides, and checked on its own below. */
const MOVED_709 = new Set(["/timeline"]);

// jsdom has no PointerEvent: React reads pointerType from the native event
class PE extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? "mouse"; } }
(window as unknown as { PointerEvent: typeof PE }).PointerEvent = PE;

function Where() { return <i data-testid="where">{useLocation().pathname}</i>; }
const show = (path: string) => render(<MemoryRouter initialEntries={[path]}><Where /><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes><TipLayer /><NavToast /></MemoryRouter>);
const member = (planKey = "gold", isAdmin = false) => { me = { user: { id: "u1", email: "pj@example.com", name: "Pranjal Jain", role: isAdmin ? "admin" : "investor" }, planKey, isAdmin }; };

beforeEach(() => { me = { user: null, planKey: "free", isAdmin: false }; unread = 0; prefs.set({ navPosition: "side" }, true); });
afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear(); vi.useRealTimers(); panel.set(null); });

describe("the pack's page list (data/pages.json), word for word", () => {
  it("the same sections in the same order, with the pack's headings, one-line descriptions and side-menu words; Help is the 12th", () => {
    const sections = GROUPS.filter((g) => g.id !== "dash");
    expect(PACK_RAIL.map((s) => s.id)).toEqual(sections.map((g) => ID(g.id)));
    for (const g of sections) {
      const s = RAIL.find((x) => x.id === ID(g.id))!;
      expect([s.title, s.line, s.short], g.id).toEqual([T544(g.label), g.id === "markets" ? MARKETS_LINE_553 : T544(LINE(g.description)), T544(g.railLabel)]);
    }
    // task #553: the Sectors group sits after Analyse a company
    expect(RAIL.findIndex((s) => s.id === "sectors")).toBe(RAIL.findIndex((s) => s.id === "company") + 1);
    expect(sectionById("sectors")!.title).toBe("Sectors");
    const dash = GROUPS.find((g) => g.id === "dash")!;
    expect([DASHBOARD.label, DASHBOARD.to, DASHBOARD.sub]).toEqual([dash.label, dash.link, dash.description]);
  });
  // 5 Dec 2026 (owner: "the sector feature should only be accessed through Gold and Platinum users"): Gold marks added after the pack
  const GOLD_SINCE = new Set(["/sectors", "/sectors/rotation"]);
  // task #701: the pack's Concall monitor line still named recordings and transcripts, which task #339 (23 Nov 2026) took off the page; the menu says
  // what the page has (pages/ConcallMonitor.tsx HEAD_DESC)
  const INFO_SINCE: Record<string, string> = { "/concalls": "Earnings call investor presentations, AI summaries and upcoming result meets" };
  it("every page: its name, its link, its i text and its order; NEW and the Gold mark where the pack marks them", () => {
    for (const g0 of GROUPS.filter((x) => x.id !== "dash")) {
      const g = { ...g0, pages: g0.pages.filter((p) => !OFF_MENU.has(p.link ?? "") && !SECTORS_553.has(p.link ?? "") && !MOVED_709.has(p.link ?? "")) };   // task #484; task #553: the sector pages moved; task #709
      const s0 = RAIL.find((x) => x.id === ID(g.id))!;
      const s = { ...s0, pages: s0.pages.filter((p) => !ADDED.has(p.to) && !ADDED_553.has(p.to) && !MOVED_709.has(p.to)) };   // tasks #535 and #553: compared without the pages added after the pack; task #709: the moved page
      expect(s.pages.map((p) => p.label), g.id).toEqual(g.pages.map((p) => NAME(p.name)));
      expect(s.pages.map((p) => p.sub.replace(/’/g, "'")), g.id).toEqual(g.pages.map((p) => INFO_SINCE[p.link ?? ""] ?? p.info));   // task #553: the lines use header-menus.json's curly apostrophe
      if (g.id !== "help") expect(s.pages.map((p) => p.to), g.id).toEqual(g.pages.map((p) => p.link));
      for (const p of g.pages) {
        const m = s.pages.find((x) => x.label === NAME(p.name))!;
        expect(MENU_NEW.has(m.to), p.name).toBe(p.badge === "new");
        expect(!!m.gold, p.name).toBe(p.badge === "gold" || GOLD_SINCE.has(m.to));
      }
    }
    expect(HELP.pages.map((p) => p.action)).toEqual(["query", "feedback"]);   // "they have no link: they open the existing forms"
    // task #553: the pack's two sector pages, in the pack's order, with their Gold marks, now in Sectors; Markets today first in Markets & economy
    const packSectors = GROUPS.find((g) => g.id === "markets")!.pages.filter((p) => SECTORS_553.has(p.link ?? ""));
    expect(sectionById("sectors")!.pages.filter((p) => !ADDED.has(p.to)).map((p) => [p.label, p.to, !!p.gold])).toEqual(packSectors.map((p) => [p.name, p.link, true]));
    expect(sectionById("markets")!.pages[0].to).toBe("/markets");
    // task #709 moved News sentiments (the pack's Company timeline) under Results, IPO & news; task #752 merged it into News & filings: in no section now
    expect(PAGES.some((p) => p.to === "/timeline")).toBe(false);
    expect(findPages("news sentiments").map((p) => p.to)).toContain("/news");   // its name still finds the page it is part of (lib/nav ALIASES)
  });
  it("51 pages with an address in the menus (the Pages tab's count; task #484: the XIRR calculator is off them; task #535: the News Journal added, off again in task #660 until it has a post; task #550: SIP Pulse added; task #553: Markets today added; task #568: Global Desk sources added; task #581: FinLit gauges added; task #588: World markets added), 53 to search with the Dashboard and the XIRR calculator; the four suggested pages", () => {
    expect(PAGES).toHaveLength(52);   // task #660 (P14): no News Journal row until it has a post
    //   // 21 Dec 2026: Connect AI assistants (/mcp) off the menus, administrators only   // task #752: News sentiments merged into News & filings; task #640: the three Learn docs rows; task #751: D1 F&O Academy off the menus, B1 Compare funds and E1 Block and Bulk Deals on
    expect(PAGES.some((p) => p.to === "/learn/fno-academy")).toBe(false);
    expect(SEARCHABLE.some((p) => p.to === "/learn/fno-academy")).toBe(true);   // task #751 D1: off the menus, still found by search
    expect(PAGES.filter((p) => ADDED.has(p.to) || ADDED_553.has(p.to)).map((p) => p.label)).toEqual(["Sector and industry docs", "Markets today", "Block and Bulk Deals", "Economy docs", "World markets", "Global Desk sources", "FinLit gauges", "Compare funds", "SIP Pulse", "Sector and economy docs"]);   // task #751: Block and Bulk Deals, Compare funds
    expect(PAGES.some((p) => p.to === "/xirr-calculator")).toBe(false);
    expect(SEARCHABLE).toHaveLength(55);   // 21 Dec 2026: /mcp is not found by search either
    expect(SEARCHABLE.some((p) => p.to === "/mcp") || PAGES.some((p) => p.to === "/mcp")).toBe(false);   // task #752: News sentiments merged into News & filings;   // task #751: Compare funds and Block and Bulk Deals added (F&O Academy stays searchable)
    expect(SUGGESTED_PAGES.map((p) => p.to)).toEqual(["/mf-portfolio", "/research", "/screener", "/results"]);
    // every page of the old menu is still in it (task #499 keeps every page reachable): the recent /xirr-calculator, Sharpe and Sortino too (task #752:
    // /timeline is part of /news now, and its address leads there)
    const before = MENU.flatMap((g) => g.items.map((i) => i.to));
    for (const to of [...before, "/sharpe-ratio-calculator", "/sortino-ratio-calculator"]) expect(PAGES.some((p) => p.to === to), to).toBe(true);
    expect(SEARCHABLE.some((p) => p.to === "/xirr-calculator")).toBe(true);   // task #484: off the menus, still found by search
  });
  it("finds a page by its name, its line or its section (case-insensitive); xirr is a name hit", () => {
    expect(findPages("xirr").map((p) => p.label)).toEqual(["XIRR calculator"]);
    expect(nameHit("XIRR", findPages("xirr")[0])).toBe(true);
    expect(findPages("INFLATION").map((p) => p.label)).toEqual(["India economy", "Economy docs"]);   // its line (task #640: the economy docs too)
    expect(findPages("compare & chart").map((p) => p.label)).toEqual(["Compare companies", "Chart builder", "Correlation charts"]);   // its section
  });
  it("knows the section and page of an address: a company's report is Company report; Sector Pulse's industry pages are Sector Pulse", () => {
    // task #553: the sector pages are the Sectors group's
    expect([sectionOf("/dashboard"), sectionOf("/stocks/RELIANCE"), sectionOf("/sectors/finance"), sectionOf("/sectors/rotation"), sectionOf("/about")]).toEqual(["dash", "company", "sectors", "sectors", null]);
    expect([currentPage("/stocks/RELIANCE"), currentPage("/sectors/finance"), currentPage("/sectors/rotation"), currentPage("/research/stress-lab"), currentPage("/funds/screener")])
      .toEqual(["/research", "/sectors", "/sectors/rotation", "/research/stress-lab", "/funds/screener"]);
  });
  it("NEW shows for 14 days from the day the page was added (task #542 item 17), then drops by itself", () => {
    expect(showsNew({ to: "/my-investments" })).toBe(false);   // no day added: no tag
    expect(showsNew({ to: "/my-investments", added: "2026-11-15" }, Date.parse("2026-12-05T10:00:00+05:30"))).toBe(false);
    expect(showsNew({ to: "/etf-portfolio", added: "2026-11-29" }, Date.parse("2026-12-03"))).toBe(true);   // task #752: was /timeline, now part of /news
    expect(showsNew({ to: "/etf-portfolio", added: "2026-11-29" }, Date.parse("2026-12-13T23:59:00+05:30"))).toBe(true);
    expect(showsNew({ to: "/etf-portfolio", added: "2026-11-29" }, Date.parse("2026-12-14T00:00:00+05:30"))).toBe(false);
    expect(showsNew({ to: "/discover", added: "2026-11-20" }, Date.parse("2026-12-03"))).toBe(false);   // the pack shows no NEW there
  });
});

describe("hover intent (Part D: 110 ms, top bar 120 ms, switch at once, close after 300 ms; Part E: rest 150 ms, under 5 px, 200 ms after a scroll)", () => {
  it("opens after the pointer rests, never on a quick sweep, and switches at once once open", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useMenuIntent());
    act(() => { result.current.hoverIn("rail:find"); vi.advanceTimersByTime(TIMING.openSide - 10); });
    expect(result.current.open).toBeNull();
    act(() => { result.current.hoverOut(); result.current.hoverIn("rail:company"); vi.advanceTimersByTime(60); result.current.hoverOut(); vi.advanceTimersByTime(400); });
    expect(result.current.open).toBeNull();                       // a sweep: nothing
    act(() => { result.current.hoverIn("rail:find"); vi.advanceTimersByTime(TIMING.openSide); });
    expect(result.current.open).toBe("rail:find");
    act(() => { result.current.hoverIn("rail:company"); });
    expect(result.current.open).toBe("rail:company");             // no second wait
    act(() => { result.current.hoverIn("top:research"); });
    act(() => { result.current.closeAll(); result.current.hoverIn("top:research"); vi.advanceTimersByTime(TIMING.openTop - 5); });
    expect(result.current.open).toBeNull();
    act(() => { vi.advanceTimersByTime(5); });
    expect(result.current.open).toBe("top:research");
  });
  it("leaving closes after 300 ms so the pointer can cross the gap; coming back cancels it", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useMenuIntent());
    act(() => { result.current.hoverIn("rail:find"); vi.advanceTimersByTime(200); result.current.hoverOut(); vi.advanceTimersByTime(TIMING.close - 20); });
    expect(result.current.open).toBe("rail:find");
    act(() => { result.current.keep(); vi.advanceTimersByTime(1000); });
    expect(result.current.open).toBe("rail:find");
    act(() => { result.current.hoverOut(); vi.advanceTimersByTime(TIMING.close); });
    expect(result.current.open).toBeNull();
  });
  it("a click pins the menu (the pointer leaving does not close it); a second click closes it", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useMenuIntent());
    act(() => { result.current.click("rail:find"); result.current.hoverOut(); vi.advanceTimersByTime(2000); });
    expect([result.current.open, result.current.pinned]).toEqual(["rail:find", true]);
    act(() => { result.current.click("rail:find"); });
    expect([result.current.open, result.current.pinned]).toEqual([null, false]);
  });
  it("All pages previews a closed section only after a 150 ms rest under 5 px, never within 200 ms of a scroll", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useMenuIntent());
    act(() => { result.current.restIntent("exp:find", 10, 10); vi.advanceTimersByTime(100); result.current.restIntent("exp:find", 30, 10); vi.advanceTimersByTime(100); });
    expect(result.current.open).toBeNull();                       // it moved more than 5 px: the wait starts again
    act(() => { result.current.restIntent("exp:find", 32, 11); vi.advanceTimersByTime(60); });
    expect(result.current.open).toBe("exp:find");
    act(() => { result.current.scrolled(); });
    expect(result.current.open).toBeNull();                       // a scroll closes an open preview
    act(() => { result.current.restIntent("exp:news", 50, 50); vi.advanceTimersByTime(TIMING.restPreview + 5); });
    expect(result.current.open).toBeNull();                       // within 200 ms of the scroll: nothing
  });
  it("places a flyout 8 px right of the panel, 14 px above the item, at least 70 px from the top and 14 px from the bottom", () => {
    expect(placeFlyout({ top: 300, right: 112 }, 200, 900)).toEqual({ left: 120, top: 286 });
    expect(placeFlyout({ top: 40, right: 112 }, 200, 900).top).toBe(70);
    expect(placeFlyout({ top: 800, right: 112 }, 300, 900).top).toBe(900 - 300 - 14);
  });
});

describe("the side menu (Part D)", () => {
  it("Dashboard goes to its page; 11 more items open a labelled group of real links; the current section and page are marked", () => {
    const { container } = show("/sectors/rotation");
    const rail = screen.getByRole("navigation", { name: "Main menu" });
    const items = [...rail.querySelectorAll<HTMLElement>(".nv-ri")];
    expect(items.map((i) => i.textContent)).toEqual(["Dashboard", "Portfolio", "Find", "Company", "Sectors", "Compare", "Calculators", "Markets", "News", "Mutual funds", "Learn", "Apps", "Help"]);   // task #553: Sectors
    expect(items[0].tagName).toBe("A"); expect(items[0].getAttribute("href")).toBe("/dashboard");
    for (const b of items.slice(1)) { expect(b.getAttribute("aria-haspopup")).toBe("true"); expect(b.getAttribute("aria-expanded")).toBe("false"); expect(b.querySelector("svg")).toBeTruthy(); }
    expect(rail.querySelectorAll('[aria-current="true"]')).toHaveLength(1);
    expect(rail.querySelector('[aria-current="true"]')!.getAttribute("data-group")).toBe("sectors");
    fireEvent.click(screen.getByRole("button", { name: "Sectors" }));
    const fly = screen.getByRole("group", { name: "Sectors" });
    expect(fly.getAttribute("role")).toBe("group"); expect(fly.querySelector('[role="menu"], [role="menuitem"]')).toBeNull();   // links, not a menu
    expect([...fly.querySelectorAll("a")].map((a) => a.getAttribute("href"))).toEqual(["/sectors", "/sectors/rotation", "/learn#industries"]);   // task #640: the industry docs
    expect([...fly.querySelectorAll('[aria-current="page"]')].map((a) => a.textContent)).toEqual(["Sector Rotation"]);   // only the page you are on (task #411)
    expect(fly.textContent).toContain("Industries below trend, recovering or pulling ahead");
    expect(container.querySelector(".nv-catch")).toBeTruthy();   // pinned: a click outside closes it without clicking through
  });
  it("hovering an icon opens its flyout after 110 ms; Esc closes a pinned one and gives the focus back to its trigger", () => {
    vi.useFakeTimers();
    show("/dashboard");
    const find = screen.getByRole("button", { name: "Find stocks" });
    fireEvent.pointerEnter(find, { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(100); });
    expect(screen.queryByRole("group", { name: "Find stocks" })).toBeNull();
    act(() => { vi.advanceTimersByTime(20); });
    expect(screen.getByRole("group", { name: "Find stocks" })).toBeTruthy();
    expect(find.getAttribute("aria-expanded")).toBe("true");
    fireEvent.pointerLeave(find, { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(TIMING.close + 10); });
    expect(screen.queryByRole("group", { name: "Find stocks" })).toBeNull();
    fireEvent.click(find);
    act(() => { vi.advanceTimersByTime(2000); });
    expect(screen.getByRole("group", { name: "Find stocks" })).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("group", { name: "Find stocks" })).toBeNull();
    expect(document.activeElement).toBe(find);
  });
  it("a touch opens nothing on hover; the tap opens the flyout pinned", () => {
    vi.useFakeTimers();
    show("/dashboard");
    const b = screen.getByRole("button", { name: "Analyse a company" });
    fireEvent.pointerEnter(b, { pointerType: "touch" }); act(() => { vi.advanceTimersByTime(500); });
    expect(screen.queryByRole("group", { name: "Analyse a company" })).toBeNull();
    fireEvent.click(b);
    expect(screen.getByRole("group", { name: "Analyse a company" })).toBeTruthy();
  });
  it("every page row has an i: 'About <page>', its line as a tooltip on hover, focus or a click (which toggles); Esc hides it", () => {
    show("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: "Find stocks" }));
    const fly = screen.getByRole("group", { name: "Find stocks" });
    const is = [...fly.querySelectorAll<HTMLButtonElement>("button.nv-i")];
    expect(is.map((b) => b.getAttribute("aria-label"))).toEqual(["About Stock screener", "About Advanced stock screener", "About Query builder", "About Discover", "About Superinvestor portfolios"]);
    for (const b of is) expect(b.closest("a")).toBeNull();   // beside the link, never inside it
    fireEvent.click(is[0]);
    const tip = screen.getByRole("tooltip");
    expect(tip.textContent).toBe("Filter every listed company by size, valuation, growth and debt");
    expect(is[0].getAttribute("aria-describedby")).toBe(tip.id); expect(tip.classList.contains("is-right")).toBe(true);   // to the right of the flyout
    fireEvent.click(is[0]);
    expect(screen.queryByRole("tooltip")).toBeNull();
    fireEvent.focus(is[1]);
    expect(screen.getByRole("tooltip").textContent).toContain("with its Prism score");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("tooltip")).toBeNull();
    expect(screen.getByRole("group", { name: "Find stocks" })).toBeTruthy();   // Esc hid the tooltip first; the flyout stays
  });
  it("Portfolio carries a red dot while alerts are new, and Alerts its count ('24 new')", () => {
    unread = 24;
    show("/dashboard");
    const b = screen.getByRole("button", { name: "My portfolio & watchlists, new alerts" });
    expect(b.querySelector(".nv-dot")).toBeTruthy();
    fireEvent.click(b);
    expect(screen.getByLabelText("24 new").textContent).toBe("24");
    expect([...document.querySelectorAll(".nv-fly .nv-new")].map((e) => e.closest(".nv-item")!.querySelector(".nv-row-t")!.textContent)).toEqual([]);   // task #542 item 17: both were added on 15 Nov, so past their 14 days
  });
  it("Help's two rows open Raise a Query and Share feedback", () => {
    show("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: "Help and feedback" }));
    const fly = screen.getByRole("group", { name: "Help and feedback" });
    expect([...fly.querySelectorAll("button.nv-row")].map((b) => b.textContent)).toEqual(["Raise a Query", "Share feedback"]);
    fireEvent.click(screen.getByRole("button", { name: "Share feedback" }));
    expect(panel.get()).toBe("feedback");
  });
  it("visitors get Open All pages only; a member also gets Move the menu to the top bar", () => {
    show("/dashboard");
    expect(screen.getByRole("button", { name: "Open All pages" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Move the menu to the top bar" })).toBeNull();
    cleanup(); member();
    show("/dashboard");
    expect(screen.getByRole("button", { name: "Move the menu to the top bar" })).toBeTruthy();
  });
});

describe("All pages (Part E)", () => {
  it("opens as a 300px panel with every section; the current one is open with its page marked; a click opens or closes a section in place", () => {
    const { container } = show("/mf-portfolio");
    fireEvent.click(screen.getByRole("button", { name: "Open All pages" }));
    const all = screen.getByRole("navigation", { name: "All pages" });
    expect(screen.queryByRole("navigation", { name: "Main menu" })).toBeNull();   // it replaces the narrow menu on a wide window
    expect(container.querySelector(".nv-side.is-all")).toBeTruthy();
    expect([...all.querySelectorAll(".nv-sn")].map((e) => e.textContent)).toEqual(["Dashboard", ...RAIL.map((s) => s.title)]);
    expect([...all.querySelectorAll('.nv-sec-b[aria-expanded="true"]')].map((b) => b.textContent)).toEqual(["My portfolio & watchlists"]);
    expect([...all.querySelectorAll('a[aria-current="page"]')].map((a) => a.textContent)).toEqual(["MF portfolio"]);
    const learn = screen.getByRole("button", { name: "Learn" });
    fireEvent.click(learn);
    expect(learn.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByRole("group", { name: "Learn" }).querySelectorAll("a")).toHaveLength(5);   // task #640: Sector and economy docs first; task #751 D1: F&O Academy off   // founder, 6 Dec 2026: Insights & blog is listed with no posts too
    expect(JSON.parse(sessionStorage.getItem(OPEN_SECTIONS_KEY)!)).toEqual(["learn"]);   // for this visit only
    expect(localStorage.getItem(ALL_PAGES_KEY)).toBe("open");                              // per device
    expect(all.querySelector(".nv-find")!.textContent).toContain("Find a page");
  });
  it("moving to another page keeps it open: the new page's section opens, the old one closes unless opened by hand, sections opened by hand stay", () => {
    localStorage.setItem(ALL_PAGES_KEY, "open");
    show("/mf-portfolio");
    fireEvent.click(screen.getByRole("button", { name: "Learn" }));
    fireEvent.click(screen.getByRole("group", { name: "Learn" }).querySelector('a[href="/glossary"]')!);
    expect(screen.getByTestId("where").textContent).toBe("/glossary");
    const all = screen.getByRole("navigation", { name: "All pages" });
    expect([...all.querySelectorAll('.nv-sec-b[aria-expanded="true"]')].map((b) => b.textContent)).toEqual(["Learn"]);   // My portfolio closed
    expect([...all.querySelectorAll('a[aria-current="page"]')].map((a) => a.textContent)).toEqual(["Glossary"]);
  });
  it("a new tab starts tidy: only the current section is open; a closed section can be closed by hand on its own page", () => {
    sessionStorage.setItem(OPEN_SECTIONS_KEY, JSON.stringify(["calc"]));
    localStorage.setItem(ALL_PAGES_KEY, "open");
    show("/glossary");
    expect([...document.querySelectorAll('.nv-all .nv-sec-b[aria-expanded="true"]')].map((b) => b.textContent)).toEqual(["Valuation & SIP calculators", "Learn"]);   // this visit's choice kept
    cleanup(); sessionStorage.clear();
    show("/glossary");
    expect([...document.querySelectorAll('.nv-all .nv-sec-b[aria-expanded="true"]')].map((b) => b.textContent)).toEqual(["Learn"]);
    fireEvent.click(screen.getByRole("button", { name: "Learn" }));
    expect(document.querySelectorAll('.nv-all .nv-sec-b[aria-expanded="true"]')).toHaveLength(0);
    expect(isSectionOpen("learn", [], "learn", null)).toBe(true);
    expect(isSectionOpen("learn", [], "learn", "learn")).toBe(false);
    expect(isSectionOpen("calc", ["calc"], "learn", "learn")).toBe(true);
  });
  it("→ on a closed section opens its preview pinned, ← closes it; an open section never previews", () => {
    localStorage.setItem(ALL_PAGES_KEY, "open");
    show("/dashboard");
    const news = screen.getByRole("button", { name: "Results, IPO & news" });
    fireEvent.keyDown(news, { key: "ArrowRight" });
    expect(screen.getByRole("group", { name: "Results, IPO & news" }).closest(".nv-fly")).toBeTruthy();
    fireEvent.keyDown(news, { key: "ArrowLeft" });
    expect(document.querySelector(".nv-fly")).toBeNull();
  });
  it("Close All pages brings the narrow menu back and the focus to Open All pages; it is remembered closed", () => {
    localStorage.setItem(ALL_PAGES_KEY, "open");
    show("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: "Close All pages" }));
    expect(screen.getByRole("navigation", { name: "Main menu" })).toBeTruthy();
    expect(localStorage.getItem(ALL_PAGES_KEY)).toBe("closed");
  });
  it("Find a page opens search on the Pages tab", () => {
    localStorage.setItem(ALL_PAGES_KEY, "open");
    show("/dashboard");
    const got: string[] = [];
    const f = (e: Event) => got.push((e as CustomEvent).detail.tab);
    addEventListener(OPEN_SEARCH, f);
    fireEvent.click(screen.getByRole("button", { name: /Find a page/ }));
    removeEventListener(OPEN_SEARCH, f);
    expect(got).toEqual(["pages"]);
  });
});

describe("menu position (Part G); task #553: no top-bar row", () => {
  it("a member moves the menu to the top bar: the side menu goes, a toast says so with Undo, the choice is saved; Undo puts it back", () => {
    member();
    const { container } = show("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: "Move the menu to the top bar" }));
    expect(prefs.get().navPosition).toBe("top");
    expect(container.querySelector(".nv-panel")).toBeNull();
    expect(container.querySelector(".shell")!.classList.contains("is-top")).toBe(true);
    expect(screen.getByRole("status").textContent).toContain("Page menu: top bar only");   // task #553: the Page menu's words
    expect(container.querySelector(".nv-topbar")).toBeNull();   // task #553: the one header lists every page; no second row
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(prefs.get().navPosition).toBe("side");
    expect(container.querySelector(".nv-panel")).toBeTruthy();
  });
  // task #660 (SW-8, the 13 Dec v2 pack: "top-menu-only was agreed"): a visitor's page follows the saved position too (it always had the side menu)
  it("the saved position is read before the first paint, for a visitor and a member alike", () => {
    prefs.set({ navPosition: "top" }, true);
    const { container } = show("/dashboard");
    expect(container.querySelector(".nv-panel")).toBeNull();   // a visitor: the top bar only
    cleanup(); member();
    expect(show("/dashboard").container.querySelector(".nv-panel")).toBeNull();
    cleanup(); prefs.set({ navPosition: "side" }, true);
    expect(show("/dashboard").container.querySelector(".nv-panel")).toBeTruthy();
  });
  it("task #553: the old top bar and its measured search are gone; the one header's search shortens with its own width (container queries)", () => {
    const flh = readFileSync(join(__dirname, "..", "..", "styles", "flh.css"), "utf8");
    expect(flh).toMatch(/@container \(max-width: 270px\) \{ \.flh \.flh-long \{ display: none; \} \.flh \.flh-short \{ display: inline; \} \}/);
    expect(flh).toMatch(/@container \(max-width: 150px\) \{ \.flh \.flh-search kbd \{ display: none; \} \}/);
    for (const f of ["TopNav.tsx", "headerFit.ts"]) expect(() => readFileSync(join(__dirname, f), "utf8"), f).toThrow();
  });
});

describe("plans: the avatar and the account menu (Part J)", () => {
  it("the account button's label names the plan", () => {
    expect(avatarLabel("gold")).toBe("Your account: Gold plan");
    expect(avatarLabel("mfetf")).toBe("Your account: Mutual Fund + ETF plan");
  });
  const acct = () => { render(<MemoryRouter><AccountMenu /></MemoryRouter>); fireEvent.click(document.querySelector(".flh-pill-btn")!); return screen.getByRole("group", { name: "Your account" }); };
  it("task #553: every plan: the head reads 'Your account · <plan> plan' and the button's label names it", () => {
    for (const k of ["free", "mfetf", "equity", "combined", "gold", "platinum"] as const) {
      member(k);
      const m = acct();
      expect(m.querySelector(".flh-ahead")!.textContent, k).toBe(`Your account · ${planName(k)} plan`);
      expect(document.querySelector(".flh-pill-btn")!.getAttribute("aria-label")).toBe(avatarLabel(k));
      cleanup();
    }
  });
  it("task #553: Account and plan, Settings, the Page menu's two picture buttons (At the side, Top bar only) and Sign out", () => {
    member("gold");
    const m = acct();
    expect([...m.querySelectorAll(".flh-pos-c")].map((b) => [b.textContent, b.getAttribute("aria-pressed")])).toEqual([["At the side", "true"], ["Top bar only", "false"]]);
    expect([...m.querySelectorAll(".flh-ar")].map((b) => b.textContent)).toEqual(["Account and plan", "Settings", "Sign out"]);
    fireEvent.click(screen.getByRole("button", { name: "Top bar only" }));
    expect(prefs.get().navPosition).toBe("top");
  });
  it("View the site as… is rendered for an administrator only (never sent to a member's page), in the 'Admins only' group", () => {
    member("gold");
    acct();
    expect(document.body.innerHTML).not.toContain("View the site as");
    expect(document.body.innerHTML).not.toContain("Admins only");
    cleanup(); member("platinum", true);
    const m = acct();
    const admin = m.querySelector(".flh-admin")!;
    expect(admin.querySelector(".flh-ak")!.textContent).toBe("Admins only");
    fireEvent.click(screen.getByRole("button", { name: /^View the site as/ }));
    expect([...admin.querySelectorAll(".flh-va-l button")].map((b) => b.textContent)).toEqual(["Everything", ...(["free", "mfetf", "equity", "combined", "gold", "platinum"] as const).map((k) => planName(k))]);
    expect([...admin.querySelectorAll(".flh-ar")].map((b) => b.textContent)).toContain("Admin console");
  });
});

describe("styles (nav43.css)", () => {
  const css = readFileSync(join(__dirname, "..", "..", "styles", "nav43.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  it("the pack's new tokens in both themes, the 92px menu, the 300px All pages, the 296px flyout", () => {
    const tok = readFileSync(join(__dirname, "..", "..", "styles", "ui-tokens.css"), "utf8");   // the token file (task #310: raw colours only there)
    for (const t of ["--ui-nv-hair: #e9e1cf", "--ui-nv-gold-line: #b8892b", "--ui-nv-gold-soft: #f6ecd2", "--ui-nv-ink: #1c1a15", "--ui-nv-tip-bg: #1c1a15", "--ui-nv-new-fg: #17663a", "--ui-nv-open-bg: #e4dbc6"]) expect(tok).toContain(t);
    for (const t of ["--ui-nv-hair: #1f382d", "--ui-nv-gold-line: #d9b96c", "--ui-nv-ink: #d9b96c", "--ui-nv-tip-bg: #f3eee2", "--ui-nv-new-fg: #5fd09a", "--ui-nv-badge-plat-bg: #e9ebee"]) expect(tok).toContain(t);
    expect(css).toMatch(/\.nv-rail \{ width: 92px; \}/);
    expect(css).toMatch(/\.nv-all \{ width: 300px;/);
    expect(css).toMatch(/\.nv-fly \{ width: 296px;/);
    expect(css).toMatch(/\.shell\.nv-shell\.is-side \{ grid-template-columns: 112px minmax\(0, 1fr\); \}/);
    expect(css).toMatch(/\.shell\.nv-shell\.is-side:has\(> \.nv-side\.is-all\) \{ grid-template-columns: 320px minmax\(0, 1fr\); \}/);
  });
  it("short windows tighten the menu; reduced motion moves nothing; the focus ring is a 2px gold outline", () => {
    expect(css).toMatch(/@media \(min-width: 861px\) and \(max-height: 859px\) \{[^@]*\.nv-ri \{ min-height: 48px;[^@]*\.nv-rt \{ height: 28px; \}/);
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\) \{\s*\.nv-in, \.nv-side-in, \.nv-tip, \.nv-toast \{ animation: none; \}/);
    expect(css).toMatch(/:focus-visible \{\s*outline: 2px solid var\(--ui-nv-gold-line\); outline-offset: 2px; \}/);
  });
  it("the i: its glyph always readable (never hidden until hover, task #300), its ring stronger on a hovered row; always ringed on touch", () => {
    expect(css).not.toMatch(/\.nv-i\s*\{[^}]*opacity:\s*0/);
    expect(css).toMatch(/\.nv-i \{[^}]*color: var\(--ui-info-ink\)/);   // task #508: the clearer i colour everywhere
    expect(css).toMatch(/@media \(hover: none\) \{ \.nv-i \{ border-color: var\(--ui-info-ring\); \} \}/);
    expect(css).toMatch(/\.nv-item:hover \.nv-i[^{]*\{ border-color: var\(--ui-info-ink\);/);   // a hovered row's ring stays stronger than the resting one
  });
  it("layers: menus on the popover layer (400), toasts on 500; task #553: the old top bar, its mega menus and Upgrade are gone with it", () => {
    // task #630 (point 8): the flyout sits one step under the popover layer, so a page's (i) explanation (.pop, 400) opens above it
    expect(css).toMatch(/\.nv-fly \{ position: fixed; z-index: calc\(var\(--z-popover, 400\) - 1\);/);
    expect(css).toMatch(/\.nv-toast \{[^}]*z-index: var\(--z-toast, 500\);/);
    expect(css).not.toMatch(/\.nv-topbar|\.nv-mega|\.nv-up\b|\.nv-av-btn/);
  });
});
