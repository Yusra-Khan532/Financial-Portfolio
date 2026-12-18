// @vitest-environment jsdom
// Console > FinLit AI > Industry KPIs (task #763): what the doc-kpis job has read and kept, per industry, and the statement rows.
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { KpiCoverage, quarterOf, type KpiCoverageData } from "./KpiCoverage";

const asked: string[] = [];
const data: KpiCoverageData = {
  industries: [{ industry: "Banks", key: "banks", companies: 41, documents: 120, read: 30, withValues: 28, values: 640, companiesWithValues: 22, newest: "2026-09-30" },
    { industry: "Cement & Cement Products", key: "cement", companies: 46, documents: 80, read: 0, withValues: 0, values: 0, companiesWithValues: 0, newest: null }],
  statements: { values: 31250, companies: 2100, at: "2026-12-18T04:00:00Z" }, documentsRead: 30, spentUsd: 0.21 };
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (path: string) => { asked.push(path); return data; } }));
afterEach(() => { cleanup(); asked.length = 0; });

describe("KpiCoverage", () => {
  it("names the quarter of a period end", () => {
    expect([quarterOf("2026-09-30"), quarterOf("2026-03-31"), quarterOf("2026-06-30"), quarterOf("2026-12-31"), quarterOf(null), quarterOf("x")])
      .toEqual(["Q2 FY27", "Q4 FY26", "Q1 FY27", "Q3 FY27", "—", "—"]);
  });
  it("shows each industry's documents, reads and values, and the statement rows", async () => {
    render(<QueryClientProvider client={new QueryClient()}><KpiCoverage /></QueryClientProvider>);
    await waitFor(() => expect(screen.getByText("Banks")).toBeTruthy());
    expect(asked).toEqual(["/api/admin/kpis/coverage"]);
    const banks = screen.getByText("Banks").closest("tr")!;
    expect(within(banks).getAllByRole("cell").map((c) => c.textContent)).toEqual(["41", "120", "30", "28", "640", "22", "Q2 FY27"]);
    expect(screen.getByText("Cement & Cement Products").closest("tr")!.lastElementChild!.textContent).toBe("—");
    expect(screen.getByText(/31,250 values for 2,100 companies/)).toBeTruthy();
    expect(screen.getByText(/Documents read so far: 30, \$0\.21 in all/)).toBeTruthy();
  });
});
