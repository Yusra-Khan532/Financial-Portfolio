// @vitest-environment jsdom
// Task #616 (pack 10): Global markets. README: half card. Region tiles US · Europe · Asia (average move); table for the chosen region: index, place, last,
// 1D, 1W, 1M, 1-month sparkline (sorts by heading); commodities and currency/yields boxes. "N of 7 open" and local time chip.
// qa: region tiles switch the table; table sorts.
// Task #748 (pack 01 §10): five tabs with the region average, one table, stale feeds greyed.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { GmData, GmRow } from "../GlobalMarkets";
import { boxItems, chip, globalLine, monthLine, nextSort, placeLine, regionAvg, regionRows, rowLine, sortRows, sparkPath } from "../../../lib/fdGlobal";
import { FD_BY, FD_OWN } from "../../../lib/fdLayout";

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const line = (from: number, to: number): [string, number][] => [["2026-11-10", from], ["2026-11-25", (from + to) / 2], ["2026-12-10", to]];
const NY = { city: "New York", lat: 40.71, lon: -74.01, open: false, local: "04:46", hours: "09:30-16:00 local" };
const ROW = (o: Partial<GmRow> & Pick<GmRow, "key" | "label" | "group">): GmRow => ({ unit: "pts", last: 100, asOf: "2026-12-10", as_of: "2026-12-10", d1: 0, w1: 0, m1: 0, line: line(100, 100), why: null,
  place: null, source: "FRED", delay: "End of day", ...o });
const DATA = (): GmData => ({ asOfIst: "15:16", home: { city: "Mumbai", lat: 19.08, lon: 72.88, open: true }, disclaimer: "", sources: "",
  summary: { open: 3, markets: 7, indices: 9, down: 7, up: 2 },
  rows: [
    ROW({ key: "sp500", label: "S&P 500", group: "US", last: 7258.07, asOf: "2026-12-09", as_of: "2026-12-09", d1: 0.01, w1: -1.93, m1: -3.87, line: line(7541.4, 7258.07), place: NY }),
    ROW({ key: "nasdaq", label: "Nasdaq Composite", group: "US", last: 23334.34, d1: -3.03, w1: -5.81, m1: -6.91, line: line(25000, 23334.34), place: NY }),
    ROW({ key: "dow", label: "Dow Jones", group: "US", last: 49148.59, d1: -3.13, w1: -3.93, m1: -5.9, line: line(52000, 49148.59), place: NY }),
    ROW({ key: "ftse", label: "FTSE 100", group: "Europe", unit: "GBX", last: 1062.6, d1: -0.91, w1: -0.43, m1: 1.47, place: { city: "London", lat: 51.5, lon: -0.1, open: true }, source: "EODHD",
      tracker: { name: "iShares Core FTSE 100 UCITS ETF", code: "ISF", unit: "GBX", note: "" } }),
    ROW({ key: "dax", label: "DAX", group: "Europe", last: 25605.05, d1: -1.43, w1: -0.8, m1: -2.82, place: { city: "Frankfurt", lat: 50.1, lon: 8.7, open: true } }),
    ROW({ key: "cac", label: "CAC 40", group: "Europe", last: 8260.81, d1: -1.37, w1: -1.25, m1: -0.21, place: { city: "Paris", lat: 48.9, lon: 2.4, open: true } }),
    ROW({ key: "nikkei", label: "Nikkei 225", group: "Asia", last: 59814.04, d1: 0.77, w1: -2.91, m1: -1.07, place: { city: "Tokyo", lat: 35.7, lon: 139.7, open: false } }),
    ROW({ key: "hangseng", label: "Hang Seng", group: "Asia", last: 22220.39, asOf: "2026-12-11", as_of: "2026-12-11", d1: -0.91, w1: -0.23, m1: -8.62, place: { city: "Hong Kong", lat: 22.3, lon: 114.2, open: false } }),
    ROW({ key: "shanghai", label: "Shanghai Composite", group: "Asia", last: null, d1: null, w1: null, m1: null, line: [], why: "The source has not sent a close for 6 days", source: null,
      place: { city: "Shanghai", lat: 31.2, lon: 121.5, open: false } }),
    ROW({ key: "gold", label: "Gold", group: "Commodities", unit: "US$/oz", last: 3694.63, d1: 0.78 }),
    ROW({ key: "brent", label: "Brent crude", group: "Commodities", unit: "US$/bbl", last: 101.36, asOf: "2026-12-08", as_of: "2026-12-08", d1: 6.48, source: "U.S. EIA" }),
    ROW({ key: "wti", label: "WTI crude", group: "Commodities", unit: "US$/bbl", last: 84.21, d1: -0.75 }),
    ROW({ key: "usdinr", label: "Rupee per US dollar", group: "Currency and yields", unit: "₹", last: 92.7148, d1: 0.33, source: "FBIL" }),
    ROW({ key: "dxy", label: "US dollar index (broad)", group: "Currency and yields", unit: "index", last: 124.5892, d1: -0.02 }),
    ROW({ key: "us10y", label: "US 10-year yield", group: "Currency and yields", unit: "%", last: 4.92, d1: -0.09 }),
    ROW({ key: "us2y", label: "US 2-year yield", group: "Currency and yields", unit: "%", last: 4.78, d1: 0 }),
  ] });
let answer: GmData | Error = DATA();
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: async (url: string) => { if (url !== "/api/global-markets") throw new Error("unexpected " + url); if (answer instanceof Error) throw answer; return answer; } }));
const { GlobalBody, GlobalTools } = await import("./Global");
const show = (compact = false) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>
  <section id="fd-global"><GlobalTools menu={<a href="/world/markets">Open</a>} /><GlobalBody compact={compact} today="2026-12-13" /></section></MemoryRouter></QueryClientProvider>);
const names = () => [...document.querySelectorAll(".fd-gm-t tbody tr td:first-child b")].map((b) => b.textContent);

beforeEach(() => { answer = DATA(); try { localStorage.clear(); } catch { /* none */ } });
afterEach(cleanup);

describe("task #616 pack 10 · the helpers", () => {
  it("a region's figure is the average day move of its indices with a figure", () => {
    expect(regionAvg(regionRows(DATA(), "US"))).toBe(-2.05);      // (0.01 − 3.03 − 3.13) / 3
    expect(regionAvg(regionRows(DATA(), "Asia"))).toBe(-0.07);    // Shanghai has no figure: (0.77 − 0.91) / 2
    expect(regionAvg([])).toBeNull();
  });
  it("the line under the title and the chip come from the answer", () => {
    expect(globalLine(DATA())).toBe("3 of 7 open now · 9 overseas indices at their last close: 7 down, 2 up");
    expect(globalLine(undefined)).toBe("US, Europe, Asia, commodities and currency");
    expect(chip(DATA())).toBe("15:16 IST");
  });
  it("each index says where, open or closed and how old its figure is; a row without one says why", () => {
    const r = DATA().rows;
    expect(placeLine(r[0])).toBe("New York · closed · close of 9 Dec");
    expect(placeLine(r[3])).toBe("London · open now · figure is the 10 Dec close · via ISF fund");
    expect(placeLine(r[8])).toBe("The source has not sent a close for 6 days");
    expect(monthLine(r[0])).toBe("1 month ago 7,541.40 on 10 Nov · now 7,258.07");
    expect(sparkPath(r[0].line)).toMatch(/^M1\.0 2\.0L44\.0 13\.0L87\.0 24\.0$/);
    expect(sparkPath([])).toBeNull();
  });
  it("sorting: a heading sorts high to low first (names A to Z), the second press reverses it; a row without a figure stays last", () => {
    const asia = regionRows(DATA(), "Asia");
    expect(nextSort(null, "d1")).toEqual({ key: "d1", dir: "desc" });
    expect(nextSort({ key: "d1", dir: "desc" }, "d1")).toEqual({ key: "d1", dir: "asc" });
    expect(nextSort({ key: "d1", dir: "desc" }, "name")).toEqual({ key: "name", dir: "asc" });
    expect(sortRows(asia, { key: "d1", dir: "desc" }).map((r) => r.key)).toEqual(["nikkei", "hangseng", "shanghai"]);
    expect(sortRows(asia, { key: "d1", dir: "asc" }).map((r) => r.key)).toEqual(["hangseng", "nikkei", "shanghai"]);
    expect(sortRows(asia, { key: "name", dir: "desc" }).map((r) => r.key)).toEqual(["shanghai", "nikkei", "hangseng"]);
  });
  it("the boxes: each row's day move with its figure and date in the title; the rupee row is named as rupees per dollar", () => {
    const c = boxItems(DATA(), "Commodities");
    expect(c.map((x) => `${x.name} ${x.move}`)).toEqual(["Gold +0.78%", "Brent +6.48%", "WTI −0.75%"]);
    expect(c[1].title).toBe("Brent crude: $101.36 on 8 Dec · U.S. EIA");
    const y = boxItems(DATA(), "Currency and yields");
    expect(y.map((x) => `${x.name} ${x.move}`)).toEqual(["₹ per $ +0.33%", "Dollar index −0.02%", "US 10Y −0.09 pts", "US 2Y 0.00 pts"]);
    expect(y[3].tone).toBeUndefined();
  });
});

describe("task #748 D-03 · crude from the front-month futures", () => {
  it("is dated and named as futures, not called a close, and is not stale", () => {
    const b = ROW({ key: "brent", label: "Brent crude", group: "Commodities", unit: "US$/bbl", last: 84.01, asOf: "2026-12-16", as_of: "2026-12-16", source: "Yahoo Finance",
      delay: "Delayed 15 min", instrument: "ICE Brent futures, front month" });
    expect(rowLine(b, "2026-12-16")).toBe("Front-month futures · 16 Dec · Yahoo Finance");
    expect(rowLine({ ...b, instrument: null }, "2026-12-16")).toBe("Close of 16 Dec · Yahoo Finance");
    expect(rowLine({ ...b, as_of: "2026-12-08", asOf: "2026-12-08" }, "2026-12-16")).toBe("stale · last updated 8 Dec");
  });
});

describe("task #748 §10 · the section", () => {
  it("chip, five tabs (the regions with their average), and the US table: Name (date under) | Last | 1 day | 1 week | 1 month", async () => {
    show();
    expect(await screen.findByText("15:16 IST")).toBeTruthy();
    const tabs = screen.getByRole("tablist", { name: "Region" });
    expect(within(tabs).getAllByRole("tab").map((b) => b.textContent)).toEqual(["US −2.1%", "Europe −1.2%", "Asia −0.1%", "Commodities", "Currency & yields"]);
    expect(within(tabs).getByRole("tab", { name: /US/ }).getAttribute("aria-selected")).toBe("true");
    expect([...document.querySelectorAll(".fd-gm-t th")].map((t) => t.textContent)).toEqual(["US", "Last", "1 day", "1 week", "1 month"]);
    expect(document.querySelector(".fd-gm-t th:nth-child(4)")!.className).toBe("fd-hs");   // 1 week and 1 month leave on a phone
    const first = document.querySelector(".fd-gm-t tbody tr")!;
    expect([...first.querySelectorAll("td")].map((t) => t.textContent)).toEqual(["S&P 500New York · closed · close of 9 Dec", "7,258.07", "+0.01%", "−1.93%", "−3.87%"]);
    expect(first.getAttribute("title")).toBe("1 month ago 7,541.40 on 10 Nov · now 7,258.07");
    expect(screen.getByRole("link", { name: "Globe, every region and 1-month lines →" }).getAttribute("href")).toBe("/world/markets");
  });
  it("a tab switches the table (and is remembered); a row without a figure shows a dash and why", async () => {
    show();
    fireEvent.click(await screen.findByRole("tab", { name: /Asia/ }));
    expect(names()).toEqual(["Nikkei 225", "Hang Seng", "Shanghai Composite"]);
    expect(document.querySelector(".fd-gm-t th")!.textContent).toBe("Asia");
    expect(screen.getByText("The source has not sent a close for 6 days")).toBeTruthy();
    expect(localStorage.getItem("fd-global-v1")).toBe("Asia");
    fireEvent.click(screen.getByRole("tab", { name: /Europe/ }));
    expect(names()).toEqual(["FTSE 100", "DAX", "CAC 40"]);
    expect(screen.getByText("1,062.60p")).toBeTruthy();
  });
  it("Commodities: a stale feed is greyed, its day move a dash, its date 'stale · last updated'", async () => {
    show();
    fireEvent.click(await screen.findByRole("tab", { name: "Commodities" }));
    expect(names()).toEqual(["Gold", "Brent crude", "WTI crude"]);
    const rows = [...document.querySelectorAll(".fd-gm-t tbody tr")];
    expect(rows[1].className).toBe("fd-gm-stale");
    expect([...rows[1].querySelectorAll("td")].slice(0, 3).map((t) => t.textContent)).toEqual(["Brent crudestale · last updated 8 Dec", "$101.36", "−"]);
    expect([...rows[0].querySelectorAll("td")][0].textContent).toBe("GoldClose of 10 Dec · FRED");
    expect(rows[0].className).toBe("");
    fireEvent.click(screen.getByRole("tab", { name: "Currency & yields" }));
    expect(names()).toEqual(["Rupee per US dollar", "US dollar index (broad)", "US 10-year yield", "US 2-year yield"]);
    expect(document.querySelector(".fd-gm-t th")!.textContent).toBe("Currency & yields");
  });
  it("the table sorts by a heading, and the second press reverses it", async () => {
    show();
    await screen.findByText("15:16 IST");
    const head = (n: string) => screen.getByRole("button", { name: n });
    fireEvent.click(head("1 day"));
    expect(names()).toEqual(["S&P 500", "Nasdaq Composite", "Dow Jones"]);
    expect(head("1 day").closest("th")!.getAttribute("aria-sort")).toBe("descending");
    fireEvent.click(head("1 day"));
    expect(names()).toEqual(["Dow Jones", "Nasdaq Composite", "S&P 500"]);
    fireEvent.click(head("US"));
    expect(names()).toEqual(["Dow Jones", "Nasdaq Composite", "S&P 500"]);
    fireEvent.click(head("US"));
    expect(names()).toEqual(["S&P 500", "Nasdaq Composite", "Dow Jones"]);
  });
  it("Compact keeps the tabs, last and 1 day", async () => {
    show(true);
    await screen.findByText("15:16 IST");
    expect([...document.querySelectorAll(".fd-gm-t th")].map((t) => t.textContent)).toEqual(["US", "Last", "1 day"]);
    expect(document.querySelector(".fd-gm-t caption")!.textContent).toBe("US: last figure, and the day's move. Press a heading to sort.");
  });
  it("a failed load says so and links to World markets", async () => {
    answer = new Error("down");
    show();
    expect(await screen.findByText(/World market figures are not available right now/, undefined, { timeout: 5000 })).toBeTruthy();   // the hook retries once
    expect(screen.getByRole("link", { name: "Open World markets →" }).getAttribute("href")).toBe("/world/markets");
  });
});

describe("task #616 pack 10 · wiring and styles", () => {
  it("a half card that replaces the old Global markets card, with the line under its title from the answer", () => {
    expect(FD_BY.global.half).toBe(true);
    expect([...FD_OWN.global!]).toEqual(["globalmarkets"]);
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toContain('{r.id === "global" && <GlobalBody compact={L.density === "compact"} />}');
    expect(dash).toContain('global: globalNote');   // task #748: the line shows on the folded section (sums)
    expect(dash).toContain("const globalNote = useGlobalNote();");
  });
  it("its rules sit under .fd and its classes are fd-gm- prefixed, with no raw colours", () => {
    const css = read("components/dashboard/fd/fd.css"), from = css.indexOf("(pack 10): Global markets"), next = css.indexOf("/* ---------- Task #616 (pack", from), block = css.slice(from, next < 0 ? undefined : next);
    const rules = block.split("\n").filter((l) => l.includes("{") && !l.trim().startsWith("@media") && !l.startsWith("/*"));
    expect(rules.length).toBeGreaterThan(20);
    for (const r of rules) for (const sel of r.split("{")[0].split(/,(?![^(]*\))/)) expect(sel.trim(), sel).toMatch(/^\.fd \.fd-gm/);   // a comma inside :is( ) is not a new selector
    expect(block).not.toMatch(/#[0-9a-f]{3,6}\b/i);
    expect(block).toContain(".fd .fd-gm-tw { margin-top: 12px; overflow-x: auto; }");
    expect(block).toContain(".fd .fd-gm-t th:first-child, .fd .fd-gm-t td:first-child { text-align: left !important; position: sticky; left: 0;");
  });
});
