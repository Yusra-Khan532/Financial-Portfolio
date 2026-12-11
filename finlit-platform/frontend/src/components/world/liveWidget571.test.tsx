// @vitest-environment jsdom
// Task #571, Global Desk Part 25 (docs/WORLD.md): the widget layer. The one wrapper (LiveWidget) loads TradingView's script only when the widget is
// on screen (desktop) or on a tap (phones), passes the site theme and draws the widget again when it changes, takes its symbols and the partner
// referral id from the register (GET /api/world/widgets), and shows FinLit's own figures with the reason when the script is blocked, errors, is slow
// or the widget is paused. Markets today puts the Live strip above its world tiles and adds the calendar as a tab.
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LiveWidget, noteFor } from "./LiveWidget";
import { CalendarFallback, MarketsFallback } from "./LiveFallback";
import { CONSENT_KEY, resetWidgetScripts, scriptUrl, widgetAttributes, type LiveWidgets } from "../../lib/liveWidgets";
import { STRICT_ADVICE } from "../../lib/worldWording";

const STRIP = { id: "tv-ticker-tape", slot: "strip", element: "tv-ticker-tape", name: "TradingView Ticker Tape widget", what: "Live FX, crypto and index CFD prices",
  attrs: { direction: "horizontal", "item-size": "compact", "hide-chart": true }, sections: [], fallback: ["sp500", "usdinr"],
  symbols: [{ symbol: "FX_IDC:USDINR", label: "US dollar in rupees" }, { symbol: "BITSTAMP:BTCUSD", label: "Bitcoin in US dollars" }, { symbol: "FOREXCOM:SPXUSD", label: "S&P 500 (CFD)" }],
  delay: "Live", attribution: "Market data and widget by TradingView.", limits: "", on: true, why: null } as const;
const BOARD = { ...STRIP, id: "tv-market-overview", slot: "board", element: "tv-market-overview", what: "Live board", delay: "Delayed 15 min", symbols: [], attrs: { mode: "custom" },
  sections: [{ name: "India abroad", symbols: [{ symbol: "NYSE:INFY", label: "Infosys ADR" }] }, { name: "Crypto", symbols: [{ symbol: "BITSTAMP:BTCUSD", label: "Bitcoin in US dollars" }] }], fallback: [] };
const CAL = { ...STRIP, id: "tv-economic-calendar", slot: "calendar", element: "tv-economic-calendar", what: "Economic calendar", delay: "On release", symbols: [],
  attrs: { countries: "in,us,eu,gb,jp,cn" }, attribution: "Economic calendar by TradingView.", fallback: [] };
const config = (o: Partial<LiveWidgets> = {}): LiveWidgets => ({ widgets: { strip: { ...STRIP }, board: { ...BOARD }, calendar: { ...CAL } } as unknown as LiveWidgets["widgets"],
  referral: null, symbolUrl: null, scriptHost: "https://widgets.tradingview-widget.com", locale: "en", asOf: "2026-12-06T12:00:00Z", ...o });
const GM = { rows: [{ key: "sp500", label: "S&P 500", group: "US", unit: "pts", last: 7405.98, asOf: "2026-12-03", d1: 0.06, source: "FRED", delay: "End of day", as_of: "2026-12-03" },
  { key: "usdinr", label: "Rupee per US dollar", group: "Currency and yields", unit: "₹", last: 93.0431, asOf: "2026-12-04", d1: -0.12 },
  { key: "dow", label: "Dow Jones", group: "US", unit: "pts", last: 50760.79, asOf: "2026-12-04", d1: -0.77 }], sources: "FRED (St. Louis Fed); FBIL reference rate", builtAt: "2026-12-06T22:24:44+00:00" };
const MACRO = { cards: [{ key: "cpi", label: "CPI inflation", value: 6.09, unit: "%", period: "Oct 2026", date: "2026-10-31", source: "MoSPI" },
  { key: "repo", label: "RBI repo rate", value: 6, unit: "%", period: "In force today", date: "2026-12-06", source: "RBI" }] };

let answers: Record<string, unknown> = {};
let fail: Record<string, number> = {};
const io = vi.hoisted(() => ({ cbs: [] as ((e: { isIntersecting: boolean }[]) => void)[] }));
class IO { constructor(cb: (e: { isIntersecting: boolean }[]) => void) { io.cbs.push(cb); } observe() {} disconnect() {} unobserve() {} takeRecords() { return []; } }
const intersect = () => act(() => { io.cbs.forEach((cb) => cb([{ isIntersecting: true }])); });
const phone = (on: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: on, media: q, addEventListener: () => {}, removeEventListener: () => {} }));
const script = (el = "tv-ticker-tape") => document.head.querySelector<HTMLScriptElement>(`script[data-lw-src$="/${el}.js"]`);
/** A stand-in for the vendor's element, defined as the real script would; each test uses its own tag name per element via a fresh registry entry. */
const define = (tag: string) => { if (!customElements.get(tag)) customElements.define(tag, class extends HTMLElement {}); };

beforeEach(() => {
  answers = { "/api/world/widgets": config(), "/api/global-markets": GM, "/api/macro": MACRO }; fail = {};
  io.cbs = [];
  vi.stubGlobal("IntersectionObserver", IO);
  phone(false);
  vi.stubGlobal("fetch", vi.fn(async (u: string) => {
    const path = new URL(String(u), "http://x").pathname;
    if (fail[path]) return new Response("{}", { status: fail[path] });
    return new Response(JSON.stringify(answers[path] ?? {}), { status: 200, headers: { "content-type": "application/json" } });
  }));
  try { sessionStorage.clear(); } catch { /* none */ }
  document.documentElement.dataset.theme = "light";
});
afterEach(() => { cleanup(); resetWidgetScripts(); vi.unstubAllGlobals(); });

const draw = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
const strip = (timeoutMs?: number) => draw(<LiveWidget slot="strip" height={46} timeoutMs={timeoutMs} fallback={(why, keys) => <MarketsFallback why={why} keys={keys} />} />);
const settings = () => screen.findByText("Live FX, crypto and index CFD prices");

describe("task #571 (Part 25): lazy loading", () => {
  it("desktop: no script is requested until the widget comes on screen, then exactly one from the widget host", async () => {
    strip();
    await settings();
    expect(script()).toBeNull();
    expect(screen.getByText("Live prices load when this part of the page is on screen.")).toBeTruthy();
    intersect();
    await waitFor(() => expect(script()).not.toBeNull());
    expect(script()!.src).toBe("https://widgets.tradingview-widget.com/w/en/tv-ticker-tape.js");
    expect(script()!.type).toBe("module");
    expect(document.head.querySelectorAll("script[data-lw-src]")).toHaveLength(1);
  });
  it("phone: nothing loads, even on screen, until the reader taps \"Show live prices\"; the tap is kept for the visit", async () => {
    phone(true);
    strip();
    await settings();
    intersect();
    await new Promise((r) => setTimeout(r, 20));
    expect(script()).toBeNull();
    const frame = screen.getByRole("button", { name: "Show live prices" }).closest(".lw-frame") as HTMLElement;
    expect(frame.style.height).toBe("");                       // the ask grows the box: the strip's 46 px is a floor, never a cap (7 Dec 2026)
    expect(frame.style.minHeight).toBe("46px");
    fireEvent.click(screen.getByRole("button", { name: "Show live prices" }));
    await waitFor(() => expect(script()).not.toBeNull());
    expect(sessionStorage.getItem(CONSENT_KEY)).toBe("1");
    // another widget on the page (the calendar tab) now loads as it comes on screen, with no second tap
    io.cbs = [];
    draw(<LiveWidget slot="calendar" height={560} fallback={(why) => <CalendarFallback why={why} />} />);
    await screen.findByText("Economic calendar");
    expect(screen.queryByRole("button", { name: "Show the live calendar" })).toBeNull();
    intersect();
    await waitFor(() => expect(script("tv-economic-calendar")).not.toBeNull());
  });
});

describe("task #571 (Part 25): symbols, referral and theme from configuration", () => {
  it("draws the element with the register's symbols and attributes, the site theme and a transparent background; no referral link when none is set", async () => {
    const tag = `tv-ticker-tape`;
    strip();
    await settings();
    intersect();
    await waitFor(() => expect(script()).not.toBeNull());
    define(tag);
    act(() => { script()!.dispatchEvent(new Event("load")); });
    const el = await waitFor(() => { const e = document.querySelector(".lw-host > tv-ticker-tape"); expect(e).not.toBeNull(); return e!; });
    expect(el.getAttribute("symbols")).toBe("FX_IDC:USDINR,BITSTAMP:BTCUSD,FOREXCOM:SPXUSD");
    expect(el.getAttribute("theme")).toBe("light");
    expect(el.hasAttribute("transparent") && el.getAttribute("item-size") === "compact" && el.hasAttribute("hide-chart")).toBe(true);
    expect(el.hasAttribute("symbol-url")).toBe(false);
    expect(document.querySelector('.lw[data-slot="strip"]')!.getAttribute("data-phase")).toBe("ready");
    expect(screen.getByText("Live · Market data and widget by TradingView.")).toBeTruthy();       // delay and source, as the Global Desk labels data
    // the reader switches to dark: the widget is drawn again, in dark
    act(() => { document.documentElement.dataset.theme = "dark"; });
    await waitFor(() => expect(document.querySelector(".lw-host > tv-ticker-tape")!.getAttribute("theme")).toBe("dark"));
    expect(document.querySelector(".lw-host > tv-ticker-tape")).not.toBe(el);
    expect(document.querySelectorAll(".lw-host > tv-ticker-tape")).toHaveLength(1);
  });
  it("carries the partner referral id from the configuration on every symbol link", async () => {
    answers["/api/world/widgets"] = config({ referral: "777", symbolUrl: "https://www.tradingview.com/symbols/{tvexchange}-{tvsymbol}/?aff_id=777" });
    strip();
    await settings();
    intersect();
    await waitFor(() => expect(script()).not.toBeNull());
    define("tv-ticker-tape");
    act(() => { script()!.dispatchEvent(new Event("load")); });
    await waitFor(() => expect(document.querySelector(".lw-host > tv-ticker-tape")?.getAttribute("symbol-url")).toBe("https://www.tradingview.com/symbols/{tvexchange}-{tvsymbol}/?aff_id=777"));
  });
  it("names what the widget holds in FinLit's own labels (the widget shows short tickers), folded under \"What the strip shows\"", async () => {
    strip();
    await settings();
    const d = screen.getByText("What the strip shows").closest("details")!;
    expect(d.open).toBe(false);
    expect(d.textContent).toContain("US dollar in rupees, Bitcoin in US dollars, S&P 500 (CFD).");
    cleanup();
    draw(<LiveWidget slot="board" height={560} fallback={() => null} />);
    const b = (await screen.findByText("What the board shows")).closest("details")!;
    expect(b.textContent).toContain("India abroad: Infosys ADR");
  });
  it("the pure helpers: the script host is fixed, the board gets its sections, and only a TradingView link is ever passed", () => {
    expect(scriptUrl("tv-market-overview", "en")).toBe("https://widgets.tradingview-widget.com/w/en/tv-market-overview.js");
    expect(scriptUrl("tv-ticker-tape", "../evil")).toBe("https://widgets.tradingview-widget.com/w/en/tv-ticker-tape.js");
    expect(scriptUrl("script", "en")).toBeNull();
    const a = widgetAttributes(BOARD as unknown as Parameters<typeof widgetAttributes>[0], { symbolUrl: "https://evil.example/{tvsymbol}" }, "dark");
    expect(JSON.parse(a["symbol-sectors"])).toEqual([{ sectionName: "India abroad", symbols: ["NYSE:INFY"] }, { sectionName: "Crypto", symbols: ["BITSTAMP:BTCUSD"] }]);
    expect(a.theme).toBe("dark");
    expect(a.symbols).toBeUndefined();
    expect(a["symbol-url"]).toBeUndefined();
  });
});

describe("task #571 (Part 25): the fallback tile", () => {
  it("the script errors (blocked): FinLit's own figures with their as-of date and the one-line reason, then Try again asks afresh", async () => {
    strip();
    await settings();
    intersect();
    await waitFor(() => expect(script()).not.toBeNull());
    act(() => { script()!.dispatchEvent(new Event("error")); });
    await screen.findByTestId("lw-fallback");
    await screen.findByText("S&P 500");
    expect(document.body.textContent).toMatch(/Live widget not shown: the live widget could not be loaded \(a content blocker, a network filter or the provider may be stopping it\)\. FinLit's own figures are shown instead, as of 4 Dec\./);
    expect(screen.getByText("Rupee per US dollar")).toBeTruthy();
    expect(screen.queryByText("Dow Jones")).toBeNull();                       // only the register's fallback keys for this widget
    expect(screen.getByText("FRED · End of day · As of 3 Dec")).toBeTruthy();                  // Part 1: each tile names its source, delay and as-of date
    expect(screen.getByText(/Sources: FRED \(St\. Louis Fed\); FBIL reference rate\. End-of-day figures, not live prices\./)).toBeTruthy();
    expect(document.querySelector(".lw-own")!.textContent).toBe("FinLit data");
    expect(script()).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Try the live widget again" }));
    await waitFor(() => expect(script()).not.toBeNull());
  });
  it("the script never answers: after the timeout the fallback shows and says so", async () => {
    strip(1000);
    await settings();
    intersect();
    await waitFor(() => expect(script()).not.toBeNull());
    await screen.findByTestId("lw-fallback", undefined, { timeout: 3000 });
    expect(document.body.textContent).toContain("Live widget not shown: the live widget did not start within 1 second.");
  });
  it("the script loads but the widget never starts (its element is never defined): the same timeout", async () => {
    draw(<LiveWidget slot="board" height={500} timeoutMs={1000} fallback={(why, keys) => <MarketsFallback why={why} keys={keys} />} />);
    await screen.findByText("Live board");
    intersect();
    await waitFor(() => expect(script("tv-market-overview")).not.toBeNull());
    act(() => { script("tv-market-overview")!.dispatchEvent(new Event("load")); });
    await screen.findByTestId("lw-fallback", undefined, { timeout: 3000 });
    expect(document.body.textContent).toContain("the live widget did not start within 1 second");
    await screen.findByText("Dow Jones");                                    // the board's fallback: every FinLit world row
  });
  it("a widget FinLit paused in the Console never loads and says why; settings that do not load fall back too", async () => {
    answers["/api/world/widgets"] = config({ widgets: { strip: { ...STRIP, on: false, why: "FinLit has paused this live widget." } } as unknown as LiveWidgets["widgets"] });
    strip();
    await screen.findByTestId("lw-fallback");
    expect(document.body.textContent).toContain("Live widget not shown: FinLit has paused this live widget. FinLit's own figures");
    intersect();
    expect(script()).toBeNull();
    cleanup();
    fail["/api/world/widgets"] = 500;
    strip();
    await screen.findByTestId("lw-fallback", undefined, { timeout: 5000 });     // after the one retry
    expect(document.body.textContent).toContain("FinLit's live widget settings did not load");
  });
  it("the calendar's fallback: India's latest official releases with their periods and sources", async () => {
    draw(<CalendarFallback why="the live widget could not be loaded" />);
    await screen.findByText("CPI inflation");
    expect(screen.getByText("6.09%")).toBeTruthy();
    expect(screen.getByText("Oct 2026")).toBeTruthy();
    expect(document.body.textContent).toContain("as of 6 Dec.");
    expect(screen.getByRole("link", { name: "Every series on India macro" }).getAttribute("href")).toBe("/macro");
  });
});

describe("task #571 (Part 25): wording and the page", () => {
  it("every line the layer writes describes; none advises", () => {
    const lines = [noteFor(STRIP as never), noteFor(BOARD as never), noteFor(CAL as never),
      "Live widget not shown: the live widget could not be loaded. FinLit's own figures are shown instead.", "They load only when you ask, so the page stays light on a phone.",
      "Show live prices", "Show the live board", "Show the live calendar", "Try the live widget again", "Live prices load when this part of the page is on screen."];
    const ADVICE = STRICT_ADVICE;   // Part 16: the list lives in lib/worldWording.ts, held equal to the server's (world/wording.py)
    for (const l of lines) expect(l, l).not.toMatch(ADVICE);
    expect(noteFor(STRIP as never)).toContain("NSE, NSE IX and MCX are not in the widget; FinLit's own figures cover them.");
    expect(noteFor(STRIP as never)).toContain("A CFD is a broker's quote that follows the index or commodity");
  });
  it("Markets today: the Live strip sits above the world tiles, and the calendar is a tab of the same section", () => {
    const page = readFileSync(resolve(process.cwd(), "src/pages/MarketsToday.tsx"), "utf8");
    expect(page).toMatch(/tab === "prices" && <><LiveWidget slot="strip"[^\n]*\/><World \/><\/>/);
    expect(page).toMatch(/\["calendar", "Calendar"\]/);
    expect(page).toMatch(/tab === "calendar" && <LiveWidget slot="calendar"/);
  });
});
