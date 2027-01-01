// @vitest-environment jsdom
// Task #750 (global search panel, the search developer pack of 16 Dec 2026): the panel that opens from the header on every page.
// Replaces the tests of the old search box (task #287's fund score column, task #499's Pages tab): the same promises, in the new panel.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SearchIndex } from "../../lib/api";

const INDEX = {
  fields: ["symbol", "name", "bse", "ready", "nse"],
  rows: [["HDFCBANK", "HDFC Bank Ltd", "500180", 1], ["HDFCLIFE", "HDFC Life Insurance Company Ltd", "540777", 1], ["ICICIBANK", "ICICI Bank Ltd", "532174", 1], ["TCS", "Tata Consultancy Services Ltd", "532540", 1]],
  sectors: ["Financial Services", "Information Technology"], sec: [0, 0, 0, 1],
  industries: ["Banks", "Insurance", "IT - Software"], ind: [0, 1, 0, 2],
  mc: [1400000, 160000, 990000, 1200000],
} as unknown as SearchIndex;
const UNI = { listed: 4, rows: [
  { symbol: "HDFCBANK", price: 877.5, change_pct: -0.1, market_cap: 1400000, pe: 19.1, pb: 2.6, roe: 14.4, debt_to_equity: null, return_1y: 8.2, prism_final: 72, prism_label: "Healthy", prism_fundamental: 70, prism_valuation: 61, prism_quality: 80, prism_risk: 66, prism_st_score: 34, prism_lt_score: 12 },
  { symbol: "ICICIBANK", price: 1370, change_pct: 0.4, market_cap: 990000, prism_final: 81, prism_label: "Strong", prism_st_score: -25, prism_lt_score: 40 },
  { symbol: "HDFCLIFE", price: 750, change_pct: 1.2, market_cap: 160000, prism_final: null, prism_label: null },
  { symbol: "TCS", price: 3200, change_pct: -1.4, market_cap: 1200000, prism_final: 66, prism_label: "Healthy" },
] };
const FUNDS = { total: 1, items: [{ code: 122639, name: "Parag Parikh Flexi Cap Fund - Direct Plan - Growth", amc: "PPFAS Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", option: "Growth", nav: 92.1, change: 0.3, navDate: "2026-12-16", r1y: 14.2, r3y: 21.0, r5y: 24.1, aum: 98000, ter: 0.63 }] };
const gold = { on: false };
/** The Learn search's answers by query; a query not listed never answers (a slow server) */
const LEARN: Record<string, unknown[]> = { "sip": [{ kind: "doc", title: "What a SIP is", sub: "Guide · Mutual funds", to: "/learn/what-is-a-sip" }] };
const learnAnswer = (p: string) => { const q = new URL(p, "http://x").searchParams.get("q") || ""; return q in LEARN ? Promise.resolve({ results: LEARN[q] }) : new Promise(() => undefined); };

vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  useSearchIndex: () => ({ data: INDEX, isLoading: false, isError: false, isPending: false }),
  useSearchQuotes: () => ({ data: undefined }), useSummary: () => ({ data: undefined }), prefetchStock: () => undefined,
  apiGet: async (p: string) => (p.startsWith("/api/mf/scores") ? { locked: false, total: 1, items: [{ code: 122639, symbol: null, plan: "Direct", group: null, final: 74, label: "Healthy", status: "RATED", reason: null, rank: 3, rankOf: 40 }] }
    : p.startsWith("/api/indices") ? { items: [], key: [], asOf: null, live: false, marketOpen: false }
    : p.startsWith("/api/learn") ? learnAnswer(p) : { items: [] }),
}));
vi.mock("../../lib/screener", () => ({ useUniverse: () => ({ data: UNI }) }));
vi.mock("../../lib/premium", () => ({ useGold: () => gold.on }));
vi.mock("../../lib/mf", async (orig) => ({ ...(await orig<typeof import("../../lib/mf")>()), mfGet: async () => FUNDS }));
vi.mock("../../lib/etf", async (orig) => ({ ...(await orig<typeof import("../../lib/etf")>()), etfGet: async () => ({ items: [], total: 0, categories: [] }) }));

/** Task #702: the member's plan, when a test needs one (null: a panel drawn without the site's frame, as in the other tests). */
const site: { ui: { has: (g: Gate) => boolean; upgrade: ReturnType<typeof vi.fn>; toast: ReturnType<typeof vi.fn> } | null } = { ui: null };
vi.mock("../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../lib/ui")>()), useUIMaybe: () => site.ui }));

import { SearchOverlay } from "./SearchOverlay";
import { passes, type Gate } from "../../lib/ui";
import { tierOf, type PlanKey } from "../../lib/auth";
import { watch } from "../../lib/watchlist";
import { Range52 } from "./gspParts";

beforeEach(() => { gold.on = false; site.ui = null; watch.reset(); localStorage.clear(); });
afterEach(cleanup);
Element.prototype.scrollIntoView = function () { /* jsdom has none */ };
function Where() { return <i data-testid="where">{useLocation().pathname + useLocation().search}</i>; }
const onClose = vi.fn();
const open = (startTab: "all" | "pages" = "all") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={["/dashboard"]}><Where /><Routes><Route path="*" element={<SearchOverlay open onClose={onClose} startTab={startTab} />} /></Routes></MemoryRouter>
  </QueryClientProvider>);
const typeQ = async (c: HTMLElement, v: string) => { fireEvent.change(c.querySelector(".gsp-q")!, { target: { value: v } }); await act(async () => { await new Promise((r) => setTimeout(r, 220)); }); };
const sec = (c: HTMLElement, name: string) => [...c.querySelectorAll(".gsp-sec")].find((s) => s.getAttribute("aria-label") === name);

describe("task #750: the search panel", () => {
  it("has the pack's seven tabs and a Global tab marked Soon; Ctrl / opens Learn & pages", () => {
    const { container } = open("pages");
    expect([...container.querySelectorAll(".gsp-tab")].map((t) => t.textContent)).toEqual(["All", "Stocks", "Mutual funds", "ETFs", "Indices", "News", "Learn & pages", "Global Soon"]);
    expect(screen.getByRole("tab", { name: /Learn & pages/ }).getAttribute("aria-selected")).toBe("true");
    expect((container.querySelector(".gs-q, .gsp-q") as HTMLInputElement).placeholder).toBe("Company, ticker, fund, ETF, index or page");
    expect(container.querySelector(".t-gl")!.hasAttribute("disabled")).toBe(true);
  });

  it("the footer keys, the count of companies and the disclaimer; no advice words anywhere", () => {
    const { container } = open();
    const foot = container.querySelector(".gsp-foot")!.textContent!;
    expect(foot).toContain("↑↓ move"); expect(foot).toContain("Enter open"); expect(foot).toContain("Tab next type"); expect(foot).toContain("Esc clear · close");
    expect(foot).toContain("Search 4 companies");
    expect(container.querySelector(".gsp-disc")!.textContent).toBe("Information only, not advice.");
    for (const bad of [/\bbuy\b/i, /\bsell\b/i, /\btarget\b/i, /\bbest\b/i]) expect(container.textContent).not.toMatch(bad);
  });

  it("'hdfc': Companies first, HDFC Bank on top with its live price, the tab counts, and Enter opens its report", async () => {
    const { container } = open();
    await typeQ(container, "hdfc");
    const s = sec(container, "Companies")!;
    const rows = [...s.querySelectorAll(".gsp-row")];
    expect(rows[0].querySelector(".nm")!.textContent).toBe("HDFC Bank Ltd");
    expect(rows[0].querySelector(".gsp-px b")!.textContent).toBe("₹877.50");
    expect(rows[0].querySelector("mark")!.textContent).toBe("HDFC");
    expect(screen.getByRole("tab", { name: /Stocks/ }).textContent).toBe("Stocks2");
    fireEvent.keyDown(container.querySelector(".gsp-q")!, { key: "Enter" });
    expect(screen.getByTestId("where").textContent).toBe("/stocks/HDFCBANK");
  });

  it("a visitor sees a lock where Prism and the trends are (D-04: Gold only until the team decides); Gold sees the ring and its word", async () => {
    const a = open();
    await typeQ(a.container, "hdfc bank");
    const row = a.container.querySelector(".gsp-row.t-stock")!;
    expect(row.querySelector(".c-f.lock")!.textContent).toBe("Sign in to see");
    expect(row.querySelector(".gsp-ring")).toBeNull();
    cleanup();
    gold.on = true;
    const b = open();
    await typeQ(b.container, "hdfc bank");
    const r2 = b.container.querySelector(".gsp-row.t-stock")!;
    expect(r2.querySelector(".c-f .gsp-ring b")!.textContent).toBe("72");
    expect(r2.querySelector(".c-f .rw")!.textContent).toBe("Healthy");
    expect(r2.querySelector(".c-st .gsp-tsr b")!.textContent).toBe("+34");
    expect(r2.getAttribute("aria-label")).toContain("Prism Fundamental 72 Healthy");
  });

  it("'bank': the Browse chip names the industry and its count; it filters the Stocks tab", async () => {
    const { container } = open();
    await typeQ(container, "bank");
    const chip = container.querySelector(".gsp-intent .gsp-chip")!;
    expect(chip.textContent).toBe("Banks · 2 companies →");
    fireEvent.click(chip);
    expect(screen.getByRole("tab", { name: /Stocks/ }).getAttribute("aria-selected")).toBe("true");
    expect([...container.querySelectorAll(".gsp-row .nm")].map((e) => e.textContent)).toEqual(["HDFC Bank Ltd", "ICICI Bank Ltd"]);
    expect(container.querySelector(".gsp-toast")!.textContent).toBe("Showing Banks companies — clear the filter to see all");
  });

  it("task #287 in the new panel: a fund's score has its own column (Gold), not glued to its name", async () => {
    gold.on = true;
    const { container } = open();
    await typeQ(container, "parag flexi");
    await act(async () => { await new Promise((r) => setTimeout(r, 30)); });
    const row = container.querySelector(".gsp-row.t-fund")!;
    expect(row.querySelector(".nm")!.textContent).toBe("Parag Parikh Flexi Cap Fund");
    expect(row.querySelector(".gsp-s")!.textContent).toBe("PPFAS · Flexi Cap Fund · Direct");
    expect(row.querySelector(".c-f .gsp-ring b")!.textContent).toBe("74");
  });

  it("task #499 in the new panel: nothing typed, Learn & pages lists the site's pages under their sections; typed, Enter opens the first", async () => {
    const { container } = open("pages");
    const heads = [...container.querySelectorAll(".gsp-sec .gsp-h > span:first-child")].map((h) => h.textContent);
    expect(heads.length).toBeGreaterThan(5);
    expect(container.querySelectorAll(".gsp-row").length).toBeGreaterThan(30);
    await typeQ(container, "xirr");
    expect(container.querySelector(".gsp-row.act .nm")!.textContent).toBe("XIRR calculator");
    fireEvent.keyDown(container.querySelector(".gsp-q")!, { key: "Enter" });
    expect(screen.getByTestId("where").textContent).toBe("/xirr-calculator");
  });

  it("task #660 (27 Dec 2026, M): \"sip calculator\" opens with the calculator, so nothing says that funds come first", async () => {
    const { container } = open();
    await typeQ(container, "sip calculator");
    expect(container.querySelector(".gsp-row.act .nm")!.textContent).toBe("SIP calculator");
    expect(container.querySelector(".gsp-intent")).toBeNull();
  });

  it("keys: arrows move and wrap, Tab moves to the next type, Esc clears and then closes", async () => {
    onClose.mockClear();
    const { container } = open();
    const q = container.querySelector(".gsp-q")!;
    await typeQ(container, "hdfc");
    fireEvent.keyDown(q, { key: "ArrowDown" });
    expect(q.getAttribute("aria-activedescendant")).toBe("gsp-o-1");
    fireEvent.keyDown(q, { key: "ArrowUp" }); fireEvent.keyDown(q, { key: "ArrowUp" });
    expect(container.querySelector(".gsp-row.act")).toBe(container.querySelector(`#${q.getAttribute("aria-activedescendant")}`));
    fireEvent.keyDown(q, { key: "Tab" });
    expect(screen.getByRole("tab", { name: /Stocks/ }).getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(q, { key: "Escape" });
    expect((q as HTMLInputElement).value).toBe("");
    expect(onClose).not.toHaveBeenCalled();
    fireEvent.keyDown(q, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("remembers a search on open (Recent searches, at most 6) and marks the page so the phone's header and bottom bar step aside", async () => {
    const { container, unmount } = open();
    expect(document.documentElement.hasAttribute("data-gsp-open")).toBe(true);
    await typeQ(container, "tcs");
    fireEvent.keyDown(container.querySelector(".gsp-q")!, { key: "Enter" });
    expect(JSON.parse(localStorage.getItem("flsearch-recentq")!)).toEqual(["tcs"]);
    unmount();
    expect(document.documentElement.hasAttribute("data-gsp-open")).toBe(false);
    const css = readFileSync(join(process.cwd(), "src/styles/gsp750.css"), "utf8");
    expect(css).toContain("html[data-gsp-open] :is(header.flh, nav.ma-hub, button.ma-fab, nav.flh-bb, section.ck-banner, div.ma-scrim) { display: none !important; }");
  });

  it("Ctrl K opens All and Ctrl / opens Learn & pages wherever the focus is (the layout's one listener)", () => {
    const layout = readFileSync(join(__dirname, "..", "Layout.tsx"), "utf8");
    expect(layout).toContain('if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openSearch("all"); }');
    expect(layout).toContain('else if ((e.ctrlKey || e.metaKey) && (e.key === "/" || e.code === "Slash")) { e.preventDefault(); openSearch("pages"); }');
  });
});

describe("task #750: a slow answer never shows the last query's guides under the new one", () => {
  it("'sip' lists its guide; then 'relaince' (the Learn search still loading) does not keep it", async () => {
    const { container } = open("pages");   // Learn & pages: every page and guide, not the All tab's first three
    await typeQ(container, "sip");
    await act(async () => { await new Promise((r) => setTimeout(r, 50)); });
    expect(container.textContent).toContain("What a SIP is");
    await typeQ(container, "relaince");
    await act(async () => { await new Promise((r) => setTimeout(r, 50)); });
    expect(container.textContent).not.toContain("What a SIP is");
  });
});

describe("task #750: the 52-week range takes in today's price", () => {
  it("a price above the stored high is the new high, at 52W high; one inside the range is unchanged", () => {
    const { container, unmount } = render(<Range52 lo={701} hi={1514.8} v={1550.4} />);
    expect(container.textContent).toContain("At 52W high");
    expect(container.textContent).toContain("High ₹1,550.40");
    expect(container.textContent).not.toContain("1,514.80");
    unmount();
    const r2 = render(<Range52 lo={668.9} hi={1006.3} v={877.5} />);
    expect(r2.container.textContent).toContain("12.8% below high");
    expect(r2.container.textContent).toContain("High ₹1,006.30");
  });
});

describe("follow-up of task #879: what a screen reader is told of the panel", () => {
  const ids = (c: HTMLElement) => (c.querySelector(".gsp-q")!.getAttribute("aria-controls") || "").split(" ");
  it("each section's rows are a listbox named after it, holding choices only; the search box names every one of them", async () => {
    const { container: c } = open();
    await typeQ(c, "hdfc");
    const lists = [...c.querySelectorAll('[role="listbox"]')];
    expect(lists.length).toBeGreaterThan(0);
    expect(ids(c)).toEqual(lists.map((l) => l.id));
    expect(lists[0].getAttribute("aria-label")).toBe("Companies");
    for (const l of lists) for (const x of l.children) expect(x.getAttribute("role")).toBe("option");
    expect([...c.querySelectorAll('[role="option"]')].every((o) => o.closest('[role="listbox"]'))).toBe(true);
    const on = c.querySelector(".gsp-q")!.getAttribute("aria-activedescendant")!;
    expect(c.querySelector("#" + on)!.closest('[role="listbox"]')).toBeTruthy();
  });
  it("the star stays a button on every row: the keyboard and a screen reader reach it there, also where the panel has no details beside it", async () => {
    const { container: c } = open();
    await typeQ(c, "hdfc");
    const stars = [...c.querySelectorAll<HTMLButtonElement>(".gsp-row .gsp-rstar")];
    expect(stars.length).toBe(c.querySelectorAll(".gsp-row.t-stock").length);
    for (const b of stars) { expect(b.tagName).toBe("BUTTON"); expect(b.tabIndex).toBe(0); expect(b.getAttribute("aria-label")).toMatch(/^Add .+ to watchlist$/); }
    fireEvent.click(stars[0]);
    expect(screen.getByTestId("where").textContent).toBe("/dashboard");      // the star never opens the company
    expect(c.querySelector(".gsp-row .gsp-rstar")!.getAttribute("aria-pressed")).toBe("true");
  });
  it("everything in the tab list is a tab, the coming one switched off; with nothing found the box names no list that is not there", async () => {
    const { container: c } = open();
    for (const x of c.querySelector('[role="tablist"]')!.children) expect(x.getAttribute("role")).toBe("tab");
    expect((c.querySelector(".t-gl") as HTMLButtonElement).disabled).toBe(true);
    await typeQ(c, "zzzq");
    expect(c.querySelector('[role="listbox"]')).toBeNull();
    for (const id of ids(c)) expect(c.querySelector("#" + id)).toBeTruthy();
  });
});

describe("the star asks the member's plan first (task #702)", () => {
  const as = (key: PlanKey) => { site.ui = { has: (g) => passes(g, tierOf(key), key), upgrade: vi.fn(), toast: vi.fn() }; onClose.mockClear(); return site.ui; };
  const star = async () => { const { container: c } = open(); await typeQ(c, "hdfc"); fireEvent.click(c.querySelector<HTMLButtonElement>(".gsp-row.t-stock .gsp-rstar")!); return c; };

  it("a Mutual Fund + ETF member hears which plans have watchlists: nothing is added, and the panel makes way", async () => {
    const ui = as("mfetf"), c = await star();
    expect(ui.upgrade).toHaveBeenCalledWith("equity", "Watchlists are part of the Equity Portfolio, Combined, Gold and Platinum plans.");
    expect(watch.total()).toBe(0);
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(c.querySelector(".gsp-toast")!.textContent).toBe("");
  });

  it("an Equity Portfolio member adds the company, until the plan's 30 are kept", async () => {
    let ui = as("equity"); await star();
    expect(watch.total()).toBe(1); expect(ui.upgrade).not.toHaveBeenCalled(); expect(onClose).not.toHaveBeenCalled();
    cleanup(); watch.reset(); watch.seed(Array.from({ length: 30 }, (_, i) => `S${i}`));
    ui = as("equity"); await star();
    expect(watch.total()).toBe(30); expect(ui.upgrade).toHaveBeenCalledWith("gold", "Your plan keeps up to 30 stocks; Gold and Platinum keep up to 1,000.");
  });
});
