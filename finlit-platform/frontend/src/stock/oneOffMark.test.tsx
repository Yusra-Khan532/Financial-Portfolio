// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render } from "@testing-library/react";
import type { Ratios } from "../lib/api";
import { OneOffMark, oneOffMarkText } from "./oneOffMark";

afterEach(cleanup);
const e = (label: string, value: number) => ({ value, period: "TTM", label, unit: null, better: null, group: null });
const r = (oneOff: Ratios["oneOff"], latest: Record<string, unknown> = { pe: e("P/E", 3.15), roce: e("ROCE", 38.47) }) => ({ latest, oneOff } as unknown as Ratios);

describe("the one-off mark beside a P/E or ROCE (#2778)", () => {
  it("says 'Mostly one-off items' for most and 'One-off items inside' for some, leading to the ratio's own line", () => {
    const ratios = r({ pe: { level: "most", kind: "gain", line: "x" }, roce: { level: "some", kind: "charge", line: "y" } });
    expect(oneOffMarkText(ratios, "pe")).toBe("Mostly one-off items");
    expect(oneOffMarkText(ratios, "roce")).toBe("One-off items inside");
    const a = render(<OneOffMark r={ratios} k="pe" />).container.querySelector("a")!;
    expect(a.getAttribute("href")).toBe("#oneoff-pe");
    expect(a.classList.contains("most")).toBe(true);
  });
  it("gives nothing for unproven, unknown, null, an old report, another ratio, or a ratio the page doesn't show", () => {
    expect(oneOffMarkText(r({ pe: { level: "unproven", kind: "gain" }, roce: { level: "unknown" } }), "pe")).toBeNull();
    expect(oneOffMarkText(r({ pe: { level: "unproven", kind: "gain" }, roce: { level: "unknown" } }), "roce")).toBeNull();
    expect(oneOffMarkText(r(undefined), "pe")).toBeNull();
    expect(oneOffMarkText(r({ pe: { level: "most", kind: "gain", line: "x" } }), "pb")).toBeNull();
    expect(oneOffMarkText(r({ pe: { level: "most", kind: "gain", line: "x" } }, { roce: e("ROCE", 12) }), "pe")).toBeNull();
    expect(render(<OneOffMark r={r({ pe: null })} k="pe" />).container.innerHTML).toBe("");
  });
});
