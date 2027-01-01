// @vitest-environment jsdom
// Task #497 check (11 Dec 2026): 19 of 225 flagged notes read as in line or contradictory. Parag Parikh Flexi Cap was flagged down at +25.3% while
// similar funds were +27.7%, because it usually outgrows them by about 1.8% a month; the note now says that usual pace. A move given back reads
// "moved, then reversed", not "moved, then held". Notes from before the next nightly run (no `usual`) keep their old words.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { AumWatch } from "../lib/mf";
import { AumWatchView, aumBrief, type AumWatchFull } from "./AumWatch";

afterEach(cleanup);
const W: AumWatch = { dir: "down", sinceLabel: "Apr 2026", months: 8, changeCrore: 32595.62, changePct: 25.27, peerPct: 27.74, group: "Flexi Cap", band: 2.0,
  status: "moved, then held", asOfLabel: "Nov 2026", text: "", usual: 1.81 };
const FULL: AumWatchFull = { status: "flag", asOf: "2026-11-01", asOfLabel: "Nov 2026", group: "Flexi Cap", source: "AMFI", sourceUrl: "https://www.amfiindia.com/otherdata/fund-performance",
  series: [], figures: { month: "2026-11-01", monthLabel: "Nov 2026", aumCrore: 161562.1, chg1: 10.07, chg3: 9.6, chg12: 24.49, unusualSince: "Apr 2026" },
  flag: { ...W, since: "2026-04-01", fromMonth: "2026-03-01", aumFrom: 128966.48, aumNow: 161562.1, peers: 38 } } as unknown as AumWatchFull;

describe("task #497: an AUM note says the fund's usual pace against similar funds", () => {
  it("a fund that usually outgrows similar funds: the brief says by how much, so +25.3% against +27.7% reads as behind its pace", () => {
    expect(aumBrief(W)).toBe("Since Apr 2026 its AUM is up 25.3% (₹32,596 Cr); similar funds (Flexi Cap) +27.7%. Its usual month runs 1.8% ahead of similar funds, give or take 2.0%. Moved, then held.");
    expect(aumBrief({ ...W, usual: -0.9 })).toContain("Its usual month runs 0.9% behind similar funds, give or take 2.0%.");
  });
  it("a usual pace under 0.5% a month, or a note from before the change, keeps the old words", () => {
    expect(aumBrief({ ...W, usual: 0.3 })).toContain("Its usual month stays within ±2.0%.");
    expect(aumBrief({ ...W, usual: undefined })).toContain("Its usual month stays within ±2.0%.");
  });
  it("the report's figure shows the signed usual pace, and a given-back move reads moved, then reversed", () => {
    render(<AumWatchView w={FULL} />);
    fireEvent.click(screen.getByRole("button", { name: /Show details/ }));   // task #961, fix 8
    expect(screen.getByText("+1.8% ±2.0%")).toBeTruthy();
    expect(screen.getByText("ahead of similar funds, from its own history")).toBeTruthy();
    expect(aumBrief({ ...W, status: "moved, then reversed" })).toMatch(/Moved, then reversed\.$/);
    expect(document.body.textContent).toContain("“moved, then reversed” if it has since given most of the move back");
  });
});
