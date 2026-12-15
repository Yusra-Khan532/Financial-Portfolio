// @vitest-environment jsdom
// Task #732: the team's calculators QA report (12 Dec 2026), the P/E, EPS & PEG points Q03 to Q12. Every expected figure is worked out by hand here, from the
// standard formulas: EPS = (net profit − preference dividends) ÷ shares; future EPS = EPS × (1 + g)^n; implied price = future EPS × target P/E;
// price return = implied price ÷ today's price − 1.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/Info", () => ({ Info: () => null }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <header><h1>{title}</h1></header> }));
vi.mock("../components/ChartZoom", () => ({ ChartZoom: ({ children }: { children: React.ReactNode }) => <>{children}</> }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: () => undefined }) }));
vi.mock("../components/SearchFilters", () => ({
  SearchFilters: () => null, FilterNote: () => null,
  useIndexFilter: () => ({ idx: { data: undefined }, search: () => [], facets: [], filter: {}, setFilter: () => undefined, count: 0, on: false, hidden: () => 0 }),
}));
vi.mock("../lib/api", () => ({ useSummary: () => ({ data: undefined }), useSection: () => ({ data: undefined }) }));
import { EpsCalculatorPage, axisLabels } from "./EpsCalculator";
import { aroundFit, parseNum, pctText } from "../lib/epsCalc";

afterEach(cleanup);
const css = readFileSync(join(__dirname, "../styles/eps.css"), "utf8");
const open = (q: string) => render(<MemoryRouter initialEntries={["/eps-calculator" + q]}><EpsCalculatorPage /></MemoryRouter>);
const sum = () => [...document.querySelectorAll<HTMLElement>("#eps-p-valuation .dcf-k")].map((k) => [k.querySelector("span")!.textContent, k.querySelector("b")!.textContent]);

describe("task #732, P/E, EPS & PEG", () => {
  it("Q03: a huge return is the multiple the price grows by, grouped, and never breaks its card", () => {
    // EPS 10 × 2^30 = 10,737,418,240 = ₹1,073.74 Cr; × 200 = ₹2,14,74,83,64,80,000 = ₹2.15 lakh Cr; ÷ ₹300 = 7,158,278,826.67 times = ×715.83 crore
    open("?np=100&pd=0&sh=10&px=300&g=100&pe=200&n=30&tab=valuation");
    expect(sum()).toEqual([["Projected EPS after 30 years", "₹1,073.74 Cr"], ["Implied future share price ", "₹2.15 lakh Cr"], ["Potential price return", "×715.83 crore"]]);
    expect(pctText(1234.5)).toBe("×13.35");             // 1 + 12.345 = 13.345 times
    expect(pctText(999.99)).toBe("+999.99%");
    expect(pctText(12345.67)).toBe("×124.46");
    expect(css).toMatch(/\.eps \.eps-sum \.dcf-k b, \.eps \.eps-kpis b, \.eps \.eps-res b \{ white-space: nowrap;/);
    expect(document.querySelector(".eps-warn")!.textContent).toMatch(/100% a year for 30 years multiplies EPS by 107.37 crore times.*A target P\/E of 200x/);   // 2^30 = 1,07,37,41,824
  });

  it("Q04, Q09: chart ticks are round, in one unit and one precision, and the margin fits the widest label", () => {
    expect(axisLabels([0, 5, 10, 15, 20]).labels).toEqual(["0", "5", "10", "15", "20"]);
    expect(axisLabels([0, 100, 200, 300, 400]).labels).toEqual(["0", "100", "200", "300", "400"]);
    expect(axisLabels([0, 5e11, 1e12, 1.5e12, 2e12, 2.5e12]).labels).toEqual(["0", "0.5 lakh Cr", "1.0 lakh Cr", "1.5 lakh Cr", "2.0 lakh Cr", "2.5 lakh Cr"]);
    open("?np=100&pd=0&sh=10&px=300&tab=charts");
    const [bar, line] = [...document.querySelectorAll(".eps-chart svg")];
    // default: EPS 10 to 10 × 1.12^5 = 17.62 -> ticks 0, 5, 10, 15, 20; price 200 to 352.47 -> 0, 100, 200, 300, 400
    expect([...bar.querySelectorAll("text.ax")].slice(0, 5).map((t) => t.textContent)).toEqual(["0", "5", "10", "15", "20"]);
    expect([...line.querySelectorAll("text.ax")].slice(0, 5).map((t) => t.textContent)).toEqual(["0", "100", "200", "300", "400"]);
    // the "Year" title sits under the year numbers, on its own row
    const yearY = Number(bar.querySelector("text.ax-t")!.getAttribute("y")), tickY = Number([...bar.querySelectorAll("text.ax")].find((t) => t.textContent === "0" && t.getAttribute("text-anchor") === "middle")!.getAttribute("y"));
    expect(yearY - tickY).toBeGreaterThanOrEqual(14);
    expect(css).toMatch(/\.eps \.eps-chart figcaption \{ min-height: 44px; padding-right: 52px;/);   // Q12: the expand button in the caption row
  });

  it("Q05: a filled but out-of-range input names the field on every card and takes you to it", () => {
    open("?np=5000000&pd=0&sh=10&px=300");
    const kp = [...document.querySelectorAll(".eps-kpis li")].map((li) => li.textContent);
    expect(kp).toEqual(["EPS—Fix net profit", "P/E—Fix net profit", "PEG—Fix net profit", "5Y EPS—Fix net profit"]);
    fireEvent.click(screen.getAllByRole("button", { name: /Go to the field/ })[0]);
    expect(document.querySelectorAll(".eps-fixl").length).toBe(4);
    cleanup(); open("?np=100&pd=0&sh=10&px=");
    expect([...document.querySelectorAll(".eps-kpis li")][1].textContent).toBe("P/E—Enter share price");
    cleanup(); open("?np=100&pd=0&sh=0&px=300");
    expect([...document.querySelectorAll(".eps-kpis li")][0].textContent).toBe("EPS—Fix shares");
  });

  it("Q06: 1 year is singular, and any invalid period shows — the same way", () => {
    open("?n=1&tab=valuation"); expect(sum()[0][0]).toBe("Projected EPS after 1 year");
    for (const n of ["0", "31", "2.5"]) { cleanup(); open(`?n=${n}&tab=valuation`); expect(sum()[0][0]).toBe("Projected EPS after — years"); }
  });

  it("Q07: rupees have 2 decimals, 3 under ₹1, and < ₹0.01 below one paisa", () => {
    open("?np=100&pd=0&sh=10&px=300&g=-50&pe=1&n=30&tab=valuation");   // 10 × 0.5^30 = ₹0.0000000093
    expect(sum().map((x) => x[1]).slice(0, 2)).toEqual(["< ₹0.01", "< ₹0.01"]);
    cleanup(); open("?np=100&pd=0&sh=10&px=300&g=-50&pe=20&n=5&tab=valuation");   // 10 × 0.5^5 = 0.3125; × 20 = 6.25; 6.25 ÷ 300 − 1 = −97.92%
    expect(sum().map((x) => x[1])).toEqual(["₹0.313", "₹6.25", "−97.92%"]);
  });

  it("Q08: the sensitivity grid stays 5 × 5 at the limits, big returns are multiples, the tint is strong enough for dark mode", () => {
    expect(aroundFit(100, 3, 5, -50, 100)).toEqual([88, 91, 94, 97, 100]);
    expect(aroundFit(200, 5, 5, 0.5, 200)).toEqual([180, 185, 190, 195, 200]);
    expect(aroundFit(-50, 3, 5, -50, 100)).toEqual([-50, -47, -44, -41, -38]);
    expect(aroundFit(12, 3, 5, -50, 100)).toEqual([6, 9, 12, 15, 18]);
    open("?np=100&pd=0&sh=10&px=300&g=100&pe=200&n=30&tab=sensitivity");
    fireEvent.change(document.querySelector(".eps-gridopts select")!, { target: { value: "return" } });
    const rows = [...document.querySelectorAll(".dcf-sens tbody tr")];
    expect(rows.length).toBe(5);
    expect(rows[0].querySelectorAll("td").length).toBe(5);
    expect(rows[4].querySelector("th")!.textContent).toBe("100%");
    expect(rows[4].querySelectorAll("td")[4].textContent).toBe("×715.83 crore");   // the same cell as the card
    expect(document.querySelector(".dcf-sens")!.textContent).not.toMatch(/\d{7,}/);
    expect(css).toMatch(/td\.s-gain \{ background: color-mix\(in srgb, var\(--gain\) 28%, transparent\); \}/);
  });

  it("Q10: preference dividends above net profit are explained under the field", () => {
    open("?np=100&pd=150&sh=10&px=300");   // (100 − 150) ÷ 10 = −₹5.00
    expect(document.getElementById("eps-pd-hint")!.textContent).toBe("Preference dividends are above net profit, so earnings for ordinary shareholders are negative.");
    expect(document.querySelector(".eps-kpis li b")!.textContent).toBe("−₹5.00");
  });

  it("Q11: scientific notation is refused, Indian commas and the true minus are read", () => {
    expect(parseNum("1e3")).toBeNaN();
    expect(parseNum("1E3")).toBeNaN();
    expect(parseNum("1,000")).toBe(1000);
    expect(parseNum("1,00,000")).toBe(100000);
    expect(parseNum("−20")).toBe(-20);
    open("?np=1e3&pd=0&sh=10&px=300");
    expect((document.querySelector("#eps-np")!.closest(".eps-f") as HTMLElement).querySelector(".dcf-err")!.textContent).toBe("Enter net profit as a number (negative for a loss).");
  });

  it("one standard: the reset button says Reset, and the boxes right-align their numbers", () => {
    open("?tab=valuation");
    expect(screen.getByRole("button", { name: "Reset" })).toBeTruthy();
    expect(css).toMatch(/\.eps \.dcf-in input \{ text-align: right;/);
  });
});
