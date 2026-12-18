// @vitest-environment jsdom
// Bulk & Block Deals: the helpers of lib/deals.ts (address <-> filters, request paths, the count line, the links) and the old addresses. Since task #727
// the deals are the Bulk & block deals desk of News & filings (/news?desk=deals; newsFilings/deals727.test.tsx tests the desk itself); /deals and
// /ipo?view=deals open it with every filter kept.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { countLine, csvPath, dealsHref, dealsRedirectTo, filtersFromParams, listPath, NO_FILTERS, paramsFromFilters, summaryPath } from "../lib/deals";

const TOT = { deals: 10, trades: 8, alsoListedAsBulk: 2, buyCr: 595.33, sellCr: 874.98, days: 3,
  byKind: { bulk: { trades: 5, buyCr: 94.3, sellCr: 95.36 }, block: { trades: 3, buyCr: 501.19, sellCr: 779.63 }, short: { deals: 3, qty: 375000 } } };
import { DealsRedirect } from "./Deals";

afterEach(() => { cleanup(); });
function Where() { const l = useLocation(); return <output data-testid="where">{l.pathname + l.search}</output>; }
const page = (url: string) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[url]}>
  <Routes><Route path="/deals" element={<DealsRedirect />} /><Route path="/markets/block-bulk-deals" element={<Where />} /></Routes></MemoryRouter></QueryClientProvider>);
const where = () => screen.getByTestId("where").textContent!;

describe("lib/deals: the address and the requests", () => {
  it("defaults are left out of the address; every filter round-trips", () => {
    expect(paramsFromFilters(NO_FILTERS)).toEqual({});   // task #751 E1: the deals' own page, no desk
    const f = { ...NO_FILTERS, side: "sell" as const, kind: "block" as const, period: "custom" as const, from: "2026-11-01", to: "2026-11-27", q: "igil", min: "25", sort: "day" as const, dir: "asc" as const, page: 2, client: "SBI MUTUAL FUND" };
    expect(filtersFromParams(new URLSearchParams(paramsFromFilters(f)))).toEqual(f);
    expect(filtersFromParams(new URLSearchParams("period=custom&sort=bogus&page=-3"))).toEqual(NO_FILTERS);   // nonsense falls back to the defaults
  });
  it("the list, summary and CSV requests carry the filters", () => {
    const f = { ...NO_FILTERS, side: "buy" as const, period: "30d" as const, q: "graviton", min: "10" };
    expect(listPath(f)).toBe("/api/deals?days=30&kind=all&side=buy&q=graviton&min_cr=10&sort=value&dir=desc&page=1");
    expect(summaryPath(f)).toBe("/api/deals/summary?days=30&side=buy&q=graviton");
    expect(csvPath({ ...f, page: 4 })).toBe("/api/deals?days=30&kind=all&side=buy&q=graviton&min_cr=10&sort=value&dir=desc&page=1&format=csv");
    expect(listPath({ ...NO_FILTERS, period: "custom", from: "2026-11-01", to: "2026-11-05" })).toContain("from=2026-11-01&to=2026-11-05");
  });
  it("the count line says how many trades remain once the twins are removed", () => {
    expect(countLine(TOT)).toBe("10 deals (8 trades after removing block deals also listed as bulk)");
    expect(countLine({ ...TOT, deals: 1, trades: 1, alsoListedAsBulk: 0 })).toBe("1 deal");
  });
});

describe("tasks #727 and #751 E1: the deals moved to News & filings, then to their own Markets page; every old link still opens them", () => {
  it("links to the deals are /markets/block-bulk-deals with their filters (company pages, IPO reports)", () => {
    expect(dealsHref()).toBe("/markets/block-bulk-deals");
    expect(dealsHref({ q: "IGIL", period: "1y" })).toBe("/markets/block-bulk-deals?q=IGIL&period=1y");
    expect(dealsHref({ client: "SBI MUTUAL FUND" })).toBe("/markets/block-bulk-deals?client=SBI+MUTUAL+FUND");
  });
  it("the old addresses keep every filter but `view` and `desk`", () => {
    expect(dealsRedirectTo("?view=deals&q=MPHASIS&period=30d")).toBe("/markets/block-bulk-deals?q=MPHASIS&period=30d");
    expect(dealsRedirectTo("?desk=deals&q=MPHASIS&period=30d")).toBe("/markets/block-bulk-deals?q=MPHASIS&period=30d");   // task #751: /news?desk=deals
    expect(dealsRedirectTo("?view=deals")).toBe("/markets/block-bulk-deals");
    expect(dealsRedirectTo("")).toBe("/markets/block-bulk-deals");
    expect(filtersFromParams(new URLSearchParams(dealsRedirectTo("?view=deals&client=GRAVITON+RESEARCH+CAPITAL+LLP&side=buy").split("?")[1])))
      .toEqual({ ...NO_FILTERS, client: "GRAVITON RESEARCH CAPITAL LLP", side: "buy" });
  });
  it("/deals redirects to the deals page with its parameters", () => {
    page("/deals?side=buy");
    expect(where()).toBe("/markets/block-bulk-deals?side=buy");
  });
  it("the change since the deal can be sorted (the pack's table): it is a sort the address keeps and the request sends", () => {
    const f = filtersFromParams(new URLSearchParams("desk=deals&sort=since&dir=asc"));
    expect(f.sort).toBe("since");
    expect(listPath(f)).toContain("sort=since&dir=asc");
  });
});
