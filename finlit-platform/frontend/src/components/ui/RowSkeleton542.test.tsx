// @vitest-environment jsdom
// Task #542 (the team's dev pack 5.4.2, M9b and M25): pages that look empty while they load. Each shows row skeletons with the message inside the box,
// never an empty box, a blank tile, "…" or a zero; Reverse valuation no longer leaves "Loading RELIANCE…" under its result.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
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
    // News & filings: task #752 (the new pack) draws grey rows while the period's list loads, with the words for a screen reader, and grey bars where a
    // row's words will be; newsFilings/news752.test.tsx renders it
    expect(src("newsFilings/NewsFilingsPage.tsx")).toContain('<div className="nfskel" role="status" aria-label="Loading the filings">');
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

// News & filings before its count arrives: since task #752 (the new pack) newsFilings/news752.test.tsx renders the page; its counts come with the one
// list, so none shows before it.

