// 27 Dec 2026 (the coordinator): the footnote names a fund house that is shown but whose holdings FinLit never loads (AMFI's "Zerodha CASE Mutual Fund").
import { describe, expect, it } from "vitest";
import { notLoadedHousesLine } from "./mf";

describe("the not-loaded houses footnote", () => {
  it("says what is shown", () => {
    expect(notLoadedHousesLine(["Zerodha CASE Mutual Fund"])).toBe("Listed, but FinLit doesn't load their holdings: Zerodha CASE Mutual Fund.");
    expect(notLoadedHousesLine([])).toBe("");
    expect(notLoadedHousesLine(undefined)).toBe("");
  });
});
