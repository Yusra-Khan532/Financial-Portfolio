// @vitest-environment jsdom
// Task #351 (23 Nov 2026): the ETF page as the team's "refined, mobile-ready" design. Filters in a panel on the left (Type, Category, Ranges, each with
// an (i) and a count of what is on); "Hide filters" lets the table take the width and the toggle stays in the pinned toolbar; the ETF vs Index Fund card
// is gone and its header button is gold with a crown; the table is centred with column lines, a raised pinned header and a fade while more columns are hidden.
// Task #656 moved the filters from the left panel to the shared filter bar above the table; the panel's tests now check the bar.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { EtfItem, EtfList as ListOut } from "../lib/etf";
import { resolveLink } from "../lib/pageHeader";

vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
const hdr = vi.hoisted(() => ({ links: [] as unknown[] }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title, links }: { title: string; links: unknown[] }) => { hdr.links = links; return <h1>{title}</h1>; } }));
const listed: { data: ListOut | undefined } = { data: undefined };
vi.mock("../lib/etf", async (orig) => ({ ...(await orig<typeof import("../lib/etf")>()), useEtfList: () => ({ data: listed.data, isLoading: false, isError: false, isFetching: false, refetch: () => undefined }) }));
import { EtfListPage } from "./List";

const css = readFileSync(join(__dirname, "../styles/etf351.css"), "utf8");
afterEach(() => { cleanup(); try { localStorage.clear(); } catch { /* jsdom */ } });
const item = (o: Partial<EtfItem>): EtfItem => ({ isin: "INF0", fundHouse: "A", category: "gold", categoryLabel: "Gold", assetClass: "gold", previousClose: 100, priceDate: "2026-11-20", volume: 1,
  symbol: "GOLDBEES", name: "Nippon India ETF Gold BeES", price: 102.21, changePct: -3.85, ret1y: 0.65, ret5y: 139.87, avgTurnover: 5e9, premium: 0.18, why: {}, ter: 0.81, terDate: "2026-11-20", ...o } as EtfItem);
const LIST: ListOut = { items: [item({}), item({ symbol: "SILVERBEES", name: "Nippon India Silver ETF", assetClass: "silver" })], total: 359, universe: 359, hotCount: 0, offset: 0, limit: 40, excluded: 0,
  categories: [{ key: "gold", label: "Gold", group: "gold", count: 26 }], groups: [{ key: "equity", label: "Equity", count: 261 }, { key: "gold", label: "Gold", count: 26 }],
  asOf: "2026-11-20", updatedAt: "2026-11-20T17:00:00Z", source: "AMFI", disclaimer: "Information only." };
function Where() { return <output data-testid="where">{useLocation().search}</output>; }
const open = (at = "/etfs") => { listed.data = LIST; return render(<MemoryRouter initialEntries={[at]}><EtfListPage /><Where /></MemoryRouter>); };

describe("task #351: the ETF page", () => {
  // task #656 ("Filter layout: move filters to the top"): the left panel gave way to the shared filter bar above the table; the table takes the width
  it("puts Type, Category and the ranges in the filter bar ABOVE the table (task #656; the left panel of task #351 is gone)", () => {
    open();
    const bar = document.getElementById("fbar-etfs")!, body = document.querySelector(".etf-body656")!;
    expect(bar.tagName).toBe("SECTION");
    expect(bar.compareDocumentPosition(body) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(document.querySelector(".etf-layout, aside.etf-side, #etf-filters")).toBeNull();
    expect(body.querySelector(".etf-main .etf-tw")).toBeTruthy();
    expect([...bar.querySelectorAll(".fb-dbtn .fb-dl")].map((x) => x.textContent)).toEqual(["Type", "Category"]);
    expect(within(bar).getByRole("button", { name: /More filters/ })).toBeTruthy();
  });
  it("ticking a type asks the server for that type (task #656: in the bar's Type drop-down)", () => {
    open("/etfs?q=gold");
    fireEvent.click(screen.getByRole("button", { name: /^Type/ }));
    fireEvent.click(within(document.querySelector(".fb-pop")!).getByRole("checkbox", { name: /Equity/ }));
    expect(screen.getByTestId("where").textContent).toContain("asset=equity");
  });
  it("Reset clears every filter and the search, as on the other pages with the bar (task #656); the sort stays", () => {
    open("/etfs?q=gold&asset=gold&category=gold&sort=ret1y&order=asc");
    expect(screen.getAllByRole("button", { name: /^Remove / })).toHaveLength(3);          // search, type and category pills
    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    const w = screen.getByTestId("where").textContent!;
    expect(w).not.toContain("q="); expect(w).not.toContain("asset="); expect(w).not.toContain("category="); expect(w).toContain("sort=ret1y");
  });
  it("each drop-down opens from its button and closes with Done (task #656: the bar's drop-downs replace the folding groups)", () => {
    open();
    const t = screen.getByRole("button", { name: /^Category/ });
    expect(t.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(t);
    expect(t.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(within(document.querySelector(".fb-pop")!).getByRole("button", { name: "Done" }));
    expect(t.getAttribute("aria-expanded")).toBe("false");
  });
  it("Hide filters folds the bar to one line (remembered) and the table keeps the width; Filters brings it back", () => {
    open("/etfs?asset=gold");
    fireEvent.click(screen.getByRole("button", { name: /^Hide filters/ }));
    const bar = document.getElementById("fbar-etfs")!;
    expect(bar.classList.contains("fb-min")).toBe(true);
    expect(localStorage.getItem("finlit-fbar-etfs")).toBe("hidden");
    const show = within(bar).getByRole("button", { name: /^Filters \(1\)/ });
    expect(within(bar).getByRole("button", { name: "Remove Type: Gold" })).toBeTruthy();   // the pills stay in view
    fireEvent.click(show);
    expect(document.getElementById("fbar-etfs")!.classList.contains("fb-min")).toBe(false);
  });
  it("the ETF vs Index Fund card is gone; its header button stays, second, in gold (task #542 R3: no crown)", () => {
    open();
    expect(document.querySelector(".evi-promo")).toBeNull();
    expect(document.body.textContent).not.toMatch(/Pick an index such as the Nifty 50/);
    expect(hdr.links).toEqual(["/etfs/compare", { to: "/etfs/compare-index-funds", gold: true }, "/funds"]);
    expect(resolveLink({ to: "/etfs/compare-index-funds", gold: true })?.gold).toBe(true);
    const ph = readFileSync(join(__dirname, "../components/PageHeader.tsx"), "utf8");
    expect(ph).toContain('buttonClass("secondary", "sm", "ph-lk ph-gold")}>');
    expect(ph).not.toMatch(/ph-crown|name="crown"/);   // task #542 R3: the gold edge stays, the crown is gone
  });
  it("the table: numbers centred, a line between columns, the header raised and pinned, the name pinned left, 1080px at least, 680px tall, a fade at the right", () => {
    open();
    expect(css).toMatch(/\.etf-list \.etf-table \.num, \.etf-list \.etf-table thead \.num, \.etf-list \.etf-table \.etf-c-category \{ text-align: center; \}/);
    expect(css).toMatch(/\.etf-list \.etf-table th:not\(\.etf-first\), \.etf-list \.etf-table td \{ border-left: 1px solid var\(--border\); \}/);
    expect(css).toMatch(/\.etf-list \.etf-table thead th \{ height: 38px; padding: 0 14px; background: var\(--s2\)/);
    expect(css).toMatch(/\.etf-list \.etf-table \{ min-width: 1080px; \}/);
    expect(css).toMatch(/\.etf-list \.etf-tw \{ max-height: 680px;/);
    expect(css).toMatch(/height: 62px/);
    expect(css).toMatch(/\.etf-list \.etf-tw\.has-more \{/);
    fireEvent.click(screen.getByRole("checkbox", { name: "Compare Nippon India Silver ETF" }));
    expect(screen.getByText("SILVERBEES", { selector: ".etf-sub .mono" }).closest("tr")!.classList.contains("is-picked")).toBe(true);
  });
  it("pagination sits right under the table, before the notes", () => {
    open();
    const pager = screen.getByRole("navigation", { name: "Pages" }), tw = document.querySelector(".etf-tw")!, note = screen.getByText(/means the figure is not available/);
    expect(tw.compareDocumentPosition(pager) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(pager.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe("task #351, then task #656: on a phone the filters are a bottom sheet", () => {
  it("task #656: Filters opens the bar's bottom sheet with every filter, Reset and Done; Escape and Done close it", () => {
    const mm = window.matchMedia;
    window.matchMedia = ((q: string) => ({ matches: true, media: q, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia;
    try {
      open();
      expect(screen.queryByRole("dialog")).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: /^Filters/ }));
      const d = screen.getByRole("dialog", { name: "Filters, sort and columns" });
      expect(within(d).getByRole("checkbox", { name: /Equity/ })).toBeTruthy();
      expect(within(d).getByRole("button", { name: "Reset" })).toBeTruthy();
      fireEvent.click(within(d).getByRole("checkbox", { name: /Equity/ }));
      expect(screen.getByTestId("where").textContent).toContain("asset=equity");
      fireEvent.click(within(screen.getByRole("dialog", { name: "Filters, sort and columns" })).getByRole("button", { name: /^Show \d+ ETFs$/ }));
      expect(screen.queryByRole("dialog")).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: /^Filters/ }));
      fireEvent.keyDown(document, { key: "Escape" });
      expect(screen.queryByRole("dialog")).toBeNull();
    } finally { window.matchMedia = mm; }
  });
  it("task #660 (F1): each ETF is a row with its price and the day's change; Compare keeps its tick box; Columns changes the small line", () => {
    const mm = window.matchMedia;
    window.matchMedia = ((q: string) => ({ matches: true, media: q, addEventListener: () => {}, removeEventListener: () => {} })) as unknown as typeof window.matchMedia;
    try {
      open();
      const list = screen.getByRole("list", { name: "ETFs" }), row = within(list).getByRole("link", { name: /^Nippon India Silver ETF/ });
      expect(row.getAttribute("href")).toBe("/etfs/SILVERBEES"); expect(row.textContent).toMatch(/₹[\d,.]+/);
      expect(document.querySelector(".etf-table")).toBeNull();
      expect(within(list).getByRole("checkbox", { name: "Compare Nippon India Silver ETF" })).toBeTruthy();
      expect(row.textContent).not.toContain("Expense ratio");
      fireEvent.click(screen.getByRole("button", { name: "Columns" }));
      fireEvent.click(within(screen.getByRole("dialog")).getByRole("checkbox", { name: /Expense ratio/ }));
      expect(within(list).getByRole("link", { name: /^Nippon India Silver ETF/ }).textContent).toContain("Expense ratio");
    } finally { window.matchMedia = mm; }
  });
});
