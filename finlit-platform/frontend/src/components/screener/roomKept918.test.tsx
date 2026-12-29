// @vitest-environment jsdom
// Task #918: while a page's figures load, a stand-in of the usual size keeps their room, unseen and unread; it is gone once they are there.
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { ScreenerHead } from "./ScreenerHead";
import { FundTools } from "../filterbar/FundTools";

afterEach(cleanup);
const src = (p: string) => readFileSync(resolve(__dirname, "../../", p), "utf8");
const head = (p: { date: string | null; dateLoading: boolean }) => render(<MemoryRouter initialEntries={["/screener"]}><ScreenerHead title="Stock screener" desc="x" {...p} /></MemoryRouter>).container;

describe("room kept while loading", () => {
  it("the screener's date line: a hidden stand-in, then the real line alone; none when there is no date to come", () => {
    const wait = head({ date: null, dateLoading: true }).querySelector(".xsh-date")!;
    expect([wait.classList.contains("room-kept"), wait.getAttribute("aria-hidden")]).toEqual([true, "true"]);
    cleanup();
    const real = head({ date: "Prices of the 21 Dec close", dateLoading: false }).querySelectorAll(".xsh-date");
    expect([...real].map((e) => [e.textContent, e.classList.contains("room-kept")])).toEqual([["Prices of the 21 Dec close", false]]);
    cleanup();
    expect(head({ date: null, dateLoading: false }).querySelector(".xsh-date")).toBeNull();
  });
  it("the stand-ins are never seen, and stand only while loading", () => {
    expect(src("styles/finlit.css")).toContain(".room-kept { visibility: hidden; }");
    expect(src("pages/ScreenerPro.tsx")).toContain('{cat.isLoading && <div className="room-kept" aria-hidden="true"><ChecksBar');
    expect(src("mf/report/FundReport.tsx")).toContain('{r.factsLoading && <li className="msr-chipline room-kept" aria-hidden="true">');
    // the benchmark's line is there in every state (loading, a name, none), after the other chips, so its answer re-wraps nothing
    expect(src("mf/report/FundReport.tsx").match(/<li className="msr-chipline/g)).toHaveLength(3);
    expect(src("styles/mfreport546.css")).toContain(".msr .msr-chips > .msr-chipline { flex: 1 0 100%; min-width: 0; }");
  });
  it("/funds: the data chip's room is kept while it loads, then only the real chip is there", () => {
    const at = (p: { chip?: string; wait?: string }) => [...render(<MemoryRouter initialEntries={["/funds"]}><FundTools {...p} /></MemoryRouter>).container.querySelectorAll(".fb-chip")].map((e) => [e.textContent, e.classList.contains("room-kept"), e.getAttribute("aria-hidden")]);
    expect(at({ wait: "NAVs of a day" })).toEqual([["NAVs of a day", true, "true"]]);
    cleanup();
    expect(at({ chip: "NAVs of 18 Dec 2026", wait: "NAVs of a day" })).toEqual([["NAVs of 18 Dec 2026", false, null]]);
    cleanup();
    expect(at({})).toEqual([]);
  });
  it("/ipo and the fund page: the calendar's wait is a screen tall, and the AUM watch keeps its height only while its answer is on the way", () => {
    expect(src("ipoDashboard/ipo-dashboard.css")).toContain(".ipd .ipd-wait { min-height: 100vh; }");
    expect(src("ipoDashboard/IpoDashboardPage.tsx")).toContain('ipd-empty ipd-wait" role="status">Loading the IPO calendar');
    expect(src("mf/report/FundReport.tsx")).toContain('const aumWait = useAumWatch(r.d.code).isPending;');
    expect(src("styles/mfreport546.css")).toContain(".msr .msr-aum.is-wait { min-height: 822px; }");
  });
});
