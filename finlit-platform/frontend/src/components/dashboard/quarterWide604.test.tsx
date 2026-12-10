// @vitest-environment jsdom
// Task #604 (Chinmay, 7 Dec 2026, /dashboard): "make it like this as shown in 2nd image". The expanded view of Latest quarter results: a quarter
// to pick, three figures, the table with logos, the growth chart and the links. The crossed-out "Quarterly takeaway" panel is not drawn.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { render, screen, within, cleanup, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Financials } from "../../lib/api";

const PERIODS = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"];
const fin = (rev: (number | null)[], np: (number | null)[], periods = PERIODS) => ({ quarterly: { pl: { periods, rows: { revenue: rev, net_profit: np } } } }) as unknown as Financials;
const DATA: Record<string, Financials> = {
  AAA: fin([100, 105, 110, 115, 120], [10, 11, 12, 13, 15]),          // Sep 2026 against Sep 2025: revenue +20%, profit +50%
  BBB: fin([200, 200, 200, 210, 180], [20, 20, 20, 20, 18]),          // revenue −10%, profit −10%
  CCC: fin([50, 60, 70], [5, 6, 7], ["Sep 2025", "Dec 2025", "Mar 2026"]),   // no Sep 2026 results yet
};
vi.mock("../../lib/api", () => ({ apiGet: (url: string) => Promise.resolve(DATA[url.split("/")[3]]) }));
vi.mock("../CoLogo", () => ({ CoLogo: ({ symbol }: { symbol: string }) => <span className="gs-logo" data-logo={symbol} /> }));

import { QuarterWide, chg, lineFor, niceStep, qKey, PER_CO } from "./QuarterWide604";

const css = readFileSync(join(__dirname, "..", "..", "styles", "quarter604.css"), "utf8");
afterEach(cleanup);

const show = (symbols: string[]) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter><QuarterWide symbols={symbols} names={new Map([["AAA", "Alpha Ltd"], ["BBB", "Beta Ltd"], ["CCC", "Gamma Ltd"]])} /></MemoryRouter>
  </QueryClientProvider>);

describe("task #604: the sums", () => {
  it("orders quarters by date and refuses anything that is not a month and a year", () => {
    expect(qKey("Sep 2026")! - qKey("Sep 2025")!).toBe(12);
    expect(qKey("Dec 2025")! < qKey("Mar 2026")!).toBe(true);
    expect(qKey("FY2026")).toBeNull(); expect(qKey("Sept 2026")).toBeNull();
  });
  it("change is against the absolute base and is empty without a base", () => {
    expect(chg(120, 100)).toBe(20); expect(chg(-5, -10)).toBe(50); expect(chg(10, 0)).toBeNull(); expect(chg(null, 10)).toBeNull();
  });
  it("YoY is the same quarter a year earlier and QoQ the quarter three months earlier, only when they are on file", () => {
    const l = lineFor("AAA", "Alpha Ltd", DATA.AAA, "Sep 2026")!;
    expect(l.revYoy).toBeCloseTo(20); expect(l.profitYoy).toBeCloseTo(50); expect(l.revQoq).toBeCloseTo((120 / 115 - 1) * 100);
    expect(lineFor("CCC", null, DATA.CCC, "Sep 2026")).toBeNull();
    const m = lineFor("CCC", null, DATA.CCC, "Mar 2026")!;
    expect(m.revYoy).toBeNull(); expect(m.revQoq).toBeCloseTo((70 / 60 - 1) * 100);
  });
  it("the chart's scale steps are tidy", () => {
    expect(niceStep(60)).toBe(20); expect(niceStep(8)).toBe(2); expect(niceStep(0)).toBe(1); expect(niceStep(100)).toBe(25);
  });
});

describe("task #604: the expanded view, as the 2nd image", () => {
  it("shows the heading, the quarter picker, the three figures, the table, the chart and the links, and no takeaway panel", async () => {
    const { container } = show(["AAA", "BBB", "CCC"]);
    await screen.findByLabelText("Quarter");
    expect(screen.getByRole("heading", { name: "Quarterly performance" })).toBeTruthy();
    expect((screen.getByLabelText("Quarter") as HTMLSelectElement).value).toBe("Sep 2026");
    const figs = [...container.querySelectorAll(".q6-fig")].map((f) => f.textContent);
    expect(figs).toEqual(["Companies reporting2of 3 in this view", "Revenue growth+5.0%Average YoY*", "Profit growth+20.0%Average YoY*"]);
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    expect(rows.map((r) => r.querySelector("th")?.textContent)).toEqual(["Company", "AAAAlpha Ltd", "BBBBeta Ltd", "CCCNo Sep 2026 results on file yet"]);
    expect(rows[1].querySelector("[data-logo=AAA]")).toBeTruthy();
    expect([...rows[2].querySelectorAll("td")].map((c) => c.textContent)).toEqual(["₹180 Cr", "−10.0%", "−14.3%", "₹18 Cr", "−10.0%", "−10.0%"]);
    expect(rows[2].querySelectorAll("td.down")).toHaveLength(4);
    expect(screen.getByRole("heading", { name: "Quarterly growth comparison" })).toBeTruthy();
    expect(screen.getByRole("img").getAttribute("aria-label")).toContain("AAA: revenue +20.0%, profit +50.0%");
    expect(screen.getByRole("link", { name: /See all quarter results/ }).getAttribute("href")).toBe("/results");
    expect(screen.getByRole("link", { name: /Filter by sector/ }).getAttribute("href")).toBe("/results?view=industries");
    expect(screen.getByRole("link", { name: /View all companies/ }).getAttribute("href")).toBe("/results?view=companies");
    expect(container.textContent).not.toMatch(/takeaway/i);
    expect(container.textContent).toContain("Information only, not investment advice.");
  });
  it("picking an older quarter recomputes the figures and the table", async () => {
    show(["AAA", "BBB", "CCC"]);
    await screen.findByLabelText("Quarter");
    fireEvent.change(screen.getByLabelText("Quarter"), { target: { value: "Mar 2026" } });
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    expect(rows).toHaveLength(4);                                        // all three companies have Mar 2026
    expect(screen.getByText("3")).toBeTruthy();
  });
  it("the company column reads left like the site's other name columns; the chart keeps its text size and scrolls on a phone", () => {
    const src = readFileSync(join(__dirname, "QuarterWide604.tsx"), "utf8");
    expect(src.match(/className="fp-l"/g)).toHaveLength(3);
    expect(css).toMatch(/\.q6-chart-w \{[^}]*overflow-x: auto;/);
    expect(css).toMatch(/^\.q6-chart \.q6-rev \{/m);                    // the chart keeps its colours in the enlarged dialog, outside .dsh
    expect(css).toMatch(/\.dsh \.q6 \{[^}]*grid-template-columns: minmax\(0, 1fr\)/);
    expect(PER_CO).toBeGreaterThanOrEqual(96);
    expect(css).not.toMatch(/:\s*#[0-9a-f]{3,6}\b/i);                       // tokens only
  });
});
