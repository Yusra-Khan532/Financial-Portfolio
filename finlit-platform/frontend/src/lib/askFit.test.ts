// Task #961, fix 3: the server's reply on which questions fit a company, read safely.
import { describe, expect, it } from "vitest";
import { isFiled, readFit } from "./askFit";
import { fits } from "./askFlow";

describe("readFit", () => {
  it("keeps a set FinLit knows and its questions, and nothing else", () => {
    expect(readFit({ set: "bank", questions: [{ id: "B.margin", text: "What?", extra: 1 }, { id: 3 }] })).toEqual({ set: "bank", questions: [{ id: "B.margin", text: "What?" }] });
    expect(readFit({ set: "usual", questions: null })).toEqual({ set: "usual", questions: null });
    for (const x of [null, {}, { set: "other" }, "bank"]) expect(readFit(x)).toBeNull();
  });
  it("a filed question is a bank's or the latest filing's, never a listed one", () => {
    expect(["B.margin", "F.latest"].every(isFiled)).toBe(true); expect(["C.2.Q7", "m1", "quarter"].some(isFiled)).toBe(false);
  });
  it("an unfit measure is suggested only to a kind it fits", () => {
    const t = "Is X net debt or net cash?";
    expect([fits(t, { set: "usual", questions: null }), fits(t, { set: "general", questions: null })]).toEqual([true, true]);
    expect([fits(t, { set: "bank", questions: null }), fits(t, { set: "no-ebitda", questions: null }), fits(t, null)]).toEqual([false, false, false]);
  });
});
