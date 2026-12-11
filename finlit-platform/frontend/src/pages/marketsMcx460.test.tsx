// @vitest-environment jsdom
// Task #460 ("bringing all commodities data into platform"): every MCX commodity, grouped, with its unit, day change and the "MCX futures price (via Dhan)"
// label; a daily chart per commodity from the stored history; the phone layout (each row a card with its own labels, the range control as a dropdown,
// nothing wider than the screen). The answers are shaped like the live /api/commodity-prices of 28 Nov 2026 and the new history endpoint.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";

const mcx = (state: string, label: string, contract: string, value: string, unit: string, pct: string | null, note: string | null = null): Record<string, unknown> => ({
  state, label, contract, expiry: "2027-02-05", unit, price: { value, unit }, extra: [], change: pct == null ? null : { pct, abs: "1", absUnit: unit }, asOf: "2026-11-27T23:54:53+05:30", note });
const item = (code: string, name: string, group: string, m: ReturnType<typeof mcx> | null) => ({ code, name, group, mcx: m, intl: [], parity: null, notes: [] });
const PRICES = {
  asOf: "2026-11-28T21:33:32+05:30", status: "ok",
  market: { mcx: { open: false, opens: "09:00", closes: "23:55", hoursConfirmed: false, why: "weekend" }, global: { open: false } },
  sources: { mcx: { connected: true, label: "MCX futures price (via Dhan)", error: null, unmapped: [] }, intl: { connected: false, metals: null, energy: null, errors: {} } },
  fx: { state: "off", usdinr: null, asOf: null, vendor: null }, assumptions: { k22: "22/24", mcxGoldFineness: "995", fineFineness: "999", parity: "market value, simple formula" },
  ratio: { goldSilver: null }, worker: { ageSeconds: 3 },
  items: [
    item("gold", "Gold", "precious", mcx("closed", "Closed", "GOLD FEB FUT", "12748.50", "₹ per gram", "0.07", "MCX is closed today: the last traded price is shown.")),
    item("platinum", "Platinum", "precious", null),
    item("crude", "Crude oil", "energy", mcx("closed", "Closed", "CRUDEOIL DEC FUT", "5981", "₹ per barrel", "-1.20")),
    item("zinc", "Zinc", "base", mcx("delayed", "Delayed", "ZINC DEC FUT", "283.45", "₹ per kg", null, "Delayed: the last trade is more than 15 minutes old, or the feed is not updating. The day change is hidden.")),
    item("kapas", "Kapas", "agri", { ...mcx("none", "Waiting for first price", "KAPAS NOV FUT", "0", "₹ per 20 kg", null, "Waiting for the first MCX price."), price: null }),
  ],
  groups: [{ key: "precious", label: "Precious metals", codes: ["gold", "platinum"] }, { key: "energy", label: "Energy", codes: ["crude"] },
           { key: "base", label: "Base metals", codes: ["zinc"] }, { key: "agri", label: "Agri", codes: ["kapas"] }],
};
const HIST = {
  code: "gold", name: "Gold", group: "precious", range: "1Y", unit: "₹ per gram", quoteUnit: "₹ per 10 g", source: "MCX futures price (via Dhan)", series: "near-month futures, daily",
  candles: [
    { day: "2026-11-25", open: "12700.00", high: "12760.00", low: "12650.00", close: "12720.00", volume: 10, oi: 20, contract: null, source: "dhan:continuous", roll: false },
    { day: "2026-11-26", open: "12720.00", high: "12780.00", low: "12700.00", close: "12739.30", volume: 10, oi: 20, contract: "GOLD FEB FUT", source: "dhan:near-month", roll: true },
    { day: "2026-11-27", open: "12739.30", high: "12790.00", low: "12720.00", close: "12748.50", volume: 10, oi: 20, contract: "GOLD FEB FUT", source: "dhan:near-month", roll: false }],
  rolls: [{ day: "2026-11-26", from: null, to: "GOLD FEB FUT" }], continuousDays: 1, from: "2026-11-25", to: "2026-11-27",
  notes: ["1 of 3 days come from Dhan's continuous near-month series, which joins one contract to the next at each expiry; the contract behind those days is not recorded."],
};
const asked: string[] = [];
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async (path: string) => {
  asked.push(path);
  if (path.startsWith("/api/commodity-prices/history")) return path.includes("code=kapas") ? { ...HIST, code: "kapas", name: "Kapas", candles: [], rolls: [], notes: [], from: null, to: null } : HIST;
  return PRICES;
} }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useThemeKey: () => "light" }));   // the chart redraws on a theme change
import { McxCommodities, asPriceRange, cardVsChart, dayLabel } from "./marketsMcx";
import type { CommodityCandle } from "../lib/commodities";

afterEach(cleanup);
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });   // jsdom has none; the chart sizes itself with one
const view = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><div className="mke"><McxCommodities /></div></QueryClientProvider>);

describe("task #460: every MCX commodity on the markets page", () => {
  it("lists every commodity with an MCX price, grouped, with its price, unit, day change and the source label", async () => {
    view();
    await screen.findByText("Gold");
    expect([...document.querySelectorAll(".mcx-gh")].map((h) => h.textContent)).toEqual(["Precious metals", "Energy", "Base metals", "Agri"]);
    expect(screen.queryByText("Platinum")).toBeNull();                                         // international-only: no MCX row
    expect(document.querySelector(".mcx .pm-meta")!.textContent).toContain("MCX futures price (via Dhan)");
    const gold = screen.getByText("Gold").closest("tr")!;
    expect(gold.textContent).toMatch(/GOLD FEB FUT.*₹12,748\.50.*per gram.*▲ \+0\.07%.*Closed.*Last trade/);
    expect(screen.getByText("Crude oil").closest("tr")!.textContent).toMatch(/₹5,981.*per barrel.*▼ −1\.20%/);
    expect(screen.getByText("Kapas").closest("tr")!.textContent).toMatch(/Waiting for first price.*Waiting for the first MCX price\./);   // a blank says why
    expect(screen.getByText("Zinc").closest("tr")!.textContent).toContain("The day change is hidden.");
    expect(document.body.textContent).not.toMatch(/\bLive\b/);                                // the server did not say Live: never shown
    expect(document.body.textContent).not.toMatch(/\b(buy|sell|hold|target|best)\b/i);       // describes, never advises
  });

  it("opens a daily chart of the stored closes with its unit, dates, contract and the continuous-series note", async () => {
    view();
    fireEvent.click(within((await screen.findByText("Gold")).closest("tr")!).getByRole("button", { name: "Daily chart" }));
    expect(await screen.findByText(/Daily close, ₹ per gram/)).toBeTruthy();
    expect(asked).toContain("/api/commodity-prices/history?code=gold&range=1Y");
    expect(document.querySelector(".mcx-hist .pm-chart svg")).toBeTruthy();                    // the stock page's price chart
    expect(screen.getAllByRole("button", { name: "Candles" }).length).toBeGreaterThan(0);
    const text = document.querySelector(".mcx-hist")!.textContent!;
    expect(text).toContain("25 Nov 2026 to 27 Nov 2026");
    expect(text).toContain("Latest close ₹12,748.50 on 27 Nov 2026 (GOLD FEB FUT)");
    expect(text).toContain("continuous near-month series");
    expect(text).toContain("Contract changes: 26 Nov 2026 to GOLD FEB FUT.");
    fireEvent.click(screen.getAllByRole("button", { name: "3 years" })[0]);
    await vi.waitFor(() => expect(asked).toContain("/api/commodity-prices/history?code=gold&range=3Y"));
  });

  it("an empty history says why instead of drawing nothing", async () => {
    view();
    fireEvent.click(within((await screen.findByText("Kapas")).closest("tr")!).getByRole("button", { name: "Daily chart" }));
    expect(await screen.findByText(/No daily history of Kapas is stored for 1 year yet/)).toBeTruthy();
  });

  it("phone layout (390 px): every cell carries its own label for the stacked card, the range is a dropdown, and nothing has a fixed width", async () => {
    window.innerWidth = 390;
    window.dispatchEvent(new Event("resize"));
    view();
    fireEvent.click(within((await screen.findByText("Gold")).closest("tr")!).getByRole("button", { name: "Daily chart" }));
    await screen.findByText(/Daily close/);
    for (const td of document.querySelectorAll(".mcx-t td")) expect(td.getAttribute("data-l")).toBeTruthy();
    expect(document.querySelectorAll(".mcx-t.mk-stack").length).toBe(4);                          // the markets page's phone card layout
    expect(document.querySelector(".mcx-hist .dx-only-s")).toBeTruthy();                           // the range as a dropdown on a phone
    for (const el of document.querySelectorAll<HTMLElement>(".mcx [style]")) expect(el.style.width).not.toMatch(/\d+px/);
    const css = readFileSync(resolve(__dirname, "../styles/mcx-commodities.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    expect(css).not.toMatch(/(?:^|[\s;{])(?:min-)?width:\s*\d{3,}px/);                            // no fixed width that could scroll sideways at 390 px
    expect(css).not.toMatch(/#[0-9a-f]{3,8}\b|rgb\(/i);                                            // theme tokens only: light and dark
  });

  it("hands the chart the stored candles as they are: dates, open, high, low, close, no averages across a roll", () => {
    const r = asPriceRange(HIST.candles as never, "1Y");
    expect(r.grain).toBe("daily");
    expect(r.series.t).toEqual(["2026-11-25", "2026-11-26", "2026-11-27"]);
    expect(r.series.c).toEqual([12720, 12739.3, 12748.5]);
    expect(r.series.h).toEqual([12760, 12780, 12790]);
    expect(r.series.ema50).toEqual([]);
  });

  it("writes chart dates as day, month and year", () => {
    expect(dayLabel("2026-11-27")).toBe("27 Nov 2026");
    expect(dayLabel("2024-01-02")).toBe("2 Jan 2024");   // task #542: a full year after a day
  });
  it("the source line has no stray separator: the label and the status are two items, the status starts with its own words", async () => {
    view();
    const meta = await screen.findByText(/nearest contract, or the next one when it trades more/);
    expect(meta.textContent!.startsWith("nearest contract")).toBe(true);
    expect(meta.closest(".pm-meta")!.textContent!).not.toMatch(/\)\s*·\s*nearest/);
  });
  it("re-check 29 Nov: when the chart's latest close is not the table's price, the chart says which contract each one is", () => {
    const card = { contract: "GOLD FEB FUT", price: { value: "12748.50" } };
    const last = (close: string) => ({ ...HIST.candles[2], close }) as CommodityCandle;
    // the live case: the table's GOLD FEB FUT at 12,748.50, the near-month series at 12,519.80
    expect(cardVsChart(card, last("12519.80"))).toMatch(/^The price in the table is GOLD FEB FUT \(.*12,748\.50\); this chart follows the near-month series, so its latest close differs\.$/);
    expect(cardVsChart(card, last("12748.50"))).toBeNull();               // the same close: nothing to explain
    expect(cardVsChart({ contract: "X", price: null }, last("1"))).toBeNull();   // no price in the table: its own reason is shown there
  });
});
