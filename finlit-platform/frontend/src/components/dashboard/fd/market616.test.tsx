// @vitest-environment jsdom
// Task #616 (pack 07): The market. README: #fd-market; chart (Lightweight Charts, the Advanced screener's settings: candles with wicks, 50 EMA #f59e0b,
// 200 EMA #6366f1, crosshair readout O H L C and change, price line); switches Nifty 50 / Sensex · D / W · Candles / Bars / Line · 1M 6M 1Y 3Y 5Y (ranges
// longer than the stored history disabled with the reason); attribution line; stats row (period high, low, from the low, change, below the high); indices
// table (header row, not hoverable, sorts by heading); Breadth with an index picker (rising / unchanged / falling, "What it adds up to", weighted move vs
// the average member); data: daily OHLC per index, 50/200-day EMA from closes.
// qa: every chart switch and range; disabled ranges explain why; crosshair readout; Sensex dates real; table sorts; breadth picker updates counts and line.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { RANGES, addsUp, breadth, changeOver, hasOhlc, inRange, nextSort, rangeOff, sortRows, stats, tableRows, weekly, withEmas, withLive, type LevelRow } from "../../../lib/fdMarket";
import { SCOPE_GROUPS, scopeRows } from "../../../lib/fdScopes";
import { FD_OWN } from "../../../lib/fdLayout";
import type { Row } from "../../../lib/screener";
import { UIProvider } from "../../../lib/ui";
import { FdDrawerProvider } from "./Kit";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const series: { kind: string; opts: Record<string, unknown>; data: unknown[] }[] = [];
vi.mock("lightweight-charts", () => {
  const S = (kind: string) => kind;
  return { CandlestickSeries: S("candles"), BarSeries: S("bars"), LineSeries: S("line"), ColorType: { Solid: "solid" }, CrosshairMode: { Normal: 0 }, LineStyle: { Dashed: 2 },
    createChart: () => ({
      addSeries: (kind: string, opts: Record<string, unknown>) => { const s = { kind, opts, data: [] as unknown[], lines: [] as Record<string, unknown>[] }; series.push(s); return { setData: (d: unknown[]) => { s.data = d; }, createPriceLine: (o: Record<string, unknown>) => { s.lines.push(o); } }; },
      timeScale: () => ({ fitContent: () => undefined }), subscribeCrosshairMove: () => undefined, unsubscribeCrosshairMove: () => undefined, remove: () => undefined }) };
});

// Two years of weekdays: Nifty with open/high/low; Sensex closes only from 26 Dec 2024 (as FinLit stores it).
function days(from: string, to: string): string[] { const out: string[] = []; const d = new Date(from + "T00:00:00Z"), e = new Date(to + "T00:00:00Z"); while (d <= e) { if (d.getUTCDay() % 6) out.push(d.toISOString().slice(0, 10)); d.setUTCDate(d.getUTCDate() + 1); } return out; }
const NIF: LevelRow[] = days("2021-12-13", "2026-12-10").map((d, i) => { const c = 20000 + i * 4 + (i % 7) * 10; return { d, c, o: c - 5, h: c + 30, l: c - 40 }; });
const SEN: LevelRow[] = days("2024-12-26", "2026-12-07").map((d, i) => ({ d, c: 80000 + i * 5 }));
const IDX = { asOf: "2026-12-11", marketOpen: false, key: [], items: [
  ["NIF50", "Nifty 50", 25885.9, 0.65], ["SNSXSENSEX", "BSE SENSEX", 84475.87, 0.76], ["NIFBAN", "Nifty Bank", 64307.9, 0.69], ["NIFMID100", "NIFTY MIDCAP 100", 62239.05, -0.07],
  ["NIFSMA100", "NIFTY Smallcap 100", 19806.7, -0.59], ["NIFIT", "Nifty IT", 34229.1, -0.77], ["INDVIX", "INDIA VIX", 14.85, 2.27], ["NIFAUTO", "Nifty Auto", 1, 1]]
  .map(([code, name, close, changePct]) => ({ code, name, close, changePct, points: 1, open: null, high: null, low: null, pe: code === "NIF50" ? 21.15 : null, pb: null, divYield: null, date: "2026-12-11", group: "Broad market", exchange: "NSE", source: "finedge" })) };
const R = (symbol: string, change_pct: number, market_cap: number): Row => ({ symbol, name: symbol, price: 100, change_pct, market_cap } as unknown as Row);
const ROWS = [R("BIG1", 1.5, 900000), R("BIG2", 1.2, 800000), R("S1", -1, 1000), R("S2", -2, 1000), R("S3", -0.5, 1000), R("S4", 0, 1000), R("IT1", 2, 5000), R("IT2", 1, 5000)];
const MEMBERS = { asOf: null, indices: { NIFTY50: ["BIG1", "BIG2", "S1", "S2", "S3"], NIFTYIT: ["IT1", "IT2", "S4", "BIG1", "BIG2"] } };
vi.mock("../../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    if (url === "/api/indices") return IDX;
    if (url.startsWith("/api/indices/NIF50/history")) return { code: "NIF50", name: "Nifty 50", rows: NIF, from: NIF[0].d, to: NIF[NIF.length - 1].d };
    if (url.startsWith("/api/indices/SNSXSENSEX/history")) return { code: "SNSXSENSEX", name: "BSE SENSEX", rows: SEN, from: SEN[0].d, to: SEN[SEN.length - 1].d };
    if (url === "/api/markets/members") return MEMBERS;
    throw new Error("unexpected " + url);
  } };
});
vi.mock("../../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../../lib/auth")>()),
  useAuth: () => ({ ready: true, user: { id: 1 }, plan: "gold", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
const { MarketBody, MarketTools, marketNote, tone } = await import("./Market");
const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><UIProvider>
  <section id="fd-market"><FdDrawerProvider><MarketTools rows={ROWS} menu={<a href="/markets">Open</a>} /><MarketBody rows={ROWS} compact={false} /></FdDrawerProvider></section></UIProvider></MemoryRouter></QueryClientProvider>);

beforeEach(() => { series.length = 0; try { localStorage.clear(); } catch { /* jsdom */ } });
afterEach(cleanup);

describe("task #616 pack 07 · the helpers", () => {
  it("weekly bars take the first open, the highest high, the lowest low and the last close, dated on the week's last day", () => {
    const w = weekly([{ d: "2026-12-07", c: 10, o: 9, h: 11, l: 8 }, { d: "2026-12-08", c: 12, o: 10, h: 14, l: 9 }, { d: "2026-12-11", c: 11, o: 12, h: 13, l: 7 }, { d: "2026-12-14", c: 15, o: 14, h: 16, l: 13 }]);
    expect(w).toEqual([{ d: "2026-12-11", c: 11, o: 9, h: 14, l: 7 }, { d: "2026-12-14", c: 15, o: 14, h: 16, l: 13 }]);
    expect(weekly([{ d: "2026-12-07", c: 10, o: 9, h: 11, l: 8 }, { d: "2026-12-08", c: 12 }])).toEqual([{ d: "2026-12-08", c: 12 }]);   // a day without OHL: close only
  });
  it("the 50 and 200 EMAs come from closes over the whole history, empty until there are enough", () => {
    const b = withEmas(NIF);
    expect(b[48].e50).toBeNull(); expect(b[49].e50).not.toBeNull(); expect(b[198].e200).toBeNull(); expect(b[199].e200).not.toBeNull();
    expect(b[49].e50).toBeCloseTo(NIF.slice(0, 50).reduce((a, r) => a + r.c, 0) / 50, 6);
  });
  it("a range longer than the stored history is off, with the reason", () => {
    expect(rangeOff("1Y", SEN[0].d, SEN[SEN.length - 1].d, "Sensex")).toBeNull();
    expect(rangeOff("3Y", SEN[0].d, SEN[SEN.length - 1].d, "Sensex")).toBe("FinLit's stored Sensex history starts on 26 Dec 2024");   // task #748 P4: the pack's words
    expect(rangeOff("5Y", NIF[0].d, NIF[NIF.length - 1].d, "Nifty 50")).toBeNull();
    expect(rangeOff("1M", null, null, "Nifty 50")).toBe("No history stored yet");
  });
  it("stats: period high and low from the day's high and low, the rise from the low, the change and the gap below the high", () => {
    const b = withEmas([{ d: "2026-12-01", c: 100, o: 99, h: 104, l: 95 }, { d: "2026-12-02", c: 110, o: 100, h: 120, l: 100 }, { d: "2026-12-03", c: 108, o: 110, h: 111, l: 105 }]);
    const s = stats(b)!;
    expect([s.high, s.low]).toEqual([120, 95]);
    expect(s.fromLow).toBeCloseTo(13.684, 2); expect(s.change).toBeCloseTo(8, 6); expect(s.belowHigh).toBeCloseTo(-10, 6);
    expect(stats(b.slice(0, 1))).toBeNull();
    expect(hasOhlc(b)).toBe(true); expect(hasOhlc(withEmas(SEN))).toBe(false);
    expect(inRange(withEmas(NIF), "1M")[0].t >= "2026-11-10").toBe(true);
    expect(changeOver(withEmas(SEN), "3Y")).toBeNull();
    expect(changeOver(b, "1M")).toBeNull();                          // three days do not reach back a month
    expect(changeOver(withEmas(NIF), "1Y")).not.toBeNull();
  });
  it("the indices table: the seven in the pack's order, sorted by a heading, back to the pack's order on the third press", () => {
    const rows = tableRows(IDX.items as never);
    expect(rows.map((r) => r.name)).toEqual(["Nifty 50", "Sensex", "Nifty Bank", "Nifty Midcap 100", "Nifty Smallcap 100", "Nifty IT", "India VIX"]);
    let s = nextSort({ k: null, dir: 1 }, "pct");
    expect(sortRows(rows, s).map((r) => r.code)[0]).toBe("INDVIX");
    s = nextSort(s, "pct"); expect(sortRows(rows, s).map((r) => r.code)[0]).toBe("NIFIT");
    s = nextSort(s, "pct"); expect(s.k).toBeNull(); expect(sortRows(rows, s)[0].code).toBe("NIF50");
    expect(sortRows(rows, nextSort({ k: null, dir: 1 }, "name"))[0].name).toBe("India VIX");
  });
  it("breadth counts rising, unchanged and falling; weighted by size against the typical member; what it adds up to", () => {
    const b = breadth(ROWS);
    expect([b.n, b.up, b.flat, b.down]).toEqual([8, 4, 1, 3]);
    expect(b.weighted).toBeGreaterThan(1); expect(b.average).toBeCloseTo(0.5, 6);
    expect(addsUp(0.4, 10, 20)).toMatch(/^a top-heavy market/);
    expect(addsUp(-0.4, 20, 10)).toMatch(/big companies pulled it down; most stocks rose/);
    expect(addsUp(0.4, 20, 10)).toMatch(/^a broad rise/); expect(addsUp(-0.4, 5, 10)).toMatch(/^a broad fall/); expect(addsUp(null, 0, 0)).toMatch(/not enough/);
  });
  it("the line under the title names the close or today so far", () => {
    expect(marketNote([R("A", 1, 10000), R("B", -1, 100), R("C", -1, 100)], "2026-12-04"))   // task #748 P4: size-weighted over companies above ₹100 Cr
      .toBe("Last close · 4 Dec · top-heavy market: big companies lifted it; most stocks fell");
    expect(marketNote([], "2026-12-11", true)).toBe("Today so far · 11 Dec · Indices, breadth and the Nifty 50 or Sensex chart");
  });
});

describe("task #616 pack 07 · the section", () => {
  it("draws candles with wicks, the two EMAs in the screener's colours, the price line, the readout, attribution and the stats row", async () => {
    show();
    expect(await screen.findByText(/O 2/)).toBeTruthy();
    const main = series.find((s) => s.kind === "candles")!;
    expect(main.opts).toMatchObject({ wickUpColor: expect.any(String), wickDownColor: expect.any(String), priceLineVisible: false, lastValueVisible: true });
    // task #748 P4 (01 §06 C53): the price tag at the right axis, and the previous close as a dashed line
    expect((main as unknown as { lines: Record<string, unknown>[] }).lines[0]).toMatchObject({ lineStyle: 2, title: "Previous close" });
    const lines = series.filter((s) => s.kind === "line").map((s) => s.opts.color);
    expect(lines).toEqual(["#f59e0b", "#6366f1"]);
    expect(screen.getByText(/50-day average/)).toBeTruthy(); expect(screen.getByText(/200-day average/)).toBeTruthy(); expect(screen.getByText("Previous close")).toBeTruthy();
    expect(screen.getByText(/10 Dec 2026/)).toBeTruthy();
    expect(screen.getByRole("link", { name: /TradingView Lightweight Charts™/ })).toBeTruthy();
    for (const k of ["Period high", "Period low", "From the low", "6M change", "From the high"]) expect(screen.getByText(k)).toBeTruthy();   // task #748 P4: the pack's labels
    expect(await screen.findByText("Close · 11 Dec")).toBeTruthy();
    expect(screen.getByRole("link", { name: "All 8 indices →" }).getAttribute("href")).toBe("/markets");
  });
  it("every switch: Bars, Line, weekly (50-week EMA), and Sensex (closes only: line, 3Y and 5Y off with the reason, its real last day)", async () => {
    show();
    await screen.findByText(/O 2/);
    fireEvent.click(screen.getByRole("button", { name: "Bars" }));
    expect(series.some((s) => s.kind === "bars")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Line" }));
    expect(series[series.length - 3].kind).toBe("line");
    const before = series.length;
    fireEvent.click(screen.getByRole("button", { name: "W" }));
    expect(await screen.findByText(/^Week to /)).toBeTruthy();
    // task #748 P4 (01 §06 C53): the 50 and 200-day averages are drawn on daily bars only
    expect(screen.queryByText(/day average/)).toBeNull(); expect(series.slice(before).filter((s) => s.opts.color === "#f59e0b")).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "1Y" }));
    expect(screen.getByRole("button", { name: "1Y" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(screen.getByRole("group", { name: "Index" })).getByRole("button", { name: "Sensex" }));
    expect(await screen.findByText(/stored closes to 7 Dec/)).toBeTruthy();
    const y3 = screen.getByRole("button", { name: "3Y" }) as HTMLButtonElement;
    expect(y3.disabled).toBe(true); expect(y3.title).toBe("FinLit's stored Sensex history starts on 26 Dec 2024");
    const candles = screen.getByRole("button", { name: "Candles" }) as HTMLButtonElement;
    expect(candles.disabled).toBe(true); expect(candles.title).toMatch(/open, high and low are not stored/);
  });
  it("the indices table sorts by heading and its rows carry no hover", async () => {
    show();
    const table = await screen.findByRole("table");
    await within(table).findByText("25,885.90");
    const head = within(table).getByRole("button", { name: /Day/ });
    fireEvent.click(head);
    expect(head.closest("th")!.getAttribute("aria-sort")).toBe("descending");
    expect(within(table).getAllByRole("row")[1].textContent).toContain("India VIX");
    expect(within(table).getByRole("button", { name: /Last close/ })).toBeTruthy();   // the close while the market is shut; "Level" while it is open
    const css = read("components/dashboard/fd/fd.css");
    expect(css).toContain(".fd .fd-mk-t tbody tr:hover td { background: transparent;");
  });
  it("the breadth picker updates the counts and the line", async () => {
    show();
    expect(await screen.findByText("▲ 4 rising")).toBeTruthy();
    expect(screen.getByText(/a top-heavy market|a broad rise/)).toBeTruthy();
    await screen.findByRole("option", { name: "Nifty 50 (5)" });   // 07 options: the pack's keys, the count of members with a price today
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "idx:NIFTY50" } });
    expect(screen.getByText("▲ 2 rising")).toBeTruthy(); expect(screen.getByText("▼ 3 falling")).toBeTruthy();
    expect(screen.getByText(/a top-heavy market: big companies lifted it; most stocks fell/)).toBeTruthy();
    expect(screen.getByText(/the typical member/)).toBeTruthy();
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "idx:NIFTYIT" } });
    expect(screen.getByText("▲ 4 rising")).toBeTruthy(); expect(screen.getByText(/a broad rise/)).toBeTruthy();
  });
});

describe("task #616 pack 07 · wiring and styles", () => {
  it("replaces Markets today, the breadth snapshot and (task #748 P4) the six readings card, now the verdict bar and its panel", () => {
    expect([...FD_OWN.market!]).toEqual(["market", "snapshot", "marketread"]);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "market" && <MarketBody rows={rows}');
    expect(dash).toContain("Open Rates and inflation");
  });
  it("its rules sit under .fd and its classes are fd- prefixed", () => {
    const css = read("components/dashboard/fd/fd.css"), from = css.indexOf("(pack 07): The market"), next = css.indexOf("/* ---------- Task #616 (pack", from), block = css.slice(from, next < 0 ? undefined : next);   // this pack's block only
    const rules = block.split("\n").filter((l) => l.includes("{") && !l.startsWith("@media") && !l.startsWith("/*"));
    expect(rules.length).toBeGreaterThan(30);
    for (const r of rules) for (const part of r.split("}")) { const sel = part.split("{")[0]; for (const x of sel.split(",")) if (x.trim()) expect(x.trim(), x).toMatch(/^\.fd \.fd-/); }
  });
});

describe("06 The market · task #748 P4 (the Dashboard developer pack of 16 Dec, 01 spec §06)", () => {
  it("C50: the ranges are 1M 3M 6M 1Y 3Y 5Y; C54: today's live bar is added to the stored history (a close without open/high/low only to a closes-only history)", () => {
    expect(RANGES).toEqual(["1M", "3M", "6M", "1Y", "3Y", "5Y"]);
    const rows: LevelRow[] = [{ d: "2026-12-15", c: 100, o: 99, h: 101, l: 98 }];
    expect(withLive(rows, { date: "2026-12-16", close: 102, open: 100, high: 103, low: 99 })).toEqual([...rows, { d: "2026-12-16", c: 102, o: 100, h: 103, l: 99 }]);
    expect(withLive(rows, { date: "2026-12-16", close: 102, open: null, high: null, low: null })).toEqual(rows);
    expect(withLive([{ d: "2026-12-15", c: 100 }], { date: "2026-12-16", close: 102, open: null, high: null, low: null })).toEqual([{ d: "2026-12-15", c: 100 }, { d: "2026-12-16", c: 102 }]);
    expect(withLive(rows, { date: "2026-12-15", close: 102, open: 1, high: 1, low: 1 })).toEqual(rows);
  });
  it("C56 (07 options): Breadth of offers 114 choices under the pack's keys; members come from the index lists, sectors and industries from the universe", () => {
    expect(1 + SCOPE_GROUPS.reduce((n, g) => n + g.options.length, 0)).toBe(114);
    expect(SCOPE_GROUPS.map((g) => [g.group, g.options.length])).toEqual([["Broad market", 7], ["Mid and small", 8], ["Sector and theme indices", 18], ["NSE sectors", 22], ["NSE industries", 58]]);
    const rs = [{ symbol: "A", cls_sector: "Healthcare", cls_industry: "Pharmaceuticals & Biotechnology" }, { symbol: "B", cls_sector: "Information Technology", cls_industry: "IT - Software" }];
    expect(scopeRows("idx:NIFTY50", rs, { NIFTY50: ["B"] }).map((r) => r.symbol)).toEqual(["B"]);
    expect(scopeRows("sec:Healthcare", rs, {}).map((r) => r.symbol)).toEqual(["A"]);
    expect(scopeRows("all", rs, {}).length).toBe(2);
  });
  it("C57: the verdict's colour follows the largest group (1 good · 3 mixed · 2 warnings is gold)", () => {
    expect([tone({ good: 1, mixed: 3, warning: 2 }), tone({ good: 4, mixed: 1, warning: 1 }), tone({ good: 1, mixed: 1, warning: 4 }), tone({ good: 2, mixed: 0, warning: 2 })]).toEqual(["a", "g", "r", "a"]);
  });
  it("C50–C53, C55: the head names the close with change and points; Sensex on 5Y falls back to 1Y; the averages and the previous close in the key; the pack's stat labels", async () => {
    show();
    await screen.findByText(/O 2/);
    expect(document.querySelector(".fd-mk-now")!.textContent).toBe("Nifty 50 · close of 11 Dec25,885.90+0.65% · +1.00");
    fireEvent.click(screen.getByRole("button", { name: "5Y" }));
    expect(screen.getByRole("button", { name: "5Y" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(within(screen.getByRole("group", { name: "Index" })).getByRole("button", { name: "Sensex" }));
    expect(await screen.findByText(/stored closes to 7 Dec/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "1Y" }).getAttribute("aria-pressed")).toBe("true");
    expect((screen.getByRole("button", { name: "5Y" }) as HTMLButtonElement).title).toBe("FinLit's stored Sensex history starts on 26 Dec 2024");
  });
  it("C56: India VIX's change is neutral; the breadth group shows its count and is remembered", async () => {
    show();
    const table = await screen.findByRole("table");
    const vix = within(table).getByText("India VIX").closest("tr")!.querySelectorAll("td")[2];
    expect(vix.className).toContain("fd-vix"); expect(vix.className).not.toMatch(/fd-up|fd-dn/);
    await screen.findByRole("option", { name: "Nifty IT (5)" });
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "idx:NIFTYIT" } });
    expect(localStorage.getItem("fd748-bscope")).toBe("idx:NIFTYIT");
    cleanup(); show();
    expect(((await screen.findByRole("combobox")) as HTMLSelectElement).value).toBe("idx:NIFTYIT");
  });
  it("C57: WHAT THE MARKET ADDS UP TO with the verdict bar; Show the six readings → and the header's expand open the readings with breadth by size", async () => {
    show();
    expect(await screen.findByText("What the market adds up to")).toBeTruthy();
    expect(await screen.findByText("At the close · 11 Dec")).toBeTruthy();
    expect(document.querySelector(".fd-mk-vd .fd-verdict")!.textContent).toMatch(/^At the close · 11 Dec\d+ good signs?\d+ mixed\d+ warnings?/);
    fireEvent.click(screen.getByRole("button", { name: "Show the six readings" }));
    const d = await screen.findByRole("dialog", { name: "What the market adds up to" });
    expect(within(d).getByText("Breadth by size, today")).toBeTruthy();
    expect([...d.querySelectorAll(".fd-mk-bs tbody td:first-child")].map((t) => t.textContent)).toEqual(["Nifty 50", "Nifty Next 50", "Nifty Midcap 150", "Nifty Smallcap 250", "Nifty Microcap 250", "All listed"]);
    fireEvent.keyDown(document, { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Expand The market" }));
    expect(await screen.findByRole("dialog", { name: "What the market adds up to" })).toBeTruthy();
  });
  it("C58 and the phone rules: Chart | Indices and breadth tabs, the toolbar in one sideways row, the first four indices", async () => {
    show();
    const tabs = await screen.findByRole("tablist", { name: "The market on a phone" });
    expect(within(tabs).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Chart", "Indices and breadth"]);
    fireEvent.click(within(tabs).getByRole("tab", { name: "Indices and breadth" }));
    expect(document.querySelector(".fd-mk")!.getAttribute("data-mt")).toBe("side");
    const css = read("components/dashboard/fd/fd.css"), block = css.slice(css.indexOf("Task #748 P4 (pack 01 §06)"));
    for (const r of [".fd .fd-mk[data-mt=\"chart\"] .fd-mk-side { display: none; }", ".fd .fd-mk .fd-mk-ctl { flex-wrap: nowrap; overflow-x: auto;", ".fd .fd-mk-t tbody tr:nth-child(n+5) { display: none; }", "border-left: 4px solid var(--amber)"]) expect(block).toContain(r);
  });
});
