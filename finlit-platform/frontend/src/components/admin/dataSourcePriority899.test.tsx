// @vitest-environment jsdom
// For #899 (22 Dec 2026): Console > Data source shows, for each copied period the night asked of the platform first, what the platform holds.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PriorityPeriods } from "./DataSourceAdmin";

const row = (symbol: string, part: string, verdict: string, ties: boolean | null) =>
  ({ symbol, statement: "consolidated", part, period: "2026-03-31", copies: "2025-03-31", verdict, same: null, shared: 10, ties, storedCopy: true });

describe("copied periods asked of the platform", () => {
  it("shows each period's verdict in words and whether its lines add up", () => {
    render(<PriorityPeriods p={{ night: "2026-12-22", periods: [row("TIMKEN", "pl_quarterly", "platform differs", true), row("MMTC", "pl_quarterly", "platform = copy", null),
      row("NATIONALUM", "bs_annual", "not on platform", null)] }} />);
    expect(screen.getByRole("heading", { name: "Copied periods asked of the platform" })).toBeTruthy();
    expect(screen.getByText(/Night of 2026-12-22/)).toBeTruthy();
    const t = screen.getByTestId("prio-TIMKEN-pl_quarterly");
    expect(t.textContent).toContain("Quarterly profit and loss");
    expect(t.textContent).toContain("different figures (possibly the real ones)");
    expect(t.textContent).toContain("yes");
    expect(screen.getByTestId("prio-MMTC-pl_quarterly").textContent).toContain("the same copied figures");
    expect(screen.getByTestId("prio-NATIONALUM-bs_annual").textContent).toContain("not on the platform");
    expect(screen.getByTestId("prio-NATIONALUM-bs_annual").textContent).toContain("Balance sheet");
  });

  it("shows nothing before the first night", () => {
    const { container } = render(<PriorityPeriods p={null} />);
    expect(container.innerHTML).toBe("");
  });
});

describe("where the platform's answers come from", () => {
  it("names each dataset's source in words, and says when there was nothing to ask", async () => {
    const { SourcesPerDataset } = await import("./DataSourceAdmin");
    render(<SourcesPerDataset labels={{ statements: "Financial statements", announcements: "Announcements" }} s={{ night: "2026-12-22", datasets: {
      statements: { source: "finedge-copy", status: 200, path: "/financials/TCS" }, announcements: { source: "platform", status: 200, path: "/corp-announcements" },
      profile: { source: null, status: null, path: null, note: "no stored request to ask" } } }} />);
    expect(screen.getByTestId("src-statements").textContent).toContain("Financial statements");
    expect(screen.getByTestId("src-statements").textContent).toContain("its stored copy of FinEdge");
    expect(screen.getByTestId("src-announcements").textContent).toContain("its own sources");
    expect(screen.getByTestId("src-profile").textContent).toContain("no stored request to ask");
  });
});
