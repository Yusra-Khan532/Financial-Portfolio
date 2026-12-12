// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), ETF list item 2, the team's words: "The date appears only in the line above the
// table ('Prices are NSE closes of 11 Dec 2026'). Add it to the column itself: Header: 'Price (11 Dec)' when all rows share the date. Under each
// price, a small grey date when a row's date differs (suspended or thinly traded ETFs)." Live on 12 Dec: 367 ETFs closed on 11 Dec, MSCIADD on 10 Dec.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { priceHead, staleDate, type EtfItem, type EtfList as ListOut } from "../lib/etf";

vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
const listed: { data: ListOut | undefined } = { data: undefined };
vi.mock("../lib/etf", async (orig) => ({ ...(await orig<typeof import("../lib/etf")>()), useEtfList: () => ({ data: listed.data, isLoading: false, isError: false, isFetching: false, refetch: () => undefined }) }));
import { EtfListPage } from "./List";

afterEach(() => { cleanup(); try { localStorage.clear(); } catch { /* jsdom */ } });
const base = {
  isin: "INF000000000", fundHouse: "Test AMC", category: "nifty50", categoryLabel: "Nifty 50", assetClass: "equity", previousClose: 100, volume: 1000, ret1m: 1, ret6m: 2, ret3y: 3,
  cagr3y: 1, cagr5y: 2, vol1y: 10, mdd1y: -5, mdd3y: -9, mdd5y: -12, high52: 120, low52: 90, from52: -5, rangeFrom: "2025-12-11", firstDate: "2010-01-01", points: 2000, breakDate: null,
  nav: 100, navDate: "2026-12-11", premiumWide: false, rank: 1, hot: true, changePct: 0.5, ret1y: 5, ret5y: 40, avgTurnover: 5e9, premium: 0.1, why: {}, ter: 0.2, terDate: "2026-11-30",
};
const item = (o: Partial<EtfItem>): EtfItem => ({ ...base, symbol: "X", name: "X", price: 100, priceDate: "2026-12-11", ...o } as EtfItem);
const list = (items: EtfItem[]): ListOut => ({ items, total: items.length, universe: 368, hotCount: 100, offset: 0, limit: 40, excluded: 0, categories: [], groups: [],
  asOf: "2026-12-11", updatedAt: "2026-12-11T17:49:00Z", source: "AMFI", disclaimer: "Information only." } as unknown as ListOut);
const open = (items: EtfItem[]) => { listed.data = list(items); return render(<MemoryRouter initialEntries={["/etfs"]}><EtfListPage /></MemoryRouter>); };

describe("task #656: the price column carries its date", () => {
  it("the heading reads Price (11 Dec), the list's close", () => {
    open([item({ symbol: "NIFTYBEES", name: "Nippon India ETF Nifty 50 BeES" })]);
    const th = screen.getAllByRole("columnheader").find((h) => /^Price/.test(h.textContent || ""))!;
    expect(th.textContent).toMatch(/^Price \(11 Dec\)/);
    expect(priceHead("Price", null)).toBe("Price");
  });
  it("a row whose last close is older shows its own date under the price, grey, with the reason in its tooltip; the others show none", () => {
    open([item({ symbol: "NIFTYBEES", name: "Nippon India ETF Nifty 50 BeES" }), item({ symbol: "MSCIADD", name: "DSP MSCI India ETF", price: 21.5, priceDate: "2026-12-10" })]);
    const dates = [...document.querySelectorAll("td.etf-c-price .etf-pdate")];
    expect(dates.map((d) => d.textContent)).toEqual(["10 Dec"]);
    expect(dates[0].closest("tr")!.textContent).toContain("MSCIADD");
    expect(dates[0].getAttribute("title")).toBe("Last close on 10 Dec 2026: it did not trade on 11 Dec 2026");
    // the phone view's price under the name carries it too
    expect([...document.querySelectorAll(".etf-pricem .etf-pdate")].map((d) => d.textContent)).toEqual(["10 Dec"]);
    expect(staleDate({ priceDate: "2026-12-11" }, "2026-12-11")).toBeNull();
    expect(staleDate({ priceDate: null }, "2026-12-11")).toBeNull();
  });
});
