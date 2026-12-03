// @vitest-environment jsdom
// Task #484 (team, 1 Dec 2026, red box on "XIRR calculator NEW" in the side menu): "remove this calculator from here. just add it as a calculated column in
// mutual fund and mutual fund screener section and also in reports". Founder (3 Dec): off the menus only; "reports" is a fund's own page.
// The menus are checked in lib/nav.test.ts and pages/xirrCalculator439.test.tsx; here: the three places that now show the SIP return (XIRR).
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { COLUMNS, COL_GROUPS, DEFAULT_COLS, type FundDetail } from "../lib/mf";
import { parseQuery, type ScreenRow } from "../lib/mfScreen";
import { ReturnsBlock } from "./Returns";
import { columnsFor, noSip, ResultTable } from "./screen/Results";

afterEach(cleanup);
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

const growth = { code: 122639, name: "Parag Parikh Flexi Cap Fund", amc: "PPFAS Mutual Fund", plan: "Direct", option: "Growth", optionClass: "Growth",
  category: "Equity Scheme - Flexi Cap Fund", active: true, nav: 96.5, navDate: "2026-12-02", r1y: 1.9, r3y: 12.8, r5y: 17.1, sip3y: 11.42, sip5y: 14.07, ter: 0.63, aum: 147064,
  growthReturns: null, noReturns: null } as unknown as ScreenRow;
const young = { ...growth, code: 150001, name: "A Young Fund", sip3y: null, sip5y: null } as unknown as ScreenRow;
const idcw = { ...growth, code: 153964, option: "IDCW", optionClass: "IDCW", r1y: null, r3y: null, r5y: null, sip3y: null, sip5y: null } as unknown as ScreenRow;

describe("task #484: SIP return (XIRR) as a calculated column", () => {
  it("the Mutual funds list: both SIP columns are on by default, under 'SIP returns (XIRR)'", () => {
    expect(DEFAULT_COLS).toEqual(expect.arrayContaining(["sip3y", "sip5y"]));
    expect(COLUMNS.filter((c) => c.group === "sip").map((c) => c.id)).toEqual(["sip3y", "sip5y"]);
    expect(COL_GROUPS.sip).toBe("SIP returns (XIRR)");
  });

  it("the Mutual Fund Screener: SIP 3 yrs and SIP 5 yrs columns by default, right after the 5-year return, sortable", () => {
    const cols = columnsFor(parseQuery(new URLSearchParams()));
    const ids = cols.map((c) => c.id);
    expect(ids.slice(ids.indexOf("r5y"), ids.indexOf("r5y") + 3)).toEqual(["r5y", "sip3y", "sip5y"]);
    expect(cols.find((c) => c.id === "sip3y")).toMatchObject({ label: "SIP 3 yrs (XIRR)", sort: "sip3y", field: "sip3y" });
    expect(cols.find((c) => c.id === "sip5y")!.hint).toMatch(/XIRR.*monthly SIP.*5 years/);
    // a SIP filter no longer adds a second copy of the column
    const filtered = columnsFor(parseQuery(new URLSearchParams("sip3y=10~")));
    expect(filtered.filter((c) => c.field === "sip3y")).toHaveLength(1);
  });

  it("the screener shows the figures, and every blank says why (a young fund, an IDCW option)", () => {
    const { container } = render(<MemoryRouter><ResultTable rows={[growth, young, idcw]} q={parseQuery(new URLSearchParams())} onSort={() => {}} loading={false}
      score={{ gold: false, items: new Map(), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter>);
    const heads = [...container.querySelectorAll("thead th")].map((t) => t.textContent);
    expect(heads).toEqual(expect.arrayContaining(["SIP 3 yrs (XIRR)", "SIP 5 yrs (XIRR)"]));
    const at = heads.indexOf("SIP 3 yrs (XIRR)");
    const rows = [...container.querySelectorAll("tbody tr")];
    expect(rows[0].children[at].textContent).toBe("11.4%");
    expect(rows[0].children[at + 1].textContent).toBe("14.1%");
    expect(rows[1].children[at].innerHTML).toContain("36 months");
    expect(rows[2].children[at + 1].innerHTML).toContain("IDCW");
    expect(noSip(young, 5)).toMatch(/60 months/);
  });

  const fund = (sip: FundDetail["sip"]) => ({ code: 122639, name: "Parag Parikh Flexi Cap Fund", optionClass: "Growth", option: "Growth", plan: "Direct", active: true,
    navDate: "2026-12-02", retDate: "2026-12-02", change: null, returnsNote: null, growthReturns: null, growthReturnsWhy: null,
    returns: { "1y": { value: 1.9, from: "2025-12-02", why: null }, "5y": { value: 17.1, from: "2021-12-02", why: null } }, sip }) as unknown as FundDetail;

  it("a fund's own page (the report): SIP returns (XIRR) for 3 and 5 years, with the NAV date and how it is worked out", () => {
    render(<MemoryRouter><ReturnsBlock d={fund({ "3y": { value: 11.42, why: null }, "5y": { value: 14.07, why: null }, asOf: "2026-12-02" })} /></MemoryRouter>);
    const box = screen.getByTestId("sip-returns");
    expect(box.textContent).toContain("SIP returns (XIRR)");
    expect(within(box).getByText("3 years, per year").parentElement!.textContent).toMatch(/11\.4\d?%/);
    expect(within(box).getByText("5 years, per year").parentElement!.textContent).toMatch(/14\.0\d?%|14\.1%/);
    expect(box.textContent).toMatch(/2 Dec 2026/);
    expect(box.textContent).toMatch(/last 36 \(or 60\) months/);
  });

  it("a blank on the fund page says why; an older cached page without the figures shows no empty box", () => {
    const why = "Needs a month-end NAV for each of the last 60 months; younger schemes, and month-ends not loaded yet, have none.";
    render(<MemoryRouter><ReturnsBlock d={fund({ "3y": { value: 11.42, why: null }, "5y": { value: null, why }, asOf: "2026-12-02" })} /></MemoryRouter>);
    expect(screen.getByTestId("sip-returns").textContent).toContain(why);
    cleanup();
    render(<MemoryRouter><ReturnsBlock d={fund(undefined)} /></MemoryRouter>);
    expect(screen.queryByTestId("sip-returns")).toBeNull();
  });
});
