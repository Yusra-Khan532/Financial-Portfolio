// @vitest-environment jsdom
// Task #751 E1 (Chinmay Jain, 16 Dec 2026, the change spec: "Move bulk and block deals out of News and filings into a new Markets page"):
// "Block and Bulk Deals" at /markets/block-bulk-deals, in the Markets menu with that name; it shows the card News & filings had (bulk against block,
// bought and sold, Largest this week) from the same request, and the full list its "All N →" opened (the deals desk, tested in deals727/deals660r);
// News & filings no longer draws the card or the desk, and every old address of the deals (/news?desk=deals, /deals, /ipo?view=deals) leads here.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

const S = vi.hoisted(() => ({ asked: [] as unknown[] }));
const SUM = {
  totals: { deals: 10, trades: 8, alsoListedAsBulk: 2, buyCr: 595.33, sellCr: 874.98, days: 7,
    byKind: { bulk: { trades: 5, buyCr: 94.3, sellCr: 95.36 }, block: { trades: 3, buyCr: 501.19, sellCr: 779.63 }, short: { deals: 3, qty: 375000 } } },
  largest: [
    { id: 1, symbol: "MPHASIS", client: "BC ASIA INVESTMENTS", side: "sell", valueCr: 779.63 },
    { id: 2, symbol: "IGIL", client: null, side: "buy", valueCr: 501.19 },
    { id: 3, symbol: "VEEGALAND", client: "GRAVITON RESEARCH CAPITAL LLP", side: "buy", valueCr: 41.2 },
    { id: 4, symbol: "NOTSHOWN", client: "X", side: "buy", valueCr: 1 },
  ],
  coverage: { lastUpdated: "2026-12-17T13:20:00Z" }, period: {}, sources: {}, note: "",
};
vi.mock("../lib/deals", async (orig) => ({ ...(await orig<typeof import("../lib/deals")>()),
  useDealSummary: (f: unknown) => { S.asked.push(f); return { data: SUM, isLoading: false, isError: false }; } }));
vi.mock("../newsFilings/DealsDesk", async (orig) => ({ ...(await orig<typeof import("../newsFilings/DealsDesk")>()),
  DealsDesk: () => <section><h2 id="fn-dl-h">Bulk &amp; block deals</h2><p data-testid="desk">the full list</p></section> }));

const { BlockBulkDealsPage } = await import("./BlockBulkDeals");
const { NewsFilingsPage } = await import("../newsFilings/NewsFilingsPage");
const { NO_FILTERS } = await import("../lib/deals");
const { MENU } = await import("../lib/nav");

function Where() { const l = useLocation(); return <output data-testid="where">{l.pathname + l.search}</output>; }
const page = (url = "/markets/block-bulk-deals") => render(<MemoryRouter initialEntries={[url]}><Routes>
  <Route path="/markets/block-bulk-deals" element={<><BlockBulkDealsPage /><Where /></>} />
  <Route path="/news" element={<NewsFilingsPage />} /></Routes></MemoryRouter>);
Element.prototype.scrollIntoView = () => {};
afterEach(() => { cleanup(); S.asked.length = 0; });
const src = (p: string) => readFileSync(join(__dirname, "..", p), "utf8");
const code = (p: string) => src(p).replace(/\/\/.*$/gm, "");   // without the comments

describe("task #751 E1: the Block and Bulk Deals page", () => {
  it("is named exactly so, under Markets, with the card and the full list, and the disclaimer", () => {
    page();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Block and Bulk Deals");
    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(crumbs.textContent).toBe("Home›Markets›Block and Bulk Deals");
    expect(within(crumbs).getByRole("link", { name: "Markets" }).getAttribute("href")).toBe("/markets");
    expect(screen.getByTestId("desk")).toBeTruthy();
    expect(document.body.textContent).toContain("Deals as NSE published them. Information only, not investment advice.");
  });
  it("the card's figures are the News card's: the same request (the last 7 days, no filters), bulk and block with bought and sold, the largest three", () => {
    const { container } = page();
    expect(S.asked).toContainEqual(NO_FILTERS);
    const card = container.querySelector(".bbd751-snap") as HTMLElement;
    expect(card.textContent).toContain("Bulk deals5 trades");
    expect(card.textContent).toContain("Bought ₹94 CrSold ₹95 Cr");
    expect(card.textContent).toContain("Block deals3 trades");
    expect(card.textContent).toContain("Bought ₹501 CrSold ₹780 Cr");
    const largest = within(card.querySelector(".bbd751-largest") as HTMLElement).getAllByRole("button");
    expect(largest.map((b) => b.textContent)).toEqual(["SellMPHASISBC ASIA INVESTMENTS₹780 Cr", "BuyIGILClient not published₹501 Cr", "BuyVEEGALANDGRAVITON RESEARCH CAPITAL LLP₹41 Cr"]);
    expect(within(card).getByRole("button", { name: "All 8 →" })).toBeTruthy();
  });
  it("a largest deal shows that stock's deals in the list below (its address says so, so it can be shared)", () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: /IGIL/ }));
    expect(screen.getByTestId("where").textContent).toBe("/markets/block-bulk-deals?q=IGIL");
  });
  it("is in the Markets menu with that exact name, and routed in App.tsx", () => {
    const m = MENU.find((g) => g.id === "markets")!.items.find((i) => i.to === "/markets/block-bulk-deals")!;
    expect(m.label).toBe("Block and Bulk Deals");
    expect(src("App.tsx")).toContain('<Route path="markets/block-bulk-deals" element={<BlockBulkDealsPage />} />');
  });
});

describe("task #751 E1: News & filings without the deals", () => {
  it("/news?desk=deals opens the new page with its filters", () => {
    page("/news?desk=deals&q=MPHASIS&period=30d");
    expect(screen.getByTestId("where").textContent).toBe("/markets/block-bulk-deals?q=MPHASIS&period=30d");
  });
  it("the rail no longer has the card, the page no longer draws the desk, and the lead no longer says the deals live there", () => {
    const pg = code("newsFilings/NewsFilingsPage.tsx");   // task #752: the new page has no rail
    expect(pg).not.toMatch(/DealsSnap|Largest this week/);
    expect(pg).not.toMatch(/<DealsDesk/);
    expect(pg).not.toContain("Bulk and block deals now live here too.");
  });
});
