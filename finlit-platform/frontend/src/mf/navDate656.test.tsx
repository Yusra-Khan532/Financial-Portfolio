// @vitest-environment jsdom
// Task #656 (team review, 12 Dec 2026): "every scheme still publishing must show the latest NAV date"; "If a live scheme's NAV is older than the latest
// date, show the date in amber with a tooltip ("Fund house has not published today's NAV yet")"; "Show one "NAV as of" date in the header chip, and the
// date under each NAV in the table". Live on 12 Dec: PPFAS Flexi Cap (122639) and ICICI Multi Asset (101144) on 10 Dec while the list said 11 Dec.
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUERY, type FundRow } from "../lib/mf";
import { DEFAULTS, type ScreenRow } from "../lib/mfScreen";
import { UIProvider } from "../lib/ui";
import { FundTable } from "./FundTable";
import { NAV_LATE, NavDate, navLate } from "./NavDate";
import { ResultTable } from "./screen/Results";

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));

const LATEST = "2026-12-11";
const base = { amc: "PPFAS Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", option: "Growth", optionClass: "Growth", change: 0.2, r1y: 1, r3y: 12, r5y: 12, noReturns: null };
const late = { ...base, code: 122639, name: "Parag Parikh Flexi Cap Fund", nav: 97.2656, navDate: "2026-12-10", active: true };
const onTime = { ...base, code: 122640, name: "Parag Parikh Flexi Cap Fund Regular", nav: 88.4767, navDate: LATEST, active: true };
const stopped = { ...base, code: 100001, name: "Old Interval Fund", nav: 10.5, navDate: "2026-06-18", active: false };
const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");

beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200, headers: { "content-type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("task #656: one NAV date for every live scheme, late ones in amber", () => {
  it("amber only for a scheme still publishing whose NAV is older than the NAV in use", () => {
    expect(navLate("2026-12-10", LATEST, true)).toBe(true);
    expect(navLate(LATEST, LATEST, true)).toBe(false);
    expect(navLate("2026-06-18", LATEST, false)).toBe(false);      // stopped publishing: keeps its last date
    expect(navLate("2026-12-13", LATEST, true)).toBe(false);       // a liquid fund's weekend NAV runs ahead: not late
    expect(navLate("2026-12-10", null, true)).toBe(false);
  });

  it("the late date carries the reason on hover and for screen readers", () => {
    const { container } = render(<NavDate date="2026-12-10" latest={LATEST} active />);
    const el = container.querySelector(".mf-navlate")!;
    expect(el.getAttribute("title")).toBe(`${NAV_LATE}. This NAV is for 10 Dec 2026; most schemes have 11 Dec 2026.`);
    expect(el.textContent).toBe(`10 Dec 2026. ${NAV_LATE}`);
    expect(el.querySelector(".mf-navlate-sr")!.textContent).toBe(`. ${NAV_LATE}`);
    cleanup();
    const ok = render(<NavDate date={LATEST} latest={LATEST} active />).container;
    expect(ok.querySelector(".mf-navlate")).toBeNull();
    expect(ok.textContent).toBe("11 Dec 2026");
  });

  it("/funds: the day under each NAV, amber for the late scheme, grey for the others and the stopped one", () => {
    const { container } = render(
      <MemoryRouter><QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><UIProvider>
        <FundTable rows={[late, onTime, stopped] as unknown as FundRow[]} cols={["nav"]} q={EMPTY_QUERY} onSort={() => {}} picked={[]} onPick={() => {}} navLatest={LATEST} />
      </UIProvider></QueryClientProvider></MemoryRouter>);
    const cells = [...container.querySelectorAll("tbody td.mf-c-nav")];
    expect(cells.map((td) => td.querySelector("small")!.childNodes[0].textContent)).toEqual(["10 Dec", "11 Dec", "18 Jun"]);
    expect(cells.map((td) => !!td.querySelector(".mf-navlate"))).toEqual([true, false, false]);
    expect(cells[0].querySelector(".mf-navlate")!.getAttribute("title")).toContain(NAV_LATE);
  });

  it("the Mutual Fund Screener's NAV column uses the same piece", () => {
    render(<MemoryRouter><ResultTable rows={[late, onTime] as unknown as ScreenRow[]} q={{ ...DEFAULTS }} onSort={() => {}} loading={false}
      score={{ gold: true, items: new Map(), loading: false }} pick={{ picked: [], onPick: () => {} }} navLatest={LATEST} /></MemoryRouter>);
    const navs = [...document.querySelectorAll(".mfs-navv small")];
    expect(navs.map((s) => s.childNodes[0].textContent)).toEqual(["10 Dec", "11 Dec"]);
    expect(navs.map((s) => s.classList.contains("mf-navlate"))).toEqual([true, false]);
  });

  it("the pages pass the NAV in use and name it \"NAV as of\"; the fund page dates its NAV with the same piece", () => {
    const funds = src("pages/Funds.tsx");
    expect((funds.match(/navLatest=\{facts\?\.dataDate\}/g) || []).length).toBe(3);
    expect(funds).toContain("NAV as of {dateIN(facts.dataDate)}");
    expect(funds).not.toContain("NAVs up to");
    expect(src("pages/MfScreener.tsx")).toContain('navLatest={list.data?.dataDate}');
    expect(src("pages/MfScreener.tsx")).toContain('label: "NAV as of"');
    expect(src("mf/report/FundReport.tsx")).toContain("<NavDate as=\"span\" date={d.navDate} latest={d.navLatest} active={d.active} />");
  });
});
