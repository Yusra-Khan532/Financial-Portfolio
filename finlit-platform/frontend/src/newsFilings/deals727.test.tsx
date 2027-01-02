// @vitest-environment jsdom
// Task #727: the Bulk & block deals desk of News & filings (the pack's DealsDesk), moved from the IPO section. The pack's summary cards, filters,
// sortable table and most active shares and clients, on the site's /api/deals data; and everything the old /ipo?view=deals page had, so its links
// open the same thing: the period, short selling, the value filter, paging, a client's own card, the CSV, the empty and "today not yet" states.
// Task #751 E1 (Chinmay Jain's change spec): the same desk is the Block and Bulk Deals page of Markets, /markets/block-bulk-deals; its address has no desk.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Deal, DealList, DealSummary } from "../lib/deals";
import { listPath } from "../lib/deals";

const deal = (o: Partial<Deal>): Deal => ({
  id: 1, exchange: "NSE", kind: "block", day: "2026-11-27", symbol: "IGIL", name: "International Gemmological Inst (I) L", client: "BCP ASIA II TOPCO PTE. LTD.",
  clientKey: "BCP ASIA II TOPCO PTE LTD", side: "sell", qty: 21000000, price: 371.25, valueCr: 779.625, remarks: null, alsoBlock: false, alsoBulk: true, source: "nse-archive",
  pctEquity: 5.25, dayClose: 372, closeNow: 400, closeAt: "2026-11-28", sinceDealPct: 7.74, sinceNote: null, ...o,
});
const COV = { first_day: "2026-11-21", last_day: "2026-11-27", exchanges: ["NSE"], byKind: { bulk: ["2026-11-21", "2026-11-27"], block: ["2026-11-27", "2026-11-27"], short: ["2026-11-24", "2026-11-27"] },
  lastUpdated: "2026-11-27T13:00:00Z", historyDone: false, shorterThanPeriod: false } as DealList["coverage"];
const TOT = { deals: 10, trades: 8, alsoListedAsBulk: 2, buyCr: 595.33, sellCr: 874.98, days: 3,
  byKind: { bulk: { trades: 5, buyCr: 94.3, sellCr: 95.36 }, block: { trades: 3, buyCr: 501.19, sellCr: 779.63 }, short: { deals: 3, qty: 375000 } } };
const ROWS = [deal({}), deal({ id: 2, kind: "bulk", symbol: "ACMESOLAR", name: "ACME Solar Holdings Limited", client: "GRAVITON RESEARCH CAPITAL LLP", clientKey: "GRAVITON RESEARCH CAPITAL LLP",
  side: "buy", qty: 3512880, price: 268.43, valueCr: 94.2963, alsoBulk: false, pctEquity: null, closeNow: 270, sinceDealPct: null, sinceNote: "no stored close for the deal day to check for a split or bonus since" }),
  deal({ id: 3, kind: "bulk", symbol: "SMLT", name: "Sarthak Metals Limited", client: "NEO APEX VENTURE PRIVATE LIMITED", clientKey: "NEO APEX VENTURE PVT LTD", side: "buy", qty: 102000,
    price: 112.4, valueCr: 1.1465, alsoBulk: false, alsoBlock: true, sinceDealPct: null, sinceNote: "a split or bonus since the deal: the prices are not in the same terms" })];
let LIST: DealList = { rows: ROWS, total: 3, page: 1, size: 50, pages: 1, totals: TOT, period: { from: "2026-11-21", to: "2026-11-27", days: 7 }, coverage: COV,
  sources: { deals: { name: "NSE", url: "https://www.nseindia.com/report-detail/display-bulk-and-block-deals", what: "" } }, note: "Information only, not investment advice." };
const SUM: DealSummary = { largest: [ROWS[0]], totals: TOT, period: LIST.period, coverage: COV, sources: LIST.sources, note: LIST.note,
  activeShares: [{ symbol: "IGIL", name: "IGI", deals: 3, grossCr: 1280.8, netCr: -278.4 }], activeClients: [{ clientKey: "SBI MUTUAL FUND", client: "SBI MUTUAL FUND", deals: 1, shares: 1, grossCr: 222.75, buyCr: 222.75, sellCr: 0 }] };
const asked: string[] = [];
vi.mock("../lib/deals", async (orig) => ({
  ...(await orig<typeof import("../lib/deals")>()),
  useDealList: (f: import("../lib/deals").DealFilters) => { asked.push(listPath(f)); return { data: LIST, isLoading: false, isError: false }; },
  useDealSummary: () => ({ data: SUM, isLoading: false, isError: false }),
  useIpoDeals: () => ({ data: { byId: {}, historyFrom: "2026-11-21", coverage: COV, lockinsAhead: [
    { id: 41, symbol: "VEEGALAND", name: "Veegaland Developers", date: "2026-12-15", what: "Anchor lock-in ends (rest)", recent: { deals: 63, buyCr: 398.2, sellCr: 389.4 } },
    { id: 42, symbol: "MANIKA", name: "Manika Plastech", date: "2026-12-15", what: "Anchor lock-in ends (rest)", recent: null }] }, isLoading: false, isError: false }),
  useClientDeals: () => ({ data: { clientKey: "GRAVITON RESEARCH CAPITAL LLP", client: "GRAVITON RESEARCH CAPITAL LLP", spellings: ["GRAVITON RESEARCH CAPITAL LLP"], rows: [], buyCr: 94.3, sellCr: 94.28,
    bothSides: ["ACMESOLAR"], coverage: COV, note: "", shares: [{ symbol: "ACMESOLAR", name: "ACME", deals: 2, buyCr: 94.3, sellCr: 94.28, netCr: 0.02, bothSides: true, first: "2026-11-27", last: "2026-11-27" }] },
    isLoading: false, isError: false }),
}));
vi.mock("../components/DealFollow", () => ({ DealFollow: ({ label }: { label: string }) => <span className="bbd-fl">Alert me on new deals by {label}</span> }));
import { DealsDesk } from "./DealsDesk";

afterEach(() => { cleanup(); asked.length = 0; });
function Where() { const l = useLocation(); return <output data-testid="where">{l.pathname + l.search}</output>; }
const page = (url = "/markets/block-bulk-deals") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[url]}>
  <Routes><Route path="/markets/block-bulk-deals" element={<><DealsDesk /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
const where = () => screen.getByTestId("where").textContent!;

describe("task #727: the deals desk (pack DealsDesk) on the site's deals data", () => {
  it("the head: NSE, each trade once, the period and when the deals were updated; the CSV carries the filters", () => {
    page("/markets/block-bulk-deals?side=buy&period=30d");
    expect(document.querySelector(".fn-dhead")!.textContent).toMatch(/NSE’s bulk and block deals, each trade counted once · last 30 days · updated 27 Nov 2026/);
    const csv = screen.getByRole("link", { name: "Download CSV" }).getAttribute("href")!;
    expect(csv).toContain("/api/deals?days=30&kind=all&side=buy");
    expect(csv).toContain("format=csv");
  });

  it("the summary cards: bulk and block bought and sold with their trades, and the short-selling shares (pack DSUM)", () => {
    page();
    const cards = [...document.querySelectorAll(".fn-dsum > .fn-card")].map((c) => c.textContent);
    expect(cards[0]).toMatch(/Bulk deals.*5 trades.*Bought₹94 Cr.*Sold₹95 Cr/);
    expect(cards[1]).toMatch(/Block deals.*3 trades.*Bought₹501 Cr.*Sold₹780 Cr/);
    expect(cards[2]).toMatch(/Short selling.*3,75,000 shares.*3 reports/);
    expect(document.body.textContent).toContain("at least ₹25 Cr (₹10 Cr before 7 Dec 2025)");   // the pack's ₹10 Cr is the old rule
  });

  it("the filters change the address: side, kind (short selling kept), period; the search after a pause", () => {
    vi.useFakeTimers();
    try {
      page();
      fireEvent.click(within(screen.getByRole("group", { name: "Side" })).getByRole("button", { name: "Sell" }));
      expect(where()).toBe("/markets/block-bulk-deals?side=sell");
      fireEvent.click(within(screen.getByRole("group", { name: "Kind" })).getByRole("button", { name: "Block" }));
      expect(where()).toBe("/markets/block-bulk-deals?side=sell&kind=block");
      fireEvent.click(within(screen.getByRole("group", { name: "Period" })).getByRole("button", { name: "90 days" }));
      expect(where()).toBe("/markets/block-bulk-deals?side=sell&kind=block&period=90d");
      fireEvent.change(screen.getByRole("searchbox"), { target: { value: "graviton" } });
      act(() => { vi.advanceTimersByTime(350); });
      expect(where()).toBe("/markets/block-bulk-deals?side=sell&kind=block&period=90d&q=graviton");
    } finally { vi.useRealTimers(); }
  });

  it("the table: the pack's columns, Indian grouping, value, % of equity, close now and the change since; tags and blanks say why", () => {
    page();
    const t = document.querySelector(".fn-dt2") as HTMLElement;
    expect([...t.querySelectorAll("thead th")].map((th) => th.textContent)).toEqual(["Stock", "Date", "Client", "Side", "Qty", "Avg price", "Value ₹ Cr ↓", "% of equity", "Close now · Since deal"]);
    const [first, acme, smlt] = [...t.querySelectorAll("tbody tr")] as HTMLElement[];
    expect(within(first).getByRole("link", { name: /International Gemmological/ }).getAttribute("href")).toBe("/stocks/IGIL");
    expect(first.textContent).toContain("2,10,00,000");
    expect(first.textContent).toContain("779.63");
    expect(first.textContent).toContain("5.25%");
    expect(first.textContent).toContain("₹400.00+7.7%");
    expect(first.textContent).toContain("also in the bulk list");
    expect(acme.querySelector("[title='The company\\'s share count is not held']")).toBeTruthy();
    expect(acme.textContent).toContain("not compared");
    expect(smlt.textContent).toContain("also in the block list");
    expect(smlt.textContent).toContain("split or bonus since");
    expect(document.querySelector(".fn-note")!.textContent).toContain("a dash means the share count is not held");
  });

  it("sorting: a header sorts by it (aria-sort says so); again turns it round; the change since the deal sorts too", () => {
    page();
    const head = document.querySelector(".fn-dt2 thead") as HTMLElement;
    fireEvent.click(within(head).getByRole("button", { name: "Date" }));
    expect(where()).toBe("/markets/block-bulk-deals?sort=day");
    expect(within(head).getByRole("button", { name: "Date ↓" }).closest("th")!.getAttribute("aria-sort")).toBe("descending");
    fireEvent.click(within(head).getByRole("button", { name: "Date ↓" }));
    expect(where()).toBe("/markets/block-bulk-deals?sort=day&dir=asc");
    fireEvent.click(within(head).getByRole("button", { name: /Since deal/ }));
    expect(where()).toBe("/markets/block-bulk-deals?sort=since");
  });

  it("a stock filters the table; a client opens its own card (net per share, both sides, alerts)", () => {
    page();
    fireEvent.click(screen.getAllByRole("button", { name: "GRAVITON RESEARCH CAPITAL LLP" })[0]);
    expect(where()).toBe("/markets/block-bulk-deals?client=GRAVITON+RESEARCH+CAPITAL+LLP");
    cleanup();
    page("/markets/block-bulk-deals?client=GRAVITON+RESEARCH+CAPITAL+LLP");
    const card = screen.getByRole("region", { name: "Deals by GRAVITON RESEARCH CAPITAL LLP" });
    expect(card.textContent).toContain("Both bought and sold: ACMESOLAR");
    expect(card.textContent).toContain("Alert me on new deals by GRAVITON RESEARCH CAPITAL LLP");
    expect(asked.at(-1)).toContain("client=GRAVITON+RESEARCH+CAPITAL+LLP");
    cleanup();
    page();
    fireEvent.click(screen.getAllByRole("button", { name: "IGIL" })[0]);
    expect(where()).toBe("/markets/block-bulk-deals?q=IGIL");
  });

  it("most active shares and clients (pack ACTIVE, CLIENTS) and the anchor lock-ins moved with the deals", () => {
    page();
    expect(screen.getByText("Most active shares").parentElement!.textContent).toMatch(/IGIL₹1,281 Cr3 deals · Net −₹278.4 Cr/);
    expect(screen.getByText("Most active clients").parentElement!.textContent).toMatch(/SBI MUTUAL FUND₹223 Cr1 share/);
    const lk = screen.getByRole("region", { name: /Anchor lock-in ends ahead/ });
    expect(within(lk).getByRole("link", { name: "Veegaland Developers" }).getAttribute("href")).toBe("/ipo/41");
    fireEvent.click(within(lk).getByRole("button", { name: /63 trades: ₹398 Cr bought, ₹389 Cr sold/ }));
    expect(where()).toBe("/markets/block-bulk-deals?period=30d&q=VEEGALAND");
    expect(lk.textContent).toContain("None");
  });

  it("empty, today-not-yet-published and short-history states say why", () => {
    const keep = LIST;
    try {
      LIST = { ...keep, rows: [], total: 0, coverage: { ...COV, shorterThanPeriod: true } };
      page("/markets/block-bulk-deals?period=1y&side=sell");
      expect(document.body.textContent).toContain("History from 21 Nov 2026");
      expect(document.body.textContent).toContain("No deals match these filters.");
      cleanup();
      LIST = { ...keep, rows: [], total: 0 };
      page("/markets/block-bulk-deals?period=1d");
      expect(document.body.textContent).toContain("No deals are held for today yet");
      fireEvent.click(screen.getByRole("button", { name: /latest day held/ }));
      expect(where()).toBe("/markets/block-bulk-deals?period=custom&from=2026-11-27&to=2026-11-27");
    } finally { LIST = keep; }
  });

  it("paging: 50 a page, Previous and Next keep the filters", () => {
    const keep = LIST;
    try {
      LIST = { ...keep, total: 120, pages: 3 };
      page("/markets/block-bulk-deals?side=buy");
      expect(document.querySelector(".fn-pager")!.textContent).toContain("Page 1 of 3 · 120 rows");
      fireEvent.click(screen.getByRole("button", { name: "Next →" }));
      expect(where()).toBe("/markets/block-bulk-deals?side=buy&page=2");
    } finally { LIST = keep; }
  });

  it("describes, never advises", () => {
    page();
    expect(document.body.textContent).not.toMatch(/\b(should|recommend|smart money|follow this investor|target price|top pick|buy now|sell now)\b/i);
  });
});
