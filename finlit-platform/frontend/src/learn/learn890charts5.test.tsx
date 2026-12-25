// @vitest-environment jsdom
// Task #890 follow-up (FinLit AI A14, the plan's "5 or more charts per report" row): the company-by-company charts (kind "rank": revenue growth,
// operating margin, P/E, one-year return). Each writes every figure beside its bar and in its table, with the group's figure, its source and
// date; a value below zero grows from the middle line and is written with its sign (the true minus), so the chart never depends on colour alone.
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ReportCharts, type ReportChart } from "./ReportCharts";

afterEach(cleanup);

const R: ReportChart = {
  id: "returns", kind: "rank", title: "One-year return of the largest companies", unit: "%", x: ["UltraTech Cement Ltd", "Ambuja Cements Ltd", "ACC Ltd"],
  series: [{ name: "One-year return", values: [4.4, -36.3, null] }], source: "FinLit data (the screener's figures, from NSE closing prices and filings)",
  asOf: "2026-12-18", note: "The median covers the companies worth ₹100 Cr or more.", table: { head: ["Company", "One-year return"], rows: [] },
  ref: { label: "The group's median", value: -25.4 },
};
const P: ReportChart = {
  id: "pe", kind: "rank", title: "P/E of the largest companies", unit: "×", x: ["HDFC Bank Ltd", "ICICI Bank Ltd", "State Bank Of India"],
  series: [{ name: "P/E", values: [16.8, 20.2, 11.1] }], source: "FinLit data", asOf: "2026-12-18", note: "No P/E: Yes Bank Ltd.",
  table: { head: ["Company", "P/E"], rows: [] }, ref: { label: "The group's median", value: 9.4 },
};

describe("company-by-company charts (task #890, five charts a report)", () => {
  it("writes each company's figure, its sign and the group's figure, in the list and in the table", () => {
    const { container } = render(<ReportCharts charts={[R]} />);
    const fig = container.querySelector("figure.lkc-rank")!;
    expect(fig.getAttribute("aria-label")).toBe(R.title);
    expect(fig.classList.contains("has-neg")).toBe(true);
    const vals = Array.from(fig.querySelectorAll(".lkc-bars .lkc-val")).map((e) => e.textContent);
    expect(vals).toEqual(["4.4%", "−36.3%", "not available"]);
    expect(fig.querySelectorAll(".lkc-bars li.is-neg")).toHaveLength(1);
    expect(fig.querySelector(".lkc-ref")!.textContent).toBe("The group's median: −25.4%");
    const rows = Array.from(fig.querySelectorAll("details tbody tr")).map((r) => r.textContent);
    expect(rows).toEqual(["UltraTech Cement Ltd4.4%", "Ambuja Cements Ltd−36.3%", "ACC Ltdnot available", "The group's median−25.4%"]);
    const src = fig.querySelector(".achart-src")!.textContent!;
    expect(src).toContain("Source: FinLit data");
    expect(src).toContain("figures of 18 Dec 2026");
    expect(src).toContain("The median covers the companies worth ₹100 Cr or more.");
  });

  it("a negative bar grows left of the middle line, a positive one right of it; without negatives bars start at the edge", () => {
    const { container } = render(<ReportCharts charts={[R, P]} />);
    const [ret, pe] = Array.from(container.querySelectorAll("figure.lkc-rank")) as HTMLElement[];
    const fills = Array.from(ret.querySelectorAll(".lkc-fill")) as HTMLElement[];
    expect(fills[0].style.marginLeft).toBe("50%");
    expect(parseFloat(fills[1].style.marginLeft) + parseFloat(fills[1].style.width)).toBeCloseTo(50, 5);
    expect(pe.classList.contains("has-neg")).toBe(false);
    const pf = Array.from(pe.querySelectorAll(".lkc-fill")) as HTMLElement[];
    expect(pf[1].style.width).toBe("100%");
    expect(pf[0].style.marginLeft).toBe("");
    expect(Array.from(pe.querySelectorAll(".lkc-val")).map((e) => e.textContent)).toEqual(["16.8×", "20.2×", "11.1×"]);
    expect(pe.querySelector(".lkc-unit")!.textContent).toBe("P/E, times");
  });
});
