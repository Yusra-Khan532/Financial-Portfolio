// @vitest-environment jsdom
// Task #576, Global Desk Part 1 (docs/WORLD.md): one world data store feeds every screen. On the Dashboard's Global markets card, Markets today's World
// markets tiles and the Live strip's fallback tiles, every row with a figure names its source, its delay ("End of day", "Delayed 15 min") and the date
// of its figure: the index levels, gold and the FTSE 100 through its tracker fund keep their figures; a row whose data is missing (here: no key on the
// server) shows a dash and its reason.
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { level, names, sourceLine, splitRows, type WorldRow } from "../../lib/worldRows";

const NO_KEY = "Not connected yet: this series needs a market-data key on the server (EODHD or Twelve Data).";
const TRK_NOTE = "Shown through iShares Core FTSE 100 UCITS ETF (ISF), a fund that tracks the FTSE 100: the moves follow the index; the price is the fund's (pence), not the index level.";
type P = { city: string; lat: number; lon: number; open: boolean };
const val = (key: string, label: string, group: string, unit: string, last: number, d1: number, source: string, sourceId: string, delay: string, asOf: string,
  place: P | null = null, extra: Record<string, unknown> = {}) => ({
  key, label, group, unit, last, asOf, as_of: asOf, d1, w1: d1 * 2, m1: d1 * 3, line: [[asOf, last]], source, sourceId, sourceName: source + " (full name)", delay,
  why: null, live: place ? "/markets" : null, place, tracker: null, ...extra });
const dash = (key: string, label: string, group: string, place: P) => ({ key, label, group, unit: "pts", last: null, asOf: null, as_of: null, d1: null, w1: null, m1: null,
  line: [], source: null, sourceId: null, sourceName: null, delay: null, why: NO_KEY, live: "/markets", place, tracker: null });
const NY = { city: "New York", lat: 40.71, lon: -74.01, open: false };
const DATA = {
  asOfIst: "06:05", summary: { open: 0, markets: 3, indices: 3, down: 1, up: 2 }, disclaimer: "Information only, not investment advice.",
  sources: "FRED graph CSV; EODHD (free key); FBIL reference rate; Federal Reserve H.15 data download", builtAt: "2026-12-07T00:35:00+00:00",
  home: { city: "Mumbai", lat: 19.08, lon: 72.88, open: false },
  rows: [
    val("sp500", "S&P 500", "US", "pts", 7405.98, 0.06, "FRED", "fred-csv", "End of day", "2026-12-04", NY),
    val("dow", "Dow Jones", "US", "pts", 50760.79, -0.77, "FRED", "fred-csv", "End of day", "2026-12-04", NY),
    val("ftse", "FTSE 100", "Europe", "GBX", 921.4, 0.49, "EODHD", "eodhd-free", "End of day", "2026-12-04", { city: "London", lat: 51.51, lon: -0.13, open: false },
      { tracker: { name: "iShares Core FTSE 100 UCITS ETF (ISF)", code: "ISF", unit: "GBX", note: TRK_NOTE } }),
    dash("hangseng", "Hang Seng", "Asia", { city: "Hong Kong", lat: 22.32, lon: 114.17, open: false }),
    val("gold", "Gold", "Commodities", "US$/oz", 3793.52, 0.08, "EODHD", "eodhd-free", "End of day", "2026-12-04"),
    val("brent", "Brent crude", "Commodities", "US$/bbl", 63.1, -0.86, "U.S. EIA", "eia-spot-hist", "End of day", "2026-12-01"),
    val("usdinr", "Rupee per US dollar", "Currency and yields", "₹", 93.0431, 0.19, "FBIL", "fbil-ref-rate", "Daily reference rate, 13:30 IST", "2026-12-04"),
    val("eurusd", "Euro (US$ per €)", "Currency and yields", "US$", 1.08423, -0.1, "Federal Reserve (H.10)", "fed-h10", "End of day", "2026-12-04"),
    val("us10y", "US 10-year yield", "Currency and yields", "%", 4.12, 0.01, "Federal Reserve (H.15)", "fed-h15", "End of day", "2026-12-04"),
  ],
};
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async () => DATA }));
import { XCtx } from "../dashboard/dx";
import { GlobalMarkets } from "../dashboard/GlobalMarkets";
import { World } from "../../pages/MarketsToday";
import { MarketsFallback } from "./LiveFallback";

afterEach(cleanup);
const qc = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });
const shown = DATA.rows.filter((r) => r.last != null) as unknown as WorldRow[];
const LINES: Record<string, string> = {
  sp500: "FRED · End of day · as of 4 Dec", dow: "FRED · End of day · as of 4 Dec", ftse: "EODHD · End of day · as of 4 Dec", gold: "EODHD · End of day · as of 4 Dec",
  brent: "U.S. EIA · End of day · as of 1 Dec", usdinr: "FBIL · Daily reference rate, 13:30 IST · as of 4 Dec",
  eurusd: "Federal Reserve (H.10) · End of day · as of 4 Dec", us10y: "Federal Reserve (H.15) · End of day · as of 4 Dec",
};
const esc = (s: string) => new RegExp(s.replace(/[()$€&]/g, "."));

describe("task #576 (Part 1): the shared row helpers", () => {
  it("say a row's source, delay and as-of date in one line, and nothing for a row with no figure", () => {
    for (const r of shown) expect(sourceLine(r)).toBe(LINES[r.key]);
    expect(sourceLine(DATA.rows[3] as unknown as WorldRow)).toBe("");
  });
  it("write each figure in its unit: a dollar rate to 4 decimals, a fund in pence", () => {
    expect(shown.map((r) => level(r))).toEqual(["7,405.98", "50,760.79", "921.40p", "$3,793.52", "$63.10", "₹93.04", "$1.0842", "4.12%"]);
  });
  it("put the rows with a figure first and the rest one line per reason", () => {
    const { shown: s, dashes } = splitRows(DATA.rows as unknown as WorldRow[]);
    expect(s.map((r) => r.key)).toEqual(["sp500", "dow", "ftse", "gold", "brent", "usdinr", "eurusd", "us10y"]);
    expect(dashes.map((d) => [names(d.rows), d.why, d.live])).toEqual([["Hang Seng", NO_KEY, "/markets"]]);
  });
});

describe("task #576 (Part 1): the Dashboard's Global markets card", () => {
  const open = () => render(<QueryClientProvider client={qc()}><MemoryRouter><XCtx.Provider value={true}><GlobalMarkets /></XCtx.Provider></MemoryRouter></QueryClientProvider>);
  it("every row with a figure, index levels and gold included, names its source, delay and as-of date", async () => {
    open();
    await screen.findByText("Brent crude");
    for (const r of shown) expect(screen.getByRole("rowheader", { name: esc(r.label) }).querySelector(".gm-sl")!.textContent).toBe(LINES[r.key]);
    expect(within(screen.getByRole("rowheader", { name: /S&P 500/ }).closest("tr")!).getByText("7,405.98")).toBeTruthy();
    expect(within(screen.getByRole("rowheader", { name: /Euro/ }).closest("tr")!).getByText("$1.0842")).toBeTruthy();
    expect(document.querySelector(".gm-now")!.textContent).toBe("06:05 IST · 0 of 3 open · 3 overseas indices: 1 down, 2 up");
  });
  it("the FTSE 100 keeps its tracker fund label, its price in pence and its note", async () => {
    open();
    const tr = (await screen.findByText("FTSE 100", { selector: "th" })).closest("tr")!;
    expect(within(tr).getByText("via ISF fund").getAttribute("title")).toBe(TRK_NOTE);
    expect(tr.textContent).toMatch(/EODHD · End of day · as of 4 Dec921\.40p/);
    expect(document.querySelector('tbody[data-group="Europe"] .gm-why')!.textContent).toBe("FTSE 100: " + TRK_NOTE.replace(/^S/, "s"));
  });
  it("a row whose data is missing has a dash and its reason, with the way to the live strip", async () => {
    open();
    await screen.findByText("Brent crude");
    expect(screen.getByRole("rowheader", { name: /Hang Seng/ }).querySelector(".gm-sl")).toBeNull();
    const asia = document.querySelector('tbody[data-group="Asia"] .gm-why')!;
    expect(asia.textContent).toBe("No figures for these markets yet: this series needs a market-data key on the server (EODHD or Twelve Data). Open Markets today →");
    expect(within(asia as HTMLElement).getByRole("link", { name: "Open Markets today →" }).getAttribute("href")).toBe("/markets");
    expect(document.querySelector('.gm-rg[data-group="Asia"] small')!.textContent).toBe("1 index, live on Markets today · closed");
    expect(document.querySelector('.gm-rg[data-group="US"] .gm-rv')!.textContent).toBe("−0.36%");
  });
});

describe("task #576 (Part 1): Markets today's World markets tiles", () => {
  it("each tile names its source, delay and as-of date; a row with no figure is a dash and the reason", async () => {
    render(<QueryClientProvider client={qc()}><MemoryRouter><World /></MemoryRouter></QueryClientProvider>);
    await screen.findByText("S&P 500");
    for (const r of shown.slice(0, 6)) expect(document.querySelector(`.mkt-row[data-key="${r.key}"] .mkt-src`)!.textContent).toBe(LINES[r.key]);
    expect([...document.querySelectorAll(".mkt-row:not(.mkt-dash)")].map((r) => r.getAttribute("data-key"))).toEqual(["sp500", "dow", "ftse", "gold", "brent", "usdinr"]);
    expect(document.querySelector('.mkt-row[data-key="ftse"] .mkt-rv b')!.textContent).toBe("921.40p");
    const d = document.querySelector(".mkt-dash")!;
    expect(d.querySelector("b")!.textContent).toBe("Hang Seng");
    expect(d.querySelector(".mkt-src")!.textContent).toBe(NO_KEY);
    expect(d.querySelector(".mkt-rv b")!.textContent).toBe("—");
  });
});

describe("task #576 (Part 1): the Live strip's fallback tiles", () => {
  it("each tile names its source, delay and as-of date; a row with no figure is one line with its reason", async () => {
    render(<QueryClientProvider client={qc()}><MemoryRouter><MarketsFallback why="the live widget could not be loaded" /></MemoryRouter></QueryClientProvider>);
    await screen.findByText("Brent crude");
    for (const r of shown) expect(document.querySelector(`.lw-tile[data-key="${r.key}"] .lw-src`)!.textContent).toBe(LINES[r.key]);
    expect(document.querySelectorAll(".lw-tile")).toHaveLength(8);
    expect([...document.querySelectorAll(".lw-dash")].map((p) => p.textContent)).toEqual([`− Hang Seng: ${NO_KEY}`]);
    expect(screen.getByText(/End-of-day figures, not live prices\./)).toBeTruthy();
  });
});

describe("task #576 (Part 1): wording", () => {
  it("the three screens describe and never advise, and speak of source, delay and as of", async () => {
    const { container } = render(<QueryClientProvider client={qc()}><MemoryRouter><XCtx.Provider value={true}><GlobalMarkets /></XCtx.Provider><World />
      <MarketsFallback why="the live widget could not be loaded" /></MemoryRouter></QueryClientProvider>);
    await screen.findAllByText("Brent crude");
    const text = container.textContent!.toLowerCase();
    for (const w of [" buy", " sell", " hold ", "accumulate", "target", "best", "top pick"]) expect(text).not.toContain(w);
    expect(text).toContain("end of day"); expect(text).toContain("as of");
  });
});
