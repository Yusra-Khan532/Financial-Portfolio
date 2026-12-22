// @vitest-environment jsdom
// World markets (/world/markets; Global Desk Part 7, task #588, docs/WORLD.md D57-D60). Each tile shows its figure, change with a word, source,
// delay, as-of time, what the figure is and FinLit's India line; a blank tile shows a dash and the reason, never a figure; GIFT Nifty older than 15
// minutes shows the overnight India proxies; the tabs switch with a click and the arrow keys and keep the address; the ADRs, the gauges (compact,
// "Computed by FinLit") and the emerging markets have their own tabs; the driver link shows only while the desk is open; Markets today links here.
// The figures here are made up for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Gauge } from "../lib/gauges";
import { asOfText, emValue, groupsOf, moveText, tileValue, unitWords, type MarketTile, type WorldMarkets } from "../lib/worldMarkets";
import { WorldMarketsPage } from "./WorldMarkets";

const T = (o: Partial<MarketTile>): MarketTile => ({
  key: "sp500", label: "S&P 500", tab: "indices", group: "United States", unit: "pts", class: "index", instrument: "index level (^GSPC)",
  india: "The 500 largest US companies; a large move tends to show in Asian trading the next morning.", driver: "fpi-flows", driverUrl: "/world/drivers/fpi-flows",
  value: 7297.07, prev: 7405.98, d1: -1.47, w1: -0.01, m1: -5.09, line: [["2026-11-05", 7600], ["2026-12-04", 7297.07]], state: "closed",
  source: "Yahoo Finance", sourceId: "yahoo-chart", sourceName: "Yahoo Finance chart endpoint", attribution: "Source: Yahoo Finance.",
  delay: "Delayed 15 min", asOf: "2026-12-04T21:45+00:00", asOfKind: "time", why: null, ...o });
const GAUGE: Gauge = { id: "overnight_india", label: "Overnight India signal", line: "How India's shares traded in New York.", unit: "%", version: 1,
  formula: "overnight_india@1", cadence: "Every hour", method: ["It describes what these prices did."], credit: "Computed by FinLit from Yahoo Finance chart endpoint",
  sourceIds: ["yahoo-chart"], sources: [], methodUrl: "/world/gauges#overnight_india", value: 0.42, asOf: "2026-12-04", change: null, prevDate: null };
const BOARD = (gift: Partial<WorldMarkets["gift"]> = {}): WorldMarkets => ({
  tabs: [{ id: "indices", label: "Indices", line: "The main stock indices abroad, by region" }, { id: "funds", label: "Funds and ADRs", line: "US funds and ADRs" },
    { id: "rates", label: "Rates", line: "Government bond yields and central bank rates" }, { id: "crypto", label: "Crypto", line: "Bitcoin and ether" }],
  tiles: [
    T({}),
    T({ key: "nikkei", label: "Nikkei 225", group: "Asia and Pacific", value: 59608, d1: 0.56, state: "open", asOf: "2026-12-07T06:16+00:00", driver: null, driverUrl: null }),
    T({ key: "us10y", label: "US 10-year yield", tab: "rates", group: "United States", unit: "%", class: "rate", value: 5.08, d1: 0.08, w1: 0.23, m1: null,
      source: "Federal Reserve (H.15)", delay: "End of day", asOf: "2026-12-03", asOfKind: "day", state: "closed", line: [] }),
    T({ key: "in10y", label: "India 10-year yield", tab: "rates", group: "India", unit: "%", class: "rate", value: null, d1: null, w1: null, m1: null, line: [],
      source: null, sourceId: null, delay: null, asOf: null, state: null, why: "CCIL: the page did not list the 10-year government bond in the form FinLit reads" }),
    T({ key: "btc", label: "Bitcoin", tab: "crypto", group: "Crypto", unit: "US$", class: "crypto", value: 48050.97, d1: 10.27, d1Label: "24 h", source: "Coinbase",
      delay: "Live (24-hour move)", historySource: "Yahoo Finance", asOf: "2026-12-07T06:15+00:00", state: "open" }),
    T({ key: "adr_hdb", label: "HDFC Bank ADR", tab: "funds", group: "Indian ADRs", unit: "US$", class: "ADR", value: 28.63, d1: 2.36 }),
  ],
  gift: { ...T({ key: "giftnifty", label: "GIFT Nifty", tab: "india", group: "India before the open", class: "future", value: 25881.5, d1: -0.02,
    asOf: "2026-12-07T06:10+00:00", source: "NSE IX", delay: "Exchange's last trade", state: "open", extra: { contract: "NIFTY 29-Dec-2026 futures" },
    india: "Nifty 50 futures traded in GIFT City; before 09:15 IST their price is a market-implied level for the Nifty, not a forecast of its open." }),
    ageMin: 5, sessions: "06:30 to 15:40 and 16:35 to 02:45 IST", status: "Session 1 Normal Market Open", stale: false,
    vsNifty: { niftyClose: 25800, niftyDate: "2026-12-04", gap: 81.5, gapPct: 0.32, note: "A futures price includes the cost of carrying the position to expiry." }, ...gift },
  adrs: { date: "2026-12-04", rupee: 90, credit: "Computed by FinLit from Yahoo Finance chart endpoint", why: null, note: "The ADR's price in rupees per Indian share.",
    rows: [{ adr: "HDB", nse: "HDFCBANK", ratio: 3, adrClose: 30, nseClose: 880, nseDate: "2026-12-04", rupees: 900, premium: 2.27, label: "HDFC Bank ADR" }] },
  gauges: [GAUGE], gaugesPlanned: [],
  em: { rows: [{ iso3: "IND", name: "India", indexName: "Nifty 50", index: { key: "em_ind", value: 25738.05, d1: 0.14, w1: null, m1: null, unit: "pts", state: "open",
    asOf: "2026-12-07T06:31+00:00", asOfKind: "time", source: "Yahoo Finance", delay: "Delayed 15 min", instrument: "index level (^NSEI)", why: null },
    growth: { year: 2025, value: 7.5667, prev: 7.0993, prevYear: 2024 } },
    { iso3: "CHL", name: "Chile", indexName: "IPSA", index: null, indexWhy: "No free source for this index is read yet." }],
    indicators: { growth: { label: "GDP growth", unit: "%" }, inflation: { label: "Inflation (consumer prices)", unit: "%" }, currentAccount: { label: "Current account", unit: "% of GDP" },
      reserves: { label: "Reserves", unit: "months of imports" } }, at: "2026-12-07T06:00+00:00", line: "India beside other emerging economies.",
    credit: "Source: World Bank, World Development Indicators (CC BY 4.0).", why: null },
  summary: { tiles: 6, shown: 5, dashes: 1, open: 3 }, credits: ["Source: Yahoo Finance.", "Source: NSE International Exchange (NSE IX)."],
  disclaimer: "Information only, not investment advice. The India lines describe how a market can reach India; they are not forecasts.",
  ran: "2026-12-07T06:15:00+00:00", builtAt: "2026-12-07T06:16:00+00:00", asOfIst: "11:46",
});
const GM = { rows: [], home: { city: "Mumbai", lat: 19.08, lon: 72.88, open: false }, asOfIst: "11:46", summary: { open: 0, markets: 0, indices: 0, down: 0, up: 0 },
  disclaimer: "", sources: "" };
const data = vi.hoisted(() => ({ board: null as unknown, fail: false, desk: false, globe: false }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    if (url === "/api/world/status") return { desk: data.desk, adminOnly: false };
    if (data.fail) throw new real.ApiError(503, { status: "updating" } as never);
    if (url === "/api/world/markets") return data.board;
    if (url === "/api/world/widgets") return { widgets: {} };              // no widget in the register: the Live strip shows FinLit's own figures
    if (url === "/api/global-markets" && data.globe) return GM;
    throw new real.ApiError(503, { status: "updating" } as never);
  } };
});
afterEach(() => { cleanup(); data.board = null; data.fail = false; data.desk = false; data.globe = false; });

function Where() { const l = useLocation(); return <output data-testid="where">{l.pathname + l.search}</output>; }
const wrap = (board: WorldMarkets, path = "/world/markets") => {
  data.board = board;
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}><Routes><Route path="/world/markets" element={<><WorldMarketsPage /><Where /></>} /></Routes></MemoryRouter>
    </QueryClientProvider>);
};
const tile = (name: string) => screen.getByRole("article", { name });

describe("World markets page (task #588)", () => {
  it("shows each tile with its figure, change and word, source, delay, as-of time, class and India line", async () => {
    wrap(BOARD());
    expect(await screen.findByRole("heading", { level: 1, name: "World markets" })).toBeTruthy();
    const sp = await screen.findByRole("article", { name: "S&P 500" });
    expect(within(sp).getByText("7,297.07")).toBeTruthy();
    expect(within(sp).getByText("Down:")).toBeTruthy();
    expect(within(sp).getByText(/−1\.47%/)).toBeTruthy();
    expect(within(sp).getByText("Yahoo Finance · Delayed 15 min · 3:15 am IST, 5 Dec")).toBeTruthy();
    expect(within(sp).getByText("Closed")).toBeTruthy();
    expect(within(sp).getByText("index")).toBeTruthy();
    expect(within(sp).getByText(/The 500 largest US companies/)).toBeTruthy();
    expect(within(sp).getByText("1 month −5.09%")).toBeTruthy();
    expect(within(sp).getByRole("img").getAttribute("aria-label")).toContain("2 closes");
    expect(within(tile("Nikkei 225")).getByText("Trading")).toBeTruthy();
    expect(screen.getByText(/of 6 markets have a figure/)).toBeTruthy();
  });

  it("GIFT Nifty: its contract, last trade, the gap to the Nifty 50's close; fresh, so no proxies", async () => {
    wrap(BOARD());
    const g = (await screen.findByRole("heading", { level: 2, name: /^GIFT Nifty/ })).closest("section")!;
    expect(within(g).getByText("25,881.50")).toBeTruthy();
    expect(within(g).getByText(/NIFTY 29-Dec-2026 futures/)).toBeTruthy();
    expect(within(g).getByText(/\(5 min ago\)/)).toBeTruthy();
    expect(within(g).getByText(/\+81\.50 points/)).toBeTruthy();
    expect(within(g).getByText(/4 Dec 2026/)).toBeTruthy();
    expect(within(g).queryByText("Overnight India proxies")).toBeNull();
  });

  it("GIFT Nifty older than 15 minutes shows the overnight India proxies and FinLit's signal, computed by FinLit", async () => {
    wrap(BOARD({ ageMin: 40, stale: true, proxy: { label: "Overnight India proxies", line: "GIFT Nifty's last trade is more than 15 minutes old.", gauge: GAUGE,
      rows: [{ key: "inda", label: "India fund (INDA)", value: 52.59, unit: "US$", d1: 0.13, state: "closed", asOf: null, source: "Yahoo Finance", delay: "Delayed 15 min", why: null }] } }));
    const g = (await screen.findByRole("heading", { level: 2, name: /^GIFT Nifty/ })).closest("section")!;
    const p = within(g).getByRole("heading", { level: 3, name: "Overnight India proxies" }).parentElement!;
    expect(within(p).getByText("India fund (INDA)")).toBeTruthy();
    expect(within(p).getByText("+0.13%")).toBeTruthy();
    expect(within(p).getByText("Computed by FinLit from Yahoo Finance chart endpoint")).toBeTruthy();
    expect(within(p).getByText("+0.42%")).toBeTruthy();
  });

  it("a blank tile shows a dash and the reason, never a figure; a yield moves in points", async () => {
    wrap(BOARD(), "/world/markets?tab=rates");
    const b = await screen.findByRole("article", { name: "India 10-year yield" });
    expect(within(b).getByText("—")).toBeTruthy();
    expect(within(b).getByText(/CCIL: the page did not list/)).toBeTruthy();
    const y = tile("US 10-year yield");
    expect(within(y).getByText("5.08%")).toBeTruthy();
    expect(within(y).getByText(/\+0\.08 pt/)).toBeTruthy();
    expect(within(y).getByText("Federal Reserve (H.15) · End of day · 3 Dec 2026")).toBeTruthy();
  });

  it("the tabs switch with a click and the arrow keys and keep the address", async () => {
    wrap(BOARD());
    const tabs = await screen.findByRole("tablist", { name: "World markets" });
    expect(within(tabs).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Indices", "Funds and ADRs", "Rates", "Crypto", "FinLit gauges", "Emerging markets"]);
    fireEvent.click(within(tabs).getByRole("tab", { name: "Crypto" }));
    const btc = tile("Bitcoin");
    expect(within(btc).getByText(/24 h/)).toBeTruthy();
    expect(within(btc).getByText(/week and month from Yahoo Finance/)).toBeTruthy();
    expect(screen.getByTestId("where").textContent).toBe("/world/markets?tab=crypto");
    fireEvent.keyDown(within(tabs).getByRole("tab", { name: "Crypto" }), { key: "ArrowRight" });
    expect(within(tabs).getByRole("tab", { name: "FinLit gauges" }).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("link", { name: "How it is computed" }).getAttribute("href")).toBe("/world/gauges#overnight_india");
    fireEvent.keyDown(within(tabs).getByRole("tab", { name: "FinLit gauges" }), { key: "ArrowRight" });
    const em = screen.getByRole("table");
    expect(within(em).getByText("India")).toBeTruthy();
    expect(within(em).getByText("7.6%")).toBeTruthy();
    expect(within(em).getByText(/No free source for this index/)).toBeTruthy();
    expect(screen.getByText(/World Development Indicators/)).toBeTruthy();
  });

  it("the funds tab has each ADR beside its NSE close in rupees", async () => {
    wrap(BOARD(), "/world/markets?tab=funds");
    const t = await screen.findByRole("table");
    const row = within(t).getByRole("row", { name: /HDFC Bank ADR/ });
    expect(within(row).getByText("₹900.00")).toBeTruthy();
    expect(within(row).getByText("₹880.00")).toBeTruthy();
    expect(within(row).getByText("+2.27%")).toBeTruthy();
  });

  it("links the driver only while the desk is open", async () => {
    wrap(BOARD());
    await screen.findByRole("article", { name: "S&P 500" });
    expect(screen.queryByRole("link", { name: "The driver behind S&P 500" })).toBeNull();
    cleanup();
    data.desk = true;
    wrap(BOARD());
    expect((await screen.findByRole("link", { name: "The driver behind S&P 500" })).getAttribute("href")).toBe("/world/drivers/fpi-flows");
  });

  it("says so when the screen cannot be loaded", async () => {
    data.fail = true;
    wrap(BOARD());
    expect((await screen.findByRole("alert")).textContent).toContain("could not be loaded");
  });
});

describe("world markets wording (lib/worldMarkets.ts)", () => {
  it("writes each figure, move and time in its own terms", () => {
    expect(tileValue({ value: 93.05, unit: "US$/bbl" })).toBe("$93.05");
    expect(tileValue({ value: 1.0832, unit: "US$", class: "currency" })).toBe("$1.0832");
    expect(tileValue({ value: 2.2, unit: "US$", class: "ADR" })).toBe("$2.20");          // a share under $10 is a price, two decimals
    expect(tileValue({ value: 92.635, unit: "₹" })).toBe("₹92.64");
    expect(tileValue({ value: 160.726, unit: "¥" })).toBe("¥160.73");
    expect(tileValue({ value: 4.86, unit: "%" })).toBe("4.86%");
    expect(tileValue({ value: null, unit: "pts" })).toBe("—");
    expect(unitWords("US$/bbl")).toBe("a barrel");
    expect(unitWords("pts")).toBe("");
    expect(moveText(0.08, "%")).toBe("+0.08 pt");
    expect(moveText(-1.47, "pts")).toBe("−1.47%");
    expect(moveText(0.001, "pts")).toBe("0.00%");
    expect(moveText(null, "pts")).toBe("—");
    expect(asOfText({ asOf: "2026-12-07T06:16+00:00", asOfKind: "time" })).toBe("11:46 am IST, 7 Dec");
    expect(asOfText({ asOf: "2026-11-01", asOfKind: "month" })).toBe("Nov 2026");
    expect(asOfText({ asOf: "2026-12-04", asOfKind: "day" })).toBe("4 Dec 2026");
    expect(emValue({ year: 2025, value: -0.6, prev: null, prevYear: null }, "% of GDP")).toBe("−0.6% of GDP");
    expect(emValue(undefined, "%")).toBe("—");
    expect(groupsOf(BOARD().tiles, "indices").map(([g]) => g)).toEqual(["United States", "Asia and Pacific"]);
  });

  it("a tile whose sources all fail shows its last figure greyed with its day and age beside the reason, never as current", async () => {
    const b = BOARD();
    b.tiles.push(T({ key: "copper", label: "Copper", tab: "indices", group: "United States", unit: "US$/lb", class: "future", value: null, d1: null, w1: null, m1: null,
      line: [], source: null, sourceId: null, delay: null, asOf: null, state: null, why: "Yahoo Finance: 4 symbols: answered HTTP 429",
      last: { value: 5.1234, asOf: "2026-11-20", source: "Yahoo Finance", unit: "US$/lb", ageDays: 17 } }));
    wrap(b);
    const cu = await screen.findByRole("article", { name: "Copper" });
    expect(within(cu).getByLabelText("Last figure $5.12, 17 days old").className).toContain("wmk-old");
    expect(within(cu).getByText("Last figure: 20 Nov 2026, Yahoo Finance; 17 days old, so not shown as current.")).toBeTruthy();
    expect(within(cu).getByText("Why it is not current:")).toBeTruthy();
    expect(within(cu).queryByText("Down:")).toBeNull();
    fireEvent.click(screen.getByRole("tab", { name: "Rates" }));
    expect(within(tile("India 10-year yield")).getByText("Why it is blank:")).toBeTruthy();       // nothing held: the dash and the reason only
  });

  it("GIFT Nifty gives the reason instead of a gap when the Nifty 50's last close is too old", async () => {
    wrap(BOARD({ vsNifty: undefined, vsNiftyWhy: "The Nifty 50's last close in FinLit's index store is from 27 Nov 2026, more than 5 days old, so no gap is worked out." }));
    expect(await screen.findByText("No gap to the Nifty 50:")).toBeTruthy();
    expect(screen.getByText(/from 27 Nov 2026, more than 5 days old/)).toBeTruthy();
    expect(screen.queryByText(/Nifty 50's close of/)).toBeNull();
  });

  it("the Live strip sits above the tiles through the one widget wrapper, and the globe shows where the markets are", async () => {
    data.globe = true;
    const { container } = wrap(BOARD());
    await screen.findByRole("article", { name: "S&P 500" });
    const live = container.querySelector(".wmk-live")!;
    expect(live).toBeTruthy();
    expect(live.compareDocumentPosition(container.querySelector(".wmk-tabs")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(await screen.findByRole("heading", { level: 2, name: "Where the markets are" })).toBeTruthy();
    expect(screen.getByRole("img", { name: /^World markets/ })).toBeTruthy();
    expect(screen.getByText(/As of 11:46 IST/)).toBeTruthy();
  });

  it("the page, the tile and the styles say describe-only things, use the wmk- prefix and the site's tokens; Markets today links here", () => {
    const src = ["../components/world/MarketTile.tsx", "./WorldMarkets.tsx", "../lib/worldMarkets.ts"].map((f) => readFileSync(join(__dirname, f), "utf8")).join("\n");
    expect(src).not.toMatch(/\b(buy|sell|accumulate|target price|multibagger|top pick)\b/i);
    const css = readFileSync(join(__dirname, "../styles/world-markets.css"), "utf8");
    for (const m of css.matchAll(/^\.([\w-]+)/gm)) expect(m[1].startsWith("wmk-")).toBe(true);
    expect(css).not.toMatch(/font-size:\s*\d/);
    expect(css).not.toMatch(/border-radius:\s*\d+px/);
    const others = ["world.css", "markets-today.css"].map((f) => readFileSync(join(__dirname, "../styles", f), "utf8")).join("\n");
    expect(others).not.toMatch(/\.wmk-/);
    expect(readFileSync(join(__dirname, "MarketsToday.tsx"), "utf8")).toContain('<Link to="/world/markets">All world markets</Link>');
  });
});

// Task #660 part R (24-i1, 24-i3): the shared i on GIFT Nifty and on the Volatility tab's line, with the pack's words.
describe("task #660 R: World markets i buttons", () => {
  it("GIFT Nifty and the Volatility tab each carry the shared i", async () => {
    wrap(BOARD());
    const h = await screen.findByRole("heading", { level: 2, name: /^GIFT Nifty/ });
    expect(within(h).getByRole("button", { name: "What is GIFT Nifty?" })).toBeTruthy();
    cleanup();
    const b = BOARD(); b.tabs = [...b.tabs, { id: "volatility", label: "Volatility", line: "How much markets expect, or have seen, prices swing" }];
    wrap(b, "/world/markets?tab=volatility");
    expect(await screen.findByRole("button", { name: "What is the Volatility tab?" })).toBeTruthy();
  });
});
