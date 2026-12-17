import { describe, expect, it } from "vitest";
import { mergedAddress, SIZE_CHIPS } from "./mergedScreens";

describe("task #659: merged Uptrend on both views keeps the old addresses", () => {
  it("the old Prism views address opens the merged screen at all four sizes", () => {
    const n = mergedAddress(new URLSearchParams("preset=bothtech&view=table"))!;
    expect(n.get("preset")).toBe("both-views-positive");
    expect(n.getAll("chip")).toEqual([...SIZE_CHIPS]);
    expect(n.get("view")).toBe("table");
  });
  it("an old All caps link is the four sizes", () => {
    const n = mergedAddress(new URLSearchParams("preset=both-views-positive&chip=all-caps"))!;
    expect(n.getAll("chip").sort()).toEqual([...SIZE_CHIPS].sort());
  });
  it("a current address is left alone", () => {
    expect(mergedAddress(new URLSearchParams("preset=both-views-positive&chip=size-small"))).toBeNull();
    expect(mergedAddress(new URLSearchParams("preset=strong-results"))).toBeNull();
    expect(mergedAddress(new URLSearchParams(""))).toBeNull();
  });
});
