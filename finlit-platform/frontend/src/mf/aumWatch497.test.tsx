// @vitest-environment jsdom
// Task #497: the AUM watch. A red dot beside a flagged fund's size in the MF screener and list (hover, focus or tap shows what is wrong), and the fund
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

describe("the red dot in the screener (task #497)", () => {
  it("names the issue to a screen reader and opens what is wrong on hover, focus and tap", async () => {
    render(<InfoProvider><AumDot w={W} /></InfoProvider>);
    const dot = screen.getByRole("button", { name: `Unusual AUM move. ${TEXT}` });
    fireEvent.mouseEnter(dot);
    expect(document.body.textContent).toContain("Unusual AUM rise since May 2026");
    expect(document.body.textContent).toContain(TEXT);
    expect(document.body.textContent).toContain("AUM alone cannot separate money flowing in or out from performance, a merger, a new offer or a reclassification");
    fireEvent.mouseLeave(dot);
    await waitFor(() => expect(document.body.textContent).not.toContain("Unusual AUM rise since May 2026"));   // the shared pop-up closes after a short grace
    fireEvent.focus(dot);
    expect(document.body.textContent).toContain("Unusual AUM rise since May 2026");
    fireEvent.blur(dot); fireEvent.click(dot);
    expect(document.body.textContent).toContain("Unusual AUM rise since May 2026");
  });
});

describe("the fund report shows the issue directly (task #497)", () => {
  it("a flagged fund: the heading, the sentence, how much, since when, similar funds, its usual month, the chart, what AUM cannot tell, the source and date", () => {
    render(<AumWatchView w={FULL} />);
    const s = screen.getByRole("region", { name: "Unusual AUM rise since May 2026" });
    expect(within(s).getByText(TEXT)).toBeTruthy();
    expect([...s.querySelectorAll(".mf-awr-figs > div")].map((d) => d.textContent)).toEqual([
      "How much+₹8,903 Cr+55.8% since Apr 2026", "SinceMay 20266 months · still moving", "Similar funds+16.5%median of 23 Small Cap Fund funds", "Its usual month±1.6%against similar funds, from its own history"]);
    expect(within(s).getByRole("img").getAttribute("aria-label")).toBe("Month-end AUM of this fund against the median of similar funds, indexed to 100 in May 2024: this fund 226, similar funds 146 in Oct 2026.");
    expect(s.querySelector(".mf-awr-ring")).toBeTruthy();                                       // the month before the move began
    expect(s.textContent).toContain("A screen, not a diagnosis, and not a recommendation.");
    expect(within(s).getByRole("link", { name: "AMFI fund performance (Daily AUM, month end)" }).getAttribute("href")).toBe("https://www.amfiindia.com/otherdata/fund-performance");
    expect(s.textContent).toContain(", to Oct 2026.");
    fireEvent.click(within(s).getByText("See the figures"));
    expect([...s.querySelectorAll(".mf-awr-tbl tbody tr")].map((r) => r.textContent)).toContain("Oct 2026₹24,867 Cr226.1145.6");
  });
  it("a fund in line says so in one line, with the chart folded; a fund not watched yet shows no box", () => {
    const { unmount } = render(<AumWatchView w={{ ...FULL, status: "clear", flag: null, why: "In line: its AUM moved with similar funds (Small Cap Fund); its usual month is within ±1.6%." }} />);
    const s = screen.getByRole("region", { name: "AUM watch" });
    expect(s.textContent).toContain("In line: its AUM moved with similar funds (Small Cap Fund)");
    expect(s.querySelector("details.mf-awr-more")!.hasAttribute("open")).toBe(false);
    expect(s.querySelector(".mf-awr-u")).toBeNull();                                            // no red stretch when there is no alert
    unmount();
    const none = render(<AumWatchView w={{ status: "none", why: "AUM history for this fund is still being loaded from AMFI (a few months a night)." }} />);
    expect(none.container.innerHTML).toBe("");                                                  // task #542 (M6): no empty "AUM history" box
    expect(screen.queryByRole("region", { name: "AUM watch" })).toBeNull();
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

describe("the screener's Size column carries the red dot (task #497)", () => {
  it("a flagged fund shows its size and the dot; a fund in line shows only its size", () => {
    render(<InfoProvider><MemoryRouter><ResultTable rows={[srow({ code: 1, aumWatch: W }), srow({ code: 2, name: "Beta Small Cap Fund" })]} q={DEFAULTS} onSort={() => {}} loading={false}
      score={{ gold: true, items: new Map(), loading: false }} pick={{ picked: [], onPick: () => {} }} /></MemoryRouter></InfoProvider>);
    const heads = [...document.querySelectorAll(".mfs-table thead th")].map((th) => th.textContent!.trim());
    const at = heads.findIndex((h) => /^Size/.test(h));
    const sizeCell = (i: number) => document.querySelectorAll(".mfs-table tbody tr")[i].querySelectorAll("th, td")[at];
    expect(sizeCell(0).textContent).toBe("₹15,129 Cr");
    const dot = within(sizeCell(0) as HTMLElement).getByRole("button", { name: `Unusual AUM move. ${TEXT}` });
    fireEvent.mouseEnter(dot);
    expect(document.body.textContent).toContain("Unusual AUM rise since May 2026");
    expect(sizeCell(1).querySelector("button.mf-aw")).toBeNull();
  });
});
