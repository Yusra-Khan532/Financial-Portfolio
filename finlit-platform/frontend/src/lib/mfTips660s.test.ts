// Task #660 part S: the i texts of the mutual fund pages are short (the pack: 300 characters at most; the audit's aim, 250) and describe, never advise.
import { describe, expect, it } from "vitest";
import { MF_TIP, partTip, tipLength } from "./mfTips";
import { SCORE_HELP } from "./mfScoreFilter";
import { TERMS } from "./glossary";

const ADVICE = /\b(buy|sell|hold|reduce|avoid|accumulate|target|best|top pick|multibagger)\b/i;
describe("the mutual fund i texts (task #660 S)", () => {
  it("30-d2: every score filter i is 250 characters or fewer (they were 517 to 776)", () => {
    for (const g of Object.values(SCORE_HELP)) expect(tipLength(g)).toBeLessThanOrEqual(250);
  });
  it("the column and figure tips are 300 characters or fewer and never advise", () => {
    const all = [...Object.values(MF_TIP), ...(["performance", "risk", "cost", "quality"] as const).map(partTip)];
    for (const g of all) { expect(tipLength(g)).toBeLessThanOrEqual(300); expect(JSON.stringify(g)).not.toMatch(ADVICE); }
  });
  it("29-i3 and 31-i1: the score's i names its label words; the fund page's has one line per part", () => {
    expect(MF_TIP.score.lines.join(" ")).toMatch(/Poor, Weak, Average, Healthy or Strong/);
    expect(MF_TIP.scoreParts.lines.map((l) => l.split(":")[0])).toEqual(["Performance", "Risk", "Cost", "Quality"]);
  });
  it("29-if1 / 32-if2: the IDCW and premium-and-discount i's (term, meaning, how to read, formula, FinLit's note) are 250 characters or fewer", () => {
    // they were 537 and 471 on live (17 Dec); the glossary page keeps each term's "why" in full
    for (const id of ["idcw-income-distribution-cum-capital-withdrawal", "premium-and-discount-to-nav"]) {
      const t = TERMS.find((x) => x.id === id)!;
      expect([t.term, t.meaning, t.how, t.formula, t.finlit].filter(Boolean).join(" ").length).toBeLessThanOrEqual(250);
      expect(`${t.meaning} ${t.how} ${t.finlit}`).not.toMatch(ADVICE);
    }
  });
});
