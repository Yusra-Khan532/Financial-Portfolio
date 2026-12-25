// The owner's member run (M9/M10, 25 Dec 2026): "Words in this answer" showed up to ten terms every time. Only the two or three the answer needs:
// the terms the question asks about first, then the answer's own in the order they come, three at most.
import { describe, expect, it } from "vitest";
import { ANSWER_WORDS, neededWords } from "./ReaderWords";

const W = (term: string) => ({ id: term.toLowerCase().replace(/\W+/g, "-"), term, meaning: "m" });
const TEN = ["Revenue", "Operating margin (OPM)", "Net profit", "EBITDA", "Market capitalisation", "Dividend yield", "Promoter", "Order book",
  "Price-to-earnings ratio (P/E)", "Free cash flow"].map(W);

describe("only the words the answer needs", () => {
  it("keeps three at most", () => {
    expect(ANSWER_WORDS).toBe(3);
    expect(neededWords(TEN, "Tell me about Titan.")).toHaveLength(3);
    expect(neededWords(TEN.slice(0, 2), "x")).toHaveLength(2);
  });
  it("puts the terms the question asks about first, by name or short form", () => {
    expect(neededWords(TEN, "What is a P/E ratio, and how should I read it for a bank?").map((w) => w.term)[0]).toBe("Price-to-earnings ratio (P/E)");
    expect(neededWords(TEN, "How has Titan's free cash flow and dividend yield moved?").map((w) => w.term))
      .toEqual(["Dividend yield", "Free cash flow", "Revenue"]);
  });
  it("otherwise keeps the answer's own order", () => {
    expect(neededWords(TEN, "Tell me about Titan.").map((w) => w.term)).toEqual(["Revenue", "Operating margin (OPM)", "Net profit"]);
  });
});
