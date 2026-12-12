// @vitest-environment jsdom
// Task #659 G (pack PAGE-CHANGES 32) and E24: the site's candle colours live in one place (charts/candleColours) and every candlestick, OHLC-bar
// and volume chart uses them; the company chart has a 3M range and a Measure that says the change between two clicks.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { BAR_SERIES, CANDLE, CANDLE_SERIES, candleColour, volumeColour } from "./candleColours";
import { drawCandleVolume, drawCandles } from "./candleDraw";
import { measureText, priceLastMonths } from "../lib/chartAxis";
import type { PriceRange } from "../lib/api";

const SRC = resolve(__dirname, "..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8");
const walk = (d: string): string[] => readdirSync(d).flatMap((f) => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : [p]; });
const code = walk(SRC).filter((p) => /\.(ts|tsx)$/.test(p) && !/\.test\.(ts|tsx)$/.test(p) && !p.endsWith("candleColours.ts"));

describe("task #659 G: one shared set of candle colours", () => {
  it("has the pack's values", () => {
    expect(CANDLE).toEqual({ up: "#26a69a", down: "#ef5350", volUp: "rgba(38,166,154,.32)", volDown: "rgba(239,83,80,.30)", wick: 1, body: 0.62 });
    expect(candleColour(true)).toBe("#26a69a"); expect(candleColour(false)).toBe("#ef5350");
    expect(volumeColour(true)).toBe("rgba(38,166,154,.32)"); expect(volumeColour(false)).toBe("rgba(239,83,80,.30)");
    expect(CANDLE_SERIES).toEqual({ upColor: "#26a69a", downColor: "#ef5350", borderUpColor: "#26a69a", borderDownColor: "#ef5350", wickUpColor: "#26a69a", wickDownColor: "#ef5350" });
    expect(BAR_SERIES).toEqual({ upColor: "#26a69a", downColor: "#ef5350" });
  });

  const CHARTS = ["charts/candleDraw.ts", "charts/PriceChart.tsx", "charts/IntradayChart.tsx", "components/screener/ChartPanel.tsx", "components/screener/ChartCards.tsx",
    "components/dashboard/fd/Market.tsx", "charts/Atlas.tsx", "components/GraphCharts.tsx", "components/lab/FlowTips.tsx", "stock/Sections.tsx"];
  it("every candle chart (company page daily and intraday, List + chart, Charts view cards, dashboard, Chart lab, Graph Studio, Order Flow) reads them", () => {
    for (const f of CHARTS) expect(read(f), f).toMatch(/from "(\.\.\/)*(\.\/|charts\/)?(\.\.\/)*(charts\/)?candleColours"/);
    // every lightweight-charts candle or bar series in the code takes the shared options
    const lw = code.filter((p) => /addSeries\((CandlestickSeries|BarSeries)/.test(readFileSync(p, "utf8")));
    expect(lw.length).toBeGreaterThanOrEqual(3);
    for (const p of lw) {
      const s = readFileSync(p, "utf8");
      for (const m of s.matchAll(/addSeries\(CandlestickSeries,[^)]*/g)) expect(m[0], p).toMatch(/CANDLE_SERIES/);
      for (const m of s.matchAll(/addSeries\(BarSeries,[^)]*/g)) expect(m[0], p).toMatch(/BAR_SERIES/);
    }
  });

  it("no old candle colour is left in chart code", () => {
    for (const p of code) {
      const s = readFileSync(p, "utf8");
      // a candle, wick or bar colour set from anything but the shared place
      expect(s, p).not.toMatch(/(wickUpColor|wickDownColor|borderUpColor|borderDownColor)\s*:/);
      expect(s, p).not.toMatch(/\b(upColor|downColor)\s*:\s*(pal\.|up\b|down\b|"#|css\()/);
    }
    for (const f of CHARTS) {
      const s = read(f);
      expect(s, f).not.toMatch(/#1F6B49|#A12E26/i);
    }
    expect(read("charts/candleDraw.ts")).not.toMatch(/--gain|--loss/);
    expect(read("charts/Atlas.tsx")).not.toMatch(/col = up \? "var\(--gain\)"/);
    expect(read("styles/orderflow.css")).not.toMatch(/\.oflow-cdl\.(gain|loss) (line|rect)/);
    expect(read("components/screener/ChartPanel.tsx")).toContain("volumeColour(b.c >= (b.o ?? b.c))");
  });

  it("the company page candles: wick 1 px and body in the candle's colour, volume at 32% / 30%, body about 62% of the slot", () => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const g = { t: ["2026-12-10", "2026-12-11"], o: [100, 110], h: [112, 111], l: [99, 95], c: [110, 96], v: [1000, 2000] };
    drawCandles(svg, g as never, (i) => 10 + i * 20, (p) => 200 - p, 12.4);
    const lines = [...svg.querySelectorAll("line")], rects = [...svg.querySelectorAll("rect")];
    expect(lines.map((l) => l.getAttribute("stroke"))).toEqual(["#26a69a", "#ef5350"]);
    expect(lines.every((l) => l.getAttribute("stroke-width") === "1")).toBe(true);
    expect(rects.map((r) => r.getAttribute("fill"))).toEqual(["#26a69a", "#ef5350"]);
    const vs = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    drawCandleVolume(vs, g as never, (i) => 10 + i * 20, 300, 40, 12.4);
    expect([...vs.querySelectorAll("rect")].map((r) => r.getAttribute("fill"))).toEqual(["rgba(38,166,154,.32)", "rgba(239,83,80,.30)"]);
    for (const f of ["charts/PriceChart.tsx", "charts/IntradayChart.tsx", "charts/Atlas.tsx", "components/GraphCharts.tsx", "components/lab/FlowTips.tsx"]) expect(read(f), f).toContain("CANDLE.body");
  });

  it("the line chart, the averages and the grid keep their colours", () => {
    const pc = read("charts/PriceChart.tsx");
    expect(pc).toContain('stroke: css("--line"), "stroke-width": 2.2');
    expect(pc).toContain('ema(g.ema50, css("--c2"), "5 4")');
    expect(pc).toContain('stroke: css("--border"), "stroke-dasharray": "3 5"');
    expect(read("components/screener/ChartPanel.tsx")).toContain('addSeries(LineSeries, { ...pf, color: pal.up, lineWidth: 2');
  });
});

describe("task #659 E24: the company chart's 3M range and Measure", () => {
  const day = (i: number) => new Date(Date.UTC(2026, 5, 1) + i * 86400000).toISOString().slice(0, 10);
  const n = 195, t = Array.from({ length: n }, (_, i) => day(i)), c = t.map((_, i) => 100 + i);
  const six = { range: "6M", grain: "daily", complete: false, series: { t, o: c, h: c, l: c, c, v: c, ema50: c, ema200: c } } as unknown as PriceRange;

  it("3M is the last three calendar months of the 6M answer, every series cut at the same day", () => {
    const r = priceLastMonths(six, 3);
    expect(r.range).toBe("3M");
    expect(r.series.t[r.series.t.length - 1]).toBe(t[n - 1]);
    expect(r.series.t[0] > "2026-09-12").toBe(true);   // last day 12 Dec 2026, three months back is 12 Sep
    expect(r.series.t[0]).toBe("2026-09-13");
    expect(new Set([r.series.t.length, r.series.c.length, r.series.o!.length, r.series.v.length, r.series.ema50.length])).toEqual(new Set([r.series.t.length]));
    expect(r.complete).toBe(true);
  });

  it("Measure says both ends, the % and ₹ change and how many bars lie between, in either click order", () => {
    const a = { t: "2026-10-06", p: 2512.4 }, b = { t: "2026-11-26", p: 2696.53 };
    const out = "6 Oct 2026 ₹2,512.40 to 26 Nov 2026 ₹2,696.53: +7.33% · +₹184.13 · 35 sessions";
    expect(measureText(a, b, 35, "session")).toBe(out);
    expect(measureText(b, a, 35, "session")).toBe(out);
    expect(measureText({ t: "2026-11-02", p: 200 }, { t: "2026-11-09", p: 190 }, 1, "week")).toBe("2 Nov 2026 ₹200.00 to 9 Nov 2026 ₹190.00: −5.00% · −₹10.00 · 1 week");
  });

  it("the page offers 3M between 1M and 6M and a Measure button for the daily and weekly chart", () => {
    const sec = read("stock/Sections.tsx");
    expect(sec).toContain('const RANGES = ["1M", "3M", "6M", "1Y", "3Y", "5Y", "MAX"];');
    expect(sec).toContain('usePrice(symbol, from ? "MAX" : range === "3M" ? "6M" : range)');
    expect(sec).toContain("aria-pressed={meas.on}"); expect(sec).toContain(">Measure</button>");
    expect(sec).toContain('role="status"');
    expect(read("charts/PriceChart.tsx")).toContain("onMeasure(measureText(at.pt(a), at.pt(i), Math.abs(i - a), at.unit));");
  });
});
