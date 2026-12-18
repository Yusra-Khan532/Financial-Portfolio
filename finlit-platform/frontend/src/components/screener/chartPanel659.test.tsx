// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const asked: string[] = [];
const added: string[] = [], opts: Record<string, unknown>[] = [], lines: string[] = [];
let withOHL = true;
vi.mock("lightweight-charts", () => {
  const mk = () => ({ setData: vi.fn(), createPriceLine: vi.fn(), attachPrimitive: vi.fn(), applyOptions: vi.fn(), priceToCoordinate: vi.fn(), coordinateToPrice: vi.fn() });
  return {
    CandlestickSeries: "candles", BarSeries: "bars", HistogramSeries: "volume", LineSeries: "line", ColorType: { Solid: "solid" }, CrosshairMode: { Normal: 0 }, LineStyle: { Dashed: 2 }, PriceScaleMode: { Normal: 0, Logarithmic: 1, Percentage: 2 }, createSeriesMarkers: vi.fn(),
    createChart: (_el: unknown, o: Record<string, unknown>) => { opts.push(o); return { addSeries: (k: string, so?: { color?: string }) => { added.push(k); if (so?.color) lines.push(so.color); return mk(); }, panes: () => [{ setStretchFactor: vi.fn() }, { setStretchFactor: vi.fn() }], priceScale: () => ({ applyOptions: vi.fn() }), timeScale: () => ({ fitContent: vi.fn(), setVisibleLogicalRange: vi.fn(), timeToCoordinate: vi.fn() }), subscribeCrosshairMove: vi.fn(), subscribeClick: vi.fn(), applyOptions: vi.fn(), remove: vi.fn() }; },
  };
});
vi.mock("../../lib/ui", () => ({ useThemeKey: () => "light", useUI: () => ({ has: (t: string) => t === "silver" }) }));   // Silver: no company score (task #283: FinLit Prism comes with Gold)
vi.mock("../../lib/api", () => ({
  apiGet: () => Promise.reject(new Error("offline")),
  useSummary: () => sumRes,
  useSection: () => peersRes,
  usePrice: (_s: string, range: string) => { asked.push(range); return priceFor(range); },
}));
const sumRes = ({ data: { score: { overall: 71.4, band: { key: "healthy", label: "Healthy" }, pillars: [{ key: "q", label: "Quality", score: 80, band: { key: "strong", label: "Strong" } }] } } });
const peersRes = { data: { symbols: ["BBB", "CCC"] } };
const cache = new Map<string, unknown>();
function priceFor(range: string) {
  const key = range + withOHL; if (cache.has(key)) return cache.get(key);
  const r = ({ isLoading: false, isError: false, refetch: vi.fn(), data: { range, grain: range === "5Y" ? "weekly" : "daily", series: {
    t: ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06"], ...(withOHL ? { o: [10, 11, 12, 13, 14], h: [12, 13, 14, 15, 16], l: [9, 10, 11, 12, 13] } : {}), c: [11, 12, 13, 14, 15], v: [100, 200, 300, 400, 500],
    ema9: [11, 11, 12, 13, 14], ema20: [10, 10, 11, 12, 13], ema50: [null, 11, 12, 12, 13], ema200: [null, null, 11, 11, 12] } } }); cache.set(key, r); return r;
}
import { ChartPanel, RANGES, askRange, lastThreeMonths } from "./ChartPanel";
import { menuInside } from "./chartMenuFit";

// Task #659 (PAGE-CHANGES E24): the company chart's menus open inside the chart area; a 3M range between 1M and 6M (cut from the 6M answer); Measure kept.
const show = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><ChartPanel row={{ symbol: "AAA", name: "Alpha Ltd", sector: "IT" }} onClose={vi.fn()} onStep={vi.fn()} /></MemoryRouter></QueryClientProvider>);
const rect = (left: number, top: number, w: number, h: number) => ({ left, top, right: left + w, bottom: top + h, width: w, height: h, x: left, y: top, toJSON: () => ({}) }) as DOMRect;
const realRect = Element.prototype.getBoundingClientRect;
afterEach(() => { cleanup(); Element.prototype.getBoundingClientRect = realRect; });
beforeEach(() => { asked.length = 0; added.length = 0; withOHL = true; sessionStorage.clear(); localStorage.clear(); });

describe("E24 (a): menus open inside the chart area", () => {
  it("menuInside keeps the menu within the area: pulled down from a toolbar above it, pulled left from the right edge, its height capped", () => {
    const area = { left: 0, top: 100, right: 600, bottom: 460 };
    expect(menuInside({ left: 500, top: 50, right: 600, bottom: 82 }, area, { w: 250, h: 300 })).toEqual({ left: -158, top: 58, maxHeight: 344 });
    const at = menuInside({ left: 40, top: 120, right: 140, bottom: 150 }, area, { w: 250, h: 200 });
    expect(at).toEqual({ left: 0, top: 34, maxHeight: 298 });
    // whatever the start, the menu's box ends inside the area
    for (const m of [{ left: 0, top: 0, right: 90, bottom: 30 }, { left: 560, top: 440, right: 600, bottom: 470 }]) {
      const p = menuInside(m, area, { w: 250, h: 300 }), l = m.left + p.left, t = m.top + p.top;
      expect(l).toBeGreaterThanOrEqual(area.left); expect(l + 250).toBeLessThanOrEqual(area.right);
      expect(t).toBeGreaterThanOrEqual(area.top); expect(t + p.maxHeight).toBeLessThanOrEqual(area.bottom);
    }
  });
  it("on the panel: Indicators and Compare are placed inside the chart area when they open", () => {
    Element.prototype.getBoundingClientRect = function (this: Element) {
      if (this.classList.contains("cp-c")) return rect(0, 120, 600, 360);
      if (this.classList.contains("cp-menu")) return rect(420, 60, 110, 32);
      return rect(0, 0, 0, 0);
    };
    show();
    fireEvent.click(screen.getByRole("button", { name: /^Indicators/ }));
    const pop = screen.getByRole("group", { name: "Indicators" });
    expect(pop.className).toContain("cp-pop-in");
    expect(60 + parseFloat(pop.style.top)).toBeGreaterThanOrEqual(120);
    expect(parseFloat(pop.style.maxHeight)).toBeLessThanOrEqual(360);
    fireEvent.click(screen.getByRole("button", { name: /^Compare/ }));
    const cmp = screen.getByRole("group", { name: "Compare" });
    expect(cmp.className).toContain("cp-pop-in");
    expect(60 + parseFloat(cmp.style.top)).toBeGreaterThanOrEqual(120);
  });
  it("a press inside a menu keeps it open; a press outside closes it", () => {
    show();
    fireEvent.click(screen.getByRole("button", { name: /^Indicators/ }));
    fireEvent.pointerDown(screen.getByRole("group", { name: "Indicators" }).querySelector("input")!);
    expect(screen.queryByRole("group", { name: "Indicators" })).toBeTruthy();
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole("group", { name: "Indicators" })).toBeNull();
  });
});

describe("E24 (b): a 3M range", () => {
  it("the ranges are 1M, 3M, 6M, 1Y, 3Y, 5Y, MAX; 3M asks for the 6M answer and draws its last three months", () => {
    expect([...RANGES]).toEqual(["1M", "3M", "6M", "1Y", "3Y", "5Y", "MAX"]);
    expect([askRange("3M"), askRange("1M"), askRange("1Y")]).toEqual(["6M", "1M", "1Y"]);
    show();
    expect([...screen.getByRole("group", { name: "Range" }).querySelectorAll("button")].map((b) => b.textContent)).toEqual(["1M", "3M", "6M", "1Y", "3Y", "5Y", "MAX"]);
    asked.length = 0;
    fireEvent.click(screen.getByRole("button", { name: "3M" }));
    expect(screen.getByRole("button", { name: "3M" }).getAttribute("aria-pressed")).toBe("true");
    expect(asked).toContain("6M");
    expect(asked).not.toContain("3M");
  });
  it("lastThreeMonths cuts the 6M answer to its last three months", () => {
    const bars = ["2026-06-12", "2026-09-10", "2026-09-11", "2026-11-30", "2026-12-11"].map((t) => ({ t }));
    expect(lastThreeMonths(bars).map((b) => b.t)).toEqual(["2026-09-11", "2026-11-30", "2026-12-11"]);
    expect(lastThreeMonths([])).toEqual([]);
  });
});

describe("E24 (c): Measure", () => {
  it("still asks for the start point", () => {
    show();
    fireEvent.click(screen.getByRole("button", { name: "Measure" }));
    expect(screen.getByRole("button", { name: "Measure" }).getAttribute("aria-pressed")).toBe("true");
    expect(document.body.textContent).toContain("Click the start point");
  });
});

// Task #660, part O. 09-s24: a chart taller than the window (1366 x 768: Indicators ran to 970 px) keeps its menus inside the window too.
// 09-s38: on a phone in the Advanced screener the line tools sit behind "More"; D, W and ↺ are 40 px wide. Both fail before part O.
describe("09-s24: menus stay inside the window", () => {
  it("menuInside with the window's size: a menu under a button near the window's foot opens upward and is capped to the window", () => {
    const area = { left: 0, top: 300, right: 900, bottom: 1100 }, menu = { left: 400, top: 520, right: 500, bottom: 552 };
    const old = menuInside(menu, area, { w: 250, h: 444 });
    expect(menu.top + old.top + 444).toBeGreaterThan(768);          // before: the bottom at 1000, under a 768 px window
    const at = menuInside(menu, area, { w: 250, h: 444 }, 8, { w: 1366, h: 768 });
    expect(menu.top + at.top + Math.min(444, at.maxHeight)).toBeLessThanOrEqual(768 - 8);
    expect(menu.top + at.top).toBeGreaterThanOrEqual(8);
  });
  it("a chart whose plot starts below the window (its toolbar at the foot of a 1440 x 900 window) still opens the menu inside the window", () => {
    const area = { left: 640, top: 954, right: 1380, bottom: 1530 }, menu = { left: 1136, top: 868, right: 1219, bottom: 900 };
    const at = menuInside(menu, area, { w: 250, h: 502 }, 8, { w: 1440, h: 900 });
    const top = menu.top + at.top;
    expect(top).toBeGreaterThanOrEqual(8);
    expect(top + Math.min(502, at.maxHeight)).toBeLessThanOrEqual(900 - 8);   // before: 962 to 1082, under the window
  });
  it("Compare fills in after it opens: the menu is placed again on its whole height when its size changes", () => {
    let grew: (() => void) | null = null; const seen: Element[] = [];
    vi.stubGlobal("ResizeObserver", class { constructor(f: () => void) { grew = f; } observe(e: Element) { seen.push(e); } disconnect() {} });
    Element.prototype.getBoundingClientRect = function (this: Element) { return this.classList.contains("cp-menu") ? rect(400, 700, 80, 32) : rect(0, 100, 900, 1000); };
    show();
    fireEvent.click(screen.getByRole("button", { name: "Compare ▾" }));
    const pop = document.querySelector<HTMLElement>(".cp-menu .cp-pop")!;
    expect(seen).toContain(pop);
    Object.defineProperty(pop, "scrollHeight", { configurable: true, value: 338 });     // its list came in
    grew!();
    expect(700 + parseFloat(pop.style.top) + 338).toBeLessThanOrEqual(window.innerHeight - 8);   // before: placed once, on its empty height, it ran 106 px under the window
    vi.unstubAllGlobals();
  });
});
describe("09-s38: More on a phone", () => {
  it("a More button holds Indicators, Compare, Log and Measure; a tap shows them", () => {
    show();
    const more = screen.getByRole("button", { name: "More ▾" });
    expect(more.getAttribute("aria-expanded")).toBe("false");
    const box = screen.getByRole("button", { name: "Indicators ▾" }).closest(".cp-xtra")!;
    expect(box.classList.contains("is-open")).toBe(false);
    expect(box.contains(screen.getByRole("button", { name: "Measure" }))).toBe(true);
    expect(box.contains(screen.getByRole("button", { name: "Reset the chart" }))).toBe(false);
    fireEvent.click(more);
    expect(box.classList.contains("is-open")).toBe(true);
    expect(screen.getByRole("button", { name: "Fewer ▴" }).getAttribute("aria-expanded")).toBe("true");
  });
  it("the phone rule hides them until More is on; elsewhere the button is hidden and the tools sit in the bar as before", async () => {
    const { readFileSync } = await import("node:fs"), { join } = await import("node:path");
    const adv = readFileSync(join(process.cwd(), "src/styles/adv659.css"), "utf8"), cp = readFileSync(join(process.cwd(), "src/styles/chartpanel.css"), "utf8");
    expect(adv).toMatch(/\.psx-screen \.cp-bar \.cp-xtra:not\(\.is-open\) \{ display: none; \}/);
    expect(adv).toMatch(/button\[aria-label="Reset the chart"\] \{ min-width: 40px;/);
    expect(cp).toMatch(/\.cp-xtra \{ display: contents; \}/);
    expect(cp).toMatch(/\.cp-bar \.cp-more \{ display: none; \}/);
  });
});
