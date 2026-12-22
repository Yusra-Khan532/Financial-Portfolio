// @vitest-environment jsdom
// Task #715 (Discover developer pack, 13 Dec 2026): the new page shell, Free and Gold, in the browser's DOM. The page top (01 §1 to §4), the sticky tab
// box (§5), theme cards with 3 figures on Free and 4 on Gold (§6.2), the theme panel (§6.4), What changed (§7), Sectors in three levels (§8), one i open
// at a time (02), the FAQ and the footer (§11), and the links into All companies.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Board, BoardRow, Filing } from "../../../discovery/model";

const st = vi.hoisted(() => {
  process.env.TZ = "Asia/Kolkata";                    // the record's dates are checked in India's time zone (UTC+5:30), where the bug showed
  return { plan: "gold", user: { id: 7 } as { id: number } | null };
});
const mk = (s: string, n: string, th: string, extra: Partial<BoardRow> = {}): BoardRow => ({ s, n, th, sec: [], st: "Operating", tone: 0.4, fc: 2, ev: {}, mac: "Industrials", sc: "Capital Goods",
  ind: "Aerospace & Defense", dd: "2026-11-05", pg: 30, grp: "aerospace-defense", ...extra });
const ROWS: BoardRow[] = [
  mk("BSHIELD", "Bharat Shield Ltd", "Defence & Aerospace", { ev: { order: 2 } }),
  mk("RADAR", "Radar Works Ltd", "Defence & Aerospace", { st: "Planned" }),
  mk("SOLARX", "Solar X Ltd", "Renewable Energy & Power", { mac: "Power", sc: "Power", ind: "Power", grp: null, ev: { capacity: 1 } }),
  mk("FORGE", "Forge Co Ltd", "Defence & Aerospace", { ind: "Electrical Equipment", grp: null, ev: { order: 1 } }),
];
const T = (name: string, n: number) => ({ name, label: name, short: name, broad: false, n, also: 0, news: { filings: 5, positive: 1, negative: 0 },
  verify: ["Look for order values and delivery dates.", "Check the share of defence revenue."], merged: [] as string[] });
const fil = (i: number): Filing => ({ s: "BSHIELD", n: "Bharat Shield Ltd", d: `2026-11-1${i}`, e: "order", el: "Order win", t: `Order number ${i}`, l: i === 1 ? "https://nsearchives.nseindia.com/o.pdf" : null });
const FEED = [1, 2, 3, 4, 5].map(fil);
const BOARD: Board = { updated: "2026-11-19T02:00:00", companies: 4, read: 4, days: 90, rows: ROWS, themes: [T("Defence & Aerospace", 3), T("Renewable Energy & Power", 1)],
  efil: { order: FEED }, thfil: { "Defence & Aerospace": FEED }, events: ["order"], eventsTracked: ["order"], caution: "A keyword mention by itself is not proof.", method: "How it is built." };
const UNI = { rows: [
  { symbol: "BSHIELD", name: "Bharat Shield Ltd", prism_final: 81, prism_label: "STRONG", prism_lt: "Uptrend", prism_st: "Uptrend", ret_3m: 5, market_cap: 40000 },
  { symbol: "RADAR", name: "Radar Works Ltd", prism_final: 52, prism_label: "AVERAGE", prism_lt: "Downtrend", prism_st: "Downtrend", ret_3m: -3, market_cap: 3000 },
  { symbol: "SOLARX", name: "Solar X Ltd", prism_final: null, prism_lt: null, prism_st: null, ret_3m: 1, market_cap: 120000 },
  { symbol: "FORGE", name: "Forge Co Ltd", prism_final: 70, prism_label: "HEALTHY", prism_lt: "Strong uptrend", prism_st: "Strong uptrend", ret_3m: 9, market_cap: 8000 }], as_of: "2026-11-19" };
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: vi.fn(async (p: string) => {
    if (p === "/api/discovery/board") return JSON.parse(JSON.stringify(BOARD));
    if (p === "/api/screener/universe") return JSON.parse(JSON.stringify(UNI));
    if (p.startsWith("/api/discovery/feed")) return { days: 90, total: 5, filings: FEED };
    if (p.startsWith("/api/discovery/company?symbol=")) return { symbol: "BSHIELD", theme: "Defence & Aerospace", words: ["Radar"],
      passages: [{ t: "We won radar orders.", kind: "sentence", names: true, page: 7 }, { t: "Plants run full.", kind: "sentence", names: false, page: 9 }],
      document: { title: "IP", date: "2026-11-05", pages: 30, link: null, pagesKept: true }, filings: [] };
    if (p === "/api/rotation") return { date: "2026-11-14", rows: [{ name: "Aerospace & Defense", slug: "aerospace-defense", kind: "industry", corner: "ahead_gaining", corner_name: "Ahead and gaining", rank: 3, ranked: 37 }] };
    throw Object.assign(new Error("not stood in: " + p), { status: 503 });
  }) }));
vi.mock("../../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../../lib/ui")>()),
  useUI: () => ({ plan: st.plan, has: (t: string) => (t === "gold" ? st.plan === "gold" : true), toast: () => undefined, upgrade: vi.fn() }) }));
vi.mock("../../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../../lib/auth")>()), useAuth: () => ({ user: st.user }) }));
vi.mock("../../../lib/title", () => ({ useDocTitle: () => undefined }));
import { DiscoveryPage } from "../../../pages/Discovery";
import { addMonthsLocal, fmtLocal, RECORD_FROM } from "../../../discovery/model";
import { getUi, resetUi, setUi } from "./store";
import { FAQ_715, FOOTER } from "./tips";

let loc = "";
function Where() { const l = useLocation(); loc = l.pathname + l.search; return null; }
const show = async (path = "/discover") => {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path="/discover/*" element={<><DiscoveryPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
  await screen.findByRole("navigation", { name: "Discover views" });
};
const tabs = () => screen.getByRole("navigation", { name: "Discover views" });
beforeEach(() => { st.plan = "gold"; st.user = { id: 7 }; resetUi(); try { localStorage.clear(); sessionStorage.clear(); } catch { /* none */ } });
afterEach(() => { cleanup(); });

describe("#715 page top and tab box", () => {
  it("title, the five figures, the tab box with Themes first and Earnings calls behind 'From calls'", async () => {
    await show();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Discover");
    const strip = screen.getByRole("region", { name: "Discover in figures" });
    expect(strip.children).toHaveLength(5);
    expect(strip.textContent).toContain("Companies placed");
    expect(strip.textContent).toContain("of 4 read");
    expect(strip.textContent).toContain("2 themes + 0 broad groups");
    const links = within(tabs()).getAllByRole("link");
    expect(links.map((a) => a.getAttribute("href"))).toEqual(["/discover", "/discover/changes", "/discover/sectors", "/discover/companies", "/discover/calls"]);
    expect(links[0].classList.contains("d7-feat")).toBe(true);
    expect(links[0].getAttribute("aria-current")).toBe("page");
    expect(tabs().textContent).toContain("From presentations");
    expect(tabs().textContent).toContain("From calls");
    expect(document.querySelector(".d715 .d7-tabs[data-stuck]")).toBeTruthy();
  });
  it("the jump search lists themes and companies; a company opens in All companies", async () => {
    await show();
    const box = screen.getByRole("combobox", { name: "Jump to a theme or company" });
    fireEvent.change(box, { target: { value: "radar" } });
    const opt = await screen.findByRole("option", { name: /Radar Works/ });
    fireEvent.click(opt);
    expect(loc).toBe("/discover/companies?q=RADAR&open=RADAR");
  });
  it("the FAQ's 7 questions, the caution box and the footer line", async () => {
    await show();
    const t = document.body.textContent!;
    for (const f of FAQ_715) expect(t).toContain(f.q);
    expect(t).toContain("Before you act on a theme");
    expect(document.querySelector(".d7-footer")!.textContent).toContain(FOOTER);
    expect(t).not.toMatch(/\b(buy|sell|accumulate|multibagger|top pick)\b/i);
  });
});

describe("#715 themes: Free and Gold", () => {
  it("Gold: 4 small figures per card and no Gold note", async () => {
    await show();
    const card = document.querySelector('[data-d7-card="Defence & Aerospace"]')!;
    expect(card.querySelector(".d7-tc-f.d7-g4")!.children).toHaveLength(4);
    expect(document.querySelector(".d7-gnote")).toBeNull();
  });
  it("Free: 3 small figures per card, one Gold note, no lock on any card", async () => {
    st.plan = "free";
    await show();
    const cards = document.querySelectorAll(".d7-tc[data-d7-card]");
    expect(cards.length).toBe(2);
    cards.forEach((c) => { expect(c.querySelector(".d7-tc-f")!.children).toHaveLength(3); expect(c.querySelector(".d7-tc-f.d7-g4")).toBeNull(); expect(c.querySelector("svg.lock, .d7-lock")).toBeNull(); });
    expect(document.querySelectorAll(".d7-gnote")).toHaveLength(1);
  });
  it("a card opens its panel under its row, with the switch and the link to all its companies; a second click closes it", async () => {
    await show();
    fireEvent.click(screen.getByRole("button", { name: "Open Defence & aerospace" }));   // task #660 (11-3): theme names in sentence case
    const panel = document.querySelector('[data-d7-panel="theme"]') as HTMLElement;
    expect(panel).toBeTruthy();
    expect(within(panel).getByRole("link", { name: "See all 3 companies →" }).getAttribute("href")).toBe("/discover/companies?theme=Defence+%26+Aerospace");
    expect(panel.textContent).toContain("Industry");
    expect(panel.textContent).toContain("Macro sector");
    fireEvent.click(screen.getByRole("button", { name: "Close Defence & aerospace" }));
    expect(document.querySelector('[data-d7-panel="theme"]')).toBeNull();
  });
  it("Gold to Free clears the Gold-only sorts", async () => {
    st.plan = "free";
    setUi({ tsort: "up", ssort: "up", isort: "up" });
    await show();
    expect([getUi().tsort, getUi().ssort, getUi().isort]).toEqual(["n", "grp", "n"]);
    expect([...(screen.getByRole("combobox", { name: "Sort themes" }) as HTMLSelectElement).options].map((o) => o.value)).not.toContain("up");
  });
  it("one i open at a time; Escape closes it", async () => {
    await show();
    const placed = screen.getByRole("button", { name: "About companies placed" });
    fireEvent.click(placed);
    expect(document.querySelectorAll(".d7-tip")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "About themes" }));
    const open = document.querySelectorAll(".d7-tip");
    expect(open).toHaveLength(1);
    expect(open[0].textContent).toContain("themes from the companies’ own investor presentations");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(document.querySelectorAll(".d7-tip")).toHaveLength(0);
  });
  it("the record row reads its first month in local time", async () => {
    await show();
    expect(document.body.textContent).toContain("Starts on launch · first figures from " + fmtLocal(addMonthsLocal(RECORD_FROM, 1)));
  });
});

describe("#715 your names", () => {
  it("signed out: one sign-in line", async () => {
    st.user = null;
    await show();
    const bar = screen.getByRole("region", { name: "Your names in Discover" });
    expect(bar.textContent).toContain("Sign in to see where your portfolio and watchlist names sit in these themes.");
  });
});

describe("#715 What changed and Sectors", () => {
  it("What changed: a card per filing group; the order group opens its panel with a link to its companies", async () => {
    await show("/discover/changes");
    expect(within(tabs()).getByRole("link", { name: /What changed/ }).getAttribute("aria-current")).toBe("page");
    const btn = screen.getAllByRole("button").find((b) => /^Open /.test(b.getAttribute("aria-label") ?? "") && /order/i.test(b.getAttribute("aria-label")!))!;
    expect(btn).toBeTruthy();
    fireEvent.click(btn);
    expect(screen.getAllByRole("link", { name: /See all \d+ compan/ })[0].getAttribute("href")).toMatch(/^\/discover\/companies\?event=order/);
  });
  it("Sectors: macro sector cards, then the Sectors and Industries levels with links into All companies", async () => {
    await show("/discover/sectors");
    fireEvent.click(screen.getByRole("button", { name: "Open Industrials" }));
    const mp = document.querySelector('[data-d7-panel="macro"]') as HTMLElement;
    expect(within(mp).getByRole("link", { name: /See all 3 companies/ }).getAttribute("href")).toBe("/discover/companies?macro=Industrials");
    fireEvent.click(screen.getByRole("button", { name: /^Sectors/ }));
    expect(document.body.textContent).toContain("Where NSE places it");
    fireEvent.click(screen.getByRole("button", { name: /^Industries/ }));
    const ind = screen.getAllByRole("link", { name: "Aerospace & Defense" })[0];
    expect(ind.getAttribute("href")).toBe("/discover/companies?industry=Aerospace+%26+Defense");
  });
});
