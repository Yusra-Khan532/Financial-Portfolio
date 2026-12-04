// @vitest-environment jsdom
// Task #491: the Portfolio Overlap & Diversification section of /funds/compare, drawn from mocked portfolio answers (the maths itself: lib/fundOverlap491.test.ts).
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Holding } from "../holdings/types";
import { FundOverlap, plainName } from "./FundOverlap";

const sh = (issuer: string, pct: number, name: string): Holding => ({ name, isin: `INE${issuer}01010`, industry: "Banks", assetClass: "equity", pct, qty: null, valueLakh: null,
  stockSymbol: name.split(" ")[0].toUpperCase(), prevPct: null, change: null });
const cash = (pct: number): Holding => ({ name: "TREPS", isin: null, industry: null, assetClass: "cash", pct, qty: null, valueLakh: null, stockSymbol: null, prevPct: null, change: null });
const port = (holdings: Holding[], asOf = "2026-10-31") => ({ asOf, previousAsOf: null, source: "Test Mutual Fund, monthly portfolio disclosure", sourceUrl: "https://example.org/p.xlsx",
  holdings, exited: [], summary: { count: holdings.length, top10Pct: null, assetSplit: { equity: null, debt: null, cash: null, other: null }, industries: [] } });
// the hand-worked example: O_AB 11, O_AC 2, O_BC 2 -> average 5, score 95
const ANSWERS: Record<number, unknown> = {
  1: port([sh("001A", 10, "Xeno Bank Ltd"), sh("002A", 5, "Yarrow Power Ltd"), sh("003A", 3, "Zeta Steel Ltd"), cash(2)]),
  2: port([sh("001A", 6, "Xeno Bank Ltd"), sh("002A", 8, "Yarrow Power Ltd"), sh("004A", 4, "Walnut Foods Ltd")]),
  3: port([sh("001A", 2, "Xeno Bank Ltd"), sh("005A", 7, "Quartz Cement Ltd")]),
  4: { unavailable: "No portfolio is published for this scheme in the sources loaded." },
  5: port([sh("001A", 10, "Xeno Bank Ltd")], "2026-09-30"),
};
const FUNDS = [{ code: 1, name: "Alpha Large Cap Fund (erstwhile Alpha Bluechip Fund)" }, { code: 2, name: "Beta Flexi Cap Fund" }, { code: 3, name: "Gamma Midcap Fund" }];

beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    const code = Number(/\/api\/mf\/(\d+)\/portfolio/.exec(String(u))?.[1]);
    return new Response(JSON.stringify(ANSWERS[code] ?? { unavailable: "x" }), { status: 200, headers: { "content-type": "application/json" } });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const qc = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });
const draw = (funds = FUNDS, client = qc()) => {
  const ui = (f: typeof FUNDS) => <MemoryRouter><QueryClientProvider client={client}><FundOverlap funds={f} /></QueryClientProvider></MemoryRouter>;
  const r = render(ui(funds));
  return { ...r, redraw: (f: typeof FUNDS) => r.rerender(ui(f)) };
};
const section = () => screen.getByRole("region", { name: "Portfolio Overlap & Diversification" });
const ready = async () => waitFor(() => expect(section().getAttribute("aria-busy")).toBe("false"));

describe("task #491: the section on the compare page", () => {
  it("sits immediately below the NAV performance chart and before the numerical comparison", () => {
    // task #492 redesigned the page: the chart is the ChartCard ("Growth of ₹100") and the numbers are the DetailTable ("Detailed comparison"); the
    // section stays between the two, with nothing else in between (the page itself is checked in mf/fundCompare492.test.tsx)
    const page = readFileSync(resolve(process.cwd(), "src/pages/Funds.tsx"), "utf8");
    const lines = page.slice(page.indexOf("function FundMultiCompare")).split("\n").map((l) => l.trim()).filter((l) => l.startsWith("<"));
    const chart = lines.findIndex((l) => l.startsWith("<ChartCard ")), ov = lines.findIndex((l) => l.startsWith("<FundOverlap funds={")), numbers = lines.findIndex((l) => l.startsWith("<DetailTable "));
    expect(chart).toBeGreaterThan(0);
    expect(ov).toBeGreaterThan(chart);
    expect(numbers).toBeGreaterThan(ov);
    const between = [...lines.slice(chart + 1, ov), ...lines.slice(ov + 1, numbers)];
    expect(between.filter((l) => /^<[A-Z]/.test(l)), "no other section or component between the chart, this section and the numbers").toEqual([]);   // only the section's own heading wrapper
  });

  it("A. the four overview metrics and the low / moderate / high indicator", async () => {
    draw(); await ready();
    const s = within(section());
    expect(s.getByText("Diversification Score")).toBeTruthy();
    expect(section().querySelector(".mfo-score .mfo-v")!.textContent).toBe("95/100");
    expect(section().querySelectorAll(".mfo-tile .mfo-v")[1].textContent).toBe("5.0%");   // Average Portfolio Overlap
    expect(section().querySelectorAll(".mfo-tile .mfo-v")[2].textContent).toBe("2");      // Common Stocks: X and Y
    expect(section().querySelectorAll(".mfo-tile .mfo-v")[3].textContent).toBe("3");      // Unique Stocks: Z, W, Q
    expect(s.getAllByText("Low overlap").length).toBeGreaterThan(0);
    expect(s.getByRole("img", { name: /Average overlap 5.0 percent: low overlap/ })).toBeTruthy();
  });

  it("shows each fund's disclosure date", async () => {
    draw(); await ready();
    expect(section().querySelectorAll(".mfo-dates li")).toHaveLength(3);
    expect(section().querySelector(".mfo-dates")!.textContent).toContain("31 Oct 2026");
  });

  it("B. the pairwise matrix with a colour band and its word in every pair", async () => {
    draw(); await ready();
    const m = section().querySelector("table.mfo-matrix")!;
    const cells = [...m.querySelectorAll("td")].map((td) => td.textContent);
    expect(cells).toEqual(["100%", "11.0%Low", "2.0%Low", "11.0%Low", "100%", "2.0%Low", "2.0%Low", "2.0%Low", "100%"]);
    expect(m.querySelectorAll("td.mfo-b-low")).toHaveLength(6);
  });

  it("C. common stocks: each fund's weight, how many funds hold it, the overlap, and the three sorts", async () => {
    draw(); await ready();
    const t = section().querySelector("table.mfo-common")!;
    const rows = () => [...t.querySelectorAll("tbody tr")].map((r) => [...r.children].map((c) => c.textContent));
    expect(rows()).toEqual([
      ["Xeno Bank Ltd", "10.00%", "6.00%", "2.00%", "3 of 3", "3.33%"],
      ["Yarrow Power Ltd", "5.00%", "8.00%", "0.00%", "2 of 3", "1.67%"]]);
    const sorts = within(section()).getByRole("group", { name: "Sort the common stocks by" });
    expect([...sorts.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Highest overlap contribution", "Number of funds holding it", "Highest single allocation"]);
    fireEvent.click(within(sorts).getByText("Highest single allocation"));
    expect(rows()[0][0]).toBe("Xeno Bank Ltd");   // 10 against 8
    fireEvent.click(within(sorts).getByText("Number of funds holding it"));
    expect(rows().map((r) => r[0])).toEqual(["Xeno Bank Ltd", "Yarrow Power Ltd"]);
  });

  it("D. unique holdings per fund: count, names and the share of the fund", async () => {
    draw(); await ready();
    const cards = [...section().querySelectorAll(".mfo-ucard")];
    expect(cards.map((c) => c.querySelector(".mfo-ufig")!.textContent)).toEqual(["1 stock of its own · 3.00% of the fund", "1 stock of its own · 4.00% of the fund", "1 stock of its own · 7.00% of the fund"]);
    expect(cards[0].textContent).toContain("Zeta Steel Ltd");
    expect(cards[0].textContent).toContain("2.00% in cash, debt and other non-equity");
  });

  it("E. data-backed insights with the plain fund names, never advice", async () => {
    draw(); await ready();
    const items = [...section().querySelectorAll(".mfo-ins li")].map((l) => l.textContent);
    expect(items[0]).toBe("Alpha Large Cap Fund and Beta Flexi Cap Fund have 11.0% portfolio overlap (2 stocks in common), driven mainly by Xeno Bank and Yarrow Power.");
    expect(items).toContain("Gamma Midcap Fund introduces 1 stock not held by the other selected funds: 7.0% of its portfolio.");
    expect(section().textContent).not.toMatch(/\b(buy|sell|hold on to|reduce|avoid|accumulate|target|best|recommended|you should)\b/i);
  });

  it("advanced details are folded until opened; the method and the disclaimer stay", async () => {
    draw(); await ready();
    const d = section().querySelector("details.mfo-adv") as HTMLDetailsElement;
    expect(d.open).toBe(false);
    expect(d.querySelector("summary")!.textContent).toMatch(/Advanced details/);
    expect(d.textContent).toMatch(/not scaled up to 100% of the share part/);
    expect(d.textContent).toMatch(/matched by ISIN/);
    expect(section().querySelector(".mfo-disc")!.textContent).toMatch(/not a measure of total portfolio risk.*Information only, not investment advice/);
  });

  it("missing holdings are never zero overlap, and the score is not shown as complete", async () => {
    draw([...FUNDS.slice(0, 2), { code: 4, name: "Delta Debt Fund" }]); await ready();
    const sc = section().querySelector(".mfo-score")!;
    expect(sc.querySelector(".mfo-v")!.textContent).toBe("—");
    expect(sc.textContent).toMatch(/Not complete: Delta Debt Fund: holdings not available/);
    expect(sc.textContent).toMatch(/Partial, among Alpha Large Cap Fund and Beta Flexi Cap Fund only: 89\/100/);
    expect(section().querySelector(".mfo-gaps")!.textContent).toMatch(/Partial figures, not a complete score.*not counted as zero overlap/);
    const m = section().querySelector("table.mfo-matrix")!;
    expect([...m.querySelectorAll("td.mfo-nd")].map((td) => td.textContent)).toEqual(["—", "—", "—", "—", "—"]);
    const t = section().querySelector("table.mfo-common")!;
    expect(t.querySelector("tbody tr")!.lastElementChild!.previousElementSibling!.previousElementSibling!.textContent).toBe("—");   // Delta's weight: unknown, not 0%
  });

  it("different disclosure dates are said plainly", async () => {
    draw([FUNDS[0], { code: 5, name: "Epsilon Fund" }]); await ready();
    expect(section().querySelector(".mf-note.warn")!.textContent).toMatch(/The disclosure dates differ \(30 Sept 2026, 31 Oct 2026\)|The disclosure dates differ \(30 Sep 2026, 31 Oct 2026\)/);
  });

  it("updates when a fund is added or removed", async () => {
    const client = qc();
    const r = draw(FUNDS.slice(0, 2), client); await ready();
    expect(section().querySelector(".mfo-score .mfo-v")!.textContent).toBe("89/100");   // 100 - 11
    await act(async () => { r.redraw(FUNDS); });
    await waitFor(() => expect(section().querySelector(".mfo-score .mfo-v")!.textContent).toBe("95/100"));
    await act(async () => { r.redraw([FUNDS[0], FUNDS[2]]); });
    await waitFor(() => expect(section().querySelector(".mfo-score .mfo-v")!.textContent).toBe("98/100"));   // 100 - 2
  });

  it("reads the plain scheme name without its former name", () => {
    expect(plainName("ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund)")).toBe("ICICI Prudential Large Cap Fund");
    expect(plainName("Parag Parikh Flexi Cap Fund")).toBe("Parag Parikh Flexi Cap Fund");
  });
});
