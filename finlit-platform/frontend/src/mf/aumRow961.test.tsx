// @vitest-environment jsdom
// Task #961, fix 8: the fund size alert sits inside the page as one row, closed on every visit; it opens in place, and nothing floats or opens by itself.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { AumWatchView, aumLine, aumReason, type AumWatchFull } from "./AumWatch";

afterEach(cleanup);
const months = ["2024-01-01", "2026-03-01", "2026-05-01", "2026-08-01", "2026-11-01"];
// the live answer of 1 Jan 2027 for Parag Parikh Flexi Cap Fund, with the server's one start month
const W: AumWatchFull = {
  status: "flag", asOf: "2026-11-01", asOfLabel: "Nov 2026", group: "Flexi Cap", source: "AMFI fund performance (Daily AUM, month end)", sourceUrl: "https://www.amfiindia.com/otherdata/fund-performance",
  series: months.map((month, i) => ({ month, crore: [55034, 128966.48, 133000, 147000, 161562.1][i], index: [100, 234, 242, 267, 293.6][i], peerIndex: [100, 138, 145, 166, 179][i] })),
  figures: { month: "2026-11-01", monthLabel: "Nov 2026", aumCrore: 161562.1, chg1: 10.07, chg3: 9.6, chg12: 24.49, unusualSince: "Mar 2026" },
  flag: { dir: "down", since: "2026-04-01", sinceLabel: "Mar 2026", months: 8, fromMonth: "2026-03-01", aumFrom: 128966.48, aumNow: 161562.1, changeCrore: 32595.62, changePct: 25.27, peerPct: 29.77,
    peers: 39, group: "Flexi Cap", band: 2, usual: 1.81, status: "moved, then held", asOfLabel: "Nov 2026", text: "" },
};
const AVG = { value: "₹1,47,064 crore", note: "Average over July - September 2026, all plans of the scheme together." };
const row = () => screen.getByRole("button", { name: /Fund size rose/ });

describe("the fund size row", () => {
  it("starts closed with the brief's words, built from the figures, and floats nowhere", () => {
    render(<AumWatchView w={W} code={1} avg={AVG} />);
    expect(row().textContent).toBe("Fund size rose ₹32,596 Cr (25.3%) since March 2026. Similar funds rose 29.8%.Show details");
    expect(row().getAttribute("aria-expanded")).toBe("false");
    expect(document.querySelector("svg, [role=dialog], .mf-aw, .mf-aw-blink")).toBeNull();
  });
  it("opens and closes in place, and is closed again on the next visit", () => {
    const v = render(<AumWatchView w={W} code={1} avg={AVG} />);
    fireEvent.click(row());
    const box = document.getElementById(row().getAttribute("aria-controls")!)!, t = box.textContent!;
    expect(row().getAttribute("aria-expanded")).toBe("true"); expect(row().textContent).toContain("Hide details");
    expect(t).toContain("₹1,61,562 Cr"); expect(t).toContain("How an alert is decided"); expect(t).toContain("Source: AMFI fund performance");
    expect(box.querySelector(".mf-awr-u")).toBeTruthy();
    fireEvent.click(row()); expect(box.hidden).toBe(true);
    fireEvent.click(row()); v.unmount();
    render(<AumWatchView w={W} code={1} />); expect(row().getAttribute("aria-expanded")).toBe("false");
  });
  it("uses one start month, says why it is shown, and says once why the two fund sizes differ", () => {
    render(<AumWatchView w={W} code={1} avg={AVG} />); fireEvent.click(row());
    const t = document.getElementById("aum-watch")!.textContent!;
    expect(t).not.toMatch(/Apr(il)? 2026/);
    expect(t).toContain("Shown because this fund usually grows about 1.8% a month faster than similar funds, and since March 2026 it has fallen behind that pace.");
    expect(t.split("is an average").length).toBe(2);
    expect(t).toContain("The fund size at the top of this page (₹1,47,064 Cr) is an average over July to September 2026. The ₹1,61,562 Cr here is the size at the end of November 2026, so the two differ.");
  });
  it("says it for a fall, for a fund that usually keeps pace, and for a move given back", () => {
    const f = { ...W.flag!, dir: "up" as const, changeCrore: -900, changePct: -4.2, peerPct: -9.1, usual: 0.1, status: "moved, then reversed" };
    expect(aumLine(f)).toBe("Fund size fell ₹900 Cr (4.2%) since March 2026. Similar funds fell 9.1%.");
    expect(aumReason(f)).toBe("Shown because this fund usually moves in line with similar funds, and since March 2026 it has run ahead of that pace, then given most of the move back.");
    expect(aumLine({ ...f, peerPct: null })).toBe("Fund size fell ₹900 Cr (4.2%) since March 2026.");
  });
  it("the fund page has no dot beside the name, and no style can float the panel", () => {
    const page = readFileSync(resolve(__dirname, "report/FundReport.tsx"), "utf8"), css = readFileSync(resolve(__dirname, "aumWatch.css"), "utf8");
    expect(page).not.toMatch(/AumAlert|AumDot/);
    expect(css).not.toMatch(/mf-awp|mf-aw-h1/);
    expect(css.split("}").filter((x) => /\.mf-awr/.test(x) && /position:\s*fixed/.test(x))).toEqual([]);
  });
});
