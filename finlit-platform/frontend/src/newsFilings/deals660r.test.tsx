// @vitest-environment jsdom
// Task #660 part R, deals desk (/markets/block-bulk-deals): 27-d2 (the anchor lock-in table shows the first 20, soonest first, then "Show all N"), 27-i3 (the
// shared i on "Anchor lock-in ends ahead") and 27-ph2 (on a phone the table's sort headers and links are tall enough to tap).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Deal, DealList, DealSummary } from "../lib/deals";
import { InfoProvider } from "../components/Info";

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
const LOCKINS = vi.hoisted(() => Array.from({ length: 58 }, (_, i) => ({ id: 100 + i, symbol: `CO${i}`, name: `Company ${i}`, date: new Date(Date.UTC(2026, 11, 18 + Math.floor(i / 4))).toISOString().slice(0, 10),
  what: "Anchor lock-in ends (rest)", recent: null })));
vi.mock("../lib/deals", async (orig) => ({
  ...(await orig<typeof import("../lib/deals")>()),
  useDealList: () => ({ data: LIST, isLoading: false, isError: false }),
  useDealSummary: () => ({ data: SUM, isLoading: false, isError: false }),
  useIpoDeals: () => ({ data: { byId: {}, historyFrom: "2026-11-21", coverage: COV, lockinsAhead: LOCKINS }, isLoading: false, isError: false }),
  useClientDeals: () => ({ data: undefined, isLoading: true, isError: false }),
}));
vi.mock("../components/DealFollow", () => ({ DealFollow: () => null }));
import { DealsDesk } from "./DealsDesk";

afterEach(cleanup);
const page = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/markets/block-bulk-deals"]}>
  <InfoProvider><Routes><Route path="/markets/block-bulk-deals" element={<DealsDesk />} /></Routes></InfoProvider></MemoryRouter></QueryClientProvider>);

describe("task #660 R: the anchor lock-ins and the deals table", () => {
  it("27-d2: the first 20 lock-ins, then Show all 58 and back", () => {
    page();
    const sec = document.getElementById("fn-lk-h")!.closest("section")!;
    const rows = () => sec.querySelectorAll("table tbody tr").length;
    expect(rows()).toBe(20);
    expect(sec.textContent).toContain("The first 20 of 58, soonest first");
    const more = within(sec).getByRole("button", { name: "Show all 58" });
    expect(more.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(more);
    expect(rows()).toBe(58);
    fireEvent.click(within(sec).getByRole("button", { name: "Show the first 20 only" }));
    expect(rows()).toBe(20);
  });
  it("27-i3: 'Anchor lock-in ends ahead' carries the shared i with the row's words", () => {
    page();
    fireEvent.click(within(document.getElementById("fn-lk-h")!).getByRole("button", { name: "What is Anchor lock-in ends?" }));
    expect(screen.getByRole("tooltip").textContent).toContain("Date when big early investors may sell their IPO shares.");
  });
  it("27-ph2 / 27-5: sort headers are 40 px to tap, and on a phone the table's links are at least 24 px tall", () => {
    const c = readFileSync(resolve(process.cwd(), "src/newsFilings/news-filings.css"), "utf8");
    expect(c).toMatch(/\.fn-root \.fn-dt2 th \.fn-sorth \{ min-height: 40px; margin-block: -11px; \}/);
    expect(c).toMatch(/\.fn-dt2 \.fn-symb, \.fn-root \.fn-dt2 td > \.fn-lnk:not\(\.fn-clb\) \{[^}]*min-height: 24px/);
  });
});
