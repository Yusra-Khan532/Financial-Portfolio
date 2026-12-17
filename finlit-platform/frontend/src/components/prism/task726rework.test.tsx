// @vitest-environment jsdom
// Task #726 rework (Pranjal Jain, checked live 17 Dec 2026 on /prism/INFY and /prism/TCS):
// 1. Financial history charts (Sales, Net profit, EPS, Net profit margin, Return on book equity) had no y-axis, no grid lines and no axis values; the
//    pack rule is that every chart shows a y-axis with units, grid lines and values.
// 2. The sticky section bar highlighted "02 Technical view" while section 03 Financial history was on screen; the highlight must follow the section in view.
// Drawn from the real RELIANCE report fixture (what the research API sends).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import rel from "../../lib/__fixtures__/prismReliance.json";
import type { PrismReport } from "../../lib/prism";
import { HistoryCharts, yAxis } from "./pzr/History";
import { PrismSecNav, sectionInView } from "./pzr/Shell";

vi.mock("../ChartZoom", () => ({ ChartZoom: ({ children }: { children: React.ReactNode }) => <>{children}</>, useZoomHeight: () => [() => undefined, 190] }));
afterEach(() => { cleanup(); vi.restoreAllMocks(); document.body.innerHTML = ""; });
const R = rel as unknown as PrismReport;

describe("point 1: a value axis with units, grid lines and values on every Financial history chart", () => {
  it("round values in one unit and one precision: lakh crore from ₹1,00,000 Cr, crore below, ₹ per share, %; a true minus", () => {
    expect(yAxis(0, 1075675, "cr")).toEqual({ ticks: [0, 500000, 1000000, 1500000], labels: ["0", "5", "10", "15"], unit: "₹ L Cr" });
    expect(yAxis(0, 80775, "cr")).toEqual({ ticks: [0, 25000, 50000, 75000, 100000], labels: ["0", "25,000", "50,000", "75,000", "1,00,000"], unit: "₹ Cr" });
    const loss = yAxis(-1200, 3400, "cr");
    expect(loss.labels[0]).toBe("−2,000"); expect(loss.ticks).toContain(0); expect(loss.unit).toBe("₹ Cr");
    expect(yAxis(31.2, 63.7, "inr")).toMatchObject({ labels: ["30", "40", "50", "60", "70"], unit: "₹ per share" });
    expect(yAxis(6.8, 10.6, "pct")).toMatchObject({ labels: ["6", "7", "8", "9", "10", "11"], unit: "%" });
    expect(yAxis(0, 0.9, "pct").labels).toEqual(["0", "0.25", "0.50", "0.75", "1.00"]);   // one precision for every value
  });
  it("each of the five charts draws its unit, a grid line per round value and the values beside the plot", () => {
    const { container } = render(<HistoryCharts report={R} />);
    const figs = [...container.querySelectorAll("figure.pzr-ch")];
    expect(figs.map((f) => f.querySelector("figcaption b")?.textContent)).toEqual(["Sales", "Net profit", "EPS", "Net profit margin", "Return on book equity"]);
    const units = ["₹ L Cr", "₹ Cr", "₹ per share", "%", "%"];
    figs.forEach((f, i) => {
      const s = f.querySelector("svg")!;
      expect(s.querySelector(".pzr-yunit")?.textContent).toBe(units[i]);
      const vals = [...s.querySelectorAll("text.pzr-yax")], grid = s.querySelectorAll("line.pzr-grid");
      expect(vals.length).toBeGreaterThanOrEqual(3);
      expect(grid.length).toBeGreaterThanOrEqual(2);
      // the values sit left of the plot, the plot's first bar or point to their right
      const axisX = +vals[0].getAttribute("x")!, gridX = +grid[0].getAttribute("x1")!;
      expect(axisX).toBeLessThan(gridX);
      expect(vals.every((v) => /^(0|−?[\d,]+(\.\d+)?)$/.test(v.textContent || ""))).toBe(true);
    });
  });
  it("growth labels go on every bar only where each bar's slot has room for one (52 px), else on the latest bar only", () => {
    expect(readFileSync(join(__dirname, "pzr/History.tsx"), "utf8")).toContain("const showGrowthAll = growthLabel && slot >= 52;");
  });
  it("the grid, values and unit are styled with the chart (they go into the enlarge window too), in theme colours", () => {
    const c = readFileSync(join(__dirname, "../../styles/prism726.css"), "utf8");
    expect(c).toMatch(/\.pzr-ch-in \.pzr-grid \{ stroke: var\(--border\);/);
    expect(c).toMatch(/\.pzr-ch-in \.pzr-yax \{ fill: var\(--muted\); font: 500 var\(--fs-12\)/);
    expect(c).toMatch(/\.pzr-ch-in \.pzr-yunit \{ fill: var\(--muted\);/);
  });
});

describe("point 2: the section bar marks the section in view", () => {
  const place = (tops: Record<string, number>) => {
    for (const [id, top] of Object.entries(tops)) {
      const el = document.createElement("section"); el.id = id; document.body.appendChild(el);
      el.getBoundingClientRect = () => ({ top, bottom: top + 700, left: 0, right: 1000, width: 1000, height: 700, x: 0, y: top, toJSON: () => ({}) }) as DOMRect;
      el.getClientRects = () => [el.getBoundingClientRect()] as unknown as DOMRectList;
    }
  };
  it("03 Financial history is marked while it fills the screen, with only the end of 02 still showing (it marked 02 before)", () => {
    // the bar's bottom is at 0 in jsdom, the window 768 px high: 02 shows its last 33 px, 03 starts 180 px down and fills the rest
    place({ prism: -2600, factors: -1700, "pzr-technical": -667, history: 180, valuation: 1500, notes: 2600 });
    const { container } = render(<PrismSecNav report={R} />);
    expect(container.querySelector("nav a.active")?.getAttribute("data-id")).toBe("history");
  });
  it("02 stays marked while it is the section in view, and a section that has just been jumped to (top under the bar) is marked", () => {
    place({ prism: -2600, factors: -1700, "pzr-technical": -100, history: 520, valuation: 1500, notes: 2600 });
    const { container } = render(<PrismSecNav report={R} />);
    expect(container.querySelector("nav a.active")?.getAttribute("data-id")).toBe("pzr-technical");
  });
  it("with 03's heading half way down the window, 03 showing 405 px and 02 only 176 px, 03 is marked", () => {
    place({ prism: -3000, factors: -1400, "pzr-technical": -524, history: 495, valuation: 1500, notes: 2600 });
    const { container } = render(<PrismSecNav report={R} />);
    expect(container.querySelector("nav a.active")?.getAttribute("data-id")).toBe("history");
  });
  it("sectionInView: the section showing the most of the window under the bar; the earlier one on a tie; none when nothing shows", () => {
    expect(sectionInView([{ id: "a", top: -500, bottom: 150 }, { id: "b", top: 150, bottom: 2000 }], 100, 900)).toBe("b");
    expect(sectionInView([{ id: "a", top: -500, bottom: 600 }, { id: "b", top: 600, bottom: 2000 }], 100, 900)).toBe("a");
    expect(sectionInView([{ id: "a", top: 100, bottom: 500 }, { id: "b", top: 500, bottom: 900 }], 100, 900)).toBe("a");
    expect(sectionInView([{ id: "a", top: 1000, bottom: 2000 }], 100, 900)).toBeNull();
  });
  it("a click marks the clicked item at once, and it stays marked where the jump lands even when the next section shows more (a short 02)", () => {
    place({ prism: -3000, factors: -1400, "pzr-technical": 600, history: 1000, valuation: 1700, notes: 2600 });
    vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);
    const { container } = render(<PrismSecNav report={R} />);
    fireEvent.click(container.querySelector('nav a[data-id="pzr-technical"]')!);
    expect(container.querySelector("nav a.active")?.getAttribute("data-id")).toBe("pzr-technical");
    fireEvent.scroll(window);
    expect(container.querySelector("nav a.active")?.getAttribute("data-id")).toBe("pzr-technical");
  });
});
