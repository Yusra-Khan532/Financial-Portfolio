// The scenario planner as drawn: a solid reported line, dotted case lines, the three case names, the note and the disclaimer, and no advice words.
import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { Table } from "../lib/api";
import { scenarioStart, type Start } from "../lib/scenario";
import { ScenarioPlanner, ScenarioView } from "./ScenarioPlanner";

const BANNED = /\b(buy|sell|hold|target|best|recommend\w*|guarantee\w*|will reach|will grow)\b/i;
const PL: Table = {
  unit: "Cr", period: "annual", periods: ["FY22", "FY23", "FY24", "FY25", "FY26"], periodEnds: ["", "", "", "", ""],
  rows: {
    revenue: [700, 1000 / 1.331, 1000 / 1.21, 1000 / 1.1, 1000], operating_profit: [140, 150, 165, 180, 200], other_income: [14, 15, 17, 18, 20], finance_costs: [30, 30, 30, 25, 30],
    depreciation: [28, 30, 33, 36, 40], profit_before_tax: [96, 105, 119, 137, 150], tax: [24, 26.25, 29.75, 34.25, 37.5], net_profit: [72, 78.75, 89.25, 102.75, 112.5],
  },
};
const start = (): Start => { const s = scenarioStart(PL); if (!s.available) throw new Error(s.reason); return s; };
const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/&amp;/g, "&");

describe("ScenarioView", () => {
  const html = renderToStaticMarkup(<ScenarioView s={start()} />);
  it("draws the reported years solid and each case dotted, in both charts", () => {
    const rep = html.match(/<path class="ol-sc-rep"[^>]*>/g) ?? [];
    expect(rep.length).toBe(2);                                                    // one continuous solid line per chart
    rep.forEach((p) => expect(p).not.toContain("stroke-dasharray"));
    const cases = html.match(/<path class="ol-sc-line"[^>]*>/g) ?? [];
    expect(cases.length).toBe(6);                                                  // three cases x two charts
    cases.forEach((p) => { expect(p).toContain('stroke-dasharray="2 5"'); expect(p).toContain('stroke-linecap="round"'); });
    expect(html).toContain("Forecast starts FY27");
    expect((html.match(/fill="var\(--s1\)"/g) ?? []).length).toBeGreaterThanOrEqual(30);   // hollow dots: 5 years x 3 cases x 2 charts
  });
  it("joins every case line at the latest reported year", () => {
    const rep = (html.match(/<path class="ol-sc-rep"[^>]*d="([^"]+)"/) ?? [])[1] as string;
    const last = rep.split(/[ML]/).filter(Boolean).pop();
    const first = ((html.match(/<path class="ol-sc-line"[^>]*d="M([^L]+)L/) ?? [])[1]);
    expect(first).toBe(last);
  });
  it("names the three cases, never bear/bull or worst/best", () => {
    const t = text(html);
    for (const c of ["Lower case", "Middle case", "Higher case"]) expect(t).toContain(c);
    expect(t).not.toMatch(/\b(bear|bull|worst|best)\b/i);
  });
  it("shows one slider and one number box per driver per case, with the company's figure", () => {
    expect((html.match(/type="range"/g) ?? []).length).toBe(12);
    expect((html.match(/inputMode="decimal"|inputmode="decimal"/g) ?? []).length).toBe(12);
    const t = text(html);
    expect(t).toContain("Company: +10.0% a year (3-year compound, FY23 to FY26)");
    expect(t).toContain("Company: 20.0% in FY26"); expect(t).toContain("Company: 25.0% in FY26");
    expect(t).toContain("Reset to the company's figures");
  });
  it("tables each case year by year from the reported year", () => {
    expect((html.match(/class="ol-ctable ol-sc-yy"/g) ?? []).length).toBe(3);
    expect(text(html)).toMatch(/FY27\s+1,100\s+126/);                              // Middle case year 1: revenue 1,100, net profit 126
  });
  it("carries the note and the disclaimer, and no advice words", () => {
    const t = text(html);
    expect(t).toContain("If these assumptions held. Not a prediction or advice.");
    expect(t).toContain("Information only, not investment advice.");
    expect(t).not.toMatch(BANNED); expect(html).not.toMatch(BANNED);                // the words on screen and in every label
  });
});

describe("ScenarioPlanner", () => {
  it("explains in plain English why a lender has no scenarios", () => {
    const html = renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><ScenarioPlanner sym="HDFCBANK" isLender name="HDFC Bank Ltd" statement="consolidated" /></QueryClientProvider>);
    const t = text(html);
    expect(t).toContain("Scenario planner"); expect(t).toContain("No scenarios for this company."); expect(t).toMatch(/This is a bank or lender\./);
    expect(html).not.toContain('type="range"'); expect(t).not.toMatch(BANNED);
  });
});
