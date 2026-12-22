// @vitest-environment jsdom
// Console > FinLit AI > Scorecard (task #761): the FinLit AI plan's eight measures, each with its target, where it stands, its number, its lines, its
// date and its source; a measure not recorded yet says so.
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiScorecard, CoverageTable, day, summary, type Scorecard } from "./AiScorecard";

const asked: string[] = [];
const row = (key: string, name: string, status: Scorecard["rows"][number]["status"], value: string, lines: string[] = [], asOf: string | null = null) =>
  ({ key, name, target: `the ${name} target`, status, value, lines, asOf, source: `${name} source`, numbers: {} });
const data: Scorecard = { today: "2026-12-18", windowDays: 7, freshDays: 30, builtAt: "2026-12-18T02:00:00+00:00",
  counts: { met: 1, short: 2, partial: 2, not_measured: 2, error: 1 },
  rows: [row("untraced", "Figures without a source", "short", "3 of 40 lines with a figure had no source mark", ["Fresh answers, last 7 days counted: 12."]),
    row("correct", "Correct figures", "not_measured", "No correctness run yet"),
    row("pagehit", "Right page in the first 6", "met", "61.7% (funnel + re-ranked, 60 questions)", [], "2026-12-14"),
    row("h2h", "Head-to-head", "partial", "10 passes of 13 asked (the other AI: 12 of 26)", [], "2026-12-11"),
    row("fresh", "Freshness", "error", "Could not be read just now"),
    row("coverage", "Coverage", "short", "0 companies, 5 industries with a deep document"),
    row("cost", "Cost", "partial", "₹1.20 an answer"),
    row("speed", "Speed", "not_measured", "Not timed yet")] };
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (path: string) => { asked.push(path); return data; } }));
afterEach(() => { cleanup(); asked.length = 0; });
const show = () => render(<QueryClientProvider client={new QueryClient()}><AiScorecard /></QueryClientProvider>);

describe("the scorecard's words", () => {
  it("sums the measures by where they stand, in the plan's order", () => {
    expect(summary(data.counts)).toBe("1 target met, 2 short of the target, 2 part measured, 2 not measured yet, 1 not read just now");
    expect(summary({ met: 0 })).toBe("No measure read");
  });
  it("writes dates in India time", () => {
    expect(day("2026-12-14")).toBe("14 Dec 2026");
    expect(day("2026-12-17T20:00:00+00:00")).toBe("18 Dec 2026");
    expect(day(null)).toBe("");
    expect(day("not a date")).toBe("");
  });
});

describe("the scorecard card", () => {
  it("shows the eight measures in the plan's order with target, status, value, lines, source and date", async () => {
    show();
    const items = await screen.findAllByRole("listitem", { name: undefined });
    const rows = items.filter((li) => li.classList.contains("asc-row"));
    expect(asked).toEqual(["/api/admin/ai-scorecard"]);
    expect(rows.map((r) => r.getAttribute("data-key"))).toEqual(["untraced", "correct", "pagehit", "h2h", "fresh", "coverage", "cost", "speed"]);
    const first = within(rows[0]);
    expect(first.getByRole("heading", { name: "Figures without a source" })).toBeTruthy();
    expect(first.getByText("Short of the target")).toBeTruthy();
    expect(first.getByText("3 of 40 lines with a figure had no source mark")).toBeTruthy();
    expect(first.getByText("Target: the Figures without a source target")).toBeTruthy();
    expect(first.getByText("Fresh answers, last 7 days counted: 12.")).toBeTruthy();
    expect(within(rows[2]).getByText("Right page in the first 6 source · 14 Dec 2026")).toBeTruthy();
    expect(within(rows[4]).getByText("Not read just now")).toBeTruthy();
    expect(rows[2].className).toContain("asc-met");
    expect(screen.getByText("1 target met, 2 short of the target, 2 part measured, 2 not measured yet, 1 not read just now")).toBeTruthy();
  });
});

describe("the coverage table (plan A8, task #823)", () => {
  it("shows each family's three checks and says every gap in words", () => {
    render(<CoverageTable families={[
      { key: "deals", name: "Bulk, block and short-selling deals", read: "yes", inDoc: "no", fresh: "yes", lastRun: "2026-12-18T01:00:00+00:00",
        freshWindow: "36 h", docs: 0, rows: 120500, gaps: ["No Learn document carries it."], note: "", covered: false },
      { key: "member", name: "The member's own data", read: "yes", inDoc: "n/a", fresh: "n/a", lastRun: null, freshWindow: "36 h", docs: null, rows: null,
        gaps: [], note: "Private: never in a shared document.", covered: true }]} />);
    const deals = screen.getByText("Bulk, block and short-selling deals").closest("tr")!;
    expect(within(deals).getByText("No").className).toContain("asc-cov-no");
    expect(within(deals).getByText(/No Learn document carries it/)).toBeTruthy();
    expect(deals.textContent).toContain("1,20,500 rows");
    const member = screen.getByText("The member's own data").closest("tr")!;
    expect(within(member).getAllByText("Not applicable")).toHaveLength(2);
    expect(member.textContent).toContain("None");
  });
});
