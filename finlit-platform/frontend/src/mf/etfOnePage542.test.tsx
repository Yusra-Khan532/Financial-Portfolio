// @vitest-environment jsdom
// Task #542, item 14 (M14, 5 Dec 2026): "One ETF page. An ETF opens at /funds/:id and at /etfs/:symbol with different layouts. Keep /etfs/:symbol;
// redirect the other." AMFI files every ETF as a scheme too (NIFTYBEES is scheme 140084), so the fund page opened it with the fund layout. The fund API
// now names the ETF's exchange symbol (etfSymbol, matched by ISIN); the fund page then opens /etfs/<symbol>, keeping the query string and the hash.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UIProvider } from "../lib/ui";
import { etfAddress } from "../lib/mf";

const detail = vi.hoisted(() => ({ value: null as null | Record<string, unknown> }));
vi.mock("../lib/mf", async (orig) => ({ ...(await orig<typeof import("../lib/mf")>()),
  useFundDetail: () => ({ data: detail.value, isLoading: !detail.value, error: null, refetch: () => {} }),
  useFundFacts: () => ({ data: undefined, isLoading: true }), useFundPortfolio: () => ({ data: undefined, isLoading: true }) }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));

const { FundReportPage: FundDetailPage } = await import("./report/FundReport");   // task #546: the scheme report

function Where() { const l = useLocation(); return <output data-testid="at">{l.pathname + l.search + l.hash}</output>; }
const draw = (at: string) => render(
  <MemoryRouter initialEntries={[at]}><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><UIProvider>
    <Routes><Route path="/funds/:id" element={<FundDetailPage />} /><Route path="/etfs/:symbol" element={<p>ETF page</p>} /></Routes><Where />
  </UIProvider></QueryClientProvider></MemoryRouter>);

beforeEach(() => { vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 200, headers: { "content-type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); detail.value = null; });

describe("task #542 item 14: one ETF page", () => {
  it("an ETF's fund address opens /etfs/<symbol>, the query string and the hash kept", () => {
    detail.value = { code: 140084, name: "Nippon India ETF Nifty 50 BeES", category: "Other Scheme - Other ETFs", etfSymbol: "NIFTYBEES" };
    draw("/funds/140084?range=3Y#fd-chart");
    expect(screen.getByTestId("at").textContent).toBe("/etfs/NIFTYBEES?range=3Y#fd-chart");
    expect(screen.getByText("ETF page")).toBeTruthy();
  });
  it("a mutual fund (no ETF symbol) stays on its fund page", () => {
    detail.value = null;   // still loading: the skeleton, at the same address
    draw("/funds/122639");
    expect(screen.getByTestId("at").textContent).toBe("/funds/122639");
  });
  it("the address helper encodes the symbol (M&M style symbols stay one path part)", () => {
    expect(etfAddress("NIFTYBEES")).toBe("/etfs/NIFTYBEES");
    expect(etfAddress("A&B", "?x=1", "#h")).toBe("/etfs/A%26B?x=1#h");
  });
});
