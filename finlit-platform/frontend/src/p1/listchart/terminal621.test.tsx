// @vitest-environment jsdom
// Task #621, pack 08: the chart's trading-terminal look, passed as an option (look="terminal") from the List + chart view only. Every control and
// readout of the live chart stays; without the option the chart draws exactly as before.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const opts: Record<string, unknown>[] = [], series: { kind: string; o: Record<string, unknown>; data: unknown[] }[] = [], marks: unknown[] = [], heights: number[] = [];
let move: ((p: unknown) => void) | null = null, click: ((p: unknown) => void) | null = null;
vi.mock("lightweight-charts", () => {
  const pane = () => ({ setStretchFactor: vi.fn(), setHeight: (h: number) => heights.push(h) });
  return {
    CandlestickSeries: "candles", BarSeries: "bars", HistogramSeries: "volume", LineSeries: "line", ColorType: { Solid: "solid" }, CrosshairMode: { Normal: 0 },
    LineStyle: { Solid: 0, Dotted: 1, Dashed: 2 }, PriceScaleMode: { Normal: 0, Logarithmic: 1, Percentage: 2 }, createSeriesMarkers: vi.fn(),
    createTextWatermark: (_p: unknown, o: unknown) => { marks.push(o); return {}; },
    createChart: (_el: unknown, o: Record<string, unknown>) => {
      opts.push(o);
      const panes = [pane(), pane(), pane()];
      return { addSeries: (k: string, so: Record<string, unknown> = {}) => { const s = { kind: k, o: so, data: [] as unknown[] }; series.push(s);
          return { setData: (d: unknown[]) => { s.data = d; }, createPriceLine: vi.fn(), attachPrimitive: vi.fn(), applyOptions: vi.fn(), priceToCoordinate: vi.fn(), coordinateToPrice: (y: number) => y }; },
        panes: () => panes, priceScale: () => ({ applyOptions: vi.fn() }), timeScale: () => ({ fitContent: vi.fn(), setVisibleLogicalRange: vi.fn(), timeToCoordinate: vi.fn() }),
        subscribeCrosshairMove: (f: (p: unknown) => void) => { move = f; }, subscribeClick: (f: (p: unknown) => void) => { click = f; }, applyOptions: vi.fn(), remove: vi.fn() };
    },
  };
});
vi.mock("../../lib/ui", () => ({ useThemeKey: () => "light", useUI: () => ({ has: () => false }) }));
const T = Array.from({ length: 60 }, (_, i) => new Date(Date.UTC(2026, 8, 1) + i * 864e5).toISOString().slice(0, 10));
const C = T.map((_, i) => 100 + i);
const series6 = { t: T, o: C.map((c) => c - 1), h: C.map((c) => c + 2), l: C.map((c) => c - 2), c: C, v: T.map((_, i) => 1000 + i * 10),
  ema9: C.map((c) => c - 3), ema20: C.map((c) => c - 4), ema50: C.map((c) => c - 5), ema200: C.map((c) => c - 6) };
const keepFlags: boolean[] = [];
vi.mock("../../lib/api", () => ({
  apiGet: (u: string) => (u.includes("NIF500") ? Promise.resolve({ rows: T.map((d, i) => ({ d, c: 20000 + i })) }) : Promise.reject(new Error("offline"))),
  useSection: () => ({ data: { symbols: ["BBB"] } }),
  usePrice: (_s: string, range: string, _e?: boolean, _g?: string, keep?: boolean) => { keepFlags.push(keep === true); return { isLoading: false, isError: false, refetch: vi.fn(), data: { range, grain: "daily", series: series6 } }; },
}));
import { ChartPanel, termDay, termMeasure, withAlpha } from "../../components/screener/ChartPanel";

const show = (look?: "terminal") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>
  <ChartPanel row={{ symbol: "RATNAVEER", name: "Ratnaveer Precision Engineering Ltd", sector: "Iron & Steel Products" }} onClose={vi.fn()} onStep={vi.fn()} inline look={look} /></MemoryRouter></QueryClientProvider>);
beforeEach(() => { opts.length = 0; series.length = 0; marks.length = 0; heights.length = 0; keepFlags.length = 0; move = null; click = null; sessionStorage.clear(); localStorage.clear(); });
afterEach(cleanup);

describe("pack 08 · the chart in a trading-terminal style", () => {
  it("light horizontal grid, no vertical grid, dashed crosshair with dark labels, dotted last-price line, dates as 26 Nov 2026, the symbol's watermark", () => {
    show("terminal");
    const o = opts[0] as { grid: { vertLines: { visible: boolean }; horzLines: { visible: boolean } }; crosshair: { vertLine: { style: number } }; localization: { timeFormatter: (t: unknown) => string } };
    expect(o.grid.vertLines.visible).toBe(false);
    expect(o.grid.horzLines.visible).toBe(true);
    expect(o.crosshair.vertLine.style).toBe(2);
    expect(o.localization.timeFormatter("2026-11-26")).toBe("26 Nov 2026");
    expect(series.find((s) => s.kind === "candles")!.o.priceLineStyle).toBe(1);
    expect(marks).toHaveLength(1);
    expect(JSON.stringify(marks[0])).toMatch(/RATNAVEER/);
    const vol = series.find((s) => s.kind === "volume")!.data as { color: string }[];
    expect(vol.every((b) => ["rgba(38,166,154,.32)", "rgba(239,83,80,.30)", "#2563eb"].includes(b.color))).toBe(true);   // task #659 G: bars tinted by the day (32% up, 30% down)
    expect(keepFlags.every(Boolean)).toBe(true);                                      // prices kept for the session
  });
  it("the readout floats over the chart: symbol · 1D · date, O H L C and the change, the lines with their colour keys, volume and × its 50-day average", () => {
    show("terminal");
    const leg = screen.getByTestId("p1lc-leg");
    expect(leg.closest(".p1lc-wrap")).not.toBeNull();
    const last = T.length - 1;
    expect(leg.textContent).toContain("RATNAVEER1D" + termDay(T[last]));
    expect(leg.textContent).toMatch(new RegExp(`O ${C[last] - 1}\\.00 H ${C[last] + 2}\\.00 L ${C[last] - 2}\\.00 C ${C[last]}\\.00`));
    expect(leg.textContent).toContain(`50-day EMA ${C[last] - 5}.00`);                 // the API's own value for the last bar
    expect(leg.textContent).toContain(`200-day EMA ${C[last] - 6}.00`);
    expect(leg.querySelectorAll(".p1m-l3 i")).toHaveLength(2);
    expect(leg.textContent).toMatch(/Volume 1,590 · 1\.\d× its 50-day average/);
    act(() => move!({ time: T[10] }));                                                            // follows the crosshair
    expect(screen.getByTestId("p1lc-leg").textContent).toContain(termDay(T[10]));
    act(() => move!({}));                                                                         // and returns to the last bar
    expect(screen.getByTestId("p1lc-leg").textContent).toContain(termDay(T[last]));
  });
  it("one toolbar row with every live control; Esc closes a menu and clears Measure; Measure reads +% · +₹ · sessions · dates", () => {
    show("terminal");
    const bars = document.querySelectorAll(".cp-bar");
    expect(bars).toHaveLength(1);
    for (const n of ["D", "W", "Candles", "Bars", "Line", "1M", "6M", "1Y", "3Y", "5Y", "MAX", "Log", "Measure"]) expect(screen.getByRole("button", { name: n })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Indicators/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Compare/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Reset the chart" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Indicators/ }));
    expect(screen.getAllByRole("checkbox")).toHaveLength(12);                         // the same 12 items
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("group", { name: "Indicators" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Measure" }));
    act(() => click!({ time: T[0], point: { x: 0, y: 100 } }));
    act(() => click!({ time: T[35], point: { x: 0, y: 170.92 } }));
    expect(screen.getByRole("status").textContent).toBe(`+70.92% · +₹70.92 · 35 sessions · ${termDay(T[0]).replace(/ 2026$/, "")} to ${termDay(T[35]).replace(/ 2026$/, "")}`);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("status")).toBeNull();
    expect(document.querySelector(".cp-f")!.textContent).toMatch(/not advice to buy or sell\. Charts by TradingView Lightweight Charts/);   // the live disclaimer and attribution stay
  });
  it("Strength vs NIFTY 500 opens a second pane of 90 px", async () => {
    show("terminal");
    fireEvent.click(screen.getByRole("button", { name: /Indicators/ }));
    fireEvent.click(screen.getByLabelText(/Strength vs NIFTY 500/));
    await vi.waitFor(() => expect(heights).toContain(90));
    expect(series.some((s) => s.o.title === "Strength vs NIFTY 500")).toBe(true);
  });
  it("without the option the chart draws exactly as before (the company report, the Stock screener and every other chart)", () => {
    show();
    expect((opts[0] as { grid: unknown }).grid).toEqual({ vertLines: { visible: false }, horzLines: { visible: false } });
    expect((opts[0] as { localization?: unknown }).localization).toBeUndefined();
    expect(series.find((s) => s.kind === "candles")!.o.priceLineStyle).toBe(2);
    expect(marks).toHaveLength(0);
    expect(document.querySelectorAll(".cp-bar")).toHaveLength(2);
    expect(document.querySelector(".p1lc-wrap, .p1lc-leg, .p1lc-cp, .p1lc-tools")).toBeNull();
    expect(keepFlags.some(Boolean)).toBe(false);
  });
  it("helpers: the measure line, the date label and a token colour with alpha", () => {
    expect(termMeasure({ t: "2026-10-06", p: 259.6 }, { t: "2026-11-26", p: 443.73 }, 35, false)).toBe("+70.93% · +₹184.13 · 35 sessions · 6 Oct to 26 Nov");
    expect(termMeasure({ t: "2026-11-26", p: 200 }, { t: "2026-10-06", p: 100 }, 1, false)).toBe("+100.00% · +₹100.00 · 1 session · 6 Oct to 26 Nov");
    expect(termMeasure({ t: "2026-10-06", p: 200 }, { t: "2026-11-26", p: 150 }, 7, true)).toBe("−25.00% · −₹50.00 · 7 weeks · 6 Oct to 26 Nov");
    expect(termDay({ year: 2026, month: 11, day: 26 })).toBe("26 Nov 2026");
    expect(withAlpha("#1c1a15", 0.045)).toBe("#1c1a150b");
  });
});
