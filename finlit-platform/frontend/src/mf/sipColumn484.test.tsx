// @vitest-environment jsdom
// Task #484 (team, 1 Dec 2026, red box on "XIRR calculator NEW" in the side menu): "remove this calculator from here. just add it as a calculated column in
// mutual fund and mutual fund screener section and also in reports". Founder (3 Dec): off the menus only; "reports" is a fund's own page.
// The menus are checked in lib/nav.test.ts and pages/xirrCalculator439.test.tsx; here: the places that show the SIP return (XIRR).
// Task #530 (team, 5 Dec 2026: "remove xirr from mutual fund screener and it shall only be visibile in mf portfolio"): the screener's SIP (XIRR) columns are
// gone again (mf/screen/task530NoXirr.test.tsx). Task #530 reopened (team, 6 Dec 2026: "Still present in screener"): the team's "screener" is the Mutual
// funds list (/funds), and XIRR "shall only be visibile in mf portfolio": the list's SIP (XIRR) columns, sort and overview tile and a fund page's SIP
// returns (XIRR) block are gone too. The MF portfolio keeps its XIRR.
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { COLUMNS, COL_GROUPS, DEFAULT_COLS, parseQuery as parseList, readCols, type FundDetail } from "../lib/mf";
import { SORT_PILLS, summarise } from "../lib/mfSummary";
import { saveUi } from "../lib/persist";
import { parseQuery, type ScreenRow } from "../lib/mfScreen";
import { ReturnsBlock } from "./Returns";
import { columnsFor, ResultTable } from "./screen/Results";

afterEach(cleanup);
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

const growth = { code: 122639, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", plan: "Direct", option: "Growth", optionClass: "Growth",
  category: "Equity Scheme - Flexi Cap Fund", active: true, nav: 96.5, navDate: "2026-12-02", r1y: 1.9, r3y: 12.8, r5y: 17.1, sip3y: 11.42, sip5y: 14.07, ter: 0.63, aum: 147064,
  growthReturns: null, noReturns: null } as unknown as ScreenRow;
const young = { ...growth, code: 150001, name: "A Young Fund", sip3y: null, sip5y: null } as unknown as ScreenRow;
const idcw = { ...growth, code: 153964, option: "IDCW", optionClass: "IDCW", r1y: null, r3y: null, r5y: null, sip3y: null, sip5y: null } as unknown as ScreenRow;

describe("task #530 reopened: no SIP return (XIRR) on the fund pages; only the MF portfolio shows XIRR", () => {
  it("the Mutual funds list has no SIP (XIRR) column, group, default or order button", () => {
    expect(COLUMNS.map((c) => c.id as string)).not.toEqual(expect.arrayContaining(["sip3y"]));
    expect(COLUMNS.map((c) => c.id as string)).not.toEqual(expect.arrayContaining(["sip5y"]));
    expect(DEFAULT_COLS as string[]).not.toEqual(expect.arrayContaining(["sip3y"]));
    expect(Object.values(COL_GROUPS)).toEqual(["Returns"]);
    expect(COLUMNS.map((c) => c.hint).join(" ")).not.toMatch(/XIRR|SIP/);
    expect(SORT_PILLS.map((p) => p.label).join(" ")).not.toMatch(/SIP/);
    expect(Object.keys(summarise([growth as never]))).not.toContain("medianSip3y");
  });

  it("an old link that sorted by a SIP return opens in the default order; a saved column choice with the SIP columns keeps the rest", () => {
    expect(parseList(new URLSearchParams("sort=sip3y&dir=desc")).sort).toBe("");
    expect(parseList(new URLSearchParams("sort=sip5y")).sort).toBe("");
    saveUi("mf-cols", 5, ["category", "r1y", "sip3y", "sip5y", "aum"]);
    expect(readCols()).toEqual(["category", "r1y", "aum"]);
  });

  it("task #530: the Mutual Fund Screener has no SIP (XIRR) columns, even with the figures on the rows", () => {
    const cols = columnsFor(parseQuery(new URLSearchParams()));
    expect(cols.map((c) => c.id)).not.toEqual(expect.arrayContaining(["sip3y"]));
    expect(cols.map((c) => c.id)).not.toEqual(expect.arrayContaining(["sip5y"]));
    const { container } = render(<MemoryRouter><ResultTable rows={[growth, young, idcw]} q={parseQuery(new URLSearchParams())} onSort={() => {}} loading={false}
      score={{ gold: false, items: new Map(), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter>);
    expect(container.textContent).not.toMatch(/XIRR|SIP/);
    expect(container.textContent).not.toMatch(/11\.4%|14\.1%/);
  });

  it("a fund's own page shows its returns and no SIP returns (XIRR) block, even when the API still sends the figures", () => {
    const fund = { code: 122639, name: "Parag Parikh Flexi Cap Fund", optionClass: "Growth", option: "Growth", plan: "Direct", active: true,
      navDate: "2026-12-02", retDate: "2026-12-02", change: null, returnsNote: null, growthReturns: null, growthReturnsWhy: null,
      returns: { "1y": { value: 1.9, from: "2025-12-02", why: null }, "5y": { value: 17.1, from: "2021-12-02", why: null } },
      sip: { "3y": { value: 11.42, why: null }, "5y": { value: 14.07, why: null }, asOf: "2026-12-02" } } as unknown as FundDetail;
    const { container } = render(<MemoryRouter><ReturnsBlock d={fund} /></MemoryRouter>);
    expect(screen.queryByTestId("sip-returns")).toBeNull();
    expect(container.textContent).not.toMatch(/XIRR|SIP returns/);
    expect(container.textContent).not.toMatch(/11\.4\d?%|14\.0\d?%/);
    expect(within(container).getByText(/17\.1/)).toBeTruthy();   // the fund's own 5-year return is still there
  });
});
