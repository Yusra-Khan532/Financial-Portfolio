// @vitest-environment jsdom
// Task #505 "updating discover page" (the team's pack of 3 Dec 2026, dev-46). Each test is one point of the pack, and each would have caught the
// page as it was: "Your names" listed every card on a computer and wrote every unplaced name into its own line; every view change jumped to the top;
// the company tables scrolled in a box inside the page with the stage written in the Long term cell; the "i" buttons sat inside the sentences; the
// searches read alike; the caution said "not a recommendation" twice; "1 mentions it"; Earnings calls loaded as "Loading…" with a pricing banner.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Board, BoardRow } from "../discovery/model";

const st = vi.hoisted(() => ({ callsPending: false }));
const mk = (s: string, n: string, th: string, extra: Partial<BoardRow> = {}): BoardRow => ({ s, n, th, sec: [], st: "Operating", tone: 0.4, fc: 2, ev: {}, mac: "Industrials", sc: "Capital Goods",
  ind: "Aerospace & Defense", dd: "2026-11-05", pg: 30, grp: "aerospace-defense", ...extra });
const ROWS: BoardRow[] = [
  mk("BSHIELD", "Bharat Shield Ltd", "Defence & Aerospace", { ev: { order: 2, rating: 1, management: 1 } }),
  mk("RADAR", "Radar Works Ltd", "Defence & Aerospace", { st: "Planned" }),
  mk("MOUCO", "Mou Co Ltd", "Defence & Aerospace", { st: "MoU / pilot" }),
  mk("SOLARX", "Solar X Ltd", "Renewable Energy & Power", { mac: "Power", sc: "Power", ind: "Power", grp: null, ev: { capacity: 1 } }),
  mk("FORGE", "Forge Co Ltd", "Defence & Aerospace", { ind: "Electrical Equipment", grp: null, ev: { order: 1 } }),
];
const T = (name: string, n: number, also = 0) => ({ name, label: name, short: name, broad: false, n, also, news: { filings: 5, positive: 1, negative: 0 },
  verify: ["Look for order values and delivery dates."], merged: [] as string[] });
const BOARD: Board = { updated: "2026-11-19T02:00:00", companies: 5, read: 5, days: 90, rows: ROWS,
  themes: [T("Defence & Aerospace", 4), T("Renewable Energy & Power", 1), T("Nuclear Energy", 0, 1), T("Space & Drone Technology", 0, 3)],
  efil: {}, thfil: {}, events: ["order"], eventsTracked: ["order"], caution: "The board's own caution (FinLit AI shows it).", method: "How it is built." };
const UNI = { rows: [
  { symbol: "BSHIELD", name: "Bharat Shield Ltd", prism_final: 81, prism_label: "STRONG", prism_lt: "Uptrend", prism_st: "Uptrend", ret_3m: 5, market_cap: 40000 },
  { symbol: "RADAR", name: "Radar Works Ltd", prism_final: 52, prism_label: "AVERAGE", prism_lt: "Downtrend", prism_st: "Downtrend", ret_3m: -3, market_cap: 3000 },
  { symbol: "MOUCO", name: "Mou Co Ltd", prism_final: 60, prism_label: "AVERAGE", prism_lt: "Sideways", prism_st: "Sideways", ret_3m: 2, market_cap: 2000 },
  { symbol: "SOLARX", name: "Solar X Ltd", prism_final: null, prism_lt: null, prism_st: null, ret_3m: 1, market_cap: 120000 },
  { symbol: "FORGE", name: "Forge Co Ltd", prism_final: 70, prism_label: "HEALTHY", prism_lt: "Strong uptrend", prism_st: "Strong uptrend", ret_3m: 9, market_cap: 8000 },
  { symbol: "NOTHERE", name: "Not Here Ltd", prism_final: null, ret_3m: 0, market_cap: 1000 }], as_of: "2026-11-19" };
const bucket = (name: string, companies: number, withEvidence: number) => ({ name, label: name.replace(/^Call: /, ""), keywords: ["Capex plan and outlay"], companies, withEvidence,
  verify: [], reason: null, preview: ["Acme Industries Ltd"] });
const CALLS = { source: "calls", label: "Earnings calls", document: "call transcript", days: 400, read: 2, statuses: {}, companies: 946, updated: "2026-11-20T21:00:00",
  newest: "2026-11-18", caution: "The directory's own caution.", method: "Calls method.", buckets: [bucket("Call: Management Guidance & Outlook", 946, 877), bucket("Call: Capex, Capacity & Execution", 2, 1)] };
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => {
    if (p === "/api/discovery/board") return JSON.parse(JSON.stringify(BOARD));
    if (p === "/api/screener/universe") return JSON.parse(JSON.stringify(UNI));
    if (p === "/api/discovery/sources?source=calls") return st.callsPending ? new Promise(() => undefined) : JSON.parse(JSON.stringify(CALLS));
    throw Object.assign(new Error("not stood in: " + p), { status: 503 });
  }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()),
  useUI: () => ({ plan: "gold", has: () => true, toast: () => undefined, upgrade: vi.fn() }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: 505 } }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { CALLS_CAUTION, DSC_CAUTION, DiscoveryPage } from "./Discovery";
import { mentionsIt } from "../discovery/Views";
import { groupSpans } from "../discovery/CompanyTable";
import { keepPlaceFor, takeKeepPlace, useRouteTop } from "../lib/keepPlace";
import { stuckBottom } from "../lib/pinnedHead";
import { portfolio } from "../lib/portfolio";
import { watch } from "../lib/watchlist";

const read = (p: string) => readFileSync(join(__dirname, "..", p), "utf8");
const css = read("discovery/discover.css").replace(/\/\*[\s\S]*?\*\//g, "");
let loc = "";
function Where() { const l = useLocation(); loc = l.pathname + l.search; return null; }
function RouteTop() { useRouteTop(); return null; }       // the app's route-change scroll (components/Layout.tsx)
const show = async (path = "/discover") => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><RouteTop /><Routes><Route path="/discover/*" element={<><DiscoveryPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
  await screen.findByRole("navigation", { name: "Discover views" });
};
const tabs = () => screen.getByRole("navigation", { name: "Discover views" });
let scrolls: ReturnType<typeof vi.spyOn>;
const rect = (el: Element, r: Partial<DOMRect>) => { el.getBoundingClientRect = () => ({ top: 0, bottom: 0, left: 0, right: 0, width: 0, height: 0, x: 0, y: 0, toJSON: () => ({}), ...r }) as DOMRect; };
beforeEach(() => {
  scrolls = vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);           // jsdom has no scrolling; the route-change scroll is watched instead
  st.callsPending = false;
  try { localStorage.clear(); } catch { /* none */ }
  portfolio.replace({ holdings: ["BSHIELD", "RADAR", "MOUCO", "FORGE", "NOTHERE"].map((s, i) => ({ id: "h" + i, symbol: s, qty: 1, price: 1, owned: true })) });
  watch.replace({ lists: [{ id: "main", name: "My watchlist", symbols: ["SOLARX"] }], meta: {} });
});
const scrollAt = (y: number) => Object.defineProperty(window, "scrollY", { configurable: true, writable: true, value: y });
afterEach(() => { cleanup(); vi.restoreAllMocks(); document.documentElement.style.removeProperty("--dsc-tabs-h"); scrollAt(0); });

describe("D1: Your names in Discover", () => {
  it("one row of cards, then 'Show all N', which leaves 'Show fewer' in its place (aria-expanded false / true), at every width", async () => {
    await show();
    const mg = document.querySelector(".dsc-mg")!;
    expect(mg.classList.contains("clip")).toBe(true);
    const all = screen.getByRole("button", { name: "Show all 4" });
    expect(all.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(all);
    const fewer = screen.getByRole("button", { name: "Show fewer" });
    expect(fewer.getAttribute("aria-expanded")).toBe("true");
    expect(document.querySelector(".dsc-mg")!.classList.contains("clip")).toBe(false);
    fireEvent.click(fewer);
    expect(screen.getByRole("button", { name: "Show all 4" }).getAttribute("aria-expanded")).toBe("false");
    expect(document.querySelector(".dsc-mg")!.classList.contains("clip")).toBe(true);
  });
  it("'Not placed yet (n)' shows only its count; the names are in the list that opens under it, not written into its line", async () => {
    await show();
    const np = document.querySelector("details.dsc-np")!;
    expect(np.querySelector("summary")!.textContent).toBe("Not placed yet (1)");
    expect(np.querySelector(".dsc-npn")).toBeNull();
    expect(np.querySelector("li")!.textContent).toMatch(/^Not Here/);
  });
  it("CSS: one row of cards by the grid's own width at every width, the button shown at every width, the filings line at each card's bottom, the chevron, Hide at the row's end on phones", () => {
    expect(css).toMatch(/\.dsc-page \.dsc-minebody \{ container-type: inline-size; \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-mg\.clip > \.dsc-mc:nth-child\(n\+4\) \{ display: none; \}/);
    expect(css).toMatch(/@container \(min-width: 610px\) \{ \.dsc-page \.dsc-mg\.clip > \.dsc-mc:nth-child\(n\+3\) \{ display: none; \} \}/);
    expect(css).toMatch(/@container \(min-width: 920px\) \{\s*\.dsc-page \.dsc-mg\.clip > \.dsc-mc:nth-child\(3\) \{ display: flex; \}/);
    expect(css).toMatch(/@container \(min-width: 1230px\) \{ \.dsc-page \.dsc-mg\.clip > \.dsc-mc:nth-child\(4\) \{ display: flex; \} \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-minebody > \.dsc-phone \{ display: inline-flex;/);
    expect(css).toMatch(/\.dsc-page \.dsc-mc \.t4 \{ margin-top: auto; \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-np > summary \{ display: inline-flex;[^}]*list-style: none;/);
    expect(css).toMatch(/\.dsc-page \.dsc-np > summary::after, \.dsc-page \.dsc-how > summary::after \{ content: "";[^}]*border-width: 0 1\.5px 1\.5px 0;/);
    expect(css).toMatch(/@media \(max-width: 560px\) \{ \.dsc-page \.dsc-mineh \.right \{ width: 100%; justify-content: space-between; \} \}/);
    expect(css).not.toMatch(/\.dsc-npn/);
  });
});

describe("D2: changing view keeps your place", () => {
  it("picked while the tabs are stuck at the top, the new view opens with the tabs at the top (not at 0)", async () => {
    await show();
    const to = scrolls; to.mockClear();
    const a = document.querySelector<HTMLElement>(".dsc-anchor")!;
    Object.defineProperty(a, "offsetTop", { configurable: true, value: 1300 });           // where the anchor is in the page's layout (the new page may still be sliding in)
    scrollAt(1540);                                                                       // the tabs are stuck: their anchor has passed 240 px under the top bar
    fireEvent.click(within(tabs()).getByRole("link", { name: /^Sectors/ }));
    expect(loc).toBe("/discover/sectors");
    expect(to).toHaveBeenCalledWith(0, 1300);                                             // the anchor put at the tabs' sticky top (0 here: no CSS in this DOM)
    expect(to).not.toHaveBeenCalledWith({ top: 0 });
  });
  it("picked from higher up, the page stays where it is: no jump to 0", async () => {
    await show();
    const to = scrolls; to.mockClear();
    Object.defineProperty(document.querySelector(".dsc-anchor")!, "offsetTop", { configurable: true, value: 1300 });
    scrollAt(880);                                                                        // the anchor 420 px down the window
    fireEvent.click(within(tabs()).getByRole("link", { name: /^What changed/ }));
    expect(loc).toBe("/discover/changes");
    expect(to).not.toHaveBeenCalled();
  });
  it("any other address still opens at the top; a request for one path never holds over to another", () => {
    keepPlaceFor("/discover/sectors");
    expect(takeKeepPlace("/stocks/ABB")).toBeNull();
    expect(takeKeepPlace("/discover/sectors")).toBeNull();                                // dropped with the first route change
    keepPlaceFor("/discover/calls");
    expect(takeKeepPlace("/discover/calls")).toBeTypeOf("function");
  });
  it("only a view tab asks to keep the place: a page opened at an address of its own still opens at the top (every other page unchanged)", async () => {
    await show();
    scrolls.mockClear();
    fireEvent.click(within(tabs()).getByRole("link", { name: /^All companies/ }));      // before this task: scrollTo({ top: 0 }) on every view change
    expect(scrolls).not.toHaveBeenCalledWith({ top: 0 });
    cleanup(); scrolls.mockClear();
    await show("/discover/sectors");
    expect(scrolls).toHaveBeenCalledWith({ top: 0 });                                      // a fresh address (no tab click) opens at the top
  });
});

describe("D7: the view tabs compact once they stick", () => {
  it("they get .is-stuck once their anchor passes under the top bar, and lose it above; the page knows their height (--dsc-tabs-h); data-stuck lets the table's header sit under them", async () => {
    await show();
    const box = document.querySelector(".dw-tabsbox") as HTMLElement, a = document.querySelector(".dsc-anchor")!;
    expect(box.hasAttribute("data-stuck")).toBe(true);
    const at = (y: number) => { Object.defineProperty(a, "offsetTop", { configurable: true, value: y }); fireEvent.scroll(window); };
    at(300);
    expect(box.classList.contains("is-stuck")).toBe(false);
    at(-120);
    expect(box.classList.contains("is-stuck")).toBe(true);
    expect(document.documentElement.style.getPropertyValue("--dsc-tabs-h")).toMatch(/^\d+px$/);
    at(300);
    expect(box.classList.contains("is-stuck")).toBe(false);
    at(0);   // the anchor exactly on the line (where a picked view places it) counts as stuck
    expect(box.classList.contains("is-stuck")).toBe(true);
    // the pinned header reads the stuck tabs' bottom edge (lib/pinnedHead.ts stuckBottom)
    box.style.position = "sticky"; rect(box, { top: 62, bottom: 117, height: 55 });
    expect(stuckBottom()).toBe(117);
  });
  it("on a phone the tabs stick under the header AND the app's section chips (.ma-hub), not behind them; on a computer the chips are not shown", async () => {
    const head = document.createElement("header"); head.className = "top"; rect(head, { height: 56, bottom: 56 });
    const hub = document.createElement("nav"); hub.className = "ma-hub"; hub.style.position = "sticky"; rect(hub, { height: 51 });
    Object.defineProperty(hub, "offsetHeight", { configurable: true, value: 51 });
    document.body.append(head, hub);
    try {
      await show();
      expect((document.querySelector(".dsc-page") as HTMLElement).style.getPropertyValue("--dw-top")).toBe("107px");
      cleanup();
      hub.style.position = "static";                                                     // a computer: the chips are not a sticky bar
      await show();
      expect((document.querySelector(".dsc-page") as HTMLElement).style.getPropertyValue("--dw-top")).toBe("56px");
    } finally { head.remove(); hub.remove(); }
  });
  it("CSS: the group names give way and the bar is 55 px once stuck; a phone keeps its 44 px tap targets", () => {
    expect(css).toMatch(/\.dsc-page \.dw-tabsbox\.is-stuck \.dw-glab \{ display: none; \}/);
    expect(css).toMatch(/\.dsc-page \.dw-tabsbox\.is-stuck \.dw-tabs \{ padding: 8px 0; align-items: center; \}/);
    expect(css).toMatch(/@media \(min-width: 761px\) \{ \.dsc-page \.dw-tabsbox\.is-stuck \.dw-tab \{ min-height: 38px; \} \}/);
    expect(css).toMatch(/@media \(max-width: 760px\) \{ \.dsc-page \.dw-tabsbox\.is-stuck \.dw-tabs \{ padding: 6px 0; \} \}/);
  });
});

describe("D3: company tables scroll like the advanced screener's", () => {
  it("the box only scrolls sideways (no inner scroll bar); the header is the table's own (it lines up, sorts and explains as itself); a sideways bar for the window's bottom", async () => {
    await show("/discover/companies");
    await screen.findAllByRole("row", { name: (_n, el) => el.hasAttribute("data-dsc-row") });
    const box = document.querySelector(".dsc-tb")!.closest(".dsc-tw") as HTMLElement;
    expect(box.classList.contains("dsc-pg-scroll")).toBe(true);
    expect(box.parentElement!.classList.contains("dsc-tblwrap")).toBe(true);
    const bar = box.nextElementSibling as HTMLElement;
    expect(bar.classList.contains("dsc-hbar")).toBe(true);
    expect(bar.getAttribute("aria-hidden")).toBe("true");
    expect(document.querySelectorAll(".dsc-tb thead")).toHaveLength(1);                     // no copy of the header: the real one is pinned
    expect(css).toMatch(/\.dsc-page \.dsc-tw\.dsc-pg-scroll \{ max-height: none; overflow-x: auto; overflow-y: hidden;/);
    expect(css).toMatch(/\.dsc-page \.dsc-pg-scroll \.dsc-tb > thead \{ position: relative; z-index: 8; \}/);   // the pinned header over the frozen rows
  });
  it("sideways: Company casts a shadow once something is under it (is-x), the right edge fades while columns wait (is-more-r), the bottom bar shows while the table's own bar is below the window, and moves the table", async () => {
    await show("/discover/companies");
    await screen.findAllByRole("row", { name: (_n, el) => el.hasAttribute("data-dsc-row") });
    const box = document.querySelector(".dsc-tb")!.closest(".dsc-tw") as HTMLElement, bar = box.nextElementSibling as HTMLElement;
    Object.defineProperty(box, "scrollWidth", { configurable: true, value: 2000 });
    Object.defineProperty(box, "clientWidth", { configurable: true, value: 1200 });
    rect(box, { top: 300, bottom: 3000 });
    fireEvent.scroll(box);
    expect(box.classList.contains("is-x")).toBe(false);
    expect(box.classList.contains("is-more-r")).toBe(true);
    expect(bar.classList.contains("is-on")).toBe(true);
    box.scrollLeft = 800; fireEvent.scroll(box);
    expect(box.classList.contains("is-x")).toBe(true);
    expect(box.classList.contains("is-more-r")).toBe(false);
    expect(bar.scrollLeft).toBe(800);
    bar.scrollLeft = 240; fireEvent.scroll(bar);
    expect(box.scrollLeft).toBe(240);
    rect(box, { top: -2000, bottom: 500 }); fireEvent.scroll(window);                       // the table's own bar is in the window: the bottom bar goes
    expect(bar.classList.contains("is-on")).toBe(false);
    expect(css).toMatch(/\.dsc-page \.dsc-tw\.is-x \.dsc-tb :is\(td, th\)\.co \{ box-shadow: inset -1px 0 0 var\(--dsc-line2\), 10px 0 14px -10px var\(--dsc-edge\); \}/);
    expect(css).toContain(".dsc-page .dsc-tw.dsc-stick.is-more-r { -webkit-mask-image: linear-gradient(to left, color-mix(in srgb, var(--text) 35%, transparent), var(--text) 36px);");
    expect(css).toMatch(/\.dsc-page \.dsc-hbar \{ position: sticky; bottom: 0;/);
    expect(css).toMatch(/\.dsc-page \.dsc-hbar\.is-on \{ opacity: 1; pointer-events: auto; \}/);
  });
  it("a theme page: a Stage column after Sector · industry under 'Where it is placed' (colspan 2); Long term holds only the trend; Stage sorts in the stages' order and shows with 'Theme · stage'", async () => {
    await show("/discover/themes/defence-and-aerospace");
    await screen.findAllByRole("row", { name: (_n, el) => el.hasAttribute("data-dsc-row") });
    const names = [...document.querySelectorAll(".dsc-tb thead tr.dsc-cols th")].map((t) => t.querySelector(".dsc-sb")!.textContent);
    expect(names.slice(0, 4)).toEqual(["Company", "Sector · industry", "Stage", "Last 90 days"]);
    expect([...document.querySelectorAll(".dsc-tb thead tr.dsc-grp th")].map((t) => `${t.textContent}:${(t as HTMLTableCellElement).colSpan}`).slice(0, 2)).toEqual([":1", "Where it is placed:2"]);
    const stage = document.querySelectorAll(".dsc-tb thead tr.dsc-cols th")[2];
    expect(stage.classList.contains("w-st")).toBe(true);
    expect(stage.querySelector('.dsc-ib[data-i="stage"]')).toBeTruthy();
    const lt = [...document.querySelectorAll(".dsc-tb tbody tr[data-dsc-row] td")].filter((td) => td.querySelector(".dsc-trd") && td.querySelector(".dsc-sg"));
    expect(lt).toHaveLength(0);                                                           // the stage is not inside the Long term cell any more
    expect(document.querySelectorAll(".dsc-tb tbody td.dsc-stc .dsc-sg")).toHaveLength(4);
    fireEvent.click(within(stage as HTMLElement).getByRole("button", { name: "Stage" }));
    const stages = () => [...document.querySelectorAll(".dsc-tb tbody td.dsc-stc")].map((td) => td.textContent);
    expect(stages()).toEqual(["Operating", "Operating", "Planned", "MoU / pilot"]);
    expect(loc).toMatch(/sort=stg/);
    fireEvent.click(within(stage as HTMLElement).getByRole("button", { name: "Stage" }));
    expect(stages()).toEqual(["MoU / pilot", "Planned", "Operating", "Operating"]);
    // Columns: "Stage" on a theme page is the member's "Theme · stage" choice
    fireEvent.click(screen.getAllByRole("button", { name: /Columns/ }).find((b) => b.classList.contains("dbx-ddb"))!);
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("checkbox", { name: /^Stage/ }));
    expect(document.querySelector(".dsc-tb td.dsc-stc")).toBeNull();
    expect(localStorage.getItem("finlit-dsc-cols:505")).not.toMatch(/(^|,)th(,|$)/);
  });
  it("the tag on the ticker's line: Portfolio, Watchlist, or one 'Portfolio ★' tag for a name in both (two word tags do not fit beside a ticker)", async () => {
    watch.replace({ lists: [{ id: "main", name: "My watchlist", symbols: ["SOLARX", "BSHIELD"] }], meta: {} });
    await show("/discover/companies");
    await screen.findAllByRole("row", { name: (_n, el) => el.hasAttribute("data-dsc-row") });
    const tags = (s: string) => [...document.querySelectorAll(`tr[data-dsc-row="${s}"] td.co .dsc-tag`)].map((t) => t.textContent);
    expect(tags("BSHIELD")).toEqual(["Portfolio ★"]);
    expect(document.querySelector('tr[data-dsc-row="BSHIELD"] td.co .dsc-tag')!.getAttribute("aria-label")).toBe("In your portfolio and on your watchlist");
    expect(tags("RADAR")).toEqual(["Portfolio"]);
    expect(tags("SOLARX")).toEqual(["Watchlist"]);
    for (const t of document.querySelectorAll(".dsc-tb td.co .dsc-tag")) expect(t.parentElement!.matches(".dsc-tkl") && !!t.parentElement!.querySelector("small")).toBe(true);   // on the ticker's line
  });
  it("All companies keeps its Theme · stage column and no Stage column; the group row still spans its columns", async () => {
    await show("/discover/companies");
    await screen.findAllByRole("row", { name: (_n, el) => el.hasAttribute("data-dsc-row") });
    const names = [...document.querySelectorAll(".dsc-tb thead tr.dsc-cols th .dsc-sb")].map((b) => b.textContent);
    expect(names).toContain("Theme · stage");
    expect(names).not.toContain("Stage");
    expect(groupSpans(["co", "cls", "stg", "ev"])).toEqual([{ g: "co", n: 1 }, { g: "where", n: 2 }, { g: "filed", n: 1 }]);
  });
  it("rows: the Portfolio / Watchlist tag shares the ticker's line; filings 196 px with two tags side by side; Company 236 px from 1100 px, 190 px below, 160 px on phones; no slit under the group row", () => {
    expect(css).toMatch(/\.dsc-page \.dsc-tb td\.co \.dsc-tkl \{ display: flex; align-items: center; gap: 6px; min-width: 0; \}/);   // one line: no wrap
    expect(css).toMatch(/\.dsc-page \.dsc-tb td\.co \.dsc-tkl small \{ flex: 0 1 auto; min-width: 0; \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-tb td\.co \.dsc-tag \{ flex: none;/);
    expect(css).toMatch(/\.dsc-page \.dsc-tb td\.co \{ min-width: 190px; \}/);
    expect(css).toMatch(/@media \(min-width: 1100px\) \{ \.dsc-page \.dsc-tb td\.co \{ min-width: 236px; \} \}/);
    expect(css).toMatch(/@media \(max-width: 560px\) \{ \.dsc-page \.dsc-tb td\.co \{ min-width: 160px; \} \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-tb th\.w-ev \{ min-width: 196px; \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-tb td \.dsc-evs \{ max-width: 200px; \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-stick thead tr\.dsc-cols th \{ box-shadow: inset 0 -1px 0 var\(--border\), 0 -3px 0 0 var\(--dsc-th-bg\); \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-stick thead tr\.dsc-grp th \{ z-index: 5; \}/);
    // --hr1 is the row's exact height, measured again once the fonts have loaded (it was offsetHeight, rounded, once)
    const t = read("discovery/CompanyTable.tsx");
    expect(t).toContain('el.style.setProperty("--hr1", `${(th as HTMLElement).getBoundingClientRect().height}px`)');
    expect(t).toMatch(/document\.fonts\?\.ready\.then/);
  });
});

describe("D4–D6, D8, D9: page top, cards and their key lines", () => {
  it("D4: closed, 'What's inside & how to use' is one slim line, the title only on phones; open, as before", () => {
    expect(css).toMatch(/\.dsc-page \.dsc-howto:not\(\[open\]\) > summary \{ min-height: 0; padding: 9px 16px; \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-howto:not\(\[open\]\) \.dsc-howto-tx \{ display: flex;/);
    expect(css).toMatch(/@media \(max-width: 760px\) \{ \.dsc-page \.dsc-howto:not\(\[open\]\) \.dsc-howto-tx small \{ display: none; \} \}/);
  });
  it("D5: each card row lines up (subgrid, 4, 5 or 6 rows by the card's parts); the last line runs to two lines, then '…'; Sectors' words under the count", () => {
    expect(css).toMatch(/@supports \(grid-template-rows: subgrid\) \{/);
    expect(css).toMatch(/> \.dsc-grid > \.dsc-cd \{ display: grid; grid-template-rows: subgrid;/);
    for (const n of [4, 5, 6]) expect(css).toMatch(new RegExp(`:has\\(> \\.dsc-cd > :nth-child\\(${n}\\)\\) > \\.dsc-cd \\{ grid-row: span ${n}; \\}`));
    expect(css).toMatch(/\.dsc-page \.dsc-view \.dsc-cd \.dsc-ex:not\(\.dsc-wrap\) \{ white-space: normal; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; line-clamp: 2; overflow: hidden;/);
    expect(css).toMatch(/\.dsc-page \.dsc-cd:has\(> \.dsc-rot\) \.n small \{ flex-basis: 100%; \}/);
    expect(css).toMatch(/\.dsc-page \.dsc-cd \.dsc-rot \{ align-content: flex-start; row-gap: 4px; \}/);
  });
  it("D6 Themes: one sentence with no 'i' in it; the 'i' buttons on the key line: Stage ⓘ … | Median move ⓘ  Long-term uptrend ⓘ; the Sort select in 14 px", async () => {
    await show();
    const p = document.querySelector(".dsc-view > .dsc-toolbar p")!;
    expect(p.textContent).toBe("2 themes from the companies’ own investor presentations, then 0 broad groups. Open one for its companies, latest filings and what to check.");
    expect(p.querySelector(".dsc-iw")).toBeNull();
    const leg = document.querySelector(".dsc-view > .dsc-leg")!;
    expect([...leg.querySelectorAll(".dsc-leg-k")].map((k) => k.textContent)).toEqual(["Stagei", "Median movei", "Long-term uptrendi"]);
    expect([...leg.querySelectorAll(".dsc-ib")].map((b) => b.getAttribute("data-i"))).toEqual(["stage", "median", "uptrend"]);
    expect(leg.querySelector(".dsc-leg-sep")!.getAttribute("aria-hidden")).toBe("true");
    // 14 px on computers; a phone keeps the site's 16 px form fields (no zoom on focus)
    expect(css).toMatch(/@media \(min-width: 761px\) \{ \.dsc-page \.dsc-toolbar select \{ font-size: var\(--fs-14\) !important; \} \}/);
  });
  it("D6/D8 Sectors: one sentence; key line 'NSE classification ⓘ  Sector Rotation ⓘ'; each card's key starts with 'Biggest themes', lines 4 px apart", async () => {
    await show("/discover/sectors");
    const p = document.querySelector(".dsc-view > .dsc-toolbar p")!;
    expect(p.textContent).toBe("NSE’s own classification, with each group’s three biggest themes and where its industries sit in Sector Rotation. Open one for its industries and companies.");
    expect(p.querySelector(".dsc-iw")).toBeNull();
    const leg = document.querySelector(".dsc-view > .dsc-leg")!;
    expect([...leg.querySelectorAll(".dsc-leg-k")].map((k) => k.textContent)).toEqual(["NSE classificationi", "Sector Rotationi"]);
    expect([...leg.querySelectorAll(".dsc-ib")].map((b) => b.getAttribute("data-i"))).toEqual(["nse", "corner"]);
    const keys = [...document.querySelectorAll(".dsc-view > .dsc-grid .dsc-cd .dsc-leg")];
    expect(keys.length).toBeGreaterThan(0);
    keys.forEach((k) => expect(k.firstElementChild!.textContent).toBe("Biggest themes"));
    expect(css).toMatch(/\.dsc-page \.dsc-cd \.dsc-leg \{ row-gap: 4px;/);
  });
  it("D9 What changed: the two groups not live yet are quiet dashed lines in the sans; 'From briefs' is said once (the pill stays on the brief cards)", async () => {
    await show("/discover/changes");
    const briefs = document.querySelector('details.dw-acc[data-k="briefs"]')!;
    expect(briefs.querySelector("summary .dsc-flg")).toBeNull();
    expect(briefs.querySelectorAll(".dsc-cd .dsc-flg")).toHaveLength(2);
    expect(css).toMatch(/\.dsc-page \.dw-acc \{ background: transparent; border-style: dashed;/);
    expect(css).toMatch(/\.dsc-page \.dw-acc \.dw-acct \{ font: 600 var\(--fs-14\)\/1\.3 var\(--sans\);/);
  });
});

describe("D10–D12: Earnings calls, the end of the page, the searches", () => {
  it("D10: eight grey placeholder cards while Earnings calls loads (aria-busy), not 'Loading…'", async () => {
    st.callsPending = true;
    await show("/discover/calls");
    const sk = document.querySelector(".dsc-view .dsc-skel")!;
    expect(sk.getAttribute("aria-busy")).toBe("true");
    expect(sk.getAttribute("aria-label")).toBe("Loading the earnings-call views");
    expect(sk.querySelectorAll(":scope > i")).toHaveLength(8);
    expect(document.querySelector(".dsc-view")!.textContent).not.toMatch(/Loading…/);
    expect(css).toMatch(/@keyframes dsc-shim/);
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\) \{\s*\.dsc-page \.dsc-skel > i \{ animation: none; \}/);
  });
  it("D10: the banner speaks of the content first; '877 put a figure on it'", async () => {
    await show("/discover/calls");
    expect((await screen.findByRole("note")).textContent).toBe("Free for now What management said on its latest results call, by topic. These views will be part of the paid plans.");
    expect(screen.getByRole("link", { name: /Management Guidance & Outlook/ }).querySelector(".dsc-kd-l")!.textContent).toBe("877 put a figure on it");
  });
  it("D11: one caution in two sentences (the calls' own on Earnings calls); the disclaimer's last words stay; 'How it is built' with the page's chevron", async () => {
    await show();
    const c = document.querySelector(".dsc-caution")!.textContent!.trim();
    expect(c).toBe(DSC_CAUTION);
    expect(c).toBe("A keyword mention alone does not prove real business in a theme: check the figures, orders, capacity and status in the presentation itself. What the company says about itself, and its financial health from filings and prices: information only, not investment advice.");
    expect(c).not.toMatch(/not a recommendation/);
    expect(c.split(/(?<=\.) /)).toHaveLength(2);
    cleanup(); await show("/discover/calls");
    expect(document.querySelector(".dsc-caution")!.textContent!.trim()).toBe(CALLS_CAUTION);
    expect(CALLS_CAUTION).toMatch(/information only, not investment advice\.$/);
    expect(css).toMatch(/\.dsc-page \.dsc-how > summary \{ display: inline-flex; align-items: center; gap: 8px; list-style: none;/);
    expect(css).toMatch(/\.dsc-page \.dsc-how > summary::-webkit-details-marker \{ display: none; \}/);
  });
  it("D11: '1 company mentions it', 'n companies mention it'", async () => {
    expect(mentionsIt(1)).toBe("1 company mentions it");
    expect(mentionsIt(3)).toBe("3 companies mention it");
    await show();
    const foot = document.querySelector(".dsc-view > .dsc-foot")!.textContent!;
    expect(foot).toMatch(/Nuclear Energy: no company has it as its main theme yet; 1 company mentions it\./);
    expect(foot).toMatch(/Space & Drone Technology: no company has it as its main theme yet; 3 companies mention it\./);
    expect(foot).not.toMatch(/; 1 mentions it/);
  });
  it("D12: the page top 'Jump to any company in Discover'; the company tables 'Filter this list' (aria-label 'Filter this list by company name or ticker')", async () => {
    await show("/discover/companies");
    const top = screen.getByRole("combobox", { name: "Jump to any company in Discover" }) as HTMLInputElement;
    expect(top.placeholder).toBe("Jump to any company in Discover");
    const own = screen.getByRole("searchbox", { name: "Filter this list by company name or ticker" }) as HTMLInputElement;
    expect(own.placeholder).toBe("Filter this list");
    const all = [read("pages/Discovery.tsx"), read("discovery/Toolbar.tsx"), read("discovery/Views.tsx"), read("discovery/CompanyTable.tsx"), read("discovery/Sources.tsx")].join("\n");
    expect(all).not.toMatch(/Find a company in Discover|Search a company in this list|with a sentence that holds a figure|Paid plans are coming soon/);
  });
});

describe("standing rules", () => {
  it("describe, never advise: no advice words in the new wording", () => {
    const words = [DSC_CAUTION, CALLS_CAUTION, "Free for now What management said on its latest results call, by topic. These views will be part of the paid plans.",
      "Jump to any company in Discover", "Filter this list by company name or ticker", "Biggest themes", "Show fewer", mentionsIt(1)].join(" ");
    expect(words).not.toMatch(/\b(buy|sell|hold|target|best|top pick|recommend\w*|forecast|bullish|bearish)\b/i);
  });
});
