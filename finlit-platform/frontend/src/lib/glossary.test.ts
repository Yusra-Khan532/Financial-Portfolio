import { describe, expect, it } from "vitest";
import { LETTERS, TERMS, TOPICS, norm, search } from "./glossary";

describe("glossary", () => {
  it("has the 1,286 terms, each complete (task #381: the team's 1,000-term glossary added 812; Short selling (reported) added 27 Nov 2026; task #843 added 12; 2 and 20 added 22 Dec 2026; Target price 23 Dec 2026; 11 for beginners' pairs 26 Dec 2026)", () => {
    expect(TERMS.length).toBe(1286);
    TERMS.forEach((t) => expect(t.meaning && t.why && t.how && TOPICS.includes(t.topic) && LETTERS.includes(t.letter)).toBeTruthy());
  });
  it("ignores spaces and punctuation: EV / CFO finds EV/CFO", () => {
    expect(norm("EV / CFO")).toBe("evcfo");
    expect(search("EV / CFO")[0].id).toBe("ev-sales-and-ev-cfo");
  });
  it("finds a term by its short name and tolerates a typo", () => {
    expect(search("P/E")[0].term).toMatch(/Price-to-earnings/);
    expect(search("volatilty").some((t) => t.term === "Volatility")).toBe(true);
  });
});
