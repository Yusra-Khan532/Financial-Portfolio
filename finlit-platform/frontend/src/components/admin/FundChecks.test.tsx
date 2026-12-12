// @vitest-environment jsdom
// Task #656 (F): Console > Data health, the nightly fund check's report: the counts by figure and rule, the failures by scheme, figure, source value,
// site value and days stale, the filters that ask the server again, and the limits in use.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { FundChecksAdmin, fundChecksUrl, runTotal, type FundChecks } from "./FundChecks";

const asked: string[] = [];
const data: FundChecks = {
  job: { status: "ok", at: "2026-12-13T19:30:00+00:00" },
  latest: { at: "2026-12-13T19:30:00+00:00", findings: 3, counts: { nav: { stale: 1 }, premium: { review: 1 }, r1y: { mismatch: 1 } },
    checked: { nav: { schemes: 14000 } }, held: { schemes: 1, etfs: 0 }, seconds: 41 },
  limits: [{ param: "premium_pct", value: 10, unit: "%", note: "ETF premium to NAV: beyond this either way the figure goes to review" }],
  labels: { nav: "NAV", premium: "Premium to NAV", r1y: "1-year return" },
  whenFails: { nav: "Amber date on the site; listed here", premium: "To be reviewed before it is shown", returns: "Cell hidden on the list; listed here" },
  runs: [{ at: "2026-12-13T19:30:00+00:00", counts: { nav: { stale: 1 }, premium: { review: 1 }, r1y: { mismatch: 1 } }, seconds: 41 }],
  byHouse: [{ house: "Mirae Asset", count: 1 }],
  total: 3, limit: 200, offset: 0,
  rows: [
    { kind: "mf", key: "120503", figure: "nav", rule: "stale", name: "ZZ Large Cap Fund - Direct Growth", house: "ZZ", source: "AMFI daily NAV file (NAVAll.txt)",
      sourceValue: "45.1234", siteValue: "44.9", sourceDate: "2026-12-12", siteDate: "2026-12-11", daysStale: 1, note: "AMFI has a newer NAV than the site", firstSeen: "2026-12-13", link: "/funds/120503" },
    { kind: "etf", key: "MAFANG", figure: "premium", rule: "review", name: "Mirae Asset NYSE FANG+ ETF", house: "Mirae Asset", source: "NSE close against AMFI NAV of the same day",
      sourceValue: "limit ±10%", siteValue: "+68.40%", sourceDate: "2026-12-11", siteDate: "2026-12-11", daysStale: null, note: null, firstSeen: "2026-12-13", link: "/etfs/MAFANG" },
  ],
};
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (path: string) => { asked.push(path); return data; } }));
afterEach(() => { cleanup(); asked.length = 0; });
const show = () => render(<MemoryRouter><QueryClientProvider client={new QueryClient()}><FundChecksAdmin /></QueryClientProvider></MemoryRouter>);

describe("the fund check report", () => {
  it("asks for the filters it is given", () => {
    expect(fundChecksUrl({ figure: "", rule: "", q: " ", limit: 200 })).toBe("/api/admin/fund-checks?limit=200");
    expect(fundChecksUrl({ figure: "ter", rule: "missing", q: "Mirae Asset", limit: 400 })).toBe("/api/admin/fund-checks?figure=ter&rule=missing&q=Mirae+Asset&limit=400");
    expect(runTotal(data.runs[0].counts)).toBe(3);
  });

  it("shows the counts, then each failure with its source value, site value and days stale, linked to its page", async () => {
    show();
    expect(await screen.findByRole("heading", { name: "Fund figures checked against their sources" })).toBeTruthy();
    const counts = (await screen.findAllByRole("table"))[0];
    expect(within(counts).getByRole("rowheader", { name: "Premium to NAV" })).toBeTruthy();
    expect(within(counts).getByText("To be reviewed before it is shown")).toBeTruthy();
    const rows = screen.getAllByRole("table")[1];
    const nav = within(rows).getByRole("link", { name: "ZZ Large Cap Fund - Direct Growth" });
    expect(nav.getAttribute("href")).toBe("/funds/120503");
    const tr = nav.closest("tr")!;
    expect(tr.textContent).toContain("45.1234");
    expect(tr.textContent).toContain("44.9");
    expect(tr.textContent).toContain("Behind the source");
    expect(within(rows).getByRole("link", { name: "Mirae Asset NYSE FANG+ ETF" }).getAttribute("href")).toBe("/etfs/MAFANG");
    expect(within(rows).getByText("+68.40%")).toBeTruthy();
    expect(screen.getByText(/premium_pct/)).toBeTruthy();
    expect(screen.getByText(/returns held back on 1 scheme and 0 ETFs/)).toBeTruthy();
  });

  it("a count lists that figure and rule; the search asks the server", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Premium to NAV: To review, 1" }));
    await waitFor(() => expect(asked.at(-1)).toBe("/api/admin/fund-checks?figure=premium&rule=review&limit=200"));
    fireEvent.change(screen.getByLabelText("Scheme, fund house or code"), { target: { value: "Mirae" } });
    await waitFor(() => expect(asked.at(-1)).toContain("q=Mirae"));
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    await waitFor(() => expect(asked.at(-1)).toBe("/api/admin/fund-checks?limit=200"));
  });

  it("sits in Console > Data health and uses colour tokens only", () => {
    const here = resolve(__dirname, "../..");
    expect(readFileSync(resolve(here, "pages/Console.tsx"), "utf8")).toMatch(/tab === "data" && <>[^\n]*<FundChecksAdmin \/>/);
    expect(readFileSync(resolve(here, "styles/fundchecks.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "")).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(/i);
  });
});
