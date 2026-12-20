// @vitest-environment jsdom
// S6 (workspace task #666), part 2: the company page's first view on a phone (/stocks/TCS on 18 Dec 2026: 71 requests, 2.1 MB, layout shift 0.23).
// These tests keep each part of the change: the report's sections in one call per group, Discover's large lists only for a company it has placed,
// the search and AI parts preloaded only once someone is on the page, and the loading screen that keeps the footer below the fold.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, cleanup, render, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BATCHED_SECTIONS, PLAN_SECTIONS, batchedSection } from "../lib/api";
import { preloadWhenIdle } from "../lib/idle";
import { ThemeChips } from "./DiscoverThemes";
import { PageLoading } from "../components/LogoLoader";

const read = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
let calls: string[] = [];
const stubFetch = (answer: (url: string) => Response | Promise<Response>) => {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string) => { calls.push(String(url).replace(/^https?:\/\/[^/]+/, "")); return answer(String(url)); }));
};
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); });

describe("the report's sections in one call per group", () => {
  it("sections asked at the same moment go in one call for the public ones and one for the plan's, each part to its own question", async () => {
    stubFetch((url) => {
      const m = /\/api\/batch\/stocks\/TCS\/sections\?names=([a-z,]+)/.exec(url);
      if (!m) return json({ status: "unexpected" }, 500);
      return json({ sections: Object.fromEntries(m[1].split(",").map((n) => [n, { status: 200, body: { section: n } }])) });
    });
    const got = await Promise.all(["ratios", "financials", "ownership", "peers", "segments", "events"].map((n) => batchedSection<{ section: string }>("TCS", n, "consolidated")));
    expect(got.map((g) => g.section)).toEqual(["ratios", "financials", "ownership", "peers", "segments", "events"]);
    expect(calls.sort()).toEqual(["/api/batch/stocks/TCS/sections?names=events,financials,ownership", "/api/batch/stocks/TCS/sections?names=peers,ratios,segments"]);
  });
  it("a part that is not a plain answer (missing, still being built) is asked at its own address, so building a report works as before", async () => {
    stubFetch((url) => {
      if (url.includes("/api/batch/")) return json({ sections: { financials: { status: 200, body: { f: 1 } }, events: { status: "missing" } } });
      if (url.endsWith("/api/stocks/NEWCO/events")) return json({ e: 1 });
      return json({}, 500);
    });
    const [f, e] = await Promise.all([batchedSection("NEWCO", "financials", "consolidated"), batchedSection("NEWCO", "events", "consolidated")]);
    expect(f).toEqual({ f: 1 }); expect(e).toEqual({ e: 1 });
    expect(calls).toEqual(["/api/batch/stocks/NEWCO/sections?names=events,financials", "/api/stocks/NEWCO/events"]);
  });
  it("a failed batch falls back to each section's own address; a section asked alone keeps its own address; the standalone basis is passed on", async () => {
    stubFetch((url) => (url.includes("/api/batch/") ? json({ status: "down" }, 503) : json({ url })));
    await Promise.all([batchedSection("ABC", "financials", "standalone"), batchedSection("ABC", "ownership", "standalone")]);
    expect(calls.sort()).toEqual(["/api/batch/stocks/ABC/sections?names=financials,ownership&statement=standalone", "/api/stocks/ABC/financials?statement=standalone", "/api/stocks/ABC/ownership?statement=standalone"]);
    await batchedSection("XYZ", "financials", "consolidated");
    expect(calls.at(-1)).toBe("/api/stocks/XYZ/financials");
  });
  it("only the stored report's sections are batched, grouped as the server caches them (backend tests/test_section_batch_666.py checks the same lists)", () => {
    expect([...BATCHED_SECTIONS].sort()).toEqual(["events", "financials", "ownership", "peers", "ratios", "segments"]);
    expect([...PLAN_SECTIONS].sort()).toEqual(["peers", "ratios", "segments"]);
  });
});

describe("Discover's large lists only for a company Discover has placed", () => {
  const mount = () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(<QueryClientProvider client={qc}><MemoryRouter><ThemeChips symbol="NOPLACE" name="No Place Ltd" /></MemoryRouter></QueryClientProvider>);
  };
  it("a company Discover has not placed (404) gets its one line without the board (157 KB) or the screener's figures (643 KB)", async () => {
    stubFetch((url) => (url.includes("/api/discovery/company") ? json({ status: "not_found" }, 404) : json({ rows: [], themes: [] })));
    const { findByText } = mount();
    expect(await findByText(/is not in a Discover theme yet/)).toBeTruthy();
    expect(calls).toEqual(["/api/discovery/company?symbol=NOPLACE"]);
  });
  it("the hook asks for the board and the figures once the company is placed", () => {
    const src = read("stock/DiscoverThemes.tsx");
    expect(src).toContain("const placed = !!co.data;");
    expect(src).toContain("const b = useBoard(placed), u = useUniverse(placed);");
  });
});

describe("the search window and FinLit AI are preloaded once someone is on the page", () => {
  beforeEach(() => { vi.useFakeTimers(); });
  it("nothing loads while nobody has moved, touched or typed, even when the page scrolls itself", () => {
    const load = vi.fn(() => Promise.resolve());
    const stop = preloadWhenIdle(load, 2500);
    window.dispatchEvent(new Event("scroll"));
    act(() => { vi.advanceTimersByTime(60_000); });
    expect(load).not.toHaveBeenCalled();
    stop();
  });
  it("the first sign of life starts the same wait as before (2.5 s, then the browser's idle time), once", () => {
    const load = vi.fn(() => Promise.resolve());
    vi.stubGlobal("requestIdleCallback", undefined);
    const stop = preloadWhenIdle(load, 2500);
    window.dispatchEvent(new Event("pointermove"));
    window.dispatchEvent(new Event("wheel"));
    act(() => { vi.advanceTimersByTime(2499); });
    expect(load).not.toHaveBeenCalled();
    act(() => { vi.advanceTimersByTime(1); });
    expect(load).toHaveBeenCalledTimes(1);
    window.dispatchEvent(new Event("keydown"));
    act(() => { vi.advanceTimersByTime(10_000); });
    expect(load).toHaveBeenCalledTimes(1);
    stop();
  });
  it("leaving before anyone moved removes the listeners and loads nothing", () => {
    const load = vi.fn(() => Promise.resolve());
    preloadWhenIdle(load, 0)();
    window.dispatchEvent(new Event("touchstart"));
    act(() => { vi.advanceTimersByTime(10_000); });
    expect(load).not.toHaveBeenCalled();
  });
});

describe("the company report's loading screen keeps what is under it below the fold", () => {
  it("on a company report's address the loader holds a screen's height, its logo box unchanged; on another page it is as before", async () => {
    window.history.pushState({}, "", "/stocks/TCS");
    let r = render(<PageLoading label="Loading the page" route />);
    await waitFor(() => expect(r.container.querySelector(".ll-route > .ll-full")).toBeTruthy());
    cleanup();
    window.history.pushState({}, "", "/login");
    r = render(<PageLoading label="Loading the page" route />);
    expect(r.container.querySelector(".ll-route")).toBeNull();
    expect(r.container.querySelector(".ll-full")).toBeTruthy();
    window.history.pushState({}, "", "/");
  });
  it("the hold is a screen's height", () => {
    expect(read("styles/logo-loader.css")).toMatch(/\.ll-route \{ min-height: 100vh; \}/);
  });
});
