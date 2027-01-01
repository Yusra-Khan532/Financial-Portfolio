// @vitest-environment jsdom
// Task #652 (the team, 11 Dec 2026: "give a hide button for it after alert is closed"): the flagged AUM box on the fund report folds to its title line
// with Hide and opens again with Show, remembered on this device for this fund and this alert only. (Since task #961, fix 8, the fund page has a row that
// starts closed instead, aumRow961.test.tsx; the ETF page keeps this.)
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { AumWatchView, type AumWatchFull } from "./AumWatch";

afterEach(cleanup);
beforeEach(() => localStorage.clear());
const TEXT = "AUM rose ₹8,903 Cr (+55.8%) since May 2026 while similar funds (Small Cap Fund) moved +16.5%; its usual month is within ±1.6%. Still moving.";
const months = ["2024-05-01", "2024-06-01", "2026-04-01", "2026-05-01", "2026-10-01"];
const FULL: AumWatchFull = {
  status: "flag", asOf: "2026-10-01", asOfLabel: "Oct 2026", group: "Small Cap Fund", source: "AMFI fund performance (Daily AUM, month end)", sourceUrl: "https://www.amfiindia.com/otherdata/fund-performance",
  series: months.map((m, i) => ({ month: m, crore: [11000, 11200, 15964, 17500, 24867][i], index: [100, 101.8, 145.1, 159.1, 226.1][i], peerIndex: [100, 101, 125, 128, 145.6][i] })),
  flag: { dir: "up", since: "2026-05-01", sinceLabel: "May 2026", months: 6, fromMonth: "2026-04-01", aumFrom: 15964, aumNow: 24867, changeCrore: 8903, changePct: 55.8, peerPct: 16.5, peers: 23,
    group: "Small Cap Fund", band: 1.6, status: "still moving", asOfLabel: "Oct 2026", text: TEXT },
};
const box = () => document.getElementById("aum-watch")!;

describe("task #652: Hide and Show on the flagged AUM box", () => {
  it("the flagged box has a Hide button (the bug: it had none, so the box could not be put away after the alert was closed)", () => {
    render(<AumWatchView w={FULL} code={120} hideAll />);
    const b = screen.getByRole("button", { name: "Hide" });
    expect(b.closest("h3")?.textContent).toContain("Unusual AUM rise since May 2026");
    expect(b.getAttribute("aria-expanded")).toBe("true");
  });
  it("Hide folds it to its title line with a reason; Show brings back every figure, the chart, the caveat and the source", () => {
    render(<AumWatchView w={FULL} code={120} hideAll />);
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    expect(box().className).toContain("mf-awr-hidden");
    expect(box().textContent).toContain("Unusual AUM rise since May 2026");
    expect(box().textContent).toContain("Hidden on this device");
    expect(box().querySelector(".mf-awr-figs, svg, .mf-awr-note")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show" }));
    expect(box().querySelector(".mf-awr-figs")).not.toBeNull();
    expect(box().textContent).toContain("not a recommendation");
    expect(box().textContent).toContain("Source: AMFI fund performance");
  });
  it("is remembered for this fund and this alert only: another fund, or a new alert on the same fund, shows in full", () => {
    const a = render(<AumWatchView w={FULL} code={120} hideAll />);
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    a.unmount();
    render(<AumWatchView w={FULL} code={120} hideAll />);
    expect(box().className).toContain("mf-awr-hidden");
    cleanup();
    render(<AumWatchView w={FULL} code={121} hideAll />);
    expect(screen.getByRole("button", { name: "Hide" })).toBeTruthy();
    cleanup();
    render(<AumWatchView w={{ ...FULL, flag: { ...FULL.flag!, since: "2026-11-01" } }} code={120} hideAll />);
    expect(screen.getByRole("button", { name: "Hide" })).toBeTruthy();
  });
  it("blocked storage: the box still shows and Hide still works for this visit", () => {
    const get = Storage.prototype.getItem, set = Storage.prototype.setItem;
    Storage.prototype.getItem = () => { throw new Error("blocked"); };
    Storage.prototype.setItem = () => { throw new Error("blocked"); };
    try {
      render(<AumWatchView w={FULL} code={120} hideAll />);
      fireEvent.click(screen.getByRole("button", { name: "Hide" }));
      expect(box().className).toContain("mf-awr-hidden");
    } finally { Storage.prototype.getItem = get; Storage.prototype.setItem = set; }
  });
  it("boxes with no alert (clear, not judged) are unchanged: no Hide", () => {
    render(<AumWatchView w={{ ...FULL, status: "clear", flag: null, why: "In line with similar funds." }} code={120} />);
    expect(screen.queryByRole("button", { name: "Hide" })).toBeNull();
  });
  it("the button is a 44px tap target and the chart's enlarge arrow stays in the chart's corner, clear of it", () => {
    const css = readFileSync(join(__dirname, "aumWatch.css"), "utf8");
    expect(css).toMatch(/\.mf-awr-hide \{[^}]*min-height: 44px/);
    expect(css).toContain("#aum-watch.mf-awr [data-ct-panel] .cz { padding-top: 40px; }");   // the arrow's own strip, clear of the "This fund" label
    render(<AumWatchView w={FULL} code={120} hideAll />);
    expect(box().querySelector("[data-ct-panel] svg")).not.toBeNull();
  });
});
