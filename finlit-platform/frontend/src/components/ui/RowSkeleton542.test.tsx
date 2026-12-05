// @vitest-environment jsdom
// Task #542 (the team's dev pack 5.4.2, M9b and M25): pages that look empty while they load. Each shows row skeletons with the message inside the box,
// never an empty box, a blank tile, "…" or a zero; Reverse valuation no longer leaves "Loading RELIANCE…" under its result.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RowSkeleton } from "./index";
import { firstLoad } from "../../lib/firstLoad";

const src = (p: string) => readFileSync(join(process.cwd(), "src", p), "utf8");
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("the shared row skeleton", () => {
  it("is one box with the message inside it, then grey rows, and tells a screen reader it is busy", () => {
    const { container } = render(<RowSkeleton label="Loading the companies…" rows={4} rowHeight={30} />);
    const box = screen.getByRole("status");
    expect(box.getAttribute("aria-busy")).toBe("true");
    expect(box.firstElementChild!.textContent).toBe("Loading the companies…");
    expect(container.querySelectorAll(".ui-rows-row.skeleton")).toHaveLength(4);
    expect((container.querySelector(".ui-rows-row") as HTMLElement).style.height).toBe("30px");
  });
});

describe("a loading line belongs to the first answer only (Reverse valuation's 'Loading RELIANCE…')", () => {
  it("fetching with nothing yet is loading; a background refresh of figures already shown is not", () => {
    expect(firstLoad({ data: undefined, isFetching: true })).toBe(true);
    expect(firstLoad({ data: { price: 1 }, isFetching: true })).toBe(false);      // the bug: isFetching stayed true under the result
    expect(firstLoad({ data: { price: 1 }, isFetching: false }, { data: undefined, isFetching: true })).toBe(true);
    expect(firstLoad({ data: undefined, isFetching: false })).toBe(false);         // nothing asked yet (no company chosen)
  });
  it("Reverse valuation and DCF read it; no 'Loading {sym}…' keyed on isFetching is left", () => {
    const rv = src("pages/ReverseValuation.tsx"), dcf = src("pages/Dcf.tsx");
    expect(rv).not.toMatch(/isFetching\) && <p className="muted" aria-live="polite">Loading \{sym\}/);
    expect(rv).toMatch(/firstLoad\(co, fin\) && <RowSkeleton/);
    expect(dcf).not.toMatch(/company\.isFetching/);
    expect(dcf).toMatch(/const loading = firstLoad\(company\)/);
  });
});

describe("every page of the list loads with row skeletons and words", () => {
  it("All my investments, Stock screener, News & filings, Markets today, Market events & index, Mutual funds", () => {
    expect(src("pages/MyInvestments.tsx")).not.toMatch(/mi-skel/);
    expect(src("pages/MyInvestments.tsx")).toMatch(/q\.isLoading && <RowSkeleton label="Reading your three lists/);
    const scr = src("pages/ScreenerPro.tsx");
    expect(scr).not.toMatch(/"…" : nf\(total/);
    expect(scr).not.toMatch(/companies` : "…"/);
    expect(scr).toMatch(/!res\.data \? <RowSkeleton label="Loading the companies/);
    expect(scr).not.toMatch(/className="skeleton" style=\{\{ height: 320 \}\}/);                 // the filter panel was an empty box
    expect(scr).toMatch(/cat\.isLoading && <RowSkeleton label="Loading the filters/);
    expect(scr).toContain('Columns{data ? ` · ${columns.length}` : ""}');                            // "Columns · 0" while loading
    expect(src("pages/News.tsx")).toMatch(/loading && <RowSkeleton/);
    const mt = src("pages/MarketsToday.tsx");
    expect(mt).not.toMatch(/mkt-skel/);
    expect(mt).toMatch(/if \(b\.isLoading\) return <Loading label="Loading the sector mood/);
    for (const p of ["pages/Markets.tsx", "pages/marketsIndex.tsx", "pages/marketsMcx.tsx"]) expect(src(p), p).not.toMatch(/LogoLoader/);
    expect(src("pages/Markets.tsx")).toMatch(/Reading the results calendar…/);
    const funds = src("pages/Funds.tsx");
    expect(funds).not.toMatch(/<div className="card" aria-busy="true"><div className="skeleton" style=\{\{ height: (240|420) \}\} \/><\/div>/);
    expect(funds.match(/<RowSkeleton label=/g)).toHaveLength(3);
  });
});

describe("News & filings before its count arrives: no '0 filings', no 0 on the topic chips", () => {
  it("says it is counting and shows the rows, then the real count", async () => {
    vi.doMock("../../lib/title", () => ({ useDocTitle: () => undefined }));
    vi.doMock("../../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <header><h1>{title}</h1></header> }));
    vi.doMock("../../pages/NewsJournal", () => ({ JournalStrip: () => null }));
    vi.doMock("../../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [], meta: {} }) }));
    vi.doMock("../../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: [] }) }));
    let release: () => void = () => undefined;
    const gate = new Promise<void>((r) => { release = r; });
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      await gate;
      if (String(url).includes("/api/feed/counts")) return new Response(JSON.stringify({ total: 719, topics: [["results", "Results", 700]], categories: [], days: [["2026-12-05", 719]] }));
      return new Response(JSON.stringify({ items: [] }));
    }));
    const { NewsPage } = await import("../../pages/News");
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><NewsPage /></MemoryRouter></QueryClientProvider>);
    expect(screen.getByText("Counting the filings…")).toBeTruthy();
    expect(screen.queryByText(/^0$/)).toBeNull();
    expect(document.body.textContent).not.toMatch(/\b0 filings/);
    expect(screen.getByRole("status").textContent).toMatch(/Loading the exchange filings/);
    release();
    expect(await screen.findByText("719")).toBeTruthy();
  });
});
