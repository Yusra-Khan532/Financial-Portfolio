// @vitest-environment jsdom
// Task #497: the AUM watch. A red dot beside a flagged fund's name (task #636; it was beside the size) in the MF screener and list (hover, focus or tap shows what is wrong), and the fund
// report showing the issue directly. Figures of the shape /api/mf and /api/mf/{code}/aum-watch return (finlit/mfaum.py).
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { InfoProvider } from "../components/Info";
import { AumDot, AumWatchView, type AumWatchFull } from "./AumWatch";
import type { AumWatch } from "../lib/mf";

afterEach(cleanup);
const TEXT = "AUM rose ₹8,903 Cr (+55.8%) since May 2026 while similar funds (Small Cap Fund) moved +16.5%; its usual month is within ±1.6%. Still moving.";
const W: AumWatch = { dir: "up", sinceLabel: "May 2026", months: 6, changeCrore: 8903, changePct: 55.8, peerPct: 16.5, group: "Small Cap Fund", band: 1.6, status: "still moving", asOfLabel: "Oct 2026", text: TEXT };
const months = ["2024-05-01", "2024-06-01", "2024-07-01", "2026-04-01", "2026-05-01", "2026-10-01"];
const FULL: AumWatchFull = {
  status: "flag", asOf: "2026-10-01", asOfLabel: "Oct 2026", group: "Small Cap Fund", source: "AMFI fund performance (Daily AUM, month end)", sourceUrl: "https://www.amfiindia.com/otherdata/fund-performance",
  series: months.map((m, i) => ({ month: m, crore: [11000, 11200, 11300, 15964, 17500, 24867][i], index: [100, 101.8, 102.7, 145.1, 159.1, 226.1][i], peerIndex: [100, 101, 102, 125, 128, 145.6][i] })),
  flag: { dir: "up", since: "2026-05-01", sinceLabel: "May 2026", months: 6, fromMonth: "2026-04-01", aumFrom: 15964, aumNow: 24867, changeCrore: 8903, changePct: 55.8, peerPct: 16.5, peers: 23,
    group: "Small Cap Fund", band: 1.6, status: "still moving", asOfLabel: "Oct 2026", text: TEXT },
};

describe("the red dot in the screener (task #497; task #636: a brief note, and it blinks)", () => {
  it("names the issue to a screen reader and opens a brief note on hover, focus and tap", async () => {
    render(<AumDot w={W} />);
    const dot = screen.getByRole("button", { name: `Unusual AUM move. ${TEXT}` });
    expect(dot.querySelector(".mf-aw-d.mf-aw-blink")).toBeTruthy();
    fireEvent.mouseEnter(dot);
    const tip = () => document.querySelector(".mf-awt");
    expect(tip()!.getAttribute("role")).toBe("tooltip");
    expect(tip()!.textContent).toBe("Unusual AUM rise since May 2026Since May 2026 its AUM is up 55.8% (₹8,903 Cr); similar funds (Small Cap Fund) +16.5%. Its usual month stays within ±1.6%. Still moving."
      + "Month-end AUM from AMFI, to Oct 2026. The fund's page has the chart and figures.");
    fireEvent.mouseLeave(dot);
    await waitFor(() => expect(tip()).toBeNull());
    fireEvent.focus(dot);
    expect(tip()).toBeTruthy();
    fireEvent.blur(dot); fireEvent.click(dot);
    expect(tip()).toBeTruthy();
    fireEvent.pointerDown(document.body);                                                          // a tap elsewhere closes it
    expect(tip()).toBeNull();
    fireEvent.click(dot); fireEvent.keyDown(window, { key: "Escape" });
    expect(tip()).toBeNull();
  });
});

describe("the fund report shows the issue directly (task #497)", () => {
  it("a flagged fund: the heading, the sentence, how much, since when, similar funds, its usual month, the chart, what AUM cannot tell, the source and date", () => {
    render(<AumWatchView w={FULL} />);
    fireEvent.click(screen.getByRole("button", { name: /^Fund size rose ₹8,903 Cr \(55\.8%\) since April 2026\. Similar funds rose 16\.5%\./ }));   // task #961, fix 8: one closed row
    const s = screen.getByRole("region", { name: "Fund size" });
    expect([...s.querySelectorAll(".mf-awr-figs > div")].map((d) => d.textContent)).toEqual([
      "How much+₹8,903 Cr+55.8% since Apr 2026", "SinceApr 20266 months · Still moving", "Similar funds+16.5%median of 23 Small Cap Fund funds", "Its usual month±1.6%against similar funds, from its own history"]);
    expect(within(s).getByRole("img").getAttribute("aria-label")).toBe("Month-end AUM of this fund against the median of similar funds, indexed to 100 in May 2024: this fund 226, similar funds 146 in Oct 2026.");
    expect(s.querySelector(".mf-awr-ring")).toBeTruthy();                                       // the month before the move began
    expect(s.textContent).toContain("A screen, not a diagnosis, and not a recommendation.");
    expect(within(s).getByRole("link", { name: "AMFI fund performance (Daily AUM, month end)" }).getAttribute("href")).toBe("https://www.amfiindia.com/otherdata/fund-performance");
    expect(s.textContent).toContain(", to Oct 2026.");
    fireEvent.click(within(s).getByText("See the figures"));
    expect([...s.querySelectorAll(".mf-awr-tbl tbody tr")].map((r) => r.textContent)).toContain("Oct 2026₹24,867 Cr226.1145.6");
  });
  // 6 Dec 2026 rework ("we are not able to see this feature anywhere"): a fund with no alert, or not judged yet, shows the full box, not a folded one-liner
  const ROW = { month: "2026-11-01", monthLabel: "Nov 2026", aumCrore: 24867, chg1: 2.1, chg3: 6.4, chg12: 18.25, unusualSince: null };
  it("a fund in line: its verdict, the row of figures, the chart open, how an alert is decided, what AUM cannot tell and the source", () => {
    render(<AumWatchView w={{ ...FULL, status: "clear", flag: null, figures: ROW, monthsLoaded: 31, monthsNeeded: 13, why: "In line: its AUM moved with similar funds (Small Cap Fund); its usual month is within ±1.6%." }} />);
    const s = screen.getByRole("region", { name: "AUM watch No unusual move" });
    expect(s.textContent).toContain("In line: its AUM moved with similar funds (Small Cap Fund)");
    expect([...s.querySelectorAll(".mf-awr-row > div")].map((d) => d.textContent)).toEqual([
      "AUM, Nov 2026₹24,867 Cr", "1 month+2.1%", "3 months+6.4%", "12 months+18.3%", "Unusual since—no unusual move"]);
    expect(within(s).getByRole("img").getAttribute("aria-label")).toContain("Month-end AUM of this fund against the median of similar funds");   // the chart, not folded
    expect(s.querySelector("details.mf-awr-more")).toBeNull();
    expect(s.querySelector(".mf-awr-u")).toBeNull();                                            // no red stretch when there is no alert
    expect(s.querySelector("details.mf-awr-how summary")!.textContent).toBe("How an alert is decided");
    expect(s.querySelector("details.mf-awr-how")!.textContent).toContain("no fund is judged tighter than ±1.5% a month");
    expect(s.textContent).toContain("A screen, not a diagnosis, and not a recommendation.");
    expect(within(s).getByRole("link", { name: "AMFI fund performance (Daily AUM, month end)" })).toBeTruthy();
  });
  it("a fund not judged yet says so, how many months are loaded, and still shows its figures and chart", () => {
    render(<AumWatchView w={{ ...FULL, status: "pending", flag: null, monthsLoaded: 7, monthsNeeded: 13, figures: { ...ROW, chg12: null },
      why: "Not judged yet: 6 of the 12 monthly changes it needs are on file; more months load each night." }} />);
    const s = screen.getByRole("region", { name: "AUM watch Not judged yet" });
    expect(s.querySelector(".mf-awr-lead")!.textContent).toBe("Not judged yet: 6 of the 12 monthly changes it needs are on file; more months load each night.");
    expect(s.textContent).toContain("Month-end figures loaded: 7 of 13. A verdict shows once all 13 are in.");
    expect([...s.querySelectorAll(".mf-awr-row > div")].map((d) => d.textContent)).toEqual([
      "AUM, Nov 2026₹24,867 Cr", "1 month+2.1%", "3 months+6.4%", "12 months–not on file yet", "Unusual since—not judged yet"]);
    expect(within(s).getByRole("img")).toBeTruthy();
  });
  it("the chart's end labels never print over each other when the two lines end close together", () => {
    const close = FULL.series!.map((p, i, a) => (i === a.length - 1 ? { ...p, index: 107.5, peerIndex: 108.5 } : p));
    render(<AumWatchView w={{ ...FULL, status: "pending", flag: null, series: close, why: "Not judged yet." }} />);
    const [f, p] = ["This fund", "Similar funds"].map((t) => Number([...document.querySelectorAll("text.mf-awr-lab")].find((e) => e.textContent === t)!.getAttribute("y")));
    expect(Math.abs(f - p)).toBeGreaterThanOrEqual(14);
    expect(p).toBeLessThan(f);                                                                  // similar funds ended higher, so its label stays above
  });
  it("a flagged fund's row names the month the unusual run began", () => {
    render(<AumWatchView w={{ ...FULL, figures: { ...ROW, unusualSince: "May 2026" } }} />);
    fireEvent.click(screen.getByRole("button", { name: /Show details/ }));
    const u = document.querySelector(".mf-awr-row > div.u")!;
    expect(u.textContent).toBe("Unusual sinceMay 2026");
  });
  it("a fund with no AUM history on file shows no box", () => {
    const none = render(<AumWatchView w={{ status: "none", why: "AUM history for this fund is still being loaded from AMFI (a few months a night)." }} />);
    expect(none.container.innerHTML).toBe("");                                                  // task #542 (M6): no empty "AUM history" box
    expect(screen.queryByRole("region", { name: /AUM watch/ })).toBeNull();
  });
  it("describes and never advises", () => {
    render(<AumWatchView w={FULL} />);
    expect(document.body.textContent!.toLowerCase()).not.toMatch(/\b(buy|sell|hold on|avoid|exit now|switch out)\b/);
  });
});

import { MemoryRouter } from "react-router";
import { vi } from "vitest";
import { ResultTable } from "./screen/Results";
import { DEFAULTS, type ScreenRow } from "../lib/mfScreen";
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
const srow = (over: Partial<ScreenRow>): ScreenRow => ({ code: 1, name: "Alpha Small Cap Fund", amc: "Alpha Mutual Fund", category: "Equity Scheme - Small Cap Fund", plan: "Direct",
  option: "Growth", nav: 58, navDate: "2026-12-02", active: true, r1y: 0.2, r3y: 0.2, r5y: 0.2, aum: 15129, ...over } as unknown as ScreenRow);

describe("the screener's red dot sits right after the fund's name (task #636; it was beside the size, task #497)", () => {
  it("a flagged fund shows the dot after its name and only its size in the Size column; a fund in line shows no dot", () => {
    render(<InfoProvider><MemoryRouter><ResultTable rows={[srow({ code: 1, aumWatch: W }), srow({ code: 2, name: "Beta Small Cap Fund" })]} q={DEFAULTS} onSort={() => {}} loading={false}
      score={{ gold: true, items: new Map(), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter></InfoProvider>);
    const heads = [...document.querySelectorAll(".mfs-table thead th")].map((th) => th.textContent!.trim());
    const at = heads.findIndex((h) => /^Size/.test(h));
    const rows = document.querySelectorAll(".mfs-table tbody tr");
    const sizeCell = (i: number) => rows[i].querySelectorAll("th, td")[at];
    expect(sizeCell(0).textContent).toBe("₹15,129 Cr");
    expect(sizeCell(0).querySelector("button.mf-aw")).toBeNull();
    const name = rows[0].querySelector(".mfs-nm") as HTMLElement;
    const dot = within(name).getByRole("button", { name: `Unusual AUM move. ${TEXT}` });
    expect(dot.previousElementSibling!.textContent).toBe("Alpha Small Cap Fund");                // right after the name's link
    fireEvent.mouseEnter(dot);
    expect(document.querySelector(".mf-awt")!.textContent).toContain("Unusual AUM rise since May 2026");
    expect(rows[1].querySelector("button.mf-aw")).toBeNull();
  });
});

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import * as api from "../lib/api";
import { AumWatchPanel } from "./AumWatch";
describe("the ETF report reads the AUM watch by the ETF's ISIN (task #497 rework)", () => {
  const wrap = (el: React.ReactNode) => <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{el}</QueryClientProvider>;
  it("asks /api/mf/{isin}/aum-watch and shows the box", async () => {
    const spy = vi.spyOn(api, "apiGet").mockResolvedValue({ ...FULL, status: "clear", flag: null, why: "In line." } as never);
    render(wrap(<AumWatchPanel code="INF204KB15V2" />));
    await screen.findByRole("region", { name: "AUM watch No unusual move" });
    expect(spy).toHaveBeenCalledWith("/api/mf/INF204KB15V2/aum-watch");
    spy.mockRestore();
  });
  it("an ETF not in the fund list (404) shows no box and no error", async () => {
    const spy = vi.spyOn(api, "apiGet").mockRejectedValue(new api.ApiError(404, { detail: "not found" }));
    const r = render(wrap(<AumWatchPanel code="INF000000000" />));
    await waitFor(() => expect(spy).toHaveBeenCalled());
    await new Promise((ok) => setTimeout(ok, 20));
    expect(r.container.innerHTML).toBe("");
    spy.mockRestore();
  });
});
