// Task #715 part B: Earnings calls' pure rules (04 §1.2 slug, the tone bar, the quote).
import { describe, expect, it } from "vitest";
import { cleanQuote, toneLine, toneShares, topicPath } from "./calls";

describe("earnings calls", () => {
  it("the topic page's address follows the slug rule (as live)", () => {
    expect(topicPath("Management Guidance & Outlook")).toBe("/discover/calls/management-guidance-and-outlook");
    expect(topicPath("Call: Demand, Orders & Customers")).toBe("/discover/calls/demand-orders-and-customers");
    expect(topicPath("Analyst Q&A & Management Language Signals")).toBe("/discover/calls/analyst-qanda-and-management-language-signals");
    expect(topicPath("Balance Sheet, Cash Flow & Capital Allocation")).toBe("/discover/calls/balance-sheet-cash-flow-and-capital-allocation");
  });
  it("the tone bar and line from the counts or from a topic's companies", () => {
    expect(toneShares({ Positive: 903, Mixed: 60, Negative: 0 })).toEqual([{ k: "Positive", n: 903 }, { k: "Mixed", n: 60 }]);
    expect(toneShares(undefined)).toEqual([]);
    expect(toneLine({ Positive: 903, Mixed: 60, Negative: 0 })).toBe("903 positive · 60 mixed");
    expect(toneLine([{ tone: { label: "Positive" } }, { tone: { label: "Negative" } }, { tone: { label: null } }, { tone: { label: "Positive" } }])).toBe("2 positive · 1 negative");
    expect(toneLine({ Positive: 1200 })).toBe("1,200 positive");
  });
  it("a quote loses a speaker's name, gets curly quotes and … when cut (E19)", () => {
    expect(cleanQuote("Prasanna D: We grew 20% in Q2.")).toBe("“We grew 20% in Q2.”");
    expect(cleanQuote("“In Q2, we signed four large deals”")).toBe("“In Q2, we signed four large deals…”");
    expect(cleanQuote("Revenue grew 26% year-on-year to 22,202 crores.")).toBe("“Revenue grew 26% year-on-year to 22,202 crores.”");
    expect(cleanQuote("")).toBeNull();
    expect(cleanQuote(null)).toBeNull();
  });
});
