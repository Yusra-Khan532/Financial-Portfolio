// @vitest-environment jsdom
// Task #574 (the founder's signed-in live test, 7 Dec 2026, prompt S4 "Compute ITC's EPS growth from FY24 to FY26 on a like-for-like basis excluding
// the hotels business. Show the working."): "the Formula and Steps lines show raw LaTeX, e.g. "\((\text{FY26 EPS} ÷ \text{FY24 EPS} − 1) × 100\)" and
// "\((₹16.51 ÷ ₹16.39 − 1) × 100 = 0.73\%\)". What should happen: a formula in an answer reads as plain text ("(FY26 EPS ÷ FY24 EPS − 1) × 100"),
// with no \( \) \text{} or \% markers."
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiFeedback } from "../components/AiFeedback";
import { AnswerText } from "../components/AnswerText";
import { hasLatex, plainMath } from "./plainMath";

afterEach(() => cleanup());

const FORMULA = String.raw`Formula: \((\text{FY26 EPS} ÷ \text{FY24 EPS} − 1) × 100\)`;
const STEPS = String.raw`Steps: \((₹16.51 ÷ ₹16.39 − 1) × 100 = 0.73\%\)`;
// the S4 answer as the founder saw it (the lines around the two formulas as FinLit AI writes them)
const S4 = [
  "ITC's EPS grew 0.73% from FY24 to FY26 on a like-for-like basis, excluding the hotels business.",
  "1. Working",
  String.raw`- ${FORMULA}`,
  "- Inputs: FY24 EPS ₹16.39, FY26 EPS ₹16.51, both excluding hotels [FinLit company page, 6 Dec 2026]",
  String.raw`- ${STEPS}`,
  "2. Basis",
  "- Hotels were demerged on 1 Jan 2025; both years leave them out [results filing, 22 May 2026, p.4]",
].join("\n");
const MARKERS = /\\[()[\]]|\\text|\\%|\\frac|\\times|\$\$/;

describe("task #574: a formula in a FinLit AI answer reads as plain text", () => {
  it("the two lines from the founder's test", () => {
    expect(plainMath(FORMULA)).toBe("Formula: (FY26 EPS ÷ FY24 EPS − 1) × 100");
    expect(plainMath(STEPS)).toBe("Steps: (₹16.51 ÷ ₹16.39 − 1) × 100 = 0.73%");
  });

  it("the other markup a model writes for the same working", () => {
    expect(plainMath(String.raw`\[ \text{CAGR} = \left( \frac{\text{End}}{\text{Start}} \right)^{\frac{1}{2}} - 1 \]`)).toBe("CAGR = (End ÷ Start)^(1 ÷ 2) - 1");
    expect(plainMath(String.raw`$$\frac{16.51 - 16.39}{16.39} \times 100 \approx 0.73\%$$`)).toBe("(16.51 - 16.39) ÷ 16.39 × 100 ≈ 0.73%");
    expect(plainMath(String.raw`EPS growth $= \frac{\text{EPS}_{FY26}}{\text{EPS}_{FY24}} - 1$`)).toBe("EPS growth = (EPS FY26) ÷ (EPS FY24) - 1");
    expect(plainMath(String.raw`\(\sqrt{1.21} = 1.1\), \(x \leq 4\%\) and \(\Delta = 0.12\)`)).toBe("√1.21 = 1.1, x ≤ 4% and Δ = 0.12");
    expect(plainMath(String.raw`FV = P \cdot (1 + r)^{n}`)).toBe("FV = P × (1 + r)^n");
  });

  it("text without LaTeX is left exactly as it was: figures, rupees, dollars, brackets and sources", () => {
    const plain = [
      "Net profit rose 20.1% year on year to ₹14,843 crore [results filing, 17 Oct 2026, p.26]",
      "Formula: CAGR = (ending value ÷ starting value)^(1 ÷ years) − 1. Steps: 3 ÷ 1 = 3; 3^(1/8) = 1.147",
      "US exports were $5 billion and $7.2 billion",
      "| Measure | FY25 | FY26 |",
    ].join("\n");
    expect(hasLatex(plain)).toBe(false);
    expect(plainMath(plain)).toBe(plain);
  });

  it("the answer as drawn: no markup on the screen, the figures still bold, the layout as before", () => {
    const { container } = render(<AnswerText text={S4} />);
    const shown = container.textContent || "";
    expect(shown).not.toMatch(MARKERS);
    expect(shown).toContain("Formula: (FY26 EPS ÷ FY24 EPS − 1) × 100");
    expect(shown).toContain("Steps: (₹16.51 ÷ ₹16.39 − 1) × 100 = 0.73%");
    expect([...container.querySelectorAll("b.aif-a-n")].map((b) => b.textContent)).toEqual(expect.arrayContaining(["₹16.51", "₹16.39", "0.73%"]));
    expect(container.querySelectorAll("h4.aif-a-h")).toHaveLength(2);                 // the two sections, as before
    expect(container.querySelector(".aif-a-cite")?.textContent).toContain("FinLit company page, 6 Dec 2026");
  });

  it("the Prism summary (drawn as one paragraph) is cleaned the same way", () => {
    const { container } = render(<AnswerText plain text={String.raw`Growth was \(12\%\) a year, \(\frac{1}{3}\) of it from prices.`} />);
    expect(container.textContent).toBe("Growth was 12% a year, 1 ÷ 3 of it from prices.");
  });

  it("Copy gives the plain text too", async () => {
    const write = vi.fn(async () => {});
    Object.defineProperty(navigator, "clipboard", { value: { writeText: write }, configurable: true });
    render(<AiFeedback surface="ask" refKey="t574" text={S4} />);
    fireEvent.click(screen.getByRole("button", { name: /Copy/i }));
    await vi.waitFor(() => expect(write).toHaveBeenCalled());
    const copied = String((write.mock.calls[0] as unknown[])[0]);
    expect(copied).not.toMatch(MARKERS);
    expect(copied).toContain("(FY26 EPS ÷ FY24 EPS − 1) × 100");
  });
});
