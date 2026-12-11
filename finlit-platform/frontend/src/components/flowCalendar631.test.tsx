// @vitest-environment jsdom
// Task #631 FD1 (UI/UX audit, 9 Dec 2026): "12px FII heat-map cells". On live (10 Dec) the daily flow calendar drew a full year of 53 weeks while the
// figures start on 29 May 2026: half the row was blank and each day was 11.9px at 1,023px (8.5px on a phone). The page now draws only the weeks that
// have days, each day 14 to 24px.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CAL_MAX, CAL_MIN, CalendarHeat, calMinWidth } from "./FlowsCharts";
import type { FlowDay } from "../lib/flows";

const days: FlowDay[] = [];
for (let t = Date.UTC(2026, 4, 29); t <= Date.UTC(2026, 11, 10); t += 864e5) {
  const d = new Date(t); if (d.getUTCDay() === 0 || d.getUTCDay() === 6) continue;
  const v = Math.sin(t / 1e8) * 5000;
  days.push({ d: d.toISOString().slice(0, 10), fii: { buy: null, sell: null, net: v, src: "nse" }, dii: { buy: null, sell: null, net: -v, src: "nse" } } as unknown as FlowDay);
}
const weeks = 29;   // the week of 25 May 2026 (29 May is a Friday) to the week of 7 Dec 2026 (10 Dec is a Thursday)

describe("task #631 FD1: the FII/DII daily calendar draws only the weeks that have days", () => {
  const { container } = render(<CalendarHeat days={days} side="fii" selected={null} onSelect={() => {}} name="FII" />);
  const grid = container.querySelector<HTMLElement>(".fl-cal-g")!, months = container.querySelector<HTMLElement>(".fl-cal-m")!, inner = container.querySelector<HTMLElement>(".fl-cal-in")!;
  it("one column per week with days (29), not a year of 53, in the days and in the month line", () => {
    expect(grid.style.gridTemplateColumns).toBe(`repeat(${weeks}, minmax(0, ${CAL_MAX}px))`);
    expect(months.style.gridTemplateColumns).toBe(grid.style.gridTemplateColumns);
  });
  it("the first week (29 May) is the first column and the latest day the last", () => {
    const cells = [...grid.querySelectorAll<HTMLElement>("button.fl-cell")];
    expect(cells).toHaveLength(days.length);
    expect(cells.find((c) => c.dataset.d === "2026-05-29")!.style.gridColumn).toBe("1");
    expect(cells.find((c) => c.dataset.d === "2026-12-10")!.style.gridColumn).toBe(String(weeks));
    expect(months.querySelector("span")!.textContent).toBe("May");
    expect(months.querySelector("span")!.style.gridColumn.startsWith("1 /")).toBe(true);
  });
  it("a day is never drawn under 14px: below that room the row scrolls sideways", () => {
    expect(CAL_MIN).toBe(14);
    expect(inner.style.minWidth).toBe(`${calMinWidth(weeks)}px`);
    expect(calMinWidth(weeks)).toBe(34 + weeks * 14 + (weeks - 1) * 3);
  });
});

describe("task #631 FD1 (alongside): the month-by-month grid's amounts", () => {
  it("are 13px from 1000px, and stay 12px below, where the grid is at its narrowest and scrolls", () => {
    const css = readFileSync(join(process.cwd(), "src", "styles/flows.css"), "utf8");
    expect(css).toContain("@media (min-width: 1000px) { .fl-mg td { font-size: var(--fs-13); } }");
    expect(css).toContain(".fl-mg td { border-radius: var(--ui-r-mark); font: 500 var(--fs-12) var(--mono); min-width: 52px; }");
  });
});
