// @vitest-environment jsdom
// Task #675 (L9): the data checks panel in Console > Data health. Made-up results only.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { DataChecks, type DataChecksResult } from "./DataChecks";

const RESULT: DataChecksResult = {
  at: "2026-12-18T18:40:00Z", date: "2026-12-18", level: "red", stoppedAtLimit: false, secondSource: null, seconds: 12.4,
  checks: [
    { key: "sources", label: "Twenty companies against a second source", level: "red", checked: 20, bad: 1, message: "20 checked, 1 with a difference; 20 parts not checked",
      findings: [{ symbol: "ZZB", field: "close", level: "red", message: "ZZB close on 2026-12-17: FinLit ₹520.00, the exchange (NSE) ₹505.00, 2.97% apart (tolerance 0.5%)" }],
      notChecked: ["ZZA quarter: no Upstox token on the server, so no second source for quarterly results"], examples: [] },
    { key: "actions", label: "Splits and bonuses end to end", level: "green", checked: 4, bad: 0, message: "4 checked, nothing found", findings: [], notChecked: [], examples: [] },
    { key: "dates", label: "Last-updated dates agree", level: "amber", checked: 40, bad: 1, message: "40 checked, 1 with a difference", findings: [{ symbol: "ZZG", field: "sitemapLastmod", level: "amber", message: "ZZG: the sitemap's lastmod is 30 days older than the page" }], notChecked: [], examples: [] },
  ],
};

describe("DataChecks (task #675)", () => {
  afterEach(cleanup);
  it("says what the checks do before their first run", () => {
    render(<DataChecks r={null} />);
    expect(screen.getByText(/have not run yet/)).toBeTruthy();
    expect(screen.getByText(/They only read/)).toBeTruthy();
  });
  it("shows each check's level, its differences and what was not checked", () => {
    render(<DataChecks r={RESULT} />);
    expect(screen.getByText(/Quarterly results second source: none \(no Upstox token on the server\)/)).toBeTruthy();   // the run line
    expect(screen.getByText(/ZZA quarter: no Upstox token/)).toBeTruthy();                                                // the not-checked list
    expect(screen.getByText(/Twenty companies against a second source/)).toBeTruthy();
    expect(screen.getByText(/FinLit ₹520.00, the exchange \(NSE\) ₹505.00/)).toBeTruthy();
    expect(screen.getByText("1 not checked, and why")).toBeTruthy();
    expect(screen.getAllByText("Red").length).toBe(2);
    expect(screen.getByText("Green")).toBeTruthy();
    expect(screen.queryByRole("link")).toBeNull();                                                                        // no link unless a finding has one
  });
  it("links a finding to its filing and announcement (task #935)", () => {
    render(<DataChecks r={{ ...RESULT, checks: [{ key: "shares", label: "Market value against the share count held, every company", level: "amber", checked: 5000, bad: 1,
      message: "5000 companies compared", notChecked: [], examples: [], findings: [{ symbol: "ZZH", field: "marketCap", level: "amber", message: "ZZH market value",
        links: [{ label: "results filing", url: "https://example.com/r.pdf" }, { label: "announcement", url: "https://example.com/a.pdf" }] }] }] }} />);
    expect(screen.getAllByRole("link", { hidden: true }).map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["results filing", "https://example.com/r.pdf"], ["announcement", "https://example.com/a.pdf"]]);
  });
});
