// @vitest-environment jsdom
// Real-visitor page speed, the page side (task #672): CLS and INP read as Google reads them, one page load in five measured, one message when the
// page is hidden, the browser's own tools only, nothing stored in the browser. All figures are made up.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SAMPLE, clsOf, inpOf, payload, resetVitalsForTest, startVitals } from "./vitals";

describe("the measures", () => {
  it("CLS is the largest window of shifts not caused by the visitor (gaps under 1 s, windows at most 5 s)", () => {
    expect(clsOf([])).toBe(0);
    expect(clsOf([{ value: 0.05, startTime: 100 }, { value: 0.04, startTime: 600 }, { value: 0.5, startTime: 900, hadRecentInput: true }])).toBeCloseTo(0.09);
    expect(clsOf([{ value: 0.05, startTime: 100 }, { value: 0.04, startTime: 2000 }])).toBeCloseTo(0.05);           // a gap over 1 s starts a new window
    const steady = Array.from({ length: 12 }, (_, i) => ({ value: 0.01, startTime: i * 600 }));
    expect(clsOf(steady)).toBeCloseTo(0.09);                                                                      // a window ends after 5 s
  });

  it("INP is each interaction's longest event, then the slowest leaving out one per 50 interactions", () => {
    expect(inpOf([])).toBeUndefined();
    expect(inpOf([{ duration: 300 }])).toBeUndefined();                                                            // events that were not interactions
    expect(inpOf([{ interactionId: 1, duration: 40 }, { interactionId: 1, duration: 120 }, { interactionId: 2, duration: 80 }])).toBe(120);
    const many = Array.from({ length: 120 }, (_, i) => ({ interactionId: i + 1, duration: i === 0 ? 900 : i === 1 ? 700 : 50 + i }));
    expect(inpOf(many)).toBe(169);                                                                                // 120 interactions: the two slowest left out
  });

  it("the message holds the page, the width and rounded numbers, nothing else", () => {
    expect(JSON.parse(payload("/stocks/EXAMPLE", 390.4, { lcp: 2412.6, cls: 0.123456, ttfb: 301.2 }))).toEqual({ path: "/stocks/EXAMPLE", w: 390, lcp: 2413, cls: 0.1235, ttfb: 301 });
  });

  it("samples one page load in five, the same rate the server's report states", () => {
    const py = readFileSync(resolve(process.cwd(), "../backend/finlit/vitals.py"), "utf8")   // vitest runs from frontend/;
    expect(py).toContain(`SAMPLE = ${SAMPLE} `);
    expect(SAMPLE).toBe(5);
  });
});

type Cb = (l: { getEntries: () => unknown[] }) => void;
const observers: { type: string; cb: Cb; opts: Record<string, unknown> }[] = [];
class FakeObserver {
  static supportedEntryTypes = ["paint", "largest-contentful-paint", "layout-shift", "event", "first-input"];
  constructor(private cb: Cb) {}
  observe(o: Record<string, unknown>) { observers.push({ type: String(o.type), cb: this.cb, opts: o }); }
}
const feed = (type: string, entries: unknown[]) => observers.filter((o) => o.type === type).forEach((o) => o.cb({ getEntries: () => entries }));

const sent: { url: string; body: Record<string, unknown> }[] = [];
let visibility = "visible";
beforeEach(() => {
  resetVitalsForTest(); sent.length = 0; observers.length = 0; visibility = "visible";
  vi.stubGlobal("PerformanceObserver", FakeObserver);
  Object.defineProperty(document, "visibilityState", { configurable: true, get: () => visibility });
  Object.defineProperty(navigator, "sendBeacon", { configurable: true, value: (url: string, blob: Blob) => {
    const fr = new FileReader(); fr.onload = () => sent.push({ url, body: JSON.parse(String(fr.result)) }); fr.readAsText(blob); return true;
  } });
  vi.spyOn(performance, "getEntriesByType").mockReturnValue([{ responseStart: 320, activationStart: 0 } as unknown as PerformanceEntry]);
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });
const flush = () => new Promise((r) => setTimeout(r, 20));
const hide = () => { visibility = "hidden"; document.dispatchEvent(new Event("visibilitychange")); };

describe("startVitals", () => {
  it("watches the browser's own performance entries and sends one message when the page is hidden", async () => {
    const before = { ls: localStorage.length, ss: sessionStorage.length, ck: document.cookie };
    startVitals(() => 0.1);
    expect(observers.map((o) => o.type).sort()).toEqual(["event", "first-input", "largest-contentful-paint", "layout-shift", "paint"]);
    expect(observers.every((o) => o.opts.buffered === true)).toBe(true);
    feed("paint", [{ name: "first-contentful-paint", startTime: 900 }]);
    feed("largest-contentful-paint", [{ startTime: 1500 }, { startTime: 2100 }]);
    feed("layout-shift", [{ value: 0.02, startTime: 1000 }]);
    feed("event", [{ interactionId: 7, duration: 180 }]);
    hide(); window.dispatchEvent(new Event("pagehide")); await flush();
    expect(sent).toHaveLength(1);                                                                                 // hidden and then closed: still one message
    expect(sent[0].url).toBe("/api/vitals");
    expect(sent[0].body).toEqual({ path: location.pathname, w: window.innerWidth, lcp: 2100, inp: 180, cls: 0.02, fcp: 900, ttfb: 320 });
    expect([localStorage.length, sessionStorage.length, document.cookie]).toEqual([before.ls, before.ss, before.ck]);
  });

  it("measures nothing on the four page loads in five outside the sample, or on a page opened in the background", async () => {
    startVitals(() => 0.2);
    expect(observers).toHaveLength(0);
    resetVitalsForTest(); visibility = "hidden";
    startVitals(() => 0);
    expect(observers).toHaveLength(0);
    hide(); await flush();
    expect(sent).toHaveLength(0);
  });

  it("starts once, and never throws even when the browser refuses", async () => {
    startVitals(() => 0); startVitals(() => 0);
    expect(observers.filter((o) => o.type === "paint")).toHaveLength(1);
    Object.defineProperty(navigator, "sendBeacon", { configurable: true, value: () => { throw new Error("blocked"); } });
    expect(() => hide()).not.toThrow();
  });
});
