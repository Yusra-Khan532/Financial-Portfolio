// @vitest-environment jsdom
// Task #732: the team's calculators QA report (12 Dec 2026), the SIP points Q28 to Q33. Expected figures from an independent month-by-month Python loop
// (the standard SIP future value with monthly compounding, FV = P × ((1 + i)^n − 1) ÷ i, i = r ÷ 1200, paid at the end of each month; a step-up raises P
// once a year): ₹2,500 for 10 years at 12% = ₹5,75,096.72; with a 10% step-up ₹8,35,229.27; a 2-year step-up plan ₹70,604.29, ₹68,598.07 at 9%,
// ₹72,685.30 at 15%, and ₹31,706.26 when started a year later.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { SipCalculator } from "./SipCalculator";
import { project, toInput, DEFAULT_STATE } from "../lib/sip";
import { rupeeTicks } from "../lib/calcFormat";

const page = (q = "") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={["/sip-calculator" + q]}><SipCalculator /></MemoryRouter>
  </QueryClientProvider>);
afterEach(cleanup);
const css = readFileSync(join(process.cwd(), "src/styles/sip.css"), "utf8");

describe("task #732, SIP", () => {
  it("the engine matches the independent worked examples", () => {
    expect(project(toInput(DEFAULT_STATE)).value).toBeCloseTo(575096.72, 1);
    expect(project(toInput({ ...DEFAULT_STATE, stepKind: "pct", stepValue: 10 })).value).toBeCloseTo(835229.27, 1);
  });

  it("Q28: maximum inputs never split a number, never print 10 digits before 'L Cr', stop at a ceiling, drop the times line, and note the unusual return", () => {
    const { container } = page("?p=100000000&y=60&r=50");
    const big = container.querySelector(".sip-big b")!.textContent!;
    expect(big).toBe("> ₹1,00,000 L Cr");   // the plan comes to ₹1.4 × 10^22: it printed "₹13,96,12,22,652 L Cr"
    expect(container.querySelector(".sip-big small")!.textContent).toMatch(/More than ₹1,00,000 lakh crore; the year-by-year table has the exact figures/);
    expect(container.querySelector(".sip-d-c small")).toBeNull();
    expect(container.querySelector(".sip-out")!.textContent).not.toMatch(/\d[\d,]{9,} L Cr/);   // never a long run of digits before the unit
    expect(container.querySelector(".sip-warn")!.textContent).toMatch(/^Worth a second look: allowed, but unusual\. 50% a year, every year for 60 years/);
    expect(css).toMatch(/\.sip-kv b, \.sip-big b, \.sip-real b, \.sip-d-c b \{ white-space: nowrap; overflow-wrap: normal;/);
    cleanup(); page(); expect(document.querySelector(".sip-warn")).toBeNull();   // 12%: no note
  });

  it("Q29: the growth chart's ticks share one unit and precision, the margin fits them, no label sits on the start, a capped band says so", () => {
    expect(rupeeTicks([0, 2e5, 4e5, 6e5])).toEqual(["₹0", "₹2 L", "₹4 L", "₹6 L"]);
    expect(rupeeTicks([0, 2.5e7, 5e7])).toEqual(["₹0", "₹2.5 Cr", "₹5.0 Cr"]);
    expect(rupeeTicks([0, 5e21, 1e22, 1.5e22])).toEqual(["₹0", "₹0.5 × 10²²", "₹1.0 × 10²²", "₹1.5 × 10²²"]);   // beyond any real amount: powers of ten
    const { container } = page("?p=100000000&y=60&r=50");
    const ticks = [...container.querySelectorAll(".sip-grid text")].map((t) => t.textContent!);
    expect(new Set(ticks.map((t) => t.replace(/[\d,.]/g, ""))).size).toBeLessThanOrEqual(2);   // "₹" for 0 and one unit for the rest
    const L = Number(container.querySelector(".sip-grid line")!.getAttribute("x1"));
    expect(L).toBeGreaterThanOrEqual(Math.max(...ticks.map((t) => t.length)) * 12 * 0.62);
    expect([...container.querySelectorAll(".sip-ms text")].map((t) => t.textContent)).not.toContain("₹100 Cr");
    expect(container.querySelector(".sip-keys")!.textContent).toMatch(/47% to 50% \(the maximum\) a year: both ends above ₹1,00,000 L Cr/);
  });

  it("Q30: the inflation box says what is wrong and which rate is used, never clamps or keeps a bad value silently", () => {
    const { container } = page();
    const box = screen.getByLabelText(/^Inflation a year in per cent/) as HTMLInputElement;
    for (const v of ["31", "-1", "", "abc"]) {
      fireEvent.change(box, { target: { value: v } });
      expect(box.value).toBe(v);
      expect(box.getAttribute("aria-invalid")).toBe("true");
      expect(container.querySelector(".sip-inf .sip-err")!.textContent).toBe("Enter 0% to 30%; 6% is used until then.");
    }
    fireEvent.change(box, { target: { value: "5" } });
    expect(container.querySelector(".sip-inf .sip-err")).toBeNull();
    expect(container.querySelector(".sip-real b")!.textContent).toBe("₹3,53,060");   // 5,75,096.7236 ÷ 1.05^10 = 3,53,059.50, to the rupee ₹3,53,060, in today's money at the new 5%
  });

  it("Q31: the tax boxes are labelled, limited to 0–50% and ₹0–₹10 lakh, with inline errors, and the caption says the rules are current", () => {
    const { container } = page();
    fireEvent.click(screen.getByRole("tab", { name: "After tax" }));
    for (const n of ["LTCG rate (%)", "LTCG exemption a year (₹ a year)", "STCG rate (%)", "Cess (%)"]) expect(screen.getByLabelText(n)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("LTCG rate (%)"), { target: { value: "-10" } });
    expect(container.querySelector(".sip-rule-f.bad .sip-err")!.textContent).toBe("Enter 0% to 50%; 12.5% is used until then.");
    fireEvent.change(screen.getByLabelText("Cess (%)"), { target: { value: "100" } });
    fireEvent.change(screen.getByLabelText("LTCG exemption a year (₹ a year)"), { target: { value: "99999999" } });
    expect([...container.querySelectorAll(".sip-rule-f .sip-err")].map((e) => e.textContent)).toEqual(["Enter 0% to 50%; 12.5% is used until then.", "Enter ₹0 to ₹10,00,000; ₹1,25,000 is used until then.", "Enter 0% to 50%; 4% is used until then."]);
    expect(container.querySelector(".sip-rules summary")!.textContent).toMatch(/still current for FY 2026-27/);
  });

  it("Q32: at a 0% step-up the SIP 'stays at'; the count-up is 250 ms and the screen-reader text is the final value", () => {
    const { container } = page("?sk=pct&sv=0");
    expect(container.querySelector(".sip-cmp p")!.textContent).toBe("The SIP stays at ₹2,500 a month: the step-up is 0.");
    expect(container.querySelector(".sip-big .sr-only")!.textContent).toBe("₹5,75,097");
    expect(container.querySelector(".sip-big b")!.getAttribute("aria-hidden")).toBe("true");
    expect(readFileSync(join(process.cwd(), "src/pages/SipCalculator.tsx"), "utf8")).toMatch(/function useGlide\(target: number, ms = 250\)/);
  });

  it("Q33: every cost-of-waiting row has the same track, and the legend uses Indian units with one precision", () => {
    const { container } = page("?sk=pct&y=2");
    expect(container.querySelector(".sip-keys")!.textContent).toMatch(/9% to 15% a year: ₹68,598 to ₹72,685/);   // it read "₹68.6k to ₹72.69k"
    fireEvent.click(screen.getByRole("tab", { name: "Cost of waiting" }));
    expect([...container.querySelectorAll(".sip-wrow b")].map((b) => b.childNodes[0].textContent)).toEqual(["₹70,604", "₹31,706"]);
    expect(css).toMatch(/\.sip-wrow \{ grid-template-columns: 120px minmax\(0, 1fr\) 280px; \}/);
  });
});
