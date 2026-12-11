// Task #621 (rework): which plans have FinLit AI's written answers, read from landing/goliveData.js's "FinLit AI" row.
import { describe, expect, it } from "vitest";
import { PLANS } from "../landing/goliveData.js";
import { writtenAnswersInPlan } from "./askPlan";

describe("writtenAnswersInPlan", () => {
  it("follows goliveData: Gold, Platinum and the combined plan; not Free or the one-area plans", () => {
    expect((["free", "mfetf", "equity", "combined", "gold", "platinum"] as const).map((k) => writtenAnswersInPlan(k))).toEqual([false, false, false, true, true, true]);
  });
  it("reads the row itself (no copied list)", () => {
    const row = PLANS.G.flatMap((g) => g.rows).find((r) => r.n === "FinLit AI")!;
    expect(row.v.slice(0, 3)).toEqual(["N", "N", "N"]);
  });
  it("an administrator in the everything view has it; nobody without a plan key", () => {
    expect(writtenAnswersInPlan("free", true)).toBe(true);
    expect(writtenAnswersInPlan(null)).toBe(false);
    expect(writtenAnswersInPlan(undefined)).toBe(false);
  });
});
