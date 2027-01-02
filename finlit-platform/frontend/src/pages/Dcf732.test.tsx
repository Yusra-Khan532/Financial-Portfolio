// @vitest-environment jsdom
// Task #732: the team's calculators QA report (12 Dec 2026), the DCF points Q13 to Q20 and Q27. The expected values are worked out independently (Python,
// the standard two-stage DCF: FCF_t = FCF₀ (1 + g₁)^t for t ≤ 5, then × (1 + g₂); PV = Σ FCF_t ÷ (1 + r)^t; Gordon TV = FCF₁₀ (1 + g_T) ÷ (r − g_T), ÷ (1 + r)^10;
// value per share = (EV − net debt) ÷ shares). Default inputs: EV ₹2,159.54 Cr, value ₹57.98 a share (the report's own check).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../components/Info", () => ({ Info: () => null }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), has: () => true }) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: "1" } }) }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <header><h1>{title}</h1></header> }));
vi.mock("../components/Gate", () => ({ Gate: ({ children }: { children: React.ReactNode }) => <>{children}</>, LockTier: () => null }));
vi.mock("../components/ChartZoom", () => ({ ChartZoom: ({ children }: { children: React.ReactNode }) => <>{children}</> }));
vi.mock("../charts/With3D", () => ({ With3D: () => null }));
vi.mock("../components/SearchFilters", () => ({ useIndexFilter: () => ({ idx: { data: {} }, search: () => [] }) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: () => Promise.resolve({ scenarios: [], max: 50 }) }));
import { DcfPage, priceNote } from "./Dcf";
import { run, scenarios, defaultScenarios, validate, type DcfInputs } from "../lib/dcf";

afterEach(cleanup);
const BASE: DcfInputs = { fcf0: 100, r: 12, g1: 10, g2: 10, gT: 5, marketCap: 2000, price: 100, netDebt: 1000, mos: 20 };
const open = (q = "") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/dcf-calculator" + q]}><DcfPage /></MemoryRouter></QueryClientProvider>);
const css = readFileSync(join(process.cwd(), "src/styles/dcf-redesign.css"), "utf8");
const headline = () => document.querySelector(".dcx-v")!.textContent;

describe("task #732, DCF", () => {
  it("the default case matches the independent worked example (₹57.98 a share)", () => {
    expect(run(BASE).result!.iv).toBeCloseTo(57.976869, 5);
    expect(run(BASE).result!.ev).toBeCloseTo(2159.537381, 5);
    open();
    expect(document.querySelector(".dcx-v")).toBeNull();                                         // task #660 (P9): no value before a company or a number of one's own
    expect(document.querySelector(".dcx-mini.show")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show the example’s value" }));
    expect(headline()).toBe("₹57.98");
  });
  it("task #660 (P9): the first number of one's own brings the value; putting it back keeps the value, Reset takes it away", () => {
    open();
    const g = document.getElementById("dcf-g1")!;
    fireEvent.change(g, { target: { value: "11" } }); expect(headline()).not.toBe("₹57.98");
    fireEvent.change(g, { target: { value: "10" } }); expect(headline()).toBe("₹57.98");
    expect(css).toMatch(/\.dcx:has\(:is\(input:not\(\[type="range"\]\),select,textarea\):focus\) \.dcx-mini\.show\{transform:translate\(-50%,160%\)/);   // the strip never lies over the box in use
    expect(css).toMatch(/\.dcx-mini:not\(\.show\)\{visibility:hidden\}/);   // nor shows an edge of itself while it is away (task #660, seen live on 2 Jan 2027)
  });

  it("Q13: a huge value is compact, the gap reads > 99.9%, and the starting FCF has the P/E calculator's ±₹10,00,000 crore limit", () => {
    // FCF ₹10,00,000 Cr growing 200% a year for 10 years: value ₹1,57,75,99,90,61.71 a share = ₹1,577.60 Cr; price ₹100 is 99.9999994% below it
    open("?fcf=1000000&g1=200&g2=200");
    expect(headline()).toBe("₹1,577.60 Cr");
    expect(document.querySelector(".dcx-pill b")!.textContent).toBe("Price below value by > 99.9%");
    expect(priceNote(100, 200).by).toBe("by 50.0% on these assumptions");
    expect(validate({ ...BASE, fcf0: 1_000_001 }).map((e) => e.text)).toEqual(["Starting free cash flow can be at most ₹10,00,000 Cr, the same limit as net profit on the P/E calculator."]);
    cleanup(); open("?fcf=1000000000&g1=200&g2=200");
    expect(document.querySelector(".dcx-err")!.textContent).toMatch(/can be at most ₹10,00,000 Cr/);
  });

  it("Q14, Q20: the year table is compact, its units never break, it shows a scroll cue, the chart has a y-axis and a log scale, the value bar leaves room", () => {
    open("?fcf=1000000&g1=200&g2=200");
    fireEvent.click(screen.getByRole("tab", { name: "Year by year" }));
    const head = [...document.querySelectorAll(".dcx-t thead th")].map((t) => t.innerHTML);
    expect(head[2]).toBe('FCF <span class="dcx-nw">(₹&nbsp;Cr)</span>');
    expect(head[4]).toBe('Present value <span class="dcx-nw">(₹&nbsp;Cr)</span>');
    expect(document.querySelector(".dcx-t tbody tr td:nth-child(3)")!.textContent).toBe("30.00 L Cr");   // year 1: 10,00,000 × 3 = 30,00,000 Cr
    expect(document.querySelector(".dcx-t")!.textContent).not.toMatch(/\d{1,3}(,\d\d){4,}/);               // no 13-digit run
    // year 9: 10,00,000 × 3^9 = 1,96,83,00,000 Cr = 1,96,830 L Cr, in full in the table (the cards' "> ₹1,00,000 L Cr" ceiling is not used in the working)
    expect(document.querySelectorAll(".dcx-t tbody tr")[8].querySelectorAll("td")[1].textContent).toBe("1,96,830.00 L Cr");
    expect(document.querySelector(".dcx-detail")!.textContent).not.toMatch(/> ₹?1,00,000 L Cr/);
    expect(document.querySelector(".dcx-bbb")!.textContent).not.toMatch(/\d{1,3}(,\d\d){3,},\d{3}/);   // bear · base · bull compact too
    expect(document.querySelectorAll(".dcx-yax text").length).toBeGreaterThanOrEqual(3);
    const log = screen.getByRole("switch", { name: /Log scale/ });
    expect(log.closest("label")!.textContent).toMatch(/the early years are too small to see/);
    fireEvent.click(log);
    expect([...document.querySelectorAll(".dcx-yax text")].map((t) => t.textContent)[0]).toBe("10.00 L Cr");   // the smallest figure is year 1's PV, 30,00,000 ÷ 1.12 = 26,78,571 Cr: the axis starts at the power of ten below, 10,00,000 Cr
    expect(css).toMatch(/\.dcx\.dcx-mini-on\{padding-bottom:84px\}/);
    expect(css).toMatch(/\.dcx \.dcx-tw\.sc-r\{box-shadow:inset -14px/);
  });

  it("Q15: a wrong margin of safety blanks only the safety price; the value, the upside and the working stay", () => {
    for (const m of ["100", "150", "-10"]) {
      open(`?mos=${m}`);
      expect(headline()).toBe("₹57.98");
      expect(document.querySelector(".dcx-kpis")!.textContent).toMatch(/Safety price—Waits for a margin of safety/);
      expect(document.querySelector('[data-k="mos"] .dcx-h')!.textContent).toMatch(/^Margin of safety must be from 0% up to/);
      expect(screen.getByRole("tab", { name: "How it is built" })).toBeTruthy();
      cleanup();
    }
  });

  it("Q16: shares × price far from the market cap is a note with a button to use the implied count", () => {
    // 5 crore × ₹100 = ₹500 crore, 75% below ₹2,000 crore, which implies 20 crore shares; value (2,159.54 − 1,000) ÷ 5 = ₹231.91
    const w = run({ ...BASE, shares: 5 }).warnings.find((x) => x.fix === "shares")!;
    expect(w.text).toBe("5.00 Cr shares × ₹100.00 is ₹500 Cr, 75% below the market cap of ₹2,000 Cr, which implies 20.00 Cr shares.");
    expect(run({ ...BASE, shares: 20.5 }).warnings.some((x) => x.fix === "shares")).toBe(false);   // 2.5% apart: no note
    open("?sh=5");
    expect(headline()).toBe("₹231.91");
    fireEvent.click(screen.getByRole("button", { name: "Use market cap ÷ price" }));
    expect(headline()).toBe("₹57.98");
  });

  it("Q17, Q27: a blank case says why, negative weights are flagged, and weights off 100% are scaled with a note, as on the reverse valuation", () => {
    const c = defaultScenarios(BASE);
    const out = scenarios(BASE, [{ ...c[0], r: 0 }, c[1], { ...c[2], r: 4 }]);
    expect(out.rows.map((r) => r.why)).toEqual(["Its discount rate must be above 0% (it is 0%).", null, "Its discount rate (4%) must be above terminal growth (5%)."]);
    // bear 13% / 5% / 7%: ₹19.52; base ₹57.98; weights 60/60/0 -> (60 × 19.52 + 60 × 57.98) ÷ 120 = ₹38.75
    const w = scenarios(BASE, [{ ...c[0], probability: 60 }, { ...c[1], probability: 60 }, { ...c[2], probability: 0 }]);
    expect(w.weighted).toBeCloseTo(38.747670, 5);
    expect(w.scaled).toBe(true);
    open(); fireEvent.click(screen.getByRole("button", { name: "Show the example’s value" }));
    fireEvent.click(screen.getByRole("tab", { name: "Bear, base, bull" }));
    fireEvent.change(screen.getByLabelText("Bear discount rate"), { target: { value: "0" } });
    expect(document.querySelector(".dcx-why")!.textContent).toBe("Bear: no value. Its discount rate must be above 0% (it is 0%).");
    fireEvent.change(screen.getByLabelText("Bear discount rate"), { target: { value: "13" } });
    fireEvent.change(screen.getByLabelText("Bear weight"), { target: { value: "-10" } });
    expect(screen.getByLabelText("Bear weight").getAttribute("aria-invalid")).toBe("true");
    expect(screen.getByRole("alert").textContent).toMatch(/^Bear weight is below 0%/);
    fireEvent.change(screen.getByLabelText("Bear weight"), { target: { value: "60" } });
    fireEvent.change(screen.getByLabelText("Base weight"), { target: { value: "60" } });
    fireEvent.change(screen.getByLabelText("Bull weight"), { target: { value: "0" } });
    expect(document.querySelector(".dcx-sc tfoot")!.textContent).toMatch(/weights add to 120\.0%, so each is divided by 120\.0.*₹38\.75/);
    expect([...document.querySelectorAll(".dcx-sc thead th")].map((t) => t.getAttribute("title"))).toContain("Growth, years 1–5, per cent");
  });

  it("Q18: the unit note has its own line under the title", () => {
    open();
    expect(document.querySelector(".dcx-ih p.dcx-ihs")!.textContent).toBe("₹ crore unless stated");
    expect(css).toMatch(/\.dcx \.dcx-ih \.dcx-ihs\{flex:1 0 100%;order:3/);
  });

  it("Q19: separate messages for zero and negative FCF, the field's own label in every message, the true minus", () => {
    expect(validate({ ...BASE, fcf0: 0 })[0].text).toMatch(/^Starting free cash flow is zero, so there is nothing to grow/);
    expect(validate({ ...BASE, fcf0: -5 })[0].text).toMatch(/^A DCF needs a positive starting free cash flow: growing a negative figure/);
    expect(validate({ ...BASE, fcf0: NaN })[0].text).toBe("Enter the starting free cash flow as a number.");
    expect(validate({ ...BASE, r: -5 }).map((e) => e.text)).toEqual(["The discount rate must be above 0% (it is −5%).", "Terminal growth (5%) must be below the discount rate (−5%): otherwise the terminal value TV = FCF₁₁ ÷ (r − g) is infinite or negative."]);
    expect(JSON.stringify(validate({ ...BASE, r: -5 }))).not.toMatch(/\(-\d/);
  });
});
