// @vitest-environment jsdom
// Task #499 (developer file 43, "Navigation menu: side menu, top bar, hover menus, Pages search and plan avatars", 1 Dec 2026). These lock in:
// - the grouping, names, links, i texts, side-menu words and top-bar items of the pack's data/pages.json, word for word;
// - the hover timings (Part D, E, F), click pinning, Esc, the flyouts, All pages and what it remembers (Part E);
// - the top bar and its More fold (Part F), the menu position with its toast and Undo (Part G), the i buttons (Part H);
// - the search box's Pages tab and shortcuts (Part I); the six plan avatars and the account menu by plan, with the admin block only for admins (Part J).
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
  ALL_PAGES_KEY, HELP, MENU_NEW, OPEN_SECTIONS_KEY, PAGES, RAIL, SEARCHABLE, SUGGESTED_PAGES, TIMING, TOP_BAR, TOP_MORE, currentPage, findPages, isSectionOpen, nameHit, placeFlyout, sectionOf, showsNew,
} from "../../lib/navMenu";
import { prefs } from "../../lib/prefs";
import { panel } from "../../lib/pageFeedback";
import { AppShell } from "../AppShell";
import { TopNav } from "./TopNav";
import { AccountMenu, CHIP, PlanAvatar, avatarLabel } from "./Account";
import { NavToast, TipLayer, OPEN_SEARCH } from "./parts";
import { useMenuIntent } from "./useMenuIntent";
import { centreWidth, searchWords, showsChip } from "./headerFit";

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
const OFF_MENU = new Set(["/xirr-calculator"]);
const LINE = (l: string) => l.replace("SIP growth, XIRR, Sharpe", "SIP growth, Sharpe");
/** Pages added to the menus after the pack, each by its own task: task #535 (5 Dec 2026) adds the News Journal under News & filings. */
const ADDED = new Set(["/news/journal"]);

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
    expect(RAIL.map((s) => s.id)).toEqual(sections.map((g) => ID(g.id)));
    for (const g of sections) {
      const s = RAIL.find((x) => x.id === ID(g.id))!;
      expect([s.title, s.line, s.short], g.id).toEqual([T544(g.label), T544(LINE(g.description)), T544(g.railLabel)]);
    }
    const dash = GROUPS.find((g) => g.id === "dash")!;
    expect([DASHBOARD.label, DASHBOARD.to, DASHBOARD.sub]).toEqual([dash.label, dash.link, dash.description]);
  });
  // 5 Dec 2026 (owner: "the sector feature should only be accessed through Gold and Platinum users"): Gold marks added after the pack
  const GOLD_SINCE = new Set(["/sectors", "/sectors/rotation"]);
  it("every page: its name, its link, its i text and its order; NEW and the Gold mark where the pack marks them", () => {
    for (const g0 of GROUPS.filter((x) => x.id !== "dash")) {
      const g = { ...g0, pages: g0.pages.filter((p) => !OFF_MENU.has(p.link ?? "")) };   // task #484
      const s0 = RAIL.find((x) => x.id === ID(g.id))!;
      const s = { ...s0, pages: s0.pages.filter((p) => !ADDED.has(p.to)) };   // task #535: compared without the pages added after the pack
      expect(s.pages.map((p) => p.label), g.id).toEqual(g.pages.map((p) => NAME(p.name)));
      expect(s.pages.map((p) => p.sub), g.id).toEqual(g.pages.map((p) => p.info));
      if (g.id !== "help") expect(s.pages.map((p) => p.to), g.id).toEqual(g.pages.map((p) => p.link));
      for (const p of g.pages) {
        const m = s.pages.find((x) => x.label === NAME(p.name))!;
        expect(MENU_NEW.has(m.to), p.name).toBe(p.badge === "new");
        expect(!!m.gold, p.name).toBe(p.badge === "gold" || GOLD_SINCE.has(m.to));
      }
    }
    expect(HELP.pages.map((p) => p.action)).toEqual(["query", "feedback"]);   // "they have no link: they open the existing forms"
  });
  it("46 pages with an address in the menus (the Pages tab's count; task #484: the XIRR calculator is off them; task #535: the News Journal added), 48 to search with the Dashboard and the XIRR calculator; the four suggested pages", () => {
    expect(PAGES).toHaveLength(46);
    expect(PAGES.filter((p) => ADDED.has(p.to)).map((p) => p.label)).toEqual(["News Journal"]);
    expect(PAGES.some((p) => p.to === "/xirr-calculator")).toBe(false);
    expect(SEARCHABLE).toHaveLength(48);
    expect(SUGGESTED_PAGES.map((p) => p.to)).toEqual(["/mf-portfolio", "/research", "/screener", "/results"]);
    // every page of the old menu is still in it (task #499 keeps every page reachable): the recent /xirr-calculator, Sharpe, Sortino and /timeline too
    const before = MENU.flatMap((g) => g.items.map((i) => i.to));
    for (const to of [...before, "/sharpe-ratio-calculator", "/sortino-ratio-calculator", "/timeline"]) expect(PAGES.some((p) => p.to === to), to).toBe(true);
    expect(SEARCHABLE.some((p) => p.to === "/xirr-calculator")).toBe(true);   // task #484: off the menus, still found by search
  });
  it("the top bar's seven items and their columns; More holds Funds, Learn and Apps & add-ons; Help is not in it", () => {
    const top = (pack as { topBar: { label: string; columns: string[] }[] }).topBar;
    expect(TOP_BAR.map((t) => t.label)).toEqual(top.map((t) => T544(t.label)));
    for (const [i, t] of TOP_BAR.entries()) expect(t.cols.map((c) => RAIL.find((s) => s.id === c)!.title)).toEqual(top[i].columns.map(T544));
    expect(TOP_MORE.cols.map((c) => RAIL.find((s) => s.id === c)!.title)).toEqual(["Mutual funds & ETFs", "Learn", "Apps & add-ons"]);
    expect(TOP_BAR.flatMap((t) => t.cols)).not.toContain("help");
  });
  it("finds a page by its name, its line or its section (case-insensitive); xirr is a name hit", () => {
    expect(findPages("xirr").map((p) => p.label)).toEqual(["XIRR calculator"]);
    expect(nameHit("XIRR", findPages("xirr")[0])).toBe(true);
    expect(findPages("INFLATION").map((p) => p.label)).toEqual(["India economy"]);   // its line
    expect(findPages("compare & chart").map((p) => p.label)).toEqual(["Compare companies", "Chart builder", "Correlation charts"]);   // its section
  });
  it("knows the section and page of an address: a company's report is Company report; Sector Pulse's industry pages are Sector Pulse", () => {
    expect([sectionOf("/dashboard"), sectionOf("/stocks/RELIANCE"), sectionOf("/sectors/finance"), sectionOf("/sectors/rotation"), sectionOf("/about")]).toEqual(["dash", "company", "markets", "markets", null]);
    expect([currentPage("/stocks/RELIANCE"), currentPage("/sectors/finance"), currentPage("/sectors/rotation"), currentPage("/research/stress-lab"), currentPage("/funds/screener")])
      .toEqual(["/research", "/sectors", "/sectors/rotation", "/research/stress-lab", "/funds/screener"]);
  });
  it("NEW shows for 14 days from the day the page was added (task #542 item 17), then drops by itself", () => {
    expect(showsNew({ to: "/my-investments" })).toBe(false);   // no day added: no tag
    expect(showsNew({ to: "/my-investments", added: "2026-11-15" }, Date.parse("2026-12-05T10:00:00+05:30"))).toBe(false);
    expect(showsNew({ to: "/timeline", added: "2026-11-29" }, Date.parse("2026-12-03"))).toBe(true);
    expect(showsNew({ to: "/timeline", added: "2026-11-29" }, Date.parse("2026-12-13T23:59:00+05:30"))).toBe(true);
    expect(showsNew({ to: "/timeline", added: "2026-11-29" }, Date.parse("2026-12-14T00:00:00+05:30"))).toBe(false);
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
    expect(items.map((i) => i.textContent)).toEqual(["Dashboard", "Portfolio", "Find", "Company", "Compare", "Calculators", "Markets", "News", "Mutual funds", "Learn", "Apps", "Help"]);
    expect(items[0].tagName).toBe("A"); expect(items[0].getAttribute("href")).toBe("/dashboard");
    for (const b of items.slice(1)) { expect(b.getAttribute("aria-haspopup")).toBe("true"); expect(b.getAttribute("aria-expanded")).toBe("false"); expect(b.querySelector("svg")).toBeTruthy(); }
    expect(rail.querySelectorAll('[aria-current="true"]')).toHaveLength(1);
    expect(rail.querySelector('[aria-current="true"]')!.getAttribute("data-group")).toBe("markets");
    fireEvent.click(screen.getByRole("button", { name: "Markets & economy" }));
    const fly = screen.getByRole("group", { name: "Markets & economy" });
    expect(fly.getAttribute("role")).toBe("group"); expect(fly.querySelector('[role="menu"], [role="menuitem"]')).toBeNull();   // links, not a menu
    expect([...fly.querySelectorAll("a")].map((a) => a.getAttribute("href"))).toEqual(["/sectors", "/sectors/rotation", "/premium/markets", "/fii-dii", "/macro"]);
    expect([...fly.querySelectorAll('[aria-current="page"]')].map((a) => a.textContent)).toEqual(["Sector Rotation"]);   // only the page you are on (task #411)
    expect(fly.textContent).toContain("Sectors, FII and DII money, the economy, commodities");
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
    expect(screen.getByRole("group", { name: "Learn" }).querySelectorAll("a")).toHaveLength(4);   // task #542 item 4: the Blog link waits for the first post (no posts in this test)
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

describe("menu position (Part G) and the top bar (Part F)", () => {
  it("a member moves the menu to the top bar: the side menu goes, a toast says so with Undo, the choice is saved; Undo puts it back", () => {
    member();
    const { container } = show("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: "Move the menu to the top bar" }));
    expect(prefs.get().navPosition).toBe("top");
    expect(container.querySelector(".nv-panel")).toBeNull();
    expect(container.querySelector(".shell")!.classList.contains("is-top")).toBe(true);
    expect(screen.getByRole("status").textContent).toContain("Menu moved to the top bar");
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(prefs.get().navPosition).toBe("side");
    expect(container.querySelector(".nv-panel")).toBeTruthy();
  });
  it("the saved position is read before the first paint and a visitor always has the side menu", () => {
    prefs.set({ navPosition: "top" }, true);
    const { container } = show("/dashboard");
    expect(container.querySelector(".nv-panel")).toBeTruthy();   // a visitor: the side menu
    cleanup(); member();
    expect(show("/dashboard").container.querySelector(".nv-panel")).toBeNull();
  });
  it("the top bar: seven items, the current section with aria-current, Research a four-column menu; folded, More takes Funds and Learn & apps", () => {
    const r = render(<MemoryRouter initialEntries={["/sip-calculator"]}><TopNav fold={false} unread={0} /></MemoryRouter>);   // task #484: was /xirr-calculator, now off the menus
    const bar = screen.getByRole("navigation", { name: "Main menu" });
    expect([...bar.querySelectorAll(".nv-top")].map((b) => b.textContent)).toEqual(["Dashboard", "My portfolio", "Research", "Markets", "Results & news", "Mutual funds", "Learn & apps"]);
    expect(bar.querySelector("[aria-current]")!.textContent).toBe("Research");
    fireEvent.click(screen.getByRole("button", { name: "Research" }));
    const mega = screen.getByRole("group", { name: "Research" });
    expect(mega.querySelectorAll(".nv-col")).toHaveLength(4);
    expect(mega.querySelector('a[aria-current="page"]')!.textContent).toBe("SIP calculator");
    expect(mega.querySelector('a[href="/xirr-calculator"]')).toBeNull();   // task #484
    expect(screen.getByRole("button", { name: "Move the menu to the side" })).toBeTruthy();
    r.unmount();
    render(<MemoryRouter initialEntries={["/glossary"]}><TopNav fold unread={0} /></MemoryRouter>);
    expect([...document.querySelectorAll(".nv-top")].map((b) => b.textContent)).toEqual(["Dashboard", "My portfolio", "Research", "Markets", "Results & news", "More"]);
    expect(document.querySelector(".nv-top[aria-current]")!.textContent).toBe("More");
    fireEvent.click(screen.getByRole("button", { name: "More" }));
    expect([...screen.getByRole("group", { name: "More" }).querySelectorAll(".nv-head-t b")].map((b) => b.textContent)).toEqual(["Mutual funds & ETFs", "Learn", "Apps & add-ons"]);
  });
  it("the header's search: centred 300 to 560px; its words and the Ctrl K chip by its width", () => {
    expect(centreWidth(1440 - 40, 334)).toBe(560);
    expect(centreWidth(1180 - 40, 452)).toBeLessThan(300);       // a Free member's Upgrade label at 1180px: the label goes first
    expect(searchWords("side", 0, 560)).toBe("Search stocks, funds, ETFs, news and pages");
    expect(searchWords("side", 0, 469)).toBe("Search stocks, funds and pages");
    expect(searchWords("side", 2, 360)).toBe("Search");
    expect(searchWords("top", 0, 240)).toBe("Search");
    expect([showsChip("top", 0, 199), showsChip("top", 0, 200), showsChip("side", 3, 40)]).toEqual([false, true, false]);
  });
});

describe("plans: the avatar and the account menu (Part J)", () => {
  it("six avatars: Free plain; the others a ring and their badge; the aria-label names the plan", () => {
    for (const k of ["free", "mfetf", "equity", "combined", "gold", "platinum"] as const) {
      const { container } = render(<PlanAvatar plan={k} letter="P" />);
      expect(container.querySelector(".nv-av")!.getAttribute("data-plan")).toBe(k);
      expect(!!container.querySelector(".nv-av-badge"), k).toBe(k !== "free");
      cleanup();
    }
    expect(avatarLabel("gold")).toBe("Your account: Gold plan");
    expect(avatarLabel("mfetf")).toBe("Your account: Mutual Fund + ETF plan");
    expect(Object.values(CHIP)).toEqual(["FREE", "MF + ETF", "EQUITY", "COMBINED", "GOLD", "PLATINUM"]);
  });
  const acct = () => { render(<MemoryRouter><AccountMenu /></MemoryRouter>); fireEvent.click(document.querySelector(".nv-av-btn")!); return screen.getByRole("group", { name: "Your account" }); };
  it("Free: Upgrade your plan; MF + ETF, Equity, Combined and Gold: Compare plans; Platinum: neither", () => {
    for (const [k, up, cmp] of [["free", 1, 0], ["mfetf", 0, 1], ["equity", 0, 1], ["combined", 0, 1], ["gold", 0, 1], ["platinum", 0, 0]] as const) {
      member(k);
      const m = acct();
      expect(m.querySelectorAll(".nv-acct-up").length, k).toBe(up);
      expect(m.querySelectorAll(".nv-acct-cmp").length, k).toBe(cmp);
      expect(m.querySelector(".nv-chip")!.textContent).toBe(CHIP[k]);
      expect(document.querySelector(".nv-av-btn")!.getAttribute("aria-label")).toBe(avatarLabel(k));
      cleanup();
    }
  });
  it("the head has the name, the plan and the email; the menu position cards; Plans & pricing, Raise a Query, Share feedback and Sign out", () => {
    member("gold");
    const m = acct();
    expect(m.querySelector(".nv-acct-who")!.textContent).toBe("Pranjal JainGold planpj@example.com");
    expect([...m.querySelectorAll(".nv-pos-c")].map((b) => [b.textContent, b.getAttribute("aria-pressed")])).toEqual([["Side", "true"], ["Top bar", "false"]]);
    expect([...m.querySelectorAll(".nv-acct-l")].map((b) => b.textContent)).toEqual(["Profile & security", "Appearance", "Plans & pricing", "Raise a Query", "Share feedback", "Sign out"]);
    fireEvent.click(screen.getByRole("button", { name: "Top bar" }));
    expect(prefs.get().navPosition).toBe("top");
  });
  it("View as a member is rendered for an administrator only (never sent to a member's page)", () => {
    member("gold");
    acct();
    expect(document.body.innerHTML).not.toContain("View as a member");
    cleanup(); member("platinum", true);
    const m = acct();
    expect(m.querySelector(".nv-acct-admin")!.textContent).toContain("View as a member");
    expect([...m.querySelectorAll(".nv-va button")].map((b) => b.textContent)).toEqual(["Free", "MF + ETF", "Equity", "Combined", "Gold", "Platinum"]);
    expect([...m.querySelectorAll(".nv-acct-l")].map((b) => b.textContent)).toContain("Admin console");
  });
});

describe("styles (nav43.css)", () => {
  const css = readFileSync(join(__dirname, "..", "..", "styles", "nav43.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  it("the pack's new tokens in both themes, the 92px menu, the 300px All pages, the 296px flyout, the straight top-bar underline", () => {
    const tok = readFileSync(join(__dirname, "..", "..", "styles", "ui-tokens.css"), "utf8");   // the token file (task #310: raw colours only there)
    for (const t of ["--ui-nv-hair: #e9e1cf", "--ui-nv-gold-line: #b8892b", "--ui-nv-gold-soft: #f6ecd2", "--ui-nv-ink: #1c1a15", "--ui-nv-tip-bg: #1c1a15", "--ui-nv-new-fg: #17663a", "--ui-nv-open-bg: #e4dbc6"]) expect(tok).toContain(t);
    for (const t of ["--ui-nv-hair: #1f382d", "--ui-nv-gold-line: #d9b96c", "--ui-nv-ink: #d9b96c", "--ui-nv-tip-bg: #f3eee2", "--ui-nv-new-fg: #5fd09a", "--ui-nv-badge-plat-bg: #e9ebee"]) expect(tok).toContain(t);
    expect(css).toMatch(/\.nv-rail \{ width: 92px; \}/);
    expect(css).toMatch(/\.nv-all \{ width: 300px;/);
    expect(css).toMatch(/\.nv-fly \{ width: 296px;/);
    expect(css).toMatch(/\.nv-top\[aria-current\] \{[^}]*background-image: linear-gradient\(var\(--ui-nv-gold-line\), var\(--ui-nv-gold-line\)\)[^}]*background-size: calc\(100% - 22px\) 2px/);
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
  it("layers: menus on the popover layer (400), toasts on 500; the header's top bar and Upgrade only from 861px (phones keep their own header and Menu sheet)", () => {
    expect(css).toMatch(/\.nv-fly, \.nv-mega \{ position: fixed; z-index: var\(--z-popover, 400\);/);
    expect(css).toMatch(/\.nv-toast \{[^}]*z-index: var\(--z-toast, 500\);/);
    expect(css).toMatch(/^\.nv-topbar \{ display: none; \}/m);
    expect(css).toMatch(/^\.nv-up \{ display: none; \}/m);
  });
});
