// @vitest-environment jsdom
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { FinChart } from "./FinChart";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<object>()), useThemeKey: () => "light" }));
// a chart draws only once it has a width
vi.stubGlobal("ResizeObserver", class { constructor(private f: (e: unknown[]) => void) {} observe() { this.f([{ contentRect: { width: 900 } }]); } disconnect() {} });
vi.stubGlobal("matchMedia", () => ({ matches: true }));   // reduced motion: drawn at once

const t = (revenue: (number | null)[]) => ({ unit: "Cr", period: "yearly", periods: ["FY24", "FY25", "FY26"], periodEnds: [], rows: { revenue, net_profit: [10, 20, 30] } }) as never;

/** Tasks #940 and #944: a period whose revenue is not known is a dash on the chart, never "0" with a margin of "0.0%". */
describe("the statements chart", () => {
  const draw = (rev: (number | null)[]) => { const { container } = render(<FinChart kind="pl" pl={t(rev)} bs={t(rev)} cf={t(rev)} ql={t(rev)} />); return container.querySelector("svg")!; };
  it("draws no bar and no margin for an unknown revenue", () => {
    const svg = draw([100, null, 200]), full = draw([100, 150, 200]);
    expect(full.querySelectorAll("circle").length).toBe(3);
    expect(svg.querySelectorAll("circle").length).toBe(2);
    expect([...svg.querySelectorAll("text")].map((x) => x.textContent)).toContain("—");
    expect(full.querySelectorAll("rect").length - svg.querySelectorAll("rect").length).toBe(1);
  });
  it("has no scale for a revenue and a margin that are not known at all", () => {
    const words = [...draw([null, null, null]).querySelectorAll("text")].map((x) => x.textContent);
    expect(words.filter((x) => x === "—").length).toBe(3);
    expect(words.filter((x) => /^[\d.,]+$/.test(x || ""))).toEqual(["30", "20", "10", "0"]);   // the scale of net profit alone
  });
});
