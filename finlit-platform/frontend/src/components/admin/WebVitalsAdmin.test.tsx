// @vitest-environment jsdom
// Console > Visitors, "Page speed for real visitors" (task #672): p75 per page type and day by day, each with its rating in words, the period, the
// screen and the page type sent to the server. The numbers here are made up.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { VitalsReport } from "./WebVitalsAdmin";

const asked: string[] = [];
let REPORT: VitalsReport;
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async (url: string) => { asked.push(url); return REPORT; } }));
import { WebVitalsAdmin, shown } from "./WebVitalsAdmin";

const m = (p75: number, rating: "good" | "needs-improvement" | "poor", n: number, good: number, poor = 0) => ({ p75, rating, n, good, poor });
const base = (): VitalsReport => ({
  from: "2026-11-21", to: "2026-12-18", days: 28, kind: "", device: "", measuringSince: "2026-12-17", sample: 5,
  overall: { lcp: m(3120, "needs-improvement", 40, 55, 20), inp: m(140, "good", 22, 90), cls: m(0.04, "good", 40, 95), fcp: m(1500, "good", 40, 80), ttfb: m(650, "good", 40, 85) },
  pages: [{ kind: "company", loads: 30, measures: { lcp: m(4300, "poor", 30, 40, 30), cls: m(0.12, "needs-improvement", 30, 60, 5) } },
          { kind: "glossary", loads: 10, measures: { lcp: m(1400, "good", 10, 100) } }],
  daily: [{ day: "2026-12-17", measures: { lcp: m(2900, "needs-improvement", 12, 50) } }, { day: "2026-12-18", measures: { lcp: m(3300, "needs-improvement", 28, 52) } }],
  thresholds: { lcp: { good: 2500, poor: 4000 }, inp: { good: 200, poor: 500 }, cls: { good: 0.1, poor: 0.25 }, fcp: { good: 1800, poor: 3000 }, ttfb: { good: 800, poor: 1800 } },
  how: "Measured in visitors' own browsers on one page load in 5. Nothing identifies a person.",
});
const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><WebVitalsAdmin /></QueryClientProvider>);
afterEach(() => { cleanup(); asked.length = 0; });

describe("Console > Visitors, page speed for real visitors", () => {
  it("writes each measure as Google's report does", () => {
    expect([shown("lcp", 3120), shown("inp", 140.4), shown("cls", 0.04), shown("ttfb", 650), shown("lcp", 12_400)]).toEqual(["3.12 s", "140 ms", "0.04", "0.65 s", "12.4 s"]);
  });

  it("shows the p75 of every measure with its rating in words, per page type and day by day (newest first)", async () => {
    REPORT = base(); open();
    await screen.findByRole("heading", { name: "Page speed for real visitors" });
    const t = document.body.textContent!;
    expect(t).toContain("Nothing identifies a person.");
    expect(t).toContain("Measuring since");
    expect(t).toMatch(/3\.12 s.*LCP p75.*Needs work, 55% good of 40/);
    const rows = screen.getAllByRole("table")[0].querySelectorAll("tbody tr");
    expect([...rows].map((r) => r.querySelector("td")!.textContent)).toEqual(["Company pages", "Glossary"]);
    expect(rows[0].textContent).toContain("4.30 sPoor");
    expect(rows[0].textContent).toContain("0.12Needs work");
    expect(rows[0].textContent).toContain("—");                                    // a measure with nothing yet says so
    const days = screen.getAllByRole("table")[1].querySelectorAll("tbody tr");
    expect(days[0].textContent).toMatch(/18 Dec.*28.*3\.30 s/);
    expect(screen.getByText("4.30 s").className).toContain("vit-poor");
  });

  it("asks the server for the chosen period, screen and page type", async () => {
    REPORT = base(); open();
    await screen.findByRole("heading", { name: "By page type (p75)" });
    expect(asked[0]).toBe("/api/admin/vitals?days=28&device=&kind=");
    fireEvent.click(screen.getByRole("tab", { name: "Phone" }));
    fireEvent.click(screen.getByRole("tab", { name: "Last 7 days" }));
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "company" } });
    await screen.findByRole("heading", { name: "Day by day (p75)" });
    await vi.waitFor(() => expect(asked).toContain("/api/admin/vitals?days=7&device=mobile&kind=company"));
  });

  it("says plainly when nothing has been measured yet", async () => {
    REPORT = { ...base(), measuringSince: null, overall: {}, pages: [], daily: [] }; open();
    await screen.findByRole("heading", { name: "Page speed for real visitors" });
    expect(document.body.textContent).toContain("Nothing measured yet.");
    expect(screen.getAllByText("No page loads measured in this period yet.")).toHaveLength(2);
  });
});
