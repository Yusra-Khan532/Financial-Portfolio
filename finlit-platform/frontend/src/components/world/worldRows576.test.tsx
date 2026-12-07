// @vitest-environment jsdom
// Task #576, Global Desk Part 1 (docs/WORLD.md): one world data store feeds every screen. On the Dashboard's Global markets card, Markets today's World
// markets tiles and the Live strip's fallback tiles, every row with a figure names its source, its delay ("End of day", "Delayed 15 min") and the date
// of its figure; a row with no source FinLit shows on a public page (index levels, the world gold price) shows a dash and its reason.
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { level, names, sourceLine, splitRows, type WorldRow } from "../../lib/worldRows";

const NO_INDEX = "FinLit has no source it can show for index levels yet; live index prices are in the Live strip on Markets today.";
const NO_GOLD = "FinLit has no source it can show for the world gold price yet; MCX gold futures in rupees are in the Commodities tab of Market events.";
const ix = (key: string, label: string, group: string, city: string, lat: number, lon: number) => ({ key, label, group, unit: "pts", last: null, asOf: null, as_of: null,
  d1: null, w1: null, m1: null, line: [], source: null, sourceId: null, sourceName: null, delay: null, why: NO_INDEX, live: "/markets", place: { city, lat, lon, open: false } });
const val = (key: string, label: string, group: string, unit: string, last: number, d1: number, source: string, sourceId: string, sourceName: string, delay: string, asOf: string) => ({
  key, label, group, unit, last, asOf, as_of: asOf, d1, w1: d1 * 2, m1: d1 * 3, line: [[asOf, last]], source, sourceId, sourceName, delay, why: null, live: null, place: null });
const DATA = {
  asOfIst: "06:05", summary: { open: 0, markets: 3, indices: 0, down: 0, up: 0 }, disclaimer: "Information only, not investment advice.",
  sources: "Federal Reserve H.15 data download; FBIL reference rate", builtAt: "2026-12-07T00:35:00+00:00",
  home: { city: "Mumbai", lat: 19.08, lon: 72.88, open: false },
  rows: [
    ix("sp500", "S&P 500", "US", "New York", 40.71, -74.01), ix("dow", "Dow Jones", "US", "New York", 40.71, -74.01),
    ix("ftse", "FTSE 100", "Europe", "London", 51.51, -0.13), ix("nikkei", "Nikkei 225", "Asia", "Tokyo", 35.68, 139.69),
    { ...ix("gold", "Gold", "Commodities", "", 0, 0), unit: "US$/oz", why: NO_GOLD, live: null, place: null },
    val("brent", "Brent crude", "Commodities", "US$/bbl", 63.1, -0.86, "U.S. EIA", "eia-spot-hist", "U.S. Energy Information Administration spot prices", "End of day", "2026-12-01"),
    val("usdinr", "Rupee per US dollar", "Currency and yields", "₹", 93.0431, 0.19, "FBIL", "fbil-ref-rate", "FBIL reference rate", "Daily reference rate, 13:30 IST", "2026-12-04"),
    val("eurusd", "Euro (US$ per €)", "Currency and yields", "US$", 1.08423, -0.1, "Federal Reserve (H.10)", "fed-h10", "Federal Reserve H.10 foreign exchange rates", "End of day", "2026-12-04"),
    val("us10y", "US 10-year yield", "Currency and yields", "%", 4.12, 0.01, "Federal Reserve (H.15)", "fed-h15", "Federal Reserve H.15 data download", "End of day", "2026-12-04"),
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
  brent: "U.S. EIA · End of day · as of 1 Dec", usdinr: "FBIL · Daily reference rate, 13:30 IST · as of 4 Dec",
  eurusd: "Federal Reserve (H.10) · End of day · as of 4 Dec", us10y: "Federal Reserve (H.15) · End of day · as of 4 Dec",
};

describe("task #576 (Part 1): the shared row helpers", () => {
  it("say a row's source, delay and as-of date in one line, and nothing for a row with no figure", () => {
    for (const r of shown) expect(sourceLine(r)).toBe(LINES[r.key]);
    expect(sourceLine(DATA.rows[0] as unknown as WorldRow)).toBe("");
  });
  it("write each figure in its unit: a dollar rate to 4 decimals", () => {
    expect(shown.map((r) => level(r))).toEqual(["$63.10", "₹93.04", "$1.0842", "4.12%"]);
  });
  it("put the rows with a figure first and the rest one line per reason", () => {
    const { shown: s, dashes } = splitRows(DATA.rows as unknown as WorldRow[]);
    expect(s.map((r) => r.key)).toEqual(["brent", "usdinr", "eurusd", "us10y"]);
    expect(dashes.map((d) => [names(d.rows), d.why, d.live])).toEqual([["S&P 500, Dow Jones, FTSE 100 and Nikkei 225", NO_INDEX, "/markets"], ["Gold", NO_GOLD, null]]);
  });
});

describe("task #576 (Part 1): the Dashboard's Global markets card", () => {
  const open = () => render(<QueryClientProvider client={qc()}><MemoryRouter><XCtx.Provider value={true}><GlobalMarkets /></XCtx.Provider></MemoryRouter></QueryClientProvider>);
  it("every row with a figure names its source, delay and as-of date", async () => {
    open();
    await screen.findByText("Brent crude");
    for (const r of shown) {
      const th = screen.getByRole("rowheader", { name: new RegExp(r.label.replace(/[()$€]/g, ".")) });
      expect(th.querySelector(".gm-sl")!.textContent).toBe(LINES[r.key]);
    }
    expect(within(screen.getByRole("rowheader", { name: /Euro/ }).closest("tr")!).getByText("$1.0842")).toBeTruthy();
  });
  it("a row with no source FinLit shows has a dash and its reason, with the way to the live strip", async () => {
    open();
    await screen.findByText("Brent crude");
    expect(screen.getByRole("rowheader", { name: /S&P 500/ }).querySelector(".gm-sl")).toBeNull();
    expect(within(screen.getByRole("rowheader", { name: /S&P 500/ }).closest("tr")!).getAllByText("−").length).toBeGreaterThan(0);
    const us = document.querySelector('tbody[data-group="US"] .gm-why')!;
    expect(us.textContent).toBe("No figures for these markets yet: FinLit has no source it can show for index levels yet; live index prices are in the Live strip on Markets today. Open Markets today →");
    expect(within(us as HTMLElement).getByRole("link", { name: "Open Markets today →" }).getAttribute("href")).toBe("/markets");
    expect(document.querySelector('tbody[data-group="Commodities"] .gm-why')!.textContent).toMatch(/^No figures yet for Gold: FinLit has no source it can show for the world gold price yet/);
  });
  it("the summary and the globe's caption leave out index moves when no index has a figure; the continent tiles say where they are live", async () => {
    open();
    await screen.findByText("Brent crude");
    expect(document.querySelector(".gm-now")!.textContent).toBe("06:05 IST · 0 of 3 open");
    expect(document.querySelector(".gm-world figcaption")!.textContent).toMatch(/^A bigger dot is a market open now; index moves are in the Live strip on Markets today\./);
    const us = document.querySelector('.gm-rg[data-group="US"]')!;
    expect(us.querySelector(".gm-rv")!.textContent).toBe("−");
    expect(us.querySelector("small")!.textContent).toBe("2 indices, live on Markets today · closed");
  });
});

describe("task #576 (Part 1): Markets today's World markets tiles", () => {
  it("each tile names its source, delay and as-of date; the rows with no figure are a dash and the reason, one line per reason", async () => {
    render(<QueryClientProvider client={qc()}><MemoryRouter><World /></MemoryRouter></QueryClientProvider>);
    await screen.findByText("Brent crude");
    for (const r of shown) {
      const row = document.querySelector(`.mkt-row[data-key="${r.key}"]`)!;
      expect(row.querySelector(".mkt-src")!.textContent).toBe(LINES[r.key]);
    }
    expect([...document.querySelectorAll(".mkt-row:not(.mkt-dash)")].map((r) => r.getAttribute("data-key"))).toEqual(["brent", "usdinr", "eurusd", "us10y"]);   // figures first
    const dashes = [...document.querySelectorAll(".mkt-dash")];
    expect(dashes.map((d) => d.querySelector("b")!.textContent)).toEqual(["S&P 500, Dow Jones, FTSE 100 and Nikkei 225", "Gold"]);
    expect(dashes.map((d) => d.querySelector(".mkt-src")!.textContent)).toEqual([NO_INDEX, NO_GOLD]);
    expect(dashes.every((d) => d.querySelector(".mkt-rv b")!.textContent === "—")).toBe(true);
  });
});

describe("task #576 (Part 1): the Live strip's fallback tiles", () => {
  it("each tile names its source, delay and as-of date; the rows with no figure are one line per reason", async () => {
    render(<QueryClientProvider client={qc()}><MemoryRouter><MarketsFallback why="the live widget could not be loaded" /></MemoryRouter></QueryClientProvider>);
    await screen.findByText("Brent crude");
    for (const r of shown) expect(document.querySelector(`.lw-tile[data-key="${r.key}"] .lw-src`)!.textContent).toBe(LINES[r.key]);
    expect(document.querySelectorAll(".lw-tile")).toHaveLength(4);
    expect([...document.querySelectorAll(".lw-dash")].map((p) => p.textContent)).toEqual([`− S&P 500, Dow Jones, FTSE 100 and Nikkei 225: ${NO_INDEX}`, `− Gold: ${NO_GOLD}`]);
    expect(screen.getByText(/End-of-day figures, not live prices\./)).toBeTruthy();
  });
});

describe("task #576 (Part 1): wording", () => {
  it("the three screens describe and never advise, and speak of source, delay and as of", async () => {
    const { container } = render(<QueryClientProvider client={qc()}><MemoryRouter><XCtx.Provider value={true}><GlobalMarkets /></XCtx.Provider><World />
      <MarketsFallback why="the live widget could not be loaded" /></MemoryRouter></QueryClientProvider>);
    await screen.findAllByText("Brent crude");
    const text = container.textContent!.toLowerCase();
    for (const w of ["licen", "permission", "allowed to", " buy", " sell", " hold ", "accumulate", "target", "best", "top pick"]) expect(text).not.toContain(w);
    expect(text).toContain("end of day"); expect(text).toContain("as of");
  });
});
