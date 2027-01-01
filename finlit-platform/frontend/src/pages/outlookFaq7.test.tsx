// Forecasting v2, part 7 (13 Dec 2026): the forecasting page's words match what the page now does and what was measured. The old FAQ described a
// "forecasting score" with set weights and "an indicative range for the next four quarters", which the page no longer has; the page said the
// weights "have not yet been validated", but docs/forecast/TEST.md now holds the walk-forward test of the unchanged model with its default weights.
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { PAGE_FAQS } from "../content/pageFaqs";
import { faqForPath } from "../lib/pageFaqs";
import { WEIGHTS_TESTED } from "../lib/outlook";

const ADVICE = /\b(buy|sell|hold (it|the stock|shares)|target price|best stock|will grow|should invest|recommend(ed)? (you|that))\b/i;
const faq = () => PAGE_FAQS.find((f) => f.id === "profit-and-revenue-outlook")!;
const test = readFileSync(resolve(__dirname, "../../../docs/forecast/TEST.md"), "utf8");
/** One cell of TEST.md's "Key numbers" table (each model on the same forecasts as naive and the FinLit model): the MdAPE (first number) of a column. */
function cell(kind: string, h: number, col: number) {
  const row = test.slice(test.indexOf("## Key numbers")).split("\n").find((l) => l.startsWith(`| ${kind} | annual | ${h} |`));
  return Number(row!.split("|")[col].trim().split(" ")[0]);
}

describe("forecasting page FAQ", () => {
  it("is the FAQ of /outlook and /outlook/:symbol", () => {
    expect(faqForPath("/outlook")?.id).toBe("profit-and-revenue-outlook");
    expect(faqForPath("/outlook/RELIANCE")?.id).toBe("profit-and-revenue-outlook");
  });
  it("no longer describes the forecasting score or the four-quarter indicative range", () => {
    const text = JSON.stringify(faq());
    expect(text).not.toMatch(/forecasting score|indicative range|Can I change the weights|Profit estimate and Revenue estimate/);
  });
  it("covers the studio's three choices, the FinLit growth model, the tested range, profit from revenue x margin, EPS, quarters and the scenario planner (task #722, known issue cz)", () => {
    const qs = faq().items.map((i) => i.q);
    expect(qs).toEqual(["What does this page show?", "Which estimation models can I choose?", "How is the FinLit growth model built?", "What does “tested” mean?",
      "What is the shaded range?", "How is the net profit estimate worked out?", "How is EPS worked out?", "Can I see quarterly figures?", "What is the scenario planner?", "Which figures does it use?"]);
    const all = faq().items.map((i) => i.a).join(" ");
    for (const t of ["Our statistical model", "All five methods, side by side", "Your assumptions", "FinLit growth model", "solid line", "dotted line", "80%", "Quarterly", "Lower, Middle and Higher", "diluted EPS", "diluted share count", "median of net profit (without one-off items) as a share of revenue", "switches the page to Your assumptions"]) expect(all).toContain(t);
    expect(all).not.toMatch(/no method came reliably closer/);
  });
  it("describes, never advises, and keeps 'not a prediction or advice'", () => {
    for (const i of faq().items) expect(ADVICE.test(i.q + " " + i.a), i.q).toBe(false);
    expect(faq().items[0].a).toContain("not a prediction or advice");
  });
});

describe("how the FinLit growth model did on past results", () => {
  it("quotes TEST.md's numbers for the FinLit model and naive", () => {
    // columns: 1 kind, 2 freq, 3 h, 4 model, 5 n, 6 MdAPE, 7 naive, 8 gap, 9 FinLit model
    expect(WEIGHTS_TESTED).toContain(`${cell("revenue", 1, 9)}% of the revenue`);
    expect(WEIGHTS_TESTED).toContain(`${cell("profit", 1, 9)}% of the profit`);
    expect(WEIGHTS_TESTED).toContain(`half were within ${cell("profit", 5, 9)}%, against ${cell("profit", 5, 7)}% for holding the latest year flat`);
    expect(ADVICE.test(WEIGHTS_TESTED)).toBe(false);
  });
  it("the page no longer says the weights have not been validated, and shows the test instead (task #722: in the FinLit growth model card)", () => {
    const page = readFileSync(resolve(__dirname, "../forecastStudio/GrowthModel.tsx"), "utf8");
    expect(page).not.toMatch(/not yet been validated/);
    expect(page).toContain("{WEIGHTS_TESTED} This method has no range of its own");
  });
});
